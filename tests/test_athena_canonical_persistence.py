"""Canonical EmpireDB contract, stage leases and acceptance receipt tests.

The EmpireDB adapter tests use an in-memory transport that mirrors the
bounded migration-080 RPC contract. They do not claim live database
connectivity; migration 080 is HELD and the production DSN is not configured.
"""
from datetime import datetime
from pathlib import Path
import re
import threading
from typing import Any

import pytest

import empire_os
from empire_os.athena_empiredb_transport import (
    AthenaEmpireDbTransport,
    AthenaPersistenceRequestError,
    AthenaPersistenceUnavailable,
)
from empire_os.cognitive_engine import run_cognitive_engine
from empire_os.cognitive_stage_leases import STAGE_PLAN
from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunNotFound,
    CognitiveRunRecoveryRequired,
    CognitiveRunStorageUnavailable,
    CognitiveRunStoreError,
    FileCognitiveRunStore,
    StageLeaseConflict,
    StageLeaseExpired,
)
from empire_os.empire_cognitive_run_store import EmpireDbCognitiveRunStore
from empire_os.experience_memory import (
    load_verified_experiences,
    record_experience_candidate,
    record_run_experience,
)
from test_athena_persistent_lifecycle import (
    EVAL,
    EVAL_DT,
    EVAL_LATER,
    TestAcceptanceVerifier,
    acceptance_receipt_for,
    make_options,
    make_task,
    owner_verified_record,
    set_acceptance_context,
    start_run,
)


