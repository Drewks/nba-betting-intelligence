"""
Generates the daily performance and prediction report for NBA operations.
"""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from src.config import load_config
from src.storage.db import DatabaseManager

BACKTEST_JSON_PATH = Path(__file__).resolve().parents[2] / "data" / "evaluation" / "real_odds_backtest.json"


def _pct(value: Any) -> str:
    return "n/d" if value is None else f"{float(value):+.2f}%"


def _evidence_section(db: DatabaseManager, backtest_json_path: Path | None = None) -> list[str]:
    """
    What the data says about an edge today: per-market shadow-ledger CLV verdict (and the Kelly
    multiplier it implies) plus the forward holdout of the latest real-odds backtest.
    """
    from src.paper_trading.shadow_ledger import clv_evidence_by_market

    cfg = load_config()
    lines = [
        "",
        "## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)",
        "",
        "| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |",
        "| :--- | ---: | ---: | :--- | :--- | ---: |",
    ]
    evidence = clv_evidence_by_market(db, model_version_id=cfg.model.version_id)
    if not evidence:
        lines.append("| — | 0 | n/d | n/d | `INSUFFICIENT_SAMPLE` | ×1.00 |")
    for market in sorted(evidence):
        ev = evidence[market]
        ci = ev.get("ci95_pct")
        ci_txt = f"[{ci[0]:+.2f}%, {ci[1]:+.2f}%]" if ci else "n/d"
        mean_txt = f"{ev['mean_clv_pct']:+.2f}%" if ev.get("mean_clv_pct") is not None else "n/d"
        mult = cfg.evidence_staking.multiplier(ev.get("verdict"))
        lines.append(
            f"| `{market}` | {ev.get('n', 0)} ({ev.get('n_signals', ev.get('n', 0))}) | {mean_txt} | {ci_txt} | "
            f"`{ev.get('verdict')}` | ×{mult:.2f} |"
        )

    path = backtest_json_path or BACKTEST_JSON_PATH
    forward: dict[str, Any] | None = None
    generated = None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        result = payload.get("main") or payload.get("result") or payload
        forward = (result.get("holdout_partition") or {}).get("forward_holdout")
        generated = result.get("generated_at_utc")
    except (OSError, ValueError, AttributeError):
        forward = None
    lines.append("")
    if forward:
        lines.append(
            f"- **Holdout hacia adelante** (partidos desde `{forward.get('start_utc')}`, backtest `{generated}`): "
            f"`{forward.get('games')}` partidos, `{forward.get('bets')}` apuestas, ROI `{_pct(forward.get('roi_flat_pct'))}`, "
            f"CLV `{_pct(forward.get('mean_clv_pct'))}`. Es la única evidencia fuera de muestra real."
        )
    else:
        lines.append("- **Holdout hacia adelante**: sin backtest disponible todavía (se regenera cada lunes).")
    return lines


