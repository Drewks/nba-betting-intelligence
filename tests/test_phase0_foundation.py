"""Phase 0 Foundation tests: CLV raw/winsorization/shock alerts, Postgres 16 DDL parity, migration audit, Cloud Tasks & Terraform guardrails."""

from __future__ import annotations

import copy
import re
from datetime import datetime, timezone
from pathlib import Path

import pytest

from src.config import CLVGovernorConfig, load_config
from src.evaluation.clv import (
    CLV_GOVERNOR_WINSOR_PCT,
    CLV_SHOCK_ALERT_PCT,
    compute_bet_clv,
    get_recent_clv_governor_factor,
    index_closing_rows,
    summarize_clv,
    winsorize_clv,
)
from src.orchestration.cloud_tasks_scheduler import (
    NBA_GAME_WINDOWS,
    build_idempotent_task_id,
    dispatch_cloud_tasks,
    plan_game_tasks,
)
from src.paper_trading.shadow_ledger import settle_pending_shadow_candidates
from src.storage.db import DatabaseManager
from src.storage.postgres_migration import build_sqlite_audit_manifest, compare_manifests
from src.storage.postgres_schema import (
    MIGRATION_TABLE_ORDER,
    load_postgres_ddl,
    validate_postgres_ddl_invariants,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


# ----------------------------------------------------------------------------
# 1. CLV Raw Preservation, Governor Winsorization & CLV_SHOCK_ALERT
# ----------------------------------------------------------------------------


def test_clv_preserves_adverse_pinnacle_shock_and_emits_alert() -> None:
    """Reproduces the 2026-12-03 -20.30% Pinnacle shock: never nulled, winsorized at -15%, emits CLV_SHOCK_ALERT."""
    # Bet placed at TOR +13.5 @ 1.91; Pinnacle closes at TOR +10.0 @ 1.91 / 1.95 (huge -3.5pt move against bettor -> ~-20% CLV)
    closes = [
        {
            "game_id": "ESPN_SHOCK_1",
            "market": "spread",
            "selection": "AWAY",
            "line_value": 17.5,
            "decimal_odds": 1.91,
            "counterpart_decimal_odds": 1.95,
            "provider": "Pinnacle",
            "captured_at": "2026-12-03T23:58:00Z",
        }
    ]
    bet = {
        "bet_id": "BET_20261203_SHOCK",
        "game_id": "ESPN_SHOCK_1",
        "market": "spread",
        "selection": "AWAY",
        "line_value": 13.5,
        "decimal_odds": 1.91,
    }
    rec = compute_bet_clv(bet, index_closing_rows(closes))
    assert rec is not None
    assert rec["clv_raw_pct"] < -15.0
    assert rec["clv_ev_pct"] == rec["clv_raw_pct"]
    assert rec["clv_winsorized_pct"] == -CLV_GOVERNOR_WINSOR_PCT
    assert rec["clv_shock_alert"] is True
    assert rec["alert_code"] == "CLV_SHOCK_ALERT"
    assert rec["shock_direction"] == "ADVERSE"
    assert rec["is_outlier"] is False  # Real NBA injury/line shock is NOT classified as a data error

    summary = summarize_clv([bet], closes)
    assert summary["mean_clv_raw_pct"] == rec["clv_raw_pct"]
    assert summary["mean_clv_pct"] == rec["clv_raw_pct"]
    assert summary["mean_clv_winsorized_pct"] == -CLV_GOVERNOR_WINSOR_PCT
    assert summary["clv_sample_size"] == 1
    assert summary["clv_outliers_excluded"] == 0
    assert summary["clv_shock_count"] == 1
    assert summary["clv_shock_alerts"][0]["alert_code"] == "CLV_SHOCK_ALERT"
    assert winsorize_clv(-22.5, 15.0) == -15.0
    assert winsorize_clv(22.5, 15.0) == 15.0


def test_clv_governor_winsorizes_shocks_instead_of_dropping_them(tmp_path: Path) -> None:
    """Four -20% adverse closing shocks must NOT blind the CLV governor; they enter at -15% and trigger 0.50 scaling."""
    db = DatabaseManager(tmp_path / "clv_shock_gov.sqlite3")
    with db.connect() as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO model_versions (
                model_version_id, model_family, market, train_start_date, train_end_date,
                trained_at, hyperparameters_json, is_active, approved_by
            ) VALUES ('v9', 'ensemble', 'spread', '2024-10-01', '2026-04-15', '2026-11-27T00:00:00Z', '{}', 1, 'test')
            """
        )
        for idx in range(4):
            gid = f"ESPN_SHOCK_GOV_{idx}"
            pid = f"PRED_SHOCK_{idx}"
            bid = f"BET_SHOCK_{idx}"
            conn.execute(
                """
                INSERT INTO games (
                    game_id, season, matchday_date, game_start_time, home_team, away_team, status,
                    features_available_at, source_provider, ingested_at
                ) VALUES (?, '2026-27', '2026-12-03', '2026-12-04T00:00:00Z', 'SAS', 'TOR', 'FINAL',
                          '2026-12-03T18:00:00Z', 'espn', '2026-12-03T18:00:00Z')
                """,
                (gid,),
            )
            conn.execute(
                """
                INSERT INTO predictions (
                    prediction_id, game_id, market, selection, line_value, model_version_id,
                    raw_probability, calibrated_probability, uncertainty_std, implied_prob_gross,
                    decimal_odds_used, odds_provider, odds_captured_at, ev_unit, ev_pct, emitted_at,
                    features_snapshot_json
                ) VALUES (?, ?, 'spread', 'AWAY', 13.5, 'v9', 0.56, 0.56, 0.03, 0.5236,
                          1.91, 'Pinnacle', '2026-12-03T19:00:00Z', 0.069, 6.9, '2026-12-03T19:00:00Z', '{}')
                """,
                (pid, gid),
            )
            conn.execute(
                """
                INSERT INTO simulated_bets (
                    bet_id, prediction_id, game_id, matchday_date, market, selection, line_value,
                    decimal_odds, estimated_prob, estimated_ev, stake_pen, emitted_at, model_version_id,
                    status, net_profit_pen, bankroll_after_pen, settled_at
                ) VALUES (?, ?, ?, '2026-12-03', 'spread', 'AWAY', 13.5,
                          1.91, 0.56, 0.069, 1.0, '2026-12-03T19:00:00Z', 'v9',
                          'LOST', -1.0, 99.0, '2026-12-04T04:00:00Z')
                """,
                (bid, pid, gid),
            )
            conn.execute(
                """
                INSERT INTO odds_snapshots (
                    odds_id, game_id, provider, market, selection, line_value,
                    decimal_odds, counterpart_decimal_odds, captured_at, is_closing_line, source_type
                ) VALUES (?, ?, 'Pinnacle', 'spread', 'AWAY', 17.5, 1.91, 1.95, '2026-12-03T23:58:00Z', 1, 'OBSERVED')
                """,
                (f"CLOSE_SHOCK_{idx}", gid),
            )

    factor, mean_clv = get_recent_clv_governor_factor(db, risk_config=None, lookback=10)
    assert factor == 0.50
    assert mean_clv == -15.0  # Winsorized symmetrically at -15%, never dropped to None


def test_shadow_settlement_persists_raw_clv_on_large_adverse_move(tmp_path: Path) -> None:
    """Shadow candidate settlement persists raw -20% CLV instead of nulling it out."""
    db = DatabaseManager(tmp_path / "shadow_shock.sqlite3")
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO games (
                game_id, season, matchday_date, game_start_time, home_team, away_team, status,
                home_score, away_score, features_available_at, source_provider, ingested_at, result_recorded_at
            ) VALUES ('ESPN_SHD_SHOCK', '2026-27', '2026-12-03', '2026-12-04T00:00:00Z', 'SAS', 'TOR', 'FINAL',
                      115, 105, '2026-12-03T18:00:00Z', 'espn', '2026-12-03T18:00:00Z', '2026-12-04T04:00:00Z')
            """
        )
        conn.execute(
            """
            INSERT INTO odds_snapshots (
                odds_id, game_id, provider, market, selection, line_value,
                decimal_odds, counterpart_decimal_odds, captured_at, is_closing_line, source_type
            ) VALUES ('ODDS_SHD_CLOSE', 'ESPN_SHD_SHOCK', 'Pinnacle', 'spread', 'AWAY', 17.5,
                      1.91, 1.95, '2026-12-03T23:58:00Z', 1, 'OBSERVED')
            """
        )
        conn.execute(
            """
            INSERT INTO shadow_candidates (
                shadow_id, game_id, matchday_date, market, selection, line_value, model_version_id,
                odds_provider, decimal_odds, raw_probability, calibrated_probability, ev_unit, ev_pct,
                hypothetical_kelly_stake_pen, decision_status, rejection_reason, status, emitted_at, source_type
            ) VALUES ('SHD_SHOCK_1', 'ESPN_SHD_SHOCK', '2026-12-03', 'spread', 'AWAY', 13.5, 'v9',
                      'Pinnacle', 1.91, 0.56, 0.56, 0.069, 6.9, 1.0, 'NO_BET', 'CAP', 'PENDING',
                      '2026-12-03T19:00:00Z', 'OBSERVED')
            """
        )

    settled = settle_pending_shadow_candidates(db)
    assert len(settled) == 1
    assert settled[0]["clv_pct"] is not None and settled[0]["clv_pct"] < -15.0
    assert settled[0]["clv_winsorized_pct"] == -15.0
    assert settled[0]["clv_shock_alert"] is True
    assert settled[0]["alert_code"] == "CLV_SHOCK_ALERT"

    stored = db.fetch_one("SELECT clv_pct FROM shadow_candidates WHERE shadow_id = 'SHD_SHOCK_1'")
    assert stored is not None and stored["clv_pct"] < -15.0


