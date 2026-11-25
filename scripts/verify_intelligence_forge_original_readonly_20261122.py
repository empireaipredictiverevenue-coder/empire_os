"""Prove the V0 compiler against original EmpireOS receipts; no writes."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from empire_os.intelligence_forge_capsule import (
    compile_foundry_capsule, verify_capsule_receipt,
)
from empire_os.predictive_cloud_fabric import (
    PredictiveCloudFabricContext, TenantContextSource,
)
from empire_os.data_brokerage_enterprise_packaging import VIEWS

ORIGINAL_ROOT = Path("/srv/empire_os")
ORIGINAL_DATA_ROOT = Path("/home/ubuntu/empire_research/enterprise_data_packs_20261118")


def main() -> int:
    views = json.loads(
        (ORIGINAL_ROOT / "runtime/data_brokerage/enterprise_product_views_latest.json").read_text()
    )
    cloud = json.loads(
        (ORIGINAL_ROOT / "runtime/predictive_cloud/status_latest.json").read_text()
    )
    context = PredictiveCloudFabricContext(
        trace_id="intelligence-forge-original-readback",
        tenant_id="empire_internal", tenant_source=TenantContextSource.SYSTEM,
    )
    result = []
    now = datetime.now(timezone.utc)
    for view in sorted(views["views"]):
        capsule = compile_foundry_capsule(
            context=context,
            question="Which original evidence is verified, and what remains unknown?",
            view_name=view,
            views_state=views,
            dataset_root=ORIGINAL_DATA_ROOT,
            predictive_cloud_status=cloud,
            now=now,
            predictive_root=ORIGINAL_ROOT,
        )
        result.append({
            "view": view,
            "evidence_status": capsule["ground_truth"]["status"],
            "cloud_status": capsule["predictive_cloud"]["runtime_status"],
            "stale_components": capsule["predictive_cloud"].get("stale_components"),
            "unknown_freshness_components": capsule["predictive_cloud"].get(
                "unknown_freshness_components"
            ),
            "receipt_sha256": capsule["receipt_sha256"],
            "receipt_verified": verify_capsule_receipt(capsule),
            "model_run": capsule["predictive_cloud"]["forecast_execution"],
            "sales_authorized": capsule["guards"]["sales_authorized"],
            "predictive_states": capsule["predictive_evidence"]["states"],
            "predictive_holds": capsule["predictive_evidence"]["hold_reasons"],
            "research_freeze": capsule["predictive_evidence"]["research_freeze"],
            "execution_gates_denied": all(
                value is False for key, value in capsule["guards"].items()
                if key.endswith("_authorized")
            ),
        })
    print(json.dumps({
        "schema": "empire.intelligence_forge.readonly_original_readback.v0",
        "mode": "OBSERVE", "data_writes": False, "outbound_sent": False,
        "records": result,
    }, sort_keys=True))
    return 0 if set(views["views"]) == set(VIEWS) and len(result) == 4 and all(
        row["evidence_status"] == "SOURCE_BYTES_VERIFIED_RESEARCH_ONLY"
        and row["receipt_verified"] is True
        and row["sales_authorized"] is False
        and row["model_run"] == "NOT_RUN"
        and row["cloud_status"].startswith("STATUS_READABLE")
        and row["execution_gates_denied"] is True
        and all(value == "HOLD" for key, value in row["predictive_states"].items()
                if key != "SOURCE_VERIFIED")
        for row in result
    ) and any(row["view"] == "uk_renewable_projects_active_stage_research"
              and row["predictive_states"]["SOURCE_VERIFIED"] == "VERIFIED"
              and row["research_freeze"] is not None for row in result) else 2


if __name__ == "__main__":
    raise SystemExit(main())
