"""Stage-lease execution and bounded recovery for persistent ATHENA runs.

The cognitive engine uses ``CognitiveStageLeaseSession`` to bind each durable
stage to a lease, fence its result with a stage checkpoint, and complete the
lease. ``recover_expired_stage_leases`` is a callable bounded recovery
operation that invokes each store's atomic ``recover_expired_stage`` operation
for expired leases. The EmpireDB adapter performs lease reclamation and the
run transition in one RPC transaction; the local file adapter serializes the
operation within one process and does not claim database transaction
semantics. Recovery is not a scheduler or automatic supervisor.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
import threading
from typing import Any, Callable, Mapping, Sequence

from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunNotFound,
    CognitiveRunRetired,
    CognitiveRunStoreError,
    CognitiveRunStorageError,
    CognitiveRunStorageUnavailable,
    PROVISIONAL_ENGINE_STATUS,
    StageLeaseConflict,
    StageLeaseExpired,
    StageLeaseNotFound,
    _tenant,
)

STAGE_PLAN = (
    "intake",
    "perception_fusion",
    "world_state_projection",
    "intelligence_context_assembly",
    "hypothesis_generation",
    "strategy_generation",
    "memory_retrieval",
    "option_deliberation",
    "planning",
    "comparative_evaluation",
    "adversarial_critique",
    "planning_revision",
    "specialist_allocation",
    "metacognitive_review",
    "independent_verification",
    "decision",
    "approval_gate",
    "experience_record",
    "reasoning_quality_evaluation",
)
STAGE_SESSION_SUMMARY_SCHEMA = "athena.stage_lease_execution_summary.v1"
STAGE_RECOVERY_SCHEMA = "athena.stage_lease_recovery.v1"
MAX_RECOVERY_LEASES = 100


def _digest(payload: Any) -> str:
    raw = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True
    )
    return sha256(raw.encode("utf-8")).hexdigest()


def _seconds_since(start: str, now: str) -> float:
    left = datetime.fromisoformat(start.replace("Z", "+00:00"))
    right = datetime.fromisoformat(now.replace("Z", "+00:00"))
    if left.tzinfo is None or right.tzinfo is None:
        raise CognitiveRunStoreError("lease_timestamp_timezone_required")
    return (right.astimezone(timezone.utc) - left.astimezone(timezone.utc)).total_seconds()


class CognitiveStageLeaseSession:
    """Lease/fence/checkpoint each real persistent engine stage."""

    def __init__(
        self,
        store: Any,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        provisional_record: Mapping[str, Any],
        checkpoint_version: int,
        worker_id: str,
        lease_seconds: int,
        heartbeat_interval_seconds: int,
        clock: Callable[[], str],
    ) -> None:
        for method in (
            "begin_stage",
            "heartbeat_stage",
            "complete_stage",
            "append_stage_checkpoint",
        ):
            if not callable(getattr(store, method, None)):
                raise CognitiveRunStoreError("stage_lease_store_invalid")
        if not callable(clock):
            raise CognitiveRunStoreError("stage_lease_clock_invalid")
        if provisional_record.get("status") != PROVISIONAL_ENGINE_STATUS:
            raise CognitiveRunStoreError("stage_session_provisional_record_required")
        self.store = store
        self.tenant_id = _tenant(tenant_id)
        self.cognitive_run_id = str(cognitive_run_id)
        self.provisional_record = json.loads(json.dumps(dict(provisional_record)))
        self.checkpoint_version = int(checkpoint_version)
        self.worker_id = str(worker_id)
        self.lease_seconds = int(lease_seconds)
        self.heartbeat_interval_seconds = int(heartbeat_interval_seconds)
        self.clock = clock
        self._active: dict[str, dict[str, Any]] = {}
        self._completed: list[dict[str, Any]] = []
        self._completed_stages: set[str] = set()
        self._lock = threading.RLock()
        self._renewal_errors: dict[str, BaseException] = {}

    def begin(self, stage: str) -> dict[str, Any]:
        if stage not in STAGE_PLAN:
            raise CognitiveRunStoreError("stage_not_in_plan")
        if stage in self._active or stage in self._completed_stages:
            raise CognitiveRunStoreError("stage_lease_duplicate_active")
        timestamp = self.clock()
        result = self.store.begin_stage(
            self.cognitive_run_id,
            self.tenant_id,
            stage=stage,
            worker_id=self.worker_id,
            lease_seconds=self.lease_seconds,
            recorded_at=timestamp,
        )
        lease = result["lease"]
        token = {
            "stage": stage,
            "lease_id": lease["lease_id"],
            "attempt": lease["attempt"],
            "lease_version": lease["lease_version"],
            "acquired_at": lease["acquired_at"],
            "last_renewed_at": lease["acquired_at"],
            "heartbeat_renewals": 0,
        }
        self._active[stage] = token
        return dict(token)

    def _renew_locked(self, stage: str, now: str) -> None:
        active = self._active.get(stage)
        if active is None:
            raise CognitiveRunStoreError("stage_lease_token_invalid")
        renewed = self.store.heartbeat_stage(
            self.cognitive_run_id,
            self.tenant_id,
            active["lease_id"],
            worker_id=self.worker_id,
            expected_lease_version=active["lease_version"],
            lease_seconds=self.lease_seconds,
            recorded_at=now,
        )
        active["lease_version"] = renewed["lease"]["lease_version"]
        active["last_renewed_at"] = now
        active["heartbeat_renewals"] += 1

    def run_with_heartbeat(
        self,
        tokens: Mapping[str, Any] | Sequence[Mapping[str, Any] | None] | None,
        func: Callable[..., Any],
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        """Renew all active leases for the duration of one stage operation."""
        if tokens is None:
            return func(*args, **kwargs)
        if isinstance(tokens, Mapping):
            token_rows: list[Mapping[str, Any] | None] = [tokens]
        else:
            token_rows = list(tokens)
        stage_names: list[str] = []
        for token in token_rows:
            if token is None:
                continue
            stage = str(token.get("stage") or "")
            active = self._active.get(stage)
            if active is None or active["lease_id"] != token.get("lease_id"):
                raise CognitiveRunStoreError("stage_lease_token_invalid")
            stage_names.append(stage)
        if not stage_names:
            return func(*args, **kwargs)
        stop = threading.Event()
        poll_seconds = min(
            max(self.heartbeat_interval_seconds / 4.0, 0.02), 1.0
        )

        def heartbeat_loop() -> None:
            while not stop.wait(poll_seconds):
                with self._lock:
                    for stage_name in stage_names:
                        if stage_name in self._renewal_errors:
                            return
                        active = self._active.get(stage_name)
                        if active is None:
                            continue
                        now = self.clock()
                        elapsed = _seconds_since(
                            active["last_renewed_at"], now
                        )
                        if elapsed >= self.heartbeat_interval_seconds:
                            try:
                                self._renew_locked(stage_name, now)
                            except Exception as exc:  # noqa: BLE001
                                self._renewal_errors[stage_name] = exc
                                return

        thread = threading.Thread(
            target=heartbeat_loop,
            name=f"athena-stage-heartbeat-{self.worker_id}",
            daemon=True,
        )
        thread.start()
        try:
            result = func(*args, **kwargs)
        finally:
            stop.set()
            thread.join(timeout=2.0)
        for stage_name in stage_names:
            error = self._renewal_errors.pop(stage_name, None)
            if error is not None:
                raise error
        return result

    def accept(
        self,
        token: Mapping[str, Any],
        stage_row: Mapping[str, Any],
    ) -> dict[str, Any]:
        stage = str(token.get("stage") or "")
        if stage_row.get("stage") != stage:
            raise CognitiveRunStoreError("stage_lease_result_stage_mismatch")
        with self._lock:
            active = self._active.get(stage)
            if active is None or active["lease_id"] != token.get("lease_id"):
                raise CognitiveRunStoreError("stage_lease_token_invalid")
            renewal_error = self._renewal_errors.pop(stage, None)
            if renewal_error is not None:
                raise renewal_error
            lease = active["lease_id"]
            now = self.clock()
            elapsed = _seconds_since(active["last_renewed_at"], now)
            if elapsed >= self.heartbeat_interval_seconds:
                self._renew_locked(stage, now)
            lease_version = active["lease_version"]
            attempt = active["attempt"]
            renewals = active["heartbeat_renewals"]
            result_digest = _digest(dict(stage_row))
            checkpoint_result = self.store.append_stage_checkpoint(
                self.cognitive_run_id,
                self.tenant_id,
                self.checkpoint_version,
                self.provisional_record,
                stage=stage,
                lease_id=lease,
                lease_version=lease_version,
                attempt=attempt,
                worker_id=self.worker_id,
                stage_result_digest=result_digest,
                recorded_at=now,
            )
            checkpoint = checkpoint_result["checkpoint"]
            completed = self.store.complete_stage(
                self.cognitive_run_id,
                self.tenant_id,
                lease,
                worker_id=self.worker_id,
                expected_lease_version=lease_version,
                outcome_ref=(
                    f"stage_checkpoint:v{checkpoint['checkpoint_version']}:"
                    f"{checkpoint['checkpoint_digest']}"
                ),
                recorded_at=now,
            )
            self.checkpoint_version = int(checkpoint["checkpoint_version"])
            del self._active[stage]
            self._completed_stages.add(stage)
            summary = {
                "stage": stage,
                "lease_id": lease,
                "attempt": attempt,
                "status": "COMPLETED",
                "lease_version": completed["lease"]["lease_version"],
                "heartbeat_renewals": renewals,
                "stage_result_digest": result_digest,
                "stage_checkpoint_version": checkpoint["checkpoint_version"],
                "stage_checkpoint_digest": checkpoint["checkpoint_digest"],
                "execution_authority": "none",
            }
            self._completed.append(summary)
            return summary

    def summary(self) -> dict[str, Any]:
        plan_order = {
            stage: index for index, stage in enumerate(STAGE_PLAN)
        }
        completed_rows = sorted(
            self._completed,
            key=lambda row: plan_order.get(row["stage"], len(STAGE_PLAN)),
        )
        return {
            "schema_version": STAGE_SESSION_SUMMARY_SCHEMA,
            "worker_id": self.worker_id,
            "lease_count": len(self._completed),
            "all_planned_stages_completed": (
                len(self._completed) == len(STAGE_PLAN)
                and all(stage in self._completed_stages for stage in STAGE_PLAN)
                and not self._active
            ),
            "active_lease_count": len(self._active),
            "leases": [dict(row) for row in completed_rows],
            "execution_authority": "none",
        }


def _reload_lease(
    store: Any,
    tenant: str,
    run_id: str,
    lease_id: str,
    timestamp: str,
) -> dict[str, Any] | None:
    listing = store.list_stage_leases(tenant, run_id, now=timestamp)
    return next(
        (
            row
            for row in listing["leases"]
            if row["lease_id"] == lease_id
        ),
        None,
    )


def _run_checkpoint_summary(
    store: Any, tenant: str, run_id: str
) -> dict[str, Any]:
    latest = store.load_latest(run_id, tenant)
    return {
        "cognitive_run_id": run_id,
        "checkpoint_version": latest["checkpoint_version"],
        "lifecycle_state": latest["lifecycle_state"],
        "recovery_state": dict(latest.get("recovery_state") or {}),
    }


def _run_lease_epoch(checkpoint: Mapping[str, Any]) -> int:
    epoch = 1
    for row in checkpoint.get("lifecycle_history") or []:
        if (
            isinstance(row, Mapping)
            and row.get("event") in {"RUN_INITIALIZED", "RUN_RESTARTED"}
            and isinstance(row.get("checkpoint_version"), int)
        ):
            epoch = max(epoch, row["checkpoint_version"])
    return epoch


def recover_expired_stage_leases(
    store: Any,
    tenant_id: str,
    *,
    recovery_owner: str,
    cognitive_run_id: str | None = None,
    now: str | None = None,
    max_leases: int = MAX_RECOVERY_LEASES,
) -> dict[str, Any]:
    """Reclaim expired stage leases and mark uncertain runs for reconciliation.

    This is a bounded, explicit operation. It never reconciles a run, never
    replays a stage and never claims automatic supervision.
    """
    for method in (
        "list_stage_leases",
        "recover_expired_stage",
        "mark_interrupted",
        "list_runs",
        "load_latest",
    ):
        if not callable(getattr(store, method, None)):
            raise CognitiveRunStoreError("stage_recovery_store_invalid")
    tenant = _tenant(tenant_id)
    if not isinstance(recovery_owner, str) or not recovery_owner.strip():
        raise ValueError("recovery_owner_invalid")
    owner = recovery_owner.strip()
    if len(owner) > 256:
        raise ValueError("recovery_owner_invalid")
    if (
        isinstance(max_leases, bool)
        or not isinstance(max_leases, int)
        or max_leases < 1
        or max_leases > MAX_RECOVERY_LEASES
    ):
        raise ValueError("max_leases_invalid")
    timestamp = (
        store.current_time(now)
        if callable(getattr(store, "current_time", None))
        else now
    )
    if timestamp is None:
        raise CognitiveRunStoreError("stage_recovery_clock_invalid")
    listing = store.list_stage_leases(tenant, cognitive_run_id, now=timestamp)
    abandoned = sorted(
        (row for row in listing["leases"] if row.get("abandoned") is True),
        key=lambda row: (row["cognitive_run_id"], row["lease_id"]),
    )
    selected = abandoned[:max_leases]
    actions: list[dict[str, Any]] = []
    reclaimed_count = 0
    already_count = 0
    run_recorded_count = 0
    skipped_count = 0

    for row in selected:
        run_id = row["cognitive_run_id"]
        lease_id = row["lease_id"]
        stage = row["stage"]
        previous_status = row["status"]
        action = "skipped"
        idempotent = True
        error_reason = None
        current = dict(row)
        lease_created = False
        checkpoint_created = False
        healed_partial = False
        storage_atomicity = None
        for attempt_number in range(2):
            current = _reload_lease(store, tenant, run_id, lease_id, timestamp) or current
            run_latest = store.load_latest(run_id, tenant)
            if run_latest["lifecycle_state"] == "RETIRED":
                action = "skipped_retired"
                error_reason = "run_retired"
                break
            current_status = current["status"]
            if current_status not in {"ACTIVE", "RECOVERY_REQUIRED"}:
                action = "skipped_terminal_lease"
                error_reason = f"lease_status_{current_status}"
                break
            if current_status == "ACTIVE" and not current.get("expired"):
                action = "skipped_not_expired"
                error_reason = "lease_not_expired"
                break
            try:
                result = store.recover_expired_stage(
                    run_id,
                    tenant,
                    lease_id,
                    recovery_owner=owner,
                    expected_lease_version=current["lease_version"],
                    expected_checkpoint_version=run_latest["checkpoint_version"],
                    expected_lease_epoch=_run_lease_epoch(run_latest),
                    expected_engine_run_revision=run_latest[
                        "engine_run_revision"
                    ],
                    recorded_at=timestamp,
                )
            except (
                StageLeaseConflict,
                CognitiveRunConflict,
                StageLeaseExpired,
                CognitiveRunRetired,
            ) as exc:
                reason = str(exc)
                if reason in {
                    "stage_lease_epoch_stale",
                    "stage_lease_engine_revision_stale",
                }:
                    action = "skipped_stale_epoch"
                    error_reason = reason
                    break
                if reason in {
                    "stage_lease_reconciled",
                    "stage_lease_superseded",
                }:
                    refreshed = _reload_lease(
                        store, tenant, run_id, lease_id, timestamp
                    )
                    if refreshed is not None:
                        current = dict(refreshed)
                    if reason == "stage_lease_superseded":
                        action = "skipped_superseded"
                        error_reason = "lease_superseded"
                    else:
                        action = "skipped_reconciled"
                        error_reason = "lease_reconciled"
                    break
                refreshed = _reload_lease(store, tenant, run_id, lease_id, timestamp)
                checkpoint = store.load_latest(run_id, tenant)
                if checkpoint["lifecycle_state"] == "RETIRED":
                    action = "skipped_retired"
                    error_reason = "run_retired"
                    break
                if refreshed is not None and refreshed.get("reconciled"):
                    current = dict(refreshed)
                    action = "skipped_reconciled"
                    error_reason = "lease_reconciled"
                    break
                if (
                    refreshed is not None
                    and refreshed["status"] == "RECOVERY_REQUIRED"
                    and checkpoint["lifecycle_state"] == "RECOVERY_REQUIRED"
                ):
                    current = dict(refreshed)
                    action = "already_recovery_required"
                    break
                if (
                    refreshed is not None
                    and refreshed["status"] == "ACTIVE"
                    and not refreshed.get("expired")
                ):
                    current = dict(refreshed)
                    action = "skipped_not_expired"
                    error_reason = "lease_not_expired"
                    break
                if (
                    refreshed is not None
                    and refreshed["status"] in {"COMPLETED", "ABANDONED"}
                ):
                    current = dict(refreshed)
                    action = "skipped_terminal_lease"
                    error_reason = f"lease_status_{refreshed['status']}"
                    break
                if attempt_number == 1:
                    raise
                continue
            except (CognitiveRunNotFound, StageLeaseNotFound) as exc:
                action = "skipped_not_found"
                error_reason = str(exc)
                break
            except CognitiveRunStoreError as exc:
                if isinstance(
                    exc, (CognitiveRunStorageError, CognitiveRunStorageUnavailable)
                ):
                    raise
                action = "skipped_store_rejected"
                error_reason = str(exc)
                break
            current = dict(result["lease"])
            lease_created = bool(result.get("lease_created"))
            checkpoint_created = bool(result.get("checkpoint_created"))
            healed_partial = bool(result.get("healed_partial_recovery"))
            storage_atomicity = result.get("storage_atomicity")
            if lease_created:
                action = "reclaimed"
                idempotent = False
            elif checkpoint_created:
                action = "run_recovery_recorded"
                idempotent = False
            else:
                action = "already_recovery_required"
            break
        if action == "reclaimed":
            reclaimed_count += 1
        elif action in {"already_recovery_required", "run_recovery_recorded"}:
            already_count += 1
        else:
            skipped_count += 1
        if action == "run_recovery_recorded":
            run_recorded_count += 1
        checkpoint_summary = _run_checkpoint_summary(store, tenant, run_id)
        actions.append({
            "cognitive_run_id": run_id,
            "lease_id": lease_id,
            "stage": stage,
            "previous_lease_status": previous_status,
            "lease_status": current["status"],
            "lease_version": current["lease_version"],
            "action": action,
            "idempotent": idempotent,
            "lease_created": lease_created,
            "checkpoint_created": checkpoint_created,
            "healed_partial_recovery": healed_partial,
            "storage_atomicity": storage_atomicity,
            "run_checkpoint": checkpoint_summary,
            "recovery_owner": owner,
            "skipped_reason": error_reason,
            "reconciliation_performed": False,
            "stage_replay_performed": False,
            "execution_authority": "none",
        })

    # A provisional run with no unexpired active lease is abandoned even when
    # its last lease completed before the process stopped.
    abandoned_runs: list[dict[str, Any]] = []
    run_listing = store.list_runs(tenant)
    run_ids = [
        row["cognitive_run_id"]
        for row in run_listing["runs"]
        if cognitive_run_id is None or row["cognitive_run_id"] == cognitive_run_id
    ]
    for run_id in run_ids[:MAX_RECOVERY_LEASES]:
        latest = store.load_latest(run_id, tenant)
        record = latest.get("engine_record") or {}
        if record.get("status") != PROVISIONAL_ENGINE_STATUS:
            continue
        if latest["lifecycle_state"] != "ACTIVE":
            continue
        recovery = latest.get("recovery_state") or {}
        if recovery.get("state") == "RECONCILED":
            continue
        leases = store.list_stage_leases(tenant, run_id, now=timestamp)
        if any(
            row["status"] == "ACTIVE" and not row.get("expired")
            for row in leases["leases"]
        ):
            continue
        ordered_leases = sorted(
            leases["leases"],
            key=lambda row: row.get("recorded_at") or "",
            reverse=True,
        )
        stage_name = next(
            (
                row["stage"]
                for row in ordered_leases
                if row["status"] in {"ACTIVE", "RECOVERY_REQUIRED", "ABANDONED"}
            ),
            ordered_leases[0]["stage"] if ordered_leases else STAGE_PLAN[0],
        )
        try:
            interrupted = store.mark_interrupted(
                run_id,
                tenant,
                latest["checkpoint_version"],
                stage=stage_name,
                reason="provisional_run_abandoned",
                recovery_owner=owner,
                evidence_ref=f"provisional_run:{run_id}:v{latest['checkpoint_version']}",
                recorded_at=timestamp,
            )
            abandoned_runs.append({
                "cognitive_run_id": run_id,
                "stage": stage_name,
                "action": "run_recovery_recorded",
                "checkpoint_version": interrupted["checkpoint"]["checkpoint_version"],
                "lifecycle_state": interrupted["checkpoint"]["lifecycle_state"],
                "reconciliation_performed": False,
                "execution_authority": "none",
            })
            run_recorded_count += 1
        except CognitiveRunConflict:
            refreshed = store.load_latest(run_id, tenant)
            if refreshed["lifecycle_state"] != "RECOVERY_REQUIRED":
                raise

    released_orphan_claims = 0
    release_claims = getattr(store, "release_orphan_stage_claims", None)
    if callable(release_claims):
        for run_id in run_ids[:MAX_RECOVERY_LEASES]:
            cleanup = release_claims(tenant, run_id)
            released_orphan_claims += int(cleanup.get("released_count", 0) or 0)

    return {
        "schema_version": STAGE_RECOVERY_SCHEMA,
        "tenant_id": tenant,
        "checked_at": timestamp,
        "recovery_owner": owner,
        "scanned_lease_count": len(listing["leases"]),
        "abandoned_lease_count": len(abandoned),
        "processed_lease_count": len(selected),
        "max_leases": max_leases,
        "truncated": len(abandoned) > len(selected),
        "reclaimed_count": reclaimed_count,
        "already_recovery_required_count": already_count,
        "run_recovery_recorded_count": run_recorded_count,
        "skipped_count": skipped_count,
        "actions": actions,
        "abandoned_provisional_runs": abandoned_runs,
        "released_orphan_stage_claims": released_orphan_claims,
        "atomic_lease_recovery_operation": True,
        "reconciliation_performed": False,
        "stage_replay_performed": False,
        "automatic_supervision": False,
        "scheduling_owner_connected": False,
        "manual_invocation_only": True,
        "execution_authority": "none",
    }
