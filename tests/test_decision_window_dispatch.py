"""
Decision windows dispatched by the closing-capture loop (`plan_decision_window`).

In December 2026 GitHub fired the main cycle's crons 2-23 h late (median 5-9 h per cron). The cron-bound
windows therefore landed at random times relative to tip-off: on 2026-12-14 an 11-game slate was last
decided 18-21 h before tip with a stale injury report, and only 17 of 52 sniper runs fell inside any
game's T-2 h / T-30 m window. The loop now places the windows relative to each game's start.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from src.ingestion.closing_capture import (
    DISPATCH_GUARD_MINUTES,
    MORNING_COOLDOWN_MINUTES,
    SNIPER_COOLDOWN_MINUTES,
    last_pregame_decision_at,
    plan_decision_window,
)
from src.storage.db import DatabaseManager

NOW = datetime(2026, 12, 30, 15, 0, tzinfo=timezone.utc)


def _ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _db(tmp_path: Path) -> DatabaseManager:
    return DatabaseManager(tmp_path / "windows.sqlite3")


def _game(db: DatabaseManager, game_id: str, start: datetime, status: str = "SCHEDULED") -> None:
    db.execute_insert(
        """
        INSERT INTO games (
            game_id, season, matchday_date, game_start_time, home_team, away_team,
            status, features_available_at, source_provider, ingested_at
        ) VALUES (?, '2026-27', ?, ?, 'DET', 'MEM', ?, ?, 'espn', ?)
        """,
        (game_id, start.strftime("%Y-%m-%d"), _ts(start), status, _ts(NOW - timedelta(days=2)), _ts(NOW - timedelta(days=2))),
    )


def _manifest(db: DatabaseManager, created_at: datetime, mode: str = "pregame") -> None:
    db.execute_insert(
        """
        INSERT INTO run_manifests (
            run_id, commit_sha, model_version_id, ensemble_version, submodel_versions_json, config_hash,
            config_version, calibrator_metadata_json, seeds_json, data_cutoff_utc, notes, created_at
        ) VALUES (?, 'sha', 'model_f_ensemble_v9', 'model_f_ensemble_v9', '{}', 'hash', 'v9', '{}', '{}', ?, ?, ?)
        """,
        (f"RUN_{_ts(created_at)}_{mode}", _ts(created_at), f"mode={mode};totals_fallback=False", _ts(created_at)),
    )


def test_sniper_is_due_when_a_game_starts_within_two_hours(tmp_path: Path) -> None:
    db = _db(tmp_path)
    _game(db, "G1", NOW + timedelta(minutes=90))
    assert plan_decision_window(db, NOW) == "sniper"
    # The last pre-game decision is recent: no new window yet.
    _manifest(db, NOW - timedelta(minutes=SNIPER_COOLDOWN_MINUTES - 5))
    assert plan_decision_window(db, NOW) is None
    # A settle-only cycle does not count as a decision.
    db2 = DatabaseManager(tmp_path / "settle_only.sqlite3")
    _game(db2, "G1", NOW + timedelta(minutes=90))
    _manifest(db2, NOW - timedelta(minutes=20), mode="settle_and_calibrate")
    assert plan_decision_window(db2, NOW) == "sniper"


@pytest.mark.parametrize(
    ("lead_minutes", "expected"),
    [(30, None), (45, None), (46, "sniper"), (120, "sniper"), (121, None), (300, None), (481, "morning"), (720, "morning"), (721, None)],
)
def test_window_bounds(tmp_path: Path, lead_minutes: int, expected: str | None) -> None:
    db = _db(tmp_path)
    _game(db, "G1", NOW + timedelta(minutes=lead_minutes))
    assert plan_decision_window(db, NOW) == expected


def test_morning_needs_the_first_game_eight_to_twelve_hours_ahead_and_no_recent_decision(tmp_path: Path) -> None:
    db = _db(tmp_path)
    _game(db, "G1", NOW + timedelta(hours=10))
    _game(db, "G2", NOW + timedelta(hours=11))
    _manifest(db, NOW - timedelta(minutes=MORNING_COOLDOWN_MINUTES + 30))
    assert plan_decision_window(db, NOW) == "morning"
    _manifest(db, NOW - timedelta(hours=2))
    assert plan_decision_window(db, NOW) is None


def test_no_dispatch_while_any_main_cycle_was_created_recently(tmp_path: Path) -> None:
    """A main cycle that fails before saving its manifest must not be re-dispatched every 15 minutes."""
    db = _db(tmp_path)
    _game(db, "G1", NOW + timedelta(minutes=90))
    assert plan_decision_window(db, NOW, NOW - timedelta(minutes=DISPATCH_GUARD_MINUTES - 1)) is None
    assert plan_decision_window(db, NOW, NOW - timedelta(minutes=DISPATCH_GUARD_MINUTES + 1)) == "sniper"


def test_started_and_final_games_are_ignored(tmp_path: Path) -> None:
    db = _db(tmp_path)
    _game(db, "G_DONE", NOW + timedelta(minutes=90), status="FINAL")
    _game(db, "G_STARTED", NOW - timedelta(minutes=10))
    assert plan_decision_window(db, NOW) is None
    assert last_pregame_decision_at(db) is None


def test_a_day_of_loop_iterations_dispatches_one_morning_and_one_sniper_per_wave(tmp_path: Path) -> None:
    """Replays a 00:00 / 03:00 UTC slate with the loop's 15-minute cadence and a 5-minute main cycle."""
    db = _db(tmp_path)
    first_wave = datetime(2026, 12, 31, 0, 0, tzinfo=timezone.utc)
    for i in range(4):
        _game(db, f"W1_{i}", first_wave + timedelta(minutes=30 * (i % 2)))
    for i in range(3):
        _game(db, f"W2_{i}", first_wave + timedelta(hours=3))
    dispatched: list[tuple[str, str]] = []
    last_run: datetime | None = None
    t = datetime(2026, 12, 30, 10, 0, tzinfo=timezone.utc)
    while t < first_wave + timedelta(hours=3):
        window = plan_decision_window(db, t, last_run)
        if window is not None:
            dispatched.append((window, t.strftime("%H:%M")))
            last_run = t
            _manifest(db, t + timedelta(minutes=5))
        t += timedelta(minutes=15)
    # One morning window 12 h before the first game, one sniper per wave of tip-offs (00:00 and 00:30 are
    # one wave), each at T-120 min.
    assert dispatched == [("morning", "12:00"), ("sniper", "22:00"), ("sniper", "01:00")]
