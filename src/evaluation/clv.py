"""
Closing Line Value (CLV) measured in probability space against the de-vigged closing line.

Definition (per settled bet):
    p_close_fair = de-vigged probability of the bet's selection at the closing line (Shin method when
                   the two-way closing pair is available; otherwise the gross 1/O).
    clv_raw_pct  = 100 * (bet_decimal_odds * p_close_fair - 1)
i.e. the expected value of the bet if the closing fair price were the truth. Positive = we got a price
better than the fair close.

Audit & Governor Semantics (Phase 0 remediation):
- Closing reference priority: an observed Pinnacle close > the bet's own provider close > any observed close.
- `clv_raw_pct` (also exposed as `clv_ev_pct`) is ALWAYS preserved as immutable audit truth and is never
  silently nulled out by threshold clipping (fixes the 2026-12-03 `-20.30%` Pinnacle shock blindspot).
- Any move with `|clv_raw_pct| > CLV_SHOCK_ALERT_PCT` (10.0%) sets `clv_shock_alert = True` and
  `alert_code = "CLV_SHOCK_ALERT"` with `shock_direction` (`"ADVERSE"` | `"FAVORABLE"`).
- Inside `get_recent_clv_governor_factor`, every bet with an observed closing line enters the governor
  after symmetric winsorization to `[-CLV_GOVERNOR_WINSOR_PCT, +CLV_GOVERNOR_WINSOR_PCT]` (`±15.0%`),
  so catastrophic adverse shocks immediately protect the bankroll instead of being dropped.
- Only extreme price mismatches (`|clv_raw_pct| > OUTLIER_THRESHOLD_PCT`, 35.0%) are flagged as
  `is_outlier = True` for summary diagnostic separation while still remaining visible in `mean_clv_raw_pct`.
"""

from __future__ import annotations

import logging
from statistics import NormalDist
from typing import Any

import numpy as np

from src.prediction.ev_calculator import calculate_implied_prob_gross, devig_shin

logger = logging.getLogger(__name__)

CLV_SHOCK_ALERT_PCT = 10.0
CLV_GOVERNOR_WINSOR_PCT = 15.0
OUTLIER_THRESHOLD_PCT = 35.0
TOTALS_SCORE_STD = 18.0
SPREAD_MARGIN_STD = 12.0
_STD_NORMAL = NormalDist(0.0, 1.0)


def winsorize_clv(clv_raw_pct: float, limit_pct: float = CLV_GOVERNOR_WINSOR_PCT) -> float:
    """Symmetrically clamps a raw CLV percentage into `[-abs(limit_pct), +abs(limit_pct)]`."""
    bound = abs(float(limit_pct))
    return round(float(np.clip(float(clv_raw_pct), -bound, bound)), 4)


def _key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row["game_id"]), str(row["market"]), str(row["selection"]).upper())


def index_closing_rows(closing_rows: list[dict[str, Any]]) -> dict[tuple[str, str, str], list[dict[str, Any]]]:
    out: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
    for r in closing_rows:
        out.setdefault(_key(r), []).append(r)
    return out


def _pick_close(candidates: list[dict[str, Any]], bet_provider: str | None) -> dict[str, Any] | None:
    if not candidates:
        return None
    ordered = sorted(candidates, key=lambda r: str(r.get("captured_at") or ""), reverse=True)
    for r in ordered:
        if "pinnacle" in str(r.get("provider") or "").lower():
            return r
    if bet_provider:
        for r in ordered:
            if str(r.get("provider") or "") == bet_provider:
                return r
    return ordered[0]


def _shift_prob_across_lines(
    p_close_at_close_line: float,
    market: str,
    selection: str,
    bet_line: float | None,
    close_line: float | None,
) -> tuple[float, float]:
    """
    Translates a de-vigged closing probability at `close_line` to the bet's `bet_line` when a
    totals or spread line moved between bet placement and tip-off.
    Returns `(p_fair_at_bet_line, favorable_line_delta_pts)`.
    """
    if bet_line is None or close_line is None or abs(bet_line - close_line) < 1e-9:
        return p_close_at_close_line, 0.0
    if market == "total_points":
        sigma = TOTALS_SCORE_STD
        favorable_delta = (close_line - bet_line) if selection.upper() == "OVER" else (bet_line - close_line)
    elif market == "spread":
        sigma = SPREAD_MARGIN_STD
        # For both HOME and AWAY spreads (winning condition: side_margin + line > 0), a higher bet_line favors the bettor.
        favorable_delta = bet_line - close_line
    else:
        return p_close_at_close_line, 0.0
    p_clamped = min(max(float(p_close_at_close_line), 1e-4), 1.0 - 1e-4)
    z_bet = _STD_NORMAL.inv_cdf(p_clamped) + (favorable_delta / sigma)
    return float(_STD_NORMAL.cdf(z_bet)), round(favorable_delta, 2)


