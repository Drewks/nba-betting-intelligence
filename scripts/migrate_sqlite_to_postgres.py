"""
CLI for Phase 0 zero-downtime SQLite -> Cloud SQL PostgreSQL 16 migration & parity auditing.

Usage:
  # Dry-run audit directly against live production state (`origin/state-live`):
  python scripts/migrate_sqlite_to_postgres.py --from-state-live --dry-run

  # Dry-run audit against a specific local SQLite snapshot:
  python scripts/migrate_sqlite_to_postgres.py --sqlite-path /tmp/db.sqlite3 --dry-run

  # Live atomic cutover inside Cloud Run VPC Job (`nba-db-migrate`):
  python scripts/migrate_sqlite_to_postgres.py --sqlite-path /tmp/db.sqlite3 --postgres-dsn "$POSTGRES_DSN"
"""

from __future__ import annotations

import argparse
import gzip
import importlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from src.storage.postgres_migration import (
    MigrationError,
    ParityMismatchError,
    build_sqlite_audit_manifest,
    migrate_sqlite_to_postgres,
)
from src.storage.postgres_schema import validate_postgres_ddl_invariants


def _extract_state_live(ref: str, dest_dir: Path) -> Path:
    raw_gz = subprocess.check_output(
        ["git", "show", f"{ref}:data/nba_intelligence.sqlite3.gz"],
        stderr=subprocess.PIPE,
    )
    out_path = dest_dir / "state_live.sqlite3"
    out_path.write_bytes(gzip.decompress(raw_gz))
    return out_path


def _download_gcs_sqlite(gcs_uri: str, dest_dir: Path) -> Path:
    if not gcs_uri.startswith("gs://"):
        raise MigrationError(f"Expected gs:// URI, got {gcs_uri!r}")
    bucket_and_blob = gcs_uri[len("gs://") :]
    bucket_name, _, blob_name = bucket_and_blob.partition("/")
    if not bucket_name or not blob_name:
        raise MigrationError(f"Malformed GCS URI: {gcs_uri!r}")
    storage_mod = importlib.import_module("google.cloud.storage")
    client = storage_mod.Client()
    raw_bytes = client.bucket(bucket_name).blob(blob_name).download_as_bytes()
    out_path = dest_dir / "gcs_snapshot.sqlite3"
    if blob_name.endswith(".gz"):
        out_path.write_bytes(gzip.decompress(raw_bytes))
    else:
        out_path.write_bytes(raw_bytes)
    return out_path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Audit and migrate NBA SQLite audit DB to Cloud SQL PostgreSQL 16 with cent-exact parity."
    )
    src_group = parser.add_mutually_exclusive_group(required=True)
    src_group.add_argument("--sqlite-path", type=Path, help="Path to source SQLite database file.")
    src_group.add_argument(
        "--from-state-live",
        action="store_true",
        help="Extract data/nba_intelligence.sqlite3.gz from git ref (default: origin/state-live).",
    )
    src_group.add_argument(
        "--gcs-uri",
        type=str,
        default="",
        help="Download .sqlite3 or .sqlite3.gz snapshot directly from GCS Bronze (gs://bucket/path).",
    )
    parser.add_argument("--git-ref", default="origin/state-live", help="Git ref when using --from-state-live.")
    parser.add_argument("--postgres-dsn", default=os.environ.get("POSTGRES_DSN", ""), help="Target PostgreSQL 16 DSN.")
    parser.add_argument("--dry-run", action="store_true", help="Audit source DB & PostgreSQL DDL without writing.")
    parser.add_argument("--skip-ddl", action="store_true", help="Do not apply 001_phase0_foundation.sql before loading.")
    parser.add_argument("--out-json", type=Path, default=None, help="Optional path to write JSON audit report.")
    args = parser.parse_args(argv)

    ddl_violations = validate_postgres_ddl_invariants()
    if ddl_violations:
        print(json.dumps({"status": "DDL_INVARIANT_FAILED", "violations": ddl_violations}, indent=2), file=sys.stderr)
        return 2

    with tempfile.TemporaryDirectory() as tmpdir:
        if args.from_state_live:
            sqlite_path = _extract_state_live(args.git_ref, Path(tmpdir))
        elif args.gcs_uri:
            sqlite_path = _download_gcs_sqlite(args.gcs_uri, Path(tmpdir))
        else:
            sqlite_path = args.sqlite_path
        try:
            result: dict[str, Any]
            if args.dry_run:
                manifest = build_sqlite_audit_manifest(sqlite_path)
                result = {
                    "status": "DRY_RUN_OK",
                    "ddl_invariants_ok": True,
                    "source_manifest": manifest,
                }
            else:
                if not args.postgres_dsn:
                    parser.error("--postgres-dsn (or POSTGRES_DSN env var) is required unless --dry-run is set.")
                result = migrate_sqlite_to_postgres(
                    sqlite_path,
                    args.postgres_dsn,
                    apply_ddl=not args.skip_ddl,
                    verify_parity=True,
                )
        except (MigrationError, ParityMismatchError) as exc:
            print(json.dumps({"status": "FAILED", "error": str(exc)}, indent=2), file=sys.stderr)
            return 1

    rendered = json.dumps(result, indent=2, ensure_ascii=False)
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
