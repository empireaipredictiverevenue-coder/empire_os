"""Allow-listed transport for tenant-bound universal workflow persistence.

Requires a dedicated EMPIRE_HARNESS_DSN authenticated as a login mapped by
EmpireDB migration 018. Database RPCs independently bind tenant_id to
PostgreSQL session_user; no general EmpireDB DSN fallback is permitted.
"""
from __future__ import annotations
import json
from typing import Any, Callable, Mapping
from empire_os.runtime_env import load_runtime_env

ROLE = "empire_harness_runtime"
ENV_PATH = "/etc/empire_os.env"
ENV_KEY = "EMPIRE_HARNESS_DSN"
_OPERATIONS: dict[str, tuple[str, tuple[str, ...], frozenset[str]]] = {
    "current_tenant": ("select public.empire_harness_current_tenant_id()", (), frozenset()),
    "save_run": (
        "select public.empire_harness_save_workflow_run(%s,%s,%s,%s,%s,%s::jsonb,%s)",
        ("p_tenant_id","p_run_id","p_workflow_id","p_workflow_version","p_state","p_snapshot","p_expected_updated_at"),
        frozenset({"p_snapshot"}),
    ),
    "load_run": (
        "select public.empire_harness_load_workflow_run(%s,%s)",
        ("p_tenant_id","p_run_id"),frozenset(),
    ),
    "read_run_history": (
        "select public.empire_harness_read_workflow_run_history(%s,%s)",
        ("p_tenant_id","p_run_id"),frozenset(),
    ),
}
_SAFE_REASONS = frozenset({
    "workflow_tenant_context_mismatch","workflow_snapshot_contract_invalid",
    "workflow_timestamp_order_invalid","workflow_run_already_exists",
    "workflow_run_stale_or_contract_conflict","workflow_run_id_invalid",
})

class EmpireHarnessPersistenceUnavailable(RuntimeError):
    """Dedicated tenant-bound EmpireDB connection is unavailable."""

class EmpireHarnessPersistenceRequestError(RuntimeError):
    """A bounded workflow persistence request failed."""
    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason

class EmpireHarnessEmpireDbTransport:
    """No arbitrary SQL, shared-tenant context or provider fallback."""
    def __init__(self, dsn: str, *, connect_factory: Callable[..., Any] | None = None,
                 connect_timeout_seconds: int = 5) -> None:
        self._dsn = str(dsn or "").strip()
        if not self._dsn:
            raise EmpireHarnessPersistenceUnavailable("empire_harness_dsn_not_configured")
        if not 1 <= connect_timeout_seconds <= 30:
            raise EmpireHarnessPersistenceUnavailable("empire_harness_connect_timeout_invalid")
        self._connect_timeout = connect_timeout_seconds
        if connect_factory is None:
            try:
                import psycopg
            except ImportError as exc:
                raise EmpireHarnessPersistenceUnavailable(
                    "psycopg_required_for_empire_harness_persistence") from exc
            connect_factory = psycopg.connect
        self._connect = connect_factory

    @classmethod
    def from_environment(cls, env_path: str = ENV_PATH) -> "EmpireHarnessEmpireDbTransport":
        env = load_runtime_env(env_path)
        dsn = str(env.get(ENV_KEY) or "").strip()
        if not dsn:
            raise EmpireHarnessPersistenceUnavailable("empire_harness_dsn_not_configured")
        return cls(dsn)

    def execute(self, name: str, params: Mapping[str, Any]) -> Any:
        operation = _OPERATIONS.get(str(name or "").strip())
        if operation is None:
            raise EmpireHarnessPersistenceRequestError("unsupported_empire_harness_persistence_operation")
        sql, keys, json_keys = operation
        supplied = dict(params)
        if set(supplied) != set(keys):
            raise EmpireHarnessPersistenceRequestError("unexpected_empire_harness_persistence_parameters")
        values = []
        for key in keys:
            value = supplied[key]
            if key in json_keys:
                value = json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False)
            values.append(value)
        try:
            connection = self._connect(self._dsn,connect_timeout=self._connect_timeout,
                                       application_name="empire-universal-harness")
        except Exception as exc:
            raise EmpireHarnessPersistenceUnavailable("empire_harness_connection_unavailable") from exc
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET LOCAL statement_timeout='10s'")
                    cursor.execute("SET LOCAL lock_timeout='3s'")
                    cursor.execute("SET LOCAL idle_in_transaction_session_timeout='20s'")
                    cursor.execute("SET LOCAL ROLE " + ROLE)
                    cursor.execute(sql,tuple(values))
                    row=cursor.fetchone()
        except Exception as exc:
            if str(getattr(exc,"sqlstate","") or "").startswith("08"):
                raise EmpireHarnessPersistenceUnavailable("empire_harness_connection_lost") from None
            reason=next((token for token in _SAFE_REASONS if token in str(exc)),
                        "empire_harness_persistence_failed")
            raise EmpireHarnessPersistenceRequestError(reason) from None
        if not row or len(row)!=1:
            raise EmpireHarnessPersistenceRequestError("empire_harness_persistence_invalid_result")
        return row[0]
