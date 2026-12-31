"""
Fixes for the review findings on the Phase 0 GCP foundation (PR #65).

1. (P1, security) The Workload Identity Federation provider only checked the repository, so a
   workflow_dispatch run from any branch could obtain the deployer identity.
2. (P1) The worker image started the migration CLI's `--help` and exited: Cloud Run served none of the
   Cloud Scheduler / Cloud Tasks endpoints configured in Terraform.
3. (P2) Migration parity compared row counts and financial totals only, never row contents.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import threading
from typing import Any
import urllib.error
import urllib.request

import pytest

from src.orchestration import worker_app
from src.orchestration.cloud_tasks_scheduler import NBA_GAME_WINDOWS

REPO_ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 31, 14, 0, tzinfo=timezone.utc)


# ----------------------------------------------------------------------------
# 1. OIDC trust restricted to the deploy workflow on the protected branch
# ----------------------------------------------------------------------------


def test_workload_identity_provider_only_trusts_the_deploy_workflow_on_main() -> None:
    iam = (REPO_ROOT / "infra" / "terraform" / "compute_and_iam.tf").read_text(encoding="utf-8")
    variables = (REPO_ROOT / "infra" / "terraform" / "variables.tf").read_text(encoding="utf-8")
    condition = next(line for line in iam.splitlines() if line.strip().startswith("attribute_condition"))
    assert "assertion.repository == '${var.github_repository}'" in condition
    assert "assertion.ref == '${var.github_deploy_ref}'" in condition
    assert "assertion.workflow_ref == '${var.github_repository}/${var.github_deploy_workflow}@${var.github_deploy_ref}'" in condition
    assert '"attribute.workflow_ref" = "assertion.workflow_ref"' in iam
    assert 'default     = "refs/heads/main"' in variables
    assert 'default     = ".github/workflows/gcp_phase0_deploy.yml"' in variables
    # The workflow the condition names exists. Other workflows also mint OIDC tokens (GitHub Pages deploys),
    # which is why the condition pins the exact workflow and ref instead of the repository alone.
    assert (REPO_ROOT / ".github" / "workflows" / "gcp_phase0_deploy.yml").is_file()


# ----------------------------------------------------------------------------
# 2. The worker serves the endpoints Terraform configures
# ----------------------------------------------------------------------------


def test_worker_image_starts_the_http_worker_and_migration_args_are_options_only() -> None:
    dockerfile = (REPO_ROOT / "infra" / "docker" / "Dockerfile.worker").read_text(encoding="utf-8")
    assert 'CMD ["python", "-m", "src.orchestration.worker_app"]' in dockerfile
    assert "--help" not in dockerfile
    deploy = (REPO_ROOT / ".github" / "workflows" / "gcp_phase0_deploy.yml").read_text(encoding="utf-8")
    # The job's Terraform command already runs the script: --args must not repeat it.
    assert '--args="scripts/' not in deploy


def test_every_terraform_and_cloud_tasks_endpoint_is_served() -> None:
    tf = (REPO_ROOT / "infra" / "terraform" / "orchestration.tf").read_text(encoding="utf-8")
    scheduler_paths = {p for p in ("/tasks/daily-discovery", "/tasks/nightly-settlement", "/tasks/weekly-retrain") if p in tf}
    assert len(scheduler_paths) == 3
    served = {worker_app.DISCOVERY_PATH, *worker_app.SHADOW_CYCLE_PATHS, *worker_app.WINDOW_PATHS}
    assert scheduler_paths <= served
    assert {spec.endpoint_path for spec in NBA_GAME_WINDOWS} <= served


def test_window_endpoints_acknowledge_shadow_windows_and_validate_payloads() -> None:
    spec = NBA_GAME_WINDOWS[2]
    payload = {"game_id": "G1", "window_name": spec.name, "game_start_time": "2027-01-01T00:00:00Z"}
    status, body = worker_app.handle_request("POST", spec.endpoint_path, json.dumps(payload).encode(), env={})
    assert status == 202 and body["status"] == worker_app.SHADOW_STATUS and body["window_name"] == spec.name
    assert worker_app.handle_request("POST", spec.endpoint_path, b'{"game_id": "G1"}', env={})[0] == 400
    wrong = json.dumps({**payload, "window_name": NBA_GAME_WINDOWS[0].name}).encode()
    assert worker_app.handle_request("POST", spec.endpoint_path, wrong, env={})[0] == 400
    assert worker_app.handle_request("POST", spec.endpoint_path, b"not json", env={})[0] == 400
    assert worker_app.handle_request("POST", "/tasks/unknown", b"{}", env={})[0] == 404
    assert worker_app.handle_request("POST", "/tasks/nightly-settlement", b'{"cycle": "nightly_settlement"}', env={})[0] == 202


def _slate(date_str: str) -> list[dict[str, Any]]:
    if date_str == "2026-12-31":
        return [
            {"game_id": "G_EVE", "matchday_date": "2026-12-31", "game_start_time": "2027-01-01T00:00:00Z", "status": "SCHEDULED"},
            {"game_id": "G_DONE", "matchday_date": "2026-12-31", "game_start_time": "2026-12-31T01:00:00Z", "status": "FINAL"},
        ]
    return []


def test_daily_discovery_plans_cloud_tasks_and_only_dispatches_when_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    status, body = worker_app.handle_request("POST", "/tasks/daily-discovery", b'{"cycle": "daily_discovery"}',
                                             host="nba-worker-abc.a.run.app", now=NOW, fetch_games=_slate, env={})
    assert status == 200 and body["status"] == "PLANNED_DRY_RUN"
    assert body["dates"] == ["2026-12-31", "2027-01-01"]  # 09:00 ET on Dec 31
    assert body["games_found"] == 2
    # The FINAL game is ignored; of the scheduled game's 6 windows, T-24h (00:00 UTC today) has passed.
    assert body["planned_count"] == 5
    assert body["created_count"] == 0

    calls: list[dict[str, Any]] = []

    def fake_dispatch(tasks: list[Any], **kwargs: Any) -> dict[str, Any]:
        calls.append({"n": len(tasks), **kwargs})
        return {"planned_count": len(tasks), "created_count": len(tasks), "deduplicated_count": 0}

    monkeypatch.setattr(worker_app, "dispatch_cloud_tasks", fake_dispatch)
    env = {"NBA_TASKS_DISPATCH_ENABLED": "true", "GCP_PROJECT_ID": "p", "GCP_REGION": "us-central1",
           "CLOUD_TASKS_QUEUE": "nba-game-windows", "TASKS_INVOKER_SERVICE_ACCOUNT": "sa@p.iam.gserviceaccount.com"}
    status, body = worker_app.handle_request("POST", "/tasks/daily-discovery", b"{}", host="nba-worker-abc.a.run.app",
                                             now=NOW, fetch_games=_slate, env=env)
    assert status == 200 and body["status"] == "DISPATCHED" and body["created_count"] == 5
    assert calls[-1]["dry_run"] is False and calls[-1]["worker_base_url"] == "https://nba-worker-abc.a.run.app"
    # Missing queue settings never dispatch, even when enabled.
    status, body = worker_app.handle_request("POST", "/tasks/daily-discovery", b"{}", host=None, now=NOW,
                                             fetch_games=_slate, env={**env, "TASKS_INVOKER_SERVICE_ACCOUNT": ""})
    assert body["status"] == "PLANNED_DRY_RUN" and calls[-1]["dry_run"] is True


def test_daily_discovery_reports_a_failed_slate_fetch() -> None:
    def broken(_date: str) -> list[dict[str, Any]]:
        raise RuntimeError("ESPN unreachable")

    status, body = worker_app.handle_request("POST", "/tasks/daily-discovery", b"{}", now=NOW, fetch_games=broken, env={})
    assert status == 502 and body["status"] == "DISCOVERY_FAILED" and len(body["errors"]) == 2


def test_the_http_server_answers_health_and_window_requests() -> None:
    server = worker_app.build_server(0, bind="127.0.0.1")
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=5) as resp:
            assert resp.status == 200 and json.loads(resp.read())["status"] == "ok"
        spec = NBA_GAME_WINDOWS[-1]
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}{spec.endpoint_path}",
            data=json.dumps({"game_id": "G1", "window_name": spec.name}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            assert resp.status == 202 and json.loads(resp.read())["status"] == worker_app.SHADOW_STATUS
        with pytest.raises(urllib.error.HTTPError) as missing:
            urllib.request.urlopen(f"http://127.0.0.1:{port}/nope", timeout=5)
        assert missing.value.code == 404
    finally:
        server.shutdown()
        server.server_close()


# ----------------------------------------------------------------------------
# 3. Migration parity compares row contents, not only counts and financial totals
# ----------------------------------------------------------------------------


def test_canonical_cells_agree_across_sqlite_and_postgres_representations() -> None:
    from datetime import date
    from decimal import Decimal

    from src.storage.postgres_migration import canonical_cell

    # NUMERIC(14,4): the float SQLite stores and the Decimal PostgreSQL returns after rounding.
    assert canonical_cell(1.04550001, "numeric", 4) == canonical_cell(Decimal("1.0455"), "numeric", 4) == "1.0455"
    assert canonical_cell(-0.00001, "numeric", 4) == "0.0000"
    # TIMESTAMPTZ: ISO text vs an aware datetime.
    assert canonical_cell("2026-12-02T13:06:59Z", "timestamp with time zone") == canonical_cell(
        datetime(2026, 12, 2, 13, 6, 59, tzinfo=timezone.utc), "timestamp with time zone"
    )
    # DATE, BOOLEAN, DOUBLE PRECISION, JSONB (NULL is written as {} by the migration).
    assert canonical_cell("2026-12-02", "date") == canonical_cell(date(2026, 12, 2), "date")
    assert canonical_cell(1, "boolean") is True and canonical_cell(0, "boolean") is False
    assert canonical_cell(0.1, "double precision") == canonical_cell(0.1, "double precision") == "0.1"
    assert canonical_cell('{"b": 1, "a": [2]}', "jsonb") == canonical_cell({"a": [2], "b": 1}, "jsonb")
    assert canonical_cell(None, "jsonb") == canonical_cell({}, "jsonb")
    # JSONB stores numbers as numeric: -0.0 comes back as 0.0 and 1e+20 as 100000000000000000000.
    assert canonical_cell('{"rest_diff": -0.0, "big": 1e+20, "n": 2}', "jsonb") == canonical_cell(
        {"rest_diff": 0.0, "big": 100000000000000000000, "n": 2.0}, "jsonb"
    )
    assert canonical_cell('{"x": "0"}', "jsonb") != canonical_cell({"x": 0}, "jsonb")  # a string is not a number
    # A value that cannot be read in the target type stays distinct instead of matching by accident.
    assert canonical_cell("not-a-time", "timestamp with time zone") != canonical_cell(
        datetime(2026, 12, 2, tzinfo=timezone.utc), "timestamp with time zone"
    )


def test_compare_manifests_fails_on_content_drift_with_equal_counts_and_totals(tmp_path: Path) -> None:
    import copy

    from src.storage.db import DatabaseManager
    from src.storage.postgres_migration import build_sqlite_audit_manifest, compare_manifests

    db_path = tmp_path / "content.sqlite3"
    DatabaseManager(db_path)
    manifest = build_sqlite_audit_manifest(db_path)
    source = copy.deepcopy(manifest)
    target = copy.deepcopy(manifest)
    for side, digest in ((source, "aaa"), (target, "aaa")):
        side["tables"]["games"]["content_sha256_canonical"] = digest
    assert compare_manifests(source, target) == []
    target["tables"]["games"]["content_sha256_canonical"] = "bbb"  # same counts and totals, different rows
    assert any("table games content mismatch" in m for m in compare_manifests(source, target))
    del target["tables"]["games"]["content_sha256_canonical"]  # a digest on one side only fails closed
    assert any("table games content mismatch" in m for m in compare_manifests(source, target))


@pytest.mark.skipif(not __import__("os").environ.get("NBA_TEST_POSTGRES_DSN"), reason="needs a PostgreSQL 16 test server")
def test_live_migration_verifies_contents_against_postgres(tmp_path: Path) -> None:
    """Runs only with NBA_TEST_POSTGRES_DSN (an empty, disposable database) and psycopg installed."""
    import os
    import sqlite3

    psycopg = pytest.importorskip("psycopg")
    from src.storage.db import DatabaseManager
    from src.storage.postgres_migration import compute_content_digests, migrate_sqlite_to_postgres
    from tests.helpers import _seed_sample_game_and_prediction

    db_path = tmp_path / "migrate.sqlite3"
    _seed_sample_game_and_prediction(DatabaseManager(db_path), "G_PG_01")
    dsn = os.environ["NBA_TEST_POSTGRES_DSN"]
    report = migrate_sqlite_to_postgres(db_path, dsn)
    assert report["status"] == "MIGRATED_AND_VERIFIED"
    assert report["target_manifest"]["tables"]["predictions"]["content_sha256_canonical"] == (
        report["source_manifest"]["tables"]["predictions"]["content_sha256_canonical"]
    )
    # Alter a non-financial value (model_versions has no append-only trigger): counts and financial
    # totals still agree, the content digest does not.
    with psycopg.connect(dsn, autocommit=True) as pg_conn:
        sq_conn = sqlite3.connect(db_path)
        try:
            columns = [r[1] for r in sq_conn.execute("PRAGMA table_info(model_versions)")]
            before = compute_content_digests(sq_conn, pg_conn, {"model_versions": columns})["model_versions"]
            pg_conn.execute("UPDATE model_versions SET approved_by = 'tampered' WHERE model_version_id = 'model_c_test_v1'")
            after = compute_content_digests(sq_conn, pg_conn, {"model_versions": columns})["model_versions"]
        finally:
            sq_conn.close()
    assert before["sqlite"] == before["postgres"]
    assert after["sqlite"] != after["postgres"]
