---
date_generated: 2026-12-26T19:26:53Z
brier_score: 0.24290
log_loss: 0.67845
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.24290` (Baseline ingenuo: `0.25427`)
- **Log Loss combinado (ensemble calibrado)**: `0.67845` (Baseline ingenuo: `0.70351`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.24290` vs mercado `0.23904`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
