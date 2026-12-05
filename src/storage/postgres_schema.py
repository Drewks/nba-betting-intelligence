"""
PostgreSQL 16 Phase 0 schema metadata, DDL loader, and static invariant verifier.

Provides a single source of truth shared between:
- `infra/postgres/001_phase0_foundation.sql` (executed via Cloud Run VPC migration job)
- `src/storage/postgres_migration.py` (zero-downtime SQLite -> PostgreSQL 16 loader & parity verifier)
- `tests/test_phase0_foundation.py` (static SQL invariant & trigger verification)
"""

from __future__ import annotations

import re
from pathlib import Path

POSTGRES_DDL_PATH = Path(__file__).resolve().parents[2] / "infra" / "postgres" / "001_phase0_foundation.sql"

# Strict topological FK order for migrating all 25 core SQLite tables into PostgreSQL 16.
MIGRATION_TABLE_ORDER: tuple[str, ...] = (
    "teams",
    "games",
    "model_versions",
    "run_manifests",
    "odds_snapshots",
    "quarantined_odds",
    "predictions",
    "simulated_bets",
    "decision_log",
    "bankroll_ledger",
    "calibration_logs",
    "agent_execution_log",
    "sniper_alerts",
    "player_prop_picks",
    "team_rosters",
    "injury_status_snapshots",
    "game_boxscores",
    "boxscore_fetch_failures",
    "player_boxscores",
    "schema_migrations",
    "audit_repairs",
    "audit_row_registry",
    "parlay_bets",
    "parlay_bankroll_ledger",
    "shadow_candidates",
)

# Tables whose Postgres rows are strictly append-only via `enforce_append_only()`.
POSTGRES_APPEND_ONLY_TABLES: tuple[str, ...] = (
    "odds_snapshots",
    "quarantined_odds",
    "injury_status_snapshots",
    "game_boxscores",
    "calibration_logs",
    "predictions",
    "decision_log",
    "bankroll_ledger",
    "run_manifests",
    "schema_migrations",
    "audit_repairs",
    "audit_row_registry",
    "parlay_bankroll_ledger",
    "fundamental_forecasts",
    "qualitative_briefs",
    "clv_shock_events",
)

# Tables whose rows may only transition from PENDING -> settled once, using `IS DISTINCT FROM`.
POSTGRES_SETTLE_ONCE_TABLES: dict[str, str] = {
    "simulated_bets": "enforce_bet_settlement_only",
    "parlay_bets": "enforce_parlay_settlement_only",
    "player_prop_picks": "enforce_prop_settlement_only",
    "shadow_candidates": "enforce_shadow_settlement_only",
}

# Identity-backed tables whose PostgreSQL sequences must be advanced via setval() after bulk COPY/INSERT.
IDENTITY_TABLES: dict[str, str] = {
    "bankroll_ledger": "entry_id",
    "audit_repairs": "repair_id",
    "parlay_bankroll_ledger": "entry_id",
}

# Tables containing JSONB columns in PostgreSQL (stored as TEXT in SQLite).
JSONB_COLUMNS_BY_TABLE: dict[str, frozenset[str]] = {
    "teams": frozenset({"source_ids_json"}),
    "model_versions": frozenset({"hyperparameters_json"}),
    "run_manifests": frozenset({"submodel_versions_json", "calibrator_metadata_json", "seeds_json"}),
    "predictions": frozenset({"features_snapshot_json"}),
    "calibration_logs": frozenset({"bins_json"}),
    "agent_execution_log": frozenset({"details_json"}),
    "sniper_alerts": frozenset({"transitions_json"}),
    "game_boxscores": frozenset({"team_stats_json", "players_json"}),
    "schema_migrations": frozenset({"details_json"}),
    "parlay_bets": frozenset({"legs_json"}),
    "fundamental_forecasts": frozenset({"quantiles_json", "shap_drivers_json"}),
    "qualitative_briefs": frozenset({"signals_json", "citations_json", "invalidation_predicates_json"}),
}

REQUIRED_OBSERVED_VIEWS: tuple[str, ...] = (
    "v_observed_odds_snapshots",
    "v_observed_predictions",
    "v_observed_simulated_bets",
    "v_observed_bankroll_ledger",
    "v_observed_games",
)


def load_postgres_ddl(ddl_path: Path = POSTGRES_DDL_PATH) -> str:
    """Reads the canonical Phase 0 PostgreSQL 16 DDL script."""
    return ddl_path.read_text(encoding="utf-8")


def _extract_plpgsql_body(sql_text: str, function_name: str) -> str:
    pattern = re.compile(
        rf"CREATE\s+OR\s+REPLACE\s+FUNCTION\s+{re.escape(function_name)}\s*\(\).*?\$\$(.*?)\$\$;",
        re.IGNORECASE | re.DOTALL,
    )
    match = pattern.search(sql_text)
    if not match:
        raise ValueError(f"PL/pgSQL function {function_name!r} not found in PostgreSQL DDL")
    return match.group(1)


def validate_postgres_ddl_invariants(ddl_text: str | None = None) -> list[str]:
    """
    Statically checks mandatory Phase 0 PostgreSQL 16 invariants.
    Returns a list of violation strings (empty list means all invariants hold).
    """
    sql = load_postgres_ddl() if ddl_text is None else ddl_text
    violations: list[str] = []

    for table in (*MIGRATION_TABLE_ORDER, "settlement_rules", "fundamental_forecasts", "qualitative_briefs", "clv_shock_events"):
        if not re.search(rf"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+{re.escape(table)}\b", sql, re.IGNORECASE):
            violations.append(f"Missing table definition: {table}")

    for view in REQUIRED_OBSERVED_VIEWS:
        if not re.search(rf"CREATE\s+OR\s+REPLACE\s+VIEW\s+{re.escape(view)}\b", sql, re.IGNORECASE):
            violations.append(f"Missing observed view definition: {view}")

    # Verify append-only array covers every required append-only table.
    for table in POSTGRES_APPEND_ONLY_TABLES:
        if f"'{table}'" not in sql:
            violations.append(f"Append-only trigger missing for table: {table}")

    # Verify dual trigger functions exist and use IS DISTINCT FROM (never <> or != inside settlement triggers).
    for fn_name in ("enforce_append_only", *POSTGRES_SETTLE_ONCE_TABLES.values(), "enforce_started_game_temporal_freeze", "enforce_no_backdated_odds_capture"):
        try:
            body = _extract_plpgsql_body(sql, fn_name)
        except ValueError as exc:
            violations.append(str(exc))
            continue
        if fn_name in POSTGRES_SETTLE_ONCE_TABLES.values() or fn_name == "enforce_started_game_temporal_freeze":
            if "IS DISTINCT FROM" not in body.upper():
                violations.append(f"Trigger function {fn_name} must use IS DISTINCT FROM for NULL-safe checks")
            if "<>" in body or "!=" in body:
                violations.append(f"Trigger function {fn_name} uses <> or != instead of IS DISTINCT FROM")

    return violations