def test_config_loads_clv_governor_winsor_and_shock_bounds() -> None:
    cfg = load_config()
    assert isinstance(cfg.risk.clv_governor, CLVGovernorConfig)
    assert cfg.risk.clv_governor.winsor_limit_pct == CLV_GOVERNOR_WINSOR_PCT
    assert cfg.risk.clv_governor.shock_alert_threshold_pct == CLV_SHOCK_ALERT_PCT


# ----------------------------------------------------------------------------
# 2. PostgreSQL 16 DDL, Dual Immutability Triggers & SQLite Parity
# ----------------------------------------------------------------------------


def test_postgres_ddl_invariants_and_full_sqlite_table_column_parity(tmp_path: Path) -> None:
    """Every SQLite table & column has a matching PostgreSQL 16 definition; all dual triggers use IS DISTINCT FROM."""
    violations = validate_postgres_ddl_invariants()
    assert violations == [], f"PostgreSQL DDL invariant violations: {violations}"

    ddl = load_postgres_ddl()
    db = DatabaseManager(tmp_path / "schema_check.sqlite3")
    with db.connect() as conn:
        sqlite_tables = sorted(
            str(r[0])
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        )
        assert set(sqlite_tables) == set(MIGRATION_TABLE_ORDER)

        for table in sqlite_tables:
            block_match = re.search(
                rf"CREATE\s+TABLE\s+IF\s+NOT\s+EXISTS\s+{re.escape(table)}\s*\((.*?)\);",
                ddl,
                re.IGNORECASE | re.DOTALL,
            )
            assert block_match is not None, f"Missing CREATE TABLE block for {table}"
            block_sql = block_match.group(1)
            sq_cols = [str(r[1]) for r in conn.execute(f'PRAGMA table_info("{table}")').fetchall()]
            for col in sq_cols:
                assert re.search(rf"\b{re.escape(col)}\b", block_sql), (
                    f"Column {table}.{col} missing from infra/postgres/001_phase0_foundation.sql"
                )

    # Verify canonical NBA settlement rules seed distinguishes Q4 (reg-only) vs 2H/FT (OT)
    assert "'NBA_Q4_REG_ONLY', 'default', 'period', 'Q4', FALSE" in ddl
    assert "'NBA_2H_INC_OT', 'pinnacle', 'period', '2H', TRUE" in ddl
    assert "'NBA_PROP_INC_OT_DNP_VOID'" in ddl


