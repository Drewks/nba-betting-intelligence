---
date_generated: 2026-12-06T16:00:54Z
brier_score: 0.24740
log_loss: 0.68925
---
# Seguimiento de Calibración Probabilística (`model_calibrator`)

- **Brier Score combinado (ensemble calibrado)**: `0.24740` (Baseline ingenuo: `0.25714`)
- **Log Loss combinado (ensemble calibrado)**: `0.68925` (Baseline ingenuo: `0.70974`)
- **Frente al mercado sin margen (mismos partidos)**: modelo `0.24740` vs mercado `0.24599`
- **Política de recalibración**: Calibración logística (`N >= 30`) e isotónica (`N >= 100`) entrenadas exclusivamente con partidos finalizados antes del timestamp de corte.
