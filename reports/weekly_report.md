---
date_generated: 2026-12-06T16:00:51Z
report_type: weekly_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
run_manifest_id: RUN_20261206T160044Z_91CC38AE
settled_predictions: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Semanal de Rendimiento y Validación Fuera de Muestra

## 1. Métricas Clave de Desempeño (Paper Trading — Cuotas Observadas)
- **Fecha generada (UTC)**: `2026-12-06T16:00:51Z`
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll virtual actual liquidado**: `S/97.85 PEN` (`41` apuestas observadas liquidadas)
- **Beneficio neto acumulado**: `S/-2.15 PEN`
- **ROI acumulado**: `-3.78%`
- **Win Rate**: `53.66%` (`22G - 19P`)
- **Apuestas liquidadas**: `41`
- **CLV medio**: `-2.60%`
- **Tasa de batir la línea de cierre (Beat CLV %)**: `19.4%`
- **Ratio de Sharpe simulado (anualizado)**: `n/d`
- **Máximo Drawdown**: `9.00%` (Límite de alerta: `15.00%`)

## 2. Incertidumbre Estadística (Block Bootstrap 95% CI)
- **ROI 95% CI**: `[-32.64%, 29.16%]`
- **Win Rate 95% CI**: `[n/d%, n/d%]`
- **CLV 95% CI**: `[n/d%, n/d%]`
- **Brier Score 95% CI**: `[n/d, n/d]`
- **Interpretación**: `Muestra insuficiente para inferencia bootstrap concluyente.`

## 3. Calibración y Comparación de Modelos (Fuera de Muestra)
| Modelo / Fuente | Brier Score | Log Loss |
|---|---|---|
| **Ensemble Ponderado (Modelos B+C+D+E)** | `0.24740` | `0.68925` |
| Modelo A (Baseline Histórico) | `0.25714` | `0.70974` |
| Mercado Sin Margen (Muestra común) | `0.24599` | `0.68586` |
| Modelo sobre Muestra Común | `0.24740` | `0.68925` |
| baseline_naive_ml | `0.24823` | `0.68957` |
| ensemble_calibrated_ml | `0.24601` | `0.68785` |
| baseline_naive_totals | `0.26604` | `0.72992` |
| ensemble_calibrated_totals | `0.24878` | `0.69064` |
| ensemble_raw_ml | `0.24979` | `0.69739` |
| ensemble_calibrated_model_ml | `0.24601` | `0.68785` |
| ensemble_market_anchored_ml | `0.24148` | `0.67728` |
| ensemble_raw_totals | `0.24862` | `0.68998` |
| ensemble_calibrated_model_totals | `0.24878` | `0.69064` |
| ensemble_market_anchored_totals | `0.24850` | `0.69015` |
| ensemble_raw_spread | `0.25245` | `0.69821` |
| ensemble_calibrated_model_spread | `0.25276` | `0.69873` |
| market_devig_spread | `0.24972` | `0.69259` |
| ensemble_market_anchored_spread | `0.24870` | `0.69054` |
| market_devig_ml | `0.24159` | `0.67781` |
| market_devig_totals | `0.25039` | `0.69392` |
| common_subset_raw_ml | `0.24979` | `0.69739` |
| common_subset_raw_totals | `0.24862` | `0.68998` |
| common_subset_calibrated_model_ml | `0.24601` | `0.68785` |
| common_subset_calibrated_model_totals | `0.24878` | `0.69064` |
| common_subset_market_anchored_ml | `0.24148` | `0.67728` |
| common_subset_market_anchored_totals | `0.24850` | `0.69015` |
| common_subset_ensemble_ml | `0.24601` | `0.68785` |
| common_subset_ensemble_totals | `0.24878` | `0.69064` |

## 4. Desempeño por Mercado (Total: 41 Apuestas Observadas | Banca: S/97.85 PEN)
| Mercado | Apuestas | Win Rate | Beneficio Neto (PEN) | ROI (%) | CLV Medio (%) | Brier Score |
|---|---|---|---|---|---|---|
| `moneyline` | `28` | `57.1%` | `S/+0.58` | `+1.41%` | `n/d%` | `n/d` |
| `total_points` | `12` | `41.7%` | `S/-3.77` | `-25.32%` | `n/d%` | `n/d` |
| `spread` | `1` | `100.0%` | `S/+1.05` | `+90.91%` | `n/d%` | `n/d` |

## 5. Evaluación de Reentrenamiento y Cambios Propuestos (Proceso C)
- **Muestra OOS evaluada**: `56` partidos
- **Criterio de selección**: `OOS_BRIER_AND_LOG_LOSS vs incumbent, baseline and de-vigged market (never ROI)`
- **¿Supera al modelo vigente en Brier y Log Loss?**: `False`
- **¿Supera al Baseline en Brier y Log Loss?**: `True`
- **Recomendación de promoción**: `MANTENER VERSIÓN VIGENTE (Conservar anterior para rollback)`
