# Backtest con cuotas reales (consenso de apertura/cierre, sin margen)

- Generado: `2026-12-08T01:45:51Z`
- Market data: minmaxxxer, 'NBA closing lines and ATS results' (HuggingFace), CC BY 4.0 — consensus no-vig opening/closing lines (median across bookmakers).
- Periodo de prueba desde `2025-01-01` | partidos con mercado emparejado: `2487`
- Reentrenamiento cada `7` días | margen supuesto `4.5%` | pesos efectivos del modelo a la apertura (`12.0 h` antes del inicio): moneyline `0.28`, totales `0.30` | calendario `market_anchor_schedule` (`horizon_hours=12`, `decay_power=1`; peso apertura→cierre: moneyline `0.28→0.11`, totales `0.30→0.00`, spread `0.24→0.02`) | EV mínimo `2%` | tope cuota Moneyline `2.8`

## 1. Calidad probabilística fuera de muestra (todos los partidos)

| Serie | Mercado | N | Brier | LogLoss |
| :--- | :--- | ---: | ---: | ---: |
| `model_raw` | moneyline | 2487 | 0.20615 | 0.59835 |
| `model_calibrated` | moneyline | 2487 | 0.20648 | 0.59916 |
| `model_anchored_production` | moneyline | 2487 | 0.20213 | 0.58869 |
| `market_open` | moneyline | 2487 | 0.20245 | 0.58920 |
| `market_close` | moneyline | 2487 | 0.19867 | 0.57989 |
| `model_raw` | totals (línea de apertura) | 2487 | 0.25256 | 0.69908 |
| `model_calibrated` | totals (línea de apertura) | 2487 | 0.24990 | 0.69310 |
| `model_anchored_production` | totals (línea de apertura) | 2487 | 0.24953 | 0.69220 |
| `market_open_assumed_0.5` | totals (línea de apertura) | 2487 | 0.25000 | 0.69315 |
| `market_close_normal_approx` | totals (línea de apertura) | 2487 | 0.24318 | 0.67932 |

## 2. Apuestas simuladas (reglas de producción, precio de apertura)

- Apuestas: `12` (ganadas `6` / liquidadas `12`, push `0`)
- **Stake fijo S/1**: neto `S/+1.54` | ROI `12.81%` | IC95 bootstrap `[-65.2018%, 79.7796%]` | MaxDD `3.37%`
- **Stake Kelly 25%** (S/1.00–S/10.00): banca final `S/101.62` | ROI `12.93%` | stake medio `S/1.04` | MaxDD `3.56%`
- **CLV vs cierre sin margen**: media `-2.163%` | gana al cierre `0.3333` | IC95 `[-8.8445%, 4.7828%]`

| Grupo | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| :--- | ---: | ---: | ---: | ---: |
| mercado: `moneyline` | 10 | 4 | -2.9% [-100.0, 76.5] | -1.834% [-10.2, 6.7] |
| mercado: `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2024-25` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2025-26` | 7 | 4 | 38.71% [-66.9, 124.7] | -2.019% [-12.4, 7.9] |
| temporada: `2026-27` | 3 | 0 | -100.0% [-100.0, -100.0] | -1.404% [-9.3, 9.1] |

## 3. Sensibilidad al margen supuesto

| Margen | Mercado | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 4.5% | `moneyline` | 10 | 4 | -2.9% [-100.0, 76.5] | -1.834% [-10.2, 6.7] |
| 4.5% | `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| 2.5% | `moneyline` | 179 | 101 | 8.36% [-6.5, 24.0] | 0.171% [-1.6, 2.0] |
| 2.5% | `total_points` | 56 | 33 | 14.98% [-7.8, 37.3] | 3.732% [-1.0, 8.7] |

## 4. ¿El modelo anticipa el movimiento de línea? (todos los partidos, sin reglas de apuesta)

Correlación entre la discrepancia del modelo con la apertura y el movimiento apertura→cierre.

| Temporada | Mercado | N | Correlación [IC95] | Acierto de dirección |
| :--- | :--- | ---: | ---: | ---: |
| 2024-25 | moneyline | 830 | +0.079 [-0.016, +0.167] | 52.8% |
| 2024-25 | totals | 758 | +0.286 [+0.214, +0.352] | 62.4% |
| 2025-26 | moneyline | 1301 | +0.181 [+0.095, +0.273] | 57.4% |
| 2025-26 | totals | 1165 | +0.247 [+0.188, +0.298] | 59.2% |
| 2026-27 | moneyline | 330 | +0.231 [+0.138, +0.316] | 53.9% |
| 2026-27 | totals | 295 | +0.249 [+0.139, +0.356] | 53.2% |
| ALL | moneyline | 2461 | +0.146 [+0.086, +0.212] | 55.4% |
| ALL | totals | 2218 | +0.262 [+0.212, +0.312] | 59.5% |

## 5. Holdout Congelado, Corrección Múltiple y Pistas Shadow

- Protocolo congelado: `V9_FROZEN_2026_11_27` | Desarrollo (`2024-25,2025-26`): `2155` juegos, `9` bets, ROI `50.42%`, CLV `-2.416%` | Holdout de temporada CONTAMINADO (visto en reportes previos al freeze) (`2026-27`): `332` juegos, `3` bets, ROI `-100.0%`
- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, único fuera de muestra real): `62` juegos, `0` bets, ROI `None%`, CLV `None%`
- Pruebas múltiples (`trials=20`, Bonferroni): ROI p-raw=`0.359533`, p-bonf=`1.0` | CLV p-raw=`0.670604`, p-bonf=`1.0`
- **Uncapped Shadow (1u sin mínimos ni tope diario)**: `490` señales, ROI 1u `6.9%`, CLV medio `-0.385%`
- **Totals CLV-Targeted (1u anticipación cierre, sin holdout en fit)**: `1566` bets, ROI 1u `2.42%`, CLV `-0.348%`, pendiente final `15.404253` (`n=2155`)

## Supuestos
- Precio apostable = cuota justa de apertura / (1 + margen). La fuente publica probabilidades sin margen, no precios de casas.
- Totales: la línea principal de apertura es la más cercana a 50/50 (p=0.50); el cierre a esa línea se aproxima con un modelo normal (σ=18).
- Las features usan solo partidos que empezaron antes del primer partido de la jornada; los calibradores y el estimador de cierre solo observaciones previas en desarrollo.
- Anclaje modelo/mercado con la función de decisión de producción (`evaluate_scheduled_market_opportunity`): mismo calendario, mismo manejo de steam y mismas guardas previas a la apuesta de `config.execution` (EV plausible máximo, cuotas largas, ancho conformal). La fuente no publica la hora de la línea de apertura: se asume publicada al menos `12.0 h` antes del inicio (≥ `horizon_hours`), así que el calendario da sus pesos de apertura. Steam = 0: al decidir solo se conoce la línea de apertura (usar el cierre sería información futura).
