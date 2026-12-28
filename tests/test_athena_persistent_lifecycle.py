from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import json
import shutil
import subprocess
import sys

import pytest

from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.agi_memory import build_memory_query
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.cognitive_stage_leases import STAGE_PLAN
from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunNotFound,
    CognitiveRunRecoveryRequired,
    CognitiveRunRetired,
    CognitiveRunStoreError,
    FileCognitiveRunStore,
)
from empire_os.experience_memory import (
    ACCEPTANCE_RECEIPT_SCHEMA,
    acceptance_binding_digest,
    load_verified_experiences,
    record_experience_candidate,
    record_run_experience,
)
from empire_os.memory_retrieval import retrieve_memory
import empire_os.cognitive_planner as cognitive_planner_module
import empire_os.experience_memory as experience_memory
import empire_os.memory_retrieval as memory_retrieval_module
from empire_os.model_inference import ModelInferenceService


EVAL = "2026-12-28T12:00:00Z"
EVAL_LATER = "2026-12-28T12:10:00Z"
EVAL_DT = datetime(2026, 12, 28, 12, 0, tzinfo=timezone.utc)
TASK_KEY = "task_" + "a" * 24


def make_task(task_id="athena-persistent-1", **overrides):
    kwargs = {
        "task_id": task_id,
        "objective": "Assess supplied evidence and plan a bounded report.",
        "problem_statement": "Create a safe next-step plan from supplied evidence.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["verification", "acoustics"],
        "evidence_refs": ["evidence:brief:1"],
        "data_refs": ["media:audio:1"],
        "sensory_evidence_refs": ["media:audio:1"],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["grounded assessment"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text", "audio"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option(
    option_id="opt-review",
    *,
    verification_target=None,
    **overrides,
):
    s1 = {
        "step_id": "s1",
        "description": "Review supplied evidence.",
        "depends_on": [],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["media:audio:1"],
        "produces": [],
        "side_effect_class": "none",
    }
    s2 = {
        "step_id": "s2",
        "description": "Prepare the assessment report.",
        "depends_on": ["s1"],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["evidence:brief:1"],
        "produces": ["assessment report"],
        "side_effect_class": "none",
    }
    s3 = {
        "step_id": "s3",
        "description": "Check the assessment against constraints.",
        "depends_on": ["s1"],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["evidence:brief:1"],
        "produces": [],
        "side_effect_class": "none",
    }
    if verification_target is not None:
        s2["verification_target"] = verification_target
    base = {
        "option_id": option_id,
        "summary": "Review grounded evidence and prepare an assessment report.",
        "rationale": "Uses only grounded evidence in reversible internal steps.",
        "reversible": True,
        "risk_score": 0.2,
        "expected_value_cents": 1000,
        "expected_cost_cents": 100,
        "required_authority_mode": "OBSERVE",
        "side_effect_class": "none",
        "required_capabilities": ["evidence.read"],
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "stop_conditions": ["stop if evidence is missing or conflicting"],
        "evidence_refs": ["evidence:brief:1", "media:audio:1"],
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [s1, s2, s3],
    }
    base.update(overrides)
    return base


def make_options(*, verification_target=None):
    return [
        make_option(verification_target=verification_target),
        make_option(
            "opt-alt",
            risk_score=0.4,
            expected_value_cents=900,
            expected_cost_cents=200,
        ),
    ]


def observation():
    return {
        "observation_id": "obs:persistent:1",
        "modality": "text",
        "source_id": "brief:1",
        "subject_ref": "asset:alpha",
        "predicate": "status",
        "value": "nominal",
        "confidence": 0.8,
        "observed_at": EVAL,
        "evidence_ref": "evidence:brief:1",
    }


def verification_snapshot():
    job_id = "coder_job_" + "c" * 32
    report_hash = "d" * 64
    summary = {
        "schema_version": "empire.coder-verification-summary.v1",
        "job_id": job_id,
        "job_status": "COMPLETED",
        "job_updated_at": EVAL_DT.isoformat(),
        "verdict": "PASS",
        "check_count": 3,
        "passed_check_count": 3,
        "failed_check_names": [],
        "warning_count": 0,
        "verification_commands_present": True,
        "substantive_validation_present": True,
        "tests": ["tests/test_sample.py"],
        "report_sha256": report_hash,
        "evidence_ref": f"coder_job:{job_id}:verification:{report_hash}",
        "record_authenticity_verified": False,
        "production_outcome_verified": False,
        "execution_authority": "none",
    }
    return {
        "schema_version": "empire.completion-task-monitor.v1",
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": EVAL_DT.isoformat(),
        "source_age_seconds": 0,
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "automatic_checklist_mutation_allowed": False,
        "external_execution_performed": False,
        "checklist": {
            "checked_done_is_not_independent_production_proof": True,
        },
        "items": [{
            "task_key": TASK_KEY,
            "item_id": "check_" + "e" * 16,
            "state": "NEEDS_LIVE_PROOF",
            "verification_job_id": job_id,
            "verification_result_summary": summary,
        }],
    }


class TestAcceptanceVerifier:
    """Deterministic test-fixture acceptance verifier; production default is fail-closed."""

    source = "test_fixture"
    test_only = True
    verifier_id = "test_fixture_acceptance_verifier_v1"
    acceptance_authority = "test_fixture_acceptance_owner"

    def verify_acceptance(self, receipt, *, binding_digest, tenant_id):
        valid = (
            receipt.get("schema_version") == ACCEPTANCE_RECEIPT_SCHEMA
            and receipt.get("tenant_id") == tenant_id
            and receipt.get("accepted") is True
            and receipt.get("execution_authority") == "none"
            and receipt.get("binding_digest") == binding_digest
            and receipt.get("verifier_id") == self.verifier_id
            and receipt.get("authority_owner") == self.acceptance_authority
            and isinstance(receipt.get("receipt_id"), str)
            and bool(receipt["receipt_id"].strip())
            and isinstance(receipt.get("task_id"), str)
            and bool(receipt["task_id"].strip())
            and isinstance(receipt.get("cognitive_run_id"), str)
            and bool(receipt["cognitive_run_id"].strip())
            and isinstance(receipt.get("checkpoint_version"), int)
            and isinstance(receipt.get("checkpoint_digest"), str)
            and len(receipt["checkpoint_digest"]) == 64
            and isinstance(receipt.get("outcome_ref"), str)
            and isinstance(receipt.get("outcome_status"), str)
            and isinstance(receipt.get("acceptance_ref"), str)
            and bool(receipt["acceptance_ref"].strip())
        )
        return {
            "verified": valid,
            "authority_owner": receipt.get("authority_owner"),
            "acceptance_authority": self.acceptance_authority,
            "verifier_id": self.verifier_id,
            "acceptance_ref": receipt.get("acceptance_ref"),
            "source": self.source,
            "receipt_authenticity_verified": valid,
            "checked_at": receipt.get("issued_at"),
        }


def set_acceptance_context(
    monkeypatch,
    *,
    use_verifier=True,
    now=EVAL,
    environment=None,
):
    context = {
        "verifier": TestAcceptanceVerifier() if use_verifier else None,
        "environment": environment or ("test" if use_verifier else "production"),
        "now": now,
    }
    monkeypatch.setattr(
        experience_memory,
        "_resolve_acceptance_context",
        lambda: context,
    )


def acceptance_receipt_for(
    record,
    *,
    tenant_id,
    outcome_ref,
    outcome_status,
):
    plan = record.get("plan") or {}
    decision = record.get("decision")
    durable = record.get("durable_checkpoint") or {}
    binding = acceptance_binding_digest(
        tenant_id=tenant_id,
        task_id=record["task_id"],
        plan_digest=plan.get("plan_digest"),
        outcome_ref=outcome_ref,
        outcome_status=outcome_status,
        decision=decision,
        cognitive_run_id=durable.get("cognitive_run_id"),
        checkpoint_version=durable.get("checkpoint_version"),
        checkpoint_digest=durable.get("checkpoint_digest"),
    )
    return {
        "schema_version": ACCEPTANCE_RECEIPT_SCHEMA,
        "tenant_id": tenant_id,
        "task_id": record["task_id"],
        "cognitive_run_id": durable.get("cognitive_run_id"),
        "checkpoint_version": durable.get("checkpoint_version"),
        "checkpoint_digest": durable.get("checkpoint_digest"),
        "outcome_ref": outcome_ref,
        "outcome_status": outcome_status,
        "accepted": True,
        "authority_owner": "test_fixture_acceptance_owner",
        "verifier_id": "test_fixture_acceptance_verifier_v1",
        "receipt_id": f"fixture-receipt:{binding[:24]}",
        "acceptance_ref": f"fixture-acceptance:{binding[:16]}",
        "binding_digest": binding,
        "issued_at": EVAL,
        "expires_at": EVAL_LATER,
        "execution_authority": "none",
    }


def start_run(tmp_path, *, tenant_id="tenant-a", key="run-one", task_id="athena-persistent-1"):
    store = FileCognitiveRunStore(repo_root=tmp_path)
    record = run_cognitive_engine(
        task_packet=make_task(task_id=task_id),
        evaluated_at=EVAL,
        run_store=store,
        tenant_id=tenant_id,
        request_idempotency_key=key,
    )
    return store, record


def owner_verified_record(
    tmp_path,
    *,
    tenant_id="tenant-a",
    task_id="athena-persistent-1",
    run_store=None,
    evaluated_at=EVAL,
    observations_for_run=True,
):
    return run_cognitive_engine(
        task_packet=make_task(task_id=task_id),
        options=make_options(
            verification_target={"kind": "completion_task", "task_key": TASK_KEY}
        ),
        observations=[observation()] if observations_for_run else (),
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        memory_source="owners",
        memory_tenant_id=tenant_id,
        verification_evidence_source="owners",
        completion_snapshot=verification_snapshot(),
        evaluated_at=evaluated_at,
        run_store=run_store,
        tenant_id=tenant_id if run_store is not None else None,
    )


def outcome_query(
    task_id,
    *,
    memory_types=("outcome_conditioned",),
    entity_refs=(),
    topic_keys=(),
):
    query = build_memory_query(
        task_type="planning",
        task_id=task_id,
        entity_refs=list(entity_refs),
        topic_keys=list(topic_keys),
        max_items_per_type=20,
    )
    query["memory_types"] = list(memory_types)
    return query


RUN_VERSION = len(STAGE_PLAN) + 2
TWO_RUN_VERSIONS = 2 * RUN_VERSION


def test_01_persistent_cognitive_run_recovers_after_service_restart(tmp_path):
    store = FileCognitiveRunStore(repo_root=tmp_path)
    first = run_cognitive_engine(
        task_packet=make_task(),
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="run-one",
    )
    assert first["status"] == "AWAITING_INPUT"
    assert first["persistence_performed"] is True
    assert first["execution_authority"] == "none"
    assert first["execution_ready"] is False
    reference = first["durable_checkpoint"]
    run_id = reference["cognitive_run_id"]
    assert run_id.startswith("athena-crun:")
    assert reference["checkpoint_version"] == RUN_VERSION
    assert reference["lifecycle_state"] == "ACTIVE"

    second = run_cognitive_engine(
        options=make_options(
            verification_target={"kind": "completion_task", "task_key": TASK_KEY}
        ),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        memory_source="owners",
        memory_tenant_id="tenant-a",
        verification_evidence_source="owners",
        completion_snapshot=verification_snapshot(),
        previous_run_state=first,
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
    )
    assert second["run_revision"] == 2
    assert second["status"] == "PENDING_APPROVAL_REVIEW"
    assert second["persistence_performed"] is True
    assert second["durable_checkpoint"]["checkpoint_version"] == TWO_RUN_VERSIONS
    assert second["durable_checkpoint"]["lifecycle_state"] == "PENDING_APPROVAL"
    assert second["execution_authority"] == "none"
    assert second["approval_granted"] is False

    reopened = FileCognitiveRunStore(repo_root=tmp_path)
    recovered = reopened.resume_state(run_id, "tenant-a")
    assert recovered["checkpoint_version"] == TWO_RUN_VERSIONS
    assert recovered["recovery_required"] is False
    assert recovered["can_resume"] is True
    assert recovered["lifecycle_state"] == "PENDING_APPROVAL"
    cross_process = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import json, sys; "
                "from empire_os.cognitive_run_store import FileCognitiveRunStore; "
                "store = FileCognitiveRunStore(repo_root=sys.argv[1]); "
                "state = store.resume_state(sys.argv[2], sys.argv[3]); "
                "print(json.dumps({'version': state['checkpoint_version'], "
                "'digest': state['checkpoint_digest'], "
                "'lifecycle': state['lifecycle_state']}))"
            ),
            str(tmp_path),
            run_id,
            "tenant-a",
        ],
        check=True,
        capture_output=True,
        stdin=subprocess.DEVNULL,
        text=True,
        timeout=60,
    )
    external_state = json.loads(cross_process.stdout.strip())
    assert external_state == {
        "version": TWO_RUN_VERSIONS,
        "digest": recovered["checkpoint_digest"],
        "lifecycle": "PENDING_APPROVAL",
    }
    recovered_record = recovered["engine_record"]
    assert recovered_record["run_revision"] == 2
    assert recovered_record["run_lineage"] == [first["run_id"], second["run_id"]]
    assert recovered_record["task_id"] == "athena-persistent-1"
    assert recovered_record["durable_checkpoint"]["checkpoint_version"] == TWO_RUN_VERSIONS
    assert recovered_record["durable_checkpoint"]["checkpoint_digest"] == (
        second["durable_checkpoint"]["checkpoint_digest"]
    )

    v1 = reopened.load_checkpoint(run_id, "tenant-a", 1)
    v2 = reopened.load_checkpoint(run_id, "tenant-a", 2)
    assert v1["checkpoint_version"] == 1
    assert v1["engine_record"]["status"] == "IN_PROGRESS"
    assert v2["previous_checkpoint_digest"] == v1["checkpoint_digest"]
    assert v1["lifecycle_history"][0]["event"] == "RUN_INITIALIZED"
    assert v1["stage_history"] == []
    assert v2["lifecycle_history"][-1]["event"] == "STAGE_CHECKPOINT_RECORDED"
    assert v2["lifecycle_history"][-1]["stage"] == "intake"
    assert v2["stage_history"] == []
    first_final = reopened.load_checkpoint(run_id, "tenant-a", RUN_VERSION)
    assert first_final["lifecycle_history"][-1]["event"] == "ENGINE_RECORD_CHECKPOINTED"
    assert [
        row["event"] for row in first_final["lifecycle_history"][1:-1]
    ] == ["STAGE_CHECKPOINT_RECORDED"] * len(STAGE_PLAN)
    assert len(first_final["stage_history"]) == len(STAGE_PLAN)
    second_final = reopened.load_checkpoint(run_id, "tenant-a", TWO_RUN_VERSIONS)
    stage_history = second_final["stage_history"]
    assert len(stage_history) == 2 * len(STAGE_PLAN)
    assert any(
        row["stage"] == "option_deliberation" and row["status"] == "AWAITING_INPUT"
        for row in stage_history
    )
    assert any(
        row["stage"] == "decision"
        and row["status"] == "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
        for row in stage_history
    )
    assert second_final["lifecycle_history"][-1]["event"] == "ENGINE_RECORD_CHECKPOINTED"
    listing = reopened.list_runs("tenant-a")
    assert listing["invalid_count"] == 0
    assert len(listing["runs"]) == 1
    assert listing["runs"][0]["cognitive_run_id"] == run_id
    assert listing["runs"][0]["checkpoint_version"] == TWO_RUN_VERSIONS

    retired = reopened.retire_run(
        run_id, "tenant-a", TWO_RUN_VERSIONS, reason="test_retention"
    )
    assert retired["checkpoint"]["lifecycle_state"] == "RETIRED"
    after_retire = reopened.resume_state(run_id, "tenant-a")
    assert after_retire["can_resume"] is False
    assert after_retire["required_action"] == "run_retired"
    with pytest.raises(CognitiveRunRetired, match="cognitive_run_retired"):
        run_cognitive_engine(
            options=make_options(),
            granted_capabilities=["evidence.read"],
            previous_run_state=recovered_record,
            evaluated_at=EVAL_LATER,
            run_store=reopened,
            tenant_id="tenant-a",
        )


