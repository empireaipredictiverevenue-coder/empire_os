"""Real PostgreSQL integration tests for the workflow persistence adapter.

The CI workflow supplies an isolated ephemeral PostgreSQL service. Local runs
skip these tests unless EMPIRE_TEST_DATABASE_URL is explicitly configured.
"""
from __future__ import annotations

import os
import uuid

import pytest

from empire_os.harness import PostgresWorkflowRunStore, WorkflowRun, WorkflowRunPersistenceError


DATABASE_URL = os.environ.get("EMPIRE_TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(
    not DATABASE_URL,
    reason="set EMPIRE_TEST_DATABASE_URL to run PostgreSQL integration tests",
)


@pytest.fixture(scope="module")
def postgres_store():
    psycopg = pytest.importorskip("psycopg")
    connection = psycopg.connect(DATABASE_URL)
    try:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS empire_workflow_runs_test (
                tenant_id TEXT NOT NULL,
                run_id TEXT NOT NULL,
                workflow_id TEXT NOT NULL,
                workflow_version TEXT NOT NULL,
                state TEXT NOT NULL CHECK (
                    state IN ('pending', 'running', 'waiting_approval', 'failed', 'completed')
                ),
                snapshot JSONB NOT NULL,
                created_at TIMESTAMPTZ NOT NULL,
                updated_at TIMESTAMPTZ NOT NULL,
                PRIMARY KEY (tenant_id, run_id)
            )
            """
        )
        connection.commit()
    finally:
        connection.close()
    return PostgresWorkflowRunStore(
        lambda: psycopg.connect(DATABASE_URL),
        table_name="empire_workflow_runs_test",
    )


def sample_workflow(version="1.0.0"):
    return {
        "id": "postgres.integration",
        "version": version,
        "status": "active",
        "owner_agent": "integration-agent",
        "objective": "Verify durable workflow state",
        "risk": "low",
        "inputs": ["payload"],
        "steps": [
            {"id": "inspect", "action": "inspect test data", "side_effect": "read"}
        ],
        "acceptance_criteria": ["State is restored exactly"],
        "failure_policy": {"retry_limit": 0, "escalate_after": 0},
    }



def sample_evidence(source_ref):
    return {
        "source_ref": source_ref,
        "source_type": "test_fixture",
        "retrieved_at": "2026-12-29T00:00:00+00:00",
        "authority": "synthetic test fixture",
        "observation": "Deterministic evidence used only by automated tests.",
        "epistemic_status": "observed",
        "confidence": 1.0,
        "limitations": ["Synthetic fixture; not real-world evidence."],
    }

def tenant_id():
    return "ci-tenant-" + uuid.uuid4().hex


def test_postgres_round_trip_and_state_update(postgres_store):
    workflow = sample_workflow()
    tenant = tenant_id()
    run = WorkflowRun(workflow, "run-" + uuid.uuid4().hex, {"payload": "alpha"})

    postgres_store.save(tenant, run)
    original_updated_at = run.updated_at
    run.start()
    postgres_store.save(tenant, run, expected_updated_at=original_updated_at)
    last_read = run.updated_at
    run.begin_step()
    run.complete_step(
        output={"verified": True},
        evidence=[sample_evidence("integration-test")],
    )
    postgres_store.save(tenant, run, expected_updated_at=last_read)

    restored = postgres_store.load(tenant, run.run_id, workflow)
    assert restored is not None
    assert restored.snapshot() == run.snapshot()
    assert restored.outputs["inspect"] == {"verified": True}


def test_postgres_compare_and_swap_rejects_stale_worker(postgres_store):
    workflow = sample_workflow()
    tenant = tenant_id()
    run_id = "run-" + uuid.uuid4().hex
    initial = WorkflowRun(workflow, run_id, {"payload": "same"})
    postgres_store.save(tenant, initial)

    worker_a = postgres_store.load(tenant, run_id, workflow)
    worker_b = postgres_store.load(tenant, run_id, workflow)
    assert worker_a is not None and worker_b is not None
    last_read = worker_a.updated_at

    worker_a.start()
    postgres_store.save(tenant, worker_a, expected_updated_at=last_read)

    worker_b.start()
    with pytest.raises(WorkflowRunPersistenceError, match="stale workflow update"):
        postgres_store.save(tenant, worker_b, expected_updated_at=last_read)


def test_postgres_tenant_scope_isolates_identical_run_ids(postgres_store):
    workflow = sample_workflow()
    shared_run_id = "shared-" + uuid.uuid4().hex
    tenant_a, tenant_b = tenant_id(), tenant_id()
    run_a = WorkflowRun(workflow, shared_run_id, {"payload": "tenant-a"})
    run_b = WorkflowRun(workflow, shared_run_id, {"payload": "tenant-b"})

    postgres_store.save(tenant_a, run_a)
    postgres_store.save(tenant_b, run_b)

    loaded_a = postgres_store.load(tenant_a, shared_run_id, workflow)
    loaded_b = postgres_store.load(tenant_b, shared_run_id, workflow)
    absent = postgres_store.load(tenant_id(), shared_run_id, workflow)

    assert loaded_a is not None and loaded_a.inputs["payload"] == "tenant-a"
    assert loaded_b is not None and loaded_b.inputs["payload"] == "tenant-b"
    assert absent is None


def test_postgres_restore_rejects_snapshot_run_id_key_mismatch(postgres_store):
    psycopg = pytest.importorskip("psycopg")
    workflow = sample_workflow()
    tenant = tenant_id()
    run = WorkflowRun(workflow, "run-" + uuid.uuid4().hex)
    postgres_store.save(tenant, run)

    connection = psycopg.connect(DATABASE_URL)
    try:
        connection.execute(
            """
            UPDATE empire_workflow_runs_test
            SET snapshot = jsonb_set(snapshot, '{run_id}', '"tampered-run-id"'::jsonb)
            WHERE tenant_id = %s AND run_id = %s
            """,
            (tenant, run.run_id),
        )
        connection.commit()
    finally:
        connection.close()

    with pytest.raises(WorkflowRunPersistenceError, match="run_id does not match"):
        postgres_store.load(tenant, run.run_id, workflow)


def test_postgres_restore_rejects_workflow_version_mismatch(postgres_store):
    workflow = sample_workflow()
    tenant = tenant_id()
    run = WorkflowRun(workflow, "run-" + uuid.uuid4().hex)
    postgres_store.save(tenant, run)

    with pytest.raises(WorkflowRunPersistenceError, match="does not match"):
        postgres_store.load(tenant, run.run_id, sample_workflow(version="2.0.0"))
