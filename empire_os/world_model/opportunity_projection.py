"""Read-only World Model projection for the existing opportunity lifecycle.

This is an initial commercial-domain World Model slice, not a new source of
truth. It joins the existing Opportunity Radar, Factory Intake and Evidence
Router contracts without recalculating scores, stages, readiness or revenue.
It performs no I/O and grants no execution authority.
"""
from __future__ import annotations

from hashlib import sha256
import json
from datetime import datetime
from typing import Any, Mapping


RADAR_SCHEMA = "empire.predictive_cloud.opportunity_radar.v1"
INTAKE_SCHEMA = "empire.opportunity_factory_intake_batch.v1"
ROUTES_SCHEMA = "empire.opportunity_evidence_routes.v1"
HISTORY_SCHEMA = "empire.opportunity_evidence_history.v1"
WORLD_SCHEMA = "empire.world_model.opportunity_snapshot.v1"

STAGES = frozenset({
    "DISCOVER", "QUALIFY", "VALIDATE", "EXPERIMENT", "PROVE",
    "SCALE", "DEFEND", "HARVEST", "RETIRED",
})
MAX_ITEMS = 500
MAX_EVIDENCE_REFS = 100


class WorldModelInputHeld(ValueError):
    """An upstream snapshot is malformed, ambiguous or over-authorised."""


def _mapping(value: Any, code: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise WorldModelInputHeld(code)
    return value


def _timestamp(value: Any, code: str) -> str:
    if not isinstance(value, str) or not 20 <= len(value) <= 48:
        raise WorldModelInputHeld(code)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise WorldModelInputHeld(code) from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise WorldModelInputHeld(code)
    return parsed.isoformat()


def _source_snapshot(
    payload: Any,
    *,
    schema: str,
    count_field: str,
    rows_field: str,
    timestamp_field: str = "generated_at",
) -> tuple[Mapping[str, Any], str, dict[str, Mapping[str, Any]]]:
    row = _mapping(payload, "WORLD_MODEL_SOURCE_NOT_A_MAPPING")
    if row.get("schema_version") != schema:
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_SCHEMA_MISMATCH")
    if row.get("mode") != "OBSERVE":
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_NOT_OBSERVE")
    if row.get("execution_authority") != "none":
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_AUTHORITY_NOT_NONE")
    if row.get("automatic_external_execution_allowed") is not False:
        raise WorldModelInputHeld("WORLD_MODEL_EXTERNAL_EXECUTION_NOT_DISABLED")

    generated_at = _timestamp(row.get(timestamp_field), "WORLD_MODEL_SOURCE_TIMESTAMP_INVALID")
    items = row.get(rows_field)
    if not isinstance(items, list) or len(items) > MAX_ITEMS:
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_ROWS_INVALID")
    if type(row.get(count_field)) is not int or row[count_field] != len(items):
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_COUNT_MISMATCH")

    indexed: dict[str, Mapping[str, Any]] = {}
    for item in items:
        item = _mapping(item, "WORLD_MODEL_SOURCE_ITEM_INVALID")
        key = item.get("opportunity_key")
        klass = item.get("opportunity_class")
        if not isinstance(key, str) or not key.strip():
            raise WorldModelInputHeld("WORLD_MODEL_OPPORTUNITY_KEY_MISSING")
        if not isinstance(klass, str) or not klass.strip():
            raise WorldModelInputHeld("WORLD_MODEL_OPPORTUNITY_CLASS_MISSING")
        if key in indexed:
            raise WorldModelInputHeld("WORLD_MODEL_DUPLICATE_OPPORTUNITY_KEY")
        tenant = item.get("tenant_id")
        if tenant is not None and (not isinstance(tenant, str) or not tenant.strip()):
            raise WorldModelInputHeld("WORLD_MODEL_TENANT_ID_INVALID")
        indexed[key] = item
    return row, generated_at, indexed


def _refs(value: Any) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, (list, tuple)) or len(value) > MAX_EVIDENCE_REFS:
        raise WorldModelInputHeld("WORLD_MODEL_EVIDENCE_REFS_INVALID")
    if any(not isinstance(ref, str) or not ref.strip() for ref in value):
        raise WorldModelInputHeld("WORLD_MODEL_EVIDENCE_REF_INVALID")
    return tuple(dict.fromkeys(ref.strip() for ref in value))


