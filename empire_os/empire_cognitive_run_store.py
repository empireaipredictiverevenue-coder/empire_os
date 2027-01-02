"""Canonical EmpireDB adapter for ATHENA cognitive-run persistence.

This adapter keeps the same checkpoint, recovery and stage-lease contract as
``FileCognitiveRunStore`` but stores history through the dedicated
``empire_athena_runtime`` EmpireDB role (migration 080, HELD until founder
approval). The local file store remains an explicit development/test adapter.
"""
from __future__ import annotations

import json
from typing import Any, Mapping

from empire_os.cognitive_run_store import (
    CognitiveRunConflict,
    CognitiveRunNotFound,
    CognitiveRunRetired,
    CognitiveRunStorageError,
    CognitiveRunStorageUnavailable,
    CognitiveRunStoreError,
    FileCognitiveRunStore,
    LIST_SCHEMA_VERSION,
    MAX_CHECKPOINTS_PER_RUN,
    MAX_RETURNED_RUNS,
    STAGE_LEASE_RECOVERY_RESULT_SCHEMA_VERSION,
    StageLeaseConflict,
    StageLeaseNotFound,
    _lease_id,
    _lease_version,
    _record_fingerprint,
    _run_id,
    _tenant,
    _version_number,
)


class EmpireDbCognitiveRunStore(FileCognitiveRunStore):
    """Canonical EmpireDB persistence adapter for ATHENA cognitive runs."""

    persistence_backend = "empiredb_canonical_persistence"
    production_persistence = True

    def __init__(self, transport: Any, *, clock: Any | None = None) -> None:
        if transport is None or not callable(getattr(transport, "execute", None)):
            raise CognitiveRunStoreError("cognitive_run_persistence_transport_invalid")
        if clock is not None and not callable(clock):
            raise CognitiveRunStoreError("clock_invalid")
        self._transport = transport
        self._clock = clock

    @classmethod
    def from_environment(
        cls,
        *,
        env_path: str = "/etc/empire_os.env",
        clock: Any | None = None,
    ) -> "EmpireDbCognitiveRunStore":
        from empire_os.athena_empiredb_transport import (
            AthenaEmpireDbTransport,
            AthenaPersistenceUnavailable,
        )

        try:
            transport = AthenaEmpireDbTransport.from_environment(env_path)
        except AthenaPersistenceUnavailable:
            raise CognitiveRunStorageUnavailable(
                "cognitive_run_persistence_unavailable"
            ) from None
        return cls(transport, clock=clock)

    def _call(self, name: str, params: Mapping[str, Any]) -> Any:
        from empire_os.athena_empiredb_transport import (
            AthenaPersistenceRequestError,
            AthenaPersistenceUnavailable,
        )

        try:
            return self._transport.execute(name, params)
        except AthenaPersistenceUnavailable:
            raise CognitiveRunStorageUnavailable(
                "cognitive_run_persistence_unavailable"
            ) from None
        except AthenaPersistenceRequestError as exc:
            reason = exc.reason
            if reason == "cognitive_run_not_found":
                raise CognitiveRunNotFound(reason) from None
            if reason == "stage_lease_not_found":
                raise StageLeaseNotFound(reason) from None
            if reason == "cognitive_run_retired":
                raise CognitiveRunRetired(reason) from None
            if reason in {
                "stale_stage_lease_version",
                "stage_lease_version_conflict",
                "stage_lease_conflict",
                "stage_lease_not_expired",
                "stage_lease_not_active",
                "stage_lease_epoch_stale",
                "stage_lease_engine_revision_stale",
                "stage_lease_fencing_mismatch",
                "stage_lease_reconciled",
                "stage_lease_superseded",
            }:
                raise StageLeaseConflict(reason) from None
            if reason in {
                "stale_checkpoint_version",
                "checkpoint_version_conflict",
                "checkpoint_previous_digest_mismatch",
                "checkpoint_task_mismatch",
                "stage_lease_previous_digest_mismatch",
            }:
                raise CognitiveRunConflict(reason) from None
            if reason in {
                "checkpoint_version_invalid",
                "checkpoint_contract_invalid",
                "checkpoint_chain_start_invalid",
                "stage_lease_version_invalid",
                "stage_lease_event_invalid",
                "stage_lease_chain_start_invalid",
                "stage_lease_recovery_invalid",
                "interrupted_stage_already_completed",
            }:
                raise CognitiveRunStoreError(reason) from None
            raise CognitiveRunStorageError("cognitive_run_persistence_failed") from None
        except Exception:
            raise CognitiveRunStorageError("cognitive_run_persistence_failed") from None

    def _acquire_stage_claim(self, **_kwargs: Any) -> None:
        """Canonical RPC serializes active stage claims under the run row lock."""
        return None

    def release_orphan_stage_claims(
        self, tenant_id: str, cognitive_run_id: str
    ) -> dict[str, Any]:
        """Database adapter has no local stage-claim files to release."""
        return {"released_count": 0, "execution_authority": "none"}

    def _reference(self, tenant_id: str, cognitive_run_id: str, version: int) -> str:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        version_number = _version_number(version, "checkpoint_version")
        return (
            "empiredb:public.athena_cognitive_run_checkpoints/"
            f"{tenant}/{run_id}/v{version_number:06d}"
        )

    def _validate_chain_records(
        self,
        records: Any,
        *,
        tenant_id: str,
        cognitive_run_id: str,
    ) -> list[dict[str, Any]]:
        if not isinstance(records, list):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        if not records:
            raise CognitiveRunNotFound("cognitive_run_not_found")
        if len(records) > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        chain: list[dict[str, Any]] = []
        for version, raw in enumerate(records, start=1):
            checkpoint = self._validate_checkpoint(
                raw,
                tenant_id=tenant_id,
                cognitive_run_id=cognitive_run_id,
                expected_version=version,
            )
            if chain:
                previous = chain[-1]
                if (
                    checkpoint["previous_checkpoint_digest"]
                    != previous["checkpoint_digest"]
                ):
                    raise CognitiveRunStoreError("checkpoint_chain_digest_mismatch")
                if checkpoint["task_id"] != previous["task_id"]:
                    raise CognitiveRunStoreError("checkpoint_chain_task_mismatch")
                if (
                    checkpoint["engine_run_revision"]
                    < previous["engine_run_revision"]
                ):
                    raise CognitiveRunStoreError("checkpoint_chain_revision_regressed")
                if (
                    checkpoint["engine_run_revision"]
                    == previous["engine_run_revision"]
                ):
                    if checkpoint["engine_record"] != previous["engine_record"]:
                        if not self._is_provisional_finalization(
                            previous, checkpoint
                        ):
                            raise CognitiveRunStoreError(
                                "checkpoint_same_revision_changed"
                            )
                else:
                    if (
                        checkpoint["engine_run_revision"]
                        != previous["engine_run_revision"] + 1
                    ):
                        raise CognitiveRunStoreError("checkpoint_chain_revision_gap")
                    record = checkpoint["engine_record"]
                    prior_record = previous["engine_record"]
                    if record.get("parent_run_id") != prior_record["run_id"]:
                        raise CognitiveRunStoreError("checkpoint_chain_parent_mismatch")
                    prior_lineage = prior_record["run_lineage"]
                    if (
                        len(record["run_lineage"]) != len(prior_lineage) + 1
                        or record["run_lineage"][:-1] != prior_lineage
                    ):
                        raise CognitiveRunStoreError("checkpoint_chain_lineage_mismatch")
                prior_stages = previous["stage_history"]
                if checkpoint["stage_history"][: len(prior_stages)] != prior_stages:
                    raise CognitiveRunStoreError("checkpoint_stage_history_rewritten")
            chain.append(checkpoint)
        return chain

    def _read_chain(
        self, tenant_id: str, cognitive_run_id: str
    ) -> list[dict[str, Any]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        raw = self._call(
            "read_checkpoints",
            {"p_tenant_id": tenant, "p_cognitive_run_id": run_id},
        )
        return self._validate_chain_records(
            raw, tenant_id=tenant, cognitive_run_id=run_id
        )

    def _publish(
        self,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        version: int,
        checkpoint: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        version_number = _version_number(version, "checkpoint_version")
        payload = json.loads(json.dumps(dict(checkpoint)))
        raw = self._call(
            "append_checkpoint",
            {
                "p_tenant_id": tenant,
                "p_cognitive_run_id": run_id,
                "p_expected_version": version_number - 1,
                "p_checkpoint": payload,
            },
        )
        if not isinstance(raw, Mapping) or not isinstance(raw.get("created"), bool):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        created = raw["created"]
        existing = self._validate_checkpoint(
            raw.get("checkpoint"),
            tenant_id=tenant,
            cognitive_run_id=run_id,
            expected_version=version_number,
        )
        if created:
            if (
                existing["checkpoint_digest"] != checkpoint.get("checkpoint_digest")
                or existing["submission_digest"] != checkpoint.get("submission_digest")
            ):
                raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
            return self._result(
                existing,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                created=True,
                idempotent_replay=False,
            )
        if existing["submission_digest"] == checkpoint.get("submission_digest"):
            return self._result(
                existing,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                created=False,
                idempotent_replay=True,
            )
        if (
            checkpoint.get("request_idempotency_key") is not None
            and existing.get("request_idempotency_key")
            == checkpoint.get("request_idempotency_key")
            and existing["lifecycle_state"] == checkpoint.get("lifecycle_state")
            and _record_fingerprint(existing["engine_record"])
            == _record_fingerprint(checkpoint.get("engine_record") or {})
        ):
            return self._result(
                existing,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                created=False,
                idempotent_replay=True,
            )
        raise CognitiveRunConflict("checkpoint_version_conflict")

    def _load_all_lease_events(
        self, tenant_id: str, cognitive_run_id: str
    ) -> list[dict[str, Any]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        self.load_latest(run_id, tenant)
        raw = self._call(
            "read_stage_lease_events",
            {"p_tenant_id": tenant, "p_cognitive_run_id": run_id},
        )
        if not isinstance(raw, list):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        return self._validate_lease_event_chain(
            raw, tenant_id=tenant, cognitive_run_id=run_id
        )

    def _persist_lease_event(
        self,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        lease_id: str,
        expected_version: int,
        event: Mapping[str, Any],
    ) -> tuple[bool, dict[str, Any]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        version = (
            _lease_version(expected_version, "expected_lease_version", minimum=0) + 1
        )
        _lease_version(version, "lease_version")
        payload = json.loads(json.dumps(dict(event)))
        raw = self._call(
            "append_stage_lease_event",
            {
                "p_tenant_id": tenant,
                "p_cognitive_run_id": run_id,
                "p_lease_id": lease,
                "p_expected_version": expected_version,
                "p_event": payload,
            },
        )
        if not isinstance(raw, Mapping) or not isinstance(raw.get("created"), bool):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        created = raw["created"]
        existing = self._validate_lease_event(
            raw.get("event"),
            tenant_id=tenant,
            cognitive_run_id=run_id,
            lease_id=lease,
            expected_version=version,
        )
        if existing["event_digest"] != event.get("event_digest"):
            if created:
                raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
            raise StageLeaseConflict("stage_lease_version_conflict")
        return created, existing

    def recover_expired_stage(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        lease_id: str,
        *,
        recovery_owner: str,
        expected_lease_version: int,
        expected_checkpoint_version: int,
        expected_lease_epoch: int,
        expected_engine_run_revision: int,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        """Reclaim one expired lease and transition its run in one RPC.

        The single migration-080 RPC locks the run row, validates tenant,
        lease identity, expiry, epoch, engine revision and fencing under that
        lock, then inserts the recovery lease event, inserts the
        RECOVERY_REQUIRED lifecycle checkpoint and updates the run summary in
        one database transaction.
        """
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        prepared = self._build_stage_recovery(
            run_id,
            tenant,
            lease,
            recovery_owner=recovery_owner,
            expected_lease_version=expected_lease_version,
            expected_checkpoint_version=expected_checkpoint_version,
            expected_lease_epoch=expected_lease_epoch,
            expected_engine_run_revision=expected_engine_run_revision,
            recorded_at=recorded_at,
        )
        raw = self._call(
            "recover_expired_stage_lease",
            {
                "p_tenant_id": tenant,
                "p_cognitive_run_id": run_id,
                "p_lease_id": lease,
                "p_recovery_owner": prepared["recovery_owner"],
                "p_expected_lease_version": prepared["expected_lease_version"],
                "p_expected_checkpoint_version": prepared[
                    "expected_checkpoint_version"
                ],
                "p_expected_lease_epoch": prepared["expected_lease_epoch"],
                "p_expected_engine_run_revision": prepared[
                    "expected_engine_run_revision"
                ],
                "p_recorded_at": prepared["recorded_at"],
                "p_event": prepared["lease_event"],
                "p_checkpoint": prepared["checkpoint_to_store"],
            },
        )
        return self._validate_stage_recovery_result(raw, prepared=prepared)

    def _validate_stage_recovery_result(
        self,
        raw: Any,
        *,
        prepared: Mapping[str, Any],
    ) -> dict[str, Any]:
        tenant = prepared["tenant_id"]
        run_id = prepared["cognitive_run_id"]
        lease = prepared["lease_id"]
        if not isinstance(raw, Mapping):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        if raw.get("schema_version") != STAGE_LEASE_RECOVERY_RESULT_SCHEMA_VERSION:
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        for field in (
            "created",
            "idempotent_replay",
            "lease_created",
            "checkpoint_created",
            "healed_partial_recovery",
        ):
            if not isinstance(raw.get(field), bool):
                raise CognitiveRunStorageError(
                    "cognitive_run_persistence_invalid_shape"
                )
        if raw.get("storage_atomicity") != "single_database_transaction":
            raise CognitiveRunStorageError(
                "cognitive_run_persistence_invalid_shape"
            )
        if raw.get("database_transaction") is not True:
            raise CognitiveRunStorageError(
                "cognitive_run_persistence_invalid_shape"
            )
        if raw.get("run_lifecycle_state") != "RECOVERY_REQUIRED":
            raise CognitiveRunStorageError(
                "cognitive_run_persistence_invalid_shape"
            )
        if (
            raw.get("reconciliation_performed") is not False
            or raw.get("stage_replay_performed") is not False
            or raw.get("execution_authority") != "none"
        ):
            raise CognitiveRunStorageError(
                "cognitive_run_persistence_invalid_shape"
            )
        if raw["idempotent_replay"] == raw["created"]:
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        if raw["created"] != (
            raw["lease_created"] or raw["checkpoint_created"]
        ):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        raw_lease = raw.get("lease")
        if not isinstance(raw_lease, Mapping):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        lease_version = raw_lease.get("lease_version")
        if isinstance(lease_version, bool) or not isinstance(lease_version, int):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        lease_event = self._validate_lease_event(
            raw_lease,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            lease_id=lease,
            expected_version=lease_version,
        )
        raw_checkpoint = raw.get("checkpoint")
        if not isinstance(raw_checkpoint, Mapping):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        checkpoint_version = raw_checkpoint.get("checkpoint_version")
        if (
            isinstance(checkpoint_version, bool)
            or not isinstance(checkpoint_version, int)
        ):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        checkpoint = self._validate_checkpoint(
            raw_checkpoint,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            expected_version=checkpoint_version,
        )
        if lease_event["status"] != "RECOVERY_REQUIRED":
            raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        if checkpoint["lifecycle_state"] != "RECOVERY_REQUIRED":
            raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        expected_evidence = f"stage_lease:{lease}:v{lease_event['lease_version']}"
        if raw.get("recovery_evidence_ref") != expected_evidence:
            raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        if raw.get("recovery_owner") != lease_event.get("recovery_owner"):
            raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        if raw.get("requested_recovery_owner") != prepared["recovery_owner"]:
            raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        if raw["lease_created"] is True:
            if lease_event["lease_version"] != prepared["expected_lease_version"] + 1:
                raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
            if lease_event.get("recovery_owner") != prepared["recovery_owner"]:
                raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        if raw["checkpoint_created"] is True:
            prepared_checkpoint = prepared.get("checkpoint_to_store")
            if (
                not isinstance(prepared_checkpoint, Mapping)
                or checkpoint["checkpoint_version"]
                != prepared["expected_checkpoint_version"] + 1
                or checkpoint["checkpoint_digest"]
                != prepared_checkpoint.get("checkpoint_digest")
                or checkpoint["submission_digest"]
                != prepared_checkpoint.get("submission_digest")
                or checkpoint["recovery_state"].get("recovery_owner")
                != prepared["recovery_owner"]
            ):
                raise CognitiveRunStorageError("cognitive_run_persistence_mismatch")
        result = dict(raw)
        result["tenant_id"] = tenant
        result["cognitive_run_id"] = run_id
        result["lease"] = lease_event
        result["checkpoint"] = checkpoint
        result["run_checkpoint"] = checkpoint
        result["atomic_transaction"] = True
        result["single_transaction"] = True
        result["reconciliation_performed"] = False
        result["stage_replay_performed"] = False
        result["execution_authority"] = "none"
        return result

    def list_runs(self, tenant_id: str) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        raw = self._call(
            "list_runs",
            {"p_tenant_id": tenant, "p_limit": MAX_RETURNED_RUNS},
        )
        if not isinstance(raw, list):
            raise CognitiveRunStorageError("cognitive_run_persistence_invalid_shape")
        runs: list[dict[str, Any]] = []
        invalid: list[dict[str, Any]] = []
        for row in raw[:MAX_RETURNED_RUNS]:
            if not isinstance(row, Mapping):
                invalid.append({"run_dir": "unknown", "reason": "run_record_invalid"})
                continue
            try:
                run_id = _run_id(row.get("cognitive_run_id"))
                latest = self.load_latest(run_id, tenant)
            except (CognitiveRunStoreError, ValueError, TypeError):
                invalid.append({
                    "run_dir": str(row.get("cognitive_run_id") or "unknown")[:128],
                    "reason": "run_record_invalid",
                })
                continue
            runs.append({
                "cognitive_run_id": latest["cognitive_run_id"],
                "task_id": latest["task_id"],
                "engine_run_id": latest["engine_run_id"],
                "engine_run_revision": latest["engine_run_revision"],
                "engine_run_status": latest["engine_run_status"],
                "lifecycle_state": latest["lifecycle_state"],
                "checkpoint_version": latest["checkpoint_version"],
                "recorded_at": latest["recorded_at"],
                "recovery_required": latest["lifecycle_state"] == "RECOVERY_REQUIRED",
                "checkpoint_ref": self._reference(
                    tenant,
                    latest["cognitive_run_id"],
                    latest["checkpoint_version"],
                ),
            })
        return {
            "schema_version": LIST_SCHEMA_VERSION,
            "tenant_id": tenant,
            "runs": runs,
            "invalid_count": len(invalid),
            "invalid_runs": invalid,
            "read_only": True,
            "execution_authority": "none",
        }