class InMemoryEmpireDbTransport:
    """Test double mirroring migration-080 RPC semantics; not a live database."""

    def __init__(self):
        self.checkpoints: dict[tuple[str, str], list[dict[str, Any]]] = {}
        self.leases: dict[tuple[str, str, str], list[dict[str, Any]]] = {}
        self.calls: list[str] = []
        self.recovery_fault: Any = None
        self._lock = threading.RLock()

    def execute(self, name: str, params: dict[str, Any]) -> Any:
        with self._lock:
            self.calls.append(name)
            return self._execute(name, params)

    def _execute(self, name: str, params: dict[str, Any]) -> Any:
        if name == "append_checkpoint":
            tenant = params["p_tenant_id"]
            run_id = params["p_cognitive_run_id"]
            expected = params["p_expected_version"]
            checkpoint = params["p_checkpoint"]
            version = expected + 1
            chain = self.checkpoints.setdefault((tenant, run_id), [])
            for row in chain:
                if row["checkpoint_version"] == version:
                    return {"created": False, "checkpoint": row}
            if expected == 0:
                if chain:
                    raise AthenaPersistenceRequestError("stale_checkpoint_version")
                if checkpoint.get("previous_checkpoint_digest") is not None:
                    raise AthenaPersistenceRequestError("checkpoint_chain_start_invalid")
            else:
                if not chain:
                    raise AthenaPersistenceRequestError("cognitive_run_not_found")
                latest = chain[-1]
                if latest["checkpoint_version"] != expected:
                    raise AthenaPersistenceRequestError("stale_checkpoint_version")
                if (
                    checkpoint.get("previous_checkpoint_digest")
                    != latest["checkpoint_digest"]
                ):
                    raise AthenaPersistenceRequestError(
                        "checkpoint_previous_digest_mismatch"
                    )
                if checkpoint.get("task_id") != latest["task_id"]:
                    raise AthenaPersistenceRequestError("checkpoint_task_mismatch")
            chain.append(checkpoint)
            return {"created": True, "checkpoint": checkpoint}
        if name == "read_checkpoints":
            chain = self.checkpoints.get(
                (params["p_tenant_id"], params["p_cognitive_run_id"]), []
            )
            return list(chain)
        if name == "list_runs":
            tenant = params["p_tenant_id"]
            rows = [
                {"cognitive_run_id": run_id}
                for (row_tenant, run_id), chain in sorted(self.checkpoints.items())
                if row_tenant == tenant and chain
            ]
            return rows[: min(int(params.get("p_limit", 200)), 200)]
        if name == "append_stage_lease_event":
            tenant = params["p_tenant_id"]
            run_id = params["p_cognitive_run_id"]
            lease_id = params["p_lease_id"]
            expected = params["p_expected_version"]
            event = params["p_event"]
            version = expected + 1
            chain = self.leases.setdefault((tenant, run_id, lease_id), [])
            for row in chain:
                if row["lease_version"] == version:
                    return {"created": False, "event": row}
            if (tenant, run_id) not in self.checkpoints:
                raise AthenaPersistenceRequestError("cognitive_run_not_found")
            if expected == 0:
                if chain:
                    raise AthenaPersistenceRequestError("stale_stage_lease_version")
                if event.get("previous_event_digest") is not None:
                    raise AthenaPersistenceRequestError("stage_lease_chain_start_invalid")
                lease_epoch = 1
                run_chain = self.checkpoints.get((tenant, run_id)) or []
                if run_chain:
                    for row in run_chain[-1].get("lifecycle_history") or []:
                        if (
                            isinstance(row, dict)
                            and row.get("event")
                            in {"RUN_INITIALIZED", "RUN_RESTARTED"}
                            and isinstance(row.get("checkpoint_version"), int)
                        ):
                            lease_epoch = max(
                                lease_epoch, row["checkpoint_version"]
                            )
                if event.get("status") == "ACTIVE":
                    for (row_tenant, row_run, _), other_chain in self.leases.items():
                        if (
                            row_tenant == tenant
                            and row_run == run_id
                            and other_chain
                            and other_chain[-1].get("status") == "ACTIVE"
                            and other_chain[-1].get("stage") == event.get("stage")
                            and other_chain[-1].get("engine_run_revision")
                            == event.get("engine_run_revision")
                            and int(
                                other_chain[-1].get("checkpoint_version") or 0
                            )
                            >= lease_epoch
                        ):
                            raise AthenaPersistenceRequestError(
                                "stage_lease_conflict"
                            )
            else:
                if not chain:
                    raise AthenaPersistenceRequestError("stage_lease_not_found")
                latest = chain[-1]
                if latest["lease_version"] != expected:
                    raise AthenaPersistenceRequestError("stale_stage_lease_version")
                if event.get("previous_event_digest") != latest["event_digest"]:
                    raise AthenaPersistenceRequestError(
                        "stage_lease_previous_digest_mismatch"
                    )
            chain.append(event)
            return {"created": True, "event": event}
        if name == "read_stage_lease_events":
            tenant = params["p_tenant_id"]
            run_filter = params.get("p_cognitive_run_id")
            rows = []
            for (row_tenant, run_id, _), chain in sorted(self.leases.items()):
                if row_tenant == tenant and (run_filter is None or run_id == run_filter):
                    rows.extend(chain)
            return rows
        if name == "recover_expired_stage_lease":
            return self._recover_expired_stage_lease(params)
        raise AthenaPersistenceRequestError("unsupported_athena_persistence_rpc")

    @staticmethod
    def _parse_ts(value: Any) -> datetime:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))

    @staticmethod
    def _ts_equal(left: Any, right: Any) -> bool:
        try:
            return InMemoryEmpireDbTransport._parse_ts(
                left
            ) == InMemoryEmpireDbTransport._parse_ts(right)
        except (TypeError, ValueError):
            return False

    def _recover_expired_stage_lease(self, params: dict[str, Any]) -> dict[str, Any]:
        tenant = params["p_tenant_id"]
        run_id = params["p_cognitive_run_id"]
        lease_id = params["p_lease_id"]
        owner = params["p_recovery_owner"]
        expected_lease_version = params["p_expected_lease_version"]
        expected_checkpoint_version = params["p_expected_checkpoint_version"]
        expected_epoch = params["p_expected_lease_epoch"]
        expected_revision = params["p_expected_engine_run_revision"]
        recorded_at = params["p_recorded_at"]
        event = params["p_event"]
        checkpoint = params["p_checkpoint"]
        if (
            not isinstance(tenant, str)
            or not tenant.strip()
            or len(tenant) > 256
            or not isinstance(run_id, str)
            or re.fullmatch(r"athena-crun:[0-9a-f]{32}", run_id) is None
            or not isinstance(lease_id, str)
            or re.fullmatch(r"athena-lease:[0-9a-f]{32}", lease_id) is None
            or not isinstance(owner, str)
            or not owner.strip()
            or len(owner) > 256
            or isinstance(expected_lease_version, bool)
            or not isinstance(expected_lease_version, int)
            or expected_lease_version < 1
            or isinstance(expected_checkpoint_version, bool)
            or not isinstance(expected_checkpoint_version, int)
            or not 1 <= expected_checkpoint_version <= 512
            or isinstance(expected_epoch, bool)
            or not isinstance(expected_epoch, int)
            or not 1 <= expected_epoch <= 512
            or isinstance(expected_revision, bool)
            or not isinstance(expected_revision, int)
            or not 1 <= expected_revision <= 1000
            or not isinstance(recorded_at, str)
            or not isinstance(event, dict)
        ):
            raise AthenaPersistenceRequestError("stage_lease_recovery_invalid")
        owner = owner.strip()
        recorded_dt = self._parse_ts(recorded_at)
        chain = self.checkpoints.get((tenant, run_id))
        if not chain:
            raise AthenaPersistenceRequestError("cognitive_run_not_found")
        latest = chain[-1]
        if latest["lifecycle_state"] == "RETIRED":
            raise AthenaPersistenceRequestError("cognitive_run_retired")
        lease_epoch = 1
        for row in latest.get("lifecycle_history") or []:
            if (
                isinstance(row, dict)
                and row.get("event") in {"RUN_INITIALIZED", "RUN_RESTARTED"}
                and isinstance(row.get("checkpoint_version"), int)
            ):
                lease_epoch = max(lease_epoch, row["checkpoint_version"])
        if expected_epoch != lease_epoch:
            raise AthenaPersistenceRequestError("stage_lease_epoch_stale")
        if expected_revision != latest["engine_run_revision"]:
            raise AthenaPersistenceRequestError("stage_lease_engine_revision_stale")
        if (
            event.get("schema_version") != "athena.cognitive_stage_lease_event.v1"
            or event.get("tenant_id") != tenant
            or event.get("cognitive_run_id") != run_id
            or event.get("lease_id") != lease_id
            or event.get("status") != "RECOVERY_REQUIRED"
            or event.get("execution_authority") != "none"
        ):
            raise AthenaPersistenceRequestError("stage_lease_event_invalid")
        lease_chain = self.leases.get((tenant, run_id, lease_id), [])
        if not lease_chain:
            raise AthenaPersistenceRequestError("stage_lease_not_found")
        latest_lease = lease_chain[-1]
        stage = latest_lease.get("stage")
        if latest_lease.get("engine_run_revision") != expected_revision:
            raise AthenaPersistenceRequestError("stage_lease_engine_revision_stale")
        lease_checkpoint_version = latest_lease.get("checkpoint_version")
        if (
            not isinstance(lease_checkpoint_version, int)
            or lease_checkpoint_version < lease_epoch
        ):
            raise AthenaPersistenceRequestError("stage_lease_epoch_stale")
        if latest_lease.get("status") in {"ACTIVE", "RECOVERY_REQUIRED"}:
            for (row_tenant, row_run, other_id), other_chain in self.leases.items():
                if (
                    row_tenant != tenant
                    or row_run != run_id
                    or other_id == lease_id
                    or not other_chain
                ):
                    continue
                other = other_chain[-1]
                if (
                    other.get("stage") == stage
                    and other.get("engine_run_revision") == expected_revision
                    and int(other.get("checkpoint_version") or 0) >= lease_epoch
                    and int(other.get("attempt") or 0)
                    > int(latest_lease.get("attempt") or 0)
                ):
                    raise AthenaPersistenceRequestError("stage_lease_superseded")
            for row in latest.get("lifecycle_history") or []:
                if (
                    isinstance(row, dict)
                    and row.get("event") == "INTERRUPTION_RECONCILED"
                    and row.get("stage") == stage
                    and isinstance(row.get("recorded_at"), str)
                    and self._parse_ts(row["recorded_at"])
                    > self._parse_ts(latest_lease.get("recorded_at"))
                ):
                    raise AthenaPersistenceRequestError("stage_lease_reconciled")
        lease_created = False
        checkpoint_created = False
        healed = False
        new_event = None
        new_checkpoint = None
        if latest_lease.get("status") == "ACTIVE":
            if latest_lease.get("lease_version") != expected_lease_version:
                raise AthenaPersistenceRequestError("stale_stage_lease_version")
            if not (
                event.get("stage") == stage
                and event.get("worker_id") == latest_lease.get("worker_id")
                and event.get("attempt") == latest_lease.get("attempt")
                and event.get("stage_digest") == latest_lease.get("stage_digest")
                and event.get("lease_version")
                == latest_lease["lease_version"] + 1
                and event.get("previous_event_digest")
                == latest_lease.get("event_digest")
                and event.get("engine_run_revision")
                == latest_lease.get("engine_run_revision")
                and event.get("checkpoint_version")
                == latest_lease.get("checkpoint_version")
                and self._ts_equal(
                    event.get("expires_at"), latest_lease.get("expires_at")
                )
                and self._ts_equal(
                    event.get("acquired_at"), latest_lease.get("acquired_at")
                )
                and event.get("lease_ttl_seconds")
                == latest_lease.get("lease_ttl_seconds")
                and event.get("recovery_owner") == owner
                and event.get("reason") == "stage_lease_expired"
                and self._ts_equal(event.get("recorded_at"), recorded_at)
                and isinstance(event.get("event_digest"), str)
                and len(event["event_digest"]) == 64
            ):
                raise AthenaPersistenceRequestError("stage_lease_fencing_mismatch")
            if self._parse_ts(latest_lease["expires_at"]) > recorded_dt:
                raise AthenaPersistenceRequestError("stage_lease_not_expired")
            lease_version_after = latest_lease["lease_version"] + 1
            if lease_version_after > 200:
                raise AthenaPersistenceRequestError("stage_lease_version_invalid")
            evidence_ref = f"stage_lease:{lease_id}:v{lease_version_after}"
            result_lease = dict(event)
            lease_created = True
            new_event = dict(event)
        elif latest_lease.get("status") == "RECOVERY_REQUIRED":
            if expected_lease_version > latest_lease["lease_version"]:
                raise AthenaPersistenceRequestError("stale_stage_lease_version")
            lease_version_after = latest_lease["lease_version"]
            evidence_ref = f"stage_lease:{lease_id}:v{lease_version_after}"
            result_lease = dict(latest_lease)
        else:
            raise AthenaPersistenceRequestError("stage_lease_not_active")

        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            result_checkpoint = dict(latest)
        else:
            if latest["checkpoint_version"] != expected_checkpoint_version:
                raise AthenaPersistenceRequestError("stale_checkpoint_version")
            if latest["checkpoint_version"] >= 512:
                raise AthenaPersistenceRequestError("checkpoint_version_invalid")
            if not isinstance(checkpoint, dict):
                raise AthenaPersistenceRequestError("stage_lease_recovery_invalid")
            recovery_state = checkpoint.get("recovery_state")
            lifecycle_history = checkpoint.get("lifecycle_history")
            engine_record = checkpoint.get("engine_record")
            if (
                not isinstance(recovery_state, dict)
                or not isinstance(lifecycle_history, list)
                or not lifecycle_history
                or not isinstance(lifecycle_history[-1], dict)
                or not isinstance(engine_record, dict)
                or not isinstance(engine_record.get("stages"), list)
            ):
                raise AthenaPersistenceRequestError("stage_lease_recovery_invalid")
            last_lifecycle = lifecycle_history[-1]
            if not (
                checkpoint.get("schema_version")
                == "athena.cognitive_checkpoint.v1"
                and checkpoint.get("tenant_id") == tenant
                and checkpoint.get("cognitive_run_id") == run_id
                and checkpoint.get("checkpoint_version")
                == latest["checkpoint_version"] + 1
                and checkpoint.get("previous_checkpoint_digest")
                == latest["checkpoint_digest"]
                and checkpoint.get("lifecycle_state") == "RECOVERY_REQUIRED"
                and isinstance(checkpoint.get("checkpoint_digest"), str)
                and len(checkpoint["checkpoint_digest"]) == 64
                and isinstance(checkpoint.get("submission_digest"), str)
                and len(checkpoint["submission_digest"]) == 64
                and checkpoint.get("engine_run_revision")
                == latest["engine_run_revision"]
                and engine_record == latest["engine_record"]
                and recovery_state.get("state") == "RECONCILIATION_REQUIRED"
                and recovery_state.get("interrupted_stage") == stage
                and recovery_state.get("reason") == "stage_lease_expired"
                and recovery_state.get("recovery_owner") == owner
                and recovery_state.get("recovery_evidence_ref") == evidence_ref
                and recovery_state.get("previous_lifecycle_state")
                == latest["lifecycle_state"]
                and recovery_state.get("execution_authority") == "none"
                and recovery_state.get("stage_completion_known") is False
                and recovery_state.get("requires_evidence_for_resolution") is True
                and self._ts_equal(
                    recovery_state.get("recorded_at"), recorded_at
                )
                and self._ts_equal(checkpoint.get("recorded_at"), recorded_at)
                and last_lifecycle.get("event") == "STAGE_INTERRUPTED"
                and last_lifecycle.get("stage") == stage
                and last_lifecycle.get("reason") == "stage_lease_expired"
                and last_lifecycle.get("evidence_ref") == evidence_ref
                and last_lifecycle.get("lifecycle_state") == "RECOVERY_REQUIRED"
                and last_lifecycle.get("checkpoint_version")
                == latest["checkpoint_version"] + 1
            ):
                raise AthenaPersistenceRequestError("stage_lease_recovery_invalid")
            stage_rows = [
                row
                for row in engine_record["stages"]
                if isinstance(row, dict) and row.get("stage") == stage
            ]
            if not stage_rows:
                raise AthenaPersistenceRequestError("stage_lease_recovery_invalid")
            if not any(row.get("status") != "COMPLETED" for row in stage_rows):
                raise AthenaPersistenceRequestError(
                    "interrupted_stage_already_completed"
                )
            result_checkpoint = dict(checkpoint)
            checkpoint_created = True
            healed = latest_lease.get("status") == "RECOVERY_REQUIRED"
            new_checkpoint = dict(checkpoint)

        if self.recovery_fault is not None:
            self.recovery_fault(
                {
                    "lease": new_event,
                    "checkpoint": new_checkpoint,
                    "stage": stage,
                }
            )
        # Staged writes commit together only after every check succeeds.
        if new_event is not None:
            lease_chain.append(new_event)
        if new_checkpoint is not None:
            chain.append(new_checkpoint)
        created = lease_created or checkpoint_created
        return {
            "schema_version": "athena.cognitive_stage_lease_recovery_result.v1",
            "created": created,
            "idempotent_replay": not created,
            "lease_created": lease_created,
            "checkpoint_created": checkpoint_created,
            "healed_partial_recovery": healed,
            "lease": result_lease,
            "checkpoint": result_checkpoint,
            "run_lifecycle_state": "RECOVERY_REQUIRED",
            "run_checkpoint_version": result_checkpoint["checkpoint_version"],
            "recovery_evidence_ref": evidence_ref,
            "recovery_owner": result_lease.get("recovery_owner") or owner,
            "requested_recovery_owner": owner,
            "expected_lease_version": expected_lease_version,
            "expected_lease_epoch": expected_epoch,
            "expected_engine_run_revision": expected_revision,
            "storage_atomicity": "single_database_transaction",
            "database_transaction": True,
            "single_transaction": True,
            "atomic_transaction": True,
            "reconciliation_performed": False,
            "stage_replay_performed": False,
            "execution_authority": "none",
        }


