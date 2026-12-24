"""Astra Executive v1: business-wide goal/state/plan/delegate loop.

This module composes existing EmpireOS truth surfaces. It does not replace
specialist agents and it performs no external side effects.

Executive cycle:
WORLD STATE -> GOALS -> PRIORITY -> PLAN -> DELEGATE -> REVIEW CONTRACT

All facts remain evidence-typed. Unknown remains unknown. A plan is not an
execution, a forecast is not an actual, and a commercial recommendation does
not create commercial authority.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping, Sequence

from empire_os.agi_memory import build_memory_query
from empire_os.astra_canonical_company_binding import resolve_company_bindings
from empire_os.executive_commercial_observer import observe_executive_commercial_roles
from empire_os.astra_validated_workstream_ranking import rank_validated_workstreams
from empire_os.control_fabric import default_registry
from empire_os.departments import (
    default_departments,
    department_role_component_contracts,
    departments_for_component,
)


PREDICTIVE_STATUS = Path("runtime/predictive_cloud/status_latest.json")
EVIDENCE_ROUTES = Path(
    "runtime/opportunity_factory/evidence_routes_latest.json"
)
NEXT_BEST_ACTION = Path(
    "runtime/next_best_action/next_best_action_latest.json"
)
REVENUE_PULSE = Path("runtime/revenue_pulse/latest.json")
QUANT_REVIEW = Path(
    "runtime/opportunity_factory/quant_review_latest.json"
)
CONTROL_FABRIC = Path("runtime/control_fabric/latest.json")
OUTPUT = Path("runtime/astra/executive_latest.json")

REVENUE_NORTH_STAR = {
    "objective": "maximize_verified_revenue",
    "first_milestone_gbp": 10_000,
    "scale_milestone_gbp": 100_000,
    "enterprise_upside": "uncapped",
    "terminal_target": None,
    "truth_rule": "recognized_revenue_only",
}


def build_ventureforge_profile() -> dict[str, Any]:
    """Return the VentureForge mission profile inside the existing Astra system.

    This is a declarative profile only: it does not register a worker, issue
    credentials, activate messaging, create a new orchestrator or grant authority.
    """
    departments = default_departments()
    department_keys = sorted(department.key for department in departments)
    btmi_key = "business_transformation_managed_intelligence"
    agency_delivery_owner = btmi_key if btmi_key in department_keys else None
    return {
        "schema_version": "empire.ventureforge.profile.v1",
        "agent_id": "empire_ventureforge",
        "display_name": "Empire VentureForge (working name)",
        "agent_type": "autonomous_microbusiness_builder",
        "profile_status": "DEFINED_NOT_ACTIVATED",
        "mission": (
            "Discover, validate, build, monetise, acquire customers for, sell, "
            "operate, optimise and expand microbusinesses using existing Empire "
            "assets, knowledge, products, data and infrastructure."
        ),
        "operating_principles": {
            "one_validated_opportunity_at_a_time": True,
            "shortest_credible_path_to_first_sale": True,
            "existing_platforms_are_reused": True,
            "new_platforms_or_orchestrators_created": False,
            "unknown_remains_unknown": True,
            "verified_revenue_only": True,
        },
        "business_model_capabilities": [
            "digital_product",
            "data_product",
            "micro_saas",
            "commerce",
            "service_business",
        ],
        "agency_model": {
            "key": "ai_powered_agency",
            "position": "one_business_model_within_ventureforge",
            "is_default_business_model": False,
            "is_separate_agent": False,
            "is_separate_platform": False,
            "selection_requires_verified_buyer_demand": True,
            "selection_requires_unit_economics": True,
            "selection_requires_delivery_capacity": True,
            "delivery_owner_department_key": agency_delivery_owner,
        },
        "existing_orchestration": {
            "coordinator": "astra_executive",
            "workforce": "existing_agentos_department_workforce",
            "department_count": len(departments),
            "department_keys": department_keys,
            "new_worker_registered": False,
            "new_orchestrator_created": False,
        },
        "model_strategy": {
            "provider_pinned": False,
            "model_pinned": False,
            "qwen4_future_candidate": True,
            "grok_integration": False,
        },
        "success_conditions": [
            "genuine_buyer_demand_validated",
            "paid_customer_observed",
            "customer_fulfilment_accepted",
            "collected_revenue_verified",
            "delivery_cost_and_contribution_reconciled",
            "repeatable_acquisition_and_delivery_demonstrated",
        ],
        "runtime_readiness": {
            "managed_worker_identity_verified": False,
            "process_identity_verified": False,
            "runtime_message_delivery_verified": False,
            "active": False,
        },
        "external_execution_performed": False,
        "commercial_authority": "none",
        "payment_authority": "none",
        "revenue_recognition_authority": "none",
        "execution_authority": "none",
    }


CAPABILITY_COMPONENT = {
    "conversation_os": "conversation_os",
    "market_gps_and_commercial_outcomes": "revenue_pulse",
    "sensor_mesh": "predictive_cloud_opportunity_loop",
    "commercial_product_catalog": "commercial_product_catalog",
    "buyer_capacity_readiness": "buyer_capacity_readiness",
    "intelligence_fabric": "intelligence_fabric",
    "commercial_product_catalog_and_fulfilment": "fulfilment_readiness",
    "empire_coder": "empire_coder",
    "search_fabric_and_sensor_mesh": "predictive_cloud_opportunity_loop",
    "entity_resolution": "identity_enrichment",
    "search_fabric": "search_fabric",
}


QUANT_FIELD_COMPONENT = {
    "probability_success": "predictive_intelligence",
    "uncertainty": "predictive_intelligence",
    "time_to_revenue_days": "predictive_intelligence",
    "confidence": "predictive_intelligence",
    "conditional_revenue_cents": "commercial_product_catalog",
    "fixed_cost_cents": "commercial_product_catalog",
    "success_cost_cents": "commercial_product_catalog",
    "revenue_low_cents": "commercial_product_catalog",
    "revenue_high_cents": "commercial_product_catalog",
    "success_cost_low_cents": "commercial_product_catalog",
    "success_cost_high_cents": "commercial_product_catalog",
}


NBA_COMPONENT = {
    "enrich_identity": "identity_enrichment",
    "verify_decision_maker": "identity_enrichment",
    "prepare_buyer_review": "buyer_review",
    "conversation_follow_up": "conversation_os",
    "terms_candidate": "commercial_terms",
    "payment_review": "commercial_terms",
    "fulfilment_review": "fulfilment_readiness",
    "research_more": "predictive_cloud_opportunity_loop",
}


@dataclass(frozen=True)
class ExecutiveGoal:
    key: str
    objective: str
    priority: int
    reason: str
    evidence_refs: tuple[str, ...]
    success_condition: str
    status: str = "active"

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class ExecutivePlanStep:
    step_id: str
    goal_key: str
    action: str
    target_component: str
    department_keys: tuple[str, ...]
    authority: str
    auto_dispatch_eligible: bool
    founder_gate_required: bool
    evidence_refs: tuple[str, ...]
    memory_query: Mapping[str, Any]
    intelligence_request: Mapping[str, Any]
    success_condition: str
    rationale: str
    commercial_decision_provenance: Mapping[str, Any] | None = None
    btmi_role_binding: Mapping[str, Any] | None = None

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _clean(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _nonnegative_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return None
    return max(parsed, 0)


def _component_registry() -> dict[str, Any]:
    return {row.name: row for row in default_registry()}


def build_world_state(
    *,
    predictive_status: Mapping[str, Any] | None,
    evidence_routes: Mapping[str, Any] | None,
    next_best_action: Mapping[str, Any] | None,
    revenue_pulse: Mapping[str, Any] | None,
    quant_review: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    status = dict(predictive_status or {})
    routes = dict(evidence_routes or {})
    nba = dict(next_best_action or {})
    pulse = dict(revenue_pulse or {})
    quant = dict(quant_review or {})

    truth = pulse.get("recognized_revenue_truth")
    truth = truth if isinstance(truth, Mapping) else {}

    recognized = _nonnegative_int(truth.get("recognized_revenue_cents"))
    gp = truth.get("realized_gp_cents")
    try:
        realized_gp = int(gp) if gp is not None else None
    except (TypeError, ValueError):
        realized_gp = None

    unavailable = [
        _clean(x)
        for x in (status.get("unavailable_components") or [])
        if _clean(x)
    ]
    stale = [
        _clean(x)
        for x in (status.get("stale_components") or [])
        if _clean(x)
    ]

    # Current derived validation may order existing internal evidence work,
    # never elevate prior lifecycle stages, buyer claims or execution rights.
    specs = _component_registry()
    ranking = rank_validated_workstreams(
        routes,
        capability_components=CAPABILITY_COMPONENT,
        component_authorities={
            key: value.authority for key, value in specs.items()
        },
        department_owners={
            key: departments_for_component(key)
            for key in CAPABILITY_COMPONENT.values()
        },
    )
    route_items = [
        row for row in (routes.get("items") or [])
        if isinstance(row, Mapping)
    ]
    internal_routes = []
    commercial_routes = []
    for item in route_items:
        for route in item.get("routes") or []:
            if not isinstance(route, Mapping):
                continue
            enriched = {
                **dict(route),
                "opportunity_key": item.get("opportunity_key"),
                "opportunity_class": item.get("opportunity_class"),
                "lifecycle": item.get("lifecycle"),
            }
            if route.get("automatic_internal_work") is True:
                internal_routes.append(enriched)
            if route.get("mode") == "commercial_observation":
                commercial_routes.append(enriched)

    actions = [
        row for row in (nba.get("actions") or [])
        if isinstance(row, Mapping)
    ]

    return {
        "schema_version": "empire.astra.world_state.v1",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "recognized_revenue_cents": recognized,
        "realized_gp_cents": realized_gp,
        "revenue_state_known": recognized is not None,
        "revenue_north_star": dict(REVENUE_NORTH_STAR),
        "revenue_blocker": _clean(
            pulse.get("highest_priority_blocker")
        ) or None,
        "pulse_state": _clean(pulse.get("pulse_state")) or None,
        "unavailable_components": unavailable,
        "stale_components": stale,
        "predictive_cloud_available_component_count": (
            status.get("available_component_count")
        ),
        "opportunity_count": int(routes.get("opportunity_count") or 0),
        "opportunity_stage_counts": dict(routes.get("stage_counts") or {}),
        "validated_workstream_ranking": ranking,
        "validated_opportunity_count": ranking["validated_opportunity_count"],
        "automatic_internal_evidence_routes": internal_routes,
        "commercial_observation_routes": commercial_routes,
        "next_best_actions": actions,
        "next_best_action_count": len(actions),
        "founder_gate_count": int(nba.get("founder_gate_count") or 0),
        "waiting_external_count": int(
            nba.get("waiting_external_count") or 0
        ),
        "outreach_authorized": nba.get("outreach_authorized") is True,
        "payment_authorized": nba.get("payment_authorized") is True,
        "quant_decision_packet_available_count": int(
            quant.get("available_decision_packet_count") or 0
        ),
        "quant_decision_packet_unavailable_count": int(
            quant.get("unavailable_decision_packet_count") or 0
        ),
        "quant_missing_field_counts": dict(
            quant.get("missing_field_counts") or {}
        ),
        "quant_review_items": [
            row for row in (quant.get("items") or [])
            if isinstance(row, Mapping)
        ],
        "execution_authority": "none",
    }


def derive_goals(world: Mapping[str, Any]) -> tuple[ExecutiveGoal, ...]:
    goals: list[ExecutiveGoal] = []

    revenue = world.get("recognized_revenue_cents")
    blocker = _clean(world.get("revenue_blocker"))
    goals.append(ExecutiveGoal(
        key="maximize_verified_revenue",
        objective=(
            "Continuously maximize verified revenue using the full Empire "
            "intelligence and commercial stack. Treat GBP 10k monthly as the "
            "first milestone, GBP 100k monthly as the scale milestone, and "
            "enterprise upside as uncapped."
        ),
        priority=100,
        reason=(
            f"recognized_revenue_cents={revenue}; "
            f"current_blocker={blocker or 'none'}; "
            "revenue_north_star_is_non_terminal"
        ),
        evidence_refs=(
            "runtime:revenue_pulse",
            "runtime:predictive_cloud",
            "runtime:opportunity_factory",
            "runtime:buyer_acquisition",
            "runtime:commercial_exchange",
        ),
        success_condition=(
            "verified commercial state advances and recognized revenue grows "
            "without treating forecast, modelled economics or intent as revenue"
        ),
    ))

    unavailable = tuple(world.get("unavailable_components") or ())
    stale = tuple(world.get("stale_components") or ())
    if unavailable or stale:
        refs = tuple(
            f"predictive_cloud:{name}"
            for name in (*unavailable, *stale)
        )
        goals.append(ExecutiveGoal(
            key="restore_operating_truth",
            objective=(
                "Restore fresh canonical business state before relying on "
                "degraded or missing intelligence."
            ),
            priority=99,
            reason=(
                f"unavailable={len(unavailable)} stale={len(stale)}"
            ),
            evidence_refs=refs,
            success_condition=(
                "critical Predictive Cloud components are available and fresh"
            ),
        ))

    if revenue == 0 and blocker:
        goals.append(ExecutiveGoal(
            key="advance_first_verified_revenue",
            objective=(
                "Advance the closest genuine commercial state toward verified "
                "payment, fulfilment and recognized revenue."
            ),
            priority=98,
            reason=f"recognized revenue is zero; blocker={blocker}",
            evidence_refs=("runtime:revenue_pulse",),
            success_condition=(
                "commercial loop advances one observed stage without inferred "
                "buyer intent, payment or revenue"
            ),
        ))

    actions = world.get("next_best_actions") or []
    if actions:
        internal = sum(
            row.get("founder_gate_required") is not True
            and row.get("waiting_external") is not True
            for row in actions
            if isinstance(row, Mapping)
        )
        if internal:
            goals.append(ExecutiveGoal(
                key="progress_observed_buyer_state",
                objective=(
                    "Execute or prepare the highest-value evidence-backed buyer "
                    "state transitions that remain within current authority."
                ),
                priority=94,
                reason=f"{internal} actionable buyer-state recommendations",
                evidence_refs=("runtime:next_best_action",),
                success_condition=(
                    "at least one buyer state gains new observed evidence or "
                    "reaches a governed external/founder gate"
                ),
            ))

    internal_routes = world.get("automatic_internal_evidence_routes") or []
    if internal_routes:
        goals.append(ExecutiveGoal(
            key="complete_opportunity_evidence",
            objective=(
                "Resolve missing Opportunity Factory evidence using existing "
                "Empire capabilities before proposing new systems."
            ),
            priority=90,
            reason=f"{len(internal_routes)} internal evidence routes available",
            evidence_refs=("runtime:opportunity_factory:evidence_routes",),
            success_condition=(
                "opportunity blockers decrease, lifecycle stage advances, "
                "or candidate is explicitly parked"
            ),
        ))

    quant_available = int(
        world.get("quant_decision_packet_available_count") or 0
    )
    if quant_available > 0:
        goals.append(ExecutiveGoal(
            key="evaluate_quantified_opportunities",
            objective=(
                "Use deterministic Quant decision packets to compare "
                "evidence-backed opportunity economics, downside and uncertainty."
            ),
            priority=92,
            reason=f"{quant_available} Quant decision packets are available",
            evidence_refs=("runtime:opportunity_factory:quant_review",),
            success_condition=(
                "Astra records a decision rationale grounded in Quant output "
                "without treating the recommendation as execution authority"
            ),
        ))

    quant_missing = world.get("quant_missing_field_counts") or {}
    if quant_missing:
        goals.append(ExecutiveGoal(
            key="complete_quantitative_evidence",
            objective=(
                "Resolve missing probability, uncertainty, timing or economics "
                "inputs required for deterministic Quant review."
            ),
            priority=89,
            reason=(
                f"{sum(int(v) for v in quant_missing.values())} missing "
                "Quant inputs remain across opportunities"
            ),
            evidence_refs=("runtime:opportunity_factory:quant_review",),
            success_condition=(
                "missing Quant fields decrease or remain explicitly UNKNOWN "
                "after bounded evidence review"
            ),
        ))

    commercial_routes = world.get("commercial_observation_routes") or []
    if commercial_routes:
        goals.append(ExecutiveGoal(
            key="seek_real_commercial_validation",
            objective=(
                "Move qualified opportunities toward genuine commercial "
                "observation where policy and standing authority permit."
            ),
            priority=86,
            reason=(
                f"{len(commercial_routes)} blockers require real commercial "
                "observation rather than more inference"
            ),
            evidence_refs=("runtime:opportunity_factory:evidence_routes",),
            success_condition=(
                "genuine reply, terms, payment or explicit negative outcome is "
                "observed; otherwise state remains unknown"
            ),
        ))

    if world.get("recognized_revenue_cents", 0) and (
        world.get("recognized_revenue_cents") or 0
    ) > 0:
        goals.append(ExecutiveGoal(
            key="learn_from_verified_economics",
            objective=(
                "Compare predictions and decisions with verified outcomes and "
                "feed calibration/Economic Memory."
            ),
            priority=80,
            reason="verified recognized revenue exists",
            evidence_refs=("runtime:revenue_pulse",),
            success_condition=(
                "verified outcome is captured in calibration and Economic Memory"
            ),
        ))

    if not goals:
        goals.append(ExecutiveGoal(
            key="maintain_discovery",
            objective=(
                "Continue bounded opportunity discovery and evidence collection."
            ),
            priority=70,
            reason="no higher-priority evidence-backed objective is active",
            evidence_refs=("runtime:predictive_cloud_status",),
            success_condition=(
                "new evidence is observed or all current opportunities remain "
                "unchanged after bounded review"
            ),
        ))

    goals.sort(key=lambda row: (-row.priority, row.key))
    return tuple(goals)


def _authority_for(component: str) -> str:
    registry = _component_registry()
    spec = registry.get(component)
    return spec.authority if spec is not None else "observe"


def _memory_query(
    *,
    task_id: str,
    component: str,
    task_type: str,
    entity_refs: Sequence[str] = (),
    topic_keys: Sequence[str] = (),
) -> Mapping[str, Any]:
    return build_memory_query(
        task_type=task_type,
        task_id=task_id,
        entity_refs=tuple(entity_refs),
        topic_keys=(component, *tuple(topic_keys)),
        max_items_per_type=12,
    )


def _intelligence_request(
    task_type: str,
    *,
    founder_gate: bool,
) -> dict[str, Any]:
    normalized = str(task_type or "planning").strip().lower()
    if normalized == "quantitative_research":
        task = "quantitative"
        require_reasoning = False
        stakes = "normal"
    elif normalized == "coding":
        task = "coding"
        require_reasoning = True
        stakes = "normal"
    elif normalized in {"commercial_decision", "execution_review"}:
        task = "verification"
        require_reasoning = True
        stakes = "high"
    elif normalized == "research":
        task = "research"
        require_reasoning = False
        stakes = "normal"
    else:
        task = "reasoning"
        require_reasoning = True
        stakes = "normal"

    return {
        "task": task,
        "task_type": normalized,
        "require_reasoning": require_reasoning,
        "stakes": stakes,
        "resolve_via": "intelligence_router",
        "provider_pinned": False,
        "model_pinned": False,
        "future_intelligence_compatible": True,
        "authority_must_not_expand": True,
        "founder_gate": founder_gate,
    }


def _btmi_role_binding(component: str) -> dict[str, Any] | None:
    """Attach only an unambiguous declared BTMI role scope to a plan step.

    This is planning metadata, not agent identity, queue dispatch or authority.
    Shared components with multiple candidate roles remain explicitly ambiguous.
    """
    if "business_transformation_managed_intelligence" not in departments_for_component(component):
        return None
    contracts = department_role_component_contracts()["contracts"]
    candidates = sorted(
        role for role, contract in contracts.items()
        if component in contract["allowed_components"]
    )
    if len(candidates) == 1:
        role = candidates[0]
        contract = contracts[role]
        return {
            "status": "UNIQUE_DECLARED_SCOPE_MATCH",
            "department_key": contract["department_key"],
            "role": role,
            "allowed_components": list(contract["allowed_components"]),
            "operating_mode": "OBSERVE",
            "execution_authority": "none",
            "worker_instance_proven": False,
            "credentials_proven": False,
        }
    return {
        "status": "AMBIGUOUS_ROLE_SCOPE" if candidates else "NO_ROLE_SCOPE_MATCH",
        "department_key": "business_transformation_managed_intelligence",
        "candidate_roles": candidates,
        "role": None,
        "execution_authority": "none",
        "worker_instance_proven": False,
        "credentials_proven": False,
    }


def _step(
    *,
    goal: ExecutiveGoal,
    ordinal: int,
    action: str,
    component: str,
    rationale: str,
    success_condition: str,
    evidence_refs: Sequence[str],
    entity_refs: Sequence[str] = (),
    topic_keys: Sequence[str] = (),
    task_type: str = "planning",
    commercial_decision_provenance: Mapping[str, Any] | None = None,
) -> ExecutivePlanStep:
    authority = _authority_for(component)
    founder_gate = authority == "founder_gate"
    auto = authority in {"observe", "internal_write"} and not founder_gate
    material = "|".join((
        goal.key,
        str(ordinal),
        action,
        component,
        *sorted(str(x) for x in entity_refs),
    ))
    step_id = "exec_step_" + hashlib.sha256(
        material.encode("utf-8")
    ).hexdigest()[:16]
    return ExecutivePlanStep(
        step_id=step_id,
        goal_key=goal.key,
        action=action,
        target_component=component,
        department_keys=departments_for_component(component),
        authority=authority,
        auto_dispatch_eligible=auto,
        founder_gate_required=founder_gate,
        evidence_refs=tuple(dict.fromkeys(
            str(x) for x in evidence_refs if str(x).strip()
        )),
        memory_query=_memory_query(
            task_id=step_id,
            component=component,
            task_type=task_type,
            entity_refs=entity_refs,
            topic_keys=topic_keys,
        ),
        intelligence_request=_intelligence_request(
            task_type,
            founder_gate=founder_gate,
        ),
        success_condition=success_condition,
        rationale=rationale,
        commercial_decision_provenance=commercial_decision_provenance,
        btmi_role_binding=_btmi_role_binding(component),
    )


def _commercial_selection_provenance(world, opportunity_key, recommendation=None):
    """Preserve an originating prediction at delegated selection, never grant authority."""
    if not opportunity_key:
        return None
    recommendation = recommendation or {}
    originating = [row for row in world.get("quant_review_items") or []
                   if row.get("opportunity_key") == opportunity_key]
    if len(originating) > 1:
        raise ValueError("ambiguous Quant prediction for selected work")
    if originating:
        source = originating[0]
        prediction_ref = source.get("prediction_ref")
        if recommendation.get("prediction_ref") is not None and recommendation["prediction_ref"] != prediction_ref:
            raise ValueError("selected work prediction identity mismatch")
        # Typed immutable state; refresh clocks are deliberately excluded.
        material = json.dumps({"opportunity_key": opportunity_key,
                               "decision_packet": source.get("decision_packet")},
                              sort_keys=True, separators=(",", ":"), allow_nan=False)
        source_ref = "quant_review_snapshot:" + hashlib.sha256(material.encode()).hexdigest()
        state_ref = source_ref
    elif recommendation.get("prediction_ref") is not None:
        source = recommendation
        prediction_ref = recommendation["prediction_ref"]
        source_ref = recommendation.get("source_ref")
        state_ref = recommendation.get("state_ref")
        if not source_ref or not state_ref:
            raise ValueError("selected work immutable recommendation/state refs required")
    else:
        return None
    for key in ("tenant_id", "opportunity_id"):
        value = source.get(key)
        if value is not None and (not isinstance(value, str) or not value.strip()):
            raise ValueError("selected work invalid commercial scope")
        if recommendation.get(key) is not None and recommendation[key] != value:
            raise ValueError("selected work commercial scope mismatch")
    return {
        "opportunity_key": opportunity_key,
        "tenant_id": source.get("tenant_id"),
        "opportunity_id": source.get("opportunity_id"),
        "prediction_ref": prediction_ref,
        "state_ref": state_ref,
        "source_ref": source_ref,
        "shadow_only": True,
        "selection_authority_ref": None,
        "execution_authority": "none",
    }


def build_plan(
    world: Mapping[str, Any],
    goals: Sequence[ExecutiveGoal],
    *,
    max_steps: int = 8,
    company_bindings: Mapping[str, Any] | None = None,
) -> tuple[ExecutivePlanStep, ...]:
    if not goals:
        return ()
    primary = goals[0]
    steps: list[ExecutivePlanStep] = []

    truth_goal = next(
        (goal for goal in goals if goal.key == "restore_operating_truth"),
        None,
    )
    if truth_goal is not None:
        steps.append(_step(
            goal=truth_goal,
            ordinal=1,
            action="refresh_predictive_cloud_truth",
            component="ops_sentinel",
            rationale=truth_goal.reason,
            success_condition=truth_goal.success_condition,
            evidence_refs=truth_goal.evidence_refs,
            topic_keys=("freshness", "source_health"),
            task_type="execution_review",
        ))

    # Buyer next-best actions are closer to revenue than generic opportunity
    # research, so include them whenever current authority permits.
    for row in world.get("next_best_actions") or []:
        if not isinstance(row, Mapping):
            continue
        if row.get("waiting_external") is True:
            continue
        action = _clean(row.get("recommended_action"))
        component = NBA_COMPONENT.get(action)
        if not component:
            continue
        component_authority = _authority_for(component)
        if row.get("founder_gate_required") is True:
            component_authority = "founder_gate"
        entity = _clean(row.get("entity_id"))
        evidence = row.get("evidence")
        refs = [
            f"buyer_state:{entity}" if entity else "runtime:next_best_action"
        ]
        if isinstance(evidence, Mapping):
            refs.extend(
                f"nba:{key}={value}"
                for key, value in sorted(evidence.items())
                if value is not None
            )
        step = _step(
            goal=next(
                (
                    goal for goal in goals
                    if goal.key == "progress_observed_buyer_state"
                ),
                primary,
            ),
            ordinal=len(steps) + 1,
            action=action,
            component=component,
            rationale=_clean(row.get("reason"))
            or "evidence-backed next-best action",
            success_condition=(
                "buyer state gains a new observed transition or reaches an "
                "explicit external/founder gate"
            ),
            evidence_refs=refs,
            entity_refs=(entity,) if entity else (),
            topic_keys=(action, "buyer_state"),
            task_type="commercial_decision",
            commercial_decision_provenance=_commercial_selection_provenance(
                world, _clean(row.get("opportunity_key")), row),
        )
        # Exact canonical prospect and first-party company evidence may supply
        # *research context* to an already eligible action; it never changes
        # step identity, authority, selection or queue eligibility.
        scope = (company_bindings or {}).get(entity)
        if (
            action in {"verify_decision_maker", "enrich_identity", "prepare_buyer_review"}
            and step.auto_dispatch_eligible
            and component_authority in {"observe", "internal_write"}
            and row.get("founder_gate_required") is not True
            and isinstance(scope, Mapping)
            and scope.get("execution_authority") == "none"
            and scope.get("canonical_prospect_id") == row.get("prospect_id")
        ):
            step = replace(step, intelligence_request={
                **step.intelligence_request,
                "company_domain": scope["company_domain"],
                "canonical_prospect_id": scope["canonical_prospect_id"],
                "company_identity_source": scope["identity_source"],
                "identity_scope": "research_only",
            })
        if component_authority == "founder_gate":
            step = ExecutivePlanStep(
                **{
                    **step.as_dict(),
                    "authority": "founder_gate",
                    "auto_dispatch_eligible": False,
                    "founder_gate_required": True,
                }
            )
        steps.append(step)
        if len(steps) >= max_steps:
            return tuple(steps)

    # Resolve missing Quant inputs before using economic ranking.
    quant_missing = world.get("quant_missing_field_counts") or {}
    for field_name, count in sorted(
        quant_missing.items(),
        key=lambda item: (-int(item[1]), str(item[0])),
    ):
        component = QUANT_FIELD_COMPONENT.get(str(field_name))
        if not component:
            continue
        steps.append(_step(
            goal=next(
                (
                    goal for goal in goals
                    if goal.key == "complete_quantitative_evidence"
                ),
                primary,
            ),
            ordinal=len(steps) + 1,
            action=f"resolve_quant_input:{field_name}",
            component=component,
            rationale=(
                f"{count} opportunities are missing Quant input "
                f"{field_name}"
            ),
            success_condition=(
                f"{field_name} is populated from typed evidence or remains "
                "explicitly UNKNOWN after bounded review"
            ),
            evidence_refs=(
                "runtime:opportunity_factory:quant_review",
                f"quant_missing:{field_name}",
            ),
            topic_keys=(str(field_name), "quant_decision_packet"),
            task_type="quantitative_research",
        ))
        if len(steps) >= max_steps:
            return tuple(steps)

    # Within the EXISTING evidence-resolution lane only, place currently
    # derived VALIDATE/EXPERIMENT candidate blocker work ahead of generic
    # research. Buyer-state and Quant plan priorities remain untouched.
    # Ranking is advisory and never enables additional authority.
    ranked = (world.get("validated_workstream_ranking") or {})
    priorities = {
        (
            _clean(item.get("target_component")),
            _clean(item.get("blocker")),
            _clean(item.get("opportunity_key")),
            _clean(item.get("action")),
            _clean(item.get("mode")),
            _clean(item.get("capability")),
        ): position
        for position, item in enumerate(ranked.get("route_priorities") or [])
        if isinstance(item, Mapping)
    }
    default_rank = len(priorities)
    original_routes = world.get("automatic_internal_evidence_routes") or []
    ordered_routes = [
        route for _, route in sorted(
            enumerate(original_routes),
            key=lambda pair: (
                priorities.get((
                    CAPABILITY_COMPONENT.get(
                        _clean(pair[1].get("capability"))
                    ),
                    _clean(pair[1].get("blocker")),
                    _clean(pair[1].get("opportunity_key")),
                    _clean(pair[1].get("action")),
                    _clean(pair[1].get("mode")),
                    _clean(pair[1].get("capability")),
                ), default_rank),
                pair[0],
            ) if isinstance(pair[1], Mapping) else (default_rank, pair[0]),
        )
    ]
    seen: set[tuple[str, str, str]] = set()
    for route in ordered_routes:
        if not isinstance(route, Mapping):
            continue
        capability = _clean(route.get("capability"))
        component = CAPABILITY_COMPONENT.get(capability)
        if not component:
            continue
        blocker = _clean(route.get("blocker"))
        opportunity_key = _clean(route.get("opportunity_key"))
        action = _clean(route.get("action"))
        signature = (component, blocker, opportunity_key)
        if signature in seen:
            continue
        seen.add(signature)
        provenance = _commercial_selection_provenance(world, opportunity_key)
        steps.append(_step(
            goal=next(
                (
                    goal for goal in goals
                    if goal.key == "complete_opportunity_evidence"
                ),
                primary,
            ),
            ordinal=len(steps) + 1,
            action=action or "resolve_opportunity_evidence",
            component=component,
            rationale=(
                f"Factory blocker {blocker} is routed to {capability}"
            ),
            success_condition=(
                f"{blocker} is resolved with provenance or remains explicitly "
                "unknown after bounded review"
            ),
            evidence_refs=(
                "runtime:opportunity_factory:evidence_routes",
                f"opportunity:{opportunity_key}",
            ),
            entity_refs=(opportunity_key,) if opportunity_key else (),
            topic_keys=(blocker, capability),
            task_type=(
                "coding" if component == "empire_coder" else "research"
            ),
            commercial_decision_provenance=provenance,
        ))
        if len(steps) >= max_steps:
            return tuple(steps)

    if not steps:
        steps.append(_step(
            goal=primary,
            ordinal=1,
            action="run_bounded_opportunity_cycle",
            component="predictive_cloud_opportunity_loop",
            rationale=primary.reason,
            success_condition=primary.success_condition,
            evidence_refs=primary.evidence_refs,
            topic_keys=("opportunity_discovery",),
            task_type="research",
        ))

    return tuple(steps[:max_steps])


def build_executive_snapshot(
    *,
    predictive_status: Mapping[str, Any] | None,
    evidence_routes: Mapping[str, Any] | None,
    next_best_action: Mapping[str, Any] | None,
    revenue_pulse: Mapping[str, Any] | None,
    quant_review: Mapping[str, Any] | None = None,
    scout_identity: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    world = build_world_state(
        predictive_status=predictive_status,
        evidence_routes=evidence_routes,
        next_best_action=next_best_action,
        revenue_pulse=revenue_pulse,
        quant_review=quant_review,
    )
    goals = derive_goals(world)
    identity = resolve_company_bindings(
        next_best_action or {}, scout_identity or {},
    )
    plan = build_plan(world, goals, company_bindings=identity["bindings"])
    plan_material = json.dumps(
        {
            "goals": [goal.as_dict() for goal in goals],
            "steps": [step.as_dict() for step in plan],
        },
        sort_keys=True,
        default=str,
    )
    plan_id = "astra_plan_" + hashlib.sha256(
        plan_material.encode("utf-8")
    ).hexdigest()[:20]

    department_counts: dict[str, int] = {}
    for step in plan:
        for department_key in step.department_keys:
            department_counts[department_key] = (
                department_counts.get(department_key, 0) + 1
            )

    return {
        "schema_version": "empire.astra.executive.v2",
        "mode": "OBSERVE",
        "ventureforge_profile": build_ventureforge_profile(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "plan_id": plan_id,
        "world_state": world,
        "primary_goal": goals[0].as_dict(),
        "goals": [goal.as_dict() for goal in goals],
        "department_count": len(default_departments()),
        "departments_in_plan": tuple(sorted(department_counts)),
        "department_plan_counts": dict(sorted(department_counts.items())),
        "validated_workstream_ranking": world["validated_workstream_ranking"],
        "validated_opportunity_count": world["validated_opportunity_count"],
        "plan_step_count": len(plan),
        "canonical_company_binding_status": identity["status"],
        "canonical_company_binding_count": identity["matched_count"],
        "canonical_company_binding_blocker_counts": identity[
            "blocked_reason_counts"
        ],
        "auto_dispatch_eligible_count": sum(
            step.auto_dispatch_eligible for step in plan
        ),
        "founder_gate_step_count": sum(
            step.founder_gate_required for step in plan
        ),
        "plan": [step.as_dict() for step in plan],
        "evaluation_contract": {
            "compare_plan_with_next_cycle": True,
            "success_requires_observed_evidence": True,
            "verified_outcomes_required_for_learning": True,
            "forecast_is_not_actual": True,
            "plan_is_not_execution": True,
        },
        "external_execution_performed": False,
        "commercial_authority": "none",
        "payment_authority": "none",
        "revenue_recognition_authority": "none",
        "execution_authority": "none",
    }


def refresh_astra_executive(repo_root: Path) -> dict[str, Any]:
    payload = build_executive_snapshot(
        predictive_status=_read(repo_root / PREDICTIVE_STATUS),
        evidence_routes=_read(repo_root / EVIDENCE_ROUTES),
        next_best_action=_read(repo_root / NEXT_BEST_ACTION),
        revenue_pulse=_read(repo_root / REVENUE_PULSE),
        quant_review=_read(repo_root / QUANT_REVIEW),
        scout_identity=_read(
            repo_root / "runtime/buyer_acquisition/scout_latest.json"
        ),
    )
    # Non-authoritative management *observation* inside the existing Astra
    # refresh, not a new loop, service, dispatch action or commercial gate.
    payload["executive_commercial_roles"] = observe_executive_commercial_roles(
        repo_root,
    )
    path = repo_root / OUTPUT
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)
    return payload