def _history_index(routes: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    history = routes.get("history")
    if history is None:
        return {}
    history = _mapping(history, "WORLD_MODEL_HISTORY_INVALID")
    if (history.get("schema_version") != HISTORY_SCHEMA
            or history.get("mode") != "OBSERVE"
            or history.get("execution_authority") != "none"
            or history.get("automatic_external_execution_allowed") is not False):
        raise WorldModelInputHeld("WORLD_MODEL_HISTORY_CONTRACT_INVALID")
    _timestamp(history.get("generated_at"), "WORLD_MODEL_HISTORY_TIMESTAMP_INVALID")
    entries = history.get("entries")
    if not isinstance(entries, list) or len(entries) > MAX_ITEMS:
        raise WorldModelInputHeld("WORLD_MODEL_HISTORY_ENTRIES_INVALID")
    if type(history.get("tracked_identity_count")) is not int or history["tracked_identity_count"] != len(entries):
        raise WorldModelInputHeld("WORLD_MODEL_HISTORY_COUNT_MISMATCH")

    indexed: dict[str, Mapping[str, Any]] = {}
    for entry in entries:
        entry = _mapping(entry, "WORLD_MODEL_HISTORY_ENTRY_INVALID")
        key = entry.get("opportunity_key")
        if not isinstance(key, str) or not key.strip() or key in indexed:
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_IDENTITY_INVALID")
        if entry.get("opportunity_class") is None:
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_CLASS_MISSING")
        if entry.get("stage_source") != "DERIVED_FROM_ROUTE_NOT_COMMERCIAL_PROOF":
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_STAGE_PROVENANCE_INVALID")
        if entry.get("execution_authority") != "none":
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_AUTHORITY_INVALID")
        if entry.get("last_observed_stage") not in STAGES:
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_STAGE_INVALID")
        _timestamp(entry.get("first_seen_at"), "WORLD_MODEL_HISTORY_FIRST_SEEN_INVALID")
        _timestamp(entry.get("last_seen_at"), "WORLD_MODEL_HISTORY_LAST_SEEN_INVALID")
        count = entry.get("observation_count")
        misses = entry.get("missed_cycles")
        transitions = entry.get("stage_transition_count")
        if (type(count) is not int or count < 1
                or type(misses) is not int or misses < 0
                or type(transitions) is not int or not 0 <= transitions <= count
                or entry.get("active_in_latest_cycle") is not (misses == 0)):
            raise WorldModelInputHeld("WORLD_MODEL_HISTORY_COUNTER_INVALID")
        indexed[key] = entry
    return indexed


def build_opportunity_world_state(
    radar: Mapping[str, Any],
    intake: Mapping[str, Any],
    routes: Mapping[str, Any],
) -> dict[str, Any]:
    """Build a deterministic, read-only snapshot from existing canonical outputs.

    The function does not infer buyers, demand, prices, probabilities, outcomes
    or revenue. Existing lifecycle and readiness decisions are copied only
    after their source contracts and exact identities have been validated.
    """
    radar_row, radar_at, candidates = _source_snapshot(
        radar, schema=RADAR_SCHEMA, count_field="candidate_count",
        rows_field="candidates",
    )
    intake_row, intake_at, intakes = _source_snapshot(
        intake, schema=INTAKE_SCHEMA, count_field="candidate_count",
        rows_field="items",
    )
    routes_row, routes_at, routed = _source_snapshot(
        routes, schema=ROUTES_SCHEMA, count_field="opportunity_count",
        rows_field="items",
    )

    if set(candidates) != set(intakes) or set(intakes) != set(routed):
        raise WorldModelInputHeld("WORLD_MODEL_SOURCE_IDENTITY_SET_MISMATCH")

    history = _history_index(routes_row)
    entities: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []

    for key in sorted(routed):
        candidate = candidates[key]
        intake_item = intakes[key]
        route_item = routed[key]
        klass = candidate.get("opportunity_class")
        tenant = candidate.get("tenant_id")
        if (intake_item.get("opportunity_class") != klass
                or route_item.get("opportunity_class") != klass
                or intake_item.get("tenant_id") != tenant
                or route_item.get("tenant_id") != tenant):
            raise WorldModelInputHeld("WORLD_MODEL_CROSS_SOURCE_IDENTITY_MISMATCH")
        if (candidate.get("execution_authority") != "none"
                or intake_item.get("execution_authority") != "none"
                or route_item.get("execution_authority") != "none"
                or route_item.get("automatic_external_execution_allowed") is not False):
            raise WorldModelInputHeld("WORLD_MODEL_ITEM_AUTHORITY_INVALID")

        lifecycle = _mapping(
            route_item.get("lifecycle"),
            "WORLD_MODEL_LIFECYCLE_MISSING",
        )
        stage = lifecycle.get("current_stage")
        next_stage = lifecycle.get("next_stage")
        if (stage not in STAGES
                or next_stage is not None and next_stage not in STAGES
                or lifecycle.get("execution_authority") != "none"
                or not isinstance(lifecycle.get("stage_reason"), str)):
            raise WorldModelInputHeld("WORLD_MODEL_LIFECYCLE_UNTRUSTED")
        for flag in ("discovered", "qualified", "validated", "experiment_ready",
                     "proved", "scale_ready", "commercial_validation_observed",
                     "factory_ready"):
            if type(lifecycle.get(flag)) is not bool:
                raise WorldModelInputHeld("WORLD_MODEL_LIFECYCLE_FLAG_INVALID")

        raw_routes = route_item.get("routes")
        if not isinstance(raw_routes, list) or len(raw_routes) > 100:
            raise WorldModelInputHeld("WORLD_MODEL_EVIDENCE_ROUTES_INVALID")
        if type(route_item.get("route_count")) is not int or route_item["route_count"] != len(raw_routes):
            raise WorldModelInputHeld("WORLD_MODEL_EVIDENCE_ROUTE_COUNT_MISMATCH")

        evidence = tuple(dict.fromkeys(
            (*_refs(candidate.get("evidence_refs")),
             *_refs(intake_item.get("evidence_refs")))
        ))
        attributes = {}
        for name in (
            "title", "niche", "metro", "country_code", "trigger",
            "source", "offer_key", "evidence_strength",
        ):
            value = candidate.get(name)
            if isinstance(value, str) and value.strip():
                attributes[name] = value
        priority = candidate.get("observed_priority_score")
        if (type(priority) in (int, float)
                and priority == priority and abs(priority) != float("inf")):
            attributes["observed_priority_score"] = priority

        targets: list[str] = []
        for item in raw_routes:
            item = _mapping(item, "WORLD_MODEL_EVIDENCE_ROUTE_INVALID")
            blocker = item.get("blocker")
            if not isinstance(blocker, str) or not blocker.strip():
                raise WorldModelInputHeld("WORLD_MODEL_EVIDENCE_ROUTE_BLOCKER_MISSING")
            targets.append(blocker)
            relationships.append({
                "from": f"opportunity:{key}",
                "type": "REQUIRES_EVIDENCE",
                "target_ref": blocker,
                "authority": "none",
            })

        for ref in evidence:
            relationships.append({
                "from": f"opportunity:{key}",
                "type": "SUPPORTED_BY",
                "target_ref": ref,
                "authority": "none",
            })

        lifecycle_state = {
            "current_stage": stage,
            "next_stage": next_stage,
            "stage_reason": lifecycle.get("stage_reason"),
            "discovered": lifecycle.get("discovered") is True,
            "qualified": lifecycle.get("qualified") is True,
            "validated": lifecycle.get("validated") is True,
            "experiment_ready": lifecycle.get("experiment_ready") is True,
            "proved": lifecycle.get("proved") is True,
            "scale_ready": lifecycle.get("scale_ready") is True,
            "commercial_validation_observed": (
                lifecycle.get("commercial_validation_observed") is True
            ),
            "factory_ready": lifecycle.get("factory_ready") is True,
            "next_evidence_targets": list(dict.fromkeys(targets)),
            "state_class": "derived",
            "state_source": "canonical_opportunity_evidence_router",
        }

        historical = history.get(key)
        temporal = None
        if historical is not None:
            if (historical.get("opportunity_class") != klass
                    or historical.get("tenant_id") != tenant):
                raise WorldModelInputHeld("WORLD_MODEL_HISTORY_IDENTITY_MISMATCH")
            if (historical.get("active_in_latest_cycle") is True
                    and historical.get("last_observed_stage") != stage):
                raise WorldModelInputHeld("WORLD_MODEL_HISTORY_STAGE_MISMATCH")
            temporal = {
                "first_seen_at": historical["first_seen_at"],
                "last_seen_at": historical["last_seen_at"],
                "observation_count": historical["observation_count"],
                "missed_cycles": historical["missed_cycles"],
                "active_in_latest_cycle": historical["active_in_latest_cycle"],
                "last_observed_stage": historical["last_observed_stage"],
                "stage_transition_count": historical["stage_transition_count"],
                "stage_source": historical["stage_source"],
            }

        entities.append({
            "id": f"opportunity:{key}",
            "entity_type": "commercial_opportunity",
            "canonical_key": key,
            "tenant_id": tenant,
            "attributes": attributes,
            "state": lifecycle_state,
            "state_class": "derived",
            "evidence_refs": list(evidence),
            "evidence_status": "EVIDENCED" if evidence else "MISSING",
            "temporal_history": temporal,
            "snapshot_at": routes_at,
            "source_observed_at": candidate.get("observed_at"),
            "commercial_outcome_status": "NOT_JOINED",
            "actual_revenue_created": False,
            "prediction_created": False,
            "execution_authority": "none",
        })

    source_identity = {
        "radar": {"schema": radar_row["schema_version"], "generated_at": radar_at},
        "intake": {"schema": intake_row["schema_version"], "generated_at": intake_at},
        "routes": {"schema": routes_row["schema_version"], "generated_at": routes_at},
    }
    digest_input = json.dumps(
        {"source_identity": source_identity, "entities": entities,
         "relationships": relationships},
        sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    )
    snapshot_digest = sha256(digest_input.encode("utf-8")).hexdigest()

    return {
        "schema_version": WORLD_SCHEMA,
        "mode": "OBSERVE",
        "snapshot_id": f"world-opportunity:{snapshot_digest}",
        "generated_at": routes_at,
        "source_snapshots": source_identity,
        "entity_count": len(entities),
        "relationship_count": len(relationships),
        "entities": entities,
        "relationships": relationships,
        "predictions": [],
        "outcomes": [],
        "actual_revenue_created": False,
        "writes_performed": False,
        "automatic_external_execution_allowed": False,
        "execution_authority": "none",
    }
