"""
Regressions for the errors found in the December 2026 runs (audit of 2026-12-30). The decision windows
dispatched by the closing-capture loop (crons fired 2-23 h late) are covered in
tests/test_decision_window_dispatch.py.

1. Daily settlement summary sent two or three times per night: delayed crons routed two runs of one night
   to the settlement window 40-60 min apart (48 summaries for 29 matchdays).
2. Sportradar refused the key (HTTP 403 on all 165 runs), was still called twice per run and was reported
   as CONFIGURED_RATE_LIMITED.
3. Steam compared a soft book's opening price with Pinnacle's latest one: false adverse/confirming moves
   modulated 154 of 1,490 V9 moneyline model weights and caused 29 false steam-gate hits.
4. The daily report mixed decision cycles (Top 10 from one cycle, NO_BET sample from the earliest one).
5. A quote re-decided in a later cycle reused the first cycle's prediction id, so 15% of V9 decisions had no
   prediction row with their inputs; the shadow ledger must still count one signal per quote, and it
   reported 0 recorded signals on every run.
6. Dates without NBA games were logged as ingestion failures (37 warnings).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import scripts.run_automated_scheduler as scheduler_mod
from scripts.run_automated_scheduler import NBADailyScheduler


class _FakeBot:
    is_live = True

    def __init__(self) -> None:
        self.sent: list[str] = []

    def format_daily_settlement_report(self, **kwargs: Any) -> str:
        bets = kwargs.get("settled_bets") or []
        return f"RESUMEN {kwargs.get('matchday_date')} bets={[b['bet_id'] for b in bets]}"

    def send_raw_message(self, text: str) -> bool:
        self.sent.append(text)
        return True


def test_settlement_summary_is_sent_once_per_matchday_and_content(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(scheduler_mod, "run_incremental_cloud_cycle", lambda **_kwargs: {})
    sched = NBADailyScheduler(db_path=tmp_path / "s.sqlite3", alert_state_path=tmp_path / "alerts.json")
    bot = _FakeBot()
    sched.bot = bot  # type: ignore[assignment]

    settled: list[dict[str, Any]] = []
    real_fetch_all = sched.db.fetch_all

    def fetch_all(sql: str, params: Any = ()) -> list[dict[str, Any]]:
        if "FROM simulated_bets" in sql and "settled_at >=" in sql:
            return list(settled)
        return real_fetch_all(sql, params)

    monkeypatch.setattr(sched.db, "fetch_all", fetch_all)

    sched.execute_nightly_settlement_cycle()
    sched.execute_nightly_settlement_cycle()  # second delayed cron the same night, nothing new settled
    assert len(bot.sent) == 1

    settled.append({"bet_id": "BET_1", "game_id": "G", "market": "moneyline", "selection": "HOME",
                    "decimal_odds": 1.9, "stake_pen": 1.0, "status": "WON", "net_profit_pen": 0.9,
                    "settled_at": "2026-12-30T06:00:00Z"})
    sched.execute_nightly_settlement_cycle()  # a later run settled a new selection: updated summary
    sched.execute_nightly_settlement_cycle()
    assert len(bot.sent) == 2
    assert "BET_1" in bot.sent[1]


def test_sportradar_forbidden_key_is_reported_as_auth_failure_and_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    """Every December call returned 403; the adapter called both endpoints and reported a rate limit."""
    import io
    import urllib.error

    from src.ingestion import sportradar as sr_mod

    calls: list[str] = []

    def forbidden(req: Any, timeout: float = 0) -> Any:
        calls.append(req.full_url)
        raise urllib.error.HTTPError(req.full_url, 403, "HTTP Forbidden", {}, io.BytesIO(b""))  # type: ignore[arg-type]

    monkeypatch.setattr(sr_mod.urllib.request, "urlopen", forbidden)
    monkeypatch.setattr(sr_mod.SportradarAdapter, "_CACHED_CONTEXT", None)
    ctx = sr_mod.SportradarAdapter(api_key="x" * 24, synergy_enabled=True).fetch_league_intelligence_context()
    assert ctx["status"] == "AUTH_FORBIDDEN_HTTP_403"
    assert len(calls) == 1  # standings and Synergy are not called with a refused key
    monkeypatch.setattr(sr_mod.SportradarAdapter, "_CACHED_CONTEXT", None)


def _steam_quote(provider: str, dec: float, cp: float, ts: str) -> dict[str, Any]:
    return {"provider": provider, "market": "moneyline", "selection": "AWAY", "line_value": None,
            "decimal_odds": dec, "counterpart_decimal_odds": cp, "captured_at": ts}


def test_steam_is_one_books_own_move_not_a_soft_open_against_a_sharp_latest() -> None:
    """CHI @ ATL 2026-12-30 04:15Z: Te Apuesto's 00:11 price vs Pinnacle's latest read as -3.7 pt adverse steam."""
    from src.prediction.ev_calculator import compute_line_steam

    rows = [
        _steam_quote("Te Apuesto Perú [LIVE_API]", 2.40, 1.49, "2026-12-29T00:11:12Z"),
        _steam_quote("1xBet (Best of 18 books)", 2.62, 1.51, "2026-12-29T00:11:14Z"),
        _steam_quote("Pinnacle [LIVE_API]", 2.84, 1.4695, "2026-12-29T04:14:00Z"),
        _steam_quote("Pinnacle [LIVE_API]", 2.84, 1.4695, "2026-12-29T04:15:51Z"),
    ]
    assert compute_line_steam(rows)[("moneyline", "AWAY")]["steam_delta"] == 0.0

    moved = rows[:1] + [
        _steam_quote("Pinnacle [LIVE_API]", 2.84, 1.4695, "2026-12-29T04:14:00Z"),
        _steam_quote("Pinnacle [LIVE_API]", 2.67, 1.5208, "2026-12-29T04:54:42Z"),
    ]
    steam = compute_line_steam(moved)[("moneyline", "AWAY")]
    assert 0.02 < steam["steam_delta"] < 0.025  # Pinnacle's own fair price 0.336 -> 0.359 toward CHI
    assert steam["n_snapshots"] == 2.0


def test_daily_report_top10_uses_each_games_latest_cycle_and_latest_decisions(tmp_path: Path) -> None:
    """2026-12-30: the Top 10 showed CHI @ ATL at +2.52% (04:54 quote) next to its 04:15 decision at 1.88%."""
    from src.reporting.daily_report import generate_daily_report
    from src.storage.db import DatabaseManager
    from tests.helpers import _seed_sample_game_and_prediction

    db = DatabaseManager(tmp_path / "report.sqlite3")
    _seed_sample_game_and_prediction(db, "G_TEST_01")  # 20:00 cycle, EV +9.20%
    db.execute_insert(
        """
        INSERT INTO predictions (
            prediction_id, game_id, market, selection, line_value, model_version_id,
            raw_probability, calibrated_probability, uncertainty_std, implied_prob_gross,
            implied_prob_fair, bookmaker_overround, decimal_odds_used, odds_provider,
            odds_captured_at, ev_unit, ev_pct, emitted_at, features_snapshot_json
        ) VALUES (
            'PRED_G_TEST_01_LATER', 'G_TEST_01', 'moneyline', 'HOME', NULL, 'model_c_test_v1',
            0.50, 0.50, 0.05, 0.5263, 0.505, 0.045, 1.90, 'TestBook',
            '2026-10-20T21:00:00Z', -0.05, -5.0, '2026-10-20T21:30:00Z', '{}'
        )
        """
    )
    for decision_id, emitted, ev in (("D_EARLY", "2026-10-20T20:00:00Z", 9.2), ("D_LATE", "2026-10-20T21:30:00Z", -5.0)):
        db.execute_insert(
            """
            INSERT INTO decision_log (
                decision_id, game_id, matchday_date, market, selection, decision_type, reason_code,
                reason_detail, ev_pct, emitted_at, model_version_id
            ) VALUES (?, 'G_TEST_01', '2026-10-20', 'moneyline', 'HOME', 'NO_BET', 'EV_BELOW_THRESHOLD', ?, ?, ?, 'model_c_test_v1')
            """,
            (decision_id, f"EV {ev:.2f}% at {emitted}", ev, emitted),
        )

    md = generate_daily_report(db, "2026-10-20")
    top_rows = [ln for ln in md.splitlines() if ln.startswith("| `MIA @ BOS`")]
    assert len(top_rows) == 1 and "-5.00%" in top_rows[0]  # only the 21:30 cycle, not the stale +9.20%
    nobet = [ln for ln in md.splitlines() if ln.startswith("- `G_TEST_01`")]
    assert "21:30:00Z" in nobet[0]  # latest decision first


def test_a_quote_re_decided_in_a_later_cycle_is_one_shadow_signal(tmp_path: Path) -> None:
    """Each decision now has its own prediction id; the shadow ledger still counts one 1u signal per quote."""
    from src.paper_trading.shadow_ledger import record_shadow_slate
    from src.storage.db import DatabaseManager
    from tests.helpers import _seed_sample_game_and_prediction

    db = DatabaseManager(tmp_path / "shadow.sqlite3")
    _seed_sample_game_and_prediction(db, "G_TEST_01")
    quote_id = "PRED_model_f_ensemble_v9_ODDS_G_TEST_01_ML_HOME_2026-10-20T19:00:00Z"
    base = {
        "game_id": "G_TEST_01", "market": "moneyline", "selection": "HOME", "line_value": None,
        "ev_unit": 0.03, "ev_pct": 3.0, "decimal_odds_used": 2.10, "odds_provider": "Pinnacle [LIVE_API]",
        "estimated_probability": 0.49, "raw_model_probability": 0.52, "model_version_id": "model_f_ensemble_v9",
        "quote_prediction_id": quote_id,
    }
    kwargs = dict(placed_bets=[], no_bet_decisions=[], bankroll_pen=97.85, kelly_fraction=0.25, max_bankroll_fraction=0.10)
    first = record_shadow_slate(db, "2026-10-20", [{**base, "prediction_id": f"{quote_id}_20261020T190500Z",
                                                    "emitted_at": "2026-10-20T19:05:00Z"}], **kwargs)  # type: ignore[arg-type]
    again = record_shadow_slate(db, "2026-10-20", [{**base, "prediction_id": f"{quote_id}_20261020T201500Z",
                                                    "emitted_at": "2026-10-20T20:15:00Z", "ev_unit": 0.025}], **kwargs)  # type: ignore[arg-type]
    rows = db.fetch_all("SELECT shadow_id, prediction_id FROM shadow_candidates")
    assert (first, again) == (1, 0)
    assert rows == [{"shadow_id": f"SHD_{quote_id}", "prediction_id": f"{quote_id}_20261020T190500Z"}]


def test_a_date_without_games_is_not_an_ingestion_failure() -> None:
    """December 2026: 37 'Ingestion failed' warnings, all on dates with no NBA games."""
    from src.ingestion.base import AdapterUnavailableError
    from src.ingestion.router import DataSourceRouter, NoGamesScheduledError

    class _Adapter:
        provider_name = "fake"

        def __init__(self, result: Any) -> None:
            self.result = result

        def fetch_games_and_odds(self, date_str: Any = None, as_of_utc: Any = None) -> Any:
            if isinstance(self.result, Exception):
                raise self.result
            return self.result

    with pytest.raises(NoGamesScheduledError):
        DataSourceRouter([_Adapter({"games": [], "odds": []})]).fetch_with_failover(date_str="2026-12-24")  # type: ignore[list-item]
    with pytest.raises(AdapterUnavailableError) as outage:
        DataSourceRouter([_Adapter({"games": []}), _Adapter(RuntimeError("HTTP 503"))]).fetch_with_failover(date_str="2026-12-24")  # type: ignore[list-item]
    assert not isinstance(outage.value, NoGamesScheduledError)
