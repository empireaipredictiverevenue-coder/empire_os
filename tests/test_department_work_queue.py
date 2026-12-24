from pathlib import Path

from empire_os.department_work_queue import (
    DepartmentWorkQueue,
    DepartmentWorkStatus,
)
from empire_os.astra_department_dispatch import dispatch_executive_plan


def step(**overrides):
    row = {
        "step_id": "exec_step_abc",
        "goal_key": "complete_opportunity_evidence",
        "department_keys": ["data_quant"],
        "target_component": "predictive_intelligence",
        "action": "resolve_quant_input:probability_success",
        "authority": "observe",
        "auto_dispatch_eligible": True,
        "founder_gate_required": False,
        "intelligence_request": {
            "task": "quantitative",
            "model_pinned": False,
        },
        "memory_query": {
            "retrieval_only": True,
        },
        "evidence_refs": ["quant_missing:probability_success"],
        "success_condition": "probability remains unknown or is evidenced",
        "rationale": "missing Quant input",
    }
    row.update(overrides)
    return row


def test_queue_is_durable_deduplicated_and_atomically_claimed(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    first, created = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
        priority=90,
    )
    second, created_again = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
        priority=90,
    )
    assert created is True
    assert created_again is False
    assert first.id == second.id
    assert queue.counts()["ready"] == 1

    claimed = queue.claim_next(worker_id="worker:test")
    assert claimed is not None
    assert claimed.status is DepartmentWorkStatus.RUNNING
    assert claimed.worker_id == "worker:test"
    assert queue.claim_next(worker_id="worker:other") is None

    done = queue.complete(
        claimed,
        {"ok": True},
        evidence_refs=("result:1",),
    )
    assert done.status is DepartmentWorkStatus.DONE
    assert done.result_evidence_refs == ("result:1",)
    assert queue.counts()["done"] == 1


def test_dispatch_only_enqueues_safe_owned_steps(tmp_path):
    path = tmp_path / "runtime/astra/executive_latest.json"
    path.parent.mkdir(parents=True)
    import json
    path.write_text(json.dumps({
        "plan_id": "astra_plan_one",
        "plan": [
            step(),
            step(
                step_id="exec_step_gate",
                target_component="capital_allocator",
                department_keys=["finance_capital"],
                authority="founder_gate",
                auto_dispatch_eligible=False,
                founder_gate_required=True,
            ),
            step(
                step_id="exec_step_unowned",
                department_keys=[],
            ),
        ],
    }))

    result = dispatch_executive_plan(tmp_path)
    assert result["queued_count"] == 1
    assert result["authority_blocked_count"] == 1
    assert result["unowned_count"] == 1
    assert result["external_execution_performed"] is False
    assert result["execution_authority"] == "none"

    second = dispatch_executive_plan(tmp_path)
    assert second["queued_count"] == 0
    assert second["existing_count"] == 1


def test_queue_reopens_only_explicit_obsolete_blocker(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    work, _ = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
    )
    claimed = queue.claim_next(worker_id="worker:test")
    assert claimed is not None
    queue.block(claimed, "specialist_adapter_required")
    assert queue.counts()["blocked"] == 1

    reopened, created = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
        reopen_blocked_reasons=("specialist_adapter_required",),
    )
    assert created is True
    assert reopened.status is DepartmentWorkStatus.READY
    assert queue.counts()["ready"] == 1
    assert queue.counts()["blocked"] == 0


def test_queue_does_not_reopen_real_evidence_blocker(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    _, _ = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
    )
    claimed = queue.claim_next(worker_id="worker:test")
    assert claimed is not None
    queue.block(
        claimed,
        "insufficient_verified_outcome_cohort",
    )

    existing, created = queue.enqueue_step(
        plan_id="astra_plan_one",
        step=step(),
        reopen_blocked_reasons=("specialist_adapter_required",),
    )
    assert created is False
    assert existing.status is DepartmentWorkStatus.BLOCKED
    assert existing.error == "insufficient_verified_outcome_cohort"
    assert queue.counts()["blocked"] == 1


