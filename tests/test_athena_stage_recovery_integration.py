"""Actual cognitive-engine stage lease integration and bounded recovery tests.

The EmpireDB adapter tests use the controlled in-memory migration-080 transport
defined in ``test_athena_canonical_persistence``. They are not live database
integration tests; migration 080 remains HELD.
"""
from concurrent.futures import ThreadPoolExecutor
import time

import pytest

import empire_os.cognitive_engine as cognitive_engine_module
from empire_os.athena_empiredb_transport import AthenaPersistenceUnavailable
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunRecoveryRequired,
    FileCognitiveRunStore,
    StageLeaseConflict,
    StageLeaseExpired,
    _digest,
)
from empire_os.cognitive_stage_leases import (
    STAGE_PLAN,
    recover_expired_stage_leases,
)
from empire_os.empire_cognitive_run_store import EmpireDbCognitiveRunStore
from test_athena_canonical_persistence import InMemoryEmpireDbTransport
from test_athena_persistent_lifecycle import (
    EVAL,
    make_options,
    make_task,
)

LATER = "2026-12-28T12:20:00Z"


class MutableClock:
    def __init__(self, value=EVAL):
        self.value = value

    def __call__(self):
        return self.value

    def advance(self, seconds):
        from datetime import datetime, timedelta, timezone

        current = datetime.fromisoformat(self.value.replace("Z", "+00:00"))
        self.value = (
            current.astimezone(timezone.utc) + timedelta(seconds=seconds)
        ).strftime("%Y-%m-%dT%H:%M:%SZ")


def _provisional_record(task_id="lease-test", *, stages=None, digest="a" * 64):
    stage_names = stages or ("planning",)
    run_id = "athena-run:" + "b" * 32
    return {
        "schema_version": "athena.cognitive_run.v1",
        "generated_at": EVAL,
        "task_id": task_id,
        "objective": "test bounded stage leasing.",
        "run_revision": 1,
        "parent_run_id": None,
        "run_id": run_id,
        "run_lineage": [run_id],
        "status": "IN_PROGRESS",
        "stages": [
            {"stage": name, "status": "PLANNED", "execution_authority": "none"}
            for name in stage_names
        ],
        "request_input_digest": digest,
        "execution_ready": False,
        "execution_authority": "none",
        "execution_performed": False,
        "tasks_dispatched": False,
        "tasks_scheduled": False,
        "memory_write_performed": False,
        "persistence_performed": False,
        "external_actions_performed": False,
        "raw_media_persisted": False,
        "private_chain_of_thought_persisted": False,
        "approval_granted": False,
        "policy_mutation": False,
        "permission_expansion": False,
        "production_promotion_allowed": False,
    }


def _seed_provisional(store, *, stages=None, key="seed"):
    record = _provisional_record(stages=stages)
    run_id = store.make_run_id("tenant-a", "lease-test", key)
    result = store.append_checkpoint(
        run_id,
        "tenant-a",
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key=key,
        recorded_at=EVAL,
    )
    return run_id, result


def _engine_db(clock=None):
    transport = InMemoryEmpireDbTransport()
    store = EmpireDbCognitiveRunStore(
        transport, clock=clock
    )
    return transport, store


