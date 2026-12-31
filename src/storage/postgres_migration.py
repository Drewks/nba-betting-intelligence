"""
Zero-downtime SQLite -> Cloud SQL PostgreSQL 16 migration and cent-exact parity verifier.

Responsibilities:
1. Audit & fingerprint any SQLite snapshot (`origin/state-live`, `db-archive`, or local DB):
   - Verifies `PRAGMA integrity_check == ok` and `PRAGMA foreign_key_check == []` (fail-closed).
   - Captures exact row counts and deterministic SHA-256 content digests across all 25 core tables.
   - Computes exact `Decimal(0.0001)` financial checksums across `v_observed_bankroll_ledger`,
     `v_observed_simulated_bets`, and `parlay_bankroll_ledger`.
   - Recomputes raw & winsorized CLV plus `CLV_SHOCK_ALERT` events using `src.evaluation.clv`.
2. Migrate atomically into PostgreSQL 16 (`psycopg` v3, loaded lazily for GCP worker environments):
   - Applies `infra/postgres/001_phase0_foundation.sql` (dual triggers using `IS DISTINCT FROM`).
   - Bulk-loads all 25 tables in strict topological FK order (`MIGRATION_TABLE_ORDER`).
   - Populates additive `clv_raw_pct`, `clv_winsorized_pct`, `clv_shock_alert` columns and
     `clv_shock_events` audit records.
   - Advances PostgreSQL `IDENTITY` sequences via `setval()`.
   - Verifies cent-exact parity across every table, observed view, and PEN total, failing closed
     with `ParityMismatchError` on any discrepancy.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import math
import sqlite3
from datetime import date, datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

from src.evaluation.clv import compute_bet_clv, index_closing_rows, summarize_clv
from src.storage.postgres_schema import (
    IDENTITY_TABLES,
    JSONB_COLUMNS_BY_TABLE,
    MIGRATION_TABLE_ORDER,
    REQUIRED_OBSERVED_VIEWS,
    load_postgres_ddl,
    validate_postgres_ddl_invariants,
)

PEN_QUANT = Decimal("0.0001")


class MigrationError(RuntimeError):
    """Raised when SQLite source integrity or PostgreSQL migration setup fails."""


class ParityMismatchError(MigrationError):
    """Raised when post-migration PostgreSQL parity does not match SQLite exactly."""

    def __init__(self, mismatches: list[str]) -> None:
        self.mismatches = list(mismatches)
        super().__init__(
            f"SQLite -> PostgreSQL parity check failed ({len(mismatches)} mismatch(es)): "
            + "; ".join(mismatches[:20])
        )


def _q_pen(value: Any) -> str:
    """Formats any numeric PEN value to exact 4-decimal Decimal string (cent-subdivision precision)."""
    if value is None:
        return "0.0000"
    dec = Decimal(str(value)).quantize(PEN_QUANT, rounding=ROUND_HALF_UP)
    if dec == Decimal("-0.0000"):
        dec = Decimal("0.0000")
    return f"{dec:.4f}"


def _canonical_json(raw: Any, table: str, column: str) -> str:
    """Validates and normalizes a JSON text field for PostgreSQL JSONB ingestion."""
    if raw is None:
        return "{}"
    if isinstance(raw, (dict, list)):
        return json.dumps(raw, ensure_ascii=False, sort_keys=True)
    text = str(raw).strip()
    if not text:
        return "{}"
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise MigrationError(f"Invalid JSON in {table}.{column}: {exc}") from exc
    return json.dumps(parsed, ensure_ascii=False, sort_keys=True)


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _table_pk_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    info = conn.execute(f"PRAGMA table_info({_quote_ident(table)})").fetchall()
    pks = sorted(((int(r["pk"]), str(r["name"])) for r in info if int(r["pk"]) > 0), key=lambda x: x[0])
    if pks:
        return [name for _, name in pks]
    return [str(r["name"]) for r in info[:1]]


def _table_columns(conn: sqlite3.Connection, table: str) -> list[str]:
    info = conn.execute(f"PRAGMA table_info({_quote_ident(table)})").fetchall()
    return [str(r["name"]) for r in info]


def _digest_sqlite_table(conn: sqlite3.Connection, table: str, cols: list[str], pk_cols: list[str]) -> tuple[int, str]:
    order_sql = ", ".join(_quote_ident(c) for c in pk_cols)
    col_sql = ", ".join(_quote_ident(c) for c in cols)
    cur = conn.execute(f"SELECT {col_sql} FROM {_quote_ident(table)} ORDER BY {order_sql}")
    hasher = hashlib.sha256()
    count = 0
    for row in cur:
        count += 1
        payload = json.dumps(list(row), ensure_ascii=False, separators=(",", ":"))
        hasher.update(payload.encode("utf-8"))
        hasher.update(b"\n")
    return count, hasher.hexdigest()


def build_sqlite_audit_manifest(sqlite_path: Path | str) -> dict[str, Any]:
    """
    Audits a SQLite database and returns an immutable, cent-exact parity manifest.
    Fails closed on SQLite corruption, foreign key violations, or missing core tables.
    """
    path = Path(sqlite_path).resolve()
    if not path.is_file():
        raise MigrationError(f"SQLite database not found: {path}")

    uri = f"{path.as_uri()}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.row_factory = sqlite3.Row
    try:
        integrity = conn.execute("PRAGMA integrity_check").fetchall()
        if [str(r[0]).lower() for r in integrity] != ["ok"]:
            raise MigrationError(f"SQLite PRAGMA integrity_check failed: {[tuple(r) for r in integrity]}")

        fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
        if fk_violations:
            raise MigrationError(
                f"SQLite PRAGMA foreign_key_check found {len(fk_violations)} violation(s): "
                f"{[tuple(r) for r in fk_violations[:5]]}"
            )

        existing_tables = {
            str(r[0])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        }
        missing_tables = [t for t in MIGRATION_TABLE_ORDER if t not in existing_tables]
        if missing_tables:
            raise MigrationError(f"SQLite database is missing required tables: {missing_tables}")

        tables_manifest: dict[str, dict[str, Any]] = {}
        total_rows = 0
        for table in MIGRATION_TABLE_ORDER:
            cols = _table_columns(conn, table)
            pk_cols = _table_pk_columns(conn, table)
            row_count, digest = _digest_sqlite_table(conn, table, cols, pk_cols)
            total_rows += row_count
            tables_manifest[table] = {
                "row_count": row_count,
                "columns": cols,
                "pk_columns": pk_cols,
                "content_sha256": digest,
            }

        views_manifest: dict[str, int] = {}
        for view in REQUIRED_OBSERVED_VIEWS:
            views_manifest[view] = int(conn.execute(f"SELECT COUNT(*) FROM {_quote_ident(view)}").fetchone()[0])

        # Exact financial checksums (rounded to 0.0001 PEN)
        bl_row = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount_delta_pen), 0.0) AS total_delta FROM v_observed_bankroll_ledger"
        ).fetchone()
        bl_last = conn.execute(
            "SELECT settled_bankroll_pen, available_balance_pen FROM v_observed_bankroll_ledger ORDER BY entry_id DESC LIMIT 1"
        ).fetchone()
        sb_settled = conn.execute(
            """
            SELECT COUNT(*) AS cnt,
                   COALESCE(SUM(COALESCE(net_profit_pen, 0.0)), 0.0) AS net_profit,
                   COALESCE(SUM(CASE WHEN status != 'VOID' THEN stake_pen ELSE 0.0 END), 0.0) AS settled_stakes
            FROM v_observed_simulated_bets
            WHERE status IN ('WON', 'LOST', 'PUSH', 'VOID')
            """
        ).fetchone()
        sb_pending = conn.execute(
            "SELECT COUNT(*) AS cnt FROM v_observed_simulated_bets WHERE status = 'PENDING'"
        ).fetchone()
        parlay_bl = conn.execute(
            "SELECT COUNT(*) AS cnt, COALESCE(SUM(amount_delta_pen), 0.0) AS total_delta FROM parlay_bankroll_ledger"
        ).fetchone()

        # Recompute raw & winsorized CLV + shock alerts using fixed Phase 0 CLV engine
        settled_bets = [
            dict(r)
            for r in conn.execute(
                """
                SELECT b.bet_id, b.prediction_id, b.game_id, b.market, b.selection,
                       b.line_value, b.decimal_odds, b.status, p.odds_provider
                FROM v_observed_simulated_bets b
                LEFT JOIN predictions p ON b.prediction_id = p.prediction_id
                WHERE b.status IN ('WON', 'LOST', 'PUSH')
                """
            ).fetchall()
        ]
        closing_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT game_id, market, selection, line_value, decimal_odds,
                       counterpart_decimal_odds, provider, captured_at
                FROM v_observed_odds_snapshots
                WHERE is_closing_line = 1
                """
            ).fetchall()
        ]
        bet_providers = {
            str(b["prediction_id"]): str(b["odds_provider"])
            for b in settled_bets
            if b.get("prediction_id") and b.get("odds_provider")
        }
        clv_summary = summarize_clv(settled_bets, closing_rows, bet_providers)

        financial_parity = {
            "observed_bankroll_ledger_rows": int(bl_row["cnt"]),
            "observed_bankroll_sum_pen": _q_pen(bl_row["total_delta"]),
            "observed_ending_settled_bankroll_pen": _q_pen(bl_last["settled_bankroll_pen"]) if bl_last else "0.0000",
            "observed_ending_available_balance_pen": _q_pen(bl_last["available_balance_pen"]) if bl_last else "0.0000",
            "observed_settled_bets_count": int(sb_settled["cnt"]),
            "observed_pending_bets_count": int(sb_pending["cnt"]),
            "observed_settled_net_profit_pen": _q_pen(sb_settled["net_profit"]),
            "observed_settled_stakes_pen": _q_pen(sb_settled["settled_stakes"]),
            "parlay_ledger_rows": int(parlay_bl["cnt"]),
            "parlay_ledger_sum_pen": _q_pen(parlay_bl["total_delta"]),
        }

        return {
            "source_engine": "sqlite",
            "source_path": str(path),
            "audited_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "total_rows": total_rows,
            "tables": tables_manifest,
            "observed_views": views_manifest,
            "financial_parity": financial_parity,
            "clv_audit": {
                "mean_clv_pct": clv_summary["mean_clv_pct"],
                "mean_clv_raw_pct": clv_summary["mean_clv_raw_pct"],
                "mean_clv_winsorized_pct": clv_summary["mean_clv_winsorized_pct"],
                "clv_sample_size": clv_summary["clv_sample_size"],
                "clv_raw_sample_size": clv_summary["clv_raw_sample_size"],
                "clv_outliers_excluded": clv_summary["clv_outliers_excluded"],
                "clv_shock_count": clv_summary["clv_shock_count"],
                "clv_shock_alerts": clv_summary["clv_shock_alerts"],
            },
        }
    finally:
        conn.close()