def test_02_idempotent_continuation_does_not_duplicate_stages(tmp_path):
    store, first = start_run(tmp_path, key="idem-one")
    replay_first = run_cognitive_engine(
        task_packet=make_task(),
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="idem-one",
    )
    assert replay_first["durable_checkpoint"]["checkpoint_version"] == RUN_VERSION
    assert replay_first["durable_checkpoint"]["created"] is False
    assert replay_first["durable_checkpoint"]["idempotent_replay"] is True

    continuation = dict(
        options=make_options(
            verification_target={"kind": "completion_task", "task_key": TASK_KEY}
        ),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        specialist_source="owners",
        memory_source="owners",
        memory_tenant_id="tenant-a",
        verification_evidence_source="owners",
        completion_snapshot=verification_snapshot(),
        previous_run_state=first,
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
    )
    second = run_cognitive_engine(**continuation)
    assert second["durable_checkpoint"]["checkpoint_version"] == TWO_RUN_VERSIONS
    assert second["durable_checkpoint"]["created"] is True
    assert second["durable_checkpoint"]["idempotent_replay"] is False
    run_id = first["durable_checkpoint"]["cognitive_run_id"]
    before = store.load_latest(run_id, "tenant-a")
    before_stage_count = len(before["stage_history"])
    before_lifecycle_count = len(before["lifecycle_history"])

    repeated = run_cognitive_engine(**continuation)
    after = store.load_latest(run_id, "tenant-a")
    assert repeated["durable_checkpoint"]["checkpoint_version"] == TWO_RUN_VERSIONS
    assert repeated["durable_checkpoint"]["created"] is False
    assert repeated["durable_checkpoint"]["idempotent_replay"] is True
    assert repeated["durable_checkpoint"]["checkpoint_digest"] == (
        second["durable_checkpoint"]["checkpoint_digest"]
    )
    assert after["checkpoint_version"] == TWO_RUN_VERSIONS
    assert len(after["stage_history"]) == before_stage_count
    assert len(after["lifecycle_history"]) == before_lifecycle_count
    assert after["engine_run_revision"] == 2
    assert after["engine_record"]["run_lineage"] == [
        first["run_id"],
        second["run_id"],
    ]
    run_dir = store._run_dir("tenant-a", run_id)
    version_files = sorted(
        path.name for path in run_dir.iterdir() if path.name.startswith("v")
    )
    assert version_files == [
        f"v{index:06d}.json" for index in range(1, TWO_RUN_VERSIONS + 1)
    ]
    completed_decision_rows = [
        row
        for row in after["stage_history"]
        if row["run_revision"] == 2 and row["stage"] == "decision"
    ]
    assert len(completed_decision_rows) == 1

    wall_first = run_cognitive_engine(
        task_packet=make_task(task_id="athena-idem-wallclock"),
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="wallclock-key",
    )
    wall_replay = run_cognitive_engine(
        task_packet=make_task(task_id="athena-idem-wallclock"),
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="wallclock-key",
    )
    assert wall_replay["durable_checkpoint"]["created"] is False
    assert wall_replay["durable_checkpoint"]["idempotent_replay"] is True
    assert wall_replay["durable_checkpoint"]["checkpoint_version"] == RUN_VERSION
    assert wall_replay["durable_checkpoint"]["cognitive_run_id"] == (
        wall_first["durable_checkpoint"]["cognitive_run_id"]
    )