def test_stale_department_lease_is_extended_while_execution_lease_active(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    queue = DepartmentWorkQueue(tmp_path)
    work, _ = queue.enqueue_step(
        plan_id="astra_plan_execution_lease",
        step=step(step_id="exec_step_execution_lease"),
    )
    claimed = queue.claim_next(worker_id="worker:test", lease_seconds=60)
    running_path = queue.running / f"{claimed.id}.json"
    packet = json.loads(running_path.read_text())
    packet["lease_expires_at"] = (
        datetime.now(timezone.utc) - timedelta(seconds=5)
    ).isoformat()
    running_path.write_text(json.dumps(packet))

    leases = tmp_path / "runtime/execution_plane/leases.json"
    leases.parent.mkdir(parents=True, exist_ok=True)
    execution_expiry = datetime.now(timezone.utc) + timedelta(minutes=10)
    leases.write_text(json.dumps([{
        "lease_id": "exec_lease_test",
        "job_id": claimed.id,
        "owner": "empire_coder",
        "resources": ["path:test"],
        "expires_at": execution_expiry.isoformat(),
    }]))

    recovered = queue.recover_stale()
    assert recovered == []
    assert queue.counts()["running"] == 1
    refreshed = queue._load(running_path)
    assert refreshed.status is DepartmentWorkStatus.RUNNING
    assert datetime.fromisoformat(refreshed.lease_expires_at) >= execution_expiry


def test_btmi_role_binding_survives_enqueue_and_requires_exact_role_scope(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    binding = {
        "status": "UNIQUE_DECLARED_SCOPE_MATCH",
        "department_key": "business_transformation_managed_intelligence",
        "role": "business_diagnostics",
        "allowed_components": [
            "opportunity_factory", "identity_enrichment", "revenue_pulse",
        ],
        "operating_mode": "OBSERVE",
        "execution_authority": "none",
        "worker_instance_proven": False,
        "credentials_proven": False,
    }
    item, created = queue.enqueue_step(
        plan_id="astra_btmi_role_plan",
        step={
            "step_id": "exec_step_btmi_diagnostics",
            "goal_key": "diagnose_customer",
            "department_keys": ["business_transformation_managed_intelligence", "sales_revenue"],
            "target_component": "identity_enrichment",
            "action": "review_identity_evidence",
            "authority": "observe",
            "btmi_role_binding": binding,
        },
    )
    assert created is True
    assert item.btmi_role_binding == binding
    assert queue.claim_next(worker_id="generic_worker") is None
    assert queue.claim_next(
        worker_id="wrong_btmi_role",
        department_key="business_transformation_managed_intelligence",
        allowed_components=("identity_enrichment",),
        role_scope="managed_services",
    ) is None
    claimed = queue.claim_next(
        worker_id="btmi_diagnostics",
        department_key="business_transformation_managed_intelligence",
        allowed_components=("identity_enrichment",),
        role_scope="business_diagnostics",
    )
    assert claimed is not None
    assert claimed.btmi_role_binding["execution_authority"] == "none"


def test_ambiguous_btmi_role_binding_cannot_be_claimed_by_any_role(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    queue.enqueue_step(
        plan_id="astra_btmi_ambiguous_plan",
        step={
            "step_id": "exec_step_btmi_ambiguous",
            "goal_key": "transform_customer",
            "department_keys": ["business_transformation_managed_intelligence"],
            "target_component": "fulfilment_readiness",
            "action": "review_fulfilment",
            "authority": "observe",
            "btmi_role_binding": {
                "status": "AMBIGUOUS_ROLE_SCOPE",
                "department_key": "business_transformation_managed_intelligence",
                "candidate_roles": [
                    "transformation_programme", "managed_services", "service_quality",
                ],
                "role": None,
                "execution_authority": "none",
                "worker_instance_proven": False,
                "credentials_proven": False,
            },
        },
    )
    assert queue.claim_next(
        worker_id="btmi_managed",
        department_key="business_transformation_managed_intelligence",
        allowed_components=("fulfilment_readiness",),
        role_scope="managed_services",
    ) is None
    assert queue.counts()["ready"] == 1


def test_btmi_queue_rejects_forged_role_component_allowlist(tmp_path):
    from empire_os.department_work_queue import DepartmentWorkQueueError
    queue = DepartmentWorkQueue(tmp_path)
    with pytest.raises(DepartmentWorkQueueError, match="btmi_role_binding_not_canonical"):
        queue.enqueue_step(
            plan_id="astra_btmi_forged_plan",
            step={
                "step_id": "exec_step_btmi_forged",
                "goal_key": "diagnose_customer",
                "department_keys": ["business_transformation_managed_intelligence"],
                "target_component": "identity_enrichment",
                "action": "review_identity_evidence",
                "authority": "observe",
                "btmi_role_binding": {
                    "status": "UNIQUE_DECLARED_SCOPE_MATCH",
                    "department_key": "business_transformation_managed_intelligence",
                    "role": "business_diagnostics",
                    "allowed_components": ["identity_enrichment", "payment_writer"],
                    "operating_mode": "OBSERVE",
                    "execution_authority": "none",
                    "worker_instance_proven": False,
                    "credentials_proven": False,
                },
            },
        )
