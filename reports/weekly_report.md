---
date_generated: 2027-01-02T14:10:27Z
report_type: weekly_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
run_manifest_id: RUN_20270102T141016Z_9A24DAFD
settled_predictions: 42
observed_bankroll_pen: 96.84
simulation_only: true
---
# Informe Semanal de Rendimiento y Validación Fuera de Muestra

## 1. Métricas Clave de Desempeño (Paper Trading — Cuotas Observadas)
- **Fecha generada (UTC)**: `2027-01-02T14:10:27Z`
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll virtual actual liquidado**: `S/96.84 PEN` (`42` apuestas observadas liquidadas)
- **Beneficio neto acumulado**: `S/-3.16 PEN`
- **ROI acumulado**: `-5.46%`
- **Win Rate**: `52.38%` (`22G - 20P`)
- **Apuestas liquidadas**: `42`
- **CLV medio**: `-4.61%`
- **Tasa de batir la línea de cierre (Beat CLV %)**: `16.7%`
- **Ratio de Sharpe simulado (anualizado)**: `n/d`
- **Máximo Drawdown**: `9.00%` (Límite de alerta: `15.00%`)

## 2. Incertidumbre Estadística (Block Bootstrap 95% CI)
- **ROI 95% CI**: `[-35.96%, 24.27%]`
- **Win Rate 95% CI**: `[n/d%, n/d%]`
- **CLV 95% CI**: `[n/d%, n/d%]`
- **Brier Score 95% CI**: `[n/d, n/d]`
- **Interpretación**: `Muestra insuficiente para inferencia bootstrap concluyente.`

## 3. Calibración y Comparación de Modelos (Fuera de Muestra)
| Modelo / Fuente | Brier Score | Log Loss |
|---|---|---|
| **Ensemble Ponderado (Modelos B+C+D+E)** | `0.23646` | `0.66488` |
| Modelo A (Baseline Histórico) | `0.24843` | `0.69185` |
| Mercado Sin Margen (Muestra común) | `0.23361` | `0.65974` |
| Modelo sobre Muestra Común | `0.23646` | `0.66488` |
| baseline_naive_ml | `0.24046` | `0.67377` |
| ensemble_calibrated_ml | `0.22107` | `0.63282` |
| baseline_naive_totals | `0.25640` | `0.70994` |
| ensemble_calibrated_totals | `0.25185` | `0.69694` |
| ensemble_raw_ml | `0.22113` | `0.63301` |
| ensemble_calibrated_model_ml | `0.22107` | `0.63282` |
| ensemble_market_anchored_ml | `0.21740` | `0.62589` |
| ensemble_raw_totals | `0.25271` | `0.69875` |
| ensemble_calibrated_model_totals | `0.25185` | `0.69694` |
| ensemble_market_anchored_totals | `0.24902` | `0.69118` |
| ensemble_raw_spread | `0.25197` | `0.69728` |
| ensemble_calibrated_model_spread | `0.25068` | `0.69454` |
| market_devig_spread | `0.24989` | `0.69293` |
| ensemble_market_anchored_spread | `0.24920` | `0.69155` |
| market_devig_ml | `0.21761` | `0.62711` |
| market_devig_totals | `0.24961` | `0.69237` |
| common_subset_raw_ml | `0.22113` | `0.63301` |
| common_subset_raw_totals | `0.25271` | `0.69875` |
| common_subset_calibrated_model_ml | `0.22107` | `0.63282` |
| common_subset_calibrated_model_totals | `0.25185` | `0.69694` |
| common_subset_market_anchored_ml | `0.21740` | `0.62589` |
| common_subset_market_anchored_totals | `0.24902` | `0.69118` |
| common_subset_ensemble_ml | `0.22107` | `0.63282` |
| common_subset_ensemble_totals | `0.25185` | `0.69694` |

## 4. Desempeño por Mercado (Total: 42 Apuestas Observadas | Banca: S/96.84 PEN)
| Mercado | Apuestas | Win Rate | Beneficio Neto (PEN) | ROI (%) | CLV Medio (%) | Brier Score |
|---|---|---|---|---|---|---|
| `moneyline` | `29` | `55.2%` | `S/-0.43` | `-1.04%` | `n/d%` | `n/d` |
| `total_points` | `12` | `41.7%` | `S/-3.77` | `-25.32%` | `n/d%` | `n/d` |
| `spread` | `1` | `100.0%` | `S/+1.05` | `+90.91%` | `n/d%` | `n/d` |

## 5. Evaluación de Reentrenamiento y Cambios Propuestos (Proceso C)
- **Muestra OOS evaluada**: `238` partidos
- **Criterio de selección**: `OOS_BRIER_AND_LOG_LOSS vs incumbent, baseline and de-vigged market (never ROI)`
- **¿Supera al modelo vigente en Brier y Log Loss?**: `False`
- **¿Supera al Baseline en Brier y Log Loss?**: `True`
- **Recomendación de promoción**: `MANTENER VERSIÓN VIGENTE (Conservar anterior para rollback)`