def _parse_timestamp(text: str) -> datetime:
    value = text.strip()
    if value.endswith("Z"):
        value = value[:-1] + "+00:00"
    moment = datetime.fromisoformat(value)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=timezone.utc)


def _canonical_json_numbers(value: Any) -> Any:
    """
    JSON numbers compared as JSONB stores them (numeric): 1, 1.0 and 1e0 are one value and -0.0 is 0
    (6,050 live predictions carry a -0.0 feature that JSONB returns as 0.0). Numbers are tagged so a
    number never matches a string with the same text.
    """
    if isinstance(value, dict):
        return {k: _canonical_json_numbers(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_canonical_json_numbers(v) for v in value]
    if isinstance(value, bool) or value is None or isinstance(value, str):
        return value
    if isinstance(value, (int, float, Decimal)):
        if isinstance(value, float) and not math.isfinite(value):
            return {"#num": repr(value)}
        dec = Decimal(repr(value)) if isinstance(value, float) else Decimal(value)
        dec = Decimal(0) if dec == 0 else dec.normalize()
        return {"#num": f"{dec:f}"}
    return value


def canonical_cell(value: Any, data_type: str, numeric_scale: int | None = None) -> Any:
    """
    One stored value in the form both engines agree on, given the PostgreSQL column type it lands in:
    NUMERIC is rounded to the column scale (half away from zero, as PostgreSQL does), DOUBLE PRECISION
    keeps the float's exact repr, TIMESTAMPTZ becomes UTC ISO-8601 with microseconds, DATE its ISO date,
    BOOLEAN a bool, JSONB its sorted-key JSON (NULL becomes {} as the migration writes it), TEXT a str.
    A value that cannot be read in the target type is kept as text, so it surfaces as a mismatch.
    """
    kind = str(data_type).lower()
    if kind in ("json", "jsonb"):
        if value is None:
            parsed: Any = {}
        elif isinstance(value, (dict, list)):
            parsed = value
        else:
            text = str(value).strip()
            try:
                parsed = json.loads(text) if text else {}
            except ValueError:
                return f"INVALID_JSON:{text}"
        return json.dumps(_canonical_json_numbers(parsed), ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    if value is None:
        return None
    try:
        if kind == "numeric":
            dec = Decimal(str(value))
            if numeric_scale is not None:
                dec = dec.quantize(Decimal(1).scaleb(-int(numeric_scale)), rounding=ROUND_HALF_UP)
            if dec == 0:
                dec = abs(dec)
            return f"{dec:f}"
        if kind in ("double precision", "real"):
            return repr(float(value))
        if kind in ("integer", "bigint", "smallint"):
            return int(value)
        if kind == "boolean":
            return bool(value)
        if kind.startswith("timestamp"):
            moment = value if isinstance(value, datetime) else _parse_timestamp(str(value))
            if moment.tzinfo is None:
                moment = moment.replace(tzinfo=timezone.utc)
            return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        if kind == "date":
            if isinstance(value, datetime):
                return value.date().isoformat()
            if isinstance(value, date):
                return value.isoformat()
            return date.fromisoformat(str(value).strip()[:10]).isoformat()
    except (ArithmeticError, TypeError, ValueError):
        return f"UNREADABLE:{value!r}"
    return str(value)


def _postgres_column_types(cur: Any, table: str) -> dict[str, tuple[str, int | None]]:
    cur.execute(
        """
        SELECT column_name, data_type, numeric_scale
        FROM information_schema.columns
        WHERE table_schema = current_schema() AND table_name = %s
        """,
        (table,),
    )
    return {str(r[0]): (str(r[1]), int(r[2]) if r[2] is not None else None) for r in cur.fetchall()}


def _combined_row_digest(rows: Any, columns: list[str], types: dict[str, tuple[str, int | None]]) -> str:
    """Order-independent digest: SHA-256 over the sorted per-row digests (collations differ across engines)."""
    row_digests: list[str] = []
    for row in rows:
        canonical = [canonical_cell(v, *types[c]) for c, v in zip(columns, tuple(row), strict=True)]
        payload = json.dumps(canonical, ensure_ascii=False, separators=(",", ":"), default=str)
        row_digests.append(hashlib.sha256(payload.encode("utf-8")).hexdigest())
    combined = hashlib.sha256()
    for digest in sorted(row_digests):
        combined.update(digest.encode("ascii"))
        combined.update(b"\n")
    return combined.hexdigest()


def compute_content_digests(
    sq_conn: sqlite3.Connection,
    pg_conn: Any,
    columns_by_table: dict[str, list[str]],
) -> dict[str, dict[str, str]]:
    """
    Canonical content digest of every migrated table on both sides, using the SQLite source columns and
    the PostgreSQL column types (extra target-only columns such as clv_raw_pct are not compared).
    """
    out: dict[str, dict[str, str]] = {}
    with pg_conn.cursor() as cur:
        for table, columns in columns_by_table.items():
            types = _postgres_column_types(cur, table)
            missing = [c for c in columns if c not in types]
            if missing:
                out[table] = {"sqlite": "COLUMNS_PRESENT", "postgres": f"MISSING_COLUMNS:{','.join(missing)}"}
                continue
            col_sql = ", ".join(_quote_ident(c) for c in columns)
            source_digest = _combined_row_digest(
                sq_conn.execute(f"SELECT {col_sql} FROM {_quote_ident(table)}"), columns, types
            )
            cur.execute(f"SELECT {col_sql} FROM {_quote_ident(table)}")
            target_digest = _combined_row_digest(cur.fetchall(), columns, types)
            out[table] = {"sqlite": source_digest, "postgres": target_digest}
    return out


def build_postgres_parity_manifest(pg_conn: Any) -> dict[str, Any]:
    """Computes the target PostgreSQL 16 parity manifest using an open psycopg connection."""
    with pg_conn.cursor() as cur:
        tables_manifest: dict[str, dict[str, Any]] = {}
        total_rows = 0
        for table in MIGRATION_TABLE_ORDER:
            cur.execute(f"SELECT COUNT(*) FROM {_quote_ident(table)}")
            cnt = int(cur.fetchone()[0])
            total_rows += cnt
            tables_manifest[table] = {"row_count": cnt}

        views_manifest: dict[str, int] = {}
        for view in REQUIRED_OBSERVED_VIEWS:
            cur.execute(f"SELECT COUNT(*) FROM {_quote_ident(view)}")
            views_manifest[view] = int(cur.fetchone()[0])

        cur.execute(
            "SELECT COUNT(*), COALESCE(SUM(amount_delta_pen), 0) FROM v_observed_bankroll_ledger"
        )
        bl_cnt, bl_sum = cur.fetchone()
        cur.execute(
            "SELECT settled_bankroll_pen, available_balance_pen FROM v_observed_bankroll_ledger ORDER BY entry_id DESC LIMIT 1"
        )
        bl_last = cur.fetchone()
        cur.execute(
            """
            SELECT COUNT(*),
                   COALESCE(SUM(COALESCE(net_profit_pen, 0)), 0),
                   COALESCE(SUM(CASE WHEN status <> 'VOID' THEN stake_pen ELSE 0 END), 0)
            FROM v_observed_simulated_bets
            WHERE status IN ('WON', 'LOST', 'PUSH', 'VOID')
            """
        )
        sb_cnt, sb_profit, sb_stakes = cur.fetchone()
        cur.execute("SELECT COUNT(*) FROM v_observed_simulated_bets WHERE status = 'PENDING'")
        sb_pending = int(cur.fetchone()[0])
        cur.execute("SELECT COUNT(*), COALESCE(SUM(amount_delta_pen), 0) FROM parlay_bankroll_ledger")
        p_cnt, p_sum = cur.fetchone()

    return {
        "target_engine": "postgresql16",
        "audited_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "total_rows": total_rows,
        "tables": tables_manifest,
        "observed_views": views_manifest,
        "financial_parity": {
            "observed_bankroll_ledger_rows": int(bl_cnt),
            "observed_bankroll_sum_pen": _q_pen(bl_sum),
            "observed_ending_settled_bankroll_pen": _q_pen(bl_last[0]) if bl_last else "0.0000",
            "observed_ending_available_balance_pen": _q_pen(bl_last[1]) if bl_last else "0.0000",
            "observed_settled_bets_count": int(sb_cnt),
            "observed_pending_bets_count": sb_pending,
            "observed_settled_net_profit_pen": _q_pen(sb_profit),
            "observed_settled_stakes_pen": _q_pen(sb_stakes),
            "parlay_ledger_rows": int(p_cnt),
            "parlay_ledger_sum_pen": _q_pen(p_sum),
        },
    }


def compare_manifests(source: dict[str, Any], target: dict[str, Any]) -> list[str]:
    """
    Compares source (SQLite) and target (PostgreSQL 16) manifests with zero tolerance.
    Returns an empty list on exact cent-level and row-count parity, or a list of mismatches.
    """
    mismatches: list[str] = []

    if int(source["total_rows"]) != int(target["total_rows"]):
        mismatches.append(f"total_rows mismatch: sqlite={source['total_rows']} vs postgres={target['total_rows']}")

    for table in MIGRATION_TABLE_ORDER:
        src_cnt = int(source["tables"][table]["row_count"])
        tgt_cnt = int(target["tables"].get(table, {}).get("row_count", -1))
        if src_cnt != tgt_cnt:
            mismatches.append(f"table {table} row_count mismatch: sqlite={src_cnt} vs postgres={tgt_cnt}")

    # Row contents (canonical digests). Equal counts and financial totals do not prove the rows match: a
    # migrated row with altered non-financial values must fail the parity check too. A digest present on
    # one side only fails closed.
    for table in MIGRATION_TABLE_ORDER:
        src_digest = source["tables"][table].get("content_sha256_canonical")
        tgt_digest = target["tables"].get(table, {}).get("content_sha256_canonical")
        if (src_digest is not None or tgt_digest is not None) and src_digest != tgt_digest:
            mismatches.append(f"table {table} content mismatch: sqlite={src_digest!r} vs postgres={tgt_digest!r}")

    for view in REQUIRED_OBSERVED_VIEWS:
        src_v = int(source["observed_views"][view])
        tgt_v = int(target["observed_views"].get(view, -1))
        if src_v != tgt_v:
            mismatches.append(f"view {view} row_count mismatch: sqlite={src_v} vs postgres={tgt_v}")

    src_fin = source["financial_parity"]
    tgt_fin = target["financial_parity"]
    for key, expected in src_fin.items():
        actual = tgt_fin.get(key)
        if expected != actual:
            mismatches.append(f"financial_parity.{key} mismatch: sqlite={expected!r} vs postgres={actual!r}")

    return mismatches


def _load_psycopg() -> Any:
    try:
        return importlib.import_module("psycopg")
    except ImportError as exc:
        raise MigrationError(
            "psycopg (v3) is required for live PostgreSQL migration. "
            "Install `psycopg[binary]>=3.2` (see infra/docker/requirements-gcp.txt)."
        ) from exc


def migrate_sqlite_to_postgres(
    sqlite_path: Path | str,
    postgres_dsn: str,
    *,
    apply_ddl: bool = True,
    verify_parity: bool = True,
    batch_size: int = 1000,
) -> dict[str, Any]:
    """
    Performs an atomic, fail-closed SQLite -> Cloud SQL PostgreSQL 16 migration.
    Refuses to overwrite a non-empty PostgreSQL target database.
    """
    ddl_violations = validate_postgres_ddl_invariants()
    if ddl_violations:
        raise MigrationError(f"PostgreSQL DDL invariant check failed: {ddl_violations}")

    source_manifest = build_sqlite_audit_manifest(sqlite_path)
    psycopg = _load_psycopg()

    path = Path(sqlite_path).resolve()
    sq_conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    sq_conn.row_factory = sqlite3.Row

    try:
        closing_rows = [
            dict(r)
            for r in sq_conn.execute(
                """
                SELECT game_id, market, selection, line_value, decimal_odds,
                       counterpart_decimal_odds, provider, captured_at
                FROM v_observed_odds_snapshots
                WHERE is_closing_line = 1
                """
            ).fetchall()
        ]
        closing_index = index_closing_rows(closing_rows)
        pred_providers = {
            str(r["prediction_id"]): str(r["odds_provider"])
            for r in sq_conn.execute("SELECT prediction_id, odds_provider FROM predictions").fetchall()
        }

        with psycopg.connect(postgres_dsn, autocommit=False) as pg_conn:
            with pg_conn.cursor() as cur:
                if apply_ddl:
                    cur.execute(load_postgres_ddl())

                # Fail closed if target already contains migrated audit rows
                for check_table in ("games", "predictions", "simulated_bets", "bankroll_ledger"):
                    cur.execute(f"SELECT COUNT(*) FROM {_quote_ident(check_table)}")
                    existing_cnt = int(cur.fetchone()[0])
                    if existing_cnt > 0:
                        raise MigrationError(
                            f"Refusing to migrate into non-empty PostgreSQL table {check_table!r} "
                            f"({existing_cnt} existing rows)."
                        )

                shock_rows_to_insert: list[tuple[Any, ...]] = []

                for table in MIGRATION_TABLE_ORDER:
                    cols = list(source_manifest["tables"][table]["columns"])
                    jsonb_cols = JSONB_COLUMNS_BY_TABLE.get(table, frozenset())
                    extra_cols: list[str] = []
                    if table in ("simulated_bets", "shadow_candidates"):
                        extra_cols = ["clv_raw_pct", "clv_winsorized_pct", "clv_shock_alert"]

                    all_cols = cols + extra_cols
                    col_list_sql = ", ".join(_quote_ident(c) for c in all_cols)
                    placeholders = ", ".join("%s" for _ in all_cols)
                    insert_sql = f"INSERT INTO {_quote_ident(table)} ({col_list_sql}) VALUES ({placeholders})"

                    sq_cur = sq_conn.execute(
                        f"SELECT {', '.join(_quote_ident(c) for c in cols)} FROM {_quote_ident(table)}"
                    )
                    batch: list[tuple[Any, ...]] = []
                    for row in sq_cur:
                        row_dict = dict(row)
                        values: list[Any] = []
                        for col in cols:
                            val = row_dict[col]
                            if col in jsonb_cols:
                                val = _canonical_json(val, table, col)
                            values.append(val)

                        if table in ("simulated_bets", "shadow_candidates"):
                            provider = (
                                pred_providers.get(str(row_dict.get("prediction_id")))
                                if table == "simulated_bets"
                                else row_dict.get("odds_provider")
                            )
                            clv_rec = (
                                compute_bet_clv(row_dict, closing_index, provider)
                                if row_dict.get("status") in ("WON", "LOST", "PUSH")
                                else None
                            )
                            if clv_rec is not None:
                                values.extend(
                                    [
                                        clv_rec["clv_raw_pct"],
                                        clv_rec["clv_winsorized_pct"],
                                        clv_rec["clv_shock_alert"],
                                    ]
                                )
                                if clv_rec["clv_shock_alert"]:
                                    pk_val = str(row_dict["bet_id"] if table == "simulated_bets" else row_dict["shadow_id"])
                                    shock_rows_to_insert.append(
                                        (
                                            f"SHOCK_{table.upper()}_{pk_val}",
                                            pk_val if table == "simulated_bets" else None,
                                            pk_val if table == "shadow_candidates" else None,
                                            str(row_dict["game_id"]),
                                            str(row_dict["market"]),
                                            str(row_dict["selection"]),
                                            clv_rec["clv_raw_pct"],
                                            clv_rec["clv_winsorized_pct"],
                                            clv_rec["shock_direction"],
                                            str(clv_rec["closing_provider"] or "unknown"),
                                            float(clv_rec["line_delta_pts"]),
                                        )
                                    )
                            else:
                                values.extend([None, None, None])

                        batch.append(tuple(values))
                        if len(batch) >= batch_size:
                            cur.executemany(insert_sql, batch)
                            batch.clear()
                    if batch:
                        cur.executemany(insert_sql, batch)

                if shock_rows_to_insert:
                    cur.executemany(
                        """
                        INSERT INTO clv_shock_events (
                            shock_id, bet_id, shadow_id, game_id, market, selection,
                            clv_raw_pct, clv_winsorized_pct, shock_direction,
                            closing_provider, line_delta_pts
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (shock_id) DO NOTHING
                        """,
                        shock_rows_to_insert,
                    )

                for id_table, id_col in IDENTITY_TABLES.items():
                    cur.execute(
                        f"""
                        SELECT setval(
                            pg_get_serial_sequence(%s, %s),
                            COALESCE((SELECT MAX({_quote_ident(id_col)}) FROM {_quote_ident(id_table)}), 1),
                            (SELECT MAX({_quote_ident(id_col)}) IS NOT NULL FROM {_quote_ident(id_table)})
                        )
                        """,
                        (id_table, id_col),
                    )

            target_manifest = build_postgres_parity_manifest(pg_conn)
            mismatches: list[str] = []
            if verify_parity:
                digests = compute_content_digests(
                    sq_conn,
                    pg_conn,
                    {t: list(source_manifest["tables"][t]["columns"]) for t in MIGRATION_TABLE_ORDER},
                )
                for table, pair in digests.items():
                    source_manifest["tables"][table]["content_sha256_canonical"] = pair["sqlite"]
                    target_manifest["tables"].setdefault(table, {})["content_sha256_canonical"] = pair["postgres"]
                mismatches = compare_manifests(source_manifest, target_manifest)
            if mismatches:
                pg_conn.rollback()
                raise ParityMismatchError(mismatches)

            pg_conn.commit()
            return {
                # Without the parity check nothing was verified: never report it as verified.
                "status": "MIGRATED_AND_VERIFIED" if verify_parity else "MIGRATED_UNVERIFIED",
                "parity_ok": bool(verify_parity),
                "clv_shock_events_recorded": len(shock_rows_to_insert),
                "source_manifest": source_manifest,
                "target_manifest": target_manifest,
            }
    finally:
        sq_conn.close()
