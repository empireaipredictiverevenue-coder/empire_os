"""Unit tests for the held, tenant-bound canonical EmpireDB workflow adapter."""
from pathlib import Path
import uuid
import pytest
from empire_os.harness import EmpireDbWorkflowRunStore,EmpireDbWorkflowRunStoreConflict,EmpireDbWorkflowRunStoreError,WorkflowRun
from empire_os.harness.empiredb_transport import EmpireHarnessEmpireDbTransport,EmpireHarnessPersistenceRequestError,EmpireHarnessPersistenceUnavailable,_OPERATIONS

def workflow():
    return {"id":"test.empiredb.workflow","version":"1.0.0","status":"active","owner_agent":"test-agent",
      "objective":"Verify canonical persistence","risk":"low","inputs":["payload"],
      "steps":[{"id":"inspect","action":"read evidence","side_effect":"read"}],
      "acceptance_criteria":["Valid snapshot restored"],"failure_policy":{"retry_limit":0,"escalate_after":0}}

class FakeTransport:
    def __init__(self): self.calls=[]; self.snapshot=None; self.revision=0; self.events=[]; self.current_tenant=str(uuid.uuid4())
    def execute(self,operation,params):
        self.calls.append((operation,dict(params)))
        if operation=="current_tenant": return self.current_tenant
        if operation=="save_run":
            snap=params["p_snapshot"]; expected=params["p_expected_updated_at"]
            if expected is None:
                if self.snapshot is not None: raise EmpireHarnessPersistenceRequestError("workflow_run_already_exists")
                self.revision=1; created=True
            else:
                if self.snapshot is None or self.snapshot["updated_at"]!=expected:
                    raise EmpireHarnessPersistenceRequestError("workflow_run_stale_or_contract_conflict")
                self.revision+=1; created=False
            self.snapshot=snap
            self.events.append({"revision":self.revision,"state":snap["state"],"snapshot":snap,"recorded_at":snap["updated_at"]})
            return {"created":created,"revision":self.revision,"updated_at":snap["updated_at"]}
        if operation=="load_run":
            return None if self.snapshot is None else {"snapshot":self.snapshot,"revision":self.revision,"updated_at":self.snapshot["updated_at"]}
        if operation=="read_run_history": return list(self.events)
        raise AssertionError("unexpected operation")

def test_store_round_trip_and_append_only_history():
    tenant=str(uuid.uuid4()); transport=FakeTransport(); store=EmpireDbWorkflowRunStore(transport); wf=workflow()
    run=WorkflowRun(wf,"run-1",{"payload":"alpha"})
    assert store.save(tenant,run)==1
    prior=run.updated_at; run.start()
    assert store.save(tenant,run,expected_updated_at=prior)==2
    restored=store.load(tenant,run.run_id,wf)
    assert restored is not None and restored.snapshot()==run.snapshot()
    history=store.history(tenant,run.run_id,wf)
    assert [x["revision"] for x in history]==[1,2]
    assert [x["state"] for x in history]==["pending","running"]

def test_store_derives_tenant_from_authenticated_database_session():
    transport=FakeTransport()
    store=EmpireDbWorkflowRunStore(transport)
    run=WorkflowRun(workflow(),"run-session-tenant")
    assert store.save_for_current_tenant(run)==1
    assert transport.calls[0][0]=="current_tenant"
    assert transport.calls[1][1]["p_tenant_id"]==transport.current_tenant


def test_store_rejects_non_uuid_tenant_before_transport():
    transport=FakeTransport()
    with pytest.raises(ValueError,match="canonical UUID"): EmpireDbWorkflowRunStore(transport).load("tenant-a","run-1",workflow())
    assert transport.calls==[]

def test_store_rejects_incomplete_history_revision_chain():
    class Broken(FakeTransport):
        def execute(self,operation,params):
            if operation=="read_run_history": return [{"revision":2,"state":"pending","snapshot":{},"recorded_at":"x"}]
            return super().execute(operation,params)
    with pytest.raises(EmpireDbWorkflowRunStoreError,match="revision chain"):
        EmpireDbWorkflowRunStore(Broken()).history(str(uuid.uuid4()),"run-1",workflow())

