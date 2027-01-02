"""OBSERVE-only API for Empire's agentic intelligence control plane."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime, timezone
from typing import Any, Callable

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from empire_os.cognitive_world_state import (
    build_cognitive_world_state,
    WorldStateInputHeld,
)
from empire_os.agi_control_plane import (
    assess_agi_layer_readiness,
    build_cognitive_packet,
    build_cognitive_attention_plan,
    build_attention_from_completion_monitor,
    compose_cognitive_feedback_loop,
    review_cognitive_result,
    review_task_verification_evidence,
    review_learning_candidate,
)
from empire_os.cognitive_planner import (
    build_deliberative_plan,
    run_cognitive_cycle_preview,
)
from empire_os.cognitive_decision import (
    collect_owner_verification_evidence,
    evaluate_plan_decision,
)
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.specialist_resolution import resolve_specialist_disciplines
from empire_os.agi_memory import build_memory_query, review_memory_item
from empire_os.astra_goal_context import load_astra_goal_context
from empire_os.memory_retrieval import retrieve_memory
from empire_os.agi_orchestrator import build_agi_orchestration_packet
from empire_os.agi_capabilities import (
    capability_registry,
    review_capability_request,
)
from empire_os.intelligence_router import (
    intelligence_architecture,
    preview_intelligence_route,
)
from empire_os.rsi_engine import (
    RSIInputHeld,
    run_recursive_improvement,
)
from empire_os.rsi_runtime import (
    RSIAdapters,
    RSIAdapterUnavailable,
    run_rsi_lifecycle,
    validate_rsi_adapters,
)
from empire_os.rsi_evaluators import build_paired_decision_evaluation
from empire_os.agi_generation import (
    AgiGenerationRequest,
    AgiGenerationService,
    AgiGenerationError,
)


class AgiReadinessRequest(BaseModel):
    evidence: dict[str, Any] = Field(default_factory=dict)


class CognitivePacketRequest(BaseModel):
    task_id: str
    goal: str
    evidence_refs: list[str]
    world_state_ref: str
    memory_refs: list[dict[str, Any]] = Field(default_factory=list)
    options: list[dict[str, Any]] = Field(default_factory=list)
    selected_option_id: str | None = None
    constraints: list[str] = Field(default_factory=list)
    verifier: dict[str, Any] = Field(default_factory=dict)
    policy: dict[str, Any] = Field(default_factory=dict)
    authority_mode: str = "OBSERVE"
    side_effect_class: str = "none"


class CognitiveAttentionRequest(BaseModel):
    candidates: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    evaluated_at: str = Field(min_length=1, max_length=64)
    limit: int = Field(default=10, ge=1, le=50)


class CompletionTaskAttentionRequest(BaseModel):
    monitor_snapshot: dict[str, Any]
    evaluated_at: str = Field(min_length=1, max_length=64)
    limit: int = Field(default=10, ge=1, le=50)


class CognitiveFeedbackLoopRequest(BaseModel):
    attention_plan: dict[str, Any]
    metacognitive_review: dict[str, Any]
    world_state: dict[str, Any]
    limit: int = Field(default=20, ge=1, le=50)


class MetacognitiveReviewRequest(BaseModel):
    result_id: str = Field(min_length=1, max_length=256)
    claims: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    available_evidence_refs: list[str] = Field(default_factory=list, max_length=2000)
    required_criteria: list[str] = Field(default_factory=list, max_length=200)
    addressed_criteria: list[str] = Field(default_factory=list, max_length=200)
    known_unknowns: list[str] = Field(default_factory=list, max_length=200)
    minimum_confidence: float = Field(default=0.65, ge=0, le=1)


class RecursiveSelfImprovementRequest(BaseModel):
    cycles: list[dict[str, Any]]
    max_cycles: int = Field(default=10, ge=1, le=10)


class RSILifecycleRequest(BaseModel):
    objective: str = Field(min_length=1, max_length=2048)
    baseline_ref: str = Field(min_length=1, max_length=2048)
    max_cycles: int = Field(default=1, ge=1, le=10)


class RSIPairedEvaluationRequest(BaseModel):
    baseline_rows: list[dict[str, Any]] = Field(min_length=1, max_length=500)
    candidate_rows: list[dict[str, Any]] = Field(min_length=1, max_length=500)
    minimum_samples: int = Field(default=20, ge=1, le=500)


class CognitiveWorldStateRequest(BaseModel):
    fusion_result: dict[str, Any]
    generated_at: str | None = None


class DeliberativePlanRequest(BaseModel):
    task_packet: dict[str, Any]
    options: list[dict[str, Any]] = Field(min_length=1, max_length=50)
    world_state: dict[str, Any] | None = None
    available_specialists: list[dict[str, Any]] = Field(
        default_factory=list, max_length=100
    )
    granted_capabilities: list[str] = Field(default_factory=list, max_length=50)
    authority_mode: str = "OBSERVE"
    approval_present: bool = False
    agent_id: str = "athena"
    evaluated_at: str | None = None
    specialist_source: str = "caller_supplied"
    memory_source: str = "query_only"
    memory_tenant_id: str | None = Field(default=None, max_length=256)
    astra_goal_source: str = "none"


class CognitiveCycleRequest(BaseModel):
    task_packet: dict[str, Any]
    options: list[dict[str, Any]] = Field(min_length=1, max_length=50)
    observations: list[dict[str, Any]] = Field(
        default_factory=list, max_length=500
    )
    fusion_result: dict[str, Any] | None = None
    world_state: dict[str, Any] | None = None
    available_specialists: list[dict[str, Any]] = Field(
        default_factory=list, max_length=100
    )
    granted_capabilities: list[str] = Field(default_factory=list, max_length=50)
    authority_mode: str = "OBSERVE"
    approval_present: bool = False
    agent_id: str = "athena"
    evaluated_at: str | None = None
    source_reliability: dict[str, float] | None = None
    specialist_source: str = "caller_supplied"
    memory_source: str = "query_only"
    memory_tenant_id: str | None = Field(default=None, max_length=256)
    astra_goal_source: str = "none"


class SpecialistResolutionRequest(BaseModel):
    disciplines: list[str] = Field(min_length=1, max_length=100)


class PlanDecisionRequest(BaseModel):
    plan: dict[str, Any]
    verification_evidence: list[dict[str, Any]] = Field(
        default_factory=list, max_length=20
    )
    verification_evidence_source: str = "caller_supplied"
    minimum_confidence: float = 0.65
    evaluated_at: str | None = None


class CognitiveRunRequest(BaseModel):
    task_packet: dict[str, Any] | None = None
    objective_input: dict[str, Any] | None = None
    options: list[dict[str, Any]] = Field(default_factory=list, max_length=50)
    observations: list[dict[str, Any]] = Field(default_factory=list, max_length=500)
    fusion_result: dict[str, Any] | None = None
    world_state: dict[str, Any] | None = None
    available_specialists: list[dict[str, Any]] = Field(
        default_factory=list, max_length=100
    )
    granted_capabilities: list[str] = Field(default_factory=list, max_length=50)
    authority_mode: str = "OBSERVE"
    approval_present: bool = False
    agent_id: str = Field(default="athena", max_length=128)
    evaluated_at: str | None = Field(default=None, max_length=64)
    source_reliability: dict[str, float] | None = None
    specialist_source: str = "caller_supplied"
    memory_source: str = "owners"
    memory_tenant_id: str | None = Field(default=None, max_length=256)
    astra_goal_source: str = "none"
    verification_evidence: list[dict[str, Any]] = Field(
        default_factory=list, max_length=20
    )
    verification_evidence_source: str = "caller_supplied"
    previous_run_state: dict[str, Any] | None = None


class LearningCandidateRequest(BaseModel):
    candidate: dict[str, Any] = Field(default_factory=dict)


class MemoryQueryRequest(BaseModel):
    task_type: str
    task_id: str
    entity_refs: list[str] = Field(default_factory=list)
    topic_keys: list[str] = Field(default_factory=list)
    max_items_per_type: int = 20


class MemoryItemReviewRequest(BaseModel):
    item: dict[str, Any] = Field(default_factory=dict)


class MemoryRetrievalRequest(BaseModel):
    query: dict[str, Any]
    tenant_id: str | None = Field(default=None, max_length=256)
    retrieved_at: str | None = Field(default=None, max_length=64)


class CapabilityReviewRequest(BaseModel):
    request: dict[str, Any] = Field(default_factory=dict)


class AgiOrchestrationRequest(BaseModel):
    task_id: str
    goal: str
    world_state_ref: str
    evidence_refs: list[str]
    predictive_revenue: dict[str, Any] = Field(default_factory=dict)
    predictive_cloud: dict[str, Any] = Field(default_factory=dict)
    future_trend: dict[str, Any] = Field(default_factory=dict)
    quantum_optimization: dict[str, Any] = Field(default_factory=dict)
    economic_memory: dict[str, Any] = Field(default_factory=dict)
    entity_refs: list[str] = Field(default_factory=list)
    topic_keys: list[str] = Field(default_factory=list)


class IntelligenceRouteRequest(BaseModel):
    task: str = "reasoning"
    messages: list[dict[str, Any]] = Field(default_factory=list)
    system: str | None = None
    stakes: str = "normal"
    require_reasoning: bool = False
    require_vision: bool = False
    budget_remaining: float | None = None
    remaining_queries: int | None = None


def create_agi_control_router(
    *,
    generation_service: AgiGenerationService | None = None,
    rsi_adapters: RSIAdapters | None = None,
    rsi_receipt_verifier: Callable[[dict[str, Any]], bool] | None = None,
    completion_monitor_provider: Callable[[], dict[str, Any] | None] | None = None,
    task_evidence_authorizer: Callable[[Request], bool] | None = None,
) -> APIRouter:
    router = APIRouter(
        prefix="/v1/agi-control",
        tags=["agentic-intelligence-control"],
    )

    def require_task_evidence_authorization(request: Request) -> None:
        # Live monitor and task-result snapshots contain internal work data.
        # A trusted application auth owner must inject this callback; request
        # headers or caller-supplied booleans are never treated as identity.
        if task_evidence_authorizer is None:
            raise HTTPException(
                status_code=503,
                detail="athena_task_evidence_authorization_not_configured",
            )
        try:
            authorized = task_evidence_authorizer(request)
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="athena_task_evidence_authorization_unavailable",
            ) from exc
        if authorized is not True:
            raise HTTPException(
                status_code=403,
                detail="athena_task_evidence_authorization_denied",
            )

    @router.post("/generation")
    def generation(req: AgiGenerationRequest, request: Request):
        if generation_service is None:
            raise HTTPException(
                status_code=503,
                detail="athena_generation_runtime_not_configured",
            )
        try:
            return generation_service.generate(req, request)
        except AgiGenerationError as exc:
            raise HTTPException(status_code=exc.status_code, detail=exc.code) from exc

    @router.get("/health")
    def health():
        return {
            "architecture": "agentic_general_intelligence_control_plane",
            "human_level_agi_claimed": False,
            "asi_claimed": False,
            "mode": "OBSERVE",
            "execution_authority": "none",
            "consequential_autonomy": False,
            "private_chain_of_thought_persisted": False,
        }

    @router.post("/readiness/preview")
    def readiness(req: AgiReadinessRequest):
        return assess_agi_layer_readiness(req.evidence)

    @router.post("/cognitive-packet/preview")
    def cognitive_packet(req: CognitivePacketRequest):
        try:
            return build_cognitive_packet(
                task_id=req.task_id,
                goal=req.goal,
                evidence_refs=req.evidence_refs,
                world_state_ref=req.world_state_ref,
                memory_refs=req.memory_refs,
                options=req.options,
                selected_option_id=req.selected_option_id,
                constraints=req.constraints,
                verifier=req.verifier,
                policy=req.policy,
                authority_mode=req.authority_mode,
                side_effect_class=req.side_effect_class,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/attention/from-completion-monitor/preview")
    def cognitive_attention_from_completion_monitor(req: CompletionTaskAttentionRequest):
        try:
            return build_attention_from_completion_monitor(
                req.monitor_snapshot, evaluated_at=req.evaluated_at, limit=req.limit
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/attention/from-completion-monitor/preview")
    def cognitive_attention_from_live_completion_monitor(
        request: Request, limit: int = 10,
    ):
        if completion_monitor_provider is None:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_provider_not_configured",
            )
        require_task_evidence_authorization(request)
        try:
            snapshot = completion_monitor_provider()
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_provider_unavailable",
            ) from exc
        if snapshot is None:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_snapshot_unavailable",
            )
        try:
            return build_attention_from_completion_monitor(
                snapshot,
                evaluated_at=datetime.now(timezone.utc).isoformat(),
                limit=limit,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_snapshot_invalid",
            ) from exc

    @router.get("/metacognition/task-verification/preview")
    def task_verification_metacognitive_preview(
        task_key: str, request: Request,
    ):
        if completion_monitor_provider is None:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_provider_not_configured",
            )
        require_task_evidence_authorization(request)
        try:
            snapshot = completion_monitor_provider()
        except Exception as exc:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_provider_unavailable",
            ) from exc
        if snapshot is None:
            raise HTTPException(
                status_code=503,
                detail="athena_completion_monitor_snapshot_unavailable",
            )
        try:
            return review_task_verification_evidence(
                snapshot,
                task_key=task_key,
                evaluated_at=datetime.now(timezone.utc).isoformat(),
            )
        except ValueError as exc:
            reason = str(exc)
            status_code = (
                422 if reason == "task_key_invalid"
                else 404 if reason in {
                    "completion_monitor_task_not_found_or_ambiguous",
                    "task_verification_result_unavailable",
                }
                else 503
            )
            detail = (
                reason if status_code in {422, 404}
                else "athena_task_verification_evidence_unavailable"
            )
            raise HTTPException(
                status_code=status_code, detail=detail,
            ) from exc

    @router.post("/attention/preview")
    def cognitive_attention_preview(req: CognitiveAttentionRequest):
        try:
            return build_cognitive_attention_plan(
                req.candidates, evaluated_at=req.evaluated_at, limit=req.limit
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/cognitive-feedback/preview")
    def cognitive_feedback_preview(req: CognitiveFeedbackLoopRequest):
        try:
            return compose_cognitive_feedback_loop(
                req.attention_plan, req.metacognitive_review,
                req.world_state, limit=req.limit,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/metacognition/review")
    def metacognitive_review(req: MetacognitiveReviewRequest):
        try:
            return review_cognitive_result(
                result_id=req.result_id,
                claims=req.claims,
                available_evidence_refs=req.available_evidence_refs,
                required_criteria=req.required_criteria,
                addressed_criteria=req.addressed_criteria,
                known_unknowns=req.known_unknowns,
                minimum_confidence=req.minimum_confidence,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/rsi/status")
    def recursive_self_improvement_status():
        readiness = validate_rsi_adapters(rsi_adapters)
        missing = list(readiness["missing"])
        if rsi_receipt_verifier is None:
            missing.append("trusted_receipt_authority")
        return {
            "schema_version": "athena.rsi_status.v1",
            **readiness,
            "ready": readiness["ready"] and rsi_receipt_verifier is not None,
            "missing": missing,
            "trusted_receipt_authority_configured": rsi_receipt_verifier is not None,
            "production_mutation_enabled": False,
            "human_promotion_required": True,
        }

    @router.post("/rsi/evaluate/paired")
    def recursive_self_improvement_paired_evaluation(
        req: RSIPairedEvaluationRequest,
    ):
        try:
            return build_paired_decision_evaluation(
                req.baseline_rows,
                req.candidate_rows,
                minimum_samples=req.minimum_samples,
            )
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/rsi/run")
    def recursive_self_improvement_run(req: RSILifecycleRequest):
        if rsi_adapters is None:
            raise HTTPException(
                status_code=503,
                detail="athena_rsi_runtime_not_configured",
            )
        if rsi_receipt_verifier is None:
            raise HTTPException(
                status_code=503,
                detail="athena_rsi_receipt_authority_not_configured",
            )
        try:
            # The API-owned cryptographic verifier overrides any adapter
            # callback, so a worker cannot self-assert trusted receipts.
            verified_adapters = replace(
                rsi_adapters,
                verify_receipts=rsi_receipt_verifier,
            )
            return run_rsi_lifecycle(
                objective=req.objective,
                baseline_ref=req.baseline_ref,
                adapters=verified_adapters,
                max_cycles=req.max_cycles,
            )
        except RSIInputHeld as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except RSIAdapterUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.post("/rsi/cycle/preview")
    def recursive_self_improvement_preview(req: RecursiveSelfImprovementRequest):
        try:
            return run_recursive_improvement(
                req.cycles,
                max_cycles=req.max_cycles,
            )
        except RSIInputHeld as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/world-state/preview")
    def cognitive_world_state_preview(req: CognitiveWorldStateRequest):
        try:
            return build_cognitive_world_state(
                req.fusion_result,
                generated_at=req.generated_at,
            )
        except WorldStateInputHeld as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/plan/preview")
    def deliberative_plan_preview(req: DeliberativePlanRequest):
        try:
            return build_deliberative_plan(
                req.task_packet,
                req.options,
                world_state=req.world_state,
                available_specialists=req.available_specialists,
                granted_capabilities=req.granted_capabilities,
                authority_mode=req.authority_mode,
                approval_present=req.approval_present,
                agent_id=req.agent_id,
                evaluated_at=req.evaluated_at,
                specialist_source=req.specialist_source,
                memory_source=req.memory_source,
                memory_tenant_id=req.memory_tenant_id,
                astra_goal_source=req.astra_goal_source,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/cognitive-cycle/preview")
    def cognitive_cycle_preview(req: CognitiveCycleRequest):
        try:
            return run_cognitive_cycle_preview(
                req.task_packet,
                req.options,
                observations=req.observations,
                fusion_result=req.fusion_result,
                world_state=req.world_state,
                available_specialists=req.available_specialists,
                granted_capabilities=req.granted_capabilities,
                authority_mode=req.authority_mode,
                approval_present=req.approval_present,
                agent_id=req.agent_id,
                evaluated_at=req.evaluated_at,
                source_reliability=req.source_reliability,
                specialist_source=req.specialist_source,
                memory_source=req.memory_source,
                memory_tenant_id=req.memory_tenant_id,
                astra_goal_source=req.astra_goal_source,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/astra/goal-context/preview")
    def astra_goal_context_preview():
        return load_astra_goal_context()

    @router.post("/specialists/resolve/preview")
    def specialist_resolution_preview(req: SpecialistResolutionRequest):
        try:
            return resolve_specialist_disciplines(req.disciplines)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/decision/preview")
    def plan_decision_preview(req: PlanDecisionRequest, request: Request):
        try:
            if req.verification_evidence_source == "owners":
                if req.verification_evidence:
                    raise ValueError("ambiguous_verification_evidence_sources")
                require_task_evidence_authorization(request)
                if completion_monitor_provider is None:
                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "athena_completion_monitor_provider_not_configured"
                        ),
                    )
                try:
                    snapshot = completion_monitor_provider()
                except Exception as exc:
                    raise HTTPException(
                        status_code=503,
                        detail="athena_completion_monitor_provider_unavailable",
                    ) from exc
                if snapshot is None:
                    raise HTTPException(
                        status_code=503,
                        detail="athena_completion_monitor_snapshot_unavailable",
                    )
                collection = collect_owner_verification_evidence(
                    req.plan,
                    completion_snapshot=snapshot,
                    evaluated_at=req.evaluated_at,
                )
                return evaluate_plan_decision(
                    req.plan,
                    verification_evidence_source="owners",
                    owner_verification_evidence=collection,
                    minimum_confidence=req.minimum_confidence,
                    evaluated_at=req.evaluated_at,
                )
            return evaluate_plan_decision(
                req.plan,
                verification_evidence=req.verification_evidence,
                verification_evidence_source=(
                    req.verification_evidence_source
                ),
                minimum_confidence=req.minimum_confidence,
                evaluated_at=req.evaluated_at,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/cognitive-run/preview")
    def cognitive_run_preview(req: CognitiveRunRequest, request: Request):
        try:
            snapshot = None
            if req.verification_evidence_source == "owners":
                if req.verification_evidence:
                    raise ValueError("ambiguous_verification_evidence_sources")
                require_task_evidence_authorization(request)
                if completion_monitor_provider is None:
                    raise HTTPException(
                        status_code=503,
                        detail=(
                            "athena_completion_monitor_provider_not_configured"
                        ),
                    )
                try:
                    snapshot = completion_monitor_provider()
                except Exception as exc:
                    raise HTTPException(
                        status_code=503,
                        detail="athena_completion_monitor_provider_unavailable",
                    ) from exc
                if snapshot is None:
                    raise HTTPException(
                        status_code=503,
                        detail="athena_completion_monitor_snapshot_unavailable",
                    )
            return run_cognitive_engine(
                task_packet=req.task_packet,
                objective_input=req.objective_input,
                options=req.options,
                observations=req.observations,
                fusion_result=req.fusion_result,
                world_state=req.world_state,
                available_specialists=req.available_specialists,
                granted_capabilities=req.granted_capabilities,
                authority_mode=req.authority_mode,
                approval_present=req.approval_present,
                agent_id=req.agent_id,
                evaluated_at=req.evaluated_at,
                source_reliability=req.source_reliability,
                specialist_source=req.specialist_source,
                memory_source=req.memory_source,
                memory_tenant_id=req.memory_tenant_id,
                astra_goal_source=req.astra_goal_source,
                verification_evidence=req.verification_evidence,
                verification_evidence_source=req.verification_evidence_source,
                completion_snapshot=snapshot,
                previous_run_state=req.previous_run_state,
            )
        except HTTPException:
            raise
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/learning/preview")
    def learning_preview(req: LearningCandidateRequest):
        return review_learning_candidate(req.candidate)

    @router.post("/orchestration/preview")
    def orchestration_preview(req: AgiOrchestrationRequest):
        try:
            return build_agi_orchestration_packet(
                task_id=req.task_id,
                goal=req.goal,
                world_state_ref=req.world_state_ref,
                evidence_refs=req.evidence_refs,
                predictive_revenue=req.predictive_revenue,
                predictive_cloud=req.predictive_cloud,
                future_trend=req.future_trend,
                quantum_optimization=req.quantum_optimization,
                economic_memory=req.economic_memory,
                entity_refs=req.entity_refs,
                topic_keys=req.topic_keys,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/memory/query/preview")
    def memory_query(req: MemoryQueryRequest):
        try:
            return build_memory_query(
                task_type=req.task_type,
                task_id=req.task_id,
                entity_refs=req.entity_refs,
                topic_keys=req.topic_keys,
                max_items_per_type=req.max_items_per_type,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.post("/memory/item/review")
    def memory_item_review(req: MemoryItemReviewRequest):
        return review_memory_item(req.item)

    @router.post("/memory/retrieve/preview")
    def memory_retrieve_preview(req: MemoryRetrievalRequest):
        try:
            return retrieve_memory(
                req.query,
                tenant_id=req.tenant_id,
                retrieved_at=req.retrieved_at,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/intelligence/architecture")
    def intelligence_architecture_endpoint():
        return intelligence_architecture()

    @router.post("/intelligence/route/preview")
    def intelligence_route_preview(req: IntelligenceRouteRequest):
        try:
            return preview_intelligence_route(
                task=req.task,
                messages=req.messages,
                system=req.system,
                stakes=req.stakes,
                require_reasoning=req.require_reasoning,
                require_vision=req.require_vision,
                budget_remaining=req.budget_remaining,
                remaining_queries=req.remaining_queries,
            )
        except (RuntimeError, ValueError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/capabilities")
    def capabilities():
        return capability_registry()

    @router.post("/capabilities/review")
    def capability_review(req: CapabilityReviewRequest):
        return review_capability_request(req.request)

    return router
