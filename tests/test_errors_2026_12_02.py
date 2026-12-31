"""
Regressions for the errors of 2026-12-02 (main cycle run of 18:26 UTC, "35 23 * * *" schedule).

1. False Telegram alerts. The Peru live monitor used the latest Pinnacle quote stored in the database
   as the sharp benchmark even when it was hours old, and ignored the Pinnacle quote it had just
   fetched. For MEM @ DET it compared Te Apuesto's fresh DET 1.57 with Pinnacle's DET 1.40 / MEM 3.13
   captured at 13:06:57 (5 h 21 min earlier) while Pinnacle already offered 1.62 / 2.46, and sent a
   "+12.1% stale line" and a "+4.36% risk-free surebet" that never existed.
2. The stale-line alert read `retail_provider` / `sharp_provider`, but the live monitor's comparator
   (StaleLineHunter.identify_stale_lines) emits `retail_bookmaker` / `sharp_bookmaker`, so every alert
   said "RETAbet Perú" whatever book offered the price (here it was Te Apuesto Perú).
3. The weekly real-odds backtest report rendered an empty forward holdout as ROI `None%`, CLV `None%`.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from typing import Any

import pytest

from src.backtesting.real_odds_metrics import render_markdown
from src.ingestion.live_peru_scraper import LivePeruOddsScraper
from src.reporting.telegram_bot import TelegramAlertBot
from src.storage.db import DatabaseManager
from tests.test_errors_2026_11_24 import telegram_legacy_markdown

PROJECT_ROOT = Path(__file__).resolve().parent.parent
GAME_ID = "ESPN_401910076_2026-12-03_MEM_AT_DET"


def _ts(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _seed_game(db: DatabaseManager, start: datetime) -> None:
    db.execute_insert(
        """
        INSERT INTO games (
            game_id, season, matchday_date, game_start_time, home_team, away_team,
            status, features_available_at, source_provider, ingested_at
        ) VALUES (?, '2026-27', ?, ?, 'DET', 'MEM', 'SCHEDULED', ?, 'espn', ?)
        """,
        (GAME_ID, start.strftime("%Y-%m-%d"), _ts(start), _ts(start - timedelta(days=1)), _ts(start - timedelta(days=1))),
    )


def _store_moneyline(db: DatabaseManager, provider: str, home: float, away: float, captured_at: datetime) -> None:
    for selection, price, counter in (("HOME", home, away), ("AWAY", away, home)):
        db.insert_odds_snapshot(
            {
                "odds_id": f"T_{provider}_{selection}_{_ts(captured_at)}",
                "game_id": GAME_ID,
                "provider": provider,
                "market": "moneyline",
                "selection": selection,
                "line_value": None,
                "decimal_odds": price,
                "counterpart_decimal_odds": counter,
                "captured_at": _ts(captured_at),
                "is_closing_line": 0,
                "source_type": "OBSERVED",
            }
        )


def _book_row(book_id: str, book_name: str, det: float, mem: float, start: datetime, captured_at: datetime) -> dict[str, Any]:
    return {
        "book_id": book_id,
        "book_name": book_name,
        "home_team": "DET",
        "away_team": "MEM",
        "team_pair": frozenset({"DET", "MEM"}),
        "team_odds": {"DET": det, "MEM": mem},
        "home_odds": det,
        "away_odds": mem,
        "start_time": _ts(start),
        "captured_at": _ts(captured_at),
        "source": f"{book_name} API Direct",
    }


def _scraper(
    db: DatabaseManager,
    *,
    teapuesto: list[dict[str, Any]],
    pinnacle: list[dict[str, Any]],
) -> LivePeruOddsScraper:
    scraper = LivePeruOddsScraper(db=db, min_clv_pct=4.0, enable_live_network=False)
    scraper._fetch_teapuesto_slate = lambda force_refresh=False: teapuesto  # type: ignore[method-assign]
    scraper._fetch_pinnacle_slate = lambda force_refresh=False: pinnacle  # type: ignore[method-assign]
    return scraper


def test_fresh_pinnacle_quote_replaces_an_hours_old_stored_benchmark(tmp_path: Path) -> None:
    """Replays MEM @ DET of 2026-12-02 18:27 UTC: no stale line and no surebet existed."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now + timedelta(hours=5, minutes=32)
    db = DatabaseManager(tmp_path / "incident.sqlite3")
    _seed_game(db, start)
    _store_moneyline(db, "Pinnacle [LIVE_API]", 1.40, 3.13, now - timedelta(hours=5, minutes=21))

    scraper = _scraper(
        db,
        teapuesto=[_book_row("teapuesto_pe", "Te Apuesto Perú", 1.57, 2.20, start, now)],
        pinnacle=[_book_row("pinnacle_live", "Pinnacle", 1.6173, 2.46, start, now)],
    )
    rows = scraper.scan_and_alert_entire_slate(notify_telegram=False, include_player_props=False)

    assert len(rows) == 1
    res = rows[0]
    assert res["stale_lines"] == []
    assert res["surebet"] is None
    bench = res["quotes"]["sharp_benchmark"]
    assert bench["home_odds"] == pytest.approx(1.6173)
    assert bench["away_odds"] == pytest.approx(2.46)
    assert bench["source"] != "Stored observed sharp quote"


