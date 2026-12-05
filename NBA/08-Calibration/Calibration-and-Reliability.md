---
date_generated: 2026-12-05T19:15:40Z
brier_score: 0.24647
log_loss: 0.68740
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.24647` (Baseline ingenuo: `0.25705`)
- **Log Loss combinado (ensemble calibrado)**: `0.68740` (Baseline ingenuo: `0.71041`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.24647` vs mercado `0.24583`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
