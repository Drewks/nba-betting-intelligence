# Backtest con cuotas reales (consenso de apertura/cierre, sin margen)

- Generado: `2026-12-01T01:42:50Z`
- Market data: minmaxxxer, 'NBA closing lines and ATS results' (HuggingFace), CC BY 4.0 — consensus no-vig opening/closing lines (median across bookmakers).
- Periodo de prueba desde `2025-01-01` | partidos con mercado emparejado: `2451`
- Reentrenamiento cada `7` días | margen supuesto `4.5%` | pesos efectivos del modelo a la apertura (`12.0 h` antes del inicio): moneyline `0.28`, totales `0.30` | calendario `market_anchor_schedule` (`horizon_hours=12`, `decay_power=1`; peso apertura→cierre: moneyline `0.28→0.11`, totales `0.30→0.00`, spread `0.24→0.02`) | EV mínimo `2%` | tope cuota Moneyline `2.8`

## 1. Calidad probabilística fuera de muestra (todos los partidos)

| Serie | Mercado | N | Brier | LogLoss |
| :--- | :--- | ---: | ---: | ---: |
| `model_raw` | moneyline | 2451 | 0.20560 | 0.59697 |
| `model_calibrated` | moneyline | 2451 | 0.20593 | 0.59776 |
| `model_anchored_production` | moneyline | 2451 | 0.20160 | 0.58741 |
| `market_open` | moneyline | 2451 | 0.20194 | 0.58797 |
| `market_close` | moneyline | 2451 | 0.19810 | 0.57860 |
| `model_raw` | totals (línea de apertura) | 2451 | 0.25261 | 0.69919 |
| `model_calibrated` | totals (línea de apertura) | 2451 | 0.24991 | 0.69312 |
| `model_anchored_production` | totals (línea de apertura) | 2451 | 0.24952 | 0.69220 |
| `market_open_assumed_0.5` | totals (línea de apertura) | 2451 | 0.25000 | 0.69315 |
| `market_close_normal_approx` | totals (línea de apertura) | 2451 | 0.24322 | 0.67940 |

## 2. Apuestas simuladas (reglas de producción, precio de apertura)

- Apuestas: `12` (ganadas `6` / liquidadas `12`, push `0`)
- **Stake fijo S/1**: neto `S/+1.54` | ROI `12.81%` | IC95 bootstrap `[-64.5636%, 78.8292%]` | MaxDD `3.37%`
- **Stake Kelly 25%** (S/1.00–S/10.00): banca final `S/101.54` | ROI `12.32%` | stake medio `S/1.04` | MaxDD `3.60%`
- **CLV vs cierre sin margen**: media `-2.144%` | gana al cierre `0.3333` | IC95 `[-9.2498%, 4.4787%]`

| Grupo | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| :--- | ---: | ---: | ---: | ---: |
| mercado: `moneyline` | 10 | 4 | -2.9% [-100.0, 80.7] | -1.811% [-9.8, 6.9] |
| mercado: `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2024-25` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| temporada: `2025-26` | 8 | 4 | 21.38% [-71.7, 107.9] | -2.892% [-12.0, 6.3] |
| temporada: `2026-27` | 2 | 0 | -100.0% [-100.0, -100.0] | 2.514% [-4.1, 9.1] |

## 3. Sensibilidad al margen supuesto

| Margen | Mercado | Apuestas | Ganadas | ROI stake fijo [IC95] | CLV medio [IC95] |
| ---: | :--- | ---: | ---: | ---: | ---: |
| 4.5% | `moneyline` | 10 | 4 | -2.9% [-100.0, 80.7] | -1.811% [-9.8, 6.9] |
| 4.5% | `total_points` | 2 | 2 | 91.39% [91.4, 91.4] | -3.808% [-8.5, 0.9] |
| 2.5% | `moneyline` | 179 | 102 | 10.03% [-4.9, 25.2] | 0.063% [-1.7, 1.9] |
| 2.5% | `total_points` | 60 | 36 | 17.07% [-3.9, 37.9] | 3.826% [-0.5, 8.4] |

## 4. ¿El modelo anticipa el movimiento de línea? (todos los partidos, sin reglas de apuesta)

Correlación entre la discrepancia del modelo con la apertura y el movimiento apertura→cierre.

| Temporada | Mercado | N | Correlación [IC95] | Acierto de dirección |
| :--- | :--- | ---: | ---: | ---: |
| 2024-25 | moneyline | 830 | +0.078 [-0.017, +0.167] | 52.9% |
| 2024-25 | totals | 758 | +0.286 [+0.214, +0.352] | 62.4% |
| 2025-26 | moneyline | 1301 | +0.181 [+0.095, +0.273] | 57.3% |
| 2025-26 | totals | 1166 | +0.247 [+0.188, +0.298] | 59.2% |
| 2026-27 | moneyline | 292 | +0.268 [+0.183, +0.359] | 54.8% |
| 2026-27 | totals | 264 | +0.223 [+0.100, +0.338] | 51.9% |
| ALL | moneyline | 2423 | +0.149 [+0.091, +0.208] | 55.5% |
| ALL | totals | 2188 | +0.260 [+0.214, +0.311] | 59.4% |

## 5. Holdout Congelado, Corrección Múltiple y Pistas Shadow

- Protocolo congelado: `V9_FROZEN_2026_11_27` | Desarrollo (`2024-25,2025-26`): `2155` juegos, `10` bets, ROI `35.38%`, CLV `-3.075%` | Holdout de temporada CONTAMINADO (visto en reportes previos al freeze) (`2026-27`): `296` juegos, `2` bets, ROI `-100.0%`
- **Holdout hacia adelante** (partidos desde `2026-11-27T00:00:00Z`, único fuera de muestra real): `26` juegos, `0` bets, ROI `None%`, CLV `None%`
- Pruebas múltiples (`trials=20`, Bonferroni): ROI p-raw=`0.359533`, p-bonf=`1.0` | CLV p-raw=`0.669265`, p-bonf=`1.0`
- **Uncapped Shadow (1u sin mínimos ni tope diario)**: `483` señales, ROI 1u `6.84%`, CLV medio `-0.351%`
- **Totals CLV-Targeted (1u anticipación cierre, sin holdout en fit)**: `1546` bets, ROI 1u `2.5%`, CLV `-0.361%`, pendiente final `15.40619` (`n=2155`)

## Supuestos
- Precio apostable = cuota justa de apertura / (1 + margen). La fuente publica probabilidades sin margen, no precios de casas.
- Totales: la línea principal de apertura es la más cercana a 50/50 (p=0.50); el cierre a esa línea se aproxima con un modelo normal (σ=18).
- Las features usan solo partidos que empezaron antes del primer partido de la jornada; los calibradores y el estimador de cierre solo observaciones previas en desarrollo.
- Anclaje modelo/mercado con la función de decisión de producción (`evaluate_scheduled_market_opportunity`): mismo calendario, mismo manejo de steam y mismas guardas previas a la apuesta de `config.execution` (EV plausible máximo, cuotas largas, ancho conformal). La fuente no publica la hora de la línea de apertura: se asume publicada al menos `12.0 h` antes del inicio (≥ `horizon_hours`), así que el calendario da sus pesos de apertura. Steam = 0: al decidir solo se conoce la línea de apertura (usar el cierre sería información futura).
