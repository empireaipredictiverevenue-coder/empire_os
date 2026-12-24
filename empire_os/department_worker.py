"""Safe worker for Astra department work.

Only explicit internal adapters may execute. Unsupported targets are blocked
with evidence rather than being treated as complete.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
from typing import Any

from empire_os.canonical_data_gateway import DataGatewayUnavailable
from empire_os.coder import EmpireCoder
from empire_os.coder.jobs import JobKind, LocalJobQueue
from empire_os.department_work_queue import DepartmentWorkQueue
from empire_os.completion_task_memory import preflight_completion_packet
from empire_os.factory_hybrid_worker_guard_v1 import guard_department_bridge
from empire_os.department_budget_ledger import DepartmentBudgetLedger
from empire_os.execution_plane_dispatcher import (
    ExecutionRequest,
    dispatch_execution_request,
)
from empire_os.hermes_control import (
    ALLOWED_BASE_BRANCHES,
    DEFAULT_BASE_BRANCH,
)
from empire_os.department_identity_adapter import (
    resolve_entity_decision_maker,
)
from empire_os.predictive_intelligence import (
    refresh_predictive_intelligence,
)
from empire_os.sb import request_json


from empire_os.btmi_business_diagnostics import assess_btmi_business_diagnostic


BTMI_ROLE_ADAPTERS: dict[str, Any] = {
    "business_diagnostics": assess_btmi_business_diagnostic,
}

SAFE_COMMANDS = {
    "commercial_product_catalog": (
        "scripts/refresh_commercial_product_catalog.py",
        "runtime:commercial_product_catalog",
    ),
    "buyer_capacity_readiness": (
        "scripts/build_buyer_capacity_readiness.py",
        "runtime:buyer_capacity_readiness",
    ),
    "predictive_cloud_opportunity_loop": (
        "scripts/run_opportunity_loop.py",
        "runtime:opportunity_radar:loop_latest",
    ),
    "predictive_cloud_status": (
        "scripts/build_predictive_cloud_status.py",
        "runtime:predictive_cloud:status_latest",
    ),
}


def _isolated_identity_recoverer(
    repo_root: Path,
    *,
    timeout_seconds: int,
    business_name: str,
    website: str,
    metro: str = "",
) -> dict[str, Any]:
    timeout = max(10, min(int(timeout_seconds), 60))
    try:
        completed = subprocess.run(
            [
                str(repo_root / ".venv" / "bin" / "python"),
                "-m",
                "empire_os.identity_recovery_worker",
            ],
            cwd=str(repo_root),
            env={
                **os.environ.copy(),
                "PYTHONPATH": str(repo_root),
            },
            input=json.dumps({
                "business_name": business_name,
                "website": website,
                "metro": metro,
            }),
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "recovered": False,
            "identity": None,
            "reason": "identity_recovery_timeout",
        }
    if completed.returncode != 0:
        return {
            "recovered": False,
            "identity": None,
            "reason": "identity_recovery_worker_failed",
        }
    try:
        payload = json.loads(completed.stdout or "{}")
    except json.JSONDecodeError:
        return {
            "recovered": False,
            "identity": None,
            "reason": "identity_recovery_invalid_json",
        }
    return payload if isinstance(payload, dict) else {
        "recovered": False,
        "identity": None,
        "reason": "identity_recovery_invalid_shape",
    }


def _coder_bridge(repo_root: Path, item: Any) -> dict[str, Any]:
    runtime_root = repo_root / "runtime" / "coder"
    coder = EmpireCoder(repo_root, runtime_root=runtime_root)
    queue = LocalJobQueue(repo_root, runtime_root=runtime_root)
    objective = (
        "Department work delegated by Astra Executive. "
        f"Goal={item.goal_key}; department_keys={list(item.department_keys)}; "
        f"action={item.action}; target_component={item.target_component}; "
        f"rationale={item.rationale}; success_condition="
        f"{item.success_condition}; evidence_refs={list(item.evidence_refs)}. "
        "PLAN ONLY unless the governed Empire Coder pipeline separately "
        "promotes implementation. Do not perform external communication, "
        "move funds, accept commercial terms, recognize revenue or expand "
        "authority."
    )
    # The existing governed Coder receives only exact SHA-pinned internal
    # advisory instructions. This does not change the PLAN job's authority.
    from empire_os.skill_trust import (
        SkillTrustError, build_advisory_work_item_skill_text, read_trust_registry,
    )
    advisory = {'skill_names': [], 'skill_sha256': [], 'skill_context_loaded': False}
    try:
        registry = read_trust_registry(repo_root / 'config/skill_trust_registry.json')
        candidate = build_advisory_work_item_skill_text(
            {'id': item.id, 'department_keys': list(item.department_keys),
             'target_component': item.target_component, 'action': item.action},
            root=repo_root / 'empire_os/skills_library/skills', registry=registry,
        )
        if candidate['text'] and len(objective) + len(candidate['text']) <= 10000:
            objective += candidate['text']
            advisory = candidate
    except (SkillTrustError, OSError, ValueError, TypeError):
        pass  # Missing approval or unsafe skills never block normal Coder work.
    task = coder.create_task(objective)
    payload = {
        "department_work_id": item.id,
        "astra_plan_id": item.plan_id,
        "astra_step_id": item.step_id,
        "execution_authority": "none",
        "skill_instruction_names": advisory['skill_names'],
        "skill_instruction_sha256": advisory['skill_sha256'],
        "skill_instruction_context_loaded": advisory['skill_context_loaded'],
        "terms": [
            *item.department_keys,
            item.target_component,
            item.action,
        ],
        "budget_chars": 7000,
    }
    intelligence = (
        item.intelligence_request
        if isinstance(item.intelligence_request, dict)
        else {}
    )
    promotion_contract = intelligence.get("promotion_contract")
    if isinstance(promotion_contract, dict):
        payload["promotion_contract"] = dict(promotion_contract)
    for source_key, payload_key in (
        ("item_ids", "completion_item_ids"),
        ("checklist_lines", "completion_checklist_lines"),
        ("workstreams", "completion_workstreams"),
    ):
        values = intelligence.get(source_key)
        if isinstance(values, list):
            payload[payload_key] = list(values)

    job = queue.enqueue(
        task_id=task.id,
        kind=JobKind.PLAN,
        priority=item.priority,
        payload=payload,
    )
    return {
        "adapter": "empire_coder_plan_bridge",
        "skill_instruction_context_loaded": advisory['skill_context_loaded'],
        "skill_instruction_names": advisory['skill_names'],
        "skill_instruction_sha256": advisory['skill_sha256'],
        "coder_task_id": task.id,
        "coder_job_id": job.id,
        "implementation_performed": False,
        "external_execution_performed": False,
        "execution_authority": "none",
    }



def _current_allowed_base_branch(repo_root: Path) -> str:
    try:
        completed = subprocess.run(
            ["git", "branch", "--show-current"],
            cwd=str(repo_root),
            text=True,
            capture_output=True,
            check=False,
            timeout=10,
        )
    except (OSError, subprocess.TimeoutExpired):
        return DEFAULT_BASE_BRANCH
    branch = (completed.stdout or "").strip()
    return branch if branch in ALLOWED_BASE_BRANCHES else DEFAULT_BASE_BRANCH


def _execution_plane_bridge(
    repo_root: Path,
    item: Any,
) -> dict[str, Any]:
    raw = (
        item.intelligence_request.get("execution_plane")
        if isinstance(item.intelligence_request, dict)
        else None
    )
    if not isinstance(raw, dict):
        raise ValueError(
            "execution_plane contract required in intelligence_request"
        )

    capability = str(raw.get("capability") or "").strip()
    objective = str(raw.get("objective") or "").strip()
    if not capability or not objective:
        raise ValueError(
            "execution_plane capability and objective are required"
        )

    base_branch = (
        str(raw.get("base_branch") or "").strip()
        or _current_allowed_base_branch(repo_root)
    )

    request = ExecutionRequest(
        request_id=item.id,
        capability=capability,
        department=(
            item.department_keys[0]
            if item.department_keys
            else "unowned"
        ),
        objective=objective,
        authority=item.authority,
        risk_class=str(raw.get("risk_class") or "low").strip(),
        source_ref=f"department_work:{item.id}",
        base_branch=base_branch,
        allowed_paths=tuple(
            str(value).strip()
            for value in (raw.get("allowed_paths") or [])
            if str(value).strip()
        ),
        lease_resources=tuple(
            str(value).strip()
            for value in (raw.get("lease_resources") or [])
            if str(value).strip()
        ),
        evidence_domains=tuple(
            str(value).strip()
            for value in (raw.get("evidence_domains") or [])
            if str(value).strip()
        ),
        success_condition=(
            str(raw.get("success_condition") or "").strip()
            or item.success_condition
        ),
        required_tests=tuple(
            str(value).strip()
            for value in (raw.get("required_tests") or [])
            if str(value).strip()
        ),
        priority=item.priority,
        max_runtime_seconds=max(
            60,
            min(int(raw.get("max_runtime_seconds") or 900), 1800),
        ),
        traceparent=(
            str(raw.get("traceparent") or "").strip() or None
        ),
        ai_behavior_change=bool(raw.get("ai_behavior_change", False)),
    )
    result = dispatch_execution_request(
        repo_root,
        request,
        execute_pi=bool(raw.get("execute_pi", True)),
    )
    return {
        "adapter": "agent_tool_execution_plane",
        "dispatch": result,
        "implementation_performed": False,
        "external_execution_performed": False,
        "execution_authority": "none",
    }



def _run_one_department_work_impl(
    repo_root: str | Path,
    *,
    worker_id: str = "department-worker",
    timeout_seconds: int = 120,
    department_key: str | None = None,
    role_scope: str | None = None,
) -> dict[str, Any]:
    root = Path(repo_root).resolve()
    queue = DepartmentWorkQueue(root)
    queue.recover_stale()
    claim_scope: dict[str, Any] = {}
    if department_key is not None or role_scope is not None:
        if (
            department_key != "business_transformation_managed_intelligence"
            or not role_scope
        ):
            raise ValueError("unsupported_department_worker_scope")
        from empire_os.departments import department_role_component_contracts
        contract = department_role_component_contracts()["contracts"].get(role_scope)
        if contract is None:
            raise ValueError("btmi_role_component_contract_not_defined")
        claim_scope = {
            "department_key": department_key,
            "allowed_components": tuple(contract["allowed_components"]),
            "role_scope": role_scope,
        }
    item = queue.claim_next(
        worker_id=worker_id,
        lease_seconds=max(180, timeout_seconds + 60),
        **claim_scope,
    )
    if item is None:
        return {
            "ok": True,
            "state": "IDLE",
            "work_processed": False,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    if "business_transformation_managed_intelligence" in item.department_keys:
        binding = item.btmi_role_binding or {}
        role = str(binding.get("role") or "")
        adapter = BTMI_ROLE_ADAPTERS.get(role)
        if adapter is None:
            blocked = queue.block(
                item,
                "btmi_role_adapter_not_registered",
                {
                    "btmi_role_binding": binding,
                    "registered_btmi_role_adapter_count": len(BTMI_ROLE_ADAPTERS),
                    "execution_authority": "none",
                    "external_execution_performed": False,
                },
            )
            return {
                "ok": True, "state": "BLOCKED", "work_id": blocked.id,
                "blocker": blocked.error, "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        if (
            role != "business_diagnostics"
            or item.target_component != "opportunity_factory"
            or item.action != "assess_opportunity_viability"
            or item.authority != "observe"
        ):
            blocked = queue.block(
                item,
                "btmi_adapter_contract_not_supported",
                {
                    "role": role,
                    "target_component": item.target_component,
                    "action": item.action,
                    "required_authority": "observe",
                    "execution_authority": "none",
                    "external_execution_performed": False,
                },
            )
            return {
                "ok": True, "state": "BLOCKED", "work_id": blocked.id,
                "blocker": blocked.error, "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        try:
            result = adapter(item.intelligence_request)
            if not set(result["evidence_refs"]) <= set(item.evidence_refs):
                raise ValueError("btmi_diagnostic_evidence_not_bound_to_work_item")
        except (ValueError, TypeError, KeyError) as exc:
            blocked = queue.block(
                item,
                "btmi_business_diagnostic_evidence_hold",
                {
                    "reason_code": str(exc)[:120],
                    "evidence_refs": list(item.evidence_refs),
                    "execution_authority": "none",
                    "external_execution_performed": False,
                },
            )
            return {
                "ok": True, "state": "BLOCKED", "work_id": blocked.id,
                "blocker": blocked.error, "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        done = queue.complete(
            item,
            result,
            evidence_refs=tuple(result["evidence_refs"]),
            execution_completed=False,
        )
        return {
            "ok": True,
            "state": "DONE",
            "work_id": done.id,
            "target_component": done.target_component,
            "result": done.result,
            "result_evidence_refs": list(done.result_evidence_refs),
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    if item.authority not in {"observe", "internal_write"}:
        blocked = queue.block(
            item,
            "authority_not_safe_for_department_worker",
        )
        return {
            "ok": True,
            "state": "BLOCKED",
            "work_id": blocked.id,
            "blocker": blocked.error,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    # A READY completion packet may have been queued before another agent
    # persisted a failed/verified attempt. Recheck the current checklist and
    # shared memory before paying the budget or invoking any model.
    if (item.plan_id == "completion_board_live_v3"
            and item.target_component == "empire_coder"):
        preflight = preflight_completion_packet(
            root,
            item.intelligence_request,
        )
        if preflight["decision"] == "HOLD":
            held = queue.block(
                item,
                "completion_task_memory_or_source_hold",
                {"preflight": preflight, "model_called": False,
                 "execution_authority": "none"},
            )
            return {
                "ok": True,
                "state": "BLOCKED",
                "work_id": held.id,
                "blocker": held.error,
                "memory_preflight": preflight,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

    budget_ledger = DepartmentBudgetLedger(root)
    try:
        budget_decision = budget_ledger.reserve(item)
    except ValueError as exc:
        blocked = queue.block(
            item,
            "invalid_budget_request",
            {
                "budget_error": str(exc),
                "cash_spend_authority": False,
                "execution_authority": "none",
            },
        )
        budget_ledger.build_snapshot()
        return {
            "ok": True,
            "state": "BLOCKED",
            "work_id": blocked.id,
            "blocker": blocked.error,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }
    if not budget_decision.allowed:
        blocked = queue.block(
            item,
            budget_decision.reason,
            {
                "budget": budget_decision.as_dict(),
                "cash_spend_authority": False,
                "execution_authority": "none",
            },
        )
        budget_ledger.build_snapshot()
        return {
            "ok": True,
            "state": "BLOCKED",
            "work_id": blocked.id,
            "blocker": blocked.error,
            "budget": budget_decision.as_dict(),
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    if item.target_component == "source_intelligence_review":
        # Read-only specialist SOURCE review on the existing team work queue.
        # Delivers a verified snapshot reference; never promotes a company,
        # forecasts money, invokes a paid model, or sends external outreach.
        from empire_os.source_intelligence_handoff import (
            deliver_source_intelligence_review,
        )
        raw = (
            item.intelligence_request.get("source_intelligence_review")
            if isinstance(item.intelligence_request, dict) else None
        )
        contract = raw if isinstance(raw, dict) else {}
        try:
            if len(item.department_keys) != 1:
                raise ValueError("one_specialist_department_required")
            result = deliver_source_intelligence_review(
                root,
                lane=str(contract.get("lane") or ""),
                fingerprint=str(contract.get("evidence_fingerprint") or ""),
                department=item.department_keys[0],
                allow_local_model=(
                    root == Path("/srv/empire_os")
                    and contract.get("approved_local_model") is True
                    and isinstance(item.intelligence_request, dict)
                    and (
                        dict(item.intelligence_request.get("budget") or {})
                        .get("requested_model_tokens", 0)
                    ) >= 512
                ),
            )
        except (ValueError, OSError, KeyError, TypeError) as exc:
            held = queue.block(
                item, "source_intelligence_evidence_hold",
                {"reason_code": str(exc)[:120],
                 "outbound_sent": False,
                 "paid_model_invoked": False,
                 "execution_authority": "none"},
            )
            return {
                "ok": True,
                "state": "BLOCKED",
                "work_id": held.id,
                "blocker": held.error,
                "execution_authority": "none",
                "queue_counts": queue.counts(),
            }
        done = queue.complete(
            item, result,
            evidence_refs=("runtime:departments:source_intelligence_latest",),
            execution_completed=False,
        )
        return {
            "ok": True,
            "state": "DONE",
            "work_id": done.id,
            "target_component": done.target_component,
            "department": result["department"],
            "first_pass_analysis_completed": True,
            "semantic_model_review_performed": bool(
                result.get("semantic_model_review_performed")
            ),
            "model_output_review_status": (
                (result.get("model_shadow") or {}).get(
                    "model_output_review_status"
                )
            ),
            "result_evidence_refs": list(done.result_evidence_refs),
            "execution_authority": "none",
            "queue_counts": queue.counts(),
        }

    if item.target_component == "identity_enrichment":
        entity_id = ""
        for ref in item.evidence_refs:
            raw = str(ref or "").strip()
            if raw.startswith("buyer_state:"):
                entity_id = raw.split("buyer_state:", 1)[1].strip()
                break
        if not entity_id:
            blocked = queue.block(
                item,
                "entity_reference_required",
                {
                    "evidence_refs": list(item.evidence_refs),
                    "outreach_executed": False,
                },
            )
            return {
                "ok": True,
                "state": "BLOCKED",
                "work_id": blocked.id,
                "target_component": blocked.target_component,
                "blocker": blocked.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        try:
            result = resolve_entity_decision_maker(
                entity_id=entity_id,
                request=request_json,
                recoverer=lambda **kwargs: (
                    _isolated_identity_recoverer(
                        root,
                        timeout_seconds=min(timeout_seconds, 60),
                        **kwargs,
                    )
                ),
            )
        except Exception as exc:
            failed = queue.fail(item, str(exc))
            return {
                "ok": False,
                "state": "FAILED",
                "work_id": failed.id,
                "error": failed.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

        if result.get("status") != "AVAILABLE":
            blocked = queue.block(
                item,
                str(
                    result.get("reason")
                    or "decision_maker_not_resolved"
                ),
                result,
            )
            return {
                "ok": True,
                "state": "BLOCKED",
                "work_id": blocked.id,
                "target_component": blocked.target_component,
                "blocker": blocked.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

        refs = tuple(
            str(ref)
            for ref in (result.get("evidence_refs") or [])
            if str(ref).strip()
        )
        done = queue.complete(
            item,
            result,
            evidence_refs=refs,
        )
        return {
            "ok": True,
            "state": "DONE",
            "work_id": done.id,
            "target_component": done.target_component,
            "result_evidence_refs": list(done.result_evidence_refs),
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    if item.target_component == "predictive_intelligence":
        try:
            snapshot = refresh_predictive_intelligence(
                root,
                request=request_json,
                max_age_seconds=300,
            )
        except Exception as exc:
            failed = queue.fail(item, str(exc))
            return {
                "ok": False,
                "state": "FAILED",
                "work_id": failed.id,
                "error": failed.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

        field_name = ""
        if item.action.startswith("resolve_quant_input:"):
            field_name = item.action.split(
                "resolve_quant_input:", 1
            )[1].strip()

        available_products: list[str] = []
        for product_code, estimate in (
            snapshot.get("product_estimates") or {}
        ).items():
            if not isinstance(estimate, dict):
                continue
            if field_name == "probability_success":
                available = (
                    estimate.get("probability_available") is True
                    and estimate.get("probability_success") is not None
                )
            elif field_name in {"confidence", "uncertainty"}:
                available = (
                    estimate.get("probability_available") is True
                    and estimate.get(field_name) is not None
                )
            elif field_name == "time_to_revenue_days":
                available = (
                    estimate.get("time_to_revenue_available") is True
                    and estimate.get("time_to_revenue_days") is not None
                )
            else:
                available = False
            if available:
                available_products.append(str(product_code))

        result = {
            "adapter": "verified_cohort_predictive_intelligence",
            "requested_field": field_name or None,
            "available_product_codes": available_products,
            "source_outcome_count": snapshot.get(
                "source_outcome_count"
            ),
            "matched_outcome_count": snapshot.get(
                "matched_outcome_count"
            ),
            "probability_ready_product_count": snapshot.get(
                "probability_ready_product_count"
            ),
            "timing_ready_product_count": snapshot.get(
                "timing_ready_product_count"
            ),
            "reused_existing_snapshot": snapshot.get(
                "reused_existing_snapshot"
            ),
            "search_scores_used": False,
            "llm_probability_used": False,
            "external_execution_performed": False,
            "execution_authority": "none",
        }

        if not available_products:
            blocked = queue.block(
                item,
                "insufficient_verified_outcome_cohort",
                result,
            )
            return {
                "ok": True,
                "state": "BLOCKED",
                "work_id": blocked.id,
                "target_component": blocked.target_component,
                "blocker": blocked.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

        done = queue.complete(
            item,
            result,
            evidence_refs=(
                "runtime:predictive_intelligence:latest",
                "canonical:commercial_outcomes",
            ),
        )
        return {
            "ok": True,
            "state": "DONE",
            "work_id": done.id,
            "target_component": done.target_component,
            "result_evidence_refs": list(done.result_evidence_refs),
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    if item.target_component == "agent_tool_execution_plane":
        try:
            result = _execution_plane_bridge(root, item)
            # EMPIRE_HYBRID_FACTORY_PHASE3_BEGIN
            # EMPIRE_HYBRID_FACTORY_PHASE4_REVIEW
            if os.environ.get('EMPIRE_HYBRID_FACTORY_ENFORCE_V1') == '1':
                factory_hold = guard_department_bridge(
                    work_id=item.id,
                    target_component='agent_tool_execution_plane',
                    intelligence_request=item.intelligence_request,
                    result=result,
                )
                if factory_hold.enforced:
                    hold_result = {**result, 'hybrid_factory': factory_hold.as_dict()}
                    if factory_hold.disposition == 'READY_FOR_INDEPENDENT_REVIEW':
                        held = queue.submit_for_review(item, hold_result)
                    else:
                        held = queue.block(
                            item,
                            'hybrid_factory_' + factory_hold.disposition.lower(),
                            hold_result,
                        )
                    return {
                        'ok': True,
                        'state': 'REVIEW' if factory_hold.disposition == 'READY_FOR_INDEPENDENT_REVIEW' else 'BLOCKED',
                        'work_id': held.id,
                        'target_component': held.target_component,
                        'blocker': held.error,
                        'hybrid_factory': factory_hold.as_dict(),
                        'queue_counts': queue.counts(),
                        'execution_authority': 'none',
                    }
            # EMPIRE_HYBRID_FACTORY_PHASE3_END
            dispatch = result.get("dispatch") or {}
            dispatch_status = str(
                dispatch.get("status") or ""
            ).strip().upper()
            accepted_dispatch_states = {
                "QUEUED",
                "EXISTS",
                "SENSOR_REQUEST_READY",
                "WORKSPACE_REQUEST_READY",
                "CANDIDATE_GATE_PASSED",
                "AWAITING_PROMPTFOO",
            }
            if dispatch_status not in accepted_dispatch_states:
                reason = (
                    "execution_plane_"
                    + (dispatch_status.lower() or "unknown")
                )
                blocked = queue.block(item, reason, result)
                return {
                    "ok": True,
                    "state": "BLOCKED",
                    "work_id": blocked.id,
                    "target_component": blocked.target_component,
                    "blocker": reason,
                    "result": blocked.result,
                    "queue_counts": queue.counts(),
                    "execution_authority": "none",
                }

            done = queue.complete(
                item,
                result,
                evidence_refs=(
                    f"execution_plane_request:{item.id}",
                    f"execution_plane_worker:{dispatch.get('worker') or 'none'}",
                ),
            )
            return {
                "ok": True,
                "state": "DONE",
                "work_id": done.id,
                "target_component": done.target_component,
                "result": done.result,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        except Exception as exc:
            failed = queue.fail(item, str(exc))
            return {
                "ok": False,
                "state": "FAILED",
                "work_id": failed.id,
                "error": failed.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

    if item.target_component == "empire_coder":
        try:
            result = _coder_bridge(root, item)
            # EMPIRE_HYBRID_FACTORY_PHASE3_BEGIN
            # EMPIRE_HYBRID_FACTORY_PHASE4_REVIEW
            if os.environ.get('EMPIRE_HYBRID_FACTORY_ENFORCE_V1') == '1':
                factory_hold = guard_department_bridge(
                    work_id=item.id,
                    target_component='empire_coder',
                    intelligence_request=item.intelligence_request,
                    result=result,
                )
                if factory_hold.enforced:
                    hold_result = {**result, 'hybrid_factory': factory_hold.as_dict()}
                    if factory_hold.disposition == 'READY_FOR_INDEPENDENT_REVIEW':
                        held = queue.submit_for_review(item, hold_result)
                    else:
                        held = queue.block(
                            item,
                            'hybrid_factory_' + factory_hold.disposition.lower(),
                            hold_result,
                        )
                    return {
                        'ok': True,
                        'state': 'REVIEW' if factory_hold.disposition == 'READY_FOR_INDEPENDENT_REVIEW' else 'BLOCKED',
                        'work_id': held.id,
                        'target_component': held.target_component,
                        'blocker': held.error,
                        'hybrid_factory': factory_hold.as_dict(),
                        'queue_counts': queue.counts(),
                        'execution_authority': 'none',
                    }
            # EMPIRE_HYBRID_FACTORY_PHASE3_END
            done = queue.complete(
                item,
                result,
                evidence_refs=(
                    f"coder_task:{result['coder_task_id']}",
                    f"coder_job:{result['coder_job_id']}",
                ),
            )
            return {
                "ok": True,
                "state": "DONE",
                "work_id": done.id,
                "target_component": done.target_component,
                "result": done.result,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }
        except Exception as exc:
            failed = queue.fail(item, str(exc))
            return {
                "ok": False,
                "state": "FAILED",
                "work_id": failed.id,
                "error": failed.error,
                "queue_counts": queue.counts(),
                "execution_authority": "none",
            }

    adapter = SAFE_COMMANDS.get(item.target_component)
    if adapter is None:
        blocked = queue.block(
            item,
            "specialist_adapter_required",
            {
                "target_component": item.target_component,
                "action": item.action,
                "required_department_keys": list(item.department_keys),
                "intelligence_request": item.intelligence_request,
                "external_execution_performed": False,
            },
        )
        return {
            "ok": True,
            "state": "BLOCKED",
            "work_id": blocked.id,
            "target_component": blocked.target_component,
            "blocker": blocked.error,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    script, evidence_ref = adapter
    command = [
        str(root / ".venv" / "bin" / "python"),
        str(root / script),
    ]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(root)

    try:
        completed = subprocess.run(
            command,
            cwd=str(root),
            env=env,
            capture_output=True,
            text=True,
            timeout=max(10, min(int(timeout_seconds), 600)),
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        failed = queue.fail(
            item,
            f"adapter_timeout:{item.target_component}:{exc.timeout}",
        )
        return {
            "ok": False,
            "state": "FAILED",
            "work_id": failed.id,
            "error": failed.error,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    result = {
        "adapter": "safe_internal_command",
        "target_component": item.target_component,
        "command_script": script,
        "returncode": completed.returncode,
        "stdout_tail": (completed.stdout or "")[-4000:],
        "stderr_tail": (completed.stderr or "")[-4000:],
        "external_execution_performed": False,
        "commercial_authority": "none",
        "execution_authority": "none",
    }
    if completed.returncode != 0:
        failed = queue.fail(
            item,
            f"adapter_exit_{completed.returncode}",
        )
        return {
            "ok": False,
            "state": "FAILED",
            "work_id": failed.id,
            "result": result,
            "queue_counts": queue.counts(),
            "execution_authority": "none",
        }

    done = queue.complete(
        item,
        result,
        evidence_refs=(evidence_ref,),
        execution_completed=True,
    )
    return {
        "ok": True,
        "state": "DONE",
        "work_id": done.id,
        "target_component": done.target_component,
        "result_evidence_refs": list(done.result_evidence_refs),
        "queue_counts": queue.counts(),
        "execution_authority": "none",
    }



def run_one_department_work(
    repo_root: str | Path,
    *,
    worker_id: str = "department-worker",
    timeout_seconds: int = 120,
    department_key: str | None = None,
    role_scope: str | None = None,
) -> dict[str, Any]:
    """Execute existing governed work; capture evidenced reusable lessons as drafts.

    SkillForge failure must never change the canonical business result.
    """
    outcome = _run_one_department_work_impl(
        repo_root,
        worker_id=worker_id,
        timeout_seconds=timeout_seconds,
        department_key=department_key,
        role_scope=role_scope,
    )
    if outcome.get("state") != "DONE" or not outcome.get("work_id"):
        return outcome
    try:
        from empire_os.skillforge_learning import capture_completed_work
        observation = capture_completed_work(repo_root, outcome["work_id"])
    except (OSError, ValueError, TypeError, RuntimeError):
        observation = {"status": "capture_error", "approved": False}
    # Never conflate queue completion or learned candidate with skill approval.
    outcome["skillforge_observation"] = observation
    return outcome


def run_one_btmi_role_work(
    repo_root: str | Path,
    *,
    role: str,
    worker_id: str | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Run one explicitly scoped BTMI role item; no process is provisioned."""
    if role not in BTMI_ROLE_ADAPTERS:
        raise ValueError("btmi_role_adapter_not_registered")
    return _run_one_department_work_impl(
        repo_root,
        worker_id=worker_id or f"btmi:{role}",
        timeout_seconds=timeout_seconds,
        department_key="business_transformation_managed_intelligence",
        role_scope=role,
    )


