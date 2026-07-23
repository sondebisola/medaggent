# Phase 1 -- Detection

Polls Azure for deployed models vs. catalog-available models, filters to
DataZoneStandard (USA)-eligible candidates, and writes new ones to a
BigQuery decision ledger. This phase does nothing else -- no evaluation,
no approval, no deployment. It just tells you what's new.

## Deploy order

### 1. Create the ledger table (once, manually)

```bash
bq query --use_legacy_sql=false < sql/create_ledger_table.sql
```

Or paste the contents of `sql/create_ledger_table.sql` into the BigQuery
console. This only needs to be run once, ever -- not part of the pipeline.

### 2. Build and push the container

```bash
cd src
gcloud builds submit --tag us-central1-docker.pkg.dev/PROJECT_ID/model-watcher/detector:latest
```

Swap in your actual Artifact Registry path. If the platform team has a
standard registry/naming convention already, use theirs instead.

### 3. Apply the Terraform

```bash
cd infra
terraform init
terraform apply \
  -var="gcp_project=PROJECT_ID" \
  -var="existing_service_account_email=SA_EMAIL_FROM_PLATFORM_TEAM" \
  -var="container_image=us-central1-docker.pkg.dev/PROJECT_ID/model-watcher/detector:latest" \
  -var="azure_subscription_id=..." \
  -var="azure_resource_group=..." \
  -var="azure_openai_account_name=..." \
  -var="azure_client_id=..." \
  -var="azure_tenant_id=..." \
  -var="azure_client_secret_secret_id=..."
```

Ask the platform team which existing service account and Azure service
principal to point this at -- this module intentionally does not create
any new identities, it only wires existing ones together.

## Test

Trigger a run manually rather than waiting for the schedule:

```bash
gcloud run jobs execute model-watcher-detector --region us-central1
```

Then check the ledger:

```sql
SELECT * FROM `PROJECT_ID.mayo_ai_governance.model_watch_decisions`
ORDER BY detected_at DESC;
```

You should see rows with `decision = 'pending_evaluation'` for any
DataZone-eligible model not already deployed in your account. If the
table is empty, that's a valid outcome too -- it means everything the
catalog currently offers (within `CANDIDATE_MODEL_NAMES`) is already
deployed.

## What's intentionally NOT in this phase

- No evaluation logic (API surface checks) -- that's Phase 2.
- No approval workflow -- that's Phase 3.
- No deployment/Terraform-PR generation -- that's Phase 4.
- No new IAM or service accounts -- this rides entirely on identities
  the platform team already manages.
