---
date_generated: 2027-01-02T14:10:33Z
brier_score: 0.23646
log_loss: 0.66488
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.23646` (Baseline ingenuo: `0.24843`)
- **Log Loss combinado (ensemble calibrado)**: `0.66488` (Baseline ingenuo: `0.69185`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.23646` vs mercado `0.23361`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