def generate_daily_report(
    db: DatabaseManager,
    target_date: str,
    live_games_summary: dict[str, Any] | None = None,
) -> str:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    risk_cfg = load_config().risk
    initial_bankroll_pen = float(risk_cfg.virtual_bankroll_initial_pen)
    min_ev_pct = float(risk_cfg.min_ev_threshold) * 100.0
    max_sel = int(risk_cfg.max_selections_per_matchday)
    if str(risk_cfg.staking_mode).lower() == "fractional_kelly":
        kelly_pct = round(float(risk_cfg.kelly_fraction) * 100.0)
        staking_desc = f"Kelly Fraccional ({kelly_pct}%)"
    else:
        staking_desc = f"Stake fijo S/{float(risk_cfg.base_stake_pen):.2f} PEN"

    games = db.fetch_all("SELECT * FROM games WHERE matchday_date = ? ORDER BY game_start_time", (target_date,))
    preds = db.fetch_all(
        """
        SELECT p.*, g.home_team, g.away_team
        FROM predictions p
        JOIN games g ON p.game_id = g.game_id
        WHERE g.matchday_date = ?
        ORDER BY p.ev_pct DESC
        """,
        (target_date,),
    )
    # Every cycle re-prices the slate, so the same contract appears once per cycle. The Top 10 shows each
    # game's latest cycle (the prices on the board now) and the NO_BET sample the latest decisions; mixing
    # cycles listed CHI @ ATL at +2.52% (04:54 quote) next to its 04:15 decision at 1.88% on 2026-12-30.
    latest_cycle_by_game: dict[str, str] = {}
    for p in preds:
        gid, emitted = str(p["game_id"]), str(p.get("emitted_at") or "")
        if emitted > latest_cycle_by_game.get(gid, ""):
            latest_cycle_by_game[gid] = emitted
    top_preds = [p for p in preds if str(p.get("emitted_at") or "") == latest_cycle_by_game.get(str(p["game_id"]), "")]
    decisions = db.fetch_all(
        "SELECT * FROM decision_log WHERE matchday_date = ? ORDER BY emitted_at DESC",
        (target_date,),
    )
    bets = db.fetch_all(
        "SELECT * FROM v_observed_simulated_bets WHERE matchday_date = ? ORDER BY emitted_at",
        (target_date,),
    )
    pending_all = db.fetch_all("SELECT * FROM v_observed_simulated_bets WHERE status = 'PENDING'")
    settled_all = db.fetch_all("SELECT net_profit_pen FROM v_observed_simulated_bets WHERE status != 'PENDING'")
    observed_net_profit = round(sum(float(r["net_profit_pen"] or 0.0) for r in settled_all), 2)
    observed_settled_bankroll = round(initial_bankroll_pen + observed_net_profit, 2)
    observed_settled_count = len(settled_all)

    discarded_games = live_games_summary.get("discarded_games", []) if live_games_summary else []
    no_bets = [d for d in decisions if (d.get("decision_type") or d.get("decision")) == "NO_BET"]

    _active_model_id = load_config().model.version_id
    lines = [
        "---",
        f"date_generated: {now_str}",
        "report_type: daily_report",
        f"model_versions: [{_active_model_id}, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]",
        f"period_evaluated: {target_date}",
        f"predictions_count: {len(preds)}",
        f"observed_settled_bets: {observed_settled_count}",
        f"observed_bankroll_pen: {observed_settled_bankroll:.2f}",
        "simulation_only: true",
        "---",
        f"# Informe Diario NBA Betting Intelligence — {target_date}",
        "",
        "## 1. Metadatos de Ejecución y Estado de Banca Observada",
        f"- **Fecha de generación (UTC)**: `{now_str}`",
        f"- **Jornada evaluada**: `{target_date}`",
        f"- **Versión de modelo activa**: `{_active_model_id}` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)",
        f"- **Bankroll virtual inicial**: `S/{initial_bankroll_pen:.2f} PEN`",
        f"- **Bankroll observado liquidado actual**: **`S/{observed_settled_bankroll:.2f} PEN`** (`S/{observed_net_profit:+.2f} PEN` en `{observed_settled_count}` apuestas observadas liquidadas)",
        f"- **Modo de apuesta activo**: `{staking_desc} | Máx. {max_sel} selecciones/jornada | EV >= {min_ev_pct:.1f}%`",
        f"- **Partidos evaluados**: `{len(games)}`",
        f"- **Partidos descartados por falta de datos/cuotas**: `{len(discarded_games)}`",
        f"- **Predicciones emitidas**: `{len(preds)}`",
        f"- **Apuestas simuladas registradas en la jornada**: `{len(bets)}` (límite diario: {max_sel}, {staking_desc}, EV >= {min_ev_pct:.1f}%)",
        f"- **Decisiones NO_BET registradas**: `{len(no_bets)}`",
        f"- **Resultados pendientes globales**: `{len(pending_all)}`",
        "",
        "## 2. Partidos Descartados por Falta de Datos o Cuotas",
    ]

    if discarded_games:
        for dg in discarded_games:
            lines.append(f"- `{dg.get('game_id', 'UNKNOWN')}`: {dg.get('reason', 'Datos esenciales o cuotas no disponibles')}")
    else:
        lines.append("- Ningún partido descartado por falta de variables esenciales en el lote validado.")

    lines.extend([
        "",
        "## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV, último ciclo de cada partido)",
        "",
        "| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |",
    ])

    for p in top_preds[:10]:
        match_label = f"{p['away_team']} @ {p['home_team']}"
        line_str = f"{p['line_value']}" if p["line_value"] is not None else "—"
        lines.append(
            f"| `{match_label}` | `{p['market']}` | **{p['selection']}** | {line_str} | "
            f"{p['decimal_odds_used']:.3f} | {p['implied_prob_gross']:.4f} | "
            f"{p['calibrated_probability']:.4f} | {p['ev_pct']:+.2f}% | `{p['odds_provider']}` |"
        )

    lines.extend([
        "",
        f"## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/{observed_settled_bankroll:.2f} PEN en {observed_settled_count} Apuestas Liquidadas)",
        "",
        "| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |",
    ])

    if bets:
        for b in bets:
            prof_str = f"S/{b['net_profit_pen']:+.2f}" if b["net_profit_pen"] is not None else "PENDIENTE"
            lines.append(
                f"| `{b['bet_id']}` | `{b['game_id']}` | `{b['market']}` | **{b['selection']}** | "
                f"{b['decimal_odds']:.3f} | {b['estimated_prob']:.4f} | {b['estimated_ev'] * 100:+.2f}% | "
                f"S/{b['stake_pen']:.2f} | `{b['status']}` | {prof_str} |"
            )
    else:
        lines.append("| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |")

    lines.extend([
        "",
        "## 5. Registro de Decisiones NO_BET (Muestra de Control, decisiones más recientes)",
    ])
    for nb in no_bets[:8]:
        detail = str(nb.get("reason_detail") or "")
        lines.append(
            f"- `{nb['game_id']}` (`{nb['market']}` - `{nb['selection']}`): **NO_BET** [{nb['reason_code']}] — {detail}"
        )

    lines.extend(_evidence_section(db))

    lines.extend([
        "",
        "## 7. Limitaciones Documentadas",
        f"- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/{initial_bankroll_pen:.2f} PEN** (bankroll observado liquidado actual: **S/{observed_settled_bankroll:.2f} PEN** en **{observed_settled_count}** apuestas observadas).",
        "- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.",
    ])

    return "\n".join(lines) + "\n"
