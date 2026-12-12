---
date_generated: 2026-12-12T12:29:39Z
brier_score: 0.25351
log_loss: 0.70199
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.25351` (Baseline ingenuo: `0.26008`)
- **Log Loss combinado (ensemble calibrado)**: `0.70199` (Baseline ingenuo: `0.71574`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.25351` vs mercado `0.24603`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
