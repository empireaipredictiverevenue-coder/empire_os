"""Generic PostgreSQL test adapter for governed workflow run tests.

This adapter is not the canonical production store. It accepts an injected
DB-API connection factory for isolated tests and does not enforce the canonical
EmpireDB session_user tenant binding. Production must use EmpireDbWorkflowRunStore
and the dedicated allow-listed EmpireDB transport. This module never opens a
global connection or provisions schema.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable, Mapping

from .runtime import WorkflowRun


class WorkflowRunPersistenceError(RuntimeError):
    """Raised when a workflow run cannot be safely persisted or restored."""


class PostgresWorkflowRunStore:
    """Test-only PostgreSQL store using an injected DB-API connection factory.

    The target table must be provisioned by the canonical EmpireDB migration
    process. Every read/write includes tenant_id; callers must obtain that ID
    from the authenticated tenant context, never from untrusted workflow input.
    """

    def __init__(self, connection_factory: Callable[[], Any],
                 table_name: str = "empire_workflow_runs"):
        if not callable(connection_factory):
            raise TypeError("connection_factory must be callable")
        if not isinstance(table_name, str) or not re.fullmatch(
            r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)?", table_name
        ):
            raise ValueError("table_name must be a safe SQL identifier")
        self._connection_factory = connection_factory
        self._table = table_name

    @staticmethod
    def _tenant(tenant_id: str) -> str:
        if not isinstance(tenant_id, str) or not tenant_id.strip():
            raise ValueError("tenant_id is required")
        return tenant_id.strip()

    @staticmethod
    def _execute(connection: Any, sql: str, params: tuple[Any, ...]) -> Any:
        cursor = connection.cursor()
        try:
            cursor.execute(sql, params)
            return cursor
        except Exception:
            cursor.close()
            raise

    def save(self, tenant_id: str, run: WorkflowRun,
             expected_updated_at: str | None = None) -> None:
        """Persist a run; updates require the caller's last-read timestamp.

        Omitting expected_updated_at permits an initial insert only. Existing
        rows are updated with compare-and-swap semantics to prevent stale
        workers from silently overwriting a newer workflow state.
        """
        tenant = self._tenant(tenant_id)
        if expected_updated_at is not None and (
            not isinstance(expected_updated_at, str) or not expected_updated_at.strip()
        ):
            raise ValueError("expected_updated_at must be a non-empty timestamp or None")
        if not isinstance(run, WorkflowRun):
            raise TypeError("run must be a WorkflowRun")
        snapshot = run.snapshot()
        sql = f"""
            INSERT INTO {self._table} AS stored
                (tenant_id, run_id, workflow_id, workflow_version, state,
                 snapshot, created_at, updated_at)
            VALUES (%s, %s, %s, %s, %s, %s::jsonb, %s, %s)
            ON CONFLICT (tenant_id, run_id) DO UPDATE SET
                workflow_id = EXCLUDED.workflow_id,
                workflow_version = EXCLUDED.workflow_version,
                state = EXCLUDED.state,
                snapshot = EXCLUDED.snapshot,
                updated_at = EXCLUDED.updated_at
            WHERE stored.workflow_id = EXCLUDED.workflow_id
              AND stored.workflow_version = EXCLUDED.workflow_version
              AND stored.updated_at = %s::timestamptz
        """
        connection = self._connection_factory()
        try:
            cursor = self._execute(connection, sql, (
                tenant, run.run_id, run.workflow["id"], run.workflow["version"],
                run.state.value, json.dumps(snapshot, separators=(",", ":")),
                run.created_at, run.updated_at, expected_updated_at,
            ))
            try:
                if cursor.rowcount == 0:
                    raise WorkflowRunPersistenceError(
                        "stale workflow update or workflow/version conflict for this tenant/run"
                    )
            finally:
                cursor.close()
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def load(self, tenant_id: str, run_id: str,
             workflow: Mapping[str, Any]) -> WorkflowRun | None:
        tenant = self._tenant(tenant_id)
        if not isinstance(run_id, str) or not run_id.strip():
            raise ValueError("run_id is required")
        sql = (
            f"SELECT snapshot FROM {self._table} "
            "WHERE tenant_id = %s AND run_id = %s"
        )
        connection = self._connection_factory()
        try:
            cursor = self._execute(connection, sql, (tenant, run_id.strip()))
            try:
                row = cursor.fetchone()
            finally:
                cursor.close()
            if row is None:
                return None
            raw = row[0] if not isinstance(row, Mapping) else row["snapshot"]
            if isinstance(raw, (str, bytes, bytearray)):
                snapshot = json.loads(raw)
            else:
                snapshot = raw
            if not isinstance(snapshot, Mapping):
                raise WorkflowRunPersistenceError("stored workflow snapshot is not a JSON object")
            if snapshot.get("run_id") != run_id.strip():
                raise WorkflowRunPersistenceError(
                    "stored workflow snapshot run_id does not match its tenant/run key"
                )
            try:
                return WorkflowRun.from_snapshot(workflow, snapshot)
            except (TypeError, ValueError) as exc:
                raise WorkflowRunPersistenceError(
                    "stored workflow snapshot does not match the supplied workflow contract"
                ) from exc
        finally:
            connection.close()
