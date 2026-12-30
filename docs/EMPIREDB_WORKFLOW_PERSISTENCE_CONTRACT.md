# EmpireDB Workflow Run Persistence Contract

**Status:** Adapter implemented; database schema is a proposed integration contract.
**Engineering owner:** ATHENA. **Canonical data owner:** EmpireDB.
**No schema migration or production database change is performed by this PR.**

## Boundary

EmpireOS owns workflow state transitions and the `PostgresWorkflowRunStore`
adapter. EmpireDB owns PostgreSQL connectivity, credentials, schema migrations,
tenant identity, database roles, backup/recovery and row-level security. The
adapter accepts an injected DB-API connection factory and never creates a
connection pool, reads environment credentials, or provisions tables.

The existing legacy `empire_os/tenants.py` store is SQLite-backed and is not
used as the workflow persistence backend. Do not create a parallel database.

## Record contract

The adapter currently targets a provisioned PostgreSQL table named
`empire_workflow_runs` (configurable with a validated SQL identifier). The
proposed minimum shape is:

```sql
CREATE TABLE empire_workflow_runs (
    tenant_id        TEXT        NOT NULL,
    run_id           TEXT        NOT NULL,
    workflow_id      TEXT        NOT NULL,
    workflow_version TEXT        NOT NULL,
    state            TEXT        NOT NULL CHECK (
        state IN ('pending', 'running', 'waiting_approval', 'failed', 'completed')
    ),
    snapshot         JSONB       NOT NULL,
    created_at       TIMESTAMPTZ NOT NULL,
    updated_at       TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, run_id)
);

CREATE INDEX empire_workflow_runs_tenant_state_updated_idx
    ON empire_workflow_runs (tenant_id, state, updated_at DESC);
```

This is a schema proposal for the EmpireDB owner to reconcile with the
canonical tenant table, namespace, migration conventions, retention policy
and RLS policy before any migration is approved or applied. The adapter does
not execute this DDL.

## Evidence snapshot semantics

Workflow snapshots retain evidence references and structured observations rather than treating arbitrary blobs as proof. Each completed-step evidence item must carry a stable `source_ref`, `source_type`, retrieval timestamp, authority, observation, epistemic status, confidence in the inclusive 0–1 range and explicit limitations. The runtime stamps run/workflow/version/step/declared-owner provenance and validates that provenance on restore. Required evidence must exist for each completed step; evidence cannot be attached to incomplete or future steps.

These fields establish lineage and record integrity only. They do not grant source access or prove consent, lawful basis, source authenticity or current permission. Before any evidence source is retrieved or used, the canonical data-access gateway must enforce authenticated tenant scope, purpose limitation, consent/authority, retention and revocation. The current adapter and state machine do not implement that policy service. Do not activate workflows requiring protected or personal data until EmpireDB supplies and verifies the authorization contract and RLS integration.

## Isolation and consistency

- Every read and write is scoped by both `tenant_id` and `run_id`.
- Tenant identity must come from authenticated server-side tenant context;
  never accept it from workflow inputs or an agent-produced payload.
- The composite primary key prevents cross-tenant run-ID collisions.
- Upserts are rejected when an existing tenant/run key is bound to a
  different workflow ID or version.
- Workflow snapshots are restored only against the exact supplied workflow
  ID and version. Incompatible snapshots fail closed.
- The EmpireDB connection role and RLS policy remain the authoritative
  security boundary; application predicates are not a substitute for RLS.
- The adapter commits one snapshot atomically and rolls back on write failure.
- Updates use compare-and-swap on the last-read `updated_at` timestamp. Initial inserts omit the expected timestamp; an existing row then fails closed. Stale workers cannot silently overwrite a newer snapshot.

## Adapter API

`PostgresWorkflowRunStore(connection_factory, table_name=...)`

- `save(tenant_id, run, expected_updated_at=None)`: atomically insert a new run, or update an existing run only when the caller supplies the exact `updated_at` value it last read.
- `load(tenant_id, run_id, workflow)`: return a validated `WorkflowRun`
  or `None` when no row exists.

The connection factory must return a PostgreSQL DB-API connection compatible
with parameterized `%s` placeholders and PostgreSQL JSONB casts. EmpireDB
should inject its approved connection factory after its client contract is
confirmed.

## Activation gates

1. Confirm the canonical EmpireDB Python connection/client contract and target
   schema with the EmpireDB owner.
2. Reconcile the proposed table with the canonical tenant identity and RLS
   design; add the schema through the EmpireDB migration process.
3. Run integration tests against an isolated PostgreSQL test database using
   the same driver and role policies as the intended runtime.
4. Verify tenant isolation, rollback, version conflicts, restart recovery,
   backup/restore and retention behaviour.
5. Obtain the required owner/founder approval before applying any production
   migration or connecting live workflows.

Until these gates pass, the adapter is code-complete as an injectable
PostgreSQL persistence component but is not an active EmpireDB integration.