def start_db_run(transport, *, key="db-run", task_id="athena-db-1"):
    store = EmpireDbCognitiveRunStore(transport)
    record = run_cognitive_engine(
        task_packet=make_task(task_id=task_id),
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        run_store=store,
        tenant_id="tenant-a",
        request_idempotency_key=key,
    )
    return store, record


def seed_lease_run(
    store,
    *,
    key="lease-seed",
    stages=("option_deliberation", "planning", "strategy_generation"),
    task_id="lease-test",
):
    engine_run_id = "athena-run:" + "c" * 32
    record = {
        "schema_version": "athena.cognitive_run.v1",
        "generated_at": EVAL,
        "task_id": task_id,
        "objective": "lease test run",
        "run_revision": 1,
        "parent_run_id": None,
        "run_id": engine_run_id,
        "run_lineage": [engine_run_id],
        "status": "IN_PROGRESS",
        "stages": [
            {"stage": name, "status": "PLANNED", "execution_authority": "none"}
            for name in stages
        ],
        "request_input_digest": "a" * 64,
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
    run_id = store.make_run_id("tenant-a", task_id, key)
    store.append_checkpoint(
        run_id,
        "tenant-a",
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key=key,
        recorded_at=EVAL,
    )
    return run_id


def test_13_empire_db_persistence_contract_is_canonical_and_fail_closed(tmp_path):
    with pytest.raises(AthenaPersistenceUnavailable, match="dsn_not_configured"):
        AthenaEmpireDbTransport("")
    missing_env = tmp_path / "missing.env"
    with pytest.raises(CognitiveRunStorageUnavailable, match="persistence_unavailable"):
        EmpireDbCognitiveRunStore.from_environment(env_path=str(missing_env))

    transport = InMemoryEmpireDbTransport()
    store, record = start_db_run(transport)
    run_id = record["durable_checkpoint"]["cognitive_run_id"]
    assert record["durable_checkpoint"]["checkpoint_ref"].startswith(
        "empiredb:public.athena_cognitive_run_checkpoints/"
    )
    assert store.persistence_backend == "empiredb_canonical_persistence"
    assert store.production_persistence is True
    final_version = len(STAGE_PLAN) + 2
    assert (
        store.load_latest(run_id, "tenant-a")["checkpoint_version"]
        == final_version
    )
    assert record["durable_checkpoint"]["checkpoint_version"] == final_version
    second_process_store = EmpireDbCognitiveRunStore(transport)
    resumed = second_process_store.resume_state(run_id, "tenant-a")
    assert resumed["can_resume"] is True
    assert resumed["engine_record"]["run_id"] == record["run_id"]
    with pytest.raises(CognitiveRunNotFound):
        second_process_store.load_latest(run_id, "tenant-b")
    listed = second_process_store.list_runs("tenant-a")
    assert [row["cognitive_run_id"] for row in listed["runs"]] == [run_id]

    lease_run_id = seed_lease_run(second_process_store)
    db_lease = second_process_store.begin_stage(
        lease_run_id,
        "tenant-a",
        stage="planning",
        worker_id="db-worker",
        lease_seconds=60,
        recorded_at=EVAL,
    )["lease"]
    db_lease = second_process_store.heartbeat_stage(
        lease_run_id,
        "tenant-a",
        db_lease["lease_id"],
        worker_id="db-worker",
        expected_lease_version=1,
        lease_seconds=60,
        recorded_at="2026-12-28T12:00:10Z",
    )["lease"]
    db_lease = second_process_store.complete_stage(
        lease_run_id,
        "tenant-a",
        db_lease["lease_id"],
        worker_id="db-worker",
        expected_lease_version=2,
        recorded_at="2026-12-28T12:00:20Z",
    )["lease"]
    assert db_lease["status"] == "COMPLETED"
    db_leases = second_process_store.list_stage_leases(
        "tenant-a", lease_run_id, now=EVAL_LATER
    )
    assert [row["status"] for row in db_leases["leases"]] == ["COMPLETED"]

    conflict_store = EmpireDbCognitiveRunStore(transport)
    store.mark_interrupted(
        lease_run_id,
        "tenant-a",
        1,
        stage="option_deliberation",
        recorded_at=EVAL,
    )
    with pytest.raises(CognitiveRunConflict, match="stale_checkpoint_version"):
        conflict_store.mark_interrupted(
            lease_run_id,
            "tenant-a",
            1,
            stage="option_deliberation",
            recorded_at=EVAL,
        )
    assert second_process_store.load_latest(lease_run_id, "tenant-a")[
        "checkpoint_version"
    ] == 2

    migration = (
        Path(empire_os.__file__).resolve().parent.parent
        / "migrations/empiredb/080_athena_cognitive_run_persistence_held.sql"
    ).read_text(encoding="utf-8")
    assert "CREATE ROLE empire_athena_runtime NOLOGIN" in migration
    assert "GRANT SELECT, INSERT ON public.athena_cognitive_run_checkpoints TO empire_athena_runtime" in migration
    assert "FROM PUBLIC" in migration
    assert "guard_athena_cognitive_checkpoints_append_only" in migration
    assert "GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_checkpoint" in migration
    assert "GRANT EXECUTE ON FUNCTION public.athena_append_cognitive_stage_lease_event" in migration
    assert "FOR UPDATE" in migration
    assert "stage_lease_conflict" in migration
    assert "TO empiredb_app" not in migration
    assert "BEFORE UPDATE OR DELETE ON public.athena_cognitive_run_checkpoints" in migration

    class FailingTransport:
        def __init__(self, exc):
            self.exc = exc

        def execute(self, name, params):
            raise self.exc

    unavailable_store = EmpireDbCognitiveRunStore(
        FailingTransport(AthenaPersistenceUnavailable("down"))
    )
    with pytest.raises(CognitiveRunStorageUnavailable, match="persistence_unavailable"):
        unavailable_store.list_runs("tenant-a")
    missing_store = EmpireDbCognitiveRunStore(
        FailingTransport(AthenaPersistenceRequestError("cognitive_run_not_found"))
    )
    with pytest.raises(CognitiveRunNotFound):
        missing_store.load_latest(run_id, "tenant-a")
    conflict_store_rpc = EmpireDbCognitiveRunStore(
        FailingTransport(AthenaPersistenceRequestError("checkpoint_version_conflict"))
    )
    with pytest.raises(CognitiveRunConflict, match="checkpoint_version_conflict"):
        conflict_store_rpc.list_runs("tenant-a")


def test_14_stage_leases_heartbeats_expiry_and_recovery_ownership(tmp_path):
    store = FileCognitiveRunStore(repo_root=tmp_path)
    run_id = seed_lease_run(store, key="lease-run")

    active = store.begin_stage(
        run_id,
        "tenant-a",
        stage="option_deliberation",
        worker_id="worker-a",
        lease_seconds=120,
        recorded_at=EVAL,
    )["lease"]
    lease_id = active["lease_id"]
    assert active["status"] == "ACTIVE"
    assert active["event_digest"] == active["event_digest"].lower()
    with pytest.raises(StageLeaseConflict, match="stage_lease_conflict"):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="option_deliberation",
            worker_id="worker-b",
            recorded_at=EVAL,
        )
    with pytest.raises(StageLeaseConflict, match="stage_lease_owner_mismatch"):
        store.heartbeat_stage(
            run_id,
            "tenant-a",
            lease_id,
            worker_id="worker-b",
            expected_lease_version=1,
            recorded_at=EVAL,
        )
    renewed = store.heartbeat_stage(
        run_id,
        "tenant-a",
        lease_id,
        worker_id="worker-a",
        expected_lease_version=1,
        lease_seconds=120,
        recorded_at="2026-12-28T12:01:00Z",
    )["lease"]
    assert renewed["lease_version"] == 2
    assert renewed["expires_at"] > active["expires_at"]
    completed = store.complete_stage(
        run_id,
        "tenant-a",
        lease_id,
        worker_id="worker-a",
        expected_lease_version=2,
        outcome_ref="outcome:lease-stage",
        recorded_at="2026-12-28T12:02:00Z",
    )["lease"]
    assert completed["status"] == "COMPLETED"
    with pytest.raises(StageLeaseConflict, match="stage_already_completed"):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="option_deliberation",
            worker_id="worker-c",
            recorded_at="2026-12-28T12:03:00Z",
        )

    second = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-b",
        lease_seconds=60,
        recorded_at=EVAL,
    )["lease"]
    second_id = second["lease_id"]
    with pytest.raises(StageLeaseConflict, match="stage_lease_not_expired"):
        store.reclaim_expired_stage(
            run_id,
            "tenant-a",
            second_id,
            recovery_owner="recovery-worker",
            expected_lease_version=1,
            recorded_at="2026-12-28T12:00:30Z",
        )
    expired = store.list_stage_leases(
        "tenant-a", run_id, now="2026-12-28T12:02:00Z"
    )
    expired_row = next(row for row in expired["leases"] if row["lease_id"] == second_id)
    assert expired_row["expired"] is True
    assert expired_row["abandoned"] is True
    with pytest.raises(StageLeaseExpired, match="stage_lease_expired"):
        store.heartbeat_stage(
            run_id,
            "tenant-a",
            second_id,
            worker_id="worker-b",
            expected_lease_version=1,
            recorded_at="2026-12-28T12:02:00Z",
        )
    reclaimed_result = store.reclaim_expired_stage(
        run_id,
        "tenant-a",
        second_id,
        recovery_owner="recovery-worker",
        expected_lease_version=1,
        recorded_at="2026-12-28T12:02:00Z",
    )
    reclaimed = reclaimed_result["lease"]
    assert reclaimed["status"] == "RECOVERY_REQUIRED"
    assert reclaimed["recovery_owner"] == "recovery-worker"
    pending_checkpoint = reclaimed_result["run_checkpoint"]
    assert pending_checkpoint["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert pending_checkpoint["recovery_state"]["recovery_owner"] == (
        "recovery-worker"
    )
    with pytest.raises(
        CognitiveRunRecoveryRequired, match="cognitive_run_recovery_required"
    ):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="planning",
            worker_id="worker-c",
            recorded_at="2026-12-28T12:02:10Z",
        )
    with pytest.raises(StageLeaseConflict, match="stage_lease_not_active"):
        store.heartbeat_stage(
            run_id,
            "tenant-a",
            second_id,
            worker_id="worker-b",
            expected_lease_version=2,
            recorded_at="2026-12-28T12:02:10Z",
        )
    store.reconcile_interrupted(
        run_id,
        "tenant-a",
        pending_checkpoint["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="evidence:recovery:planning",
        stage="planning",
        recorded_at="2026-12-28T12:02:30Z",
    )
    retry = store.begin_stage(
        run_id,
        "tenant-a",
        stage="planning",
        worker_id="worker-c",
        lease_seconds=120,
        recorded_at="2026-12-28T12:02:40Z",
    )["lease"]
    assert retry["lease_id"] != second_id
    assert retry["status"] == "ACTIVE"
    leases_now = store.list_stage_leases(
        "tenant-a", now="2026-12-28T12:02:45Z"
    )
    assert leases_now["abandoned_count"] == 0
    retry_row = next(
        row for row in leases_now["leases"] if row["lease_id"] == retry["lease_id"]
    )
    assert retry_row["status"] == "ACTIVE"
    assert retry_row["abandoned"] is False
    repaired_row = next(
        row for row in leases_now["leases"] if row["lease_id"] == second_id
    )
    assert repaired_row["reconciled"] is True
    assert repaired_row["abandoned"] is False
    assert store.list_stage_leases(
        "tenant-b", now="2026-12-28T12:02:45Z"
    )["leases"] == []

    confirmed = store.begin_stage(
        run_id,
        "tenant-a",
        stage="strategy_generation",
        worker_id="worker-d",
        lease_seconds=30,
        recorded_at="2026-12-28T12:03:00Z",
    )["lease"]
    confirmed_reclaim = store.reclaim_expired_stage(
        run_id,
        "tenant-a",
        confirmed["lease_id"],
        recovery_owner="recovery-worker",
        expected_lease_version=1,
        recorded_at="2026-12-28T12:03:31Z",
    )
    confirmed_pending = confirmed_reclaim["run_checkpoint"]
    store.reconcile_interrupted(
        run_id,
        "tenant-a",
        confirmed_pending["checkpoint_version"],
        resolution="CONFIRMED_COMPLETED",
        evidence_ref="evidence:recovery:strategy",
        stage="strategy_generation",
        recorded_at="2026-12-28T12:03:40Z",
    )
    with pytest.raises(StageLeaseConflict, match="stage_confirmed_completed"):
        store.begin_stage(
            run_id,
            "tenant-a",
            stage="strategy_generation",
            worker_id="worker-e",
            recorded_at="2026-12-28T12:03:50Z",
        )


def test_15_acceptance_receipt_binding_identity_replay_and_fixture_guard(tmp_path, monkeypatch):
    store = FileCognitiveRunStore(repo_root=tmp_path)
    record = owner_verified_record(
        tmp_path, task_id="athena-receipt-binding-1", run_store=store
    )
    owner_ref = record["decision"]["owner_verification_evidence_collection"][
        "targets"
    ][0]["evidence_ref"]
    verifier = TestAcceptanceVerifier()
    receipt = acceptance_receipt_for(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
    )

    set_acceptance_context(monkeypatch, environment="production")
    production_guard = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Fixture verifier must not promote in production.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert production_guard["experience"]["state"] == "REJECTED"
    assert "test_acceptance_verifier_not_production" in (
        production_guard["experience"]["blockers"]
    )

    set_acceptance_context(monkeypatch, now=EVAL_LATER)
    expired = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Expired receipt must not promote.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert expired["experience"]["state"] == "REJECTED"
    assert "authoritative_acceptance_receipt_outside_validity_window" in (
        expired["experience"]["blockers"]
    )

    set_acceptance_context(monkeypatch)
    candidate = {
        "tenant_id": "tenant-a",
        "task_id": record["task_id"],
        "objective": record["objective"],
        "lesson": "Direct candidate without durable binding.",
        "plan_digest": record["plan"]["plan_digest"],
        "outcome_ref": owner_ref,
        "outcome_status": "VERIFIED_SUCCESS",
        "decision": record["decision"],
    }
    direct = record_experience_candidate(
        candidate,
        repo_root=tmp_path,
        recorded_at=EVAL,
        acceptance_receipt=receipt,
    )
    assert direct["experience"]["state"] == "REJECTED"
    assert "verified_run_checkpoint_binding_required" in (
        direct["experience"]["blockers"]
    )
    with pytest.raises(TypeError):
        record_experience_candidate(
            candidate,
            acceptance_verifier=verifier,
            acceptance_environment="test",
            _checkpoint_binding={"verified": True},
        )

    class ForgedRunStore:
        def load_checkpoint(self, *args, **kwargs):
            return None

    with pytest.raises(ValueError, match="durable_checkpoint_store_invalid"):
        record_run_experience(
            record,
            tenant_id="tenant-a",
            outcome_ref=owner_ref,
            outcome_status="VERIFIED_SUCCESS",
            lesson="Forged store provenance must fail closed.",
            repo_root=tmp_path,
            recorded_at=EVAL,
            run_store=ForgedRunStore(),
            acceptance_receipt=receipt,
        )

    wrong_binding = dict(receipt)
    wrong_binding["receipt_id"] = "fixture-receipt:wrong-binding"
    wrong_binding["binding_digest"] = "0" * 64
    invalid = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Receipt with a different binding must not promote.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=wrong_binding,
    )
    assert invalid["experience"]["state"] == "REJECTED"
    assert "authoritative_acceptance_receipt_invalid" in (
        invalid["experience"]["blockers"]
    )

    wrong_verifier = dict(receipt)
    wrong_verifier["receipt_id"] = "fixture-receipt:wrong-verifier"
    wrong_verifier["verifier_id"] = "different_verifier"
    identity = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Receipt from a different verifier must not promote.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=wrong_verifier,
    )
    assert identity["experience"]["state"] == "REJECTED"
    assert "authoritative_acceptance_verifier_identity_mismatch" in (
        identity["experience"]["blockers"]
    )

    accepted = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Bound receipt accepted in labeled test environment.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert accepted["experience"]["state"] == "ACCEPTED"
    acceptance = accepted["experience"]["acceptance"]
    assert acceptance["acceptance_receipt_id"] == receipt["receipt_id"]
    assert acceptance["acceptance_verifier_id"] == verifier.verifier_id
    assert accepted["experience"]["provenance"]["run_checkpoint"][
        "cognitive_run_id"
    ] == record["durable_checkpoint"]["cognitive_run_id"]
    assert accepted["experience"]["provenance"]["run_checkpoint"][
        "checkpoint_digest"
    ] == record["durable_checkpoint"]["checkpoint_digest"]
    assert accepted["experience"]["acceptance"]["test_only"] is True
    production_experience = load_verified_experiences(
        tmp_path, tenant_id="tenant-a"
    )
    assert production_experience["trusted_count"] == 0
    accepted_candidate = next(
        row
        for row in production_experience["candidates"]
        if row["metadata"]["experience_id"]
        == accepted["experience"]["experience_id"]
    )
    assert (
        "test_only_acceptance_excluded_from_trusted_retrieval"
        in accepted_candidate["pre_review_blockers"]
    )
    labeled_experience = load_verified_experiences(
        tmp_path, tenant_id="tenant-a", allow_test_acceptance=True
    )
    assert labeled_experience["trusted_count"] == 1

    replayed = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="A different lesson reusing the same receipt must be rejected.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert replayed["experience"]["state"] == "REJECTED"
    assert "acceptance_receipt_replay_detected" in (
        replayed["experience"]["blockers"]
    )
    exact = record_run_experience(
        record,
        tenant_id="tenant-a",
        outcome_ref=owner_ref,
        outcome_status="VERIFIED_SUCCESS",
        lesson="Bound receipt accepted in labeled test environment.",
        repo_root=tmp_path,
        recorded_at=EVAL,
        run_store=store,
        acceptance_receipt=receipt,
    )
    assert exact["idempotent_replay"] is True
    assert exact["experience"]["state"] == "ACCEPTED"
    assert exact["experience"]["experience_id"] == (
        accepted["experience"]["experience_id"]
    )
