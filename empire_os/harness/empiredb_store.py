"""Canonical EmpireDB store for tenant-bound universal workflow runs."""
from __future__ import annotations
from datetime import datetime, timezone
import uuid
from typing import Any, Mapping
from .runtime import WorkflowRun

class EmpireDbWorkflowRunStoreError(RuntimeError):
    """Canonical workflow persistence contract failed."""
class EmpireDbWorkflowRunStoreUnavailable(EmpireDbWorkflowRunStoreError):
    """Dedicated tenant-bound EmpireDB transport is unavailable."""
class EmpireDbWorkflowRunStoreConflict(EmpireDbWorkflowRunStoreError):
    """A stale write or workflow contract conflict was rejected."""

class EmpireDbWorkflowRunStore:
    """Durable store; EmpireDB independently rechecks session_user tenant scope."""
    def __init__(self, transport: Any) -> None:
        if transport is None or not callable(getattr(transport,"execute",None)):
            raise TypeError("transport must provide execute(operation, params)")
        self._transport=transport

    @staticmethod
    def _tenant(tenant_id: str) -> str:
        if not isinstance(tenant_id,str) or not tenant_id.strip():
            raise ValueError("tenant_id is required")
        try: parsed=uuid.UUID(tenant_id.strip())
        except (ValueError,AttributeError) as exc:
            raise ValueError("tenant_id must be a canonical UUID") from exc
        canonical=str(parsed)
        if tenant_id.strip().lower()!=canonical:
            raise ValueError("tenant_id must use canonical UUID notation")
        return canonical

    @staticmethod
    def _expected(value: str | None) -> str | None:
        if value is None: return None
        if not isinstance(value,str) or not value.strip():
            raise ValueError("expected_updated_at must be an ISO-8601 timestamp or None")
        try: parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
        except ValueError as exc:
            raise ValueError("expected_updated_at must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None:
            raise ValueError("expected_updated_at must include a timezone")
        return value


    @staticmethod
    def _timestamp_matches(left: Any, right: Any) -> bool:
        """Compare PostgreSQL JSON timestamps by instant, not text formatting."""
        def parse(value: Any):
            if isinstance(value, datetime):
                parsed = value
            elif isinstance(value, str) and value.strip():
                try:
                    parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
                except ValueError:
                    return None
            else:
                return None
            if parsed.tzinfo is None:
                return None
            return parsed.astimezone(timezone.utc)

        left_parsed, right_parsed = parse(left), parse(right)
        return left_parsed is not None and right_parsed is not None and left_parsed == right_parsed

    def _call(self, operation: str, params: Mapping[str,Any]) -> Any:
        from .empiredb_transport import EmpireHarnessPersistenceRequestError,EmpireHarnessPersistenceUnavailable
        try: return self._transport.execute(operation,params)
        except EmpireHarnessPersistenceUnavailable:
            raise EmpireDbWorkflowRunStoreUnavailable("canonical workflow persistence unavailable") from None
        except EmpireHarnessPersistenceRequestError as exc:
            if exc.reason in {"workflow_run_already_exists","workflow_run_stale_or_contract_conflict"}:
                raise EmpireDbWorkflowRunStoreConflict("workflow run exists or has a stale version") from None
            raise EmpireDbWorkflowRunStoreError("canonical workflow persistence request rejected") from None
        except Exception:
            raise EmpireDbWorkflowRunStoreUnavailable("canonical workflow persistence unavailable") from None

    def current_tenant_id(self) -> str:
        raw=self._call("current_tenant",{})
        try:
            tenant=str(uuid.UUID(str(raw)))
        except (ValueError,TypeError,AttributeError) as exc:
            raise EmpireDbWorkflowRunStoreError("database tenant identity is unavailable") from exc
        return tenant

    def save_for_current_tenant(self, run: WorkflowRun,
                                expected_updated_at: str | None = None) -> int:
        return self.save(self.current_tenant_id(),run,expected_updated_at)

    def load_for_current_tenant(self, run_id: str,
                                workflow: Mapping[str,Any]) -> WorkflowRun | None:
        return self.load(self.current_tenant_id(),run_id,workflow)

    def history_for_current_tenant(self, run_id: str,
                                   workflow: Mapping[str,Any]) -> list[dict[str,Any]]:
        return self.history(self.current_tenant_id(),run_id,workflow)

    def save(self, tenant_id: str, run: WorkflowRun,
             expected_updated_at: str | None = None) -> int:
        tenant=self._tenant(tenant_id)
        if not isinstance(run,WorkflowRun): raise TypeError("run must be a WorkflowRun")
        expected=self._expected(expected_updated_at)
        raw=self._call("save_run",{
            "p_tenant_id":tenant,"p_run_id":run.run_id,
            "p_workflow_id":run.workflow["id"],"p_workflow_version":run.workflow["version"],
            "p_state":run.state.value,"p_snapshot":run.snapshot(),
            "p_expected_updated_at":expected,
        })
        if not isinstance(raw,Mapping) or not isinstance(raw.get("created"),bool):
            raise EmpireDbWorkflowRunStoreError("invalid canonical save response")
        revision=raw.get("revision")
        if isinstance(revision,bool) or not isinstance(revision,int) or revision<1:
            raise EmpireDbWorkflowRunStoreError("invalid canonical save revision")
        if raw["created"] != (expected is None) or not self._timestamp_matches(raw.get("updated_at"), run.updated_at):
            raise EmpireDbWorkflowRunStoreError("canonical save outcome mismatch")
        return revision

    def load(self,tenant_id: str,run_id: str,workflow: Mapping[str,Any]) -> WorkflowRun | None:
        tenant=self._tenant(tenant_id)
        if not isinstance(run_id,str) or not run_id.strip(): raise ValueError("run_id is required")
        raw=self._call("load_run",{"p_tenant_id":tenant,"p_run_id":run_id.strip()})
        if raw is None: return None
        if not isinstance(raw,Mapping): raise EmpireDbWorkflowRunStoreError("invalid canonical load response")
        snapshot,revision=raw.get("snapshot"),raw.get("revision")
        if not isinstance(snapshot,Mapping) or isinstance(revision,bool) or not isinstance(revision,int) or revision<1:
            raise EmpireDbWorkflowRunStoreError("invalid canonical workflow snapshot response")
        if snapshot.get("run_id")!=run_id.strip() or not self._timestamp_matches(raw.get("updated_at"), snapshot.get("updated_at")):
            raise EmpireDbWorkflowRunStoreError("canonical workflow snapshot identity mismatch")
        try: return WorkflowRun.from_snapshot(workflow,snapshot)
        except (TypeError,ValueError) as exc:
            raise EmpireDbWorkflowRunStoreError("canonical workflow snapshot violates its contract") from exc

    def history(self,tenant_id: str,run_id: str,workflow: Mapping[str,Any]) -> list[dict[str,Any]]:
        tenant=self._tenant(tenant_id)
        if not isinstance(run_id,str) or not run_id.strip(): raise ValueError("run_id is required")
        raw=self._call("read_run_history",{"p_tenant_id":tenant,"p_run_id":run_id.strip()})
        if not isinstance(raw,list): raise EmpireDbWorkflowRunStoreError("invalid canonical workflow history response")
        result=[]
        for revision,event in enumerate(raw,start=1):
            if not isinstance(event,Mapping) or event.get("revision")!=revision:
                raise EmpireDbWorkflowRunStoreError("workflow history revision chain is incomplete")
            snapshot=event.get("snapshot")
            if not isinstance(snapshot,Mapping) or snapshot.get("run_id")!=run_id.strip():
                raise EmpireDbWorkflowRunStoreError("workflow history identity mismatch")
            try: restored=WorkflowRun.from_snapshot(workflow,snapshot)
            except (TypeError,ValueError) as exc:
                raise EmpireDbWorkflowRunStoreError("workflow history snapshot is invalid") from exc
            if event.get("state")!=restored.state.value:
                raise EmpireDbWorkflowRunStoreError("workflow history state mismatch")
            result.append({"revision":revision,"state":restored.state.value,
                           "recorded_at":event.get("recorded_at"),"snapshot":restored.snapshot()})
        return result

    @classmethod
    def from_environment(cls) -> "EmpireDbWorkflowRunStore":
        from .empiredb_transport import EmpireHarnessEmpireDbTransport,EmpireHarnessPersistenceUnavailable
        try: transport=EmpireHarnessEmpireDbTransport.from_environment()
        except EmpireHarnessPersistenceUnavailable:
            raise EmpireDbWorkflowRunStoreUnavailable("canonical workflow persistence unavailable") from None
        return cls(transport)