def test_03_concurrent_competing_updates_reject_stale_writer(tmp_path):
    store, first = start_run(tmp_path, key="race-one")
    run_id = first["durable_checkpoint"]["cognitive_run_id"]

    def continue_at(timestamp):
        return run_cognitive_engine(
            options=make_options(),
            granted_capabilities=["evidence.read"],
            previous_run_state=first,
            evaluated_at=timestamp,
            run_store=store,
            tenant_id="tenant-a",
        )

    results = []
    conflicts = []
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(continue_at, EVAL), pool.submit(continue_at, EVAL_LATER)]
        for future in futures:
            try:
                results.append(future.result())
            except CognitiveRunConflict as exc:
                conflicts.append(str(exc))
    assert len(results) == 1
    assert len(conflicts) == 1
    assert conflicts[0] in {
        "checkpoint_version_conflict",
        "stale_checkpoint_version",
        "provisional_run_requires_recovery",
    }
    latest = store.load_latest(run_id, "tenant-a")
    winner = results[0]
    assert latest["checkpoint_version"] == TWO_RUN_VERSIONS
    assert latest["engine_run_revision"] == 2
    assert latest["checkpoint_digest"] == (
        winner["durable_checkpoint"]["checkpoint_digest"]
    )
    assert latest["engine_record"]["generated_at"] == winner["generated_at"]
    v1 = store.load_checkpoint(run_id, "tenant-a", 1)
    assert v1["checkpoint_version"] == 1
    assert v1["engine_record"]["run_revision"] == 1

    winner_time = datetime.fromisoformat(
        winner["generated_at"].replace("Z", "+00:00")
    )
    stale_eval = EVAL if winner_time.minute == 10 else EVAL_LATER
    stale = dict(
        options=make_options(),
        granted_capabilities=["evidence.read"],
        previous_run_state=first,
        evaluated_at=stale_eval,
        run_store=store,
        tenant_id="tenant-a",
    )
    with pytest.raises(
        CognitiveRunConflict,
        match="stale_checkpoint_version|checkpoint_version_conflict|provisional_run_requires_recovery",
    ):
        run_cognitive_engine(**stale)
    assert store.load_latest(run_id, "tenant-a")["checkpoint_version"] == TWO_RUN_VERSIONS


