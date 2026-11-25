"""Intelligence Forge V0: reproducible evidence capsules backed by existing Predictive Cloud.

Internal read-only compiler. No new service, state store, model, scheduler or authority.
Existing Data Foundry owns CSV receipts; Predictive Cloud owns runtime/status and
execution policy. This compiler cannot infer demand, revenue or buyer consent.
"""
from __future__ import annotations

from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Mapping
import json
import csv
import io
import os
import stat
from collections import Counter
from copy import deepcopy

from empire_os.data_brokerage_enterprise_packaging import VIEWS, inspect_foundry_view_integrity
from empire_os.predictive_cloud_fabric import (
    EconomicTrace, ExecutionAuthority, FabricCapability,
    PredictiveCloudFabricContext, TenantContextSource,
)

SCHEMA = "empire.intelligence_forge.evidence_capsule.v0"
_CAPABILITY = FabricCapability(
    name="intelligence_forge_internal_observer",
    allowed_actions=frozenset({"read:internal_foundry_receipt", "read:predictive_cloud_status"}),
)
_MAX_AGE = timedelta(hours=24)


def _canonical(payload: Mapping[str, Any]) -> bytes:
    return json.dumps(payload, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("utf-8")


def verify_capsule_receipt(capsule: Mapping[str, Any]) -> bool:
    """Detect modified capsule fields; not a signature or independent source attestation."""
    if not isinstance(capsule, Mapping):
        return False
    body = {k: v for k, v in capsule.items() if k != "receipt_sha256"}
    claimed = capsule.get("receipt_sha256")
    try:
        return (isinstance(claimed, str) and len(claimed) == 64
                and sha256(_canonical(body)).hexdigest() == claimed)
    except (TypeError, ValueError):
        return False


def _cloud_readiness(status: Mapping[str, Any], now: datetime) -> dict[str, Any]:
    """Read operational health, NEVER turn availability into validated predictions."""
    blocked = {
        "runtime_status": "NOT_INDEPENDENTLY_VERIFIED",
        "cloud_status_source": "canonical_predictive_cloud_status_v2",
        "forecast_execution": "NOT_RUN",
        "prediction": None,
        "prediction_accuracy": None,
        "prospective_validation": False,
        "stale_components": None,
        "unavailable_components": None,
    }
    if not isinstance(status, Mapping):
        return blocked
    if (status.get("schema_version") != "empire.predictive_cloud.status.v2"
            or status.get("mode") != "OBSERVE"
            or status.get("execution_authority") != "none"
            or any(status.get(k) is not False for k in (
                "outreach_sent_by_status", "payment_action_by_status",
                "revenue_recognized_by_status"))
            or not isinstance(status.get("components"), Mapping)):
        return blocked
    try:
        timestamp = datetime.fromisoformat(status["generated_at"])
    except (ValueError, TypeError, KeyError):
        return blocked
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        return blocked
    if not (-timedelta(minutes=5) <= now - timestamp <= _MAX_AGE):
        return blocked
    components = status["components"]
    if (len(components) == 0 or len(components) > 300
            or any(not isinstance(row, Mapping)
                   or row.get("available") is not True
                   or row.get("execution_authority") not in (None, "none", "NONE")
                   for row in components.values())):
        return {**blocked, "runtime_status": "CLOUD_COMPONENT_HOLD"}
    stale = status.get("stale_components")
    unavailable = status.get("unavailable_components")
    unknown = status.get("unknown_freshness_components")
    future = status.get("future_untrusted_components", [])
    groups = (stale, unavailable, unknown, future)
    if not all(isinstance(group, list) and all(
        isinstance(name, str) and name in components for name in group
    ) for group in groups):
        return blocked
    if future:
        return {**blocked, "runtime_status": "CLOUD_COMPONENT_HOLD",
                "future_untrusted_components": sorted(set(future))}
    return {
        **blocked,
        "runtime_status": (
            "STATUS_READABLE_COMPONENTS_DEGRADED"
            if stale or unavailable or unknown
            else "STATUS_READABLE_NO_MODEL_VALIDATION"
        ),
        "generated_at": timestamp.astimezone(timezone.utc).isoformat(),
        "component_count": len(components),
        "stale_components": sorted(set(stale)),
        "unavailable_components": sorted(set(unavailable)),
        "unknown_freshness_components": sorted(set(unknown)),
    }


def compile_foundry_capsule(
    *,
    context: PredictiveCloudFabricContext,
    question: str,
    view_name: str,
    views_state: dict[str, Any],
    dataset_root: Path,
    predictive_cloud_status: Mapping[str, Any],
    now: datetime,
    predictive_root: Path | None = None,
) -> dict[str, Any]:
    """One internal research capsule, never a customer, sale or execution approval.

    Caller must be the existing trusted internal owner, not a customer-supplied
    tenant ID. No user-provided claims are elevated to source evidence.
    """
    if (not isinstance(context, PredictiveCloudFabricContext)
            or context.authority is not ExecutionAuthority.OBSERVE
            or context.tenant_source is not TenantContextSource.SYSTEM
            or context.tenant_id != "empire_internal"):
        raise ValueError("internal system-scope OBSERVE fabric context required")
    if not all(_CAPABILITY.allows(action, context=context) for action in (
            "read:internal_foundry_receipt", "read:predictive_cloud_status")):
        raise ValueError("Predictive Cloud reader capability denied")
    if not isinstance(question, str) or not 10 <= len(question.strip()) <= 500:
        raise ValueError("bounded intelligence question required")
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("timezone-aware compilation time required")
    if not isinstance(view_name, str) or not view_name:
        raise ValueError("original view name required")

    source = inspect_foundry_view_integrity(
        view_name=view_name, views_state=views_state, dataset_root=dataset_root)
    source_verified = source.get("status") == "INTERNAL_DATASET_BYTES_VERIFIED_RESALE_HELD"
    cloud = _cloud_readiness(predictive_cloud_status, now.astimezone(timezone.utc))
    evidence_refs = (
        [{"kind": "data_foundry_original_csv_sha256",
          "source_id": source["source_id"],
          "sha256": source["view_sha256"],
          "source_sha256": source["source_sha256"],
          "publisher_url": source.get("source_url")}]
        if source_verified else []
    )
    missing = []
    if not source_verified:
        missing.append("canonical_view_bytes_and_source_lineage")
    missing.extend([
        "independent_source_redistribution_rights",
        "consented_customer_use_and_contract",
        "tenant_bound_customer_delivery_authentication",
        "prospective_predictive_model_validation",
        "observed_customer_result_and_economic_attribution",
        "founder_release_authority",
    ])
    if not cloud["runtime_status"].startswith("STATUS_READABLE"):
        missing.insert(0, "fresh_canonical_predictive_cloud_readiness_receipt")
    body = {
        "schema_version": SCHEMA,
        "context": {"trace_id": context.trace_id, "scope": "empire_internal",
                    "mode": "OBSERVE", "execution_authority": "none"},
        "compiled_at": now.astimezone(timezone.utc).isoformat(),
        "question": question.strip(),
        "source_product": "original_data_brokerage",
        "view_name": view_name,
        "ground_truth": {
            "status": "SOURCE_BYTES_VERIFIED_RESEARCH_ONLY" if source_verified else "EVIDENCE_HELD",
            "source_reason": source.get("reason"),
            "source_id": source["source_id"],
            "source_refs": evidence_refs,
            "source_rights_verified": False,
        },
        "predictive_cloud": cloud,
        "decision": {
            "classification": "RESEARCH_REVIEW_ONLY",
            "commercial_utility_measured": False,
            "verified_buyer_intent": False,
            "decision_authorized": False,
            "unanswered_evidence_requirements": missing,
        },
        "economic_trace": asdict(EconomicTrace()),
        "learning": {"eligible_for_verified_memory": False,
                     "reason": "no independently measured outcome or approved learning receipt"},
        "guards": {
            "sales_authorized": False,
            "customer_delivery_authorized": False,
            "outreach_authorized": False,
            "payment_authorized": False,
            "production_release_authorized": False,
            "founder_review_required": True,
            "execution_authority": "none",
        },
    }
    if predictive_root is not None:
        from empire_os.intelligence_forge_predictive_adapter import inspect_predictive_evidence

        evidence = inspect_predictive_evidence(
            context=context, source=source, predictive_cloud_status=predictive_cloud_status,
            now=now, original_root=predictive_root,
        )
        body["predictive_evidence"] = evidence
        missing.extend(evidence["proof_requirements"])
    return {**body, "receipt_sha256": sha256(_canonical(body)).hexdigest()}


_GROUP_DIMENSIONS = {
    "uk_renewable_projects_active_stage_research": "technology",
    "uk_healthcare_territory_coverage": "region",
    "us_disaster_territory_activity_sample": "state",
    "us_fda_regulatory_enforcement_landscape": "sector",
}
# Closed category vocabulary: arbitrary personal/corporate labels never leave CSV.
_GROUP_LABELS = {
    "technology": frozenset("Advanced Conversion Technologies|Anaerobic Digestion|Battery|Biomass (dedicated)|Compressed Air Energy Storage|EfW Incineration|Fuel Cell (Hydrogen)|Geothermal|Hot Dry Rocks (HDR)|Hydrogen|Landfill Gas|Large Hydro|Liquid Air Energy Storage|Pumped Storage Hydroelectricity|Shoreline Wave|Small Hydro|Solar Photovoltaics|Tidal Stream|Unknown|Wind Offshore|Wind Onshore".split("|")),
    "region": frozenset("East|East Midlands|London|North East|North West|South East|South West|Wales|West Midlands|Yorkshire & Humberside".split("|")),
    "state": frozenset("AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY AS GU MP PR VI".split()),
    "sector": frozenset({"device", "drug", "food"}),
}
_MAX_GROUP_BYTES = 20_000_000
_MAX_GROUP_ROWS = 100_000


def compile_verified_group_counts(
    capsule: Mapping[str, Any], *, dataset_root: Path,
) -> dict[str, Any]:
    """Extend a trusted internal compiler receipt with literal derived-view row counts.

    No caller digest, arbitrary filename, raw row, forecast or release authority.
    Receipt hashes detect changes; they are not signatures or source-rights proof.
    """
    if not verify_capsule_receipt(capsule):
        raise ValueError("INVALID_CAPSULE")
    body = deepcopy(dict(capsule))
    view = body["view_name"]
    truth = body["ground_truth"]
    if (view not in _GROUP_DIMENSIONS
            or truth["status"] != "SOURCE_BYTES_VERIFIED_RESEARCH_ONLY"
            or body["context"]["scope"] != "empire_internal"
            or body["context"]["mode"] != "OBSERVE"
            or body["context"]["execution_authority"] != "none"
            or truth["source_rights_verified"] is not False
            or any(v is not False for k, v in body["guards"].items()
                   if k.endswith("_authorized"))):
        raise ValueError("GROUP_SOURCE_HELD")
    refs = truth["source_refs"]
    if (len(refs) != 1 or refs[0]["kind"] != "data_foundry_original_csv_sha256"
            or refs[0]["source_id"] != VIEWS[view]["source_id"]):
        raise ValueError("GROUP_SOURCE_HELD")
    root = Path(dataset_root)
    path = root / (view + ".csv")
    if not root.is_absolute() or path.resolve(strict=True) != path:
        raise ValueError("UNSAFE_GROUP_PATH")
    # O_NOFOLLOW closes the final-component symlink race; read/hash/parse same bytes.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_GROUP_BYTES:
            raise ValueError("GROUP_SOURCE_OVERSIZE_OR_UNSAFE")
        raw = stream.read(_MAX_GROUP_BYTES + 1)
    if len(raw) > _MAX_GROUP_BYTES or sha256(raw).hexdigest() != refs[0]["sha256"]:
        raise ValueError("GROUP_SOURCE_DIGEST_OR_SIZE")
    reader = csv.reader(io.StringIO(raw.decode("utf-8"), newline=""), strict=True)
    columns = VIEWS[view]["columns"]
    if next(reader, None) != list(columns):
        raise ValueError("GROUP_COLUMNS_MISMATCH")
    dimension = _GROUP_DIMENSIONS[view]
    index = columns.index(dimension)
    counts = Counter()
    total = 0
    for row in reader:
        total += 1
        if total > _MAX_GROUP_ROWS or len(row) != len(columns):
            raise ValueError("GROUP_ROW_BOUND_OR_SHAPE")
        value = row[index]
        label = value if value in _GROUP_LABELS[dimension] else (
            "UNSPECIFIED" if not value else "REDACTED_UNRECOGNIZED_GROUP")
        counts[label] += 1
    body["verified_research_insight"] = {
        "measure": "DERIVED_RESEARCH_VIEW_ROW_COUNTS",
        "group_dimension": dimension,
        "top_groups": [{"group": label, "row_count": count}
                       for label, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:10]],
        "total_verified_view_rows": total,
        "source_sha256": refs[0]["sha256"],
        "upstream_source_sha256": refs[0]["source_sha256"],
        "view_scope": VIEWS[view]["scope"],
        "caveat": "Literal row counts in a derived research view; not active builds, insurance claims, demand or customers. Unrecognized group labels are redacted.",
        "internal_only": True, "not_buyer_intent": True,
        "no_license": True, "non_predictive": True,
    }
    body.pop("receipt_sha256")
    return {**body, "receipt_sha256": sha256(_canonical(body)).hexdigest()}
