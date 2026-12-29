"""Bounded ATHENA cognitive decision lifecycle.

This module composes the deterministic deliberative planner with the existing
metacognitive reviewer (``agi_control_plane.review_cognitive_result``) and
accepts verification evidence produced by the existing independent verification
owners (``candidate_verification``, ``execution_plane_verification`` and
``agi_control_plane.review_task_verification_evidence``).

It does not implement a verifier, execute actions, persist memory, approve
execution or grant authority. Caller-supplied packets are validated against
existing owner schemas but their authenticity is never assumed.
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
import re
from typing import Any, Mapping, Sequence

from empire_os.agentos_evidence_adapter import (
    AgentOSWorkEvidenceError,
    read_agentos_completed_work_evidence,
)
from empire_os.agi_control_plane import (
    review_cognitive_result,
    review_task_verification_evidence,
)

DECISION_SCHEMA_VERSION = "athena.cognitive_decision.v1"
PLAN_REVIEW_SCHEMA_VERSION = "athena.plan_metacognitive_review.v1"
PLAN_SCHEMA_VERSION = "athena.deliberative_plan.v1"
REVIEW_SCHEMA_VERSION = "athena.metacognitive_review.v1"

PLAN_STATES = {"HELD", "READY_FOR_INDEPENDENT_REVIEW"}
DECISION_STATES = {
    "RETURN_FOR_CORRECTION",
    "AWAITING_INDEPENDENT_VERIFICATION",
    "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL",
}
REVIEW_STATES = {"HOLD", "REVIEW_REQUIRED", "READY_FOR_INDEPENDENT_REVIEW"}
ACCEPTED_OUTCOMES = {"PASSED", "PASSED_WITH_LIMITATIONS"}
AWAITING_OUTCOMES = {"AWAITING_PROMPTFOO"}
COLLECTION_SCHEMA_VERSION = "athena.owner_verification_evidence_collection.v1"
VERIFICATION_EVIDENCE_SOURCES = ("caller_supplied", "owners")

TASK_KEY_PATTERN = re.compile(r"task_[0-9a-f]{24}")
HEX64_PATTERN = re.compile(r"[0-9a-f]{64}")
CODER_EVIDENCE_REF_PATTERN = re.compile(
    r"coder_job:coder_job_[0-9a-f]{32}:verification:[0-9a-f]{64}"
)
MAX_OPTIONS = 50
MAX_STEPS = 50
MAX_EVIDENCE_REFS = 300
MAX_UNKNOWNS = 50
MAX_VERIFICATION_EVIDENCE = 20
MAX_ACTIONS = 30

REQUIRED_PLAN_CRITERIA = (
    "eligible_plan_selected",
    "evidence_grounded_to_declared_scope",
    "alternative_options_compared",
    "dependencies_complete_and_ordered",
    "world_state_conditions_consistent",
    "resource_and_cost_assessment_present",
    "risk_assessment_present",
    "assumptions_declared",
    "safety_stop_conditions_present",
    "authority_and_capability_bounds_checked",
    "specialist_availability_authenticated",
    "acceptance_criteria_defined_and_addressed",
    "missing_information_and_unknowns_declared",
)

_CRITERION_CORRECTIONS = {
    "eligible_plan_selected": "repair_plan_blockers_or_add_grounded_option",
    "evidence_grounded_to_declared_scope": (
        "attach_missing_evidence_to_task_or_remove_unsupported_reference"
    ),
    "alternative_options_compared": "add_second_candidate_plan_option",
    "dependencies_complete_and_ordered": "repair_plan_step_dependencies",
    "world_state_conditions_consistent": (
        "obtain_independent_world_evidence_or_supply_world_state"
    ),
    "resource_and_cost_assessment_present": (
        "add_expected_cost_and_value_estimates"
    ),
    "risk_assessment_present": "add_risk_score_estimate",
    "assumptions_declared": "declare_plan_assumptions",
    "safety_stop_conditions_present": "add_explicit_stop_conditions",
    "authority_and_capability_bounds_checked": (
        "resolve_capability_review_permissions"
    ),
    "specialist_availability_authenticated": (
        "resolve_specialists_through_authenticated_agentos_or_skillforge_owner"
    ),
    "acceptance_criteria_defined_and_addressed": (
        "define_and_map_measurable_acceptance_criteria"
    ),
    "missing_information_and_unknowns_declared": (
        "declare_missing_information_and_unknowns"
    ),
}

_DIMENSIONS = (
    (
        "evidence_quality_and_provenance",
        ("evidence_grounded_to_declared_scope",),
        (),
        "Grounding is checked only against the declared scope; evidence "
        "authenticity is not verified.",
    ),
    (
        "contradictions_and_uncertainty",
        ("world_state_conditions_consistent",),
        ("world", "conflict", "contradiction", "hypotheses"),
        "World-state conditions remain supported hypotheses, never verified "
        "facts.",
    ),
    (
        "missing_information",
        ("missing_information_and_unknowns_declared",),
        (),
        "Missing information and unknowns are recorded explicitly.",
    ),
    (
        "unsupported_assumptions",
        ("assumptions_declared",),
        ("assumption",),
        "Assumptions are declared by the planner and are not verified facts.",
    ),
    (
        "alternative_explanations_and_options",
        ("alternative_options_compared",),
        ("single_option",),
        "Alternative options are compared; held options retain blockers.",
    ),
    (
        "dependency_completeness",
        ("dependencies_complete_and_ordered",),
        ("dependency",),
        "Step dependencies must resolve and be complete.",
    ),
    (
        "feasibility_resource_and_cost",
        ("resource_and_cost_assessment_present", "risk_assessment_present"),
        ("resource_cost", "risk_assessment"),
        "Cost, value and risk are owner-supplied planning estimates.",
    ),
    (
        "safety_and_security",
        ("safety_stop_conditions_present",),
        ("stop_conditions",),
        "Stop conditions are declared; execution approval remains separate.",
    ),
    (
        "specialist_authenticity_and_availability",
        ("specialist_availability_authenticated",),
        ("specialist",),
        "Specialists require authenticated resolution by an existing registry "
        "owner.",
    ),
    (
        "permission_and_authority_boundaries",
        ("authority_and_capability_bounds_checked",),
        ("capability", "authority"),
        "Capability grants are advisory and caller-supplied; Governor "
        "verification remains required.",
    ),
    (
        "measurable_acceptance_criteria",
        ("acceptance_criteria_defined_and_addressed",),
        ("acceptance_criteria",),
        "Acceptance criteria must be defined and mapped; coverage claims are "
        "not verified outcomes.",
    ),
)

_VERIFICATION_PLANNER_CACHE: dict[str, Any] = {}


def _text(value: Any, field: str, *, required: bool = True, max_length: int = 512) -> str:
    if value is None:
        if required:
            raise ValueError(f"{field}_required")
        return ""
    if not isinstance(value, str):
        raise ValueError(f"{field}_must_be_a_string")
    cleaned = value.strip()
    if required and not cleaned:
        raise ValueError(f"{field}_required")
    if len(cleaned) > max_length:
        raise ValueError(f"{field}_too_long")
    return cleaned


def _string_list(value: Any, field: str, *, max_items: int = 200) -> list[str]:
    if isinstance(value, (str, bytes)) or not isinstance(value, Sequence):
        raise ValueError(f"{field}_must_be_a_sequence")
    if len(value) > max_items:
        raise ValueError(f"{field}_limit_exceeded")
    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str) or not item.strip():
            raise ValueError(f"{field}_contains_invalid_value")
        if len(item.strip()) > 512:
            raise ValueError(f"{field}_value_too_long")
        cleaned.append(item.strip())
    return list(dict.fromkeys(cleaned))


def _timestamp(value: str | None) -> str:
    if value is None:
        return datetime.now().astimezone().isoformat()
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (AttributeError, TypeError, ValueError):
        raise ValueError("evaluated_at_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("evaluated_at_must_be_timezone_aware")
    return parsed.isoformat()


def _validate_plan(plan: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(plan, Mapping):
        raise ValueError("plan_must_be_a_mapping")
    if plan.get("schema_version") != PLAN_SCHEMA_VERSION:
        raise ValueError("plan_schema_mismatch")
    if plan.get("execution_authority") != "none":
        raise ValueError("plan_authority_invalid")
    for flag in (
        "execution_ready",
        "execution_performed",
        "tasks_scheduled",
        "persistence_performed",
        "external_actions_performed",
        "model_inference_performed",
        "private_chain_of_thought_persisted",
        "model_weight_mutation",
        "policy_mutation",
        "permission_expansion",
    ):
        if plan.get(flag) is not False:
            raise ValueError(f"plan_{flag}_invalid")
    if plan.get("evidence_authenticity_verified") is not False:
        raise ValueError("plan_evidence_authenticity_invalid")
    if plan.get("specialist_availability_authenticated") is not False:
        raise ValueError("plan_specialist_authentication_invalid")

    task_id = _text(plan.get("task_id"), "plan_task_id", max_length=256)
    plan_ref = _text(plan.get("plan_ref"), "plan_ref", max_length=128)
    if not plan_ref.startswith("athena-plan:"):
        raise ValueError("plan_ref_invalid")
    plan_digest = _text(plan.get("plan_digest"), "plan_digest", max_length=64)
    if HEX64_PATTERN.fullmatch(plan_digest) is None:
        raise ValueError("plan_digest_invalid")
    plan_state = plan.get("plan_state")
    if plan_state not in PLAN_STATES:
        raise ValueError("plan_state_invalid")

    options = plan.get("options")
    if isinstance(options, (str, bytes)) or not isinstance(options, Sequence):
        raise ValueError("plan_options_must_be_a_sequence")
    if len(options) > MAX_OPTIONS:
        raise ValueError("plan_options_limit_exceeded")
    if any(not isinstance(item, Mapping) for item in options):
        raise ValueError("plan_option_must_be_an_object")

    selected = plan.get("selected_plan")
    selected_option_id = plan.get("selected_option_id")
    if plan_state == "READY_FOR_INDEPENDENT_REVIEW":
        if (
            not isinstance(selected, Mapping)
            or not isinstance(selected_option_id, str)
            or selected.get("option_id") != selected_option_id
            or selected.get("status") != "ELIGIBLE"
        ):
            raise ValueError("plan_selected_option_invalid")
        steps = selected.get("steps")
        if (
            isinstance(steps, (str, bytes))
            or not isinstance(steps, Sequence)
            or not steps
            or len(steps) > MAX_STEPS
        ):
            raise ValueError("plan_selected_steps_invalid")
        for step in steps:
            if not isinstance(step, Mapping):
                raise ValueError("plan_step_must_be_an_object")
            _text(step.get("step_id"), "plan_step_id", max_length=128)
        order = selected.get("dependency_order")
        if isinstance(order, (str, bytes)) or not isinstance(order, Sequence):
            raise ValueError("plan_dependency_order_invalid")
    else:
        if selected is not None or selected_option_id is not None:
            raise ValueError("plan_selected_plan_state_inconsistent")

    grounding_refs = _string_list(
        plan.get("grounding_evidence_refs", []),
        "plan_grounding_evidence_refs",
        max_items=MAX_EVIDENCE_REFS,
    )
    unknowns = _string_list(
        plan.get("unknowns", []), "plan_unknowns", max_items=MAX_UNKNOWNS
    )
    next_steps = _string_list(
        plan.get("next_evidence_steps", []),
        "plan_next_evidence_steps",
        max_items=MAX_ACTIONS,
    )
    blockers = _string_list(
        plan.get("blockers", []), "plan_blockers", max_items=MAX_ACTIONS
    )
    task_criteria = _string_list(
        plan.get("task_acceptance_criteria", []),
        "plan_task_acceptance_criteria",
        max_items=50,
    )
    selected_addressed = _string_list(
        plan.get("selected_addressed_criteria", []),
        "plan_selected_addressed_criteria",
        max_items=50,
    )
    selected_unaddressed = _string_list(
        plan.get("selected_unaddressed_criteria", []),
        "plan_selected_unaddressed_criteria",
        max_items=50,
    )
    world_trace = plan.get("world_state_trace")
    if world_trace is not None and not isinstance(world_trace, Mapping):
        raise ValueError("plan_world_state_trace_invalid")

    return {
        "task_id": task_id,
        "plan_ref": plan_ref,
        "plan_digest": plan_digest,
        "plan_state": plan_state,
        "selected": selected if isinstance(selected, Mapping) else None,
        "selected_option_id": selected_option_id,
        "options": list(options),
        "grounding_refs": grounding_refs,
        "unknowns": unknowns,
        "next_evidence_steps": next_steps,
        "blockers": blockers,
        "task_acceptance_criteria": task_criteria,
        "selected_addressed_criteria": selected_addressed,
        "selected_unaddressed_criteria": selected_unaddressed,
        "world_state_trace": world_trace,
        "task_mode": plan.get("task_mode"),
        "problem_source": plan.get("problem_source"),
        "capability_inputs": (
            dict(plan["capability_inputs"])
            if isinstance(plan.get("capability_inputs"), Mapping)
            else {}
        ),
    }


def _dimension_rows(
    addressed: set[str],
    unknowns: Sequence[str],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for name, criteria, tokens, note in _DIMENSIONS:
        missing = [criterion for criterion in criteria if criterion not in addressed]
        related_unknowns = [
            item
            for item in unknowns
            if not tokens or any(token in item.lower() for token in tokens)
        ]
        if missing:
            status = "GAP"
        elif name == "missing_information":
            status = "ADDRESSED_WITH_OPEN_UNKNOWNS" if unknowns else "ADDRESSED"
        elif tokens and related_unknowns:
            status = "ADDRESSED_WITH_OPEN_UNKNOWNS"
        else:
            status = "ADDRESSED"
        rows.append(
            {
                "dimension": name,
                "status": status,
                "criteria": list(criteria),
                "missing_criteria": missing,
                "related_unknowns": related_unknowns[:10],
                "note": note,
            }
        )
    return rows


def review_deliberative_plan(
    plan: Mapping[str, Any],
    *,
    minimum_confidence: float = 0.65,
    evaluated_at: str | None = None,
) -> dict[str, Any]:
    """Review a deliberative plan with the existing metacognitive owner.

    The review checks evidence grounding, uncertainty, alternatives,
    dependencies, feasibility, safety, specialist authenticity, authority
    boundaries and acceptance criteria. It never verifies claims or executes
    the plan.
    """
    if (
        isinstance(minimum_confidence, bool)
        or not isinstance(minimum_confidence, (int, float))
        or not 0 <= minimum_confidence <= 1
    ):
        raise ValueError("minimum_confidence_out_of_range")
    validated = _validate_plan(plan)
    evaluated = _timestamp(evaluated_at)

    plan_ref = validated["plan_ref"]
    plan_digest = validated["plan_digest"]
    plan_state = validated["plan_state"]
    selected = validated["selected"]
    options = validated["options"]
    world_trace = validated["world_state_trace"]
    unknowns: list[str] = list(validated["unknowns"])

    world_ref = None
    if isinstance(world_trace, Mapping):
        raw_world_ref = world_trace.get("world_state_ref")
        if isinstance(raw_world_ref, str) and raw_world_ref.strip():
            world_ref = raw_world_ref.strip()
    available_refs = sorted(
        set(validated["grounding_refs"]) | {plan_ref} | ({world_ref} if world_ref else set())
    )
    available_set = set(available_refs)

    claims: list[dict[str, Any]] = []

    def add_claim(
        claim_id: str,
        statement: str,
        claim_type: str,
        confidence: float,
        refs: Sequence[str] | None = None,
    ) -> None:
        if len(claims) >= 80:
            return
        cleaned = [
            ref for ref in dict.fromkeys(refs or [plan_ref]) if ref in available_set
        ] or [plan_ref]
        claims.append(
            {
                "claim_id": claim_id,
                "statement": statement,
                "claim_type": claim_type,
                "confidence": round(float(confidence), 4),
                "evidence_refs": cleaned,
            }
        )

    addressed: set[str] = set()

    if selected is None:
        add_claim(
            "plan_state",
            f"The planner returned plan_state {plan_state} with "
            f"{len(validated['blockers'])} blocker(s) and selected no option.",
            "observation",
            0.95,
        )
        unknowns.append("plan_held_no_eligible_option_selected")
        if (
            validated["blockers"]
            or unknowns
            or validated["next_evidence_steps"]
        ):
            addressed.add("missing_information_and_unknowns_declared")
        else:
            unknowns.append("no_correction_guidance_recorded")
    else:
        addressed.add("eligible_plan_selected")
        add_claim(
            "plan_state",
            f"The planner returned plan_state {plan_state} and selected option "
            f"{selected.get('option_id')}. Selection is a planning decision, not "
            "verification or approval.",
            "observation",
            0.9,
        )
        if (
            isinstance(plan.get("unknowns"), Sequence)
            and isinstance(plan.get("next_evidence_steps"), Sequence)
        ):
            addressed.add("missing_information_and_unknowns_declared")

        steps = [step for step in selected.get("steps", []) if isinstance(step, Mapping)]

        option_refs = _string_list(
            selected.get("evidence_refs", []),
            "selected_option_evidence_refs",
            max_items=MAX_EVIDENCE_REFS,
        )
        step_refs: list[str] = []
        for step in steps:
            step_refs.extend(
                _string_list(
                    step.get("evidence_refs", []),
                    "selected_step_evidence_refs",
                    max_items=MAX_EVIDENCE_REFS,
                )
            )
        declared_refs = sorted(set(option_refs) | set(step_refs))
        ungrounded = sorted(set(declared_refs) - set(validated["grounding_refs"]))
        if ungrounded:
            unknowns.append("plan_declares_evidence_outside_grounding_scope")
            add_claim(
                "evidence_grounding",
                f"The selected option references {len(ungrounded)} evidence "
                "ref(s) outside the supplied grounding scope.",
                "inference",
                0.85,
            )
        else:
            addressed.add("evidence_grounded_to_declared_scope")
            add_claim(
                "evidence_grounding",
                f"All {len(declared_refs)} evidence reference(s) declared by the "
                "selected option and its steps are within the supplied grounding "
                "scope. Grounding is not evidence authenticity verification.",
                "inference",
                0.85,
                [plan_ref, *declared_refs],
            )
            if not declared_refs:
                unknowns.append(
                    "selected_option_has_no_direct_evidence_references"
                )

        if len(options) >= 2:
            addressed.add("alternative_options_compared")
            held_count = sum(
                1
                for item in options
                if item.get("status") == "HELD"
            )
            add_claim(
                "option_comparison",
                f"The planner evaluated {len(options)} candidate options and "
                f"retained {held_count} held option(s) with blockers. Selection "
                "used a transparent heuristic, not optimisation proof.",
                "inference",
                0.85,
            )
        else:
            unknowns.append("single_option_no_comparative_alternative")
            add_claim(
                "option_comparison",
                "Only one candidate option was evaluated; no comparative "
                "alternative was available.",
                "inference",
                0.85,
            )

        step_ids = [str(step.get("step_id")) for step in steps]
        order = list(selected.get("dependency_order", []))
        order_valid = (
            len(order) == len(steps)
            and all(isinstance(item, str) for item in order)
            and set(order) == set(step_ids)
        )
        if order_valid:
            addressed.add("dependencies_complete_and_ordered")
            add_claim(
                "dependency_order",
                f"The selected plan contains {len(steps)} step(s) and a "
                "dependency order covering every step exactly once.",
                "observation",
                0.9,
            )
        else:
            unknowns.append("dependency_order_incomplete_or_inconsistent")
            add_claim(
                "dependency_order",
                "The selected plan dependency order does not cover every step "
                "exactly once.",
                "observation",
                0.9,
            )

        checks_raw = selected.get("world_condition_checks", [])
        if isinstance(checks_raw, (str, bytes)) or not isinstance(checks_raw, Sequence):
            raise ValueError("plan_world_condition_checks_invalid")
        condition_checks = [
            check for check in checks_raw if isinstance(check, Mapping)
        ]
        if world_trace is None:
            if not condition_checks:
                addressed.add("world_state_conditions_consistent")
                add_claim(
                    "world_state",
                    "No world-state trace was supplied and the selected plan "
                    "declares no required world conditions; world-dependent "
                    "assumptions remain unknown.",
                    "inference",
                    0.85,
                )
            else:
                unknowns.append("world_state_missing_for_condition_checks")
                add_claim(
                    "world_state",
                    "World-condition checks exist without a world-state trace.",
                    "inference",
                    0.85,
                )
            if "world_state_not_supplied" not in unknowns:
                unknowns.append("world_state_not_supplied")
        elif condition_checks:
            supported = all(
                check.get("status") == "SUPPORTED_HYPOTHESIS"
                for check in condition_checks
            )
            matched_refs: list[str] = []
            for check in condition_checks:
                refs = check.get("matched_evidence_refs", [])
                if isinstance(refs, Sequence) and not isinstance(refs, (str, bytes)):
                    matched_refs.extend(
                        ref for ref in refs if isinstance(ref, str) and ref.strip()
                    )
            if supported:
                addressed.add("world_state_conditions_consistent")
                add_claim(
                    "world_state",
                    f"All {len(condition_checks)} required world condition(s) are "
                    "matched only as supported hypotheses from world-state "
                    "evidence; they are not verified facts.",
                    "hypothesis",
                    0.85,
                    [plan_ref, *matched_refs],
                )
                unknowns.append(
                    "supported_world_hypotheses_are_not_verified_facts"
                )
            else:
                unknowns.append("world_condition_checks_not_supported_hypotheses")
                add_claim(
                    "world_state",
                    "At least one required world condition is not a supported "
                    "hypothesis in the supplied world-state trace.",
                    "inference",
                    0.85,
                )
        else:
            addressed.add("world_state_conditions_consistent")
            world_state_label = world_trace.get("state")
            add_claim(
                "world_state",
                "The selected plan declares no required world-state conditions; "
                f"the supplied world-state trace has state {world_state_label} "
                "and its hypotheses are not verified facts.",
                "inference",
                0.85,
                [plan_ref] + ([world_ref] if world_ref else []),
            )

        cost = selected.get("expected_cost_cents")
        value = selected.get("expected_value_cents")
        numeric_cost = isinstance(cost, (int, float)) and not isinstance(cost, bool)
        numeric_value = isinstance(value, (int, float)) and not isinstance(value, bool)
        if numeric_cost and numeric_value:
            addressed.add("resource_and_cost_assessment_present")
            add_claim(
                "resource_cost",
                f"The selected option declares expected cost {int(cost)} cents "
                f"and expected value {int(value)} cents. These are owner-supplied "
                "planning estimates, not observed economics.",
                "observation",
                0.8,
            )
        else:
            unknowns.append("resource_cost_estimate_missing_from_selected_option")
            add_claim(
                "resource_cost",
                "The selected option omits expected cost and/or expected value; "
                "resource feasibility is not assessed.",
                "inference",
                0.8,
            )

        risk = selected.get("risk_score")
        if isinstance(risk, (int, float)) and not isinstance(risk, bool):
            addressed.add("risk_assessment_present")
            add_claim(
                "risk",
                f"The selected option declares an owner-supplied risk score of "
                f"{risk}; the score is not an independently measured risk.",
                "observation",
                0.8,
            )
        else:
            unknowns.append("risk_assessment_missing_from_selected_option")
            add_claim(
                "risk",
                "The selected option omits a risk score; risk feasibility is "
                "not assessed.",
                "inference",
                0.8,
            )

        assumptions = _string_list(
            selected.get("assumptions", []),
            "selected_option_assumptions",
            max_items=50,
        )
        stop_conditions = _string_list(
            selected.get("stop_conditions", []),
            "selected_option_stop_conditions",
            max_items=50,
        )
        if assumptions:
            addressed.add("assumptions_declared")
            unknowns.append("selected_plan_assumptions_not_independently_verified")
        else:
            unknowns.append("selected_option_omits_assumptions")
        if stop_conditions:
            addressed.add("safety_stop_conditions_present")
        else:
            unknowns.append("selected_option_omits_stop_conditions")
        add_claim(
            "assumptions_and_stops",
            f"The selected option declares {len(assumptions)} assumption(s) and "
            f"{len(stop_conditions)} stop condition(s); human approval flag is "
            f"{bool(selected.get('requires_human_approval'))}.",
            "observation",
            0.85,
        )

        required_caps = _string_list(
            selected.get("required_capabilities", []),
            "selected_option_required_capabilities",
            max_items=50,
        )
        cap_reviews_raw = selected.get("capability_reviews", [])
        if isinstance(cap_reviews_raw, (str, bytes)) or not isinstance(
            cap_reviews_raw, Sequence
        ):
            raise ValueError("plan_capability_reviews_invalid")
        cap_reviews = {
            review.get("capability"): review
            for review in cap_reviews_raw
            if isinstance(review, Mapping)
        }
        if not required_caps:
            addressed.add("authority_and_capability_bounds_checked")
            mode = validated["capability_inputs"].get("authority_mode", "unknown")
            add_claim(
                "authority_bounds",
                "The selected option requires no registered capability grants; "
                f"authority mode is {mode} and side-effect class is "
                f"{selected.get('side_effect_class')}.",
                "observation",
                0.85,
            )
        else:
            permitted = all(
                isinstance(cap_reviews.get(cap), Mapping)
                and cap_reviews[cap].get("permitted") is True
                and not cap_reviews[cap].get("blockers")
                for cap in required_caps
            )
            if permitted:
                addressed.add("authority_and_capability_bounds_checked")
            unknowns.append(
                "capability_grants_are_caller_supplied_and_require_governor_verification"
            )
            mode = validated["capability_inputs"].get("authority_mode", "unknown")
            add_claim(
                "authority_bounds",
                f"Capability review records permit {len(required_caps)} required "
                f"capability grant(s) under advisory authority mode {mode} with "
                "caller-supplied grants; WARDEN/Governor verification is still "
                "required.",
                "observation",
                0.8,
            )

        specialist_entries: list[tuple[str, Mapping[str, Any] | None]] = []
        seen_disciplines: set[str] = set()
        for step in steps:
            discipline = step.get("specialist_discipline")
            if not isinstance(discipline, str) or not discipline.strip():
                continue
            key = discipline.strip().casefold()
            if key in seen_disciplines:
                continue
            seen_disciplines.add(key)
            resolution = step.get("specialist_resolution")
            specialist_entries.append(
                (
                    discipline.strip(),
                    resolution if isinstance(resolution, Mapping) else None,
                )
            )
        if not specialist_entries:
            addressed.add("specialist_availability_authenticated")
            add_claim(
                "specialists",
                "The selected plan uses no external specialist disciplines; "
                "specialist authenticity is not applicable.",
                "inference",
                0.9,
            )
        else:
            unauthenticated = [
                discipline
                for discipline, resolution in specialist_entries
                if not (
                    isinstance(resolution, Mapping)
                    and resolution.get("authenticated") is True
                    and isinstance(resolution.get("status"), str)
                    and resolution["status"].startswith("RESOLVED")
                )
            ]
            if not unauthenticated:
                addressed.add("specialist_availability_authenticated")
                add_claim(
                    "specialists",
                    f"All {len(specialist_entries)} specialist discipline(s) "
                    "declare authenticated owner resolution.",
                    "inference",
                    0.85,
                )
            else:
                for discipline in unauthenticated:
                    unknowns.append(
                        f"specialist_availability_not_authenticated:{discipline}"
                    )
                caller_supplied = [
                    discipline
                    for discipline, resolution in specialist_entries
                    if discipline in unauthenticated
                    and not (
                        isinstance(resolution, Mapping)
                        and resolution.get("owner_record_verified") is True
                        and resolution.get("resolution_source")
                        in {"skillforge", "agent_tool_execution_plane"}
                    )
                ]
                if caller_supplied:
                    unknowns.append(
                        "specialist_resolution_is_caller_supplied_and_unauthenticated"
                    )
                    add_claim(
                        "specialists",
                        "The selected plan relies on external specialist "
                        f"discipline(s) {sorted(unauthenticated)} whose resolution "
                        "is not authenticated by an existing specialist registry "
                        "owner.",
                        "inference",
                        0.85,
                    )
                else:
                    unknowns.append(
                        "specialist_resolution_owner_records_verified_but_"
                        "agent_identity_unauthenticated"
                    )
                    add_claim(
                        "specialists",
                        "The selected plan relies on external specialist "
                        f"discipline(s) {sorted(unauthenticated)} with existing "
                        "owner records verified, but no authenticated runtime "
                        "agent identity.",
                        "inference",
                        0.85,
                    )

        task_criteria = validated["task_acceptance_criteria"]
        selected_unaddressed = validated["selected_unaddressed_criteria"]
        covered = {item.casefold() for item in validated["selected_addressed_criteria"]}
        if (
            task_criteria
            and not selected_unaddressed
            and all(item.casefold() in covered for item in task_criteria)
        ):
            addressed.add("acceptance_criteria_defined_and_addressed")
            add_claim(
                "acceptance_criteria",
                f"The task declares {len(task_criteria)} acceptance criteria and "
                "the selected option declares coverage of all of them; coverage "
                "claims are not verified outcomes.",
                "observation",
                0.85,
            )
        elif not task_criteria:
            unknowns.append("acceptance_criteria_not_defined_by_task")
            add_claim(
                "acceptance_criteria",
                "The task declares no measurable acceptance criteria; completion "
                "cannot be independently verified.",
                "inference",
                0.85,
            )
        else:
            unknowns.append(
                "selected_option_does_not_address_all_acceptance_criteria"
            )
            add_claim(
                "acceptance_criteria",
                "The selected option does not declare coverage of every task "
                "acceptance criterion.",
                "inference",
                0.85,
            )

    unknowns.append("plan_evidence_authenticity_not_independently_verified")
    unique_unknowns = list(dict.fromkeys(unknowns))[:MAX_UNKNOWNS]

    review = review_cognitive_result(
        result_id=f"plan-review:{plan_digest[:32]}",
        claims=claims,
        available_evidence_refs=available_refs,
        required_criteria=list(REQUIRED_PLAN_CRITERIA),
        addressed_criteria=sorted(addressed),
        known_unknowns=unique_unknowns,
        minimum_confidence=minimum_confidence,
    )
    if review.get("schema_version") != REVIEW_SCHEMA_VERSION:
        raise ValueError("metacognitive_review_contract_invalid")

    missing_criteria = [
        criterion
        for criterion in REQUIRED_PLAN_CRITERIA
        if criterion not in addressed
    ]
    corrections: list[str] = []
    if review["review_state"] == "HOLD":
        for criterion in missing_criteria:
            action = _CRITERION_CORRECTIONS.get(criterion)
            if action:
                corrections.append(action)
        corrections.extend(validated["next_evidence_steps"])
    else:
        corrections.extend(validated["next_evidence_steps"])
        corrections.append("resolve_or_explicitly_accept_remaining_unknowns")
    correction_actions = list(dict.fromkeys(corrections))[:MAX_ACTIONS]

    dimensions = _dimension_rows(addressed, unique_unknowns)

    return {
        "schema_version": PLAN_REVIEW_SCHEMA_VERSION,
        "evaluated_at": evaluated,
        "task_id": validated["task_id"],
        "plan_ref": plan_ref,
        "plan_digest": plan_digest,
        "plan_state": plan_state,
        "selected_option_id": validated["selected_option_id"],
        "minimum_confidence": float(minimum_confidence),
        "claims": claims,
        "required_criteria": list(REQUIRED_PLAN_CRITERIA),
        "addressed_criteria": sorted(addressed),
        "missing_criteria": missing_criteria,
        "known_unknowns": unique_unknowns,
        "evaluation_dimensions": dimensions,
        "review": review,
        "review_state": review["review_state"],
        "correction_actions": correction_actions,
        "requires_human_approval": bool(
            isinstance(selected, Mapping)
            and selected.get("requires_human_approval") is True
        ),
        "claims_verified": False,
        "evidence_authenticity_verified": False,
        "execution_ready": False,
        "execution_authority": "none",
        "execution_performed": False,
        "tasks_scheduled": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "model_inference_performed": False,
        "private_chain_of_thought_persisted": False,
        "policy_mutation": False,
        "permission_expansion": False,
    }


def _require_false(mapping: Mapping[str, Any], field: str, code: str) -> None:
    if mapping.get(field) is not False:
        raise ValueError(code)


def _normalise_candidate_verification(packet: Mapping[str, Any]) -> dict[str, Any]:
    if packet.get("schema_version") != "empire.candidate-verification.v1":
        raise ValueError("verification_evidence_schema_mismatch")
    if packet.get("execution_authority") != "none":
        raise ValueError("verification_evidence_authority_invalid")
    for flag in ("production_mutation", "production_merge", "production_deploy"):
        _require_false(packet, flag, "verification_evidence_authority_invalid")
    proposal_branch = _text(
        packet.get("proposal_branch"), "verification_proposal_branch", max_length=200
    )
    passed = packet.get("passed")
    if not isinstance(passed, bool):
        raise ValueError("verification_evidence_contract_invalid")
    changed_paths = _string_list(
        packet.get("changed_paths", []),
        "verification_changed_paths",
        max_items=500,
    )
    rejected_paths = _string_list(
        packet.get("rejected_paths", []),
        "verification_rejected_paths",
        max_items=500,
    )
    checks_raw = packet.get("checks", [])
    if isinstance(checks_raw, (str, bytes)) or not isinstance(checks_raw, Sequence):
        raise ValueError("verification_evidence_contract_invalid")
    if len(checks_raw) > 200:
        raise ValueError("verification_evidence_limit_exceeded")
    checks: list[dict[str, Any]] = []
    for check in checks_raw:
        if not isinstance(check, Mapping):
            raise ValueError("verification_evidence_contract_invalid")
        kind = _text(check.get("kind"), "verification_check_kind", max_length=64)
        returncode = check.get("returncode")
        if isinstance(returncode, bool) or not isinstance(returncode, int):
            raise ValueError("verification_evidence_contract_invalid")
        checks.append({"kind": kind, "returncode": returncode})
    failure_reason = packet.get("failure_reason")
    if failure_reason is not None:
        failure_reason = _text(
            failure_reason, "verification_failure_reason", max_length=256
        )
    proposal_commit = packet.get("proposal_commit")
    if proposal_commit is not None:
        proposal_commit = _text(
            proposal_commit, "verification_proposal_commit", max_length=128
        )
    patch_path = packet.get("candidate_patch_path")
    if patch_path is not None:
        patch_path = _text(
            patch_path, "verification_candidate_patch_path", max_length=512
        )

    if passed is not True or rejected_paths or failure_reason:
        outcome = "FAILED"
    elif not checks:
        outcome = "INSUFFICIENT"
    elif any(check["returncode"] != 0 for check in checks):
        outcome = "FAILED"
    else:
        outcome = "PASSED"
    evidence_ref = (
        f"candidate-verification:{proposal_branch}:"
        f"{proposal_commit or 'commit-unrecorded'}"
    )
    return {
        "schema_version": "empire.candidate-verification.v1",
        "target_kind": "repository_candidate",
        "target_ref": proposal_branch,
        "proposal_branch": proposal_branch,
        "outcome": outcome,
        "accepted": outcome in ACCEPTED_OUTCOMES,
        "evidence_ref": evidence_ref,
        "details": {
            "base_branch": packet.get("base_branch"),
            "proposal_commit": proposal_commit,
            "changed_paths": changed_paths[:100],
            "rejected_paths": rejected_paths[:100],
            "check_count": len(checks),
            "checks": checks[:50],
            "failure_reason": failure_reason,
            "candidate_patch_path": patch_path,
            "passed": passed,
        },
        "limitations": [
            "candidate verification ran in the owner's disposable clone; "
            "the packet is not authenticated here",
            "passing candidate checks does not approve merge, deployment or "
            "production promotion",
        ],
        "source_execution_authority": "none",
        "caller_supplied_packet_not_authenticated": True,
    }


def _normalise_verification_evidence(packet: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(packet, Mapping):
        raise ValueError("verification_evidence_must_be_an_object")
    schema = packet.get("schema_version")
    if schema == "empire.candidate-verification.v1":
        return _normalise_candidate_verification(packet)
    if schema == "empire.execution-plane-candidate-gate.v1":
        if packet.get("execution_authority") != "none":
            raise ValueError("verification_evidence_authority_invalid")
        _require_false(
            packet,
            "production_promotion_allowed",
            "verification_evidence_authority_invalid",
        )
        proposal_branch = _text(
            packet.get("proposal_branch"),
            "verification_proposal_branch",
            max_length=200,
        )
        inner_packet = packet.get("candidate_verification")
        if not isinstance(inner_packet, Mapping):
            raise ValueError("verification_evidence_contract_invalid")
        inner = _normalise_candidate_verification(inner_packet)
        if inner["proposal_branch"] != proposal_branch:
            raise ValueError("verification_evidence_contract_invalid")
        candidate_gate_passed = packet.get("candidate_gate_passed")
        awaiting_promptfoo = packet.get("awaiting_promptfoo")
        promptfoo_required = packet.get("promptfoo_required")
        for flag in (candidate_gate_passed, awaiting_promptfoo, promptfoo_required):
            if not isinstance(flag, bool):
                raise ValueError("verification_evidence_contract_invalid")
        if not promptfoo_required and awaiting_promptfoo:
            raise ValueError("verification_evidence_contract_invalid")
        if promptfoo_required and candidate_gate_passed:
            raise ValueError("verification_evidence_contract_invalid")
        if inner["outcome"] in {"FAILED", "INSUFFICIENT"}:
            outcome = inner["outcome"]
        elif promptfoo_required:
            outcome = "AWAITING_PROMPTFOO" if awaiting_promptfoo else "FAILED"
        else:
            outcome = "PASSED" if candidate_gate_passed else "FAILED"
        lanes_raw = packet.get("post_merge_swarm_lanes", [])
        lanes = _string_list(
            lanes_raw, "verification_post_merge_swarm_lanes", max_items=50
        )
        return {
            "schema_version": schema,
            "target_kind": "repository_candidate",
            "target_ref": proposal_branch,
            "proposal_branch": proposal_branch,
            "outcome": outcome,
            "accepted": outcome in ACCEPTED_OUTCOMES,
            "evidence_ref": inner["evidence_ref"],
            "details": {
                "candidate_verification": inner["details"],
                "candidate_verification_outcome": inner["outcome"],
                "promptfoo_required": promptfoo_required,
                "awaiting_promptfoo": awaiting_promptfoo,
                "candidate_gate_passed": candidate_gate_passed,
                "promptfoo_request_present": isinstance(
                    packet.get("promptfoo_request"), Mapping
                ),
                "post_merge_swarm_lanes": lanes,
            },
            "limitations": list(inner["limitations"])
            + (
                ["promptfoo evaluation is required before the candidate gate "
                 "can pass"]
                if promptfoo_required
                else []
            ),
            "source_execution_authority": "none",
            "caller_supplied_packet_not_authenticated": True,
        }
    if schema == "athena.task-verification-evidence.v1":
        if packet.get("status") != "AVAILABLE":
            raise ValueError("verification_evidence_unavailable")
        if packet.get("execution_authority") != "none":
            raise ValueError("verification_evidence_authority_invalid")
        for flag in (
            "evidence_authenticity_verified",
            "production_outcome_verified",
            "actions_performed",
            "persistence_performed",
        ):
            _require_false(packet, flag, "verification_evidence_contract_invalid")
        task_key = _text(packet.get("task_key"), "verification_task_key", max_length=64)
        if TASK_KEY_PATTERN.fullmatch(task_key) is None:
            raise ValueError("verification_task_key_invalid")
        review = packet.get("review")
        if not isinstance(review, Mapping):
            raise ValueError("verification_evidence_contract_invalid")
        if (
            review.get("schema_version") != REVIEW_SCHEMA_VERSION
            or review.get("review_state") not in REVIEW_STATES
            or review.get("claims_verified") is not False
            or review.get("execution_authority") != "none"
        ):
            raise ValueError("verification_evidence_contract_invalid")
        verification = packet.get("verification")
        if not isinstance(verification, Mapping):
            raise ValueError("verification_evidence_contract_invalid")
        evidence_ref = _text(
            verification.get("evidence_ref"),
            "verification_evidence_ref",
            max_length=256,
        )
        if CODER_EVIDENCE_REF_PATTERN.fullmatch(evidence_ref) is None:
            raise ValueError("verification_evidence_contract_invalid")
        result_is_fresh = verification.get("result_is_fresh")
        commands_present = verification.get("verification_commands_present")
        substantive_present = verification.get("substantive_validation_present")
        if not isinstance(result_is_fresh, bool):
            raise ValueError("verification_evidence_contract_invalid")
        if not isinstance(commands_present, bool) or not isinstance(
            substantive_present, bool
        ):
            raise ValueError("verification_evidence_contract_invalid")
        verdict = verification.get("verdict")
        job_status = verification.get("job_status")
        if not isinstance(verdict, str) or not isinstance(job_status, str):
            raise ValueError("verification_evidence_contract_invalid")
        check_count = verification.get("check_count")
        passed_count = verification.get("passed_check_count")
        failed_names = verification.get("failed_check_names")
        if (
            isinstance(check_count, bool)
            or not isinstance(check_count, int)
            or not 0 <= check_count <= 200
            or isinstance(passed_count, bool)
            or not isinstance(passed_count, int)
            or not 0 <= passed_count <= check_count
            or isinstance(failed_names, (str, bytes))
            or not isinstance(failed_names, Sequence)
            or any(not isinstance(name, str) or not name.strip() for name in failed_names)
        ):
            raise ValueError("verification_evidence_contract_invalid")

        hard_failed = (
            review["review_state"] == "HOLD"
            or job_status != "COMPLETED"
            or verdict not in {"PASS", "PASS_WITH_WARNINGS"}
            or result_is_fresh is not True
            or check_count <= 0
            or passed_count != check_count
            or bool(failed_names)
        )
        if hard_failed:
            outcome = "FAILED_OR_HELD"
        elif not commands_present or not substantive_present:
            outcome = "INSUFFICIENT"
        else:
            outcome = "PASSED_WITH_LIMITATIONS"
        return {
            "schema_version": schema,
            "target_kind": "completion_task",
            "target_ref": task_key,
            "task_key": task_key,
            "outcome": outcome,
            "accepted": outcome in ACCEPTED_OUTCOMES,
            "evidence_ref": evidence_ref,
            "details": {
                "item_id": packet.get("item_id"),
                "job_id": verification.get("job_id"),
                "job_status": job_status,
                "verdict": verdict,
                "result_is_fresh": result_is_fresh,
                "result_age_seconds": verification.get("result_age_seconds"),
                "check_count": check_count,
                "passed_check_count": passed_count,
                "failed_check_names": list(failed_names)[:50],
                "verification_commands_present": commands_present,
                "substantive_validation_present": substantive_present,
                "review_state": review["review_state"],
                "issue_codes": list(review.get("issue_codes", []))[:20],
            },
            "limitations": [
                "the local Coder job record has no cryptographic signer; "
                "record authenticity is not independently verified",
                "ATHENA has not independently rerun the stored verification "
                "report",
                "passing code checks do not establish production behaviour or "
                "commercial outcome",
            ],
            "source_execution_authority": "none",
            "caller_supplied_packet_not_authenticated": True,
        }
    raise ValueError("unsupported_verification_evidence_schema")


def _existing_verification_plan(
    *,
    request_id: str,
    allowed_paths: Sequence[str],
    required_tests: Sequence[str],
    ai_behavior_change: bool,
) -> tuple[dict[str, Any] | None, str | None]:
    if "planner" not in _VERIFICATION_PLANNER_CACHE:
        try:
            from empire_os.execution_plane_verification import (
                plan_candidate_verification,
            )
        except (ImportError, OSError) as exc:
            _VERIFICATION_PLANNER_CACHE["planner"] = None
            _VERIFICATION_PLANNER_CACHE["error"] = (
                f"{type(exc).__name__}:{getattr(exc, 'name', None) or 'import_failed'}"
            )
        else:
            _VERIFICATION_PLANNER_CACHE["planner"] = plan_candidate_verification
            _VERIFICATION_PLANNER_CACHE["error"] = None
    planner = _VERIFICATION_PLANNER_CACHE["planner"]
    if planner is None:
        return None, _VERIFICATION_PLANNER_CACHE["error"]
    try:
        plan = planner(
            request_id=request_id,
            allowed_paths=tuple(allowed_paths),
            required_tests=tuple(required_tests),
            ai_behavior_change=ai_behavior_change,
        )
        data = plan.as_dict()
    except Exception as exc:
        raise ValueError("existing_verification_planner_failed") from exc
    for key, value in list(data.items()):
        if isinstance(value, tuple):
            data[key] = list(value)
    if (
        data.get("execution_authority") != "none"
        or data.get("production_promotion_allowed") is not False
        or data.get("independent_verification_required") is not True
    ):
        raise ValueError("existing_verification_planner_contract_invalid")
    return data, None


def _selected_verification_targets(
    plan: Mapping[str, Any],
) -> list[dict[str, Any]]:
    selected = plan.get("selected_plan")
    if not isinstance(selected, Mapping):
        return []
    steps = selected.get("steps", [])
    if isinstance(steps, (str, bytes)) or not isinstance(steps, Sequence):
        raise ValueError("plan_selected_steps_invalid")
    targets: list[dict[str, Any]] = []
    seen: set[str] = set()
    for step in steps:
        if not isinstance(step, Mapping):
            raise ValueError("plan_step_must_be_an_object")
        target = step.get("verification_target")
        if target is None:
            continue
        if not isinstance(target, Mapping):
            raise ValueError("plan_verification_target_invalid")
        kind = target.get("kind")
        step_id = step.get("step_id")
        if kind == "repository_candidate":
            proposal_branch = target.get("proposal_branch")
            if (
                not isinstance(proposal_branch, str)
                or not proposal_branch.strip()
                or len(proposal_branch) > 200
            ):
                raise ValueError("plan_verification_target_invalid")
            allowed_paths = _string_list(
                target.get("allowed_paths", []),
                "plan_verification_allowed_paths",
                max_items=50,
            )
            required_tests = _string_list(
                target.get("required_tests", []),
                "plan_verification_required_tests",
                max_items=50,
            )
            ai_behavior_change = target.get("ai_behavior_change", False)
            if not isinstance(ai_behavior_change, bool):
                raise ValueError("plan_verification_target_invalid")
            if not allowed_paths or not required_tests:
                raise ValueError("plan_verification_target_invalid")
            agentos_work_id = target.get("agentos_work_id")
            base_branch = target.get("base_branch")
            if agentos_work_id is not None or base_branch is not None:
                if (
                    not isinstance(agentos_work_id, str)
                    or not agentos_work_id.strip()
                    or len(agentos_work_id) > 128
                    or any(
                        not (char.isalnum() or char in "_-")
                        for char in agentos_work_id
                    )
                    or not isinstance(base_branch, str)
                    or not base_branch.strip()
                    or len(base_branch) > 200
                    or base_branch.startswith("/")
                    or base_branch.endswith("/")
                    or ".." in base_branch
                    or any(char.isspace() for char in base_branch)
                ):
                    raise ValueError("plan_agentos_evidence_binding_invalid")
            key = f"repository_candidate:{proposal_branch.strip()}"
            if key in seen:
                continue
            seen.add(key)
            row = {
                "target_key": key,
                "target_kind": "repository_candidate",
                "step_id": step_id,
                "proposal_branch": proposal_branch.strip(),
                "allowed_paths": allowed_paths,
                "required_tests": required_tests,
                "ai_behavior_change": ai_behavior_change,
            }
            if agentos_work_id is not None:
                row["agentos_work_id"] = agentos_work_id.strip()
                row["base_branch"] = base_branch.strip()
            targets.append(row)
        elif kind == "completion_task":
            task_key = target.get("task_key")
            if not isinstance(task_key, str) or TASK_KEY_PATTERN.fullmatch(task_key) is None:
                raise ValueError("plan_verification_target_invalid")
            key = f"completion_task:{task_key}"
            if key in seen:
                continue
            seen.add(key)
            targets.append(
                {
                    "target_key": key,
                    "target_kind": "completion_task",
                    "step_id": step_id,
                    "task_key": task_key,
                }
            )
        else:
            raise ValueError("plan_verification_target_invalid")
    return targets


def _verification_request(
    target: Mapping[str, Any], *, plan_digest: str
) -> dict[str, Any]:
    common = {
        "target_key": target["target_key"],
        "target_kind": target["target_kind"],
        "step_id": target.get("step_id"),
        "queued": False,
        "execution_authority": "none",
    }
    if target["target_kind"] == "repository_candidate":
        existing_plan, unavailable_reason = _existing_verification_plan(
            request_id=f"plan-verification:{plan_digest[:16]}:{target.get('step_id')}",
            allowed_paths=target["allowed_paths"],
            required_tests=target["required_tests"],
            ai_behavior_change=target["ai_behavior_change"],
        )
        return {
            **common,
            "status": "AWAITING_EVIDENCE",
            "handoff_owner": (
                "empire_os.execution_plane_verification.plan_candidate_verification "
                "-> candidate_verification.verify_candidate_branch"
            ),
            "required_evidence_schemas": [
                "empire.candidate-verification.v1",
                "empire.execution-plane-candidate-gate.v1",
            ],
            "proposal_branch": target["proposal_branch"],
            "allowed_paths": list(target["allowed_paths"]),
            "required_tests": list(target["required_tests"]),
            "ai_behavior_change": target["ai_behavior_change"],
            "existing_verification_plan_owner": "plan_candidate_verification",
            "existing_verification_plan_available": existing_plan is not None,
            "existing_verification_plan": existing_plan,
            "existing_verification_plan_unavailable_reason": unavailable_reason,
            **(
                {
                    "agentos_work_id": target["agentos_work_id"],
                    "base_branch": target["base_branch"],
                    "candidate_readback_source": (
                        "AgentOS.DepartmentWorkQueue.read_completed_work"
                    ),
                    "candidate_readback_is_independent_verification": False,
                    "candidate_readback_is_authenticated": False,
                }
                if target.get("agentos_work_id")
                else {}
            ),
        }
    return {
        **common,
        "status": "AWAITING_EVIDENCE",
        "handoff_owner": (
            "empire_os.agi_control_plane.review_task_verification_evidence "
            "from the existing completion monitor snapshot"
        ),
        "required_evidence_schemas": ["athena.task-verification-evidence.v1"],
        "required_task_key": target["task_key"],
        "required_evidence_contract": (
            "terminal Coder VERIFY job linked to the task within the existing "
            "freshness window"
        ),
    }


def _evidence_matches_target(
    target: Mapping[str, Any], evidence: Mapping[str, Any]
) -> bool:
    if target["target_kind"] != evidence["target_kind"]:
        return False
    if target["target_kind"] == "repository_candidate":
        return target["proposal_branch"] == evidence["proposal_branch"]
    return target["task_key"] == evidence["task_key"]


def collect_owner_verification_evidence(
    plan: Mapping[str, Any],
    *,
    completion_snapshot: Mapping[str, Any] | None = None,
    evaluated_at: str | None = None,
    tenant_id: str | None = None,
) -> dict[str, Any]:
    """Collect verification evidence from existing owners, read-only.

    Completion-task targets are collected through the existing
    ``review_task_verification_evidence`` owner from the canonical completion
    monitor snapshot. Repository candidate targets may receive a separate,
    unauthenticated readback from AgentOS DepartmentWorkQueue. That readback
    is surfaced for inspection only; it is not independent verification and
    cannot satisfy a candidate target. Nothing collected is authenticated.
    """
    validated = _validate_plan(plan)
    timestamp = _timestamp(evaluated_at)
    targets = _selected_verification_targets(plan)
    packets: list[dict[str, Any]] = []
    candidate_readbacks: list[dict[str, Any]] = []
    target_rows: list[dict[str, Any]] = []
    for target in targets:
        if target["target_kind"] == "repository_candidate":
            row: dict[str, Any] = {
                "target_key": target["target_key"],
                "target_kind": target["target_kind"],
                "step_id": target.get("step_id"),
                "proposal_branch": target["proposal_branch"],
                "collection_status": "NOT_AVAILABLE_REQUIRES_EXECUTION_OWNER",
                "reason": "repository_candidate_verification_requires_execution_owner_run",
                "source_owner": None,
                "evidence_ref": None,
                "owner_record_authenticated": False,
                "execution_authority": "none",
            }
            work_id = target.get("agentos_work_id")
            if work_id and not (isinstance(tenant_id, str) and tenant_id.strip()):
                row["reason"] = "trusted_tenant_context_unavailable"
            elif work_id:
                try:
                    readback = read_agentos_completed_work_evidence(
                        Path(__file__).resolve().parents[1],
                        work_id=work_id,
                        expected_tenant_id=tenant_id.strip(),
                        expected_proposal_branch=target["proposal_branch"],
                        expected_base_branch=target["base_branch"],
                        expected_allowed_paths=target["allowed_paths"],
                        expected_required_tests=target["required_tests"],
                    )
                except AgentOSWorkEvidenceError as exc:
                    row["reason"] = str(exc) or "agentos_candidate_readback_unavailable"
                    row["source_owner"] = "AgentOS.DepartmentWorkQueue"
                else:
                    candidate = readback.get("candidate")
                    trust = readback.get("trust")
                    if (
                        not isinstance(candidate, Mapping)
                        or not isinstance(trust, Mapping)
                        or readback.get("schema_version")
                        != "empire.athena.agentos_candidate_evidence.v1"
                        or readback.get("status")
                        != "UNAUTHENTICATED_CANDIDATE_READBACK"
                        or readback.get("source_owner")
                        != "AgentOS.DepartmentWorkQueue"
                        or readback.get("tenant_id") != tenant_id.strip()
                        or readback.get("execution_authority") != "none"
                        or candidate.get("proposal_branch")
                        != target["proposal_branch"]
                        or candidate.get("base_branch") != target["base_branch"]
                        or candidate.get("allowed_paths") != target["allowed_paths"]
                        or candidate.get("required_tests") != target["required_tests"]
                        or candidate.get("candidate_gate_reported_passed") is not True
                        or trust.get("candidate_gate_authenticity_verified") is not False
                        or trust.get("worker_identity_verified") is not False
                        or trust.get("warden_authorization_verified") is not False
                        or trust.get("founder_release_verified") is not False
                        or trust.get("production_promotion_allowed") is not False
                        or trust.get("learning_acceptance_allowed") is not False
                    ):
                        row["reason"] = "agentos_candidate_readback_contract_invalid"
                        row["source_owner"] = "AgentOS.DepartmentWorkQueue"
                        target_rows.append(row)
                        continue
                    candidate_readbacks.append(dict(readback))
                    row.update({
                        "collection_status": "READ_BACK_UNAUTHENTICATED",
                        "reason": "candidate_gate_readback_is_not_independent_or_authenticated",
                        "source_owner": "AgentOS.DepartmentWorkQueue",
                        "evidence_ref": f"agentos_work:{work_id}",
                        "candidate_gate_reported_passed": True,
                        "candidate_gate_authenticity_verified": False,
                    })
            target_rows.append(row)
            continue
        task_key = target["task_key"]
        row: dict[str, Any] = {
            "target_key": target["target_key"],
            "target_kind": target["target_kind"],
            "step_id": target.get("step_id"),
            "task_key": task_key,
            "collection_status": "UNAVAILABLE",
            "reason": None,
            "source_owner": (
                "empire_os.agi_control_plane."
                "review_task_verification_evidence"
            ),
            "evidence_ref": None,
            "owner_record_authenticated": False,
            "execution_authority": "none",
        }
        if not isinstance(completion_snapshot, Mapping):
            row["reason"] = "completion_monitor_snapshot_unavailable"
            target_rows.append(row)
            continue
        try:
            packet = review_task_verification_evidence(
                completion_snapshot,
                task_key=task_key,
                evaluated_at=timestamp,
            )
        except ValueError as exc:
            row["reason"] = (
                str(exc) or "task_verification_evidence_unavailable"
            )
            target_rows.append(row)
            continue
        except (KeyError, TypeError):
            row["reason"] = (
                "task_verification_evidence_owner_contract_invalid"
            )
            target_rows.append(row)
            continue
        if (
            not isinstance(packet, Mapping)
            or packet.get("schema_version")
            != "athena.task-verification-evidence.v1"
            or packet.get("status") != "AVAILABLE"
            or packet.get("task_key") != task_key
            or packet.get("execution_authority") != "none"
            or packet.get("evidence_authenticity_verified") is not False
            or not isinstance(packet.get("review"), Mapping)
            or not isinstance(packet.get("verification"), Mapping)
        ):
            row["reason"] = (
                "task_verification_evidence_owner_contract_invalid"
            )
            target_rows.append(row)
            continue
        packets.append(dict(packet))
        row.update({
            "collection_status": "COLLECTED",
            "evidence_ref": packet["verification"].get("evidence_ref"),
            "task_verification_review_state": (
                packet["review"].get("review_state")
            ),
        })
        target_rows.append(row)
    collected_count = sum(
        row["collection_status"] == "COLLECTED" for row in target_rows
    )
    readback_count = sum(
        row["collection_status"] == "READ_BACK_UNAUTHENTICATED"
        for row in target_rows
    )
    return {
        "schema_version": COLLECTION_SCHEMA_VERSION,
        "collected_at": timestamp,
        "task_id": validated["task_id"],
        "plan_ref": validated["plan_ref"],
        "plan_digest": validated["plan_digest"],
        "targets": target_rows,
        "packets": packets,
        "candidate_readbacks": candidate_readbacks,
        "target_count": len(target_rows),
        "collected_count": collected_count,
        "readback_count": readback_count,
        "unavailable_count": len(target_rows) - collected_count - readback_count,
        "source_owners": [
            "empire_os.agi_control_plane."
            "review_task_verification_evidence",
        ] + (
            ["AgentOS.DepartmentWorkQueue"]
            if any(
                row.get("source_owner") == "AgentOS.DepartmentWorkQueue"
                for row in target_rows
            )
            else []
        ),
        "evidence_authenticity_verified": False,
        "claims_verified": False,
        "actions_performed": False,
        "persistence_performed": False,
        "execution_authority": "none",
    }


def evaluate_plan_decision(
    plan: Mapping[str, Any],
    *,
    verification_evidence: Sequence[Mapping[str, Any]] = (),
    verification_evidence_source: str = "caller_supplied",
    owner_verification_evidence: Mapping[str, Any] | None = None,
    minimum_confidence: float = 0.65,
    evaluated_at: str | None = None,
) -> dict[str, Any]:
    """Evaluate a deliberative plan through metacognitive review and
    independent-verification evidence acceptance.

    The result is always approval-gated: no state grants execution authority or
    sets ``execution_ready``. Verification packets are validated against
    existing verification-owner schemas and must bind to a verification target
    declared by the selected plan. ``verification_evidence_source=owners``
    accepts only a collection produced by
    ``collect_owner_verification_evidence`` for this exact plan.
    """
    if verification_evidence_source not in VERIFICATION_EVIDENCE_SOURCES:
        raise ValueError("unsupported_verification_evidence_source")
    if isinstance(verification_evidence, (str, bytes, Mapping)) or not isinstance(
        verification_evidence, Sequence
    ):
        raise ValueError("verification_evidence_must_be_a_sequence")
    if len(verification_evidence) > MAX_VERIFICATION_EVIDENCE:
        raise ValueError("verification_evidence_limit_exceeded")

    review_packet = review_deliberative_plan(
        plan,
        minimum_confidence=minimum_confidence,
        evaluated_at=evaluated_at,
    )
    validated = _validate_plan(plan)
    review = review_packet["review"]

    owner_collection_summary: dict[str, Any] | None = None
    if verification_evidence_source == "owners":
        if verification_evidence:
            raise ValueError("ambiguous_verification_evidence_sources")
        if not isinstance(owner_verification_evidence, Mapping):
            raise ValueError(
                "owner_verification_evidence_collection_required"
            )
        collection = owner_verification_evidence
        if (
            collection.get("schema_version") != COLLECTION_SCHEMA_VERSION
            or collection.get("execution_authority") != "none"
            or collection.get("evidence_authenticity_verified") is not False
            or collection.get("actions_performed") is not False
            or collection.get("persistence_performed") is not False
        ):
            raise ValueError(
                "owner_verification_evidence_collection_invalid"
            )
        if (
            collection.get("plan_ref") != validated["plan_ref"]
            or collection.get("plan_digest") != validated["plan_digest"]
        ):
            raise ValueError(
                "owner_verification_evidence_collection_plan_mismatch"
            )
        collection_packets = collection.get("packets")
        collection_targets = collection.get("targets")
        if (
            isinstance(collection_packets, (str, bytes, Mapping))
            or not isinstance(collection_packets, Sequence)
            or len(collection_packets) > MAX_VERIFICATION_EVIDENCE
            or any(
                not isinstance(packet, Mapping)
                for packet in collection_packets
            )
            or isinstance(collection_targets, (str, bytes, Mapping))
            or not isinstance(collection_targets, Sequence)
            or len(collection_targets) > MAX_VERIFICATION_EVIDENCE
            or any(
                not isinstance(row, Mapping)
                for row in collection_targets
            )
        ):
            raise ValueError(
                "owner_verification_evidence_collection_invalid"
            )
        evidence_input = list(collection_packets)
        summary_fields = (
            "target_key",
            "target_kind",
            "step_id",
            "task_key",
            "proposal_branch",
            "agentos_work_id",
            "base_branch",
            "collection_status",
            "reason",
            "source_owner",
            "evidence_ref",
            "task_verification_review_state",
            "candidate_gate_reported_passed",
            "candidate_gate_authenticity_verified",
            "owner_record_authenticated",
            "execution_authority",
        )
        owner_collection_summary = {
            "schema_version": collection["schema_version"],
            "collected_at": collection.get("collected_at"),
            "target_count": collection.get("target_count"),
            "collected_count": collection.get("collected_count"),
            "unavailable_count": collection.get("unavailable_count"),
            "readback_count": collection.get("readback_count", 0),
            "targets": [
                {
                    key: row[key]
                    for key in summary_fields
                    if key in row
                }
                for row in collection_targets
            ],
            "source_owners": [
                str(owner)
                for owner in (collection.get("source_owners") or [])
                if isinstance(owner, str) and owner.strip()
            ],
            "evidence_authenticity_verified": False,
            "execution_authority": "none",
        }
    else:
        if owner_verification_evidence is not None:
            raise ValueError("ambiguous_verification_evidence_sources")
        evidence_input = list(verification_evidence)

    targets = _selected_verification_targets(plan)
    normalised_evidence = [
        _normalise_verification_evidence(packet) for packet in evidence_input
    ]
    for evidence in normalised_evidence:
        evidence["evidence_source"] = verification_evidence_source
        evidence["collected_by_existing_owner"] = (
            verification_evidence_source == "owners"
        )
        if verification_evidence_source == "owners":
            evidence["caller_supplied_packet_not_authenticated"] = False
            evidence["owner_record_authenticated"] = False
    if normalised_evidence and not targets:
        raise ValueError("verification_evidence_not_bound_to_selected_plan")
    matched: dict[str, list[dict[str, Any]]] = {}
    for evidence in normalised_evidence:
        matches = [
            target["target_key"]
            for target in targets
            if _evidence_matches_target(target, evidence)
        ]
        if not matches:
            raise ValueError("verification_evidence_not_bound_to_selected_plan")
        matched.setdefault(matches[0], []).append(evidence)
    for key, packets in matched.items():
        if len(packets) > 1:
            raise ValueError("ambiguous_verification_evidence_for_target")

    target_rows: list[dict[str, Any]] = []
    verification_requests: list[dict[str, Any]] = []
    blockers: list[str] = []
    failed_target_keys: list[str] = []
    awaiting_target_keys: list[str] = []

    for target in targets:
        packets = matched.get(target["target_key"], [])
        if not packets:
            request = _verification_request(
                target, plan_digest=validated["plan_digest"]
            )
            verification_requests.append(request)
            awaiting_target_keys.append(target["target_key"])
            target_rows.append(
                {
                    "target_key": target["target_key"],
                    "target_kind": target["target_kind"],
                    "step_id": target.get("step_id"),
                    "status": "AWAITING_EVIDENCE",
                    "verification_request": request,
                    "evidence": None,
                }
            )
            continue
        evidence = packets[0]
        outcome = evidence["outcome"]
        if outcome in ACCEPTED_OUTCOMES:
            target_rows.append(
                {
                    "target_key": target["target_key"],
                    "target_kind": target["target_kind"],
                    "step_id": target.get("step_id"),
                    "status": "SATISFIED",
                    "verification_request": None,
                    "evidence": evidence,
                }
            )
        elif outcome in AWAITING_OUTCOMES:
            request = _verification_request(
                target, plan_digest=validated["plan_digest"]
            )
            verification_requests.append(
                {
                    **request,
                    "status": "AWAITING_PROMPTFOO",
                    "required_next_gate": (
                        "complete the existing promptfoo evaluation owner and "
                        "re-issue the candidate gate evidence"
                    ),
                }
            )
            awaiting_target_keys.append(target["target_key"])
            target_rows.append(
                {
                    "target_key": target["target_key"],
                    "target_kind": target["target_kind"],
                    "step_id": target.get("step_id"),
                    "status": "AWAITING_PROMPTFOO",
                    "verification_request": request,
                    "evidence": evidence,
                }
            )
        else:
            failed_target_keys.append(target["target_key"])
            target_rows.append(
                {
                    "target_key": target["target_key"],
                    "target_kind": target["target_kind"],
                    "step_id": target.get("step_id"),
                    "status": "FAILED",
                    "verification_request": None,
                    "evidence": evidence,
                }
            )

    if not targets:
        verification_status = "NO_BOUND_TARGET"
    elif failed_target_keys:
        verification_status = "FAILED"
    elif any(row["status"] == "AWAITING_PROMPTFOO" for row in target_rows):
        verification_status = "AWAITING_PROMPTFOO"
    elif awaiting_target_keys:
        verification_status = "AWAITING_EVIDENCE"
    else:
        verification_status = "EVIDENCE_RECORDED"

    independent_verification = {
        "status": verification_status,
        "targets": target_rows,
        "verification_requests": verification_requests,
        "evidence_packet_count": len(normalised_evidence),
        "verification_evidence_source": verification_evidence_source,
        "owner_collection": owner_collection_summary,
        "verification_evidence_authenticity_verified": False,
        "claims_verified": False,
        "trust_boundary": (
            "Verification packets are accepted only when they match existing "
            "verification-owner schemas and bind to a verification target in "
            "the selected plan. Packet authenticity is not cryptographically "
            "proven here."
        ),
        "execution_authority": "none",
        "production_promotion_allowed": False,
    }

    correction_actions: list[str] = []
    if review["review_state"] == "HOLD":
        decision_state = "RETURN_FOR_CORRECTION"
        blockers.extend(
            f"metacognitive_review:{issue}" for issue in review.get("issue_codes", [])
        )
        blockers.extend(validated["blockers"])
        blockers.extend(
            f"missing_plan_criterion:{criterion}"
            for criterion in review_packet["missing_criteria"]
        )
        correction_actions.extend(review_packet["correction_actions"])
    elif failed_target_keys:
        decision_state = "RETURN_FOR_CORRECTION"
        blockers.extend(
            f"independent_verification_failed:{key}" for key in failed_target_keys
        )
        correction_actions.extend(review_packet["correction_actions"])
        correction_actions.extend(
            [
                "correct_failed_independent_verification_checks",
                "rerun_existing_verification_owner_after_correction",
            ]
        )
    elif not targets:
        decision_state = "AWAITING_INDEPENDENT_VERIFICATION"
        blockers.append("no_bound_independent_verification_target")
        correction_actions.append(
            "bind_selected_plan_to_existing_independent_verification_owner"
        )
        correction_actions.extend(review_packet["correction_actions"])
    elif awaiting_target_keys:
        decision_state = "AWAITING_INDEPENDENT_VERIFICATION"
        for key in awaiting_target_keys:
            row = next(
                item for item in target_rows if item["target_key"] == key
            )
            if row["status"] == "AWAITING_PROMPTFOO":
                blockers.append(f"promptfoo_verification_awaiting:{key}")
            else:
                blockers.append(f"verification_evidence_required:{key}")
        correction_actions.append(
            "obtain_verification_evidence_from_existing_verification_owner"
        )
    else:
        decision_state = "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"

    blockers = list(dict.fromkeys(blockers))[:MAX_ACTIONS]
    correction_actions = list(dict.fromkeys(correction_actions))[:MAX_ACTIONS]

    return {
        "schema_version": DECISION_SCHEMA_VERSION,
        "evaluated_at": review_packet["evaluated_at"],
        "generated_at": plan.get("generated_at"),
        "task_id": validated["task_id"],
        "plan_ref": validated["plan_ref"],
        "plan_digest": validated["plan_digest"],
        "plan_state": validated["plan_state"],
        "selected_option_id": validated["selected_option_id"],
        "decision_state": decision_state,
        "metacognitive_review": review,
        "plan_review": {
            "schema_version": review_packet["schema_version"],
            "required_criteria": review_packet["required_criteria"],
            "addressed_criteria": review_packet["addressed_criteria"],
            "missing_criteria": review_packet["missing_criteria"],
            "evaluation_dimensions": review_packet["evaluation_dimensions"],
            "known_unknowns": review_packet["known_unknowns"],
            "claims": review_packet["claims"],
        },
        "independent_verification": independent_verification,
        "verification_evidence_source": verification_evidence_source,
        "owner_verification_evidence_collection": (
            owner_collection_summary
        ),
        "verification_target_count": len(targets),
        "blockers": blockers,
        "unknowns": review_packet["known_unknowns"],
        "correction_actions": correction_actions,
        "approval_gate": {
            "required": True,
            "state": "REQUIRED_NOT_GRANTED",
            "execution_ready": False,
            "authority_owners": [
                "WARDEN/Governor/Control Fabric",
                "Founder or accountable owner",
            ],
            "note": (
                "A passing metacognitive review and accepted independent "
                "verification evidence never grant execution approval, merge, "
                "deployment or production promotion."
            ),
        },
        "outcome_learning": {
            "status": "NOT_PERFORMED",
            "requires_existing_verified_outcome_owner": True,
            "durable_memory_write": False,
            "note": (
                "Outcome observation and verified durable learning are not "
                "performed by this preview."
            ),
        },
        "requires_human_approval": review_packet["requires_human_approval"],
        "claims_verified": False,
        "evidence_authenticity_verified": False,
        "verification_evidence_authenticity_verified": False,
        "specialist_availability_authenticated": False,
        "execution_ready": False,
        "execution_authority": "none",
        "execution_performed": False,
        "tasks_scheduled": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "model_inference_performed": False,
        "private_chain_of_thought_persisted": False,
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
        "production_promotion_allowed": False,
    }
