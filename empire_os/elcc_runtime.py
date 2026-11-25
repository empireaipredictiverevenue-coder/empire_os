"""ELCC backend: independent of browser and Founder Console.

Consume original owner evidence; never dispatch duplicate acquisition, train
models, publish data or create execution authority. Internal research only.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

MAX_BYTES = 2_000_000
SOURCES = {
    "US": ("data_brokerage/us_construction_market_product_latest.json",
           "empire.data_brokerage.us_construction_market_product.v1", "generated_at", 24),
    "UK": ("data_brokerage/uk_southampton_roof_project_evidence_latest.json",
           "empire.data_brokerage.uk_construction_roofing_evidence.v1", "as_of_utc", 72),
    "department": ("departments/source_intelligence_latest.json",
                   "empire.source_intelligence.department_handoff.v1", "generated_at", 2),
    "cloud": ("predictive_cloud/status_latest.json",
              "empire.predictive_cloud.status.v2", "generated_at", 2),
}


def _require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def _count(value: Any) -> int:
    _require(type(value) is int and value >= 0, "INVALID_COUNT")
    return value


def _read(root: Path, name: str, now: datetime) -> tuple[dict, dict]:
    relative, schema, clock, hours = SOURCES[name]
    path = root / "runtime" / relative
    _require(path.resolve(strict=True) == path, "UNSAFE_SOURCE_PATH")
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        _require(stat.S_ISREG(info.st_mode) and info.st_size <= MAX_BYTES,
                 "UNSAFE_OR_OVERSIZE_SOURCE")
        raw = stream.read(MAX_BYTES + 1)
    _require(len(raw) <= MAX_BYTES, "OVERSIZE_SOURCE")
    obj = json.loads(raw)
    _require(isinstance(obj, dict) and obj.get("schema_version") == schema,
             "SOURCE_SCHEMA_MISMATCH")
    observed = datetime.fromisoformat(obj[clock].replace("Z", "+00:00"))
    _require(observed.utcoffset() is not None and
             now - timedelta(hours=hours) <= observed <= now + timedelta(minutes=1),
             "SOURCE_CLOCK_HELD")
    return obj, {"source_id": name, "schema_version": schema,
                 "receipt_sha256": hashlib.sha256(raw).hexdigest(),
                 "owner_recorded_at": observed.isoformat(),
                 "independent_upstream_attestation": False}


def _false(row: dict, keys: tuple[str, ...]) -> None:
    _require(all(row.get(k) is False for k in keys), "OWNER_GUARD_HELD")


def _us(row: dict) -> dict:
    _require(row.get("execution_authority") == "none" and
             row.get("mode") == "FOUNDER_PRIVATE_REVIEW", "OWNER_AUTHORITY_HELD")
    _false(row, ("api_entitlements_issued", "crm_writes", "customer_delivery_enabled",
                 "licenced_redistribution_of_source_data", "new_scheduler_created",
                 "outreach_sent", "predictive_forecasts_or_estimated_buying_intent",
                 "recognized_revenue", "source_rights_review_passed_for_external_distribution"))
    records = row["territories"]
    _require(isinstance(records, list) and 0 < len(records) <= 60 and
             len(records) == _count(row["territory_count"]), "TERRITORY_COUNT_HELD")
    states = set()
    units = 0
    for record in records:
        _false(record, ("buyer_intent_verified",))
        _require(_count(record["individual_projects_verified"]) == 0, "PROJECT_VERIFICATION_HELD")
        state = record["state"]
        _require(isinstance(state, str) and 1 <= len(state) <= 50 and
                 state not in states, "TERRITORY_ID_HELD")
        states.add(state)
        units += _count(record["residential_units_authorised"])
    month = row["source_reference_month"]
    _require(isinstance(month, str) and len(month) == 6 and month.isdigit()
             and 1 <= int(month[4:]) <= 12, "REFERENCE_PERIOD_HELD")
    return {"metric": "reported_residential_units_authorised",
            "territories_in_owner_receipt": len(states), "aggregate_units": units,
            "reference_month": month, "interpretation": "AGGREGATE_HISTORICAL_MARKET_RESEARCH"}


def _uk(row: dict) -> dict:
    _require(row.get("market") == "GB", "MARKET_HELD")
    _false(row, ("customer_delivery",))
    _require(all(row.get(k) is True for k in
                 ("no_crm_writes", "no_explicit_customer_buyer_intent", "no_outreach",
                  "no_payment", "no_personal_address_export", "no_signed_contract",
                  "planning_application_not_a_work_order",
                  "status_not_guaranteed_to_remain_current")), "OWNER_GUARD_HELD")
    records = row["research_records"]
    _require(isinstance(records, list) and 0 < len(records) <= 1000,
             "RESEARCH_COUNT_HELD")
    seen = set()
    verified = 0
    for record in records:
        _false(record, ("personal_contact_disclosed", "proposal_is_job_order"))
        ref = record["reference"]
        _require(isinstance(ref, str) and 0 < len(ref) <= 150 and ref not in seen,
                 "DUPLICATE_OR_INVALID_REFERENCE")
        seen.add(ref)
        _require(type(record.get("official_council_verified")) is bool,
                 "VERIFICATION_FIELD_HELD")
        verified += record["official_council_verified"] is True
    return {"metric": "local_planning_research_records",
            "research_records": len(records), "owner_reported_council_verified": verified,
            "interpretation": "LOCAL_HISTORICAL_RESEARCH_NOT_WORK_ORDERS"}


def _department(row: dict) -> dict:
    _require(row.get("mode") == "OBSERVE" and row.get("execution_authority") == "none",
             "OWNER_AUTHORITY_HELD")
    _false(row, ("raw_customer_records_exported", "automatic_outreach_sent",
                 "paid_model_invoked", "payments_executed", "recognized_revenue_proven"))
    routes = row["routes"]
    _require(isinstance(routes, list) and len(routes) <= 100 and
             len(routes) == _count(row["lane_count"]), "LANE_COUNT_HELD")
    current = 0
    for route in routes:
        _require(route.get("execution_authority") == "none", "LANE_AUTHORITY_HELD")
        _false(route, ("independent_buyer_intent_proven", "property_damage_proven",
                       "sale_or_revenue_proven"))
        current += route.get("status") == "CURRENT_OBSERVED"
    _require(current == _count(row["current_evidence_lane_count"]), "LANE_COUNT_HELD")
    return {"owner_lanes": len(routes), "current_evidence_lanes": current,
            "execution_owner": "existing_department_cycle"}


def _cloud(row: dict) -> dict:
    _require(row.get("mode") == "OBSERVE" and row.get("execution_authority") == "none",
             "OWNER_AUTHORITY_HELD")
    _false(row, ("outreach_sent_by_status", "payment_action_by_status",
                 "revenue_recognized_by_status", "customer_forecast_verified",
                 "commercial_prediction_authorized"))
    components = row["components"]
    _require(isinstance(components, dict) and len(components) <= 1000 and
             len(components) == _count(row["component_count"]), "COMPONENT_COUNT_HELD")
    counts = {}
    for key in ("stale_components", "unknown_freshness_components", "unavailable_components"):
        values = row[key]
        _require(isinstance(values, list) and all(isinstance(x, str) and x in components for x in values)
                 and len(set(values)) == len(values), "COMPONENT_LIST_HELD")
        counts[key] = len(values)
    return {"component_count": len(components), **counts,
            "forecast_state": "HELD_NOT_INDEPENDENTLY_VALIDATED"}


def build_elcc_runtime(repo_root: Path, *, now: datetime | None = None) -> dict:
    """Bounded deterministic cycle, callable by existing AgentOS/department owner.
    No writes, network, frontend dependency or standalone scheduler.
    """
    root = Path(repo_root).resolve(strict=True)
    now = now or datetime.now(timezone.utc)
    _require(now.utcoffset() is not None, "CLOCK_REQUIRED")
    lanes = {}
    for name, analyze in (("US", _us), ("UK", _uk), ("department", _department), ("cloud", _cloud)):
        try:
            row, evidence = _read(root, name, now)
            lanes[name] = {"state": "OWNER_RECEIPT_REVIEWED", "evidence": evidence,
                           "result": analyze(row)}
        except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError) as exc:
            lanes[name] = {"state": "HELD", "evidence": None, "result": None,
                           "reason": "OWNER_SOURCE_UNAVAILABLE" if isinstance(exc, OSError) else "OWNER_CONTRACT_OR_FRESHNESS_HELD"}
    return {"schema_version": "empire.elcc.runtime.v1",
            "generated_at": now.isoformat(), "mode": "OBSERVE",
            "system": "ELCC", "frontend_required": False,
            "lanes": lanes, "market_comparison": "DIFFERENT_METRICS_NOT_COMPARABLE",
            "decision_state": "RESEARCH_ONLY_NO_ACTION_AUTHORITY",
            "customer_delivery_authorized": False, "forecast_verified": False,
            "recognized_revenue_verified": False, "raw_records_exported": False,
            "execution_authority": "none"}


if __name__ == "__main__":
    print(json.dumps(build_elcc_runtime(Path("/srv/empire_os")), indent=2))
