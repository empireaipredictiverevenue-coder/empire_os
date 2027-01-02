"""Read-only temporal world-state projection over ATHENA's cognitive fusion.

This is a projection, not a second world-model database or source of truth.
It composes evidence-grounded beliefs with explicit conflicts and risk cues,
preserving hypotheses as hypotheses and granting no execution authority.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from math import isfinite
from typing import Any, Mapping, Sequence


SCHEMA_VERSION = "athena.cognitive_world_state.v1"
FUSION_SCHEMA_VERSION = "athena.cognitive_fusion.v1"
MAX_BELIEFS = 5000
MAX_EVIDENCE_REFS = 100
MAX_CONFLICTS = 1000
EVENT_PREDICATES = frozenset({
    "acoustic_event", "hazard_cue", "distress_cue", "threat_cue",
    "alarm_cue", "collision_cue", "fire_cue", "medical_distress_cue",
})
RELATIONSHIP_PREDICATES = frozenset({
    "related_to", "located_at", "inside", "near", "part_of", "owned_by",
    "caused_by", "before", "after", "interacts_with", "speaks_to",
    "connected_to",
})


class WorldStateInputHeld(ValueError):
    """Raised when the fusion packet is malformed or exceeds its read-only contract."""


def _timestamp(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise WorldStateInputHeld(f"{field}_required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise WorldStateInputHeld(f"{field}_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise WorldStateInputHeld(f"{field}_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise WorldStateInputHeld(f"{field}_invalid")
    return value.strip()


def _sequence(value: Any, field: str, maximum: int) -> Sequence[Any]:
    if not isinstance(value, (list, tuple)) or len(value) > maximum:
        raise WorldStateInputHeld(f"{field}_invalid")
    return value


def _score(value: Any) -> float:
    if isinstance(value, bool):
        raise WorldStateInputHeld("support_score_invalid")
    try:
        score = float(value)
    except (TypeError, ValueError):
        raise WorldStateInputHeld("support_score_invalid") from None
    if not isfinite(score) or not 0 <= score <= 1:
        raise WorldStateInputHeld("support_score_invalid")
    return score


def _refs(value: Any, field: str) -> list[str]:
    rows = _sequence(value, field, MAX_EVIDENCE_REFS)
    result = sorted({_text(item, field) for item in rows})
    return result


def _normalise_belief(row: Any) -> dict[str, Any]:
    if not isinstance(row, Mapping):
        raise WorldStateInputHeld("belief_not_an_object")
    subject = _text(row.get("subject_ref"), "subject_ref")
    predicate = _text(row.get("predicate"), "predicate").lower()
    value = _text(row.get("value"), "value")
    if row.get("epistemic_status") != "SUPPORTED_HYPOTHESIS":
        raise WorldStateInputHeld("belief_epistemic_status_not_supported_hypothesis")
    evidence_refs = _refs(row.get("evidence_refs", []), "evidence_refs")
    observation_ids = _refs(row.get("observation_ids", []), "observation_ids")
    modalities = _refs(row.get("modalities", []), "modalities")
    observed_at = sorted({
        _timestamp(item, "belief_observed_at")
        for item in _sequence(row.get("observed_at", []), "observed_at", MAX_EVIDENCE_REFS)
    })
    spans = []
    for span in _sequence(row.get("temporal_spans", []), "temporal_spans", MAX_EVIDENCE_REFS):
        if not isinstance(span, Mapping):
            raise WorldStateInputHeld("temporal_span_invalid")
        start, end = span.get("start_seconds"), span.get("end_seconds")
        if (
            isinstance(start, bool) or isinstance(end, bool)
            or not isinstance(start, (int, float))
            or not isinstance(end, (int, float))
            or not isfinite(float(start)) or not isfinite(float(end))
            or float(start) < 0 or float(end) <= float(start)
        ):
            raise WorldStateInputHeld("temporal_span_invalid")
        spans.append({
            "start_seconds": float(start),
            "end_seconds": float(end),
            "evidence_ref": _text(span.get("evidence_ref"), "temporal_span_evidence_ref"),
        })
    spans.sort(key=lambda item: (item["start_seconds"], item["end_seconds"], item["evidence_ref"]))
    return {
        "subject_ref": subject,
        "predicate": predicate,
        "value": value,
        "support_score": _score(row.get("support_score")),
        "support_count": int(row.get("support_count", 0)),
        "independent_source_count": int(row.get("independent_source_count", 0)),
        "observation_ids": observation_ids,
        "evidence_refs": evidence_refs,
        "modalities": modalities,
        "observed_at": observed_at,
        "temporal_spans": spans,
        "epistemic_status": "SUPPORTED_HYPOTHESIS",
    }


def build_cognitive_world_state(
    fusion_result: Mapping[str, Any],
    *,
    generated_at: str | None = None,
) -> dict[str, Any]:
    """Build an immutable-style scene/world projection; performs no I/O."""
    if not isinstance(fusion_result, Mapping):
        raise WorldStateInputHeld("fusion_result_not_a_mapping")
    if fusion_result.get("schema_version") != FUSION_SCHEMA_VERSION:
        raise WorldStateInputHeld("fusion_schema_mismatch")
    if fusion_result.get("execution_authority") != "none":
        raise WorldStateInputHeld("fusion_execution_authority_not_none")
    if fusion_result.get("external_actions_performed") is not False:
        raise WorldStateInputHeld("fusion_external_action_state_invalid")

    evaluated_at = _timestamp(
        fusion_result.get("evaluated_at"), "fusion_evaluated_at"
    )
    snapshot_time = _timestamp(
        generated_at or datetime.now(timezone.utc).isoformat(), "generated_at"
    )
    beliefs = [
        _normalise_belief(row)
        for row in _sequence(fusion_result.get("beliefs", []), "beliefs", MAX_BELIEFS)
    ]
    conflicts = _sequence(fusion_result.get("conflicts", []), "conflicts", MAX_CONFLICTS)
    risks = _sequence(fusion_result.get("risk_assessments", []), "risk_assessments", MAX_CONFLICTS)
    requests = _sequence(fusion_result.get("requested_observations", []), "requested_observations", MAX_CONFLICTS)

    entities: dict[str, list[dict[str, Any]]] = {}
    events: list[dict[str, Any]] = []
    relationships: list[dict[str, Any]] = []
    for belief in beliefs:
        subject = belief["subject_ref"]
        entities.setdefault(subject, []).append(belief)
        if belief["predicate"] in EVENT_PREDICATES:
            identity = "|".join((
                subject, belief["predicate"], belief["value"],
                *belief["evidence_refs"],
            ))
            events.append({
                "event_ref": "event-hypothesis:" + sha256(identity.encode("utf-8")).hexdigest(),
                "subject_ref": subject,
                "event_type": belief["predicate"],
                "value": belief["value"],
                "support_score": belief["support_score"],
                "independent_source_count": belief["independent_source_count"],
                "temporal_spans": belief["temporal_spans"],
                "observed_at": belief["observed_at"],
                "evidence_refs": belief["evidence_refs"],
                "status": "HYPOTHESIS_NOT_CONFIRMED",
                "confirmed_physical_event": False,
            })
        if belief["predicate"] in RELATIONSHIP_PREDICATES:
            relationships.append({
                "subject_ref": subject,
                "predicate": belief["predicate"],
                "object_ref": belief["value"],
                "support_score": belief["support_score"],
                "evidence_refs": belief["evidence_refs"],
                "status": "HYPOTHESISED_RELATIONSHIP",
            })

    entity_rows = [
        {
            "entity_ref": entity_ref,
            "claims": sorted(
                claims, key=lambda item: (item["predicate"], item["value"])
            ),
            "status": "EVIDENCE_BACKED_HYPOTHESIS",
        }
        for entity_ref, claims in sorted(entities.items())
    ]

    conflict_rows = []
    unknowns = []
    for conflict in conflicts:
        if not isinstance(conflict, Mapping):
            raise WorldStateInputHeld("conflict_not_an_object")
        subject = _text(conflict.get("subject_ref"), "conflict_subject_ref")
        predicate = _text(conflict.get("predicate"), "conflict_predicate")
        alternatives = _sequence(conflict.get("alternatives", []), "conflict_alternatives", 20)
        conflict_rows.append({
            "subject_ref": subject,
            "predicate": predicate,
            "alternatives": list(alternatives),
            "status": "UNRESOLVED_CONFLICT",
        })
        unknowns.append({
            "subject_ref": subject,
            "kind": "conflicting_claims",
            "predicate": predicate,
            "status": "UNKNOWN_PENDING_INDEPENDENT_EVIDENCE",
        })

    risk_rows = []
    for risk in risks:
        if not isinstance(risk, Mapping):
            raise WorldStateInputHeld("risk_assessment_not_an_object")
        risk_row = dict(risk)
        if risk_row.get("confirmed_danger") is not False:
            raise WorldStateInputHeld("risk_confirmation_not_permitted")
        if risk_row.get("external_escalation_authorised") is not False:
            raise WorldStateInputHeld("risk_escalation_authority_not_permitted")
        risk_rows.append(risk_row)
        if risk_row.get("status") != "CORROBORATED_CUE":
            unknowns.append({
                "subject_ref": risk_row.get("subject_ref"),
                "kind": "risk_cue_requires_corroboration",
                "predicate": risk_row.get("risk_cue"),
                "status": "UNKNOWN_PENDING_INDEPENDENT_EVIDENCE",
            })

    if not beliefs:
        unknowns.append({
            "subject_ref": None,
            "kind": "no_supported_world_observations",
            "status": "WORLD_STATE_UNKNOWN",
        })

    event_rows = sorted(events, key=lambda item: (
        item["subject_ref"], item["event_type"], item["value"], item["event_ref"]
    ))
    relationship_rows = sorted(relationships, key=lambda item: (
        item["subject_ref"], item["predicate"], item["object_ref"]
    ))
    return {
        "schema_version": SCHEMA_VERSION,
        "generated_at": snapshot_time,
        "source_evaluated_at": evaluated_at,
        "state": "EVIDENCE_PRESENT" if beliefs else "UNKNOWN",
        "entities": entity_rows,
        "events": event_rows,
        "relationships": relationship_rows,
        "conflicts": conflict_rows,
        "risk_assessments": risk_rows,
        "unknowns": unknowns,
        "requested_observations": list(requests),
        "coverage": {
            "evidence_count": int(fusion_result.get("evidence_count", 0)),
            "belief_count": len(beliefs),
            "entity_count": len(entity_rows),
            "event_hypothesis_count": len(event_rows),
            "relationship_hypothesis_count": len(relationship_rows),
            "unresolved_conflict_count": len(conflict_rows),
            "unknown_count": len(unknowns),
        },
        "epistemic_policy": {
            "observations_inferred_forecasts_and_simulations_are_separate": True,
            "supported_beliefs_are_not_verified_truth": True,
            "events_are_not_confirmed_physical_events": True,
            "conflicts_are_retained": True,
            "unknown_is_not_false": True,
        },
        "execution_authority": "none",
        "external_actions_performed": False,
        "persistence_performed": False,
    }