def compute_bet_clv(
    bet: dict[str, Any],
    closing_index: dict[tuple[str, str, str], list[dict[str, Any]]],
    bet_provider: str | None = None,
    *,
    winsor_limit_pct: float = CLV_GOVERNOR_WINSOR_PCT,
    shock_alert_pct: float = CLV_SHOCK_ALERT_PCT,
) -> dict[str, Any] | None:
    close = _pick_close(closing_index.get(_key(bet), []), bet_provider)
    if close is None:
        return None
    close_odds = float(close["decimal_odds"])
    counter = close.get("counterpart_decimal_odds")
    if counter is not None and float(counter) > 1.0:
        p_close_raw, _, _ = devig_shin(close_odds, float(counter))
        method = "shin_devig"
    else:
        p_close_raw = calculate_implied_prob_gross(close_odds)
        method = "gross_implied"

    raw_bet_lv = bet.get("line_value")
    raw_close_lv = close.get("line_value")
    bet_lv = float(raw_bet_lv) if raw_bet_lv is not None else None
    close_lv = float(raw_close_lv) if raw_close_lv is not None else None
    p_close_fair, line_delta_pts = _shift_prob_across_lines(
        float(p_close_raw),
        str(bet.get("market") or ""),
        str(bet.get("selection") or ""),
        bet_lv,
        close_lv,
    )
    if abs(line_delta_pts) > 0.0:
        method = f"{method}_line_adjusted"

    clv_raw = round(100.0 * (float(bet["decimal_odds"]) * float(p_close_fair) - 1.0), 4)
    clv_winsor = winsorize_clv(clv_raw, limit_pct=winsor_limit_pct)
    shock_bound = abs(float(shock_alert_pct))
    is_shock = abs(clv_raw) > shock_bound
    shock_direction: str | None = None
    if is_shock:
        shock_direction = "ADVERSE" if clv_raw < 0.0 else "FAVORABLE"

    return {
        "bet_id": bet.get("bet_id"),
        "closing_provider": close.get("provider"),
        "closing_line_value": close_lv,
        "line_delta_pts": line_delta_pts,
        "p_close_fair": round(float(p_close_fair), 6),
        "clv_raw_pct": clv_raw,
        "clv_ev_pct": clv_raw,
        "clv_winsorized_pct": clv_winsor,
        "clv_shock_alert": is_shock,
        "alert_code": "CLV_SHOCK_ALERT" if is_shock else None,
        "shock_direction": shock_direction,
        "method": method,
        "is_outlier": abs(clv_raw) > OUTLIER_THRESHOLD_PCT,
    }


def summarize_clv(
    settled_bets: list[dict[str, Any]],
    closing_rows: list[dict[str, Any]],
    bet_providers: dict[str, str] | None = None,
    *,
    winsor_limit_pct: float = CLV_GOVERNOR_WINSOR_PCT,
    shock_alert_pct: float = CLV_SHOCK_ALERT_PCT,
) -> dict[str, Any]:
    closing_index = index_closing_rows(closing_rows)
    providers = bet_providers or {}
    per_bet = []
    for b in settled_bets:
        rec = compute_bet_clv(
            b,
            closing_index,
            providers.get(str(b.get("prediction_id"))),
            winsor_limit_pct=winsor_limit_pct,
            shock_alert_pct=shock_alert_pct,
        )
        if rec is not None:
            per_bet.append(rec)

    valid = [r["clv_raw_pct"] for r in per_bet if not r["is_outlier"]]
    all_raw = [r["clv_raw_pct"] for r in per_bet]
    all_winsorized = [r["clv_winsorized_pct"] for r in per_bet]
    shock_alerts = [
        {
            "bet_id": r["bet_id"],
            "alert_code": r["alert_code"],
            "shock_direction": r["shock_direction"],
            "clv_raw_pct": r["clv_raw_pct"],
            "clv_winsorized_pct": r["clv_winsorized_pct"],
            "closing_provider": r["closing_provider"],
            "line_delta_pts": r["line_delta_pts"],
        }
        for r in per_bet
        if r["clv_shock_alert"]
    ]

    return {
        "mean_clv_pct": round(float(np.mean(valid)), 4) if valid else None,
        "mean_clv_raw_pct": round(float(np.mean(all_raw)), 4) if all_raw else None,
        "mean_clv_winsorized_pct": round(float(np.mean(all_winsorized)), 4) if all_winsorized else None,
        "clv_beat_close_rate": round(float(np.mean([v > 0 for v in valid])), 4) if valid else None,
        "clv_sample_size": len(valid),
        "clv_raw_sample_size": len(all_raw),
        "clv_outliers_excluded": sum(1 for r in per_bet if r["is_outlier"]),
        "clv_shock_count": len(shock_alerts),
        "clv_shock_alerts": shock_alerts,
        "clv_bets_without_close": len(settled_bets) - len(per_bet),
        "clv_definition": (
            "100*(bet_odds * p_close_fair - 1), p_close_fair = Shin de-vigged closing (Pinnacle preferred); "
            "clv_raw_pct always preserved, governor winsorized to +/-15%, CLV_SHOCK_ALERT on |clv_raw| > 10%"
        ),
        "per_bet": per_bet,
    }


