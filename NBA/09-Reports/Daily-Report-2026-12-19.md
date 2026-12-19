---
date_generated: 2026-12-19T02:36:09Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2026-12-19
predictions_count: 234
observed_settled_bets: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2026-12-19

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2026-12-19T02:36:09Z`
- **Jornada evaluada**: `2026-12-19`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/97.85 PEN`** (`S/-2.15 PEN` en `41` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `13`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `234`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `256`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `LAC @ MIA` | `moneyline` | **AWAY** | — | 4.350 | 0.2299 | 0.2488 | +8.21% | `Pinnacle [LIVE_API]` |
| `LAC @ MIA` | `moneyline` | **AWAY** | — | 4.910 | 0.2037 | 0.2197 | +7.88% | `Pinnacle [LIVE_API]` |
| `CHI @ SAS` | `moneyline` | **AWAY** | — | 5.370 | 0.1862 | 0.1957 | +5.11% | `Pinnacle [LIVE_API]` |
| `LAC @ MIA` | `moneyline` | **AWAY** | — | 4.270 | 0.2342 | 0.2453 | +4.75% | `Pinnacle [LIVE_API]` |
| `CHI @ SAS` | `moneyline` | **AWAY** | — | 5.490 | 0.1821 | 0.1899 | +4.24% | `Pinnacle [LIVE_API]` |
| `CHI @ SAS` | `moneyline` | **AWAY** | — | 5.430 | 0.1842 | 0.1872 | +1.64% | `Pinnacle [LIVE_API]` |
| `CLE @ DET` | `moneyline` | **HOME** | — | 1.901 | 0.5261 | 0.5321 | +1.15% | `Pinnacle [LIVE_API]` |
| `CLE @ DET` | `moneyline` | **HOME** | — | 1.935 | 0.5169 | 0.5223 | +1.04% | `Pinnacle [LIVE_API]` |
| `CLE @ DET` | `moneyline` | **HOME** | — | 1.962 | 0.5098 | 0.5110 | +0.23% | `Pinnacle [LIVE_API]` |
| `LAC @ MIA` | `spread` | **AWAY** | 12.0 | 1.935 | 0.5169 | 0.5040 | +0.04% | `Pinnacle [LIVE_API]` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/97.85 PEN en 41 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control)
- `ESPN_401910143_2026-12-19_SAC_AT_NOP` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.07% <= threshold 2.00%
- `ESPN_401910134_2026-12-19_LAC_AT_MIA` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.12% <= threshold 2.00%
- `ESPN_401910140_2026-12-19_HOU_AT_MEM` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.58% <= threshold 2.00%
- `ESPN_401910139_2026-12-19_GSW_AT_TOR` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.94% <= threshold 2.00%
- `ESPN_401910144_2026-12-19_CHI_AT_SAS` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.18% <= threshold 2.00%
- `ESPN_401910139_2026-12-19_GSW_AT_TOR` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.06% <= threshold 2.00%
- `ESPN_401910134_2026-12-19_LAC_AT_MIA` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.37% <= threshold 2.00%
- `ESPN_401910140_2026-12-19_HOU_AT_MEM` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.42% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 36 (60) | -2.80% | [-4.47%, -1.14%] | `NO_EDGE` | ×0.50 |
| `total_points` | 30 (44) | -3.19% | [-4.83%, -1.56%] | `NO_EDGE` | ×0.50 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-15T09:57:50Z`): `93` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/97.85 PEN** en **41** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