def test_hours_old_stored_benchmark_is_shown_but_never_compared(tmp_path: Path) -> None:
    """Without a fresh Pinnacle quote the stored one stays on the monitor, but it raises no alert."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now + timedelta(hours=5, minutes=32)
    db = DatabaseManager(tmp_path / "stale_bench.sqlite3")
    _seed_game(db, start)
    _store_moneyline(db, "Pinnacle [LIVE_API]", 1.40, 3.13, now - timedelta(hours=5, minutes=21))

    scraper = _scraper(db, teapuesto=[_book_row("teapuesto_pe", "Te Apuesto Perú", 1.57, 2.20, start, now)], pinnacle=[])
    res = scraper.scan_and_alert_entire_slate(notify_telegram=False, include_player_props=False)[0]

    assert res["quotes"]["sharp_benchmark"]["home_odds"] == pytest.approx(1.40)
    assert res["quotes"]["sharp_benchmark"]["source"] == "Stored observed sharp quote"
    assert res["stale_lines"] == []
    assert res["surebet"] is None


def test_recent_stored_benchmark_is_still_compared_and_alerts_name_the_real_book(tmp_path: Path) -> None:
    """The stored benchmark remains the fallback while it is recent; the alert names the book that offers the price."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now + timedelta(hours=2)
    db = DatabaseManager(tmp_path / "recent_bench.sqlite3")
    _seed_game(db, start)
    _store_moneyline(db, "Pinnacle [LIVE_API]", 1.40, 3.13, now - timedelta(minutes=5))

    scraper = _scraper(db, teapuesto=[_book_row("teapuesto_pe", "Te Apuesto Perú", 1.57, 2.20, start, now)], pinnacle=[])
    res = scraper.scan_and_alert_entire_slate(notify_telegram=False, include_player_props=False)[0]

    assert [s["selection"] for s in res["stale_lines"]] == ["HOME"]
    stale = res["stale_lines"][0]
    assert stale["retail_bookmaker"] == "Te Apuesto Perú"
    assert stale["expected_clv_pct"] == pytest.approx(12.14, abs=0.01)
    assert res["surebet"] is not None and res["surebet"]["is_arbitrage"] is True

    bot = TelegramAlertBot(bot_token="fake_token", chat_id="1", alerts_log_path=tmp_path / "alerts.json")
    msg = bot.format_stale_line_alert(stale)
    assert "Te Apuesto Perú mantiene cuota desactualizada" in msg
    assert "Cuota en Te Apuesto Perú:* `1.57`" in msg
    assert "Cuota Sharp (Pinnacle [LIVE_API]):* `1.40`" in msg
    assert "RETAbet" not in msg
    rendered = telegram_legacy_markdown(msg)
    assert "Te Apuesto Perú" in rendered and "Pinnacle [LIVE_API]" in rendered


def test_stored_retail_quote_hours_old_is_not_compared_nor_persisted_again(tmp_path: Path) -> None:
    """A retail quote read back from the database (e.g. a local Playwright harvest) is display-only once old."""
    now = datetime.now(timezone.utc).replace(microsecond=0)
    start = now + timedelta(hours=4)
    db = DatabaseManager(tmp_path / "stale_retail.sqlite3")
    _seed_game(db, start)
    _store_moneyline(db, "RETAbet Perú", 1.57, 2.40, now - timedelta(hours=3))

    scraper = _scraper(db, teapuesto=[], pinnacle=[_book_row("pinnacle_live", "Pinnacle", 1.40, 3.13, start, now)])
    res = scraper.scan_and_alert_entire_slate(notify_telegram=False, include_player_props=False)[0]

    assert res["quotes"]["retabet_pe"]["home_odds"] == pytest.approx(1.57)
    assert res["stale_lines"] == []
    assert res["surebet"] is None
    providers = {r["provider"] for r in db.fetch_all("SELECT DISTINCT provider FROM odds_snapshots")}
    assert "RETAbet Perú [LIVE_API]" not in providers
    assert providers == {"RETAbet Perú", "Pinnacle [LIVE_API]"}


def test_stale_line_alert_accepts_both_producers_keys(tmp_path: Path) -> None:
    bot = TelegramAlertBot(bot_token="fake_token", chat_id="1", alerts_log_path=tmp_path / "alerts.json")
    legacy = bot.format_stale_line_alert(
        {
            "selection": "AWAY",
            "retail_provider": "Betsson Perú",
            "sharp_provider": "Pinnacle",
            "retail_offered_odds": 2.10,
            "sharp_fair_odds": 1.95,
            "expected_clv_pct": 7.7,
        }
    )
    assert "Betsson Perú mantiene cuota desactualizada" in legacy
    assert "Cuota Sharp (Pinnacle):* `1.95`" in legacy
    unnamed = bot.format_stale_line_alert({"selection": "HOME"})
    assert "RETAbet" not in unnamed
    telegram_legacy_markdown(legacy)
    telegram_legacy_markdown(unnamed)


def test_backtest_report_renders_an_empty_forward_holdout_as_nd() -> None:
    payload = json.loads((PROJECT_ROOT / "data" / "evaluation" / "real_odds_backtest.json").read_text(encoding="utf-8"))
    result = payload["main"]
    forward = result["holdout_partition"]["forward_holdout"]
    forward.update({"bets": 0, "roi_flat_pct": None, "mean_clv_pct": None})

    md = render_markdown(result)
    line = next(ln for ln in md.splitlines() if ln.startswith("- **Holdout hacia adelante**"))
    assert "ROI `n/d`, CLV `n/d`" in line
    assert "None" not in md