# ----------------------------------------------------------------------------
# 3. Migration Audit Manifest & Cent-Exact Parity Verifier
# ----------------------------------------------------------------------------


def test_sqlite_audit_manifest_and_cent_exact_parity_comparison(tmp_path: Path) -> None:
    db_path = tmp_path / "parity.sqlite3"
    db = DatabaseManager(db_path)
    with db.connect() as conn:
        conn.execute(
            """
            INSERT INTO bankroll_ledger (
                timestamp, event_type, reference_bet_id, amount_delta_pen,
                settled_bankroll_pen, pending_exposure_pen, available_balance_pen
            ) VALUES ('2026-11-01T00:00:00Z', 'INITIAL_VIRTUAL_BANKROLL', NULL, 100.0, 100.0, 0.0, 100.0)
            """
        )

    manifest = build_sqlite_audit_manifest(db_path)
    assert manifest["financial_parity"]["observed_bankroll_sum_pen"] == "100.0000"
    assert manifest["financial_parity"]["observed_ending_settled_bankroll_pen"] == "100.0000"
    assert compare_manifests(manifest, copy.deepcopy(manifest)) == []

    # 0.0001 PEN discrepancy must fail closed
    drifted = copy.deepcopy(manifest)
    drifted["financial_parity"]["observed_bankroll_sum_pen"] = "99.9999"
    mismatches = compare_manifests(manifest, drifted)
    assert any("observed_bankroll_sum_pen" in m for m in mismatches)

    # 1-row count drift must fail closed
    row_drifted = copy.deepcopy(manifest)
    row_drifted["tables"]["games"]["row_count"] = 999
    mismatches_rows = compare_manifests(manifest, row_drifted)
    assert any("table games row_count mismatch" in m for m in mismatches_rows)


# ----------------------------------------------------------------------------
# 4. Cloud Tasks Exact-Window Planner & Terraform 1P Guardrails
# ----------------------------------------------------------------------------


