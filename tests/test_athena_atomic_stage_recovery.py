"""Atomic expired-stage-lease recovery tests.

The EmpireDB adapter tests use the controlled in-memory migration-080 transport.
They verify the single-RPC transaction contract, including simulated failure
rollback, but they are not live PostgreSQL integration tests. Migration 080
remains HELD and no live database is configured.
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading

import pytest

import empire_os
from empire_os.athena_empiredb_transport import (
    AthenaPersistenceRequestError,
    _OPERATIONS,
)
from empire_os.cognitive_run_store import (
    CognitiveRunNotFound,
    CognitiveRunRecoveryRequired,
    CognitiveRunRetired,
    CognitiveRunStorageError,
    FileCognitiveRunStore,
    StageLeaseConflict,
    _digest,
)
from empire_os.cognitive_stage_leases import (
    STAGE_PLAN,
    recover_expired_stage_leases,
)
from empire_os.empire_cognitive_run_store import EmpireDbCognitiveRunStore
from test_athena_canonical_persistence import (
    InMemoryEmpireDbTransport,
    seed_lease_run,
)
from test_athena_persistent_lifecycle import EVAL
from test_athena_stage_recovery_integration import (
    MutableClock,
    _seed_provisional,
)

LATER = "2026-12-28T12:20:00Z"


def _engine_db(clock=None):
    transport = InMemoryEmpireDbTransport()
    store = EmpireDbCognitiveRunStore(transport, clock=clock)
    return transport, store


def _active_expired_lease(store, *, key="atomic-recovery", stage="planning"):
    run_id, _ = _seed_provisional(store, stages=(stage,), key=key)
    lease = store.begin_stage(
        run_id,
        "tenant-a",
        stage=stage,
        worker_id="worker-a",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    return run_id, lease


def _recover_args(lease, **overrides):
    args = {
        "recovery_owner": "recovery-worker",
        "expected_lease_version": lease["lease_version"],
        "expected_checkpoint_version": 1,
        "expected_lease_epoch": 1,
        "expected_engine_run_revision": 1,
    }
    args.update(overrides)
    return args


def _write_calls(transport):
    read_rpcs = {"read_checkpoints", "read_stage_lease_events", "list_runs"}
    return [name for name in transport.calls if name not in read_rpcs]


def test_31_atomic_recovery_uses_one_database_rpc_and_records_evidence():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="atomic-rpc")
    clock.advance(31)
    transport.calls.clear()
    result = store.recover_expired_stage(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert _write_calls(transport) == ["recover_expired_stage_lease"]
    assert result["storage_atomicity"] == "single_database_transaction"
    assert result["database_transaction"] is True
    assert result["single_transaction"] is True
    assert result["atomic_transaction"] is True
    assert result["created"] is True
    assert result["idempotent_replay"] is False
    assert result["lease_created"] is True
    assert result["checkpoint_created"] is True
    assert result["healed_partial_recovery"] is False
    assert result["run_lifecycle_state"] == "RECOVERY_REQUIRED"
    assert result["lease"]["status"] == "RECOVERY_REQUIRED"
    assert result["lease"]["lease_version"] == 2
    assert result["lease"]["recovery_owner"] == "recovery-worker"
    assert result["lease"]["reason"] == "stage_lease_expired"
    assert result["lease"]["previous_event_digest"] == lease["event_digest"]
    checkpoint = result["checkpoint"]
    assert checkpoint is result["run_checkpoint"]
    assert checkpoint["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert checkpoint["checkpoint_version"] == 2
    assert checkpoint["engine_record"]["stages"][0]["status"] == "PLANNED"
    recovery_state = checkpoint["recovery_state"]
    assert recovery_state["state"] == "RECONCILIATION_REQUIRED"
    assert recovery_state["interrupted_stage"] == "planning"
    assert recovery_state["stage_completion_known"] is False
    assert recovery_state["recovery_owner"] == "recovery-worker"
    assert recovery_state["requires_evidence_for_resolution"] is True
    assert recovery_state["execution_authority"] == "none"
    assert result["recovery_evidence_ref"] == (
        f"stage_lease:{lease['lease_id']}:v2"
    )
    assert recovery_state["recovery_evidence_ref"] == result[
        "recovery_evidence_ref"
    ]
    last_lifecycle = checkpoint["lifecycle_history"][-1]
    assert last_lifecycle["event"] == "STAGE_INTERRUPTED"
    assert last_lifecycle["stage"] == "planning"
    assert last_lifecycle["reason"] == "stage_lease_expired"
    assert last_lifecycle["evidence_ref"] == result["recovery_evidence_ref"]
    assert last_lifecycle["lifecycle_state"] == "RECOVERY_REQUIRED"
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["checkpoint_version"] == 2
    assert latest["checkpoint_digest"] == checkpoint["checkpoint_digest"]
    assert latest["recovery_state"]["recovery_owner"] == "recovery-worker"
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2


def test_32_duplicate_and_concurrent_atomic_recovery_are_idempotent():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="atomic-concurrent")
    clock.advance(31)

    def recover(owner):
        return store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, recovery_owner=owner),
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(recover, [f"recovery-{i}" for i in range(4)]))
    assert sum(1 for row in results if row["created"]) == 1
    assert sum(1 for row in results if row["lease_created"]) == 1
    assert sum(1 for row in results if row["checkpoint_created"]) == 1
    assert sum(1 for row in results if row["idempotent_replay"]) == 3
    assert all(
        row["run_lifecycle_state"] == "RECOVERY_REQUIRED" for row in results
    )
    assert all(
        row["storage_atomicity"] == "single_database_transaction"
        for row in results
    )
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    interrupted = [
        row
        for row in latest["lifecycle_history"]
        if row["event"] == "STAGE_INTERRUPTED"
    ]
    assert len(interrupted) == 1
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2
    lease_events = transport.leases[("tenant-a", run_id, lease["lease_id"])]
    assert [row["status"] for row in lease_events] == [
        "ACTIVE",
        "RECOVERY_REQUIRED",
    ]

    transport.calls.clear()
    repeated = store.recover_expired_stage(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease, recovery_owner="recovery-repeat"),
    )
    assert repeated["created"] is False
    assert repeated["idempotent_replay"] is True
    assert repeated["lease_created"] is False
    assert repeated["checkpoint_created"] is False
    assert _write_calls(transport) == ["recover_expired_stage_lease"]
    created_result = next(row for row in results if row["created"])
    assert repeated["recovery_owner"] == created_result["lease"][
        "recovery_owner"
    ]
    assert repeated["requested_recovery_owner"] == "recovery-repeat"
    assert created_result["requested_recovery_owner"] == (
        created_result["lease"]["recovery_owner"]
    )
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2

    summary = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-summary",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["already_recovery_required_count"] == 1
    assert summary["actions"][0]["idempotent"] is True
    assert summary["atomic_lease_recovery_operation"] is True
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2


def test_33_stale_worker_is_fenced_after_atomic_recovery_in_both_adapters(
    tmp_path,
):
    for kind in ("file", "db"):
        clock = MutableClock()
        if kind == "file":
            store = FileCognitiveRunStore(
                repo_root=tmp_path / kind, clock=clock
            )
            transport = None
        else:
            transport, store = _engine_db(clock)
        run_id, lease = _active_expired_lease(store, key=f"fence-{kind}")
        clock.advance(31)
        result = store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease),
        )
        assert result["lease"]["status"] == "RECOVERY_REQUIRED"
        before_version = result["checkpoint"]["checkpoint_version"]
        before_engine_record = result["checkpoint"]["engine_record"]
        with pytest.raises(StageLeaseConflict):
            store.heartbeat_stage(
                run_id,
                "tenant-a",
                lease["lease_id"],
                worker_id="worker-a",
                expected_lease_version=1,
                recorded_at=clock(),
            )
        with pytest.raises(StageLeaseConflict):
            store.complete_stage(
                run_id,
                "tenant-a",
                lease["lease_id"],
                worker_id="worker-a",
                expected_lease_version=1,
                recorded_at=clock(),
            )
        with pytest.raises(
            (StageLeaseConflict, CognitiveRunRecoveryRequired)
        ):
            store.append_stage_checkpoint(
                run_id,
                "tenant-a",
                before_version,
                before_engine_record,
                stage="planning",
                lease_id=lease["lease_id"],
                lease_version=2,
                attempt=1,
                worker_id="worker-a",
                stage_result_digest=_digest({"stage": "planning"}),
                recorded_at=clock(),
            )
        with pytest.raises(CognitiveRunRecoveryRequired):
            store.append_checkpoint(
                run_id,
                "tenant-a",
                before_version,
                before_engine_record,
                lifecycle_state="ACTIVE",
                recorded_at=clock(),
            )
        with pytest.raises(CognitiveRunRecoveryRequired):
            store.begin_stage(
                run_id,
                "tenant-a",
                stage="planning",
                worker_id="worker-b",
                lease_seconds=30,
                recorded_at=clock(),
            )
        latest = store.load_latest(run_id, "tenant-a")
        assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
        assert latest["checkpoint_version"] == before_version
        leases = store.list_stage_leases(
            "tenant-a", run_id, now=LATER
        )["leases"]
        assert [row["lease_version"] for row in leases] == [2]
        if transport is not None:
            assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
            assert (
                len(transport.leases[("tenant-a", run_id, lease["lease_id"])])
                == 2
            )


def test_34_stale_epoch_revision_tenant_and_rpc_fencing_are_rejected(
    tmp_path,
):
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="fencing")
    clock.advance(31)
    args = _recover_args(lease, expected_checkpoint_version=1)
    with pytest.raises(CognitiveRunNotFound):
        store.recover_expired_stage(
            run_id,
            "tenant-b",
            lease["lease_id"],
            recorded_at=clock(),
            **args,
        )
    with pytest.raises(StageLeaseConflict, match="stage_lease_not_expired"):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=EVAL,
            **args,
        )
    with pytest.raises(
        StageLeaseConflict, match="stage_lease_epoch_stale"
    ):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_lease_epoch=2),
        )
    with pytest.raises(
        StageLeaseConflict, match="stage_lease_engine_revision_stale"
    ):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_engine_run_revision=2),
        )
    with pytest.raises(StageLeaseConflict, match="stale_stage_lease_version"):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_lease_version=2),
        )
    assert store.load_latest(run_id, "tenant-a")["lifecycle_state"] == "ACTIVE"
    assert (
        len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 1
    )

    # The RPC itself rejects event tenant mismatches and fencing mismatches.
    prepared = store._build_stage_recovery(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recovery_owner="recovery-worker",
        expected_lease_version=1,
        expected_checkpoint_version=1,
        expected_lease_epoch=1,
        expected_engine_run_revision=1,
        recorded_at=clock(),
    )
    base_params = {
        "p_tenant_id": "tenant-a",
        "p_cognitive_run_id": run_id,
        "p_lease_id": lease["lease_id"],
        "p_recovery_owner": "recovery-worker",
        "p_expected_lease_version": 1,
        "p_expected_checkpoint_version": 1,
        "p_expected_lease_epoch": 1,
        "p_expected_engine_run_revision": 1,
        "p_recorded_at": prepared["recorded_at"],
        "p_event": prepared["lease_event"],
        "p_checkpoint": prepared["checkpoint_to_store"],
    }
    bad_tenant_event = dict(prepared["lease_event"])
    bad_tenant_event["tenant_id"] = "tenant-b"
    with pytest.raises(
        AthenaPersistenceRequestError, match="stage_lease_event_invalid"
    ):
        transport.execute(
            "recover_expired_stage_lease",
            {**base_params, "p_event": bad_tenant_event},
        )
    bad_fencing_event = dict(prepared["lease_event"])
    bad_fencing_event["worker_id"] = "worker-spoof"
    with pytest.raises(
        AthenaPersistenceRequestError, match="stage_lease_fencing_mismatch"
    ):
        transport.execute(
            "recover_expired_stage_lease",
            {**base_params, "p_event": bad_fencing_event},
        )
    early_event = dict(prepared["lease_event"])
    early_event["recorded_at"] = EVAL
    with pytest.raises(
        AthenaPersistenceRequestError, match="stage_lease_not_expired"
    ):
        transport.execute(
            "recover_expired_stage_lease",
            {
                **base_params,
                "p_recorded_at": EVAL,
                "p_event": early_event,
            },
        )
    assert store.load_latest(run_id, "tenant-a")["checkpoint_version"] == 1
    assert (
        len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 1
    )

    # A lease from an earlier restart epoch must not disturb the current run.
    clock2 = MutableClock()
    store2 = FileCognitiveRunStore(repo_root=tmp_path / "epoch", clock=clock2)
    old_run_id, _ = _seed_provisional(
        store2,
        stages=("planning", "option_deliberation"),
        key="epoch",
    )
    downstream_lease = store2.begin_stage(
        old_run_id,
        "tenant-a",
        stage="option_deliberation",
        worker_id="worker-old",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    clock2.advance(31)
    latest = store2.load_latest(old_run_id, "tenant-a")
    store2.mark_interrupted(
        old_run_id,
        "tenant-a",
        latest["checkpoint_version"],
        stage="planning",
        reason="test_epoch_interrupt",
        recorded_at=clock2(),
    )
    interrupted = store2.load_latest(old_run_id, "tenant-a")
    store2.reconcile_interrupted(
        old_run_id,
        "tenant-a",
        interrupted["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:epoch",
        stage="planning",
        recorded_at=clock2(),
    )
    reconciled = store2.load_latest(old_run_id, "tenant-a")
    store2.restart_reconciled_provisional_run(
        old_run_id,
        "tenant-a",
        reconciled["checkpoint_version"],
        reconciled["engine_record"],
        recorded_at=clock2(),
    )
    restarted = store2.load_latest(old_run_id, "tenant-a")
    assert restarted["checkpoint_version"] == 4
    new_lease = store2.begin_stage(
        old_run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-new",
        lease_seconds=300,
        recorded_at=clock2(),
    )["lease"]
    assert new_lease["attempt"] == 1
    assert new_lease["checkpoint_version"] == restarted["checkpoint_version"]
    with pytest.raises(
        StageLeaseConflict, match="stage_lease_epoch_stale"
    ):
        store2.recover_expired_stage(
            old_run_id,
            "tenant-a",
            downstream_lease["lease_id"],
            recovery_owner="recovery-worker",
            expected_lease_version=1,
            expected_checkpoint_version=restarted["checkpoint_version"],
            expected_lease_epoch=4,
            expected_engine_run_revision=restarted["engine_run_revision"],
            recorded_at=clock2(),
        )
    summary = recover_expired_stage_leases(
        store2,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=old_run_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["skipped_count"] == 1
    assert summary["actions"][0]["action"] == "skipped_stale_epoch"
    assert summary["actions"][0]["skipped_reason"] == "stage_lease_epoch_stale"
    assert summary["actions"][0]["lease_id"] == downstream_lease["lease_id"]
    after = store2.load_latest(old_run_id, "tenant-a")
    assert after["checkpoint_version"] == 4
    assert after["lifecycle_state"] == "ACTIVE"
    old_row = next(
        row
        for row in store2.list_stage_leases(
            "tenant-a", old_run_id, now=LATER
        )["leases"]
        if row["lease_id"] == downstream_lease["lease_id"]
    )
    assert old_row["status"] == "ACTIVE"
    assert old_row["lease_version"] == 1


def test_35_simulated_failure_inside_database_recovery_transaction_rolls_back():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="txn-failure")
    clock.advance(31)
    staged = []

    def fail_inside_transaction(payload):
        staged.append(payload)
        raise RuntimeError("injected recovery transaction failure")

    transport.recovery_fault = fail_inside_transaction
    with pytest.raises(CognitiveRunStorageError):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease),
        )
    assert staged and staged[0]["lease"] is not None
    assert staged[0]["checkpoint"] is not None
    assert transport.calls.count("recover_expired_stage_lease") == 1
    # Both staged writes rolled back together; no partial recovery exists.
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 1
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 1
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "ACTIVE"
    assert latest["checkpoint_version"] == 1
    row = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"][0]
    assert row["status"] == "ACTIVE"
    assert row["lease_version"] == 1
    assert row["expired"] is True

    transport.recovery_fault = None
    retry = store.recover_expired_stage(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert retry["created"] is True
    assert retry["lease_created"] is True
    assert retry["checkpoint_created"] is True
    assert retry["healed_partial_recovery"] is False
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2
    assert (
        store.load_latest(run_id, "tenant-a")["lifecycle_state"]
        == "RECOVERY_REQUIRED"
    )


def test_36_file_store_recovery_is_serialized_and_honest_about_crash_window(
    tmp_path, monkeypatch
):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, lease = _active_expired_lease(store, key="file-window")
    clock.advance(31)
    real_publish = store._publish
    failures = {"remaining": 1}

    def failing_publish(*args, **kwargs):
        if failures["remaining"] > 0:
            failures["remaining"] -= 1
            raise RuntimeError("injected file checkpoint failure")
        return real_publish(*args, **kwargs)

    monkeypatch.setattr(store, "_publish", failing_publish)
    with pytest.raises(RuntimeError, match="injected file checkpoint failure"):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease),
        )
    # The lease event was published first; the run checkpoint did not publish.
    mid = store.load_latest(run_id, "tenant-a")
    assert mid["lifecycle_state"] == "ACTIVE"
    assert mid["checkpoint_version"] == 1
    mid_lease = store.list_stage_leases(
        "tenant-a", run_id, now=LATER
    )["leases"][0]
    assert mid_lease["status"] == "RECOVERY_REQUIRED"
    assert mid_lease["lease_version"] == 2
    with pytest.raises(StageLeaseConflict):
        store.complete_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=clock(),
        )

    healed = store.recover_expired_stage(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert healed["storage_atomicity"] == (
        "serialized_file_publication_with_crash_recovery_window"
    )
    assert healed["database_transaction"] is False
    assert healed["single_transaction"] is False
    assert healed["atomic_transaction"] is False
    assert healed["created"] is True
    assert healed["lease_created"] is False
    assert healed["checkpoint_created"] is True
    assert healed["healed_partial_recovery"] is True
    assert healed["lease"]["lease_version"] == 2
    assert healed["checkpoint"]["checkpoint_version"] == 2
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    interrupted = [
        row
        for row in latest["lifecycle_history"]
        if row["event"] == "STAGE_INTERRUPTED"
    ]
    assert len(interrupted) == 1
    assert len(store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]) == 1
    leases = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    assert leases[0]["lease_version"] == 2

    monkeypatch.setattr(store, "_publish", real_publish)
    repeated = store.recover_expired_stage(
        run_id,
        "tenant-a",
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert repeated["created"] is False
    assert repeated["idempotent_replay"] is True
    assert repeated["lease"]["lease_version"] == 2
    assert repeated["checkpoint"]["checkpoint_version"] == 2


def test_37_atomic_recovery_never_reconciles_or_replays_a_stage():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="no-replay")
    clock.advance(31)
    summary = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 1
    assert summary["reconciliation_performed"] is False
    assert summary["stage_replay_performed"] is False
    assert summary["automatic_supervision"] is False
    assert summary["scheduling_owner_connected"] is False
    assert summary["manual_invocation_only"] is True
    assert summary["execution_authority"] == "none"
    action_row = summary["actions"][0]
    assert action_row["action"] == "reclaimed"
    assert action_row["lease_created"] is True
    assert action_row["checkpoint_created"] is True
    assert action_row["storage_atomicity"] == "single_database_transaction"
    assert action_row["reconciliation_performed"] is False
    assert action_row["stage_replay_performed"] is False
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["recovery_state"]["stage_completion_known"] is False
    assert latest["engine_record"]["stages"][0]["status"] == "PLANNED"
    resumed = store.resume_state(run_id, "tenant-a")
    assert resumed["can_resume"] is False
    assert resumed["required_action"] == "reconcile_interrupted_stage"
    with pytest.raises(CognitiveRunRecoveryRequired):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id="worker-b",
            lease_seconds=30,
            recorded_at=clock(),
        )
    clock.advance(5)
    store.reconcile_interrupted(
        run_id,
        "tenant-a",
        latest["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:atomic",
        stage="planning",
        recorded_at=clock(),
    )
    reconciled = store.load_latest(run_id, "tenant-a")
    assert reconciled["lifecycle_state"] == "ACTIVE"
    assert reconciled["engine_record"]["stages"][0]["status"] == "PLANNED"
    retry = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-b",
        lease_seconds=30,
        recorded_at=clock(),
    )["lease"]
    assert retry["status"] == "ACTIVE"
    assert retry["attempt"] == 2


def test_38_retired_run_rejects_atomic_recovery_without_side_effects():
    clock = MutableClock()
    transport, store = _engine_db(clock)
    run_id, lease = _active_expired_lease(store, key="retired-atomic")
    clock.advance(31)
    latest = store.load_latest(run_id, "tenant-a")
    store.retire_run(
        run_id,
        "tenant-a",
        latest["checkpoint_version"],
        reason="test_retire_atomic",
        recorded_at=clock(),
    )
    checkpoint_count = len(transport.checkpoints[("tenant-a", run_id)])
    lease_count = len(
        transport.leases[("tenant-a", run_id, lease["lease_id"])]
    )
    with pytest.raises(CognitiveRunRetired):
        store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease),
        )
    assert len(transport.checkpoints[("tenant-a", run_id)]) == checkpoint_count
    assert (
        len(transport.leases[("tenant-a", run_id, lease["lease_id"])])
        == lease_count
    )
    summary = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["skipped_count"] == 1
    assert summary["actions"][0]["action"] == "skipped_retired"
    assert (
        store.load_latest(run_id, "tenant-a")["lifecycle_state"] == "RETIRED"
    )
    assert len(transport.checkpoints[("tenant-a", run_id)]) == checkpoint_count
    assert (
        len(transport.leases[("tenant-a", run_id, lease["lease_id"])])
        == lease_count
    )


def test_39_multi_lease_recovery_uses_one_run_transition_and_single_rpcs():
    clock = MutableClock()
    transport = InMemoryEmpireDbTransport()
    store = EmpireDbCognitiveRunStore(transport, clock=clock)
    stages = ("option_deliberation", "planning", "strategy_generation")
    run_id = seed_lease_run(
        store, key="multi-atomic", stages=stages, task_id="multi-atomic"
    )
    leases = [
        store.begin_stage(
            run_id,
            "tenant-a",
            stage=stage,
            worker_id=f"worker-{stage}",
            lease_seconds=30,
            recorded_at=EVAL,
        )["lease"]
        for stage in stages
    ]
    clock.advance(31)
    transport.calls.clear()
    summary = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 3
    assert summary["processed_lease_count"] == 3
    assert summary["reconciliation_performed"] is False
    assert summary["stage_replay_performed"] is False
    assert _write_calls(transport) == ["recover_expired_stage_lease"] * 3
    assert sum(
        1 for row in summary["actions"] if row["checkpoint_created"]
    ) == 1
    assert sum(1 for row in summary["actions"] if row["lease_created"]) == 3
    assert all(
        row["storage_atomicity"] == "single_database_transaction"
        for row in summary["actions"]
    )
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["checkpoint_version"] == 2
    interrupted = [
        row
        for row in latest["lifecycle_history"]
        if row["event"] == "STAGE_INTERRUPTED"
    ]
    assert len(interrupted) == 1
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    for lease in leases:
        chain = transport.leases[(
            "tenant-a",
            run_id,
            lease["lease_id"],
        )]
        assert [row["status"] for row in chain] == [
            "ACTIVE",
            "RECOVERY_REQUIRED",
        ]
        assert chain[-1]["recovery_owner"] == "recovery-worker"
        assert chain[-1]["lease_version"] == 2

    transport.calls.clear()
    repeated = recover_expired_stage_leases(
        store,
        "tenant-a",
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert repeated["reclaimed_count"] == 0
    assert repeated["already_recovery_required_count"] == 3
    assert len(transport.checkpoints[("tenant-a", run_id)]) == 2
    assert all(
        len(transport.leases[("tenant-a", run_id, lease["lease_id"])]) == 2
        for lease in leases
    )
    assert all(
        row["idempotent"] is True for row in repeated["actions"]
    )


def test_40_migration_080_atomic_recovery_rpc_contract_and_guards():
    migration_path = (
        Path(empire_os.__file__).resolve().parent.parent
        / "migrations/empiredb/080_athena_cognitive_run_persistence_held.sql"
    )
    migration = migration_path.read_text(encoding="utf-8")
    assert "PREPARED ONLY. HELD." in migration
    marker = (
        "CREATE OR REPLACE FUNCTION "
        "public.athena_recover_expired_cognitive_stage_lease("
    )
    assert marker in migration
    body = migration.split(marker, 1)[1].split("\n$$;", 1)[0]
    assert "FOR UPDATE;" in body
    assert "FOR UPDATE;" not in body.split(
        "SELECT * INTO v_latest_lease", 1
    )[1].split("IF NOT FOUND THEN", 1)[0]
    assert (
        "GRANT SELECT, INSERT ON public.athena_cognitive_stage_lease_events "
        "TO empire_athena_runtime;"
    ) in migration
    assert "FOR UPDATE;" not in migration.split(
        "SELECT * INTO v_latest FROM public.athena_cognitive_stage_lease_events", 1
    )[1].split("IF NOT FOUND THEN", 1)[0]
    assert "INSERT INTO public.athena_cognitive_stage_lease_events" in body
    assert "INSERT INTO public.athena_cognitive_run_checkpoints" in body
    assert "UPDATE public.athena_cognitive_runs" in body
    assert "COMMIT" not in body
    for token in (
        "cognitive_run_retired",
        "stage_lease_epoch_stale",
        "stage_lease_engine_revision_stale",
        "stage_lease_fencing_mismatch",
        "stage_lease_not_expired",
        "stage_lease_not_active",
        "stale_stage_lease_version",
        "stage_lease_recovery_invalid",
        "stage_lease_reconciled",
        "stage_lease_superseded",
        "stage_lease_version_invalid",
        "checkpoint_version_invalid",
        "requested_recovery_owner",
        "interrupted_stage_already_completed",
        "single_database_transaction",
        "RECOVERY_REQUIRED",
    ):
        assert token in body
    assert (
        "GRANT EXECUTE ON FUNCTION "
        "public.athena_recover_expired_cognitive_stage_lease"
        "(text,text,text,text,integer,integer,integer,integer,"
        "timestamptz,jsonb,jsonb) TO empire_athena_runtime;"
    ) in migration
    assert (
        "REVOKE ALL ON FUNCTION "
        "public.athena_recover_expired_cognitive_stage_lease"
    ) in migration
    assert "TO empiredb_app" not in migration
    sql, keys, json_keys = _OPERATIONS["recover_expired_stage_lease"]
    assert sql.startswith(
        "select public.athena_recover_expired_cognitive_stage_lease("
    )
    assert keys == (
        "p_tenant_id",
        "p_cognitive_run_id",
        "p_lease_id",
        "p_recovery_owner",
        "p_expected_lease_version",
        "p_expected_checkpoint_version",
        "p_expected_lease_epoch",
        "p_expected_engine_run_revision",
        "p_recorded_at",
        "p_event",
        "p_checkpoint",
    )
    assert json_keys == frozenset({"p_event", "p_checkpoint"})
    # The migration declares exactly one recovery RPC and no second path.
    assert migration.count(
        "CREATE OR REPLACE FUNCTION "
        "public.athena_recover_expired_cognitive_stage_lease("
    ) == 1
    assert "athena_reclaim_expired_cognitive_stage" not in migration
    # Regression guards from live PostgreSQL 18 validation.
    assert "GET DIAGNOSTICS v_inserted = ROW_COUNT;" in migration
    assert (
        "IF v_inserted = 0 OR v_run.latest_checkpoint_version <> 1 THEN"
        in migration
    )
    assert "IF v_run.latest_checkpoint_version >= 1 THEN" not in migration
    assert "COALESCE((other.event->>'attempt')::integer, 0)" in body
    assert "p_checkpoint->>'task_id' IS DISTINCT FROM v_run.task_id" in body
    assert STAGE_PLAN[0] == "intake"


def test_41_delayed_duplicate_recovery_after_reconciliation_does_not_reopen_run(
    tmp_path,
):
    for store_kind in ("db", "file"):
        for resolution, start_new_lease in (
            ("CONFIRMED_NOT_COMPLETED", False),
            ("CONFIRMED_NOT_COMPLETED", True),
            ("CONFIRMED_COMPLETED", False),
        ):
            label = f"{store_kind}-{resolution}-{int(start_new_lease)}"
            clock = MutableClock()
            if store_kind == "file":
                store = FileCognitiveRunStore(
                    repo_root=tmp_path / label, clock=clock
                )
                transport = None
            else:
                transport, store = _engine_db(clock)
            run_id, lease = _active_expired_lease(store, key=label)
            clock.advance(31)
            first = store.recover_expired_stage(
                run_id,
                "tenant-a",
                lease["lease_id"],
                recorded_at=clock(),
                **_recover_args(lease),
            )
            assert first["checkpoint"]["lifecycle_state"] == (
                "RECOVERY_REQUIRED"
            )
            clock.advance(5)
            store.reconcile_interrupted(
                run_id,
                "tenant-a",
                first["checkpoint"]["checkpoint_version"],
                resolution=resolution,
                evidence_ref=f"recovery:test:{label}",
                stage="planning",
                recorded_at=clock(),
            )
            reconciled = store.load_latest(run_id, "tenant-a")
            assert reconciled["lifecycle_state"] == "ACTIVE"
            assert reconciled["checkpoint_version"] == 3
            new_lease = None
            if start_new_lease:
                new_lease = store.begin_stage(
                    run_id,
                    "tenant-a",
                    stage="planning",
                    worker_id="worker-new",
                    lease_seconds=300,
                    recorded_at=clock(),
                )["lease"]
                assert new_lease["attempt"] == 2
            checkpoints_before = (
                len(transport.checkpoints[("tenant-a", run_id)])
                if transport is not None
                else None
            )
            with pytest.raises(StageLeaseConflict) as excinfo:
                store.recover_expired_stage(
                    run_id,
                    "tenant-a",
                    lease["lease_id"],
                    recorded_at=clock(),
                    **_recover_args(
                        lease,
                        recovery_owner="late-recovery",
                        expected_checkpoint_version=3,
                    ),
                )
            assert "stage_lease_reconciled" in str(
                excinfo.value
            ) or "stage_lease_superseded" in str(excinfo.value)
            after = store.load_latest(run_id, "tenant-a")
            assert after["lifecycle_state"] == "ACTIVE"
            assert after["checkpoint_version"] == 3
            interrupted = [
                row
                for row in after["lifecycle_history"]
                if row["event"] == "STAGE_INTERRUPTED"
            ]
            assert len(interrupted) == 1
            leases = store.list_stage_leases(
                "tenant-a", run_id, now=LATER
            )["leases"]
            old_row = next(
                row
                for row in leases
                if row["lease_id"] == lease["lease_id"]
            )
            assert old_row["status"] == "RECOVERY_REQUIRED"
            assert old_row["lease_version"] == 2
            if new_lease is not None:
                new_row = next(
                    row
                    for row in leases
                    if row["lease_id"] == new_lease["lease_id"]
                )
                assert new_row["status"] == "ACTIVE"
                assert new_row["lease_version"] == 1
            if transport is not None:
                assert (
                    len(transport.checkpoints[("tenant-a", run_id)])
                    == checkpoints_before
                )
                assert (
                    len(
                        transport.leases[
                            ("tenant-a", run_id, lease["lease_id"])
                        ]
                    )
                    == 2
                )
            summary = recover_expired_stage_leases(
                store,
                "tenant-a",
                recovery_owner="recovery-worker",
                cognitive_run_id=run_id,
            )
            assert summary["reclaimed_count"] == 0
            assert (
                store.load_latest(run_id, "tenant-a")["lifecycle_state"]
                == "ACTIVE"
            )
            assert (
                store.load_latest(run_id, "tenant-a")["checkpoint_version"]
                == 3
            )


def test_42_stale_worker_completion_racing_database_recovery_is_fenced():
    clock = MutableClock()
    transport = InMemoryEmpireDbTransport()
    store = EmpireDbCognitiveRunStore(transport, clock=clock)
    run_id, lease = _active_expired_lease(store, key="worker-race-db")
    paused = threading.Event()
    resume = threading.Event()
    worker_ident = {}
    original_execute = transport.execute

    def racing_execute(name, params):
        if (
            worker_ident.get("id") == threading.get_ident()
            and name == "append_stage_lease_event"
            and (params.get("p_event") or {}).get("status") == "COMPLETED"
        ):
            paused.set()
            if not resume.wait(10):
                raise RuntimeError("worker race timeout")
        return original_execute(name, params)

    transport.execute = racing_execute

    def stale_complete():
        worker_ident["id"] = threading.get_ident()
        return store.complete_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=EVAL,
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(stale_complete)
        assert paused.wait(10)
        clock.advance(31)
        recovered = store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_checkpoint_version=1),
        )
        assert recovered["created"] is True
        assert recovered["lease_created"] is True
        resume.set()
        with pytest.raises(StageLeaseConflict):
            future.result(timeout=10)
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["checkpoint_version"] == 2
    events = transport.leases[("tenant-a", run_id, lease["lease_id"])]
    assert [row["status"] for row in events] == [
        "ACTIVE",
        "RECOVERY_REQUIRED",
    ]
    assert events[-1]["lease_version"] == 2


def test_43_stale_worker_completion_racing_file_recovery_is_fenced(
    tmp_path, monkeypatch
):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path, clock=clock)
    run_id, lease = _active_expired_lease(store, key="worker-race-file")
    paused = threading.Event()
    resume = threading.Event()
    worker_ident = {}
    real_persist = store._persist_lease_event

    def racing_persist(*args, **kwargs):
        event = kwargs.get("event") or {}
        if (
            worker_ident.get("id") == threading.get_ident()
            and event.get("status") == "COMPLETED"
        ):
            paused.set()
            if not resume.wait(10):
                raise RuntimeError("worker race timeout")
        return real_persist(*args, **kwargs)

    monkeypatch.setattr(store, "_persist_lease_event", racing_persist)

    def stale_complete():
        worker_ident["id"] = threading.get_ident()
        return store.complete_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=EVAL,
        )

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(stale_complete)
        assert paused.wait(10)
        clock.advance(31)
        recovered = store.recover_expired_stage(
            run_id,
            "tenant-a",
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_checkpoint_version=1),
        )
        assert recovered["created"] is True
        assert recovered["lease_created"] is True
        resume.set()
        with pytest.raises(StageLeaseConflict):
            future.result(timeout=10)
    latest = store.load_latest(run_id, "tenant-a")
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["checkpoint_version"] == 2
    leases = store.list_stage_leases("tenant-a", run_id, now=LATER)["leases"]
    assert len(leases) == 1
    assert leases[0]["status"] == "RECOVERY_REQUIRED"
    assert leases[0]["lease_version"] == 2


def test_44_second_attempt_lease_is_recoverable_after_reconciliation(tmp_path):
    for store_kind in ("db", "file"):
        clock = MutableClock()
        if store_kind == "file":
            store = FileCognitiveRunStore(
                repo_root=tmp_path / store_kind, clock=clock
            )
        else:
            _, store = _engine_db(clock)
        run_id, first_lease = _active_expired_lease(
            store, key=f"second-attempt-{store_kind}"
        )
        clock.advance(31)
        first = store.recover_expired_stage(
            run_id,
            "tenant-a",
            first_lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(first_lease),
        )
        assert first["checkpoint"]["lifecycle_state"] == "RECOVERY_REQUIRED"
        clock.advance(5)
        store.reconcile_interrupted(
            run_id,
            "tenant-a",
            first["checkpoint"]["checkpoint_version"],
            resolution="CONFIRMED_NOT_COMPLETED",
            evidence_ref=f"recovery:test:second-attempt:{store_kind}",
            stage="planning",
            recorded_at=clock(),
        )
        reconciled = store.load_latest(run_id, "tenant-a")
        assert reconciled["lifecycle_state"] == "ACTIVE"
        second_lease = store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id="worker-b",
            lease_seconds=30,
            recorded_at=clock(),
        )["lease"]
        assert second_lease["attempt"] == 2
        assert second_lease["lease_version"] == 1
        clock.advance(31)
        second = store.recover_expired_stage(
            run_id,
            "tenant-a",
            second_lease["lease_id"],
            recovery_owner="recovery-worker",
            expected_lease_version=second_lease["lease_version"],
            expected_checkpoint_version=reconciled["checkpoint_version"],
            expected_lease_epoch=1,
            expected_engine_run_revision=1,
            recorded_at=clock(),
        )
        assert second["created"] is True
        assert second["lease_created"] is True
        assert second["checkpoint_created"] is True
        assert second["healed_partial_recovery"] is False
        assert second["lease"]["status"] == "RECOVERY_REQUIRED"
        assert second["lease"]["lease_version"] == 2
        assert second["checkpoint"]["lifecycle_state"] == (
            "RECOVERY_REQUIRED"
        )
        assert second["checkpoint"]["checkpoint_version"] == (
            reconciled["checkpoint_version"] + 1
        )
        assert second["checkpoint"]["recovery_state"][
            "interrupted_stage"
        ] == "planning"
        assert second["recovery_evidence_ref"] == (
            f"stage_lease:{second_lease['lease_id']}:v2"
        )
        latest = store.load_latest(run_id, "tenant-a")
        assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
        assert latest["checkpoint_version"] == second["run_checkpoint_version"]
        # The superseded first-attempt lease still cannot reopen the run.
        with pytest.raises(StageLeaseConflict) as excinfo:
            store.recover_expired_stage(
                run_id,
                "tenant-a",
                first_lease["lease_id"],
                recovery_owner="late-recovery",
                expected_lease_version=first_lease["lease_version"] + 1,
                expected_checkpoint_version=latest["checkpoint_version"],
                expected_lease_epoch=1,
                expected_engine_run_revision=1,
                recorded_at=clock(),
            )
        assert "stage_lease_superseded" in str(excinfo.value)
        summary = recover_expired_stage_leases(
            store,
            "tenant-a",
            recovery_owner="recovery-worker",
            cognitive_run_id=run_id,
        )
        assert summary["reclaimed_count"] == 0
        assert (
            store.load_latest(run_id, "tenant-a")["checkpoint_version"]
            == latest["checkpoint_version"]
        )
