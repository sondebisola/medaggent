-- Run this once, manually, before deploying any part of model-watcher.
-- Nothing downstream (detector, evaluator, approval pipeline, orchestrator) works without this table.

CREATE SCHEMA IF NOT EXISTS `mayo_ai_governance`
OPTIONS (
  description = "Governance ledger for the Azure OpenAI model-watcher agent. Decision history only -- not a mirror of live Azure state."
);

CREATE TABLE IF NOT EXISTS `mayo_ai_governance.model_watch_decisions` (
  -- identity
  model_name           STRING NOT NULL,
  model_version        STRING,
  region               STRING,

  -- detection
  detected_at          TIMESTAMP NOT NULL,
  data_zone_eligible    BOOL,          -- must be TRUE to proceed past Phase 1 (BAA / US data residency gate)

  -- evaluation (Phase 2)
  required_api_surface  STRING,        -- 'chat_completions_v1' | 'responses_api' | 'embeddings'
  evaluation_summary    STRING,        -- JSON blob of check results, human-readable in BigQuery UI

  -- decision (Phase 3)
  decision              STRING NOT NULL,   -- 'pending_evaluation' | 'pending_approval' | 'not_recommended'
                                            -- | 'approved' | 'rejected'
  decided_by             STRING,           -- populated only once a human acts, via ADO Approvals API
  decided_at             TIMESTAMP,
  approval_run_id        STRING,           -- ADO pipeline run ID, joins back to the approval audit trail

  -- deployment (Phase 4)
  deployment_name        STRING,           -- populated once the Terraform PR merges and deployment exists

  notes                  STRING
)
PARTITION BY DATE(detected_at)
CLUSTER BY model_name, decision;
