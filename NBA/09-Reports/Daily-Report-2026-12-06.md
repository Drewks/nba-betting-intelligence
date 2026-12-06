---
date_generated: 2026-12-06T16:00:51Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2026-12-06
predictions_count: 198
observed_settled_bets: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2026-12-06

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2026-12-06T16:00:51Z`
- **Jornada evaluada**: `2026-12-06`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/97.85 PEN`** (`S/-2.15 PEN` en `41` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `6`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `198`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `224`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `BOS @ DET` | `moneyline` | **HOME** | — | 2.800 | 0.3571 | 0.3720 | +4.17% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `moneyline` | **HOME** | — | 2.550 | 0.3922 | 0.4073 | +3.87% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `moneyline` | **HOME** | — | 2.550 | 0.3922 | 0.4073 | +3.87% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `spread` | **HOME** | 4.0 | 2.010 | 0.4975 | 0.5020 | +3.45% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `spread` | **HOME** | 4.0 | 2.010 | 0.4975 | 0.5020 | +3.45% | `Pinnacle [LIVE_API]` |
| `MIL @ UTA` | `moneyline` | **AWAY** | — | 2.320 | 0.4310 | 0.4448 | +3.20% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `spread` | **HOME** | 5.0 | 2.010 | 0.4975 | 0.5003 | +3.04% | `Pinnacle [LIVE_API]` |
| `MIL @ UTA` | `moneyline` | **AWAY** | — | 2.300 | 0.4348 | 0.4473 | +2.88% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `moneyline` | **HOME** | — | 2.280 | 0.4386 | 0.4503 | +2.67% | `Pinnacle [LIVE_API]` |
| `BOS @ DET` | `moneyline` | **HOME** | — | 2.780 | 0.3597 | 0.3680 | +2.31% | `Pinnacle [LIVE_API]` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/97.85 PEN en 41 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control)
- `ESPN_401909452_2026-12-06_BOS_AT_DET` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.72% <= threshold 2.00%
- `ESPN_401909453_2026-12-06_MEM_AT_POR` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.06% <= threshold 2.00%
- `ESPN_401909453_2026-12-06_MEM_AT_POR` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -5.41% <= threshold 2.00%
- `ESPN_401909452_2026-12-06_BOS_AT_DET` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -6.28% <= threshold 2.00%
- `ESPN_401909452_2026-12-06_BOS_AT_DET` (`moneyline` - `HOME`): **NO_BET** [CONFORMAL_UNCERTAINTY_TOO_WIDE] — Venn-Abers conformal prediction interval width 0.300 > 0.22; epistemic uncertainty too high.
- `ESPN_401909452_2026-12-06_BOS_AT_DET` (`spread` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV 0.72% <= threshold 2.00%
- `ESPN_401909453_2026-12-06_MEM_AT_POR` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.20% <= threshold 2.00%
- `ESPN_401909452_2026-12-06_BOS_AT_DET` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.73% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 22 (31) | -1.72% | [-3.95%, +0.51%] | `INCONCLUSIVE` | ×1.00 |
| `total_points` | 29 (43) | -3.21% | [-4.90%, -1.52%] | `NO_EDGE` | ×0.50 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-01T01:42:50Z`): `26` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/97.85 PEN** en **41** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
