---
date_generated: 2026-12-26T19:26:48Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2026-12-26
predictions_count: 213
observed_settled_bets: 41
observed_bankroll_pen: 97.85
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2026-12-26

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2026-12-26T19:26:48Z`
- **Jornada evaluada**: `2026-12-26`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/97.85 PEN`** (`S/-2.15 PEN` en `41` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `6`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `213`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `240`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `DEN @ GSW` | `moneyline` | **HOME** | — | 2.680 | 0.3731 | 0.3822 | +2.43% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `moneyline` | **HOME** | — | 2.680 | 0.3731 | 0.3819 | +2.35% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `moneyline` | **HOME** | — | 2.670 | 0.3745 | 0.3832 | +2.32% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `spread` | **HOME** | 4.5 | 2.020 | 0.4950 | 0.4991 | +0.82% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `spread` | **HOME** | 4.5 | 2.020 | 0.4950 | 0.4989 | +0.78% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `spread` | **HOME** | 5.0 | 1.943 | 0.5146 | 0.5035 | +0.37% | `Pinnacle [LIVE_API]` |
| `DEN @ GSW` | `moneyline` | **HOME** | — | 2.510 | 0.3984 | 0.3995 | +0.27% | `Pinnacle [LIVE_API]` |
| `POR @ WAS` | `moneyline` | **HOME** | — | 2.900 | 0.3448 | 0.3450 | +0.05% | `Pinnacle [LIVE_API]` |
| `CHA @ ATL` | `total_points` | **OVER** | 214.5 | 1.940 | 0.5155 | 0.5156 | +0.03% | `Pinnacle (LineShop)` |
| `NOP @ BKN` | `moneyline` | **HOME** | — | 1.752 | 0.5708 | 0.5703 | -0.09% | `Pinnacle [LIVE_API]` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/97.85 PEN en 41 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control)
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.60% <= threshold 2.00%
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -6.38% <= threshold 2.00%
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.71% <= threshold 2.00%
- `ESPN_401909100_2026-12-26_OKC_AT_MIN` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -3.21% <= threshold 2.00%
- `ESPN_401909100_2026-12-26_OKC_AT_MIN` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -4.79% <= threshold 2.00%
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -5.27% <= threshold 2.00%
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`moneyline` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.57% <= threshold 2.00%
- `ESPN_401909101_2026-12-26_DEN_AT_GSW` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.58% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 46 (77) | -2.54% | [-4.12%, -0.97%] | `NO_EDGE` | ×0.50 |
| `total_points` | 31 (45) | -3.03% | [-4.64%, -1.42%] | `NO_EDGE` | ×0.50 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-21T20:59:58Z`): `154` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/97.85 PEN** en **41** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
