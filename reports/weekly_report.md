---
date_generated: 2026-12-12T12:29:35Z
report_type: weekly_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
run_manifest_id: RUN_20261212T122927Z_7338619D
settled_predictions: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Semanal de Rendimiento y Validación Fuera de Muestra

## 1. Métricas Clave de Desempeño (Paper Trading — Cuotas Observadas)
- **Fecha generada (UTC)**: `2026-12-12T12:29:35Z`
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
| **Ensemble Ponderado (Modelos B+C+D+E)** | `0.25351` | `0.70199` |
| Modelo A (Baseline Histórico) | `0.26008` | `0.71574` |
| Mercado Sin Margen (Muestra común) | `0.24603` | `0.68608` |
| Modelo sobre Muestra Común | `0.25351` | `0.70199` |
| baseline_naive_ml | `0.24906` | `0.69116` |
| ensemble_calibrated_ml | `0.25016` | `0.69686` |
| baseline_naive_totals | `0.27110` | `0.74033` |
| ensemble_calibrated_totals | `0.25685` | `0.70712` |
| ensemble_raw_ml | `0.25484` | `0.70961` |
| ensemble_calibrated_model_ml | `0.25016` | `0.69686` |
| ensemble_market_anchored_ml | `0.24272` | `0.68036` |
| ensemble_raw_totals | `0.26142` | `0.71665` |
| ensemble_calibrated_model_totals | `0.25685` | `0.70712` |
| ensemble_market_anchored_totals | `0.24868` | `0.69051` |
| ensemble_raw_spread | `0.25584` | `0.70515` |
| ensemble_calibrated_model_spread | `0.25431` | `0.70188` |
| market_devig_spread | `0.24936` | `0.69188` |
| ensemble_market_anchored_spread | `0.24838` | `0.68991` |
| market_devig_ml | `0.24226` | `0.67940` |
| market_devig_totals | `0.24981` | `0.69277` |
| common_subset_raw_ml | `0.25484` | `0.70961` |
| common_subset_raw_totals | `0.26142` | `0.71665` |
| common_subset_calibrated_model_ml | `0.25016` | `0.69686` |
| common_subset_calibrated_model_totals | `0.25685` | `0.70712` |
| common_subset_market_anchored_ml | `0.24272` | `0.68036` |
| common_subset_market_anchored_totals | `0.24868` | `0.69051` |
| common_subset_ensemble_ml | `0.25016` | `0.69686` |
| common_subset_ensemble_totals | `0.25685` | `0.70712` |

## 4. Desempeño por Mercado (Total: 41 Apuestas Observadas | Banca: S/97.85 PEN)
| Mercado | Apuestas | Win Rate | Beneficio Neto (PEN) | ROI (%) | CLV Medio (%) | Brier Score |
|---|---|---|---|---|---|---|
| `moneyline` | `28` | `57.1%` | `S/+0.58` | `+1.41%` | `n/d%` | `n/d` |
| `total_points` | `12` | `41.7%` | `S/-3.77` | `-25.32%` | `n/d%` | `n/d` |
| `spread` | `1` | `100.0%` | `S/+1.05` | `+90.91%` | `n/d%` | `n/d` |

## 5. Evaluación de Reentrenamiento y Cambios Propuestos (Proceso C)
- **Muestra OOS evaluada**: `83` partidos
- **Criterio de selección**: `OOS_BRIER_AND_LOG_LOSS vs incumbent, baseline and de-vigged market (never ROI)`
- **¿Supera al modelo vigente en Brier y Log Loss?**: `False`
- **¿Supera al Baseline en Brier y Log Loss?**: `False`
- **Recomendación de promoción**: `MANTENER VERSIÓN VIGENTE (Conservar anterior para rollback)`