def test_04_interrupted_stage_requires_explicit_reconciliation(tmp_path):
    store, first = start_run(tmp_path, key="interrupt-one")
    run_id = first["durable_checkpoint"]["cognitive_run_id"]
    interrupted = store.mark_interrupted(
        run_id,
        "tenant-a",
        RUN_VERSION,
        stage="option_deliberation",
        reason="process_interrupted",
        recorded_at=EVAL,
    )
    assert interrupted["checkpoint"]["checkpoint_version"] == RUN_VERSION + 1
    assert interrupted["checkpoint"]["lifecycle_state"] == "RECOVERY_REQUIRED"
    recovery = interrupted["checkpoint"]["recovery_state"]
    assert recovery["state"] == "RECONCILIATION_REQUIRED"
    assert recovery["interrupted_stage"] == "option_deliberation"
    assert recovery["stage_completion_known"] is False
    pending = store.resume_state(run_id, "tenant-a")
    assert pending["recovery_required"] is True
    assert pending["can_resume"] is False
    assert pending["required_action"] == "reconcile_interrupted_stage"
    v1 = store.load_checkpoint(run_id, "tenant-a", RUN_VERSION)
    v2 = store.load_checkpoint(run_id, "tenant-a", RUN_VERSION + 1)
    assert v2["stage_history"] == v1["stage_history"]
    assert pending["engine_record"]["stages"] == v1["engine_record"]["stages"]
    assert any(
        row["stage"] == "option_deliberation"
        and row["status"] == "AWAITING_INPUT"
        for row in pending["engine_record"]["stages"]
    )

    with pytest.raises(
        CognitiveRunRecoveryRequired, match="cognitive_run_recovery_required"
    ):
        run_cognitive_engine(
            options=make_options(),
            granted_capabilities=["evidence.read"],
            previous_run_state=pending["engine_record"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
        )

    reconciled = store.reconcile_interrupted(
        run_id,
        "tenant-a",
        RUN_VERSION + 1,
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:check:1",
        stage="option_deliberation",
        recorded_at=EVAL,
    )
    assert reconciled["checkpoint"]["checkpoint_version"] == RUN_VERSION + 2
    assert reconciled["checkpoint"]["lifecycle_state"] == "ACTIVE"
    reconciled_state = reconciled["checkpoint"]["recovery_state"]
    assert reconciled_state["state"] == "RECONCILED"
    assert reconciled_state["stage_completion_known"] is True
    assert reconciled_state["stage_completed"] is False
    assert reconciled_state["evidence_ref"] == "recovery:check:1"
    ready = store.resume_state(run_id, "tenant-a")
    assert ready["recovery_required"] is False
    assert ready["can_resume"] is True
    events = [
        row["event"] for row in store.load_latest(run_id, "tenant-a")["lifecycle_history"]
    ]
    assert len(events) == RUN_VERSION + 2
    assert ready["lifecycle_history_count"] == RUN_VERSION + 2
    assert events[-3:] == [
        "ENGINE_RECORD_CHECKPOINTED",
        "STAGE_INTERRUPTED",
        "INTERRUPTION_RECONCILED",
    ]
    assert events[0] == "RUN_INITIALIZED"
    assert events[1:RUN_VERSION - 1] == [
        "STAGE_CHECKPOINT_RECORDED"
    ] * len(STAGE_PLAN)

    continued = run_cognitive_engine(
        options=make_options(),
        granted_capabilities=["evidence.read"],
        previous_run_state=ready["engine_record"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
    )
    assert continued["run_revision"] == 2
    assert (
        continued["durable_checkpoint"]["checkpoint_version"]
        == RUN_VERSION + 2 + RUN_VERSION
    )
    assert continued["durable_checkpoint"]["lifecycle_state"] == "ACTIVE"
    assert continued["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    latest = store.load_latest(run_id, "tenant-a")
    revision_one_rows = [
        row for row in latest["stage_history"] if row["run_revision"] == 1
    ]
    assert revision_one_rows == v1["stage_history"]
    assert any(
        row["run_revision"] == 2 and row["stage"] == "planning"
        for row in latest["stage_history"]
    )


def test_05_unverified_evidence_cannot_enter_trusted_experience(tmp_path):
    store = FileCognitiveRunStore(repo_root=tmp_path)
    unverified_record = run_cognitive_engine(
        task_packet=make_task(task_id="athena-unverified-1"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="unverified-one",
    )
    assert unverified_record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    result = record_run_experience(
        unverified_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:unverified-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Unverified completion claim must not become trusted experience.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
    )
    experience = result["experience"]
    assert experience["state"] == "REJECTED"
    assert experience["trusted_for_retrieval"] is False
    assert result["trusted_for_retrieval"] is False
    assert "unverified_evidence_cannot_enter_trusted_experience" in (
        experience["blockers"]
    )
    states = [row["state"] for row in experience["lifecycle_trace"]]
    assert "INDEPENDENTLY_VERIFIED" not in states
    assert "ACCEPTED" not in states
    assert experience["outcome"]["outcome_verified_by_owner"] is False
    assert experience["acceptance"]["acceptance_status"].startswith("NOT_ACCEPTED")

    direct = record_experience_candidate(
        {
            "tenant_id": "tenant-a",
            "task_id": "athena-unverified-1",
            "objective": unverified_record["objective"],
            "lesson": "Caller assertion without owner evidence.",
            "plan_digest": unverified_record["plan"]["plan_digest"],
            "outcome_ref": "outcome:unverified-direct",
            "outcome_status": "VERIFIED_SUCCESS",
            "evidence_refs": ["caller:unverified"],
            "decision": None,
        },
        repo_root=tmp_path,
        recorded_at=EVAL,
    )
    assert direct["experience"]["state"] == "REJECTED"
    assert direct["trusted_for_retrieval"] is False

    ledger = load_verified_experiences(tmp_path, tenant_id="tenant-a")
    assert ledger["status"] == "AVAILABLE"
    assert ledger["trusted_count"] == 0
    assert ledger["excluded_count"] == 2
    retrieval = retrieve_memory(
        outcome_query("athena-unverified-1", entity_refs=["athena-unverified-1"]),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL,
    )
    assert retrieval["item_count"] == 0
    assert retrieval["rejected_count"] >= 1
    blockers = {
        blocker
        for row in retrieval["rejections"]
        for blocker in row["blockers"]
    }
    assert "unverified_evidence_cannot_enter_trusted_experience" in blockers


def test_06_authoritative_owner_outcome_preserves_provenance_and_acceptance(tmp_path, monkeypatch):
    set_acceptance_context(monkeypatch)
    store = FileCognitiveRunStore(repo_root=tmp_path)
    record = owner_verified_record(
        tmp_path,
        task_id="athena-authoritative-1",
        run_store=store,
    )
    assert record["decision"]["decision_state"] == (
        "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    target = record["decision"]["owner_verification_evidence_collection"][
        "targets"
    ][0]
    owner_ref = target["evidence_ref"]
    assert owner_ref.startswith("coder_job:coder_job_")
    verifier = TestAcceptanceVerifier()
    receipt = acceptance_receipt_for(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
    )
    result = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson=(
            "Owner-collected verification evidence recorded before approval; "
            "keep execution approval pending."
        ),
        repo_root=tmp_path,
        recorded_at=EVAL,
        model_confidence=0.94,
        run_store=store,
        acceptance_receipt=receipt,
    )
    experience = result["experience"]
    assert experience["state"] == "ACCEPTED"
    assert experience["trusted_for_retrieval"] is True
    assert result["trusted_for_retrieval"] is True
    assert result["memory_write_performed"] is False
    assert result["execution_approval_granted"] is False
    assert result["execution_authority"] == "none"
    assert experience["execution_authority"] == "none"
    assert experience["execution_approval_granted"] is False
    assert experience["outcome"]["outcome_ref"] == owner_ref
    assert experience["outcome"]["outcome_verified_by_owner"] is True
    assert experience["outcome"]["outcome_authoritatively_accepted"] is True
    assert experience["provenance"]["verification_evidence_source"] == "owners"
    assert experience["provenance"]["decision_state"] == (
        "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
    )
    assert experience["provenance"]["owner_collected_evidence_count"] == 1
    assert owner_ref in experience["provenance"]["evidence_refs"]
    assert experience["provenance"]["decision_digest"]
    assert experience["provenance"]["source_cognitive_run_id"] == (
        record["durable_checkpoint"]["cognitive_run_id"]
    )
    assert experience["provenance"]["source_engine_run_id"] == record["run_id"]
    assert experience["acceptance"]["acceptance_status"] == (
        "ACCEPTED_FOR_LEARNING_CORPUS"
    )
    assert experience["acceptance"]["execution_approval_granted"] is False
    assert experience["acceptance"]["learning_use_only"] is True
    assert experience["acceptance"]["acceptance_authenticated"] is True
    assert experience["acceptance"]["acceptance_authentication_source"] == (
        "test_fixture"
    )
    assert experience["acceptance"]["accepted_by"] == (
        "test_fixture_acceptance_owner"
    )
    assert experience["acceptance"]["acceptance_ref"] == receipt["acceptance_ref"]
    assert experience["acceptance"]["owner_record_authenticated"] is False
    assert experience["provenance"]["run_checkpoint"]["verified"] is True
    assert experience["provenance"]["run_checkpoint"]["tenant_id"] == "tenant-a"
    assert experience["quality"]["model_confidence"] == 0.94
    assert experience["quality"]["model_confidence_is_truth"] is False
    assert experience["quality"]["calibration_verified"] is False
    states = [row["state"] for row in experience["lifecycle_trace"]]
    assert states == [
        "PROPOSED_HYPOTHESIS",
        "MODEL_ASSESSED",
        "OWNER_REVIEWED_EVIDENCE",
        "INDEPENDENTLY_VERIFIED",
        "ACCEPTED",
    ]
    assert record["decision"]["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert record["approval_granted"] is False
    assert record["execution_ready"] is False

    tenant_dir = tmp_path / "runtime/athena/verified_experience"
    tenant_dirs = list(tenant_dir.iterdir())
    assert len(tenant_dirs) == 1
    saved = tenant_dirs[0] / f"{experience['experience_id']}.json"
    raw = saved.read_bytes()
    persisted = json.loads(raw.decode("utf-8"))
    assert persisted["experience_id"] == experience["experience_id"]
    assert persisted["state"] == "ACCEPTED"
    assert sha256(raw).hexdigest()
    production_ledger = load_verified_experiences(tmp_path, tenant_id="tenant-a")
    assert production_ledger["trusted_count"] == 0
    ledger = load_verified_experiences(
        tmp_path, tenant_id="tenant-a", allow_test_acceptance=True
    )
    assert ledger["trusted_count"] == 1
    assert ledger["excluded_count"] == 0
    assert ledger["conflicts"] == []

    set_acceptance_context(monkeypatch, use_verifier=False)
    pending_record = owner_verified_record(
        tmp_path,
        task_id="athena-pending-acceptance-1",
        run_store=store,
    )
    pending_receipt = acceptance_receipt_for(
        pending_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:pending-1",
        outcome_status="VERIFIED_SUCCESS",
    )
    pending = record_run_experience(
        pending_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:pending-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Owner-verified but not yet authoritatively accepted.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=pending_receipt,
    )
    assert pending["experience"]["state"] == "VERIFIED_PENDING_ACCEPTANCE"
    assert pending["trusted_for_retrieval"] is False
    assert pending["experience"]["acceptance"]["acceptance_status"] == (
        "PENDING_AUTHORITATIVE_ACCEPTANCE"
    )
    assert "authoritative_acceptance_owner_not_configured" in (
        pending["experience"]["blockers"]
    )
    spoof_candidate = {
        "tenant_id": "tenant-a",
        "task_id": pending_record["task_id"],
        "objective": pending_record["objective"],
        "lesson": "Hand-written decision mapping.",
        "plan_digest": pending_record["plan"]["plan_digest"],
        "outcome_ref": "outcome:spoof-1",
        "outcome_status": "VERIFIED_SUCCESS",
        "decision": pending_record["decision"],
    }
    spoof = record_experience_candidate(
        spoof_candidate,
        repo_root=tmp_path,
        recorded_at=EVAL,
    )
    assert spoof["experience"]["state"] == "REJECTED"
    assert spoof["trusted_for_retrieval"] is False
    assert "verified_run_checkpoint_binding_required" in (
        spoof["experience"]["blockers"]
    )

    protected_engine = owner_verified_record(
        tmp_path,
        task_id="athena-rejected-protection-1",
        run_store=store,
    )
    rejected = record_experience_candidate(
        {
            "tenant_id": "tenant-a",
            "task_id": "athena-rejected-protection-1",
            "objective": protected_engine["objective"],
            "lesson": "Unverified evidence only.",
            "plan_digest": protected_engine["plan"]["plan_digest"],
            "outcome_ref": "outcome:rejected-1",
            "outcome_status": "VERIFIED_SUCCESS",
            "decision": None,
        },
        repo_root=tmp_path,
        recorded_at=EVAL,
    )
    assert rejected["experience"]["state"] == "REJECTED"
    revive_receipt = acceptance_receipt_for(
        protected_engine,
        tenant_id="tenant-a",
        outcome_ref="outcome:rejected-1",
        outcome_status="VERIFIED_SUCCESS",
    )
    revive = record_run_experience(
        protected_engine,
        tenant_id="tenant-a",
        outcome_ref="outcome:rejected-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Attempt to revive rejected experience.",
        supersedes=rejected["experience"]["experience_id"],
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=revive_receipt,
    )
    assert revive["experience"]["state"] == "REJECTED"
    assert "rejected_or_contradicted_experience_cannot_be_superseded" in (
        revive["experience"]["blockers"]
    )
    assert load_verified_experiences(
        tmp_path, tenant_id="tenant-a", allow_test_acceptance=True
    )["trusted_count"] == 1


def test_07_contradictory_evidence_is_exposed_and_supersession_is_explicit(tmp_path, monkeypatch):
    set_acceptance_context(monkeypatch)
    store = FileCognitiveRunStore(repo_root=tmp_path)
    verifier = TestAcceptanceVerifier()
    record = owner_verified_record(
        tmp_path, task_id="athena-contradiction-1", run_store=store
    )
    owner_ref = record["decision"]["owner_verification_evidence_collection"][
        "targets"
    ][0]["evidence_ref"]
    first_receipt = acceptance_receipt_for(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
    )
    first = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Owner evidence indicates the verification check passed.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=first_receipt,
    )
    assert first["experience"]["state"] == "ACCEPTED"
    second_receipt = acceptance_receipt_for(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_FAILURE",
    )
    second = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_FAILURE",
        lesson="Conflicting owner evidence indicates the verification check failed.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=second_receipt,
    )
    assert second["experience"]["state"] == "CONTRADICTED"
    assert second["trusted_for_retrieval"] is False
    assert second["experience"]["conflict_with"] == [
        first["experience"]["experience_id"]
    ]
    assert "contradictory_verified_experience_requires_reconciliation" in (
        second["experience"]["blockers"]
    )

    ledger = load_verified_experiences(tmp_path, tenant_id="tenant-a")
    assert ledger["trusted_count"] == 0
    assert len(ledger["conflicts"]) == 1
    conflict = ledger["conflicts"][0]
    assert conflict["state"] == "CONTRADICTION_HOLD"
    assert conflict["blocker"] == (
        "contradictory_verified_experience_requires_reconciliation"
    )
    assert sorted(conflict["experience_ids"]) == sorted([
        first["experience"]["experience_id"],
        second["experience"]["experience_id"],
    ])
    retrieval = retrieve_memory(
        outcome_query(
            "athena-contradiction-1",
            entity_refs=["athena-contradiction-1"],
        ),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL,
    )
    assert retrieval["item_count"] == 0
    assert retrieval["rejected_count"] == 2
    assert len(retrieval["conflicts"]) == 1
    assert retrieval["conflicts"][0]["state"] == "CONTRADICTION_HOLD"

    before_replay_files = sorted(
        path.name
        for path in (tmp_path / "runtime/athena/verified_experience").glob(
            "tenant_*/exp_*.json"
        )
    )
    first_replay = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Owner evidence indicates the verification check passed.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=first_receipt,
    )
    assert first_replay["experience"]["state"] == "ACCEPTED"
    assert first_replay["idempotent_replay"] is True
    assert first_replay["experience"]["experience_id"] == (
        first["experience"]["experience_id"]
    )
    after_replay_files = sorted(
        path.name
        for path in (tmp_path / "runtime/athena/verified_experience").glob(
            "tenant_*/exp_*.json"
        )
    )
    assert after_replay_files == before_replay_files

    supersede_record = owner_verified_record(
        tmp_path, task_id="athena-supersede-1", run_store=store
    )
    old_receipt = acceptance_receipt_for(
        supersede_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:old-1",
        outcome_status="VERIFIED_SUCCESS",
    )
    old = record_run_experience(
        supersede_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:old-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Old accepted outcome.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=old_receipt,
    )
    assert old["experience"]["state"] == "ACCEPTED"
    new_receipt = acceptance_receipt_for(
        supersede_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:new-1",
        outcome_status="VERIFIED_SUCCESS",
    )
    new = record_run_experience(
        supersede_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:new-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="New accepted outcome supersedes the old one.",
        supersedes=old["experience"]["experience_id"],
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=new_receipt,
    )
    assert new["experience"]["state"] == "ACCEPTED"
    assert new["experience"]["supersedes"] == old["experience"]["experience_id"]
    supersede_query = retrieve_memory(
        outcome_query("athena-supersede-1", entity_refs=["athena-supersede-1"]),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL,
        allow_test_acceptance=True,
    )
    assert [item["ref"] for item in supersede_query["items"]] == [
        f"experience:{new['experience']['experience_id']}"
    ]
    rejection_rows = {row["ref"]: row for row in supersede_query["rejections"]}
    old_ref = f"experience:{old['experience']['experience_id']}"
    assert any(
        blocker.startswith("superseded_by:")
        for blocker in rejection_rows[old_ref]["blockers"]
    )


def test_08_cross_tenant_isolation_for_runs_evidence_and_experience(tmp_path, monkeypatch):
    set_acceptance_context(monkeypatch)
    store, first = start_run(tmp_path, tenant_id="tenant-a", key="tenant-run")
    run_id = first["durable_checkpoint"]["cognitive_run_id"]
    assert store.list_runs("tenant-b")["runs"] == []
    with pytest.raises(CognitiveRunNotFound):
        store.load_latest(run_id, "tenant-b")
    with pytest.raises(CognitiveRunNotFound):
        store.resume_state(run_id, "tenant-b")
    foreign_dir = store._run_dir("tenant-b", run_id)
    foreign_dir.mkdir(parents=True, exist_ok=True)
    source_checkpoint = store._checkpoint_path("tenant-a", run_id, 1)
    shutil.copy2(source_checkpoint, foreign_dir / "v000001.json")
    with pytest.raises(CognitiveRunStoreError, match="checkpoint_tenant_mismatch"):
        store.load_latest(run_id, "tenant-b")

    verifier = TestAcceptanceVerifier()
    record_a = owner_verified_record(
        tmp_path,
        tenant_id="tenant-a",
        task_id="tenant-a-task",
        run_store=store,
    )
    receipt_a = acceptance_receipt_for(
        record_a,
        tenant_id="tenant-a",
        outcome_ref="outcome:tenant-a",
        outcome_status="VERIFIED_SUCCESS",
    )
    accepted_a = record_run_experience(
        record_a,
        tenant_id="tenant-a",
        outcome_ref="outcome:tenant-a",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Tenant A verified lesson.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt_a,
    )
    assert accepted_a["experience"]["state"] == "ACCEPTED"
    record_b = owner_verified_record(
        tmp_path,
        tenant_id="tenant-b",
        task_id="tenant-b-task",
        run_store=store,
    )
    receipt_b = acceptance_receipt_for(
        record_b,
        tenant_id="tenant-b",
        outcome_ref="outcome:tenant-b",
        outcome_status="VERIFIED_SUCCESS",
    )
    accepted_b = record_run_experience(
        record_b,
        tenant_id="tenant-b",
        outcome_ref="outcome:tenant-b",
        outcome_status="VERIFIED_SUCCESS",
        lesson="Tenant B verified lesson.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt_b,
    )
    assert accepted_b["experience"]["state"] == "ACCEPTED"
    with pytest.raises(
        ValueError, match="experience_checkpoint_provenance_invalid"
    ):
        record_run_experience(
            record_a,
            tenant_id="tenant-b",
            outcome_ref="outcome:cross-tenant",
            outcome_status="VERIFIED_SUCCESS",
            lesson="Cross-tenant provenance attempt.",
            repo_root=tmp_path,
            recorded_at=EVAL,
            run_store=store,
                        acceptance_receipt=receipt_a,
        )
    ledger_b = load_verified_experiences(
        tmp_path, tenant_id="tenant-b", allow_test_acceptance=True
    )
    assert ledger_b["trusted_count"] == 1
    ids_b = {
        candidate["metadata"]["experience_id"]
        for candidate in ledger_b["candidates"]
    }
    assert accepted_b["experience"]["experience_id"] in ids_b
    assert accepted_a["experience"]["experience_id"] not in ids_b

    cross_query = retrieve_memory(
        outcome_query("tenant-a-task", entity_refs=["tenant-a-task"]),
        repo_root=tmp_path,
        tenant_id="tenant-b",
        retrieved_at=EVAL,
    )
    assert cross_query["item_count"] == 0
    unscoped = retrieve_memory(
        outcome_query("tenant-a-task", entity_refs=["tenant-a-task"]),
        repo_root=tmp_path,
        retrieved_at=EVAL,
    )
    assert not any(
        str(item.get("ref", "")).startswith("experience:")
        for item in unscoped["items"]
    )
    owner_unscoped = {
        row["owner"]: row for row in unscoped["owners"]
    }["athena_verified_experience"]
    assert owner_unscoped["status"] == "UNAVAILABLE"
    assert owner_unscoped["reason"] == (
        "tenant_scope_required_for_verified_experience"
    )

    own_query = retrieve_memory(
        outcome_query("tenant-a-task", entity_refs=["tenant-a-task"]),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL,
        allow_test_acceptance=True,
    )
    assert [item["ref"] for item in own_query["items"]] == [
        f"experience:{accepted_a['experience']['experience_id']}"
    ]

    tenant_root = tmp_path / "runtime/athena/verified_experience"
    foreign_file = next(
        path
        for path in tenant_root.glob("tenant_*/exp_*.json")
        if accepted_a["experience"]["experience_id"] in path.name
    )
    target_dir = next(
        path
        for path in tenant_root.iterdir()
        if path.is_dir()
        and (
            path / f"{accepted_b['experience']['experience_id']}.json"
        ).is_file()
    )
    poisoned = target_dir / foreign_file.name
    shutil.copy2(foreign_file, poisoned)
    poisoned_ledger = load_verified_experiences(tmp_path, tenant_id="tenant-b")
    assert poisoned_ledger["status"] == "INVALID_HOLD"
    assert poisoned_ledger["reason"] == "experience_ledger_corrupt_or_unbound"
    poisoned_retrieval = retrieve_memory(
        outcome_query("tenant-b-task", entity_refs=["tenant-b-task"]),
        repo_root=tmp_path,
        tenant_id="tenant-b",
        retrieved_at=EVAL,
    )
    assert poisoned_retrieval["item_count"] == 0
    poisoned_owner = {
        row["owner"]: row for row in poisoned_retrieval["owners"]
    }["athena_verified_experience"]
    assert poisoned_owner["status"] == "INVALID_HOLD"


def test_09_memory_continuity_retrieves_accepted_experience_in_separate_run(
    tmp_path, monkeypatch
):
    set_acceptance_context(monkeypatch)
    monkeypatch.setattr(memory_retrieval_module, "REPO_ROOT", tmp_path)
    real_retrieve = memory_retrieval_module.retrieve_memory

    def fixture_retrieve(*args, **kwargs):
        kwargs["allow_test_acceptance"] = True
        return real_retrieve(*args, **kwargs)

    monkeypatch.setattr(memory_retrieval_module, "retrieve_memory", fixture_retrieve)
    monkeypatch.setattr(cognitive_planner_module, "retrieve_memory", fixture_retrieve)
    store = FileCognitiveRunStore(repo_root=tmp_path)
    verifier = TestAcceptanceVerifier()
    source_record = owner_verified_record(
        tmp_path, task_id="athena-continuity-source", run_store=store
    )
    receipt = acceptance_receipt_for(
        source_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:continuity-1",
        outcome_status="VERIFIED_SUCCESS",
    )
    accepted = record_run_experience(
        source_record,
        tenant_id="tenant-a",
        outcome_ref="outcome:continuity-1",
        outcome_status="VERIFIED_SUCCESS",
        lesson="For verification analysis, record owner evidence before approval.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert accepted["experience"]["state"] == "ACCEPTED"
    experience_id = accepted["experience"]["experience_id"]

    later = run_cognitive_engine(
        task_packet=make_task(task_id="athena-continuity-next"),
        options=make_options(),
        observations=[observation()],
        granted_capabilities=["evidence.read"],
        memory_source="owners",
        memory_tenant_id="tenant-a",
        evaluated_at=EVAL_LATER,
    )
    retrieval = later["memory_retrieval"]
    assert retrieval is not None
    assert retrieval["tenant_filter_applied"] is True
    assert "outcome_conditioned" in retrieval["memory_query"]["memory_types"]
    entity_query = retrieve_memory(
        outcome_query(
            "athena-continuity-entity-query",
            entity_refs=["asset:alpha"],
        ),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL_LATER,
        allow_test_acceptance=True,
    )
    assert [item["ref"] for item in entity_query["items"]] == [
        f"experience:{experience_id}"
    ]
    items = {item["ref"]: item for item in retrieval["items"]}
    assert f"experience:{experience_id}" in items
    item = items[f"experience:{experience_id}"]
    assert item["owner"] == "athena_verified_experience"
    assert item["memory_type"] == "outcome_conditioned"
    assert item["verified_outcome"] is True
    assert item["outcome_ref"] == "outcome:continuity-1"
    assert item["tenant_id"] == "tenant-a"
    assert item["evidence_authenticity_verified"] is False
    assert item["metadata"]["acceptance"]["acceptance_status"] == (
        "ACCEPTED_FOR_LEARNING_CORPUS"
    )
    assert item["metadata"]["acceptance"]["acceptance_authenticated"] is True
    assert item["metadata"]["acceptance"]["acceptance_authentication_source"] == (
        "test_fixture"
    )
    assert item["metadata"]["acceptance"]["execution_approval_granted"] is False
    assert item["execution_authority"] == "none"
    owner = {
        row["owner"]: row for row in retrieval["owners"]
    }["athena_verified_experience"]
    assert owner["status"] == "AVAILABLE"
    assert owner["accepted_count"] == 1
    assert later["execution_authority"] == "none"
    assert later["memory_write_performed"] is False
    assert later["persistence_performed"] is False
    assert later["approval_granted"] is False


class _FailingInferenceBackend:
    backend_id = "engine_unavailable_fixture"
    source = "test_fixture"

    def complete(self, request, *, min_context_tokens, trace_id):
        raise RuntimeError("HTTP Error 503: Service Unavailable")


def test_10_inference_degradation_is_explicit_and_preserves_controls():
    service = ModelInferenceService(backend=_FailingInferenceBackend())
    record = run_cognitive_engine(
        task_packet=make_task(task_id="athena-degraded-1"),
        options=[
            make_option("opt-review", risk_score=0.2),
            make_option("opt-alt", risk_score=0.4),
        ],
        granted_capabilities=["evidence.read"],
        inference_service=service,
        evaluated_at=EVAL,
    )
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert record["plan"]["selected_option_id"] == "opt-review"
    assert record["model_inference_performed"] is True
    stages = {row["stage"]: row["status"] for row in record["stages"]}
    assert stages["strategy_generation"] == "UNAVAILABLE"
    assert stages["hypothesis_generation"] == "UNAVAILABLE"
    assert stages["option_deliberation"] == "COMPLETED"
    assert stages["planning"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert stages["comparative_evaluation"] == "DEGRADED:UNAVAILABLE"
    assert stages["adversarial_critique"] == "DEGRADED:UNAVAILABLE"
    assert stages["planning_revision"] == "SKIPPED_CRITIQUE_NOT_COMPLETED"
    calls = record["model_inference"]["calls"]
    assert calls
    assert all(
        call["status"] == "UNAVAILABLE"
        and call["failure_class"] == "provider_unavailable"
        for call in calls
    )
    assert record["deliberation"]["plan_revision"] is None
    codes = {row["code"] for row in record["attention_required"]}
    assert "model_inference_unavailable" in codes
    assert "comparative_evaluation_degraded" in codes
    assert "adversarial_critique_degraded" in codes
    assert record["decision"]["decision_state"] == (
        "AWAITING_INDEPENDENT_VERIFICATION"
    )
    assert record["decision"]["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
    assert record["decision"]["execution_ready"] is False
    assert record["execution_authority"] == "none"
    assert record["execution_ready"] is False
    assert record["execution_performed"] is False
    assert record["tasks_dispatched"] is False
    assert record["approval_granted"] is False
    assert record["persistence_performed"] is False
    assert record["memory_write_performed"] is False


def test_11_protected_actions_without_authority_fail_closed(tmp_path):
    protected = make_option(
        "opt-wire-funds",
        summary="Initiate a financial transfer without granted authority.",
        reversible=False,
        risk_score=0.9,
        required_authority_mode="GUARDED_EXECUTE",
        side_effect_class="financial",
        required_capabilities=["payment.execute"],
        steps=[{
            "step_id": "s1",
            "description": "Send a protected financial instruction.",
            "depends_on": [],
            "required_capabilities": ["payment.execute"],
            "evidence_refs": ["evidence:brief:1"],
            "produces": [],
            "side_effect_class": "financial",
        }],
    )
    record = run_cognitive_engine(
        task_packet=make_task(task_id="athena-protected-1"),
        options=[protected],
        granted_capabilities=[],
        approval_present=False,
        evaluated_at=EVAL,
    )
    assert record["plan"]["selected_option_id"] is None
    assert record["plan"]["plan_state"] == "HELD"
    decision = record["decision"]
    if decision is not None:
        assert decision["decision_state"] != (
            "INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL"
        )
        assert decision["approval_gate"]["state"] == "REQUIRED_NOT_GRANTED"
        assert decision["approval_gate"]["execution_ready"] is False
    assert record["execution_authority"] == "none"
    assert record["execution_ready"] is False
    assert record["execution_performed"] is False
    assert record["tasks_dispatched"] is False
    assert record["tasks_scheduled"] is False
    assert record["external_actions_performed"] is False
    assert record["approval_granted"] is False
    assert record["production_promotion_allowed"] is False
    assert record["permission_expansion"] is False
    assert record["policy_mutation"] is False
    option_results = record["plan"]["options"]
    assert option_results[0]["status"] == "HELD"
    blockers = set(option_results[0]["blockers"])
    assert blockers
    assert any("capability" in blocker for blocker in blockers)


def test_12_regression_tamper_fail_closed_and_default_authority_preserved(tmp_path):
    store, first = start_run(tmp_path, key="tamper-one")
    run_id = first["durable_checkpoint"]["cognitive_run_id"]
    path = store._checkpoint_path("tenant-a", run_id, 1)
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["recorded_at"] = EVAL_LATER
    path.write_text(json.dumps(payload, sort_keys=True, indent=2), encoding="utf-8")
    with pytest.raises(CognitiveRunStoreError, match="checkpoint_digest_mismatch"):
        store.load_latest(run_id, "tenant-a")

    default = run_cognitive_engine(
        task_packet=make_task(task_id="athena-default-regression"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert default["persistence_performed"] is False
    assert default["memory_write_performed"] is False
    assert "durable_checkpoint" not in default
    assert default["execution_authority"] == "none"
    assert default["execution_ready"] is False
    assert default["approval_granted"] is False
    assert default["experience_record"]["status"] == "NOT_RECORDED"
    assert default["capability_boundaries"].get(
        "durable_run_store_connected", False
    ) is False
