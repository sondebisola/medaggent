"""
Phase 1 -- Detection.

Polls Azure's Cognitive Services management plane for:
  1) what's currently deployed in the account (client.deployments.list)
  2) what capacity/SKUs are available for a given model (client.model_capacities.list)

Diffs (2) against (1), keeps only candidates where a DataZoneStandard (USA) SKU
is available -- that's the hard BAA / data-residency gate -- and writes any
NEW candidates (not already in the ledger) to BigQuery with decision='pending_evaluation'.

Auth: uses the platform team's existing Azure service connection / service
principal credentials, supplied via standard environment variables consumed
by DefaultAzureCredential (AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_CLIENT_SECRET).
No custom WIF plumbing -- this rides on infrastructure the platform team already runs.
"""

import os
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from azure.identity import DefaultAzureCredential
from azure.mgmt.cognitiveservices import CognitiveServicesManagementClient
from google.cloud import bigquery

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("model-watcher.detector")

# --- config, pulled from environment (set in Cloud Run job env vars) -------
SUBSCRIPTION_ID = os.environ["AZURE_SUBSCRIPTION_ID"]
RESOURCE_GROUP = os.environ["AZURE_RESOURCE_GROUP"]
ACCOUNT_NAME = os.environ["AZURE_OPENAI_ACCOUNT_NAME"]
CANDIDATE_MODEL_NAMES = os.environ.get(
    "CANDIDATE_MODEL_NAMES", "gpt-4o,gpt-4.1,o3,text-embedding-3-large"
).split(",")
BQ_PROJECT = os.environ["BQ_PROJECT"]
LEDGER_TABLE = f"{BQ_PROJECT}.mayo_ai_governance.model_watch_decisions"


@dataclass
class ModelRecord:
    model_name: str
    version: Optional[str]
    source: str                       # 'deployed' | 'catalog'
    deployment_name: Optional[str] = None
    provisioning_state: Optional[str] = None
    sku_name: Optional[str] = None
    data_zone_eligible: bool = False


def get_azure_client() -> CognitiveServicesManagementClient:
    credential = DefaultAzureCredential()
    return CognitiveServicesManagementClient(credential=credential, subscription_id=SUBSCRIPTION_ID)


def list_deployed_models(client: CognitiveServicesManagementClient) -> list[ModelRecord]:
    """Live ground truth: what's actually deployed right now."""
    records = []
    for d in client.deployments.list(resource_group_name=RESOURCE_GROUP, account_name=ACCOUNT_NAME):
        records.append(ModelRecord(
            model_name=d.properties.model.name,
            version=d.properties.model.version,
            source="deployed",
            deployment_name=d.name,
            provisioning_state=d.properties.provisioning_state,
            sku_name=d.sku.name if d.sku else None,
            data_zone_eligible=(d.sku.name == "DataZoneStandard") if d.sku else False,
        ))
    return records


def list_catalog_candidates(client: CognitiveServicesManagementClient) -> list[ModelRecord]:
    """What Microsoft currently offers, for each model family we're tracking."""
    records = []
    for model_name in CANDIDATE_MODEL_NAMES:
        model_name = model_name.strip()
        try:
            capacities = client.model_capacities.list(model_format="OpenAI", model_name=model_name)
        except Exception as e:
            log.warning("model_capacities.list failed for %s: %s", model_name, e)
            continue
        for c in capacities:
            records.append(ModelRecord(
                model_name=c.model.name,
                version=c.model.version,
                source="catalog",
                sku_name=getattr(c, "sku_name", None),
                data_zone_eligible=(getattr(c, "sku_name", None) == "DataZoneStandard"),
            ))
    return records


def diff_new_candidates(deployed: list[ModelRecord], catalog: list[ModelRecord]) -> list[ModelRecord]:
    """Catalog entries not already deployed, filtered to DataZone-eligible only.

    data_zone_eligible must always be True to pass -- this is the BAA / US data
    residency gate and there is no legitimate exception for this environment.
    """
    deployed_keys = {(d.model_name, d.version) for d in deployed}
    return [
        m for m in catalog
        if (m.model_name, m.version) not in deployed_keys and m.data_zone_eligible
    ]


def get_existing_ledger_keys(bq: bigquery.Client) -> set[tuple[str, str]]:
    """Avoid re-inserting candidates already in the ledger from a prior run."""
    query = f"SELECT DISTINCT model_name, model_version FROM `{LEDGER_TABLE}`"
    return {(row.model_name, row.model_version) for row in bq.query(query).result()}


def write_new_candidates(bq: bigquery.Client, candidates: list[ModelRecord]) -> int:
    if not candidates:
        return 0
    now = datetime.now(timezone.utc).isoformat()
    rows = [
        {
            "model_name": c.model_name,
            "model_version": c.version,
            "region": "usa-datazone",
            "detected_at": now,
            "data_zone_eligible": c.data_zone_eligible,
            "decision": "pending_evaluation",
        }
        for c in candidates
    ]
    errors = bq.insert_rows_json(LEDGER_TABLE, rows)
    if errors:
        raise RuntimeError(f"BigQuery insert failed: {errors}")
    return len(rows)


def main():
    azure_client = get_azure_client()
    bq = bigquery.Client(project=BQ_PROJECT)

    log.info("Fetching current deployments...")
    deployed = list_deployed_models(azure_client)
    log.info("Found %d existing deployments.", len(deployed))

    log.info("Fetching catalog capacities for tracked models: %s", CANDIDATE_MODEL_NAMES)
    catalog = list_catalog_candidates(azure_client)
    log.info("Found %d catalog entries across tracked models.", len(catalog))

    candidates = diff_new_candidates(deployed, catalog)
    log.info("%d candidates are new and DataZone-eligible.", len(candidates))

    existing_keys = get_existing_ledger_keys(bq)
    fresh = [c for c in candidates if (c.model_name, c.version) not in existing_keys]
    log.info("%d candidates are not already in the ledger.", len(fresh))

    inserted = write_new_candidates(bq, fresh)
    log.info("Inserted %d new rows into %s.", inserted, LEDGER_TABLE)


if __name__ == "__main__":
    main()
