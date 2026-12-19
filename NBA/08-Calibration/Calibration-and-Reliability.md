---
date_generated: 2026-12-19T02:36:14Z
brier_score: 0.24657
log_loss: 0.68668
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.24657` (Baseline ingenuo: `0.25303`)
- **Log Loss combinado (ensemble calibrado)**: `0.68668` (Baseline ingenuo: `0.70081`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.24657` vs mercado `0.24105`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
