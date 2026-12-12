---
date_generated: 2026-12-12T12:29:35Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2026-12-12
predictions_count: 44
observed_settled_bets: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2026-12-12

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2026-12-12T12:29:35Z`
- **Jornada evaluada**: `2026-12-12`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/97.85 PEN`** (`S/-2.15 PEN` en `41` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `2`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `44`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `50`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `SAS @ BOS` | `moneyline` | **HOME** | — | 2.180 | 0.4587 | 0.4647 | +1.29% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `moneyline` | **HOME** | — | 2.160 | 0.4630 | 0.4670 | +0.88% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `moneyline` | **HOME** | — | 2.130 | 0.4695 | 0.4730 | +0.76% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `moneyline` | **HOME** | — | 2.220 | 0.4505 | 0.4494 | -0.24% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `spread` | **HOME** | 2.0 | 1.990 | 0.5025 | 0.4864 | -0.54% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `spread` | **HOME** | 2.0 | 1.971 | 0.5074 | 0.4902 | -0.77% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `spread` | **HOME** | 2.0 | 1.962 | 0.5098 | 0.4916 | -0.93% | `Pinnacle [LIVE_API]` |
| `MIL @ MEM` | `moneyline` | **AWAY** | — | 4.150 | 0.2410 | 0.2384 | -1.05% | `Pinnacle [LIVE_API]` |
| `SAS @ BOS` | `total_points` | **OVER** | 211.5 | 1.930 | 0.5181 | 0.5094 | -1.68% | `1xBet (LineShop)` |
| `MIL @ MEM` | `moneyline` | **AWAY** | — | 4.040 | 0.2475 | 0.2430 | -1.82% | `Pinnacle [LIVE_API]` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/97.85 PEN en 41 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control)
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.68% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -5.32% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`moneyline` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV 1.29% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`spread` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.54% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.84% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.06% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`spread` - `AWAY`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.96% <= threshold 2.00%
- `ESPN_401909456_2026-12-12_SAS_AT_BOS` (`moneyline` - `AWAY`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -5.18% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 26 (41) | -2.30% | [-4.46%, -0.14%] | `NO_EDGE` | ×0.50 |
| `total_points` | 29 (43) | -3.21% | [-4.90%, -1.52%] | `NO_EDGE` | ×0.50 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-08T01:45:51Z`): `62` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/97.85 PEN** en **41** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
