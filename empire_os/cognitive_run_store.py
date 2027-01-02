"""Durable local checkpoint adapter for ATHENA cognitive runs.

This module supplies the persistence boundary required by the cognitive engine
without introducing a database, event platform or second cognitive runtime.
Checkpoints are immutable, digest-chained JSON records published atomically
under the tenant-scoped local runtime directory
``runtime/athena/cognitive_runs`` (the same bounded runtime-file persistence
pattern used by the execution-plane completion checkpoint owner).

Design properties:

- immutable version files (``v000001.json`` ...) with SHA-256 digest chaining;
- optimistic concurrency using expected checkpoint version and exclusive atomic
  publication: a same-directory temp file is written, fsynced, read back and
  SHA-256 verified, then published without replacing an existing target using
  the platform-exclusive primitive (Windows same-directory rename that refuses
  existing targets, as verified on the Z: SMB share; POSIX hard link);
- idempotent replay of an identical submission, stale/gap version rejection;
- explicit ``RECOVERY_REQUIRED`` / reconciliation lifecycle for interrupted
  stages (a stage is never silently marked complete), including one
  tenant-scoped idempotent ``recover_expired_stage`` operation that fences an
  expired lease and requires run recovery; the file adapter serializes that
  operation and reports that it has no database transaction guarantee;
- explicit ``RETIRED`` lifecycle state and bounded retention;
- tenant-scoped directories plus stored tenant validation on every read;
- fail-closed validation of schema, authority flags and lineage continuity.

This is a local runtime checkpoint adapter. It can be replaced by an external
authoritative persistence owner through the same method contract; no external
persistence owner is claimed to be connected.

Publication guarantees verified on the Z: SMB share: a record becomes visible
only after its complete write, fsync and SHA-256 readback verification; an
existing record is never replaced; concurrent writers produce one winner; an
interrupted writer leaves only an invisible temp file that later publication
safely sweeps. Limits: the Windows client cannot fsync a directory, so
server-side directory-entry durability after power loss is not proven; if a
filesystem supports neither exclusive publish primitive, publication fails
closed and never falls back to a direct write.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import errno
import json
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from typing import Any, Mapping
from uuid import uuid4

STORE_SCHEMA_VERSION = "athena.cognitive_run_store.v1"
CHECKPOINT_SCHEMA_VERSION = "athena.cognitive_checkpoint.v1"
RESULT_SCHEMA_VERSION = "athena.cognitive_run_checkpoint_result.v1"
RESUME_SCHEMA_VERSION = "athena.cognitive_run_resume.v1"
LIST_SCHEMA_VERSION = "athena.cognitive_run_store_list.v1"
STAGE_LEASE_SCHEMA_VERSION = "athena.cognitive_stage_lease_event.v1"
STAGE_LEASE_RESULT_SCHEMA_VERSION = "athena.cognitive_stage_lease_result.v1"
STAGE_LEASE_LIST_SCHEMA_VERSION = "athena.cognitive_stage_lease_list.v1"
STAGE_LEASE_RECOVERY_RESULT_SCHEMA_VERSION = (
    "athena.cognitive_stage_lease_recovery_result.v1"
)
ENGINE_SCHEMA_VERSION = "athena.cognitive_run.v1"
PROVISIONAL_ENGINE_STATUS = "IN_PROGRESS"
FINAL_ENGINE_STATUSES = frozenset({
    "AWAITING_INPUT",
    "RETURN_FOR_CORRECTION",
    "AWAITING_INDEPENDENT_VERIFICATION",
    "PENDING_APPROVAL_REVIEW",
})
RUN_ID_PREFIX = "athena-crun:"
RUN_ID_PATTERN = re.compile(r"^athena-crun:[0-9a-f]{32}$")
ENGINE_RUN_ID_PATTERN = re.compile(r"^athena-run:[0-9a-f]{32}$")
VERSION_FILE_PATTERN = re.compile(r"^v(\d{6})\.json$")
RUN_DIR_PATTERN = re.compile(r"^run_[0-9a-f]{24}$")
LEASE_ID_PATTERN = re.compile(r"^athena-lease:[0-9a-f]{32}$")
VOLATILE_FINGERPRINT_KEYS = {
    "generated_at",
    "retrieved_at",
    "evaluated_at",
    "recorded_at",
    "created_at",
    "updated_at",
    "timestamp",
    "run_id",
    "run_lineage",
    "parent_run_id",
}
LIFECYCLE_STATES = (
    "ACTIVE",
    "PENDING_APPROVAL",
    "COMPLETED",
    "RECOVERY_REQUIRED",
    "RETIRED",
)
RECONCILIATION_RESOLUTIONS = (
    "CONFIRMED_NOT_COMPLETED",
    "CONFIRMED_COMPLETED",
)
MAX_RECORD_BYTES = 1024 * 1024
MAX_CHECKPOINT_BYTES = MAX_RECORD_BYTES + 64 * 1024
MAX_CHECKPOINTS_PER_RUN = 512
MAX_RETURNED_RUNS = 200
MAX_LEASE_EVENTS_PER_LEASE = 200
MAX_STAGE_LEASES_PER_RUN = 200
MIN_LEASE_TTL_SECONDS = 30
MAX_LEASE_TTL_SECONDS = 3600
STAGE_LEASE_STATES = (
    "ACTIVE",
    "COMPLETED",
    "ABANDONED",
    "RECOVERY_REQUIRED",
)
MAX_STAGE_HISTORY = 2000
MAX_LIFECYCLE_HISTORY = 512
MAX_TEXT_LENGTH = 512
PUBLICATION_TEMP_PREFIX = ".tmp-checkpoint-"
ABANDONED_PUBLICATION_TEMP_AGE_SECONDS = 24 * 60 * 60


class CognitiveRunStoreError(ValueError):
    """Base class for durable cognitive-run checkpoint errors."""


class CognitiveRunConflict(CognitiveRunStoreError):
    """Optimistic concurrency or lineage conflict."""


class CognitiveRunNotFound(CognitiveRunStoreError):
    """The requested cognitive run or checkpoint does not exist."""


class CognitiveRunRecoveryRequired(CognitiveRunStoreError):
    """A run has an unresolved interrupted stage and must be reconciled."""


class CognitiveRunRetired(CognitiveRunStoreError):
    """A run has been retired and accepts no more checkpoints."""


class CognitiveRunStorageUnavailable(CognitiveRunStoreError):
    """Canonical persistence owner is not configured or unreachable."""


class CognitiveRunStorageError(CognitiveRunStoreError):
    """Canonical persistence rejected or lost a write."""


class StageLeaseConflict(CognitiveRunConflict):
    """A stage lease is held, expired, completed or needs reconciliation."""


class StageLeaseNotFound(CognitiveRunNotFound):
    """The requested stage lease does not exist."""


class StageLeaseExpired(CognitiveRunStoreError):
    """A stage lease expired; only recovery ownership can reclaim it."""


def _text(value: Any, field: str, *, max_length: int = MAX_TEXT_LENGTH) -> str:
    if not isinstance(value, str):
        raise CognitiveRunStoreError(f"{field}_invalid")
    cleaned = value.strip()
    if not cleaned:
        raise CognitiveRunStoreError(f"{field}_required")
    if len(cleaned) > max_length:
        raise CognitiveRunStoreError(f"{field}_too_long")
    return cleaned


def _tenant(tenant_id: Any) -> str:
    return _text(tenant_id, "tenant_id", max_length=256)


def _run_id(cognitive_run_id: Any) -> str:
    value = _text(cognitive_run_id, "cognitive_run_id", max_length=64)
    if RUN_ID_PATTERN.fullmatch(value) is None:
        raise CognitiveRunStoreError("cognitive_run_id_invalid")
    return value


def _digest(payload: Any) -> str:
    raw = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")
    return sha256(raw).hexdigest()


def _aware_timestamp(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise CognitiveRunStoreError(f"{field}_required")
    try:
        parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        raise CognitiveRunStoreError(f"{field}_invalid") from None
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise CognitiveRunStoreError(f"{field}_must_be_timezone_aware")
    return parsed.astimezone(timezone.utc).isoformat()


def _now(value: str | None) -> str:
    if value is None:
        return datetime.now(timezone.utc).isoformat()
    return _aware_timestamp(value, "recorded_at")


def _version_number(value: Any, field: str, *, minimum: int = 1) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or value > MAX_CHECKPOINTS_PER_RUN
    ):
        raise CognitiveRunStoreError(f"{field}_invalid")
    return value


def _lease_id(value: Any) -> str:
    text = _text(value, "lease_id", max_length=64)
    if LEASE_ID_PATTERN.fullmatch(text) is None:
        raise CognitiveRunStoreError("lease_id_invalid")
    return text


def _lease_version(value: Any, field: str, *, minimum: int = 1) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < minimum
        or value > MAX_LEASE_EVENTS_PER_LEASE
    ):
        raise CognitiveRunStoreError(f"{field}_invalid")
    return value


def _lease_ttl(value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise CognitiveRunStoreError("lease_seconds_invalid")
    if value < MIN_LEASE_TTL_SECONDS or value > MAX_LEASE_TTL_SECONDS:
        raise CognitiveRunStoreError("lease_seconds_invalid")
    return value


def _shift_timestamp(value: str, seconds: int) -> str:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    return (parsed + timedelta(seconds=seconds)).astimezone(timezone.utc).isoformat()


def _after(left: str, right: str) -> bool:
    return datetime.fromisoformat(left.replace("Z", "+00:00")) > datetime.fromisoformat(
        right.replace("Z", "+00:00")
    )


def _at_or_before(left: str, right: str) -> bool:
    return datetime.fromisoformat(left.replace("Z", "+00:00")) <= datetime.fromisoformat(
        right.replace("Z", "+00:00")
    )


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


def _strip_volatile(value: Any) -> Any:
    if isinstance(value, Mapping):
        return {
            key: _strip_volatile(item)
            for key, item in value.items()
            if key not in VOLATILE_FINGERPRINT_KEYS
        }
    if isinstance(value, list):
        return [_strip_volatile(item) for item in value]
    return value


def _record_fingerprint(record: Mapping[str, Any]) -> str:
    return _digest(_strip_volatile(dict(record)))


def cleanup_abandoned_publication_temps(
    directory: str | Path,
    *,
    max_age_seconds: float = ABANDONED_PUBLICATION_TEMP_AGE_SECONDS,
    now: float | None = None,
) -> int:
    """Remove stale publication temp files left by interrupted writers.

    Temp files never appear as records: only the verified final rename or
    hard link publishes a record name. A crashed writer can leave a temp file
    behind, so publishing to a directory sweeps only its own temp prefix and
    only files older than ``max_age_seconds``. Active writers keep recent temp
    files and are not touched.
    """
    base = Path(directory)
    if base.is_symlink() or not base.is_dir():
        return 0
    current = time.time() if now is None else now
    cutoff = current - max(0.0, max_age_seconds)
    removed = 0
    try:
        entries = list(base.iterdir())
    except OSError:
        return 0
    for entry in entries:
        if not entry.name.startswith(PUBLICATION_TEMP_PREFIX):
            continue
        try:
            if entry.is_symlink() or not entry.is_file():
                continue
            if entry.stat().st_mtime > cutoff:
                continue
            entry.unlink()
            removed += 1
        except OSError:
            continue
    return removed


def _write_verified_temp_file(directory: Path, raw: bytes) -> Path:
    fd, temp_name = tempfile.mkstemp(
        prefix=PUBLICATION_TEMP_PREFIX, dir=str(directory)
    )
    temp_path = Path(temp_name)
    expected_digest = sha256(raw).hexdigest()
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(raw)
            handle.flush()
            os.fsync(handle.fileno())
        written = temp_path.read_bytes()
        if (
            len(written) != len(raw)
            or sha256(written).hexdigest() != expected_digest
        ):
            raise CognitiveRunStoreError(
                "atomic_publication_verification_failed"
            )
        return temp_path
    except BaseException:
        try:
            temp_path.unlink()
        except OSError:
            pass
        raise


def _publish_by_hard_link(temp_path: Path, target: Path) -> bool:
    """POSIX exclusive publish: a hard link creates the target only if absent."""
    try:
        os.link(temp_path, target)
    except FileExistsError:
        return False
    except OSError as exc:
        if getattr(exc, "errno", None) == errno.EEXIST:
            return False
        # Never fall back to a non-atomic direct write: an interrupted write
        # would leave a partial immutable record visible.
        raise CognitiveRunStoreError("atomic_publication_not_supported") from exc
    return True


def _publish_by_exclusive_rename(temp_path: Path, target: Path) -> bool:
    """Windows exclusive publish: ``os.rename`` refuses an existing target.

    On Windows ``os.rename`` never replaces an existing destination. Verified
    on the Z: SMB share: rename to an absent target succeeds; rename to an
    existing target raises ``FileExistsError`` (WinError 183) and leaves the
    existing file intact. Concurrent writers therefore have exactly one
    winner. ``os.replace`` is deliberately not used because it would overwrite
    an existing immutable record.
    """
    try:
        os.rename(temp_path, target)
    except FileExistsError:
        return False
    except PermissionError as exc:
        # The SMB share reports "Access is denied" when the existing target is
        # open for reading. That is an existing-record conflict, not a failure
        # of the publication capability.
        if target.exists():
            return False
        raise CognitiveRunStoreError("atomic_publication_not_supported") from exc
    except OSError as exc:
        if getattr(exc, "errno", None) == errno.EEXIST:
            return False
        raise CognitiveRunStoreError("atomic_publication_not_supported") from exc
    return True


def _publish_exclusive(temp_path: Path, target: Path) -> bool:
    if os.name == "nt":
        return _publish_by_exclusive_rename(temp_path, target)
    return _publish_by_hard_link(temp_path, target)


def write_immutable_json(path: Path, payload: Mapping[str, Any]) -> bool:
    """Publish a JSON file once without overwriting an existing file.

    Returns ``True`` when this call created the file, ``False`` when the target
    already exists. The target directory must not be a symbolic link.

    The payload is written to a same-directory temp file, flushed, fsynced and
    read back for SHA-256 verification before the exclusive publish step. The
    publish step never replaces an existing target. If the filesystem supports
    neither exclusive primitive, publication fails closed with
    ``atomic_publication_not_supported``; there is no direct-write fallback.
    """
    target = Path(path)
    if target.parent.is_symlink():
        raise CognitiveRunStoreError("checkpoint_directory_symlink_not_allowed")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() or target.is_symlink():
        return False
    raw = json.dumps(
        payload, sort_keys=True, indent=2, ensure_ascii=False
    ).encode("utf-8")
    if len(raw) > MAX_CHECKPOINT_BYTES:
        raise CognitiveRunStoreError("checkpoint_size_limit_exceeded")
    cleanup_abandoned_publication_temps(target.parent)
    temp_path = _write_verified_temp_file(target.parent, raw)
    try:
        if not _publish_exclusive(temp_path, target):
            return False
        for directory in (target.parent, target.parent.parent):
            try:
                dir_fd = os.open(str(directory), os.O_RDONLY)
            except OSError:
                continue
            try:
                os.fsync(dir_fd)
            except OSError:
                pass
            finally:
                os.close(dir_fd)
        return True
    finally:
        try:
            temp_path.unlink()
        except OSError:
            # A published target already exists. An undeletable temp file is
            # abandoned and swept by a later publication; do not report a
            # false failure for an already-published record.
            pass


class FileCognitiveRunStore:
    """Tenant-scoped immutable checkpoint store for cognitive runs.

    This is an explicit local development/test adapter, not the canonical
    production persistence owner. Use ``EmpireDbCognitiveRunStore`` with the
    dedicated EmpireDB role for production persistence.
    """

    persistence_backend = "local_file_development_adapter"
    production_persistence = False

    def __init__(
        self,
        repo_root: str | Path | None = None,
        *,
        base_path: str | Path | None = None,
        clock: Any | None = None,
    ) -> None:
        if clock is not None and not callable(clock):
            raise CognitiveRunStoreError("clock_invalid")
        self.repo_root = (
            Path(repo_root).resolve()
            if repo_root is not None
            else Path(__file__).resolve().parent.parent
        )
        self.base_path = (
            Path(base_path)
            if base_path is not None
            else self.repo_root / "runtime" / "athena" / "cognitive_runs"
        )
        self._clock = clock
        self._recovery_lock_stripes = tuple(
            threading.RLock() for _ in range(32)
        )

    @staticmethod
    def make_run_id(
        tenant_id: str,
        task_id: str,
        discriminator: str | None = None,
    ) -> str:
        tenant = _tenant(tenant_id)
        task = _text(task_id, "task_id", max_length=256)
        disc = (
            _text(discriminator, "discriminator", max_length=512)
            if discriminator is not None
            else "athena-cognitive-run"
        )
        digest = _digest({
            "tenant_id": tenant,
            "task_id": task,
            "discriminator": disc,
        })
        return f"{RUN_ID_PREFIX}{digest[:32]}"

    def _now(self, recorded_at: str | None) -> str:
        if recorded_at is not None:
            return _now(recorded_at)
        if self._clock is not None:
            value = self._clock()
            if isinstance(value, datetime):
                if value.tzinfo is None or value.utcoffset() is None:
                    raise CognitiveRunStoreError("clock_must_be_timezone_aware")
                return value.astimezone(timezone.utc).isoformat()
            return _aware_timestamp(value, "recorded_at")
        return _now(None)

    def current_time(self, recorded_at: str | None = None) -> str:
        """Return the store clock or an explicit aware timestamp."""
        return self._now(recorded_at)

    @staticmethod
    def _is_provisional_record(record: Mapping[str, Any]) -> bool:
        return record.get("status") == PROVISIONAL_ENGINE_STATUS

    @classmethod
    def _is_provisional_finalization(
        cls,
        previous_checkpoint: Mapping[str, Any],
        checkpoint: Mapping[str, Any],
    ) -> bool:
        previous = previous_checkpoint.get("engine_record") or {}
        current = checkpoint.get("engine_record") or {}
        if not cls._is_provisional_record(previous):
            return False
        if current.get("status") not in FINAL_ENGINE_STATUSES:
            return False
        if previous_checkpoint.get("lifecycle_state") != "ACTIVE":
            return False
        if checkpoint.get("lifecycle_state") not in {
            "ACTIVE",
            "PENDING_APPROVAL",
            "COMPLETED",
        }:
            return False
        for field in (
            "schema_version",
            "run_id",
            "run_revision",
            "run_lineage",
            "parent_run_id",
            "task_id",
        ):
            if previous.get(field) != current.get(field):
                return False
        return True

    def _tenant_dir(self, tenant_id: str) -> Path:
        tenant = _tenant(tenant_id)
        token = sha256(tenant.encode("utf-8")).hexdigest()[:24]
        return self.base_path / f"tenant_{token}"

    def _run_dir(self, tenant_id: str, cognitive_run_id: str) -> Path:
        run_id = _run_id(cognitive_run_id)
        token = sha256(run_id.encode("utf-8")).hexdigest()[:24]
        return self._tenant_dir(tenant_id) / f"run_{token}"

    def _checkpoint_path(
        self, tenant_id: str, cognitive_run_id: str, version: int
    ) -> Path:
        version_number = _version_number(version, "checkpoint_version")
        return self._run_dir(tenant_id, cognitive_run_id) / (
            f"v{version_number:06d}.json"
        )

    def _reference(self, tenant_id: str, cognitive_run_id: str, version: int) -> str:
        path = self._checkpoint_path(tenant_id, cognitive_run_id, version)
        return path.relative_to(self.base_path).as_posix()

    def _validate_engine_record(self, record: Any) -> dict[str, Any]:
        if not isinstance(record, Mapping):
            raise CognitiveRunStoreError("engine_record_invalid")
        if record.get("schema_version") != ENGINE_SCHEMA_VERSION:
            raise CognitiveRunStoreError("engine_record_schema_mismatch")
        task_id = _text(record.get("task_id"), "task_id", max_length=256)
        run_id = _text(record.get("run_id"), "engine_run_id", max_length=64)
        if ENGINE_RUN_ID_PATTERN.fullmatch(run_id) is None:
            raise CognitiveRunStoreError("engine_run_id_invalid")
        revision = record.get("run_revision")
        if (
            isinstance(revision, bool)
            or not isinstance(revision, int)
            or revision < 1
            or revision > 1000
        ):
            raise CognitiveRunStoreError("engine_run_revision_invalid")
        status = _text(record.get("status"), "engine_run_status", max_length=64)
        del status
        lineage = record.get("run_lineage")
        if (
            not isinstance(lineage, list)
            or not lineage
            or len(lineage) > 64
            or lineage[-1] != run_id
            or not all(
                isinstance(item, str)
                and ENGINE_RUN_ID_PATTERN.fullmatch(item) is not None
                for item in lineage
            )
        ):
            raise CognitiveRunStoreError("engine_run_lineage_invalid")
        parent = record.get("parent_run_id")
        if parent is not None and (
            not isinstance(parent, str)
            or ENGINE_RUN_ID_PATTERN.fullmatch(parent) is None
        ):
            raise CognitiveRunStoreError("engine_parent_run_id_invalid")
        stages = record.get("stages")
        if not isinstance(stages, list) or len(stages) > 50:
            raise CognitiveRunStoreError("engine_stages_invalid")
        for stage in stages:
            if not isinstance(stage, Mapping):
                raise CognitiveRunStoreError("engine_stages_invalid")
            _text(stage.get("stage"), "stage", max_length=64)
            _text(stage.get("status"), "stage_status", max_length=64)
        required_false_flags = (
            "execution_ready",
            "execution_performed",
            "tasks_dispatched",
            "tasks_scheduled",
            "external_actions_performed",
            "raw_media_persisted",
            "private_chain_of_thought_persisted",
            "approval_granted",
            "policy_mutation",
            "permission_expansion",
            "production_promotion_allowed",
        )
        for field in required_false_flags:
            if record.get(field) is not False:
                raise CognitiveRunStoreError(
                    f"engine_record_authority_invalid:{field}"
                )
        if record.get("execution_authority") != "none":
            raise CognitiveRunStoreError("engine_record_authority_invalid")
        if not isinstance(record.get("task_id"), str) or not task_id:
            raise CognitiveRunStoreError("task_id_required")
        try:
            encoded = json.dumps(
                record,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise CognitiveRunStoreError("engine_record_not_json_serializable") from None
        if len(encoded) > MAX_RECORD_BYTES:
            raise CognitiveRunStoreError("engine_record_size_limit_exceeded")
        return json.loads(encoded.decode("utf-8"))

    @staticmethod
    def _stage_entries(record: Mapping[str, Any]) -> list[dict[str, Any]]:
        revision = record["run_revision"]
        return [
            {
                "run_revision": revision,
                "stage": str(stage["stage"]).strip(),
                "status": str(stage["status"]).strip(),
                "stage_digest": _digest(stage),
            }
            for stage in record["stages"]
        ]

    @staticmethod
    def _submission_digest(
        *,
        version: int,
        tenant_id: str,
        cognitive_run_id: str,
        idempotency_key: str | None,
        lifecycle_state: str,
        recovery_state: Mapping[str, Any],
        engine_record: Mapping[str, Any],
    ) -> str:
        return _digest({
            "checkpoint_version": version,
            "tenant_id": tenant_id,
            "cognitive_run_id": cognitive_run_id,
            "request_idempotency_key": idempotency_key,
            "lifecycle_state": lifecycle_state,
            "recovery_state": dict(recovery_state),
            "engine_record": dict(engine_record),
        })

    def _validate_checkpoint(
        self,
        payload: Any,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        expected_version: int,
    ) -> dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise CognitiveRunStoreError("checkpoint_invalid")
        if payload.get("schema_version") != CHECKPOINT_SCHEMA_VERSION:
            raise CognitiveRunStoreError("checkpoint_schema_mismatch")
        version = payload.get("checkpoint_version")
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version != expected_version
        ):
            raise CognitiveRunStoreError("checkpoint_version_mismatch")
        if payload.get("tenant_id") != tenant_id:
            raise CognitiveRunStoreError("checkpoint_tenant_mismatch")
        if payload.get("cognitive_run_id") != cognitive_run_id:
            raise CognitiveRunStoreError("checkpoint_run_id_mismatch")
        digest = payload.get("checkpoint_digest")
        if not isinstance(digest, str) or len(digest) != 64:
            raise CognitiveRunStoreError("checkpoint_digest_missing")
        body = {k: v for k, v in payload.items() if k != "checkpoint_digest"}
        if _digest(body) != digest:
            raise CognitiveRunStoreError("checkpoint_digest_mismatch")
        lifecycle = payload.get("lifecycle_state")
        if lifecycle not in LIFECYCLE_STATES:
            raise CognitiveRunStoreError("checkpoint_lifecycle_invalid")
        recovery = payload.get("recovery_state")
        if not isinstance(recovery, Mapping):
            raise CognitiveRunStoreError("checkpoint_recovery_state_invalid")
        if recovery.get("execution_authority", "none") != "none":
            raise CognitiveRunStoreError("checkpoint_recovery_authority_invalid")
        record = self._validate_engine_record(payload.get("engine_record"))
        if payload.get("engine_run_id") != record["run_id"]:
            raise CognitiveRunStoreError("checkpoint_engine_run_id_mismatch")
        if payload.get("engine_run_revision") != record["run_revision"]:
            raise CognitiveRunStoreError("checkpoint_engine_revision_mismatch")
        if payload.get("task_id") != record["task_id"]:
            raise CognitiveRunStoreError("checkpoint_task_mismatch")
        _aware_timestamp(payload.get("recorded_at"), "recorded_at")
        previous = payload.get("previous_checkpoint_digest")
        if version == 1:
            if previous is not None:
                raise CognitiveRunStoreError("checkpoint_chain_start_invalid")
        elif not isinstance(previous, str) or len(previous) != 64:
            raise CognitiveRunStoreError("checkpoint_previous_digest_invalid")
        stage_history = payload.get("stage_history")
        lifecycle_history = payload.get("lifecycle_history")
        if (
            not isinstance(stage_history, list)
            or len(stage_history) > MAX_STAGE_HISTORY
            or not all(isinstance(row, Mapping) for row in stage_history)
        ):
            raise CognitiveRunStoreError("checkpoint_stage_history_invalid")
        if (
            not isinstance(lifecycle_history, list)
            or not lifecycle_history
            or len(lifecycle_history) > MAX_LIFECYCLE_HISTORY
            or not all(isinstance(row, Mapping) for row in lifecycle_history)
        ):
            raise CognitiveRunStoreError("checkpoint_lifecycle_history_invalid")
        idempotency_key = payload.get("request_idempotency_key")
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str)
            or not idempotency_key.strip()
            or len(idempotency_key) > 256
        ):
            raise CognitiveRunStoreError("checkpoint_idempotency_key_invalid")
        expected_submission = self._submission_digest(
            version=version,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            idempotency_key=idempotency_key,
            lifecycle_state=lifecycle,
            recovery_state=recovery,
            engine_record=record,
        )
        if payload.get("submission_digest") != expected_submission:
            raise CognitiveRunStoreError("checkpoint_submission_digest_mismatch")
        return dict(payload)

    def _read_checkpoint_file(
        self,
        path: Path,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        version: int,
    ) -> dict[str, Any]:
        if path.is_symlink() or not path.is_file():
            raise CognitiveRunStoreError("checkpoint_file_invalid")
        try:
            if path.stat().st_size > MAX_CHECKPOINT_BYTES:
                raise CognitiveRunStoreError("checkpoint_size_limit_exceeded")
            raw = path.read_bytes()
        except OSError:
            raise CognitiveRunNotFound("cognitive_run_not_found") from None
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeError, ValueError):
            raise CognitiveRunStoreError("checkpoint_invalid_json") from None
        return self._validate_checkpoint(
            payload,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            expected_version=version,
        )

    def _read_chain(
        self, tenant_id: str, cognitive_run_id: str
    ) -> list[dict[str, Any]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        if self.base_path.is_symlink():
            raise CognitiveRunStoreError("run_store_symlink_not_allowed")
        run_dir = self._run_dir(tenant, run_id)
        if run_dir.is_symlink():
            raise CognitiveRunStoreError("run_directory_symlink_not_allowed")
        if not run_dir.is_dir():
            raise CognitiveRunNotFound("cognitive_run_not_found")
        versions: list[int] = []
        for entry in run_dir.iterdir():
            if entry.is_symlink():
                raise CognitiveRunStoreError("checkpoint_symlink_not_allowed")
            match = VERSION_FILE_PATTERN.fullmatch(entry.name)
            if match is None:
                continue
            versions.append(int(match.group(1)))
        versions.sort()
        if not versions:
            raise CognitiveRunNotFound("cognitive_run_not_found")
        if versions != list(range(1, versions[-1] + 1)):
            raise CognitiveRunStoreError("checkpoint_chain_gap")
        if len(versions) > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        chain: list[dict[str, Any]] = []
        for version in versions:
            path = self._checkpoint_path(tenant, run_id, version)
            checkpoint = self._read_checkpoint_file(
                path,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                version=version,
            )
            if chain:
                previous = chain[-1]
                if checkpoint["previous_checkpoint_digest"] != previous["checkpoint_digest"]:
                    raise CognitiveRunStoreError("checkpoint_chain_digest_mismatch")
                if checkpoint["task_id"] != previous["task_id"]:
                    raise CognitiveRunStoreError("checkpoint_chain_task_mismatch")
                if checkpoint["engine_run_revision"] < previous["engine_run_revision"]:
                    raise CognitiveRunStoreError("checkpoint_chain_revision_regressed")
                if checkpoint["engine_run_revision"] == previous["engine_run_revision"]:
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
                        raise CognitiveRunStoreError(
                            "checkpoint_chain_revision_gap"
                        )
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

    def _lease_dir(
        self,
        tenant_id: str,
        cognitive_run_id: str,
        lease_id: str,
    ) -> Path:
        lease = _lease_id(lease_id)
        token = sha256(lease.encode("utf-8")).hexdigest()[:24]
        return self._run_dir(tenant_id, cognitive_run_id) / "leases" / f"lease_{token}"

    @staticmethod
    def _validate_lease_event(
        payload: Any,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        lease_id: str,
        expected_version: int,
    ) -> dict[str, Any]:
        if not isinstance(payload, Mapping):
            raise CognitiveRunStoreError("stage_lease_event_invalid")
        if payload.get("schema_version") != STAGE_LEASE_SCHEMA_VERSION:
            raise CognitiveRunStoreError("stage_lease_event_schema_mismatch")
        if payload.get("tenant_id") != tenant_id:
            raise CognitiveRunStoreError("stage_lease_tenant_mismatch")
        if payload.get("cognitive_run_id") != cognitive_run_id:
            raise CognitiveRunStoreError("stage_lease_run_id_mismatch")
        if payload.get("lease_id") != lease_id:
            raise CognitiveRunStoreError("stage_lease_id_mismatch")
        version = payload.get("lease_version")
        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version != expected_version
        ):
            raise CognitiveRunStoreError("stage_lease_version_mismatch")
        digest = payload.get("event_digest")
        if not isinstance(digest, str) or len(digest) != 64:
            raise CognitiveRunStoreError("stage_lease_event_digest_missing")
        body = {key: value for key, value in payload.items() if key != "event_digest"}
        if _digest(body) != digest:
            raise CognitiveRunStoreError("stage_lease_event_digest_mismatch")
        previous = payload.get("previous_event_digest")
        if expected_version == 1:
            if previous is not None:
                raise CognitiveRunStoreError("stage_lease_chain_start_invalid")
        elif not isinstance(previous, str) or len(previous) != 64:
            raise CognitiveRunStoreError("stage_lease_previous_digest_invalid")
        status = payload.get("status")
        if status not in STAGE_LEASE_STATES:
            raise CognitiveRunStoreError("stage_lease_status_invalid")
        _text(payload.get("stage"), "stage", max_length=64)
        _text(payload.get("worker_id"), "worker_id", max_length=256)
        attempt = payload.get("attempt")
        if (
            isinstance(attempt, bool)
            or not isinstance(attempt, int)
            or attempt < 1
            or attempt > 10000
        ):
            raise CognitiveRunStoreError("stage_lease_attempt_invalid")
        _version_number(
            payload.get("engine_run_revision"), "engine_run_revision"
        )
        _aware_timestamp(payload.get("recorded_at"), "recorded_at")
        _aware_timestamp(payload.get("acquired_at"), "acquired_at")
        stage_digest = payload.get("stage_digest")
        if not isinstance(stage_digest, str) or len(stage_digest) != 64:
            raise CognitiveRunStoreError("stage_lease_stage_digest_invalid")
        _version_number(payload.get("checkpoint_version"), "checkpoint_version")
        _lease_ttl(payload.get("lease_ttl_seconds"))
        if payload.get("execution_authority") != "none":
            raise CognitiveRunStoreError("stage_lease_authority_invalid")
        expires_at = payload.get("expires_at")
        if expires_at is not None:
            _aware_timestamp(expires_at, "expires_at")
        if status == "ACTIVE":
            _aware_timestamp(expires_at, "expires_at")
            _aware_timestamp(payload.get("heartbeat_at"), "heartbeat_at")
        if status == "COMPLETED":
            _aware_timestamp(payload.get("completed_at"), "completed_at")
        recovery_owner = payload.get("recovery_owner")
        if status in {"ABANDONED", "RECOVERY_REQUIRED"}:
            _text(recovery_owner, "recovery_owner", max_length=256)
        elif recovery_owner is not None:
            _text(recovery_owner, "recovery_owner", max_length=256)
        return dict(payload)

    def _read_lease_event_file(
        self,
        path: Path,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        lease_id: str,
        expected_version: int,
    ) -> dict[str, Any]:
        if path.is_symlink() or not path.is_file():
            raise CognitiveRunStoreError("stage_lease_file_invalid")
        try:
            if path.stat().st_size > MAX_CHECKPOINT_BYTES:
                raise CognitiveRunStoreError("stage_lease_event_size_limit_exceeded")
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError):
            raise CognitiveRunStoreError("stage_lease_event_invalid") from None
        return self._validate_lease_event(
            payload,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            lease_id=lease_id,
            expected_version=expected_version,
        )

    def _validate_lease_event_chain(
        self,
        events: list[dict[str, Any]],
        *,
        tenant_id: str,
        cognitive_run_id: str,
    ) -> list[dict[str, Any]]:
        grouped: dict[str, list[dict[str, Any]]] = {}
        for event in events:
            if not isinstance(event, Mapping):
                raise CognitiveRunStoreError("stage_lease_event_invalid")
            lease_id = _lease_id(event.get("lease_id"))
            grouped.setdefault(lease_id, []).append(dict(event))
        if len(grouped) > MAX_STAGE_LEASES_PER_RUN:
            raise CognitiveRunStoreError("stage_lease_retention_limit_exceeded")
        ordered: list[dict[str, Any]] = []
        for lease_id in sorted(grouped):
            chain = sorted(
                grouped[lease_id],
                key=lambda row: int(row.get("lease_version", 0)),
            )
            versions = [row.get("lease_version") for row in chain]
            if versions != list(range(1, len(chain) + 1)):
                raise CognitiveRunStoreError("stage_lease_chain_gap")
            if len(chain) > MAX_LEASE_EVENTS_PER_LEASE:
                raise CognitiveRunStoreError("stage_lease_retention_limit_exceeded")
            validated: list[dict[str, Any]] = []
            for index, row in enumerate(chain, start=1):
                event = self._validate_lease_event(
                    row,
                    tenant_id=tenant_id,
                    cognitive_run_id=cognitive_run_id,
                    lease_id=lease_id,
                    expected_version=index,
                )
                if validated:
                    previous = validated[-1]
                    if event["previous_event_digest"] != previous["event_digest"]:
                        raise CognitiveRunStoreError("stage_lease_chain_digest_mismatch")
                    if previous["status"] != "ACTIVE":
                        raise CognitiveRunStoreError("stage_lease_terminal_state_extended")
                    for field in (
                        "stage",
                        "worker_id",
                        "attempt",
                        "engine_run_revision",
                        "stage_digest",
                        "acquired_at",
                        "checkpoint_version",
                    ):
                        if event[field] != previous[field]:
                            raise CognitiveRunStoreError("stage_lease_chain_field_rewritten")
                validated.append(event)
            ordered.extend(validated)
        return ordered

    def _load_all_lease_events(
        self, tenant_id: str, cognitive_run_id: str
    ) -> list[dict[str, Any]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        if self.base_path.is_symlink():
            raise CognitiveRunStoreError("run_store_symlink_not_allowed")
        run_dir = self._run_dir(tenant, run_id)
        if not run_dir.is_dir():
            raise CognitiveRunNotFound("cognitive_run_not_found")
        leases_dir = run_dir / "leases"
        if leases_dir.is_symlink():
            raise CognitiveRunStoreError("stage_lease_directory_symlink_not_allowed")
        if not leases_dir.is_dir():
            return []
        events: list[dict[str, Any]] = []
        for lease_dir in sorted(leases_dir.iterdir(), key=lambda item: item.name):
            if lease_dir.is_symlink() or not lease_dir.is_dir():
                if lease_dir.is_symlink():
                    raise CognitiveRunStoreError("stage_lease_symlink_not_allowed")
                continue
            version_files = []
            for entry in lease_dir.iterdir():
                if entry.is_symlink():
                    raise CognitiveRunStoreError("stage_lease_symlink_not_allowed")
                match = VERSION_FILE_PATTERN.fullmatch(entry.name)
                if match is not None:
                    version_files.append(entry)
            if not version_files:
                continue
            version_files.sort(key=lambda item: item.name)
            try:
                sample = json.loads(version_files[0].read_text(encoding="utf-8"))
            except (OSError, UnicodeError, ValueError):
                raise CognitiveRunStoreError("stage_lease_event_invalid") from None
            if not isinstance(sample, Mapping):
                raise CognitiveRunStoreError("stage_lease_event_invalid")
            lease_id = _lease_id(sample.get("lease_id"))
            for expected_version, path in enumerate(version_files, start=1):
                events.append(
                    self._read_lease_event_file(
                        path,
                        tenant_id=tenant,
                        cognitive_run_id=run_id,
                        lease_id=lease_id,
                        expected_version=expected_version,
                    )
                )
        return self._validate_lease_event_chain(
            events, tenant_id=tenant, cognitive_run_id=run_id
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
        lease = _lease_id(lease_id)
        version = _lease_version(expected_version, "expected_lease_version", minimum=0) + 1
        _lease_version(version, "lease_version")
        self._validate_lease_event(
            event,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            lease_id=lease,
            expected_version=version,
        )
        path = self._lease_dir(tenant_id, cognitive_run_id, lease) / (
            f"v{version:06d}.json"
        )
        created = write_immutable_json(path, event)
        if created:
            return True, dict(event)
        existing = self._read_lease_event_file(
            path,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            lease_id=lease,
            expected_version=version,
        )
        if existing["event_digest"] == event.get("event_digest"):
            return False, existing
        raise StageLeaseConflict("stage_lease_version_conflict")

    @staticmethod
    def _latest_lease_events(
        events: list[dict[str, Any]],
    ) -> dict[str, dict[str, Any]]:
        latest: dict[str, dict[str, Any]] = {}
        for event in events:
            latest[event["lease_id"]] = event
        return latest

    @staticmethod
    def _lease_result(
        event: Mapping[str, Any], *, created: bool
    ) -> dict[str, Any]:
        return {
            "schema_version": STAGE_LEASE_RESULT_SCHEMA_VERSION,
            "created": created,
            "idempotent_replay": not created,
            "lease": dict(event),
            "execution_authority": "none",
        }

    @staticmethod
    def _stage_reconciled_not_completed(
        checkpoint: Mapping[str, Any], stage: str, after_time: str
    ) -> bool:
        for row in checkpoint.get("lifecycle_history") or []:
            if not isinstance(row, Mapping):
                continue
            if (
                row.get("event") == "INTERRUPTION_RECONCILED"
                and row.get("stage") == stage
                and row.get("resolution") == "CONFIRMED_NOT_COMPLETED"
                and isinstance(row.get("recorded_at"), str)
                and _after(row["recorded_at"], after_time)
            ):
                return True
        return False

    @staticmethod
    def _stage_reconciled_after(
        checkpoint: Mapping[str, Any], stage: str, after_time: str
    ) -> bool:
        for row in checkpoint.get("lifecycle_history") or []:
            if not isinstance(row, Mapping):
                continue
            if (
                row.get("event") == "INTERRUPTION_RECONCILED"
                and row.get("stage") == stage
                and isinstance(row.get("recorded_at"), str)
                and _after(row["recorded_at"], after_time)
            ):
                return True
        return False

    @staticmethod
    def _stage_confirmed_completed(
        checkpoint: Mapping[str, Any], stage: str
    ) -> bool:
        for row in checkpoint.get("lifecycle_history") or []:
            if not isinstance(row, Mapping):
                continue
            if (
                row.get("event") == "INTERRUPTION_RECONCILED"
                and row.get("stage") == stage
                and row.get("resolution") == "CONFIRMED_COMPLETED"
            ):
                return True
        return False

    def begin_stage(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        *,
        stage: str,
        worker_id: str,
        lease_seconds: int = 300,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        """Record a durable stage intent and acquire an exclusive stage lease."""
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        stage_name = _text(stage, "stage", max_length=64)
        worker = _text(worker_id, "worker_id", max_length=256)
        ttl = _lease_ttl(lease_seconds)
        timestamp = self._now(recorded_at)
        latest = self.load_latest(run_id, tenant)
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunRetired("cognitive_run_retired")
        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            raise CognitiveRunRecoveryRequired("cognitive_run_recovery_required")
        stages = latest["engine_record"].get("stages") or []
        stage_rows = [
            row for row in stages
            if isinstance(row, Mapping) and row.get("stage") == stage_name
        ]
        if not stage_rows:
            raise CognitiveRunStoreError("stage_not_found")
        if all(row.get("status") == "COMPLETED" for row in stage_rows):
            raise StageLeaseConflict("stage_already_completed")
        if self._stage_confirmed_completed(latest, stage_name):
            raise StageLeaseConflict("stage_confirmed_completed")
        events = self._load_all_lease_events(tenant, run_id)
        latest_leases = self._latest_lease_events(events)
        engine_revision = latest["engine_run_revision"]
        lease_epoch = 1
        for event_row in latest.get("lifecycle_history") or []:
            if (
                isinstance(event_row, Mapping)
                and event_row.get("event") in {"RUN_INITIALIZED", "RUN_RESTARTED"}
                and isinstance(event_row.get("checkpoint_version"), int)
            ):
                lease_epoch = max(lease_epoch, event_row["checkpoint_version"])
        stage_leases = [
            event for event in latest_leases.values()
            if event["stage"] == stage_name
            and event.get("engine_run_revision") == engine_revision
            and int(event.get("checkpoint_version") or 0) >= lease_epoch
        ]
        for event in stage_leases:
            if event["status"] == "COMPLETED":
                raise StageLeaseConflict("stage_already_completed")
            if event["status"] == "ACTIVE":
                if _at_or_before(event["expires_at"], timestamp):
                    raise StageLeaseConflict("stage_lease_expired_requires_recovery")
                raise StageLeaseConflict("stage_lease_conflict")
            if event["status"] in {"ABANDONED", "RECOVERY_REQUIRED"}:
                if not self._stage_reconciled_not_completed(
                    latest, stage_name, event["recorded_at"]
                ):
                    raise StageLeaseConflict("stage_recovery_required")
        prior_attempts = [
            int(event.get("attempt") or 0)
            for event in events
            if event["stage"] == stage_name
        ]
        attempt = max(prior_attempts, default=0) + 1
        if attempt > 10000:
            raise CognitiveRunStoreError("stage_lease_attempt_limit_exceeded")
        lease_id = f"athena-lease:{uuid4().hex}"
        stage_row = stage_rows[-1]
        stage_digest = _digest({
            "stage": stage_name,
            "status": stage_row.get("status"),
            "engine_run_revision": engine_revision,
            "checkpoint_version": latest["checkpoint_version"],
            "attempt": attempt,
        })
        claim_path = self._acquire_stage_claim(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            stage=stage_name,
            engine_run_revision=engine_revision,
            lease_epoch=lease_epoch,
            attempt=attempt,
            lease_id=lease_id,
        )
        event: dict[str, Any] = {
            "schema_version": STAGE_LEASE_SCHEMA_VERSION,
            "tenant_id": tenant,
            "cognitive_run_id": run_id,
            "lease_id": lease_id,
            "lease_version": 1,
            "previous_event_digest": None,
            "stage": stage_name,
            "stage_digest": stage_digest,
            "worker_id": worker,
            "attempt": attempt,
            "engine_run_revision": engine_revision,
            "status": "ACTIVE",
            "checkpoint_version": latest["checkpoint_version"],
            "acquired_at": timestamp,
            "recorded_at": timestamp,
            "heartbeat_at": timestamp,
            "expires_at": _shift_timestamp(timestamp, ttl),
            "lease_ttl_seconds": ttl,
            "execution_authority": "none",
        }
        event["event_digest"] = _digest(event)
        try:
            if claim_path is not None:
                refreshed_events = self._load_all_lease_events(tenant, run_id)
                for refreshed in self._latest_lease_events(refreshed_events).values():
                    if (
                        refreshed["stage"] == stage_name
                        and refreshed.get("engine_run_revision") == engine_revision
                        and int(refreshed.get("checkpoint_version") or 0)
                        >= lease_epoch
                    ):
                        if refreshed["status"] == "COMPLETED":
                            raise StageLeaseConflict("stage_already_completed")
                        if refreshed["status"] == "ACTIVE":
                            raise StageLeaseConflict("stage_lease_conflict")
            created, stored = self._persist_lease_event(
                tenant_id=tenant,
                cognitive_run_id=run_id,
                lease_id=lease_id,
                expected_version=0,
                event=event,
            )
        finally:
            if claim_path is not None:
                try:
                    claim_path.unlink()
                except FileNotFoundError:
                    pass
        return self._lease_result(stored, created=created)

    def _acquire_stage_claim(
        self,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        stage: str,
        engine_run_revision: int,
        lease_epoch: int = 1,
        attempt: int,
        lease_id: str,
    ) -> Path | None:
        token = _digest({
            "stage": stage,
            "engine_run_revision": engine_run_revision,
            "lease_epoch": lease_epoch,
            "attempt": attempt,
        })[:24]
        claim_path = (
            self._run_dir(tenant_id, cognitive_run_id)
            / "stage_claims"
            / f"claim_{token}.json"
        )
        claim = {
            "tenant_id": tenant_id,
            "cognitive_run_id": cognitive_run_id,
            "stage": stage,
            "engine_run_revision": engine_run_revision,
            "lease_epoch": lease_epoch,
            "attempt": attempt,
            "lease_id": lease_id,
            "execution_authority": "none",
        }
        if not write_immutable_json(claim_path, claim):
            raise StageLeaseConflict("stage_lease_conflict")
        return claim_path

    def release_orphan_stage_claims(
        self, tenant_id: str, cognitive_run_id: str
    ) -> dict[str, Any]:
        """Remove claim markers whose lease event was never persisted."""
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        self.load_latest(run_id, tenant)
        claims_dir = self._run_dir(tenant, run_id) / "stage_claims"
        if not claims_dir.exists():
            return {"released_count": 0, "execution_authority": "none"}
        events = self._load_all_lease_events(tenant, run_id)
        known_lease_ids = {event["lease_id"] for event in events}
        released = 0
        for path in sorted(claims_dir.glob("claim_*.json")):
            try:
                claim = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(claim, Mapping):
                continue
            if (
                claim.get("tenant_id") != tenant
                or claim.get("cognitive_run_id") != run_id
            ):
                continue
            if claim.get("lease_id") not in known_lease_ids:
                try:
                    path.unlink()
                except FileNotFoundError:
                    pass
                else:
                    released += 1
        return {"released_count": released, "execution_authority": "none"}

    def _owned_active_lease(
        self,
        *,
        cognitive_run_id: str,
        tenant_id: str,
        lease_id: str,
        worker_id: str,
        expected_lease_version: int,
    ) -> tuple[dict[str, Any], dict[str, Any], list[dict[str, Any]]]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        worker = _text(worker_id, "worker_id", max_length=256)
        expected = _lease_version(expected_lease_version, "expected_lease_version")
        latest = self.load_latest(run_id, tenant)
        events = self._load_all_lease_events(tenant, run_id)
        chain = [event for event in events if event["lease_id"] == lease]
        if not chain:
            raise StageLeaseNotFound("stage_lease_not_found")
        current = chain[-1]
        if current["lease_version"] != expected:
            raise StageLeaseConflict("stale_stage_lease_version")
        if current["status"] != "ACTIVE":
            raise StageLeaseConflict("stage_lease_not_active")
        if current["worker_id"] != worker:
            raise StageLeaseConflict("stage_lease_owner_mismatch")
        if current.get("engine_run_revision") != latest["engine_run_revision"]:
            raise StageLeaseConflict("stage_lease_engine_revision_mismatch")
        return latest, current, chain

    def heartbeat_stage(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        lease_id: str,
        *,
        worker_id: str,
        expected_lease_version: int,
        lease_seconds: int = 300,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        worker = _text(worker_id, "worker_id", max_length=256)
        ttl = _lease_ttl(lease_seconds)
        timestamp = self._now(recorded_at)
        latest, current, _ = self._owned_active_lease(
            cognitive_run_id=run_id,
            tenant_id=tenant,
            lease_id=lease,
            worker_id=worker,
            expected_lease_version=expected_lease_version,
        )
        if latest["lifecycle_state"] in {"RETIRED", "RECOVERY_REQUIRED"}:
            raise StageLeaseConflict("stage_lease_run_unavailable")
        if _at_or_before(current["expires_at"], timestamp):
            raise StageLeaseExpired("stage_lease_expired")
        new_expiry = _shift_timestamp(timestamp, ttl)
        if _after(current["expires_at"], new_expiry):
            new_expiry = current["expires_at"]
        event: dict[str, Any] = {
            "schema_version": STAGE_LEASE_SCHEMA_VERSION,
            "tenant_id": tenant,
            "cognitive_run_id": run_id,
            "lease_id": lease,
            "lease_version": current["lease_version"] + 1,
            "previous_event_digest": current["event_digest"],
            "stage": current["stage"],
            "stage_digest": current["stage_digest"],
            "worker_id": worker,
            "attempt": current["attempt"],
            "engine_run_revision": current["engine_run_revision"],
            "status": "ACTIVE",
            "checkpoint_version": current["checkpoint_version"],
            "acquired_at": current["acquired_at"],
            "recorded_at": timestamp,
            "heartbeat_at": timestamp,
            "expires_at": new_expiry,
            "lease_ttl_seconds": ttl,
            "execution_authority": "none",
        }
        event["event_digest"] = _digest(event)
        created, stored = self._persist_lease_event(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            lease_id=lease,
            expected_version=current["lease_version"],
            event=event,
        )
        return self._lease_result(stored, created=created)

    def complete_stage(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        lease_id: str,
        *,
        worker_id: str,
        expected_lease_version: int,
        outcome_ref: str | None = None,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        worker = _text(worker_id, "worker_id", max_length=256)
        timestamp = self._now(recorded_at)
        outcome = (
            _text(outcome_ref, "outcome_ref", max_length=512)
            if outcome_ref is not None
            else None
        )
        latest, current, _ = self._owned_active_lease(
            cognitive_run_id=run_id,
            tenant_id=tenant,
            lease_id=lease,
            worker_id=worker,
            expected_lease_version=expected_lease_version,
        )
        if latest["lifecycle_state"] in {"RETIRED", "RECOVERY_REQUIRED"}:
            raise StageLeaseConflict("stage_lease_run_unavailable")
        if _at_or_before(current["expires_at"], timestamp):
            raise StageLeaseExpired("stage_lease_expired")
        event: dict[str, Any] = {
            "schema_version": STAGE_LEASE_SCHEMA_VERSION,
            "tenant_id": tenant,
            "cognitive_run_id": run_id,
            "lease_id": lease,
            "lease_version": current["lease_version"] + 1,
            "previous_event_digest": current["event_digest"],
            "stage": current["stage"],
            "stage_digest": current["stage_digest"],
            "worker_id": worker,
            "attempt": current["attempt"],
            "engine_run_revision": current["engine_run_revision"],
            "status": "COMPLETED",
            "checkpoint_version": current["checkpoint_version"],
            "acquired_at": current["acquired_at"],
            "recorded_at": timestamp,
            "heartbeat_at": timestamp,
            "completed_at": timestamp,
            "expires_at": current["expires_at"],
            "lease_ttl_seconds": current["lease_ttl_seconds"],
            "outcome_ref": outcome,
            "execution_authority": "none",
        }
        event["event_digest"] = _digest(event)
        created, stored = self._persist_lease_event(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            lease_id=lease,
            expected_version=current["lease_version"],
            event=event,
        )
        return self._lease_result(stored, created=created)

    def _stage_recovery_lock(self, tenant: str, run_id: str) -> threading.RLock:
        token = sha256(f"{tenant}\x00{run_id}".encode("utf-8")).hexdigest()
        index = int(token[:8], 16) % len(self._recovery_lock_stripes)
        return self._recovery_lock_stripes[index]

    def _build_stage_recovery(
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
        """Validate fencing and build the recovery lease event and checkpoint.

        Nothing is written here. Both payloads are fully validated before the
        adapter publishes either record so validation failures never create a
        partial recovery.
        """
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        owner = _text(recovery_owner, "recovery_owner", max_length=256)
        expected_lease = _lease_version(
            expected_lease_version, "expected_lease_version"
        )
        expected_checkpoint = _version_number(
            expected_checkpoint_version, "expected_checkpoint_version"
        )
        expected_epoch = _version_number(
            expected_lease_epoch, "expected_lease_epoch"
        )
        expected_revision = _version_number(
            expected_engine_run_revision, "expected_engine_run_revision"
        )
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunRetired("cognitive_run_retired")
        current_epoch = _run_lease_epoch(latest)
        if expected_epoch != current_epoch:
            raise StageLeaseConflict("stage_lease_epoch_stale")
        if expected_revision != latest["engine_run_revision"]:
            raise StageLeaseConflict("stage_lease_engine_revision_stale")
        events = self._load_all_lease_events(tenant, run_id)
        lease_chain = [row for row in events if row["lease_id"] == lease]
        if not lease_chain:
            raise StageLeaseNotFound("stage_lease_not_found")
        current = lease_chain[-1]
        if current.get("engine_run_revision") != expected_revision:
            raise StageLeaseConflict("stage_lease_engine_revision_stale")
        if int(current.get("checkpoint_version") or 0) < current_epoch:
            raise StageLeaseConflict("stage_lease_epoch_stale")
        if current["status"] in {"ACTIVE", "RECOVERY_REQUIRED"}:
            latest_leases = self._latest_lease_events(events)
            if any(
                event["lease_id"] != lease
                and event["stage"] == current["stage"]
                and event.get("engine_run_revision") == expected_revision
                and int(event.get("checkpoint_version") or 0) >= current_epoch
                and int(event.get("attempt") or 0)
                > int(current.get("attempt") or 0)
                for event in latest_leases.values()
            ):
                raise StageLeaseConflict("stage_lease_superseded")
            if self._stage_reconciled_after(
                latest, current["stage"], current["recorded_at"]
            ):
                raise StageLeaseConflict("stage_lease_reconciled")
        lease_event_created = False
        healed_lease = False
        if current["status"] == "ACTIVE":
            if current["lease_version"] != expected_lease:
                raise StageLeaseConflict("stale_stage_lease_version")
            if _after(current["expires_at"], timestamp):
                raise StageLeaseConflict("stage_lease_not_expired")
            lease_version = _lease_version(
                current["lease_version"] + 1, "lease_version"
            )
            event: dict[str, Any] = {
                "schema_version": STAGE_LEASE_SCHEMA_VERSION,
                "tenant_id": tenant,
                "cognitive_run_id": run_id,
                "lease_id": lease,
                "lease_version": lease_version,
                "previous_event_digest": current["event_digest"],
                "stage": current["stage"],
                "stage_digest": current["stage_digest"],
                "worker_id": current["worker_id"],
                "attempt": current["attempt"],
                "engine_run_revision": current["engine_run_revision"],
                "status": "RECOVERY_REQUIRED",
                "checkpoint_version": current["checkpoint_version"],
                "acquired_at": current["acquired_at"],
                "recorded_at": timestamp,
                "heartbeat_at": current.get("heartbeat_at"),
                "expires_at": current["expires_at"],
                "lease_ttl_seconds": current["lease_ttl_seconds"],
                "recovery_owner": owner,
                "reason": "stage_lease_expired",
                "execution_authority": "none",
            }
            event["event_digest"] = _digest(event)
            self._validate_lease_event(
                event,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                lease_id=lease,
                expected_version=lease_version,
            )
            lease_event = event
            lease_event_created = True
        elif current["status"] == "RECOVERY_REQUIRED":
            if expected_lease > current["lease_version"]:
                raise StageLeaseConflict("stale_stage_lease_version")
            lease_event = dict(current)
            healed_lease = True
        else:
            raise StageLeaseConflict("stage_lease_not_active")
        recovered_version = lease_event["lease_version"]
        evidence_ref = f"stage_lease:{lease}:v{recovered_version}"

        checkpoint_to_store: dict[str, Any] | None = None
        checkpoint_created = False
        healed_partial = False
        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            run_checkpoint = latest
        else:
            if latest["checkpoint_version"] != expected_checkpoint:
                raise CognitiveRunConflict("stale_checkpoint_version")
            stage_name = str(lease_event["stage"])
            stage_rows = [
                row
                for row in latest["engine_record"].get("stages") or []
                if isinstance(row, Mapping) and row.get("stage") == stage_name
            ]
            if not stage_rows:
                raise CognitiveRunStoreError("interrupted_stage_not_found")
            if all(row.get("status") == "COMPLETED" for row in stage_rows):
                raise CognitiveRunStoreError("interrupted_stage_already_completed")
            version = latest["checkpoint_version"] + 1
            if version > MAX_CHECKPOINTS_PER_RUN:
                raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
            recovery_state = {
                "state": "RECONCILIATION_REQUIRED",
                "interrupted_stage": stage_name,
                "stage_completion_known": False,
                "reason": "stage_lease_expired",
                "recovery_owner": owner,
                "recovery_evidence_ref": evidence_ref,
                "recorded_at": timestamp,
                "requires_evidence_for_resolution": True,
                "previous_lifecycle_state": latest["lifecycle_state"],
                "execution_authority": "none",
            }
            checkpoint_to_store = self._build_checkpoint(
                version=version,
                previous=latest,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                engine_record=self._record_copy(latest["engine_record"]),
                lifecycle_state="RECOVERY_REQUIRED",
                recovery_state=recovery_state,
                event="STAGE_INTERRUPTED",
                stage=stage_name,
                reason="stage_lease_expired",
                resolution=None,
                evidence_ref=evidence_ref,
                idempotency_key=None,
                recorded_at=timestamp,
            )
            self._validate_checkpoint(
                checkpoint_to_store,
                tenant_id=tenant,
                cognitive_run_id=run_id,
                expected_version=version,
            )
            checkpoint_created = True
            healed_partial = healed_lease
            run_checkpoint = checkpoint_to_store
        return {
            "tenant_id": tenant,
            "cognitive_run_id": run_id,
            "lease_id": lease,
            "recovery_owner": owner,
            "recorded_at": timestamp,
            "expected_lease_version": expected_lease,
            "expected_checkpoint_version": expected_checkpoint,
            "expected_lease_epoch": expected_epoch,
            "expected_engine_run_revision": expected_revision,
            "lease_event": lease_event,
            "lease_event_created": lease_event_created,
            "checkpoint": run_checkpoint,
            "checkpoint_to_store": checkpoint_to_store,
            "checkpoint_created": checkpoint_created,
            "healed_partial_recovery": healed_partial,
            "recovery_evidence_ref": evidence_ref,
        }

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
        """Reclaim one expired lease and require run recovery in one operation.

        The file adapter serializes recovery per run and validates both
        records before publishing either immutable file. It cannot provide
        database transaction semantics: a crash between the lease event and
        the lifecycle checkpoint leaves a recoverable partial state that a
        repeated call heals without duplicating either record.
        """
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        lease = _lease_id(lease_id)
        with self._stage_recovery_lock(tenant, run_id):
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
            lease_created = False
            lease_event = dict(prepared["lease_event"])
            if prepared["lease_event_created"]:
                created, stored = self._persist_lease_event(
                    tenant_id=tenant,
                    cognitive_run_id=run_id,
                    lease_id=lease,
                    expected_version=lease_event["lease_version"] - 1,
                    event=lease_event,
                )
                lease_created = created
                lease_event = dict(stored)
            checkpoint = dict(prepared["checkpoint"])
            checkpoint_created = False
            if prepared["checkpoint_created"]:
                current = self.load_latest(run_id, tenant)
                if current["lifecycle_state"] == "RECOVERY_REQUIRED":
                    checkpoint = current
                else:
                    try:
                        published = self._publish(
                            tenant_id=tenant,
                            cognitive_run_id=run_id,
                            version=prepared["checkpoint_to_store"][
                                "checkpoint_version"
                            ],
                            checkpoint=prepared["checkpoint_to_store"],
                        )
                    except CognitiveRunConflict:
                        refreshed = self.load_latest(run_id, tenant)
                        if refreshed["lifecycle_state"] != "RECOVERY_REQUIRED":
                            raise
                        checkpoint = refreshed
                    else:
                        checkpoint = published["checkpoint"]
                        checkpoint_created = bool(published["created"])
            healed_partial = checkpoint_created and not lease_created
            created = lease_created or checkpoint_created
            return {
                "schema_version": STAGE_LEASE_RECOVERY_RESULT_SCHEMA_VERSION,
                "created": created,
                "idempotent_replay": not created,
                "lease_created": lease_created,
                "checkpoint_created": checkpoint_created,
                "healed_partial_recovery": healed_partial,
                "lease": lease_event,
                "checkpoint": checkpoint,
                "run_checkpoint": checkpoint,
                "run_lifecycle_state": "RECOVERY_REQUIRED",
                "run_checkpoint_version": checkpoint["checkpoint_version"],
                "recovery_evidence_ref": prepared["recovery_evidence_ref"],
                "recovery_owner": lease_event.get("recovery_owner") or prepared[
                    "recovery_owner"
                ],
                "requested_recovery_owner": prepared["recovery_owner"],
                "expected_lease_version": prepared["expected_lease_version"],
                "expected_lease_epoch": prepared["expected_lease_epoch"],
                "expected_engine_run_revision": prepared[
                    "expected_engine_run_revision"
                ],
                "storage_atomicity": (
                    "serialized_file_publication_with_crash_recovery_window"
                ),
                "database_transaction": False,
                "single_transaction": False,
                "atomic_transaction": False,
                "reconciliation_performed": False,
                "stage_replay_performed": False,
                "execution_authority": "none",
            }

    def reclaim_expired_stage(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        lease_id: str,
        *,
        recovery_owner: str,
        expected_lease_version: int,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        """Backward-compatible wrapper for the atomic stage recovery call."""
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        latest = self.load_latest(run_id, tenant)
        return self.recover_expired_stage(
            run_id,
            tenant,
            lease_id,
            recovery_owner=recovery_owner,
            expected_lease_version=expected_lease_version,
            expected_checkpoint_version=latest["checkpoint_version"],
            expected_lease_epoch=_run_lease_epoch(latest),
            expected_engine_run_revision=latest["engine_run_revision"],
            recorded_at=recorded_at,
        )

    def list_stage_leases(
        self,
        tenant_id: str,
        cognitive_run_id: str | None = None,
        *,
        now: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        checked_at = self._now(now)
        run_ids: list[str] = []
        if cognitive_run_id is not None:
            run_id = _run_id(cognitive_run_id)
            self.load_latest(run_id, tenant)
            run_ids = [run_id]
        else:
            listed = self.list_runs(tenant)
            run_ids = [row["cognitive_run_id"] for row in listed["runs"]]
        leases: list[dict[str, Any]] = []
        for run_id in run_ids:
            events = self._load_all_lease_events(tenant, run_id)
            latest_checkpoint = self.load_latest(run_id, tenant)
            for event in self._latest_lease_events(events).values():
                expired = (
                    event["status"] == "ACTIVE"
                    and _at_or_before(event["expires_at"], checked_at)
                )
                reconciled = self._stage_reconciled_after(
                    latest_checkpoint, event["stage"], event["recorded_at"]
                )
                leases.append({
                    **dict(event),
                    "expired": expired,
                    "reconciled": reconciled,
                    "abandoned": (
                        expired
                        or event["status"] in {"ABANDONED", "RECOVERY_REQUIRED"}
                    )
                    and not reconciled,
                    "recovery_owner": event.get("recovery_owner"),
                })
        leases.sort(key=lambda row: (row["cognitive_run_id"], row["lease_id"]))
        return {
            "schema_version": STAGE_LEASE_LIST_SCHEMA_VERSION,
            "tenant_id": tenant,
            "checked_at": checked_at,
            "leases": leases,
            "abandoned_count": sum(1 for row in leases if row["abandoned"]),
            "read_only": True,
            "execution_authority": "none",
        }

    def _result(
        self,
        checkpoint: Mapping[str, Any],
        *,
        tenant_id: str,
        cognitive_run_id: str,
        created: bool,
        idempotent_replay: bool,
    ) -> dict[str, Any]:
        version = checkpoint["checkpoint_version"]
        return {
            "schema_version": RESULT_SCHEMA_VERSION,
            "created": created,
            "idempotent_replay": idempotent_replay,
            "checkpoint": dict(checkpoint),
            "checkpoint_ref": self._reference(tenant_id, cognitive_run_id, version),
            "execution_authority": "none",
        }

    def _build_checkpoint(
        self,
        *,
        version: int,
        previous: Mapping[str, Any] | None,
        tenant_id: str,
        cognitive_run_id: str,
        engine_record: dict[str, Any],
        lifecycle_state: str,
        recovery_state: Mapping[str, Any],
        event: str,
        stage: str | None,
        reason: str | None,
        resolution: str | None,
        evidence_ref: str | None,
        idempotency_key: str | None,
        recorded_at: str,
        extra_lifecycle_fields: Mapping[str, Any] | None = None,
    ) -> dict[str, Any]:
        if previous is None:
            stage_history = (
                []
                if self._is_provisional_record(engine_record)
                else self._stage_entries(engine_record)
            )
            lifecycle_history: list[dict[str, Any]] = []
            previous_digest = None
        else:
            prior_stages = list(previous["stage_history"])
            if self._is_provisional_record(engine_record):
                stage_history = prior_stages
            elif engine_record["run_revision"] == previous["engine_run_revision"]:
                if engine_record == previous["engine_record"]:
                    stage_history = prior_stages
                elif self._is_provisional_finalization(
                    previous,
                    {
                        "engine_record": engine_record,
                        "lifecycle_state": lifecycle_state,
                        "stage_history": prior_stages,
                    },
                ):
                    stage_history = [
                        *prior_stages,
                        *self._stage_entries(engine_record),
                    ]
                else:
                    raise CognitiveRunConflict("same_revision_engine_record_changed")
            else:
                stage_history = [*prior_stages, *self._stage_entries(engine_record)]
            if len(stage_history) > MAX_STAGE_HISTORY:
                raise CognitiveRunStoreError("stage_history_limit_exceeded")
            lifecycle_history = list(previous["lifecycle_history"])
            previous_digest = previous["checkpoint_digest"]
        lifecycle_row: dict[str, Any] = {
            "checkpoint_version": version,
            "lifecycle_state": lifecycle_state,
            "event": event,
            "stage": stage,
            "reason": reason,
            "resolution": resolution,
            "evidence_ref": evidence_ref,
            "recorded_at": recorded_at,
        }
        if extra_lifecycle_fields:
            lifecycle_row.update(dict(extra_lifecycle_fields))
        lifecycle_history.append(lifecycle_row)
        if len(lifecycle_history) > MAX_LIFECYCLE_HISTORY:
            raise CognitiveRunStoreError("lifecycle_history_limit_exceeded")
        submission_digest = self._submission_digest(
            version=version,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            idempotency_key=idempotency_key,
            lifecycle_state=lifecycle_state,
            recovery_state=recovery_state,
            engine_record=engine_record,
        )
        checkpoint: dict[str, Any] = {
            "schema_version": CHECKPOINT_SCHEMA_VERSION,
            "checkpoint_version": version,
            "previous_checkpoint_digest": previous_digest,
            "cognitive_run_id": cognitive_run_id,
            "tenant_id": tenant_id,
            "task_id": engine_record["task_id"],
            "recorded_at": recorded_at,
            "lifecycle_state": lifecycle_state,
            "recovery_state": dict(recovery_state),
            "engine_run_id": engine_record["run_id"],
            "engine_run_revision": engine_record["run_revision"],
            "engine_run_status": engine_record["status"],
            "request_idempotency_key": idempotency_key,
            "stage_history": stage_history,
            "lifecycle_history": lifecycle_history,
            "submission_digest": submission_digest,
            "engine_record": engine_record,
        }
        checkpoint["checkpoint_digest"] = _digest(checkpoint)
        return checkpoint

    def _publish(
        self,
        *,
        tenant_id: str,
        cognitive_run_id: str,
        version: int,
        checkpoint: Mapping[str, Any],
    ) -> dict[str, Any]:
        # Re-verify the record digest before publication; retrieval repeats
        # the same digest check, so a corrupted record never enters or leaves
        # the chain.
        verified = self._validate_checkpoint(
            checkpoint,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            expected_version=version,
        )
        path = self._checkpoint_path(tenant_id, cognitive_run_id, version)
        created = write_immutable_json(path, verified)
        if created:
            return self._result(
                checkpoint,
                tenant_id=tenant_id,
                cognitive_run_id=cognitive_run_id,
                created=True,
                idempotent_replay=False,
            )
        existing = self._read_checkpoint_file(
            path,
            tenant_id=tenant_id,
            cognitive_run_id=cognitive_run_id,
            version=version,
        )
        if existing["submission_digest"] == checkpoint["submission_digest"]:
            return self._result(
                existing,
                tenant_id=tenant_id,
                cognitive_run_id=cognitive_run_id,
                created=False,
                idempotent_replay=True,
            )
        if (
            checkpoint.get("request_idempotency_key") is not None
            and existing.get("request_idempotency_key")
            == checkpoint.get("request_idempotency_key")
            and existing["lifecycle_state"] == checkpoint["lifecycle_state"]
            and _record_fingerprint(existing["engine_record"])
            == _record_fingerprint(checkpoint["engine_record"])
        ):
            return self._result(
                existing,
                tenant_id=tenant_id,
                cognitive_run_id=cognitive_run_id,
                created=False,
                idempotent_replay=True,
            )
        raise CognitiveRunConflict("checkpoint_version_conflict")

    def _check_continuation(
        self,
        *,
        previous: Mapping[str, Any] | None,
        engine_record: Mapping[str, Any],
        allow_same_revision: bool,
        lifecycle_state: str | None = None,
    ) -> None:
        if previous is None:
            return
        same_revision = engine_record["run_revision"] == previous["engine_run_revision"]
        if same_revision:
            if engine_record != previous["engine_record"]:
                if self._is_provisional_finalization(
                    previous,
                    {
                        "engine_record": engine_record,
                        "lifecycle_state": (
                            lifecycle_state
                            if lifecycle_state is not None
                            else previous.get("lifecycle_state")
                        ),
                        "stage_history": [],
                    },
                ):
                    return
                raise CognitiveRunConflict("same_revision_engine_record_changed")
            if not allow_same_revision:
                raise CognitiveRunConflict("engine_run_revision_not_advanced")
            return
        if engine_record["run_revision"] != previous["engine_run_revision"] + 1:
            raise CognitiveRunConflict("run_revision_conflict")
        if engine_record.get("parent_run_id") != previous["engine_run_id"]:
            raise CognitiveRunConflict("parent_run_id_mismatch")
        prior_lineage = previous["engine_record"]["run_lineage"]
        lineage = engine_record["run_lineage"]
        if len(lineage) != len(prior_lineage) + 1 or lineage[:-1] != prior_lineage:
            raise CognitiveRunConflict("run_lineage_conflict")

    def restart_reconciled_provisional_run(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        engine_record: Mapping[str, Any],
        *,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        """Start a new stage-lease epoch for a reconciled provisional run."""
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] != "ACTIVE":
            raise CognitiveRunStoreError("provisional_restart_lifecycle_invalid")
        record = self._validate_engine_record(engine_record)
        if not self._is_provisional_record(record):
            raise CognitiveRunStoreError("provisional_restart_record_required")
        if record != latest["engine_record"]:
            raise CognitiveRunConflict("provisional_restart_record_mismatch")
        recovery = latest.get("recovery_state") or {}
        if recovery.get("state") != "RECONCILED":
            raise CognitiveRunConflict("provisional_run_not_reconciled")
        if recovery.get("resolution") != "CONFIRMED_NOT_COMPLETED":
            raise CognitiveRunStoreError("confirmed_completed_requires_new_run")
        version = expected + 1
        if version > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        checkpoint = self._build_checkpoint(
            version=version,
            previous=latest,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            engine_record=record,
            lifecycle_state="ACTIVE",
            recovery_state={},
            event="RUN_RESTARTED",
            stage=None,
            reason="reconciled_provisional_run_restart",
            resolution="CONFIRMED_NOT_COMPLETED",
            evidence_ref=recovery.get("evidence_ref"),
            idempotency_key=latest.get("request_idempotency_key"),
            recorded_at=timestamp,
            extra_lifecycle_fields={
                "restart_of_checkpoint_version": expected,
                "execution_authority": "none",
            },
        )
        return self._publish(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            version=version,
            checkpoint=checkpoint,
        )

    def append_stage_checkpoint(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        engine_record: Mapping[str, Any],
        *,
        stage: str,
        lease_id: str,
        lease_version: int,
        attempt: int,
        worker_id: str,
        stage_result_digest: str,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        """Append a fenced stage-completion checkpoint for a provisional run."""
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        stage_name = _text(stage, "stage", max_length=64)
        lease = _lease_id(lease_id)
        lease_ver = _lease_version(lease_version, "lease_version")
        worker = _text(worker_id, "worker_id", max_length=256)
        result_digest = _text(
            stage_result_digest, "stage_result_digest", max_length=128
        )
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunRetired("cognitive_run_retired")
        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            raise CognitiveRunRecoveryRequired("cognitive_run_recovery_required")
        if latest["lifecycle_state"] != "ACTIVE":
            raise CognitiveRunStoreError("stage_checkpoint_lifecycle_invalid")
        record = self._validate_engine_record(engine_record)
        if not self._is_provisional_record(record):
            raise CognitiveRunStoreError("stage_checkpoint_provisional_record_required")
        if record != latest["engine_record"]:
            raise CognitiveRunConflict("stage_checkpoint_engine_record_mismatch")
        stage_rows = [
            row for row in record.get("stages") or []
            if isinstance(row, Mapping) and row.get("stage") == stage_name
        ]
        if not stage_rows:
            raise CognitiveRunStoreError("stage_not_found")
        events = self._load_all_lease_events(tenant, run_id)
        lease_chain = [row for row in events if row["lease_id"] == lease]
        if not lease_chain:
            raise StageLeaseNotFound("stage_lease_not_found")
        current = lease_chain[-1]
        if current["lease_version"] != lease_ver:
            raise StageLeaseConflict("stale_stage_lease_version")
        if current["status"] != "ACTIVE":
            raise StageLeaseConflict("stage_lease_not_active")
        if current["worker_id"] != worker:
            raise StageLeaseConflict("stage_lease_owner_mismatch")
        if current["stage"] != stage_name:
            raise StageLeaseConflict("stage_lease_stage_mismatch")
        if current["attempt"] != _version_number(attempt, "attempt"):
            raise StageLeaseConflict("stage_lease_attempt_mismatch")
        if current.get("engine_run_revision") != record["run_revision"]:
            raise StageLeaseConflict("stage_lease_engine_revision_mismatch")
        if _at_or_before(current["expires_at"], timestamp):
            raise StageLeaseExpired("stage_lease_expired")
        version = expected + 1
        if version > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        evidence_ref = f"stage_checkpoint:{lease}:v{lease_ver}"
        checkpoint = self._build_checkpoint(
            version=version,
            previous=latest,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            engine_record=record,
            lifecycle_state="ACTIVE",
            recovery_state={},
            event="STAGE_CHECKPOINT_RECORDED",
            stage=stage_name,
            reason=None,
            resolution=None,
            evidence_ref=evidence_ref,
            idempotency_key=None,
            recorded_at=timestamp,
            extra_lifecycle_fields={
                "lease_id": lease,
                "lease_version": lease_ver,
                "attempt": current["attempt"],
                "worker_id": worker,
                "stage_result_digest": result_digest,
                "execution_authority": "none",
            },
        )
        return self._publish(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            version=version,
            checkpoint=checkpoint,
        )

    def append_checkpoint(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        engine_record: Mapping[str, Any],
        *,
        lifecycle_state: str | None = None,
        idempotency_key: str | None = None,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=0)
        record = self._validate_engine_record(engine_record)
        if lifecycle_state is None:
            lifecycle_state = (
                "COMPLETED"
                if record["status"] in {"COMPLETED", "PENDING_APPROVAL_REVIEW"}
                else "ACTIVE"
            )
        if lifecycle_state not in {"ACTIVE", "PENDING_APPROVAL", "COMPLETED"}:
            raise CognitiveRunStoreError("checkpoint_lifecycle_transition_invalid")
        key = None
        if idempotency_key is not None:
            key = _text(idempotency_key, "idempotency_key", max_length=256)
        timestamp = self._now(recorded_at)

        chain: list[dict[str, Any]] = []
        try:
            chain = self._read_chain(tenant, run_id)
        except CognitiveRunNotFound:
            chain = []
        latest = chain[-1] if chain else None

        if latest is not None:
            if latest["lifecycle_state"] == "RETIRED":
                raise CognitiveRunRetired("cognitive_run_retired")
            if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
                raise CognitiveRunRecoveryRequired("cognitive_run_recovery_required")
            if expected < latest["checkpoint_version"]:
                replay_version = expected + 1
                if replay_version <= latest["checkpoint_version"]:
                    existing = next(
                        row
                        for row in chain
                        if row["checkpoint_version"] == replay_version
                    )
                    submitted = self._submission_digest(
                        version=replay_version,
                        tenant_id=tenant,
                        cognitive_run_id=run_id,
                        idempotency_key=key,
                        lifecycle_state=lifecycle_state,
                        recovery_state={},
                        engine_record=record,
                    )
                    if existing["submission_digest"] == submitted:
                        return self._result(
                            existing,
                            tenant_id=tenant,
                            cognitive_run_id=run_id,
                            created=False,
                            idempotent_replay=True,
                        )
                    if (
                        key is not None
                        and existing.get("request_idempotency_key") == key
                        and existing["lifecycle_state"] == lifecycle_state
                        and _record_fingerprint(existing["engine_record"])
                        == _record_fingerprint(record)
                    ):
                        return self._result(
                            existing,
                            tenant_id=tenant,
                            cognitive_run_id=run_id,
                            created=False,
                            idempotent_replay=True,
                        )
                raise CognitiveRunConflict("stale_checkpoint_version")
            if expected > latest["checkpoint_version"]:
                raise CognitiveRunConflict("checkpoint_version_gap")
            self._check_continuation(
                previous=latest,
                engine_record=record,
                allow_same_revision=False,
                lifecycle_state=lifecycle_state,
            )
            if (
                latest["engine_run_revision"] == record["run_revision"]
                and self._is_provisional_record(latest["engine_record"])
                and not self._is_provisional_record(record)
            ):
                self._validate_provisional_finalization_leases(
                    tenant, run_id, latest, record
                )
        elif expected != 0:
            raise CognitiveRunConflict("checkpoint_version_gap")

        version = expected + 1
        if version > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        checkpoint = self._build_checkpoint(
            version=version,
            previous=latest,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            engine_record=record,
            lifecycle_state=lifecycle_state,
            recovery_state={},
            event=(
                "RUN_INITIALIZED"
                if self._is_provisional_record(record)
                else "ENGINE_RECORD_CHECKPOINTED"
            ),
            stage=None,
            reason=None,
            resolution=None,
            evidence_ref=None,
            idempotency_key=key,
            recorded_at=timestamp,
        )
        return self._publish(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            version=version,
            checkpoint=checkpoint,
        )

    def _validate_provisional_finalization_leases(
        self,
        tenant: str,
        run_id: str,
        previous: Mapping[str, Any],
        record: Mapping[str, Any],
    ) -> None:
        lease_epoch = 1
        for row in previous.get("lifecycle_history") or []:
            if (
                isinstance(row, Mapping)
                and row.get("event") in {"RUN_INITIALIZED", "RUN_RESTARTED"}
                and isinstance(row.get("checkpoint_version"), int)
            ):
                lease_epoch = max(lease_epoch, row["checkpoint_version"])
        engine_revision = record["run_revision"]
        events = self._load_all_lease_events(tenant, run_id)
        leases_by_stage: dict[str, dict[str, Any]] = {}
        for event in self._latest_lease_events(events).values():
            if (
                event.get("engine_run_revision") != engine_revision
                or int(event.get("checkpoint_version") or 0) < lease_epoch
            ):
                continue
            stage_name = event["stage"]
            current = leases_by_stage.get(stage_name)
            if (
                current is None
                or int(event.get("lease_version") or 0)
                > int(current.get("lease_version") or 0)
            ):
                leases_by_stage[stage_name] = event
        checkpoints_by_stage: dict[str, dict[str, Any]] = {}
        for row in previous.get("lifecycle_history") or []:
            if (
                isinstance(row, Mapping)
                and row.get("event") == "STAGE_CHECKPOINT_RECORDED"
                and isinstance(row.get("checkpoint_version"), int)
                and row["checkpoint_version"] >= lease_epoch
            ):
                checkpoints_by_stage[str(row.get("stage"))] = dict(row)
        final_rows = {
            row["stage"]: row
            for row in record.get("stages") or []
            if isinstance(row, Mapping) and row.get("stage") is not None
        }
        planned_stages = [
            row["stage"]
            for row in previous["engine_record"].get("stages") or []
            if isinstance(row, Mapping) and row.get("stage") is not None
        ]
        if not planned_stages:
            raise CognitiveRunConflict("stage_plan_missing")
        for stage_name in planned_stages:
            lease = leases_by_stage.get(stage_name)
            if lease is None or lease.get("status") != "COMPLETED":
                raise CognitiveRunConflict("stage_leases_incomplete")
            stage_row = final_rows.get(stage_name)
            if stage_row is None:
                raise CognitiveRunConflict("stage_result_missing")
            checkpoint_row = checkpoints_by_stage.get(stage_name)
            if (
                checkpoint_row is None
                or checkpoint_row.get("lease_id") != lease["lease_id"]
                or checkpoint_row.get("stage_result_digest")
                != _digest(dict(stage_row))
            ):
                raise CognitiveRunConflict("stage_checkpoint_digest_mismatch")

    def _append_lifecycle_transition(
        self,
        *,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        lifecycle_state: str,
        recovery_state: Mapping[str, Any],
        event: str,
        stage: str | None,
        reason: str | None,
        resolution: str | None,
        evidence_ref: str | None,
        recorded_at: str | None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunRetired("cognitive_run_retired")
        version = expected + 1
        if version > MAX_CHECKPOINTS_PER_RUN:
            raise CognitiveRunStoreError("checkpoint_retention_limit_exceeded")
        engine_record = self._record_copy(latest["engine_record"])
        checkpoint = self._build_checkpoint(
            version=version,
            previous=latest,
            tenant_id=tenant,
            cognitive_run_id=run_id,
            engine_record=engine_record,
            lifecycle_state=lifecycle_state,
            recovery_state=recovery_state,
            event=event,
            stage=stage,
            reason=reason,
            resolution=resolution,
            evidence_ref=evidence_ref,
            idempotency_key=None,
            recorded_at=timestamp,
        )
        return self._publish(
            tenant_id=tenant,
            cognitive_run_id=run_id,
            version=version,
            checkpoint=checkpoint,
        )

    @staticmethod
    def _record_copy(record: Mapping[str, Any]) -> dict[str, Any]:
        return json.loads(json.dumps(dict(record)))

    def mark_interrupted(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        *,
        stage: str,
        reason: str = "process_interrupted",
        recovery_owner: str | None = None,
        evidence_ref: str | None = None,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        stage_name = _text(stage, "stage", max_length=64)
        reason_text = _text(reason, "reason", max_length=256)
        owner = (
            _text(recovery_owner, "recovery_owner", max_length=256)
            if recovery_owner is not None
            else None
        )
        evidence = (
            _text(evidence_ref, "evidence_ref", max_length=512)
            if evidence_ref is not None
            else None
        )
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunRetired("cognitive_run_retired")
        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            raise CognitiveRunConflict("run_already_requires_reconciliation")
        stages = latest["engine_record"].get("stages") or []
        stage_rows = [
            row for row in stages
            if isinstance(row, Mapping) and row.get("stage") == stage_name
        ]
        if not stage_rows:
            raise CognitiveRunStoreError("interrupted_stage_not_found")
        if all(row.get("status") == "COMPLETED" for row in stage_rows):
            raise CognitiveRunStoreError("interrupted_stage_already_completed")
        recovery_state = {
            "state": "RECONCILIATION_REQUIRED",
            "interrupted_stage": stage_name,
            "stage_completion_known": False,
            "reason": reason_text,
            "recovery_owner": owner,
            "recovery_evidence_ref": evidence,
            "recorded_at": timestamp,
            "requires_evidence_for_resolution": True,
            "previous_lifecycle_state": latest["lifecycle_state"],
            "execution_authority": "none",
        }
        return self._append_lifecycle_transition(
            cognitive_run_id=run_id,
            tenant_id=tenant,
            expected_version=expected,
            lifecycle_state="RECOVERY_REQUIRED",
            recovery_state=recovery_state,
            event="STAGE_INTERRUPTED",
            stage=stage_name,
            reason=reason_text,
            resolution=None,
            evidence_ref=evidence,
            recorded_at=timestamp,
        )

    def reconcile_interrupted(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        *,
        resolution: str,
        evidence_ref: str,
        stage: str | None = None,
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        if resolution not in RECONCILIATION_RESOLUTIONS:
            raise CognitiveRunStoreError("reconciliation_resolution_invalid")
        evidence = _text(evidence_ref, "evidence_ref", max_length=512)
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] != "RECOVERY_REQUIRED":
            raise CognitiveRunStoreError("no_recovery_required")
        recovery = latest["recovery_state"]
        interrupted_stage = recovery.get("interrupted_stage")
        if stage is not None:
            requested_stage = _text(stage, "stage", max_length=64)
            if requested_stage != interrupted_stage:
                raise CognitiveRunStoreError("reconciliation_stage_mismatch")
        previous_lifecycle = recovery.get("previous_lifecycle_state")
        if previous_lifecycle not in {"ACTIVE", "COMPLETED"}:
            previous_lifecycle = "ACTIVE"
        stage_completed = resolution == "CONFIRMED_COMPLETED"
        reconciliation_state = {
            "state": "RECONCILED",
            "interrupted_stage": interrupted_stage,
            "resolution": resolution,
            "stage_completion_known": True,
            "stage_completed": stage_completed,
            "evidence_ref": evidence,
            "reconciled_at": timestamp,
            "recovery_requires_review": False,
            "execution_authority": "none",
        }
        return self._append_lifecycle_transition(
            cognitive_run_id=run_id,
            tenant_id=tenant,
            expected_version=expected,
            lifecycle_state=previous_lifecycle,
            recovery_state=reconciliation_state,
            event="INTERRUPTION_RECONCILED",
            stage=interrupted_stage,
            reason=None,
            resolution=resolution,
            evidence_ref=evidence,
            recorded_at=timestamp,
        )

    def retire_run(
        self,
        cognitive_run_id: str,
        tenant_id: str,
        expected_version: int,
        *,
        reason: str = "retention_lifecycle_retired",
        recorded_at: str | None = None,
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        expected = _version_number(expected_version, "expected_version", minimum=1)
        reason_text = _text(reason, "reason", max_length=256)
        timestamp = self._now(recorded_at)
        chain = self._read_chain(tenant, run_id)
        latest = chain[-1]
        if latest["checkpoint_version"] != expected:
            raise CognitiveRunConflict("stale_checkpoint_version")
        if latest["lifecycle_state"] == "RETIRED":
            raise CognitiveRunConflict("run_already_retired")
        if latest["lifecycle_state"] == "RECOVERY_REQUIRED":
            raise CognitiveRunRecoveryRequired("cognitive_run_recovery_required")
        retirement_state = {
            "state": "RETIRED",
            "reason": reason_text,
            "retired_at": timestamp,
            "execution_authority": "none",
        }
        return self._append_lifecycle_transition(
            cognitive_run_id=run_id,
            tenant_id=tenant,
            expected_version=expected,
            lifecycle_state="RETIRED",
            recovery_state=retirement_state,
            event="RUN_RETIRED",
            stage=None,
            reason=reason_text,
            resolution=None,
            evidence_ref=None,
            recorded_at=timestamp,
        )

    def load_latest(
        self, cognitive_run_id: str, tenant_id: str
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        chain = self._read_chain(tenant, run_id)
        return dict(chain[-1])

    def load_checkpoint(
        self, cognitive_run_id: str, tenant_id: str, version: int
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        version_number = _version_number(version, "checkpoint_version")
        chain = self._read_chain(tenant, run_id)
        if version_number > len(chain):
            raise CognitiveRunNotFound("checkpoint_not_found")
        return dict(chain[version_number - 1])

    def resume_state(
        self, cognitive_run_id: str, tenant_id: str
    ) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        run_id = _run_id(cognitive_run_id)
        latest = self.load_latest(run_id, tenant)
        version = latest["checkpoint_version"]
        lifecycle = latest["lifecycle_state"]
        recovery = latest["recovery_state"]
        recovery_required = lifecycle == "RECOVERY_REQUIRED"
        retired = lifecycle == "RETIRED"
        provisional = self._is_provisional_record(latest["engine_record"])
        if retired:
            required_action = "run_retired"
        elif recovery_required:
            required_action = "reconcile_interrupted_stage"
        elif provisional:
            required_action = "recover_interrupted_stage"
        else:
            required_action = None
        record = self._record_copy(latest["engine_record"])
        record["durable_checkpoint"] = {
            "schema_version": "athena.cognitive_run_checkpoint_ref.v1",
            "cognitive_run_id": run_id,
            "checkpoint_version": version,
            "checkpoint_ref": self._reference(tenant, run_id, version),
            "checkpoint_digest": latest["checkpoint_digest"],
            "lifecycle_state": lifecycle,
            "execution_authority": "none",
        }
        return {
            "schema_version": RESUME_SCHEMA_VERSION,
            "cognitive_run_id": run_id,
            "tenant_id": tenant,
            "task_id": latest["task_id"],
            "checkpoint_version": version,
            "checkpoint_digest": latest["checkpoint_digest"],
            "checkpoint_ref": self._reference(tenant, run_id, version),
            "lifecycle_state": lifecycle,
            "recovery_state": dict(recovery),
            "recovery_required": recovery_required,
            "provisional_run": provisional,
            "can_resume": (
                not recovery_required and not retired and not provisional
            ),
            "required_action": required_action,
            "stage_history_count": len(latest["stage_history"]),
            "lifecycle_history_count": len(latest["lifecycle_history"]),
            "engine_record": record,
            "read_only": True,
            "execution_authority": "none",
        }

    def list_runs(self, tenant_id: str) -> dict[str, Any]:
        tenant = _tenant(tenant_id)
        tenant_dir = self._tenant_dir(tenant)
        if self.base_path.is_symlink():
            raise CognitiveRunStoreError("run_store_symlink_not_allowed")
        if tenant_dir.is_symlink():
            raise CognitiveRunStoreError("tenant_directory_symlink_not_allowed")
        if not tenant_dir.is_dir():
            return {
                "schema_version": LIST_SCHEMA_VERSION,
                "tenant_id": tenant,
                "runs": [],
                "invalid_count": 0,
                "invalid_runs": [],
                "read_only": True,
                "execution_authority": "none",
            }
        run_dirs = sorted(
            (
                entry
                for entry in tenant_dir.iterdir()
                if entry.is_dir() and not entry.is_symlink()
            ),
            key=lambda entry: entry.name,
        )
        runs: list[dict[str, Any]] = []
        invalid: list[dict[str, Any]] = []
        for run_dir in run_dirs:
            if RUN_DIR_PATTERN.fullmatch(run_dir.name) is None:
                continue
            version_files = [
                entry
                for entry in run_dir.iterdir()
                if VERSION_FILE_PATTERN.fullmatch(entry.name) is not None
            ]
            if not version_files:
                continue
            sample = next(
                (
                    entry
                    for entry in sorted(version_files, key=lambda item: item.name)
                    if entry.is_file() and not entry.is_symlink()
                ),
                None,
            )
            if sample is None:
                invalid.append({"run_dir": run_dir.name, "reason": "empty_run_record"})
                continue
            try:
                raw = json.loads(sample.read_text(encoding="utf-8"))
                candidate_id = raw.get("cognitive_run_id")
                latest = self.load_latest(candidate_id, tenant)
            except (OSError, UnicodeError, ValueError, TypeError):
                invalid.append({"run_dir": run_dir.name, "reason": "run_record_invalid"})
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
            if len(runs) >= MAX_RETURNED_RUNS:
                break
        return {
            "schema_version": LIST_SCHEMA_VERSION,
            "tenant_id": tenant,
            "runs": runs,
            "invalid_count": len(invalid),
            "invalid_runs": invalid,
            "read_only": True,
            "execution_authority": "none",
        }
