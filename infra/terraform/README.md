# GCP Phase 0 Foundation (`us-central1`, 100% First-Party Services)

Provisions the NBA Betting Intelligence Google Cloud foundation using **exclusively first-party (1P) GCP services** covered by GCP credits (**$0 external API fees, $0 Marketplace 3P products, $0 Serverless VPC Connector**).

## Resources Provisioned
- **Networking (`network.tf`)**: Custom VPC + subnet with Private Google Access + Private Service Access peering for Cloud SQL (zero Public IPv4 charges; Cloud Run uses Direct VPC Egress).
- **Lakehouse (`storage_lakehouse.tf`)**: GCS Bronze WORM bucket (`<project>-nba-bronze`), GCS Models/Artifacts bucket (`<project>-nba-models`), BigQuery `nba_silver` & `nba_gold` in `us-central1`.
- **Database (`database.tf`)**: Cloud SQL PostgreSQL 16 (Private IP, TLS `ENCRYPTED_ONLY`, PITR + 30-day backups, Zonal `~$35/mo` default or Regional HA `~$180/mo` toggle).
- **Orchestration (`orchestration.tf`)**: Cloud Tasks queue (`nba-game-windows`), Pub/Sub topics + Dead-Letter Queue (`nba-alerts-dlq`), Cloud Scheduler jobs (`14:00 UTC` daily discovery, `09:00 UTC` nightly settlement, Mondays `08:00 UTC` Vertex AI GPU retrain).
- **Compute & IAM (`compute_and_iam.tf`)**: Artifact Registry (`nba-intel`), least-privilege Service Accounts, GitHub Actions Workload Identity Federation (OIDC, zero JSON keys), Secret Manager shells, Cloud Run v2 `nba-worker` (with `SIMULATION_ONLY=true`) and VPC-attached `nba-db-migrate` job, optional billing budget alerts (50%/80%/100%).

## Bootstrap Sequence
```bash
cd infra/terraform
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your project_id and optional billing_account_id
terraform init
terraform plan -out=tfplan
terraform apply tfplan
```
