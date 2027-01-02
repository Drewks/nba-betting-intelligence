# Backtest con cuotas reales (consenso de apertura/cierre, sin margen)

- Generado: `2026-12-28T22:17:38Z`
- Market data: minmaxxxer, 'NBA closing lines and ATS results' (HuggingFace), CC BY 4.0 — consensus no-vig opening/closing lines (median across bookmakers).
- Periodo de prueba desde `2025-01-01` | partidos con mercado emparejado: `2633`
- Reentrenamiento cada `7` días | margen supuesto `4.5%` | pesos efectivos del modelo a la apertura (`12.0 h` antes del inicio): moneyline `0.28`, totales `0.30` | calendario `market_anchor_schedule` (`horizon_hours=12`, `decay_power=1`; peso apertura→cierre: moneyline `0.28→0.11`, totales `0.30→0.00`, spread `0.24→0.02`) | EV mínimo `2%` | tope cuota Moneyline `2.8`

## 1. Calidad probabilística fuera de muestra (todos los partidos)

| Serie | Mercado | N | Brier | LogLoss |
| :--- | :--- | ---: | ---: | ---: |
| `model_raw` | moneyline | 2633 | 0.20729 | 0.60096 |
| `model_calibrated` | moneyline | 2633 | 0.20757 | 0.60165 |
| `model_anchored_production` | moneyline | 2633 | 0.20323 | 0.59120 |
| `market_open` | moneyline | 2633 | 0.20356 | 0.59174 |
| `market_close` | moneyline | 2633 | 0.19997 | 0.58306 |
| `model_raw` | totals (línea de apertura) | 2633 | 0.25227 | 0.69847 |
| `model_calibrated` | totals (línea de apertura) | 2633 | 0.24979 | 0.69286 |
| `model_anchored_production` | totals (línea de apertura) | 2633 | 0.24951 | 0.69217 |
| `market_open_assumed_0.5` | totals (línea de apertura) | 2633 | 0.25000 | 0.69315 |
| `market_close_normal_approx` | totals (línea de apertura) | 2633 | 0.24358 | 0.68015 |

## 2. Apuestas simuladas (reglas de producción, precio de apertura)

- Apuestas: `12` (ganadas `6` / liquidadas `12`, push `0`)
- **Stake fijo S/1**: neto `S/+1.54` | ROI `12.81%` | IC95 bootstrap `[-65.2018%, 79.7796%]` | MaxDD `3.37%`
- **Stake Kelly 25%** (S/1.00–S/10.00): banca final `S/101.64` | ROI `13.11%` | stake medio `S/1.04` | MaxDD `3.54%`
- **CLV vs cierre sin margen**: media `-1.862%` | gana al cierre `0.3333` | IC95 `[-8.6203%, 4.6403%]`

| Grupo | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| :--- | ---: | ---: | ---: | ---: |
| mercado: `moneyline` | 10 | 4 | -2.9% [-100.0, 76.5] | -1.473% [-9.5, 7.4] |
| mercado: `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2024-25` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2025-26` | 7 | 4 | 38.71% [-66.9, 124.7] | -2.019% [-12.4, 7.9] |
| temporada: `2026-27` | 3 | 0 | -100.0% [-100.0, -100.0] | -0.199% [-5.7, 9.2] |

## 3. Sensibilidad al margen supuesto

| Margen | Mercado | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 4.5% | `moneyline` | 10 | 4 | -2.9% [-100.0, 76.5] | -1.473% [-9.5, 7.4] |
| 4.5% | `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| 2.5% | `moneyline` | 199 | 113 | 9.7% [-4.9, 23.3] | 0.031% [-1.7, 1.6] |
| 2.5% | `total_points` | 56 | 33 | 14.98% [-7.8, 37.3] | 3.732% [-1.0, 8.7] |

## 4. ¿El modelo anticipa el movimiento de línea? (todos los partidos, sin reglas de apuesta)

Correlación entre la discrepancia del modelo con la apertura y el movimiento apertura→cierre.

| Temporada | Mercado | N | Correlación [IC95] | Acierto de dirección |
| :--- | :--- | ---: | ---: | ---: |
| 2024-25 | moneyline | 830 | +0.079 [-0.016, +0.167] | 52.8% |
| 2024-25 | totals | 758 | +0.286 [+0.214, +0.352] | 62.4% |
| 2025-26 | moneyline | 1301 | +0.181 [+0.095, +0.273] | 57.4% |
| 2025-26 | totals | 1165 | +0.247 [+0.188, +0.298] | 59.2% |
| 2026-27 | moneyline | 474 | +0.221 [+0.130, +0.306] | 54.0% |
| 2026-27 | totals | 422 | +0.237 [+0.137, +0.337] | 53.5% |
| ALL | moneyline | 2605 | +0.148 [+0.091, +0.198] | 55.3% |
| ALL | totals | 2345 | +0.261 [+0.222, +0.307] | 59.2% |

## 5. Holdout Congelado, Corrección Múltiple y Pistas Shadow

- Protocolo congelado: `V9_FROZEN_2026_11_27` | Desarrollo (`2024-25,2025-26`): `2155` juegos, `9` bets, ROI `50.42%`, CLV `-2.416%` | Holdout de temporada CONTAMINADO (visto en reportes previos al freeze) (`2026-27`): `478` juegos, `3` bets, ROI `-100.0%`
- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, único fuera de muestra real): `208` juegos, `0` bets, ROI `None%`, CLV `None%`
- Pruebas múltiples (`trials=20`, Bonferroni): ROI p-raw=`0.359533`, p-bonf=`1.0` | CLV p-raw=`0.649092`, p-bonf=`1.0`
- **Uncapped Shadow (1u sin mínimos ni tope diario)**: `516` señales, ROI 1u `6.73%`, CLV medio `-0.404%`
- **Totals CLV-Targeted (1u anticipación cierre, sin holdout en fit)**: `1628` bets, ROI 1u `2.98%`, CLV `-0.371%`, pendiente final `15.404253` (`n=2155`)

## Supuestos
- Precio apostable = cuota justa de apertura / (1 + margen). La fuente publica probabilidades sin margen, no precios de casas.
- Totales: la línea principal de apertura es la más cercana a 50/50 (p=0.50); el cierre a esa línea se aproxima con un modelo normal (σ=18).
- Las features usan solo partidos que empezaron antes del primer partido de la jornada; los calibradores y el estimador de cierre solo observaciones previas en desarrollo.
- Anclaje modelo/mercado con la función de decisión de producción (`evaluate_scheduled_market_opportunity`): mismo calendario, mismo manejo de steam y mismas guardas previas a la apuesta de `config.execution` (EV plausible máximo, cuotas largas, ancho conformal). La fuente no publica la hora de la línea de apertura: se asume publicada al menos `12.0 h` antes del inicio (≥ `horizon_hours`), así que el calendario da sus pesos de apertura. Steam = 0: al decidir solo se conoce la línea de apertura (usar el cierre sería información futura).