def test_store_maps_stale_compare_and_swap_conflict():
    tenant=str(uuid.uuid4()); transport=FakeTransport(); store=EmpireDbWorkflowRunStore(transport)
    run=WorkflowRun(workflow(),"run-cas"); store.save(tenant,run)
    with pytest.raises(EmpireDbWorkflowRunStoreConflict):
        store.save(tenant,run,expected_updated_at="2026-01-01T00:00:00+00:00")

class FakeCursor:
    def __init__(self,result=None): self.result=result; self.statements=[]
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def execute(self,sql,params=()): self.statements.append((sql,params))
    def fetchone(self): return (self.result,)
class FakeConnection:
    def __init__(self,result=None): self.cursor_instance=FakeCursor(result)
    def __enter__(self): return self
    def __exit__(self,*args): return False
    def cursor(self): return self.cursor_instance

def test_transport_has_only_bounded_rpc_operations():
    assert set(_OPERATIONS)=={"current_tenant","save_run","load_run","read_run_history"}
    with pytest.raises(EmpireHarnessPersistenceRequestError,match="unsupported"):
        EmpireHarnessEmpireDbTransport("postgresql://tenant").execute("arbitrary_sql",{})

def test_transport_requires_exact_parameter_contract():
    transport=EmpireHarnessEmpireDbTransport("postgresql://tenant")
    with pytest.raises(EmpireHarnessPersistenceRequestError,match="parameters"):
        transport.execute("load_run",{"p_tenant_id":str(uuid.uuid4())})

def test_transport_sets_dedicated_runtime_role():
    result={"created":True,"revision":1,"updated_at":"2026-12-29T00:00:00+00:00"}
    connection=FakeConnection(result); calls=[]
    def connect(dsn,**kwargs): calls.append((dsn,kwargs)); return connection
    transport=EmpireHarnessEmpireDbTransport("postgresql://tenant-bound",connect_factory=connect)
    tenant=str(uuid.uuid4())
    returned=transport.execute("load_run",{"p_tenant_id":tenant,"p_run_id":"run-1"})
    assert returned==result and calls[0][0]=="postgresql://tenant-bound"
    statements=connection.cursor_instance.statements
    assert statements[0][0]=="SET LOCAL statement_timeout='10s'"
    assert statements[3][0]=="SET LOCAL ROLE empire_harness_runtime"
    assert statements[4][0]==_OPERATIONS["load_run"][0]

def test_transport_does_not_fall_back_to_generic_empiredb_dsn(monkeypatch):
    from empire_os.harness import empiredb_transport
    monkeypatch.setattr(empiredb_transport,"load_runtime_env",lambda _path:{"EMPIREDB_DSN":"postgresql://generic"})
    with pytest.raises(EmpireHarnessPersistenceUnavailable,match="dsn_not_configured"):
        EmpireHarnessEmpireDbTransport.from_environment()

def test_held_migration_enforces_session_user_tenant_boundary():
    root=Path(__file__).resolve().parents[1]
    sql=(root/"migrations/empiredb/081_universal_workflow_run_persistence_held.sql").read_text()
    assert "PREPARED ONLY. HELD" in sql
    assert "p_tenant_id IS DISTINCT FROM public.empire_current_tenant_id()" in sql
    assert "ENABLE ROW LEVEL SECURITY" in sql and "FORCE ROW LEVEL SECURITY" in sql
    assert "NOLOGIN" in sql and "NOBYPASSRLS" in sql
    assert "GRANT LOGIN" not in sql and "GRANT empire_harness_runtime TO" not in sql
    assert "GRANT empire_harness_owner TO empiredb_migrator" in sql
    assert "REVOKE ALL" in sql and "append_only" in sql
    assert "FOR ALL TO empire_harness_owner" in sql
    assert "SET LOCAL ROLE empire_harness_owner" in sql
    assert "empire_harness_owner NOLOGIN" in sql
    assert "GRANT SELECT,INSERT,UPDATE ON public.empire_workflow_runs TO empire_harness_runtime" not in sql
    assert "SECURITY DEFINER" in sql
    assert "GRANT SELECT,INSERT,UPDATE ON public.empire_workflow_runs TO empire_harness_runtime" not in sql
