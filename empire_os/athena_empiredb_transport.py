"""Least-privilege EmpireDB transport for ATHENA cognitive persistence.

Uses the dedicated NOLOGIN database role ``empire_athena_runtime`` defined by
migration 080. The transport exposes only the bounded ATHENA persistence RPCs;
it never accepts arbitrary SQL and never receives commercial authority.

If ``ATHENA_EMPIREDB_DSN`` is not configured, construction fails closed. This
is not a live connection claim.
"""
from __future__ import annotations

import json
from typing import Any, Callable, Mapping

from empire_os.runtime_env import load_runtime_env


ROLE = "empire_athena_runtime"
ENV_PATH = "/etc/empire_os.env"
ENV_KEY = "ATHENA_EMPIREDB_DSN"

_OPERATIONS: dict[str, tuple[str, tuple[str, ...], frozenset[str]]] = {
    "append_checkpoint": (
        "select public.athena_append_cognitive_checkpoint(%s,%s,%s,%s::jsonb)",
        (
            "p_tenant_id",
            "p_cognitive_run_id",
            "p_expected_version",
            "p_checkpoint",
        ),
        frozenset({"p_checkpoint"}),
    ),
    "read_checkpoints": (
        "select public.athena_read_cognitive_checkpoints(%s,%s)",
        ("p_tenant_id", "p_cognitive_run_id"),
        frozenset(),
    ),
    "list_runs": (
        "select public.athena_list_cognitive_runs(%s,%s)",
        ("p_tenant_id", "p_limit"),
        frozenset(),
    ),
    "append_stage_lease_event": (
        "select public.athena_append_cognitive_stage_lease_event(%s,%s,%s,%s,%s::jsonb)",
        (
            "p_tenant_id",
            "p_cognitive_run_id",
            "p_lease_id",
            "p_expected_version",
            "p_event",
        ),
        frozenset({"p_event"}),
    ),
    "read_stage_lease_events": (
        "select public.athena_read_cognitive_stage_lease_events(%s,%s)",
        ("p_tenant_id", "p_cognitive_run_id"),
        frozenset(),
    ),
    "recover_expired_stage_lease": (
        "select public.athena_recover_expired_cognitive_stage_lease("
        "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb)",
        (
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
        ),
        frozenset({"p_event", "p_checkpoint"}),
    ),
}

_SAFE_REASONS = frozenset({
    "checkpoint_version_invalid",
    "checkpoint_contract_invalid",
    "checkpoint_chain_start_invalid",
    "stale_checkpoint_version",
    "cognitive_run_not_found",
    "checkpoint_previous_digest_mismatch",
    "checkpoint_task_mismatch",
    "stage_lease_version_invalid",
    "stage_lease_event_invalid",
    "stage_lease_chain_start_invalid",
    "stage_lease_not_found",
    "stage_lease_conflict",
    "stale_stage_lease_version",
    "stage_lease_previous_digest_mismatch",
    "stage_lease_not_expired",
    "stage_lease_not_active",
    "stage_lease_epoch_stale",
    "stage_lease_engine_revision_stale",
    "stage_lease_fencing_mismatch",
    "stage_lease_recovery_invalid",
    "stage_lease_reconciled",
    "stage_lease_superseded",
    "cognitive_run_retired",
    "interrupted_stage_already_completed",
})


class AthenaPersistenceUnavailable(RuntimeError):
    """Dedicated ATHENA persistence DSN or connection is unavailable."""


class AthenaPersistenceRequestError(RuntimeError):
    """Bounded persistence RPC failed; only an allow-listed reason is exposed."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


class AthenaEmpireDbTransport:
    """Execute only the allow-listed ATHENA persistence RPCs."""

    def __init__(
        self,
        dsn: str,
        *,
        connect_factory: Callable[..., Any] | None = None,
        connect_timeout_seconds: int = 5,
    ) -> None:
        self._dsn = str(dsn or "").strip()
        if not self._dsn:
            raise AthenaPersistenceUnavailable(
                "athena_empiredb_dsn_not_configured"
            )
        if connect_timeout_seconds < 1 or connect_timeout_seconds > 30:
            raise AthenaPersistenceUnavailable(
                "athena_empiredb_connect_timeout_invalid"
            )
        self._connect_timeout = connect_timeout_seconds
        if connect_factory is None:
            try:
                import psycopg
            except ImportError as exc:
                raise AthenaPersistenceUnavailable(
                    "psycopg_required_for_athena_persistence"
                ) from exc
            connect_factory = psycopg.connect
        self._connect = connect_factory

    @classmethod
    def from_environment(cls, env_path: str = ENV_PATH) -> "AthenaEmpireDbTransport":
        env = load_runtime_env(env_path)
        dsn = str(env.get(ENV_KEY) or "").strip()
        if not dsn:
            raise AthenaPersistenceUnavailable(
                "athena_empiredb_dsn_not_configured"
            )
        return cls(dsn)

    def execute(self, name: str, params: Mapping[str, Any]) -> Any:
        operation = _OPERATIONS.get(str(name or "").strip())
        if operation is None:
            raise AthenaPersistenceRequestError("unsupported_athena_persistence_rpc")
        sql, keys, json_keys = operation
        supplied = dict(params)
        if set(supplied) != set(keys):
            raise AthenaPersistenceRequestError("unexpected_athena_persistence_parameters")
        values: list[Any] = []
        for key in keys:
            value = supplied[key]
            if key in json_keys:
                value = (
                    None
                    if value is None
                    else json.dumps(
                        value,
                        sort_keys=True,
                        separators=(",", ":"),
                        ensure_ascii=False,
                    )
                )
            values.append(value)
        try:
            connection = self._connect(
                self._dsn,
                connect_timeout=self._connect_timeout,
                application_name="empire-athena-persistence",
            )
        except Exception as exc:
            raise AthenaPersistenceUnavailable(
                "athena_empiredb_connection_unavailable"
            ) from exc
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL statement_timeout = '15s'")
                    cursor.execute("SET LOCAL lock_timeout = '5s'")
                    cursor.execute(
                        "SET LOCAL idle_in_transaction_session_timeout = '30s'"
                    )
                    cursor.execute("SET LOCAL ROLE " + ROLE)
                    cursor.execute(sql, tuple(values))
                    row = cursor.fetchone()
        except Exception as exc:
            sqlstate = str(getattr(exc, "sqlstate", "") or "")
            if sqlstate.startswith("08"):
                raise AthenaPersistenceUnavailable(
                    "athena_empiredb_connection_lost"
                ) from exc
            if sqlstate in {"40001", "40P01"}:
                raise AthenaPersistenceRequestError(
                    "stale_stage_lease_version"
                    if name in {"append_stage_lease_event", "recover_expired_stage_lease"}
                    else "stale_checkpoint_version"
                ) from exc
            if sqlstate == "23505":
                raise AthenaPersistenceRequestError(
                    "checkpoint_version_conflict"
                    if name == "append_checkpoint"
                    else "stage_lease_version_conflict"
                ) from exc
            message = str(exc)
            reason = next(
                (token for token in _SAFE_REASONS if token in message),
                "athena_persistence_rpc_failed",
            )
            raise AthenaPersistenceRequestError(reason) from exc
        if not row or len(row) != 1:
            raise AthenaPersistenceRequestError(
                "athena_persistence_rpc_invalid_result"
            )
        return row[0]
