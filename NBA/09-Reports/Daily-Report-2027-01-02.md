---
date_generated: 2027-01-02T14:10:27Z
report_type: daily_report
model_versions: [model_f_ensemble_v9, model_a_baseline_v1, model_b_elo_v8, model_c_point_margin_v9, model_d_total_points_v9, model_e_lightgbm_v9, model_g_ml_montecarlo_v9, model_h_ridge_rapm_v9]
period_evaluated: 2027-01-02
predictions_count: 302
observed_settled_bets: 42
observed_bankroll_pen: 96.84
simulation_only: true
---
# Informe Diario NBA Betting Intelligence — 2027-01-02

## 1. Metadatos de Ejecución y Estado de Banca Observada
- **Fecha de generación (UTC)**: `2027-01-02T14:10:27Z`
- **Jornada evaluada**: `2027-01-02`
- **Versión de modelo activa**: `model_f_ensemble_v9` (Submodelos `model_b_elo_v8`, `model_c_point_margin_v9`, `model_d_total_points_v9`, `model_e_lightgbm_v9`, `model_g_ml_montecarlo_v9`, `model_h_ridge_rapm_v9`)
- **Bankroll virtual inicial**: `S/100.00 PEN`
- **Bankroll observado liquidado actual**: **`S/96.84 PEN`** (`S/-3.16 PEN` en `42` apuestas observadas liquidadas)
- **Modo de apuesta activo**: `Kelly Fraccional (25%) | Máx. 3 selecciones/jornada | EV >= 2.0%`
- **Partidos evaluados**: `7`
- **Partidos descartados por falta de datos/cuotas**: `0`
- **Predicciones emitidas**: `302`
- **Apuestas simuladas registradas en la jornada**: `0` (límite diario: 3, Kelly Fraccional (25%), EV >= 2.0%)
- **Decisiones NO_BET registradas**: `302`
- **Resultados pendientes globales**: `0`

## 2. Partidos Descartados por Falta de Datos o Cuotas
- Ningún partido descartado por falta de variables esenciales en el lote validado.

## 3. Predicciones Disponibles, Cuotas y Valor Esperado (Top 10 por EV, último ciclo de cada partido)

| Partido | Mercado | Selección | Línea | Cuota Dec. | Prob. Implícita Bruta | Prob. Estimada (Cal.) | EV (%) | Proveedor |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- |
| `DAL @ HOU` | `moneyline` | **AWAY** | — | 6.550 | 0.1527 | 0.1781 | +16.68% | `Pinnacle [LIVE_API]` |
| `PHI @ MIL` | `moneyline` | **HOME** | — | 5.170 | 0.1934 | 0.1980 | +2.35% | `Pinnacle [LIVE_API]` |
| `LAC @ TOR` | `total_points` | **OVER** | 218.0 | 1.940 | 0.5155 | 0.5090 | +0.85% | `Pinnacle (LineShop)` |
| `NYK @ DEN` | `moneyline` | **HOME** | — | 1.606 | 0.6226 | 0.6200 | -0.43% | `Pinnacle [LIVE_API]` |
| `DAL @ HOU` | `spread` | **AWAY** | 13.5 | 1.990 | 0.5025 | 0.4972 | -1.05% | `Pinnacle [LIVE_API]` |
| `DAL @ HOU` | `spread` | **AWAY** | 13.0 | 1.971 | 0.5074 | 0.4922 | -1.10% | `Pinnacle [LIVE_API]` |
| `ORL @ DET` | `moneyline` | **AWAY** | — | 3.240 | 0.3086 | 0.3051 | -1.14% | `Pinnacle [LIVE_API]` |
| `ORL @ DET` | `total_points` | **OVER** | 212.0 | 1.930 | 0.5181 | 0.5011 | -1.20% | `Pinnacle (LineShop)` |
| `BOS @ UTA` | `moneyline` | **AWAY** | — | 1.309 | 0.7642 | 0.7538 | -1.36% | `Pinnacle [LIVE_API]` |
| `LAC @ TOR` | `total_points` | **OVER** | 219.5 | 2.000 | 0.5000 | 0.4931 | -1.38% | `Matchbook (LineShop)` |

## 4. Apuestas Simuladas (Paper Trading — Banca Observada S/96.84 PEN en 42 Apuestas Liquidadas)

| Bet ID | Partido | Mercado | Selección | Cuota | Prob. Est. | EV (%) | Stake Virtual | Estado | Beneficio Neto |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | ---: | :--- | ---: |
| — | — | — | **NO BET** | — | — | — | S/0.00 | `NO_BET` | S/0.00 |

## 5. Registro de Decisiones NO_BET (Muestra de Control, decisiones más recientes)
- `ESPN_401910242_2027-01-02_NYK_AT_DEN` (`moneyline` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -0.43% <= threshold 2.00%
- `ESPN_401910242_2027-01-02_NYK_AT_DEN` (`total_points` - `UNDER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.49% <= threshold 2.00%
- `ESPN_401910242_2027-01-02_NYK_AT_DEN` (`spread` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.58% <= threshold 2.00%
- `ESPN_401910241_2027-01-02_CLE_AT_CHA` (`moneyline` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -1.62% <= threshold 2.00%
- `ESPN_401910241_2027-01-02_CLE_AT_CHA` (`spread` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.27% <= threshold 2.00%
- `ESPN_401910242_2027-01-02_NYK_AT_DEN` (`spread` - `HOME`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.38% <= threshold 2.00%
- `ESPN_401910241_2027-01-02_CLE_AT_CHA` (`spread` - `AWAY`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.47% <= threshold 2.00%
- `ESPN_401910241_2027-01-02_CLE_AT_CHA` (`total_points` - `OVER`): **NO_BET** [EV_BELOW_THRESHOLD] — EV -2.71% <= threshold 2.00%

## 6. Evidencia de Ventaja (CLV y Holdout hacia Adelante)

| Mercado | Partidos (señales) | CLV medio | IC95 (t, por partido) | Veredicto | Kelly aplicado |
| :--- | ---: | ---: | :--- | :--- | ---: |
| `moneyline` | 18 (37) | -3.13% | [-7.80%, +1.54%] | `INCONCLUSIVE` | ×1.00 |
| `spread` | 1 (1) | n/d | n/d | `INSUFFICIENT_SAMPLE` | ×1.00 |
| `total_points` | 3 (3) | -5.74% | [-29.30%, +17.83%] | `INSUFFICIENT_SAMPLE` | ×1.00 |

- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, backtest `2026-12-28T22:17:38Z`): `208` partidos, `0` apuestas, ROI `n/d`, CLV `n/d`. Es la única evidencia fuera de muestra real.

## 7. Limitaciones Documentadas
- Todas las operaciones son estrictamente simuladas sobre el bankroll virtual inicial de **S/100.00 PEN** (bankroll observado liquidado actual: **S/96.84 PEN** en **42** apuestas observadas).
- Cuando una fuente externa no proporciona cuota verificable antes del inicio del partido (`captured_at < game_start_time`), el sistema bloquea el cálculo de EV y registra `NO_BET`.
