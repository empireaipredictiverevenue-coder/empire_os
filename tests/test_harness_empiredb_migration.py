"""Execute held migration 081 in an isolated PostgreSQL database and verify RLS."""
from __future__ import annotations
import os
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
import uuid
import pytest

DATABASE_URL=os.environ.get("EMPIRE_TEST_DATABASE_URL")
pytestmark=pytest.mark.skipif(not DATABASE_URL,reason="PostgreSQL CI service is required")


def test_held_migration_081_executes_and_enforces_session_user_tenant_scope(monkeypatch):
    psycopg=pytest.importorskip("psycopg")
    from psycopg.types.json import Jsonb
    admin=psycopg.connect(DATABASE_URL,autocommit=True)
    parts=urlsplit(DATABASE_URL)
    target_url=urlunsplit((parts.scheme,parts.netloc,"/empiredb",parts.query,parts.fragment))
    tenant_a,tenant_b=str(uuid.uuid4()),str(uuid.uuid4())
    run_id="run-migration-081"
    migration=(Path(__file__).resolve().parents[1]/"migrations/empiredb/081_universal_workflow_run_persistence_held.sql").read_text()
    runtime=None
    tenant_conn=None
    try:
        admin.execute("DROP DATABASE IF EXISTS empiredb WITH (FORCE)")
        admin.execute("CREATE DATABASE empiredb")
        admin.close()
        db=psycopg.connect(target_url,autocommit=True)
        db.execute("CREATE ROLE empiredb_migrator NOLOGIN NOSUPERUSER NOCREATEDB CREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS")
        db.execute("CREATE ROLE empiredb_app NOLOGIN")
        db.execute("CREATE ROLE empiredb_readonly NOLOGIN")
        db.execute("ALTER SCHEMA public OWNER TO empiredb_migrator")
        db.execute("""
          CREATE TABLE public.empire_tenant_role_bindings(
            role_name name PRIMARY KEY, tenant_id uuid NOT NULL, active boolean NOT NULL DEFAULT true
          )
        """)
        db.execute("GRANT USAGE ON SCHEMA public TO empiredb_migrator")
        db.execute("GRANT SELECT ON public.empire_tenant_role_bindings TO empiredb_migrator")
        db.execute("""
          CREATE FUNCTION public.empire_current_tenant_id() RETURNS uuid
          LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,public
          AS $$ SELECT b.tenant_id FROM public.empire_tenant_role_bindings b
                WHERE b.role_name=session_user AND b.active LIMIT 1 $$
        """)
        db.execute("ALTER FUNCTION public.empire_current_tenant_id() OWNER TO empiredb_migrator")
        db.execute("REVOKE ALL ON FUNCTION public.empire_current_tenant_id() FROM PUBLIC")
        db.execute(migration)
        flags=db.execute("""
          SELECT c.relrowsecurity,c.relforcerowsecurity,
                 pg_catalog.pg_get_userbyid(c.relowner)
          FROM pg_catalog.pg_class c
          WHERE c.oid='public.empire_workflow_runs'::regclass
        """).fetchone()
        assert flags==(True,True,"empire_harness_owner")
        event_owner=db.execute("""
          SELECT pg_catalog.pg_get_userbyid(c.relowner)
          FROM pg_catalog.pg_class c
          WHERE c.oid='public.empire_workflow_run_events'::regclass
        """).fetchone()[0]
        assert event_owner=="empire_harness_owner"
        assert db.execute("SELECT has_table_privilege('empire_harness_runtime','public.empire_workflow_runs','SELECT')").fetchone()[0] is False
        assert db.execute("SELECT has_function_privilege('empire_harness_runtime','public.empire_harness_save_workflow_run(uuid,text,text,text,text,jsonb,timestamptz)','EXECUTE')").fetchone()[0] is True
        db.execute("CREATE ROLE harness_tenant_a LOGIN PASSWORD 'fixture-secret' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
        db.execute("CREATE ROLE harness_tenant_b LOGIN PASSWORD 'fixture-secret' NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS")
        db.execute("GRANT empire_harness_runtime TO harness_tenant_a")
        db.execute("GRANT empire_harness_runtime TO harness_tenant_b")
        db.execute("INSERT INTO public.empire_tenant_role_bindings(role_name,tenant_id) VALUES (%s,%s),(%s,%s)",
                   ("harness_tenant_a",tenant_a,"harness_tenant_b",tenant_b))
        db.close()

        runtime=psycopg.connect(target_url,autocommit=True)
        runtime.execute("SET SESSION AUTHORIZATION harness_tenant_a")
        runtime.execute("SET ROLE empire_harness_runtime")
        identity=runtime.execute("SELECT session_user,current_user").fetchone()
        assert identity==("harness_tenant_a","empire_harness_runtime")
        assert runtime.execute("SELECT public.empire_harness_current_tenant_id()").fetchone()[0]==uuid.UUID(tenant_a)
        timestamp="2026-12-29T20:00:00+00:00"
        snapshot={
          "run_id":run_id,"workflow_id":"test.workflow","workflow_version":"1.0.0",
          "inputs":{"question":"fixture"},"state":"pending","step_index":0,
          "step_states":{"inspect":"pending"},"approvals":{},"evidence":{},
          "outputs":{},"failure":None,"created_at":timestamp,"updated_at":timestamp
        }
        saved=runtime.execute(
          "SELECT public.empire_harness_save_workflow_run(%s,%s,%s,%s,%s,%s,%s)",
          (tenant_a,run_id,"test.workflow","1.0.0","pending",Jsonb(snapshot),None)
        ).fetchone()[0]
        assert saved["created"] is True and saved["revision"]==1
        loaded=runtime.execute(
          "SELECT public.empire_harness_load_workflow_run(%s,%s)",(tenant_a,run_id)
        ).fetchone()[0]
        assert loaded["snapshot"]["run_id"]==run_id and loaded["revision"]==1
        history=runtime.execute(
          "SELECT public.empire_harness_read_workflow_run_history(%s,%s)",(tenant_a,run_id)
        ).fetchone()[0]
        assert len(history)==1 and history[0]["revision"]==1
        with pytest.raises(psycopg.Error,match="workflow_tenant_context_mismatch"):
            runtime.execute(
              "SELECT public.empire_harness_load_workflow_run(%s,%s)",(tenant_b,run_id)
            )
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            runtime.execute("SELECT * FROM public.empire_workflow_runs")
        runtime.execute("RESET ROLE")
        runtime.execute("RESET SESSION AUTHORIZATION")
        runtime.close()
        runtime=None

        host_part = parts.netloc.rsplit("@", 1)[-1]
        def tenant_dsn(role_name):
            return urlunsplit((
                parts.scheme,
                f"{role_name}:fixture-secret@{host_part}",
                "/empiredb",
                parts.query,
                parts.fragment,
            ))

        from empire_os.harness.empiredb_store import (
            EmpireDbWorkflowRunStore,
            EmpireDbWorkflowRunStoreError,
            EmpireDbWorkflowRunStoreConflict,
        )
        from empire_os.harness.runtime import WorkflowRun
        from empire_os.solar_market_intelligence_workflow import _load_workflow

        workflow = _load_workflow(
            "market-intelligence",
            repo_root=Path(__file__).resolve().parents[1],
        )
        workflow["status"] = "active"
        store_a_dsn = tenant_dsn("harness_tenant_a")
        monkeypatch.setenv("EMPIRE_HARNESS_DSN", store_a_dsn)
        store_a = EmpireDbWorkflowRunStore.from_environment()
        run = WorkflowRun(
            workflow,
            "run-store-adapter-081",
            {
                "market_question": "fixture",
                "target_segment": "fixture",
                "geography": "GB",
                "time_horizon": "latest",
            },
        )
        run.start()
        assert store_a.current_tenant_id() == tenant_a
        assert store_a.save_for_current_tenant(run) == 1
        previous_updated_at = run.updated_at
        run.begin_step()
        assert store_a.save_for_current_tenant(run, expected_updated_at=previous_updated_at) == 2
        with pytest.raises(EmpireDbWorkflowRunStoreConflict):
            store_a.save_for_current_tenant(run, expected_updated_at=previous_updated_at)
        loaded = store_a.load_for_current_tenant(run.run_id, workflow)
        assert loaded is not None and loaded.state.value == "running"
        history = store_a.history_for_current_tenant(run.run_id, workflow)
        assert len(history) == 2 and [event["revision"] for event in history] == [1, 2]

        # Exercise the real Solar workflow adapter against the tenant-bound
        # EmpireDB store. The WARDEN decision is a test fixture, not a live
        # policy integration or production authorization.
        from empire_os.solar_market_intelligence_workflow import SolarMarketIntelligenceWorkflow

        source_run_id = "solar-source-" + uuid.uuid4().hex
        def solar_source_snapshot(country, *, repo_root):
            return {
                "schema_version": "empire.founder_source_intelligence.v1",
                "mode": "OBSERVE",
                "country_code": country,
                "market_anchor_count": 1,
                "source_plan": {"selected_source": "recc_solar"},
                "latest_proof": {
                    "available": True,
                    "run_id": source_run_id,
                    "run_identity_verified": True,
                    "completed": True,
                    "source": "recc_solar",
                    "started_at": "2026-12-29T20:00:00+00:00",
                    "dry_run": False,
                    "canonical_store": "canonical_data_gateway",
                    "canonical_backend": "empiredb",
                    "candidate_count": 1,
                    "observed_event_count": 1,
                    "created_count": 1,
                    "matched_count": 0,
                    "candidates": [{"event": "prospect_acquired", "decision": "created"}],
                    "run_result": {
                        "candidates": 1, "accepted": 1, "errors": 0,
                        "sources_ok": 1, "sources_err": 0,
                    },
                },
                "source_provenance": [
                    {"source_ref": "internal://source-plan", "source_type": "source_registry", "authority": "EmpireOS"},
                    {"source_ref": "internal://market-registry", "source_type": "market_registry", "authority": "EmpireOS"},
                    {"source_ref": "internal://crawler-log", "source_type": "crawler_log", "authority": "EmpireOS"},
                ],
                "truth": {
                    "verified_source_proof": True,
                    "canonical_write_observed": True,
                    "canonical_match_observed": False,
                    "commercial_outcome_observed": False,
                    "recognized_revenue_observed": False,
                },
                "execution_authority": "none",
                "actual_revenue": False,
                "outbound_sent": False,
                "payment_mutation": False,
            }

        def test_warden_decision(**kwargs):
            return {
                "allowed": True,
                "tenant_id": kwargs["tenant_id"],
                "purpose": kwargs["purpose"],
                "authority": "WARDEN",
                "policy_ref": "test://warden/solar-market-intelligence",
                "decision_id": "test-decision-" + uuid.uuid4().hex,
            }

        solar = SolarMarketIntelligenceWorkflow(
            repo_root=Path(__file__).resolve().parents[1],
            workflow_loader=lambda _workflow_id: workflow,
            source_snapshot=solar_source_snapshot,
            store_factory=lambda: store_a,
            policy_authorizer=test_warden_decision,
        )
        solar_result = solar.run(
            country="GB", run_id="solar-e2e-" + uuid.uuid4().hex
        )
        solar_run_id = solar_result["run"]["run_id"]
        assert solar_result["run"]["state"] == "completed"
        assert solar_result["summary"]["validation_passed"] is True
        assert solar_result["summary"]["run_identity_verified"] is True
        assert solar_result["summary"]["canonical_write_observed"] is True
        assert solar_result["recognized_revenue"] is False
        assert solar_result["outbound_sent"] is False
        assert solar_result["payment_mutation"] is False
        solar_restored = store_a.load_for_current_tenant(solar_run_id, workflow)
        assert solar_restored is not None and solar_restored.state.value == "completed"
        solar_history = store_a.history_for_current_tenant(solar_run_id, workflow)
        assert len(solar_history) == 11
        assert solar_history[-1]["state"] == "completed"

        store_b_dsn = tenant_dsn("harness_tenant_b")
        monkeypatch.setenv("EMPIRE_HARNESS_DSN", store_b_dsn)
        store_b = EmpireDbWorkflowRunStore.from_environment()
        assert store_b.current_tenant_id() == tenant_b
        assert store_b.load_for_current_tenant(run.run_id, workflow) is None
        spoofed = WorkflowRun(workflow, "run-tenant-spoof", {"market_question": "fixture"})
        spoofed.start()
        with pytest.raises(EmpireDbWorkflowRunStoreError):
            store_b.save(tenant_a, spoofed)

        tenant_conn = psycopg.connect(store_a_dsn, autocommit=True)
        tenant_conn.execute("SET ROLE empire_harness_runtime")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            tenant_conn.execute("SELECT * FROM public.empire_workflow_runs")
        tenant_conn.close()
        tenant_conn=None
    finally:
        if tenant_conn is not None:
            try:
                tenant_conn.close()
            except Exception:
                pass
        if runtime is not None:
            try:
                runtime.execute("RESET ROLE")
                runtime.execute("RESET SESSION AUTHORIZATION")
                runtime.close()
            except Exception:
                pass
        try:
            cleanup=psycopg.connect(DATABASE_URL,autocommit=True)
            cleanup.execute("DROP DATABASE IF EXISTS empiredb WITH (FORCE)")
            try:
                cleanup.execute("REVOKE empire_harness_owner FROM empiredb_migrator CASCADE")
            except Exception:
                pass
            for role in ("harness_tenant_a","harness_tenant_b","empire_harness_runtime","empire_harness_owner","empiredb_app","empiredb_readonly","empiredb_migrator"):
                try:
                    cleanup.execute(f"DROP ROLE IF EXISTS {role}")
                except Exception:
                    pass
            cleanup.close()
        except Exception:
            pass