def test_cloud_tasks_window_planner_exact_offsets_and_idempotency() -> None:
    games = [
        {
            "game_id": "ESPN_401810999",
            "matchday_date": "2026-12-06",
            "game_start_time": "2026-12-07T01:00:00Z",
            "status": "SCHEDULED",
        },
        {
            "game_id": "ESPN_401810000",
            "matchday_date": "2026-12-05",
            "game_start_time": "2026-12-06T01:00:00Z",
            "status": "FINAL",
        },
    ]
    now = datetime(2026, 12, 5, 20, 0, 0, tzinfo=timezone.utc)
    planned = plan_game_tasks(games, now_utc=now, shadow_mode=True)

    assert len(planned) == len(NBA_GAME_WINDOWS)
    by_window = {t.window_name: t for t in planned}
    assert by_window["T_MINUS_24H"].schedule_time_utc == datetime(2026, 12, 6, 1, 0, 0, tzinfo=timezone.utc)
    assert by_window["T_MINUS_6H"].schedule_time_utc == datetime(2026, 12, 6, 19, 0, 0, tzinfo=timezone.utc)
    assert by_window["T_MINUS_90M"].schedule_time_utc == datetime(2026, 12, 6, 23, 30, 0, tzinfo=timezone.utc)
    assert by_window["T_MINUS_25M"].schedule_time_utc == datetime(2026, 12, 7, 0, 35, 0, tzinfo=timezone.utc)
    assert by_window["T_MINUS_2M"].schedule_time_utc == datetime(2026, 12, 7, 0, 58, 0, tzinfo=timezone.utc)
    assert by_window["T_PLUS_165M"].schedule_time_utc == datetime(2026, 12, 7, 3, 45, 0, tzinfo=timezone.utc)

    # Idempotent task IDs match Cloud Tasks character rules
    tid = build_idempotent_task_id("ESPN/401810999", "T_MINUS_2M", "2026-12-06")
    assert re.fullmatch(r"[A-Za-z0-9_-]+", tid) is not None

    dry = dispatch_cloud_tasks(
        planned,
        project_id="demo-gcp-project",
        region="us-central1",
        queue_name="nba-game-windows",
        worker_base_url="https://nba-worker-demo.a.run.app/",
        oidc_service_account_email="sa-scheduler-invoker@demo-gcp-project.iam.gserviceaccount.com",
        dry_run=True,
    )
    assert dry["dry_run"] is True
    assert dry["planned_count"] == 6
    assert dry["tasks"][0]["target_url"].startswith("https://nba-worker-demo.a.run.app/tasks/window/")


def test_terraform_foundation_enforces_first_party_gcp_and_zero_vpc_connector() -> None:
    tf_dir = REPO_ROOT / "infra" / "terraform"
    tf_files = sorted(tf_dir.glob("*.tf"))
    assert len(tf_files) >= 6
    combined = "\n".join(f.read_text(encoding="utf-8") for f in tf_files)

    # Cost & security invariants from Phase 0 plan
    assert "google_vpc_access_connector" not in combined  # Direct VPC Egress = $0
    assert "ipv4_enabled" in combined and "ipv4_enabled                                  = false" in combined
    assert 'database_version    = "POSTGRES_16"' in combined
    assert 'egress = "PRIVATE_RANGES_ONLY"' in combined
    assert 'name  = "SIMULATION_ONLY"' in combined
    assert "assertion.repository == '${var.github_repository}'" in combined
    # Zero third-party marketplace or non-Google resources in active HCL statements
    active_hcl = "\n".join(
        line.split("#", 1)[0] for line in combined.splitlines()
    ).lower()
    for forbidden in ("marketplace", "anthropic", "openai", "pinecone", "datadog", "supabase"):
        assert forbidden not in active_hcl, f"Forbidden 3P reference {forbidden!r} in Terraform"


@pytest.mark.parametrize("limit", [5.0, 15.0, 25.0])
def test_winsorize_clv_symmetric_bounds(limit: float) -> None:
    assert winsorize_clv(-99.0, limit) == -limit
    assert winsorize_clv(99.0, limit) == limit
    assert winsorize_clv(3.25, limit) == 3.25


def test_migration_cli_dry_run_and_gcs_uri_validation(tmp_path: Path) -> None:
    from scripts.migrate_sqlite_to_postgres import _download_gcs_sqlite, main
    from src.storage.postgres_migration import MigrationError

    db_path = tmp_path / "cli_dry.sqlite3"
    DatabaseManager(db_path)
    out_json = tmp_path / "audit.json"
    rc = main(["--sqlite-path", str(db_path), "--dry-run", "--out-json", str(out_json)])
    assert rc == 0
    assert out_json.is_file()

    with pytest.raises(MigrationError):
        _download_gcs_sqlite("https://not-gcs/bucket/file.gz", tmp_path)
    with pytest.raises(MigrationError):
        _download_gcs_sqlite("gs://bucket-only", tmp_path)