def test_16_engine_leases_every_stage_and_stage_checkpoints_are_consistent():
    transport, store = _engine_db(MutableClock())
    record = run_cognitive_engine(
        task_packet=make_task(task_id="athena-engine-leases"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="engine-leases-1",
        stage_lease_seconds=300,
    )
    run_id = record["durable_checkpoint"]["cognitive_run_id"]
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert [row["stage"] for row in record["stages"]] == list(STAGE_PLAN)
    summary = record["stage_lease_summary"]
    assert summary["lease_count"] == len(STAGE_PLAN)
    assert summary["all_planned_stages_completed"] is True
    assert summary["active_lease_count"] == 0
    assert [row["stage"] for row in summary["leases"]] == list(STAGE_PLAN)
    assert all(row["status"] == "COMPLETED" for row in summary["leases"])
    assert record["durable_checkpoint"]["checkpoint_version"] == len(STAGE_PLAN) + 2

    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "ACTIVE"
    assert latest["engine_record"]["status"] == record["status"]
    assert len(latest["stage_history"]) == len(STAGE_PLAN)
    assert [row["stage"] for row in latest["stage_history"]] == list(STAGE_PLAN)
    assert [row["status"] for row in latest["stage_history"]] == [
        row["status"] for row in record["stages"]
    ]

    checkpoints = [
        store.load_checkpoint(run_id, "tenant-a", version)
        for version in range(1, latest["checkpoint_version"] + 1)
    ]
    assert checkpoints[0]["lifecycle_history"][0]["event"] == "RUN_INITIALIZED"
    assert checkpoints[0]["engine_record"]["status"] == "IN_PROGRESS"
    assert checkpoints[0]["stage_history"] == []
    stage_checkpoints = [
        row
        for row in checkpoints[1:-1]
        for row in row["lifecycle_history"][-1:]
    ]
    assert len(stage_checkpoints) == len(STAGE_PLAN)
    assert [row["stage"] for row in stage_checkpoints] == list(STAGE_PLAN)
    assert all(row["event"] == "STAGE_CHECKPOINT_RECORDED" for row in stage_checkpoints)
    assert all(row["lease_id"].startswith("athena-lease:") for row in stage_checkpoints)
    assert all(row["attempt"] == 1 for row in stage_checkpoints)
    final_stage_rows = {row["stage"]: row for row in record["stages"]}
    for row in stage_checkpoints:
        assert row["stage_result_digest"] == _digest(final_stage_rows[row["stage"]])
    assert checkpoints[-1]["lifecycle_history"][-1]["event"] == "ENGINE_RECORD_CHECKPOINTED"
    assert checkpoints[-1]["engine_record"]["status"] == record["status"]

    leases = store.list_stage_leases("tenant-a", run_id, now=LATER)
    assert len(leases["leases"]) == len(STAGE_PLAN)
    assert leaves_completed(leases["leases"])
    assert leases["abandoned_count"] == 0
    assert {
        row["lease_id"] for row in leases["leases"]
    } == {row["lease_id"] for row in stage_checkpoints}

    checkpoint_count = len(transport.checkpoints[("tenant-a", run_id)])
    lease_event_count = sum(
        len(chain)
        for (tenant, row_run, _), chain in transport.leases.items()
        if tenant == "tenant-a" and row_run == run_id
    )
    replay = run_cognitive_engine(
        task_packet=make_task(task_id="athena-engine-leases"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="engine-leases-1",
    )
    assert replay["durable_checkpoint"]["idempotent_replay"] is True
    assert replay["durable_checkpoint"]["created"] is False
    assert replay["durable_checkpoint"]["checkpoint_version"] == len(STAGE_PLAN) + 2
    assert len(transport.checkpoints[("tenant-a", run_id)]) == checkpoint_count
    assert sum(
        len(chain)
        for (tenant, row_run, _), chain in transport.leases.items()
        if tenant == "tenant-a" and row_run == run_id
    ) == lease_event_count

    preview = run_cognitive_engine(
        task_packet=make_task(task_id="athena-preview-readonly"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert preview["persistence_performed"] is False
    assert preview["execution_authority"] == "none"
    assert "durable_checkpoint" not in preview
    assert "stage_lease_summary" not in preview
    assert list(transport.checkpoints) == [("tenant-a", run_id)]


def leaves_completed(leaves):
    return all(row["status"] == "COMPLETED" for row in leaves)


def test_17_failed_stage_lease_recovery_requires_explicit_reconciliation(monkeypatch):
    clock = MutableClock()
    transport, store = _engine_db(clock)
    called = []

    def failing_plan(*args, **kwargs):
        called.append(True)
        raise RuntimeError("injected planning failure")

    monkeypatch.setattr(cognitive_engine_module, "build_deliberative_plan", failing_plan)
    with pytest.raises(RuntimeError, match="injected planning failure"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-interrupted-leases"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="interrupted-lease-1",
        )
    assert called == [True]
    run_id = store.make_run_id("tenant-a", "athena-interrupted-leases", "interrupted-lease-1")
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "ACTIVE"
    assert latest["engine_record"]["status"] == "IN_PROGRESS"
    active = [
        row
        for row in store.list_stage_leases("tenant-a", run_id, now=EVAL)["leases"]
        if row["status"] == "ACTIVE"
    ]
    assert {row["stage"] for row in active} == {
        "memory_retrieval",
        "option_deliberation",
        "planning",
    }
    assert all(row["expired"] is False for row in active)

    clock.advance(400)
    recovered = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert recovered["reclaimed_count"] == 3
    assert recovered["reconciliation_performed"] is False
    assert recovered["stage_replay_performed"] is False
    assert recovered["automatic_supervision"] is False
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["recovery_state"]["recovery_owner"] == "recovery-worker"
    lease_states = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    assert {row["stage"] for row in lease_states if row["status"] == "RECOVERY_REQUIRED"} == {
        "memory_retrieval",
        "option_deliberation",
        "planning",
    }
    final_count = len(transport.checkpoints[("tenant-a", run_id)])

    repeated = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert repeated["reclaimed_count"] == 0
    assert repeated["already_recovery_required_count"] == 3
    assert len(transport.checkpoints[("tenant-a", run_id)]) == final_count

    with pytest.raises(CognitiveRunRecoveryRequired, match="cognitive_run_recovery_required"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-interrupted-leases"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="interrupted-lease-1",
        )

    interrupted_stage = latest["recovery_state"]["interrupted_stage"]
    store.reconcile_interrupted(
        run_id,
        "tenant-a",
        latest["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:interrupted",
        stage=interrupted_stage,
        recorded_at=clock(),
    )
    monkeypatch.undo()
    before_restart_leases = len(
        store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    )
    restarted = run_cognitive_engine(
        task_packet=make_task(task_id="athena-interrupted-leases"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="interrupted-lease-1",
    )
    assert restarted["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert restarted["durable_checkpoint"]["checkpoint_version"] > final_count
    restarted_latest = store.load_latest(run_id, "tenant-a")
    assert restarted_latest["engine_record"]["status"] == restarted["status"]
    restarted_leases = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    assert len(restarted_leases) == before_restart_leases + len(STAGE_PLAN)
    assert restarted["stage_lease_summary"]["all_planned_stages_completed"] is True
    assert all(
        row["attempt"] == 2
        for row in restarted["stage_lease_summary"]["leases"]
        if row["stage"] in {"memory_retrieval", "option_deliberation", "planning"}
    )


def test_18_stale_worker_cannot_complete_or_checkpoint_after_reclamation(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(store, stages=STAGE_PLAN, key="stale-worker")
    lease = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-stale",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    record = store.load_latest(run_id, "tenant-a")["engine_record"]
    clock.advance(31)
    assert recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )["reclaimed_count"] == 1
    before = store.load_latest(run_id, "tenant-a")
    with pytest.raises(StageLeaseConflict):
        store.heartbeat_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            worker_id="worker-stale",
            expected_lease_version=1,
            recorded_at=clock(),
        )
    with pytest.raises(StageLeaseConflict):
        store.complete_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            worker_id="worker-stale",
            expected_lease_version=1,
            recorded_at=clock(),
        )
    with pytest.raises((StageLeaseConflict, CognitiveRunRecoveryRequired)):
        store.append_stage_checkpoint(
            run_id,
            "tenant-a",
            before["checkpoint_version"],
            record,
            stage="planning",
            lease_id=lease["lease_id"],
            lease_version=1,
            attempt=1,
            worker_id="worker-stale",
            stage_result_digest=_digest({"stage": "planning", "status": "COMPLETED"}),
            recorded_at=clock(),
        )
    duplicated = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert duplicated["reclaimed_count"] == 0
    assert duplicated["already_recovery_required_count"] == 1
    after = store.load_latest(run_id, "tenant-a")
    assert after["checkpoint_version"] == before["checkpoint_version"]
    assert after["lifecycle_state"] == "RECOVERY_REQUIRED"


def test_19_concurrent_workers_and_recovery_do_not_corrupt_state(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(store, stages=STAGE_PLAN, key="concurrent")

    def acquire(worker):
        return store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id=worker,
            lease_seconds=30,
            recorded_at=EVAL,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(acquire, "worker-a"), pool.submit(acquire, "worker-b")]
    acquired = []
    conflicts = []
    for future in futures:
        try:
            acquired.append(future.result())
        except StageLeaseConflict as exc:
            conflicts.append(str(exc))
    assert len(acquired) == 1
    assert conflicts == ["stage_lease_conflict"]
    active = [
        row
        for row in store.list_stage_leases("tenant-a", run_id, now=EVAL)["leases"]
        if row["status"] == "ACTIVE"
    ]
    assert len(active) == 1
    assert active[0]["worker_id"] in {"worker-a", "worker-b"}

    clock.advance(31)

    def recover(owner):
        return recover_expired_stage_leases(
            store,
            "tenant-a",
            recovery_owner=owner,
            cognitive_run_id=run_id,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        recovery_results = [
            pool.submit(recover, "recovery-a"),
            pool.submit(recover, "recovery-b"),
        ]
        summaries = [future.result() for future in recovery_results]
    assert sum(row["reclaimed_count"] for row in summaries) == 1
    assert all(
        row["reconciled_owner_error"] is None
        for row in summaries
        if "reconciled_owner_error" in row
    )
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    interrupted_events = [
        row
        for row in latest["lifecycle_history"]
        if row["event"] == "STAGE_INTERRUPTED"
    ]
    assert len(interrupted_events) == 1
    terminal = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    planning = [row for row in terminal if row["stage"] == "planning"]
    assert len(planning) == 1
    assert planning[0]["status"] == "RECOVERY_REQUIRED"
    assert planning[0]["lease_version"] == 2


def test_20_persistent_stage_does_not_execute_without_valid_lease(monkeypatch):
    clock = MutableClock()
    _, store = _engine_db(clock)
    real_begin = store.begin_stage
    planned = []

    def guarded_begin(*args, **kwargs):
        if kwargs.get("stage") == "planning":
            raise StageLeaseConflict("stage_lease_conflict")
        return real_begin(*args, **kwargs)

    def planner(*args, **kwargs):
        planned.append(True)
        raise AssertionError("planner must not execute without a lease")

    monkeypatch.setattr(store, "begin_stage", guarded_begin)
    monkeypatch.setattr(cognitive_engine_module, "build_deliberative_plan", planner)
    with pytest.raises(StageLeaseConflict, match="stage_lease_conflict"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-no-lease"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="no-lease-1",
        )
    assert planned == []
    run_id = store.make_run_id("tenant-a", "athena-no-lease", "no-lease-1")
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["engine_record"]["status"] == "IN_PROGRESS"
    assert latest["checkpoint_version"] < len(STAGE_PLAN) + 2
    leases = store.list_stage_leases("tenant-a", run_id, now=EVAL)["leases"]
    assert not any(row["stage"] == "planning" for row in leases)


def test_21_lease_heartbeat_renews_and_crash_after_checkpoint_is_recoverable(monkeypatch):
    clock = MutableClock()
    _, store = _engine_db(clock)
    real_planner = cognitive_engine_module.build_deliberative_plan

    def slow_planner(*args, **kwargs):
        result = real_planner(*args, **kwargs)
        clock.advance(120)
        return result

    monkeypatch.setattr(cognitive_engine_module, "build_deliberative_plan", slow_planner)
    record = run_cognitive_engine(
        task_packet=make_task(task_id="athena-heartbeat"),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="heartbeat-1",
        stage_lease_seconds=300,
        stage_heartbeat_interval_seconds=100,
    )
    planning_summary = next(
        row
        for row in record["stage_lease_summary"]["leases"]
        if row["stage"] == "planning"
    )
    assert planning_summary["heartbeat_renewals"] == 1
    assert planning_summary["lease_version"] == 3
    assert record["stage_lease_summary"]["all_planned_stages_completed"] is True

    # Crash after the planning stage checkpoint, before lease completion.
    clock2 = MutableClock()
    _, store2 = _engine_db(clock2)
    real_append = store2.append_stage_checkpoint
    crash_once = {"armed": True}

    def crash_after_append(*args, **kwargs):
        result = real_append(*args, **kwargs)
        if kwargs.get("stage") == "planning" and crash_once["armed"]:
            crash_once["armed"] = False
            raise RuntimeError("injected crash after stage checkpoint")
        return result

    monkeypatch.setattr(store2, "append_stage_checkpoint", crash_after_append)
    with pytest.raises(RuntimeError, match="injected crash after stage checkpoint"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-crash-checkpoint"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store2,
            tenant_id="tenant-a",
            request_idempotency_key="crash-checkpoint-1",
        )
    run_id = store2.make_run_id(
        "tenant-a", "athena-crash-checkpoint", "crash-checkpoint-1"
    )
    crashed = store2.load_latest(run_id, "tenant-a")
    assert crashed["engine_record"]["status"] == "IN_PROGRESS"
    assert any(
        row["event"] == "STAGE_CHECKPOINT_RECORDED" and row["stage"] == "planning"
        for row in crashed["lifecycle_history"]
    )
    active_planning = next(
        row
        for row in store2.list_stage_leases("tenant-a", run_id, now=EVAL)["leases"]
        if row["stage"] == "planning"
    )
    assert active_planning["status"] == "ACTIVE"
    clock2.advance(400)
    recovered = recover_expired_stage_leases(
        store2,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert recovered["reclaimed_count"] >= 1
    assert store2.load_latest(run_id, "tenant-a")["lifecycle_state"] == "RECOVERY_REQUIRED"


def test_22_persistence_unavailable_fails_closed_after_lease_work():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    real_execute = transport.execute

    class UnavailableAfterProvisional:
        def __init__(self):
            self.append_calls = 0

        def execute(self, name, params):
            if name == "append_checkpoint":
                self.append_calls += 1
                if self.append_calls > 1:
                    raise AthenaPersistenceUnavailable("injected outage")
            return real_execute(name, params)

    store._transport = UnavailableAfterProvisional()
    with pytest.raises(Exception, match="persistence_unavailable"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-outage"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="outage-1",
        )
    run_id = store.make_run_id("tenant-a", "athena-outage", "outage-1")
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["engine_record"]["status"] == "IN_PROGRESS"
    assert latest["lifecycle_state"] == "ACTIVE"
    assert any(
        row["status"] == "ACTIVE"
        for row in store.list_stage_leases("tenant-a", run_id, now=EVAL)["leases"]
    )


def test_23_lease_expiry_while_worker_runs_blocks_publish_and_recovers(
    monkeypatch,
):
    clock = MutableClock()
    _, store = _engine_db(clock)
    real_planner = cognitive_engine_module.build_deliberative_plan

    def overlong_planner(*args, **kwargs):
        result = real_planner(*args, **kwargs)
        clock.advance(301)
        return result

    monkeypatch.setattr(
        cognitive_engine_module, "build_deliberative_plan", overlong_planner
    )
    with pytest.raises(StageLeaseExpired, match="stage_lease_expired"):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-expired-worker"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="expired-worker-1",
            stage_lease_seconds=300,
        )
    run_id = store.make_run_id(
        "tenant-a", "athena-expired-worker", "expired-worker-1"
    )
    before = store.load_latest(run_id, "tenant-a")
    assert before["engine_record"]["status"] == "IN_PROGRESS"
    assert before["lifecycle_state"] == "ACTIVE"
    assert not any(
        row["event"] == "STAGE_CHECKPOINT_RECORDED" and row["stage"] == "planning"
        for row in before["lifecycle_history"]
    )
    leases = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    planning = next(row for row in leases if row["stage"] == "planning")
    assert planning["status"] == "ACTIVE"
    assert planning["expired"] is True
    assert planning["abandoned"] is True

    recovered = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert recovered["reclaimed_count"] >= 1
    reclaimed_count = recovered["reclaimed_count"]
    assert store.load_latest(run_id, "tenant-a")["lifecycle_state"] == (
        "RECOVERY_REQUIRED"
    )
    with pytest.raises(StageLeaseConflict):
        store.complete_stage(
            run_id,
            "tenant-a",
            planning["lease_id"],
            worker_id=planning["worker_id"],
            expected_lease_version=planning["lease_version"],
            recorded_at=clock(),
        )
    repeated = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert repeated["reclaimed_count"] == 0
    assert repeated["already_recovery_required_count"] == reclaimed_count
    assert store.load_latest(run_id, "tenant-a")["checkpoint_version"] == (
        before["checkpoint_version"] + 1
    )


def test_24_tenant_identity_and_stale_checkpoint_are_fenced(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(store, stages=STAGE_PLAN, key="tenant-fence")
    lease = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-a",
        lease_seconds=60,
        recorded_at=EVAL,
    )["lease"]
    with pytest.raises(Exception, match="cognitive_run_not_found"):
        store.heartbeat_stage(
            run_id,
            "tenant-b",
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=clock(),
        )
    wrong_tenant_recovery = recover_expired_stage_leases(
        store,
        "tenant-b",
        recovery_owner="recovery-worker",
    )
    assert wrong_tenant_recovery["scanned_lease_count"] == 0
    assert wrong_tenant_recovery["reclaimed_count"] == 0
    assert store.load_latest(run_id, "tenant-a")["lifecycle_state"] == "ACTIVE"
    assert store.list_stage_leases("tenant-b", now=EVAL)["leases"] == []
    latest = store.load_latest(run_id, "tenant-a")
    with pytest.raises(CognitiveRunConflict, match="stale_checkpoint_version"):
        store.append_stage_checkpoint(
            run_id,
            "tenant-a",
            latest["checkpoint_version"] + 5,
            latest["engine_record"],
            stage="planning",
            lease_id=lease["lease_id"],
            lease_version=1,
            attempt=1,
            worker_id="worker-a",
            stage_result_digest=_digest({"stage": "planning", "status": "COMPLETED"}),
            recorded_at=clock(),
        )
    assert store.load_latest(run_id, "tenant-a")["checkpoint_version"] == (
        latest["checkpoint_version"]
    )


def test_25_failed_lease_persistence_releases_atomic_stage_claim(
    tmp_path, monkeypatch
):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(
        store, stages=("planning",), key="claim-cleanup"
    )

    def fail_persist(*args, **kwargs):
        raise RuntimeError("injected lease persistence failure")

    monkeypatch.setattr(store, "_persist_lease_event", fail_persist)
    with pytest.raises(RuntimeError, match="injected lease persistence failure"):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id="worker-a",
            lease_seconds=60,
            recorded_at=EVAL,
        )
    monkeypatch.undo()
    retry = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-a",
        lease_seconds=60,
        recorded_at=clock(),
    )
    assert retry["lease"]["status"] == "ACTIVE"
    assert retry["lease"]["attempt"] == 1


def test_26_persistent_planning_revision_keeps_stage_digests_consistent():
    import test_cognitive_engine_inference as inference_fixture

    clock = MutableClock()
    _, store = _engine_db(clock)
    backend = inference_fixture.DeliberationFixtureBackend(
        strategy=inference_fixture.strategy_payload([
            inference_fixture.grounded_option("gen-opt-a", risk=0.3),
            inference_fixture.grounded_option("gen-opt-b", risk=0.5),
        ]),
        evaluation=inference_fixture.evaluation_payload(
            ["gen-opt-a", "gen-opt-b"], preferred="gen-opt-a"
        ),
        critique=inference_fixture.critique_payload(
            "gen-opt-a",
            revised_option=inference_fixture.grounded_option(
                "gen-opt-revised", risk=0.1
            ),
        ),
    )
    service = inference_fixture.ModelInferenceService(backend=backend)
    record = run_cognitive_engine(
        task_packet=inference_fixture.make_task(
            task_id="athena-persistent-revision"
        ),
        observations=[inference_fixture.observation()],
        granted_capabilities=["evidence.read"],
        memory_source="owners",
        memory_tenant_id="tenant-a",
        inference_service=service,
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key="persistent-revision-1",
    )
    stage_rows = {row["stage"]: row for row in record["stages"]}
    assert stage_rows["planning_revision"]["status"] == "REVISION_APPLIED"
    assert stage_rows["planning"]["revision_round"] == 1
    assert stage_rows["planning"]["selected_option_id"] == "gen-opt-revised"
    summary = record["stage_lease_summary"]
    assert summary["all_planned_stages_completed"] is True
    assert [row["stage"] for row in summary["leases"]] == list(STAGE_PLAN)
    run_id = record["durable_checkpoint"]["cognitive_run_id"]
    latest = store.load_latest(run_id, "tenant-a")
    checkpoint_rows = {
        row["stage"]: row
        for row in latest["lifecycle_history"]
        if row["event"] == "STAGE_CHECKPOINT_RECORDED"
    }
    for summary_row in summary["leases"]:
        stage_name = summary_row["stage"]
        final_digest = _digest(stage_rows[stage_name])
        assert summary_row["stage_result_digest"] == final_digest
        assert checkpoint_rows[stage_name]["stage_result_digest"] == final_digest
        assert checkpoint_rows[stage_name]["lease_id"] == summary_row["lease_id"]
    assert latest["engine_record"]["status"] == record["status"]


def test_27_stage_lease_renews_while_long_stage_is_running(monkeypatch):
    transport, store = _engine_db()
    real_planner = cognitive_engine_module.build_deliberative_plan
    task_id = "athena-mid-stage-heartbeat"
    key = "mid-stage-heartbeat-1"
    run_id = store.make_run_id("tenant-a", task_id, key)
    observed_during_stage = []

    def slow_planner(*args, **kwargs):
        result = real_planner(*args, **kwargs)
        time.sleep(1.35)
        leases = store.list_stage_leases("tenant-a", run_id)["leases"]
        planning = next(row for row in leases if row["stage"] == "planning")
        observed_during_stage.append(
            {"status": planning["status"], "lease_version": planning["lease_version"]}
        )
        return result

    monkeypatch.setattr(cognitive_engine_module, "build_deliberative_plan", slow_planner)
    record = run_cognitive_engine(
        task_packet=make_task(task_id=task_id),
        options=make_options(),
        granted_capabilities=["evidence.read"],
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key=key,
        stage_lease_seconds=30,
        stage_heartbeat_interval_seconds=1,
    )
    assert observed_during_stage == [
        {"status": "ACTIVE", "lease_version": 2}
    ]
    planning_summary = next(
        row
        for row in record["stage_lease_summary"]["leases"]
        if row["stage"] == "planning"
    )
    assert planning_summary["heartbeat_renewals"] >= 1
    assert planning_summary["status"] == "COMPLETED"
    assert record["stage_lease_summary"]["all_planned_stages_completed"] is True
    assert record["status"] == "AWAITING_INDEPENDENT_VERIFICATION"
    assert len(transport.checkpoints[("tenant-a", run_id)]) == len(STAGE_PLAN) + 2


def test_28_recovery_releases_orphan_stage_claim(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(store, stages=STAGE_PLAN, key="orphan-claim")
    store._acquire_stage_claim(
        tenant_id="tenant-a",
        cognitive_run_id=run_id,
        stage="planning",
        engine_run_revision=1,
        lease_epoch=1,
        attempt=1,
        lease_id="athena-lease:" + "d" * 32,
    )
    with pytest.raises(StageLeaseConflict, match="stage_lease_conflict"):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id="worker-a",
            lease_seconds=60,
            recorded_at=clock(),
        )
    recovered = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert recovered["released_orphan_stage_claims"] == 1
    assert store.load_latest(run_id, "tenant-a")["lifecycle_state"] == (
        "RECOVERY_REQUIRED"
    )
    latest = store.load_latest(run_id, "tenant-a")
    store.reconcile_interrupted(
        run_id,
        "tenant-a",
        latest["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:orphan-claim",
        recorded_at=clock(),
    )
    retry = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-a",
        lease_seconds=60,
        recorded_at=clock(),
    )
    assert retry["lease"]["status"] == "ACTIVE"
    assert retry["lease"]["attempt"] == 1


def test_29_retired_run_with_expired_lease_does_not_abort_recovery(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, _ = _seed_provisional(store, stages=STAGE_PLAN, key="retired-lease")
    lease = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-a",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    latest = store.load_latest(run_id, "tenant-a")
    store.retire_run(
        run_id,
        "tenant-a",
        latest["checkpoint_version"],
        reason="test_retire_with_lease",
        recorded_at=EVAL,
    )
    clock.advance(31)
    recovered = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert recovered["reclaimed_count"] == 0
    assert recovered["skipped_count"] == 1
    assert recovered["actions"][0]["action"] == "skipped_retired"
    assert recovered["actions"][0]["lease_id"] == lease["lease_id"]
    assert store.load_latest(run_id, "tenant-a")["lifecycle_state"] == "RETIRED"


def test_30_store_rejects_finalization_with_mismatched_stage_digest(
    monkeypatch,
):
    from empire_os.cognitive_stage_leases import CognitiveStageLeaseSession

    clock = MutableClock()
    _, store = _engine_db(clock)
    real_accept = CognitiveStageLeaseSession.accept

    def tampered_accept(self, token, stage_row):
        altered = {**dict(stage_row), "status": "TAMPERED_RESULT"}
        return real_accept(self, token, altered)

    monkeypatch.setattr(CognitiveStageLeaseSession, "accept", tampered_accept)
    with pytest.raises(
        CognitiveRunConflict, match="stage_checkpoint_digest_mismatch"
    ):
        run_cognitive_engine(
            task_packet=make_task(task_id="athena-digest-fence"),
            options=make_options(),
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            run_store=store,
            tenant_id="tenant-a",
            request_idempotency_key="digest-fence-1",
        )
    run_id = store.make_run_id("tenant-a", "athena-digest-fence", "digest-fence-1")
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["engine_record"]["status"] == "IN_PROGRESS"
    assert latest["lifecycle_state"] == "ACTIVE"
    all_leases = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    assert len(all_leases) == len(STAGE_PLAN)
    assert all(row["status"] == "COMPLETED" for row in all_leases)