def get_recent_clv_governor_factor(
    db: Any,
    risk_config: Any = None,
    scope_predicate_sql: str = "b.game_id NOT LIKE 'SYN%'",
    lookback: int | None = None,
) -> tuple[float, float | None]:
    """
    Active Risk Governor based on Closing Line Value (CLV).

    Every settled bet with an observed closing line enters the governor after symmetric
    winsorization (`±winsor_limit_pct`, default `±15%`), so large adverse closing moves
    never disappear from bankroll protection while single print spikes cannot distort the mean.
    Returns `(scaling_factor, mean_winsorized_clv_pct)`.
    """
    gov_cfg = getattr(risk_config, "clv_governor", None) if risk_config is not None else None
    effective_lookback = lookback if lookback is not None else (gov_cfg.lookback_bets if gov_cfg else 25)
    min_sample = gov_cfg.min_sample_size if gov_cfg else 4
    winsor_limit = float(getattr(gov_cfg, "winsor_limit_pct", CLV_GOVERNOR_WINSOR_PCT)) if gov_cfg else CLV_GOVERNOR_WINSOR_PCT
    shock_thresh = float(getattr(gov_cfg, "shock_alert_threshold_pct", CLV_SHOCK_ALERT_PCT)) if gov_cfg else CLV_SHOCK_ALERT_PCT

    # No SQL LIMIT: the lookback counts bets with a measurable CLV (an observed closing line),
    # so settled bets without a close never take the place of older bets that have one.
    bets = db.fetch_all(
        f"""
        SELECT b.bet_id, b.game_id, b.market, b.selection, b.line_value, b.decimal_odds,
               p.odds_provider
        FROM v_observed_simulated_bets b
        LEFT JOIN predictions p ON b.prediction_id = p.prediction_id
        WHERE b.status IN ('WON', 'LOST', 'PUSH')
          AND {scope_predicate_sql}
        ORDER BY b.settled_at DESC, b.emitted_at DESC, b.bet_id DESC
        """
    )
    if not bets or effective_lookback <= 0:
        return 1.0, None
    closing_rows = db.fetch_all(
        """
        SELECT game_id, market, selection, line_value, decimal_odds, counterpart_decimal_odds, provider, captured_at
        FROM v_observed_odds_snapshots
        WHERE is_closing_line = 1
        """
    )
    closing_index = index_closing_rows(closing_rows)
    clvs: list[float] = []
    for b in bets:
        rec = compute_bet_clv(
            b,
            closing_index,
            b.get("odds_provider"),
            winsor_limit_pct=winsor_limit,
            shock_alert_pct=shock_thresh,
        )
        if rec is not None:
            if rec["clv_shock_alert"]:
                logger.warning(
                    "CLV_SHOCK_ALERT bet_id=%s direction=%s clv_raw_pct=%.2f%% clv_winsorized_pct=%.2f%% provider=%s",
                    rec["bet_id"],
                    rec["shock_direction"],
                    rec["clv_raw_pct"],
                    rec["clv_winsorized_pct"],
                    rec["closing_provider"],
                )
            clvs.append(float(rec["clv_winsorized_pct"]))
            if len(clvs) >= effective_lookback:
                break
    if len(clvs) < min_sample:
        return 1.0, None
    mean_clv = float(np.mean(clvs))
    if gov_cfg:
        if mean_clv < gov_cfg.severe_negative_threshold:
            factor = gov_cfg.severe_negative_factor
        elif mean_clv < gov_cfg.moderate_negative_threshold:
            factor = gov_cfg.moderate_negative_factor
        elif mean_clv >= gov_cfg.positive_alpha_threshold:
            factor = gov_cfg.positive_alpha_factor
        else:
            factor = gov_cfg.neutral_factor
    else:
        if mean_clv < -2.0:
            factor = 0.50
        elif mean_clv < 0.0:
            factor = 0.75
        elif mean_clv >= 2.0:
            factor = 1.10
        else:
            factor = 1.00
    return factor, round(mean_clv, 2)