def run_department_worker(
    repo_root: str | Path,
    *,
    max_items: int = 4,
    worker_id: str = "department-worker",
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    bounded = max(1, min(int(max_items), 20))
    results: list[dict[str, Any]] = []
    for _ in range(bounded):
        result = run_one_department_work(
            repo_root,
            worker_id=worker_id,
            timeout_seconds=timeout_seconds,
        )
        results.append(result)
        if result.get("state") == "IDLE":
            break
    # Reuse this existing bounded department cycle: no new worker or timer.
    # A draft proposal never conveys agent execution or commercial authority.
    skillforge_proposals: dict[str, Any] = {
        "status": "no_new_learning_observations", "approved": False,
    }
    if any(
        (row.get("skillforge_observation") or {}).get("status") == "candidate_saved"
        for row in results
    ):
        try:
            from empire_os.skillforge_proposals import refresh_skill_proposals
            proposal_result = refresh_skill_proposals(repo_root, apply=True)
            skillforge_proposals = {
                "status": "review_proposals_refreshed",
                "approved": False,
                "review_drafts_saved": proposal_result["review_drafts_saved"],
                "invalid_observations": proposal_result["invalid_observations"],
                "inventory_truncated": proposal_result["inventory_truncated"],
                "execution_authority": "none",
            }
        except (OSError, ValueError, TypeError, RuntimeError):
            # Learning must not change the canonical completion outcome.
            skillforge_proposals = {"status": "proposal_refresh_error", "approved": False}
    return {
        "skillforge_proposals": skillforge_proposals,
        "ok": all(row.get("ok") is not False for row in results),
        "processed_count": sum(
            row.get("state") not in {None, "IDLE"}
            for row in results
        ),
        "done_count": sum(row.get("state") == "DONE" for row in results),
        "blocked_count": sum(
            row.get("state") == "BLOCKED" for row in results
        ),
        "failed_count": sum(
            row.get("state") == "FAILED" for row in results
        ),
        "results": results,
        "external_execution_performed": False,
        "execution_authority": "none",
    }
