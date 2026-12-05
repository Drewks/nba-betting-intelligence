---
date_generated: 2026-12-05T19:15:37Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2026-12-05
predictions_count: 49
observed_settled_bets: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2026-12-05

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2026-12-05T19:15:37Z`
- **Jornada evaluada**: `2026-12-05`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/97.85 PEN`** (`S/-2.15 PEN` en `41` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `2`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `49`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `56`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `PHI @ ATL` | `moneyline` | **HOME** | — | 2.050 | 0.4878 | 0.4973 | +1.96% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `spread` | **HOME** | 1.5 | 1.971 | 0.5074 | 0.5123 | +0.97% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `moneyline` | **HOME** | — | 1.980 | 0.5049 | 0.5091 | +0.83% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `moneyline` | **HOME** | — | 1.962 | 0.5098 | 0.5120 | +0.44% | `Pinnacle [LIVE_API]` |
| `SAS @ DAL` | `moneyline` | **HOME** | — | 3.740 | 0.2674 | 0.2663 | -0.39% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `spread` | **HOME** | 1.0 | 1.917 | 0.5215 | 0.5047 | -0.61% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `spread` | **HOME** | 1.0 | 1.935 | 0.5169 | 0.4991 | -0.84% | `Pinnacle [LIVE_API]` |
| `SAS @ DAL` | `total_points` | **UNDER** | 224.0 | 1.943 | 0.5146 | 0.4989 | -0.91% | `Pinnacle [LIVE_API]` |
| `SAS @ DAL` | `total_points` | **UNDER** | 224.0 | 2.000 | 0.5000 | 0.4837 | -1.13% | `Pinnacle [LIVE_API]` |
| `PHI @ ATL` | `total_points` | **UNDER** | 227.0 | 1.930 | 0.5181 | 0.5013 | -1.21% | `Pinnacle (LineShop)` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/97.85 PEN en 41 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control)
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.00% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.00% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.99% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.01% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.02% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.98% <= threshold 2.00%
- `ESPN_401909450_2026-12-05_PHI_AT_ATL` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.98% <= threshold 2.00%
- `ESPN_401909451_2026-12-05_SAS_AT_DAL` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.19% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 22 (31) | -1.72% | [-3.95%, +0.51%] | `INCONCLUSIVE` | ×1.00 |
| `total_points` | 29 (43) | -3.21% | [-4.90%, -1.52%] | `NO_EDGE` | ×0.50 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-01T01:42:50Z`): `26` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/97.85 PEN** en **41** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
