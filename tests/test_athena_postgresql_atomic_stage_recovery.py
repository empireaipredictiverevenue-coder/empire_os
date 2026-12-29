"""Live PostgreSQL 18 integration tests for ATHENA atomic stage recovery.

These tests run only against an isolated PostgreSQL 18 test database named
``empiredb`` and are skipped unless ``ATHENA_TEST_POSTGRES_ADMIN_DSN`` points
at that scratch database. The fixture applies HELD migration 080 inside the
scratch database only; it never connects to production. The admin DSN must
target a loopback address; the fixture refuses any other host.

Provision a disposable cluster with
``scripts/verify_athena_atomic_stage_recovery_postgres_18.py``.
"""
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import threading
import time
from uuid import uuid4

import pytest

psycopg = pytest.importorskip("psycopg")
from psycopg import sql as pgsql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from psycopg.types.json import Jsonb

from empire_os.athena_empiredb_transport import (
    AthenaEmpireDbTransport,
    AthenaPersistenceRequestError,
)
from empire_os.cognitive_run_store import (
    CognitiveRunNotFound,
    CognitiveRunRecoveryRequired,
    CognitiveRunRetired,
    CognitiveRunStorageError,
    FileCognitiveRunStore,
    StageLeaseConflict,
    _digest,
)
from empire_os.cognitive_stage_leases import recover_expired_stage_leases
from empire_os.empire_cognitive_run_store import EmpireDbCognitiveRunStore
from test_athena_canonical_persistence import InMemoryEmpireDbTransport
from test_athena_persistent_lifecycle import EVAL
from test_athena_stage_recovery_integration import (
    MutableClock,
    _provisional_record,
)

ADMIN_DSN = os.environ.get("ATHENA_TEST_POSTGRES_ADMIN_DSN", "").strip()
MIGRATION = (
    Path(__file__).resolve().parents[1]
    / "migrations"
    / "empiredb"
    / "080_athena_cognitive_run_persistence_held.sql"
)
RUNTIME_ROLE = "athena_pg_test_runtime"
RUNTIME_PASSWORD = "athena_pg_test_runtime_pw"  # test-only scratch role
LATER = "2026-12-28T12:20:00Z"
RPC_NAMES = (
    "athena_append_cognitive_checkpoint",
    "athena_append_cognitive_stage_lease_event",
    "athena_list_cognitive_runs",
    "athena_read_cognitive_checkpoints",
    "athena_read_cognitive_stage_lease_events",
    "athena_recover_expired_cognitive_stage_lease",
)
RPC_SIGNATURES = (
    "athena_append_cognitive_checkpoint(p_tenant_id text, p_cognitive_run_id text, "
    "p_expected_version integer, p_checkpoint jsonb)",
    "athena_append_cognitive_stage_lease_event(p_tenant_id text, "
    "p_cognitive_run_id text, p_lease_id text, p_expected_version integer, "
    "p_event jsonb)",
    "athena_list_cognitive_runs(p_tenant_id text, p_limit integer)",
    "athena_read_cognitive_checkpoints(p_tenant_id text, p_cognitive_run_id text)",
    "athena_read_cognitive_stage_lease_events(p_tenant_id text, "
    "p_cognitive_run_id text)",
    "athena_recover_expired_cognitive_stage_lease(p_tenant_id text, "
    "p_cognitive_run_id text, p_lease_id text, p_recovery_owner text, "
    "p_expected_lease_version integer, p_expected_checkpoint_version integer, "
    "p_expected_lease_epoch integer, p_expected_engine_run_revision integer, "
    "p_recorded_at timestamp with time zone, p_event jsonb, p_checkpoint jsonb)",
)

pytestmark = pytest.mark.skipif(
    not ADMIN_DSN,
    reason=(
        "ATHENA_TEST_POSTGRES_ADMIN_DSN is not set; live PostgreSQL 18 "
        "validation needs an isolated test database (migration 080 is HELD)"
    ),
)


@pytest.fixture(scope="session")
def pg_env():
    assert ADMIN_DSN, "ATHENA_TEST_POSTGRES_ADMIN_DSN not set"
    assert MIGRATION.is_file(), "migration 080 file is missing"
    admin_host = str(
        conninfo_to_dict(ADMIN_DSN).get("host") or ""
    ).strip().lower()
    assert admin_host in {"127.0.0.1", "::1", "localhost"}, (
        "ATHENA_TEST_POSTGRES_ADMIN_DSN must target loopback only; "
        f"got host {admin_host!r}"
    )
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        version, version_num, dbname = conn.execute(
            "SELECT version(), current_setting('server_version_num')::integer, "
            "current_database()"
        ).fetchone()
        assert 180000 <= version_num < 190000, f"PostgreSQL 18 required: {version}"
        assert "PostgreSQL 18." in version, version
        assert dbname == "empiredb", f"migration 080 requires empiredb, got {dbname}"
        admin_user = conn.execute("SELECT current_user").fetchone()[0]
        for role, attributes in (
            ("empiredb_migrator", "NOLOGIN CREATEROLE"),
            ("empiredb_app", "NOLOGIN"),
        ):
            exists = conn.execute(
                "SELECT 1 FROM pg_roles WHERE rolname=%s", (role,)
            ).fetchone()
            if not exists:
                conn.execute(f"CREATE ROLE {role} {attributes}")
        conn.execute(
            pgsql.SQL("GRANT empiredb_migrator TO {}").format(
                pgsql.Identifier(admin_user)
            )
        )
        conn.execute("GRANT USAGE, CREATE ON SCHEMA public TO empiredb_migrator")
        if (
            conn.execute(
                "SELECT to_regclass('public.athena_cognitive_runs')"
            ).fetchone()[0]
            is None
        ):
            conn.execute(MIGRATION.read_text(encoding="utf-8"))
        runtime_exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname=%s", (RUNTIME_ROLE,)
        ).fetchone()
        if not runtime_exists:
            conn.execute(
                f"CREATE ROLE {RUNTIME_ROLE} LOGIN NOSUPERUSER NOBYPASSRLS"
            )
        conn.execute(
            f"ALTER ROLE {RUNTIME_ROLE} WITH LOGIN NOSUPERUSER NOBYPASSRLS "
            f"PASSWORD '{RUNTIME_PASSWORD}'"
        )
        conn.execute(f"GRANT empire_athena_runtime TO {RUNTIME_ROLE}")
    runtime_dsn = make_conninfo(
        ADMIN_DSN, user=RUNTIME_ROLE, password=RUNTIME_PASSWORD
    )
    return {
        "version": version,
        "version_num": version_num,
        "runtime_dsn": runtime_dsn,
    }


@pytest.fixture
def pg_admin(pg_env):
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        yield conn


def _tenant():
    return "pg-tenant-" + uuid4().hex[:12]


def _live_store(dsn, clock):
    transport = AthenaEmpireDbTransport(dsn, connect_timeout_seconds=15)
    return transport, EmpireDbCognitiveRunStore(transport, clock=clock)


def _seed_run(store, tenant, *, key, stages=("planning",)):
    record = _provisional_record(stages=stages)
    run_id = store.make_run_id(tenant, "lease-test", key)
    store.append_checkpoint(
        run_id,
        tenant,
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key=key,
        recorded_at=EVAL,
    )
    return run_id


def _active_expired_lease(store, tenant, *, key, stage="planning"):
    run_id = _seed_run(store, tenant, key=key, stages=(stage,))
    lease = store.begin_stage(
        run_id,
        tenant,
        stage=stage,
        worker_id="worker-a",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    return run_id, lease


def _recover_args(lease, **overrides):
    args = {
        "recovery_owner": "recovery-worker",
        "expected_lease_version": lease["lease_version"],
        "expected_checkpoint_version": 1,
        "expected_lease_epoch": 1,
        "expected_engine_run_revision": 1,
    }
    args.update(overrides)
    return args


def _db_state(admin, tenant, run_id):
    checkpoints = admin.execute(
        "SELECT checkpoint_version, checkpoint_digest, "
        "previous_checkpoint_digest, lifecycle_state "
        "FROM public.athena_cognitive_run_checkpoints "
        "WHERE tenant_id=%s AND cognitive_run_id=%s "
        "ORDER BY checkpoint_version",
        (tenant, run_id),
    ).fetchall()
    events = admin.execute(
        "SELECT lease_id, lease_version, event_digest, previous_event_digest, "
        "event->>'status', event->>'recovery_owner', event->>'reason', "
        "event->>'execution_authority' "
        "FROM public.athena_cognitive_stage_lease_events "
        "WHERE tenant_id=%s AND cognitive_run_id=%s "
        "ORDER BY lease_id, lease_version",
        (tenant, run_id),
    ).fetchall()
    run_row = admin.execute(
        "SELECT latest_checkpoint_version, lifecycle_state, checkpoint_digest, "
        "task_id FROM public.athena_cognitive_runs "
        "WHERE tenant_id=%s AND cognitive_run_id=%s",
        (tenant, run_id),
    ).fetchone()
    return {"run": run_row, "checkpoints": checkpoints, "events": events}


def test_pg01_schema_migration_integrity_and_duplicate_migration_rejection(
    pg_env, pg_admin
):
    assert 180000 <= pg_env["version_num"] < 190000
    assert "PostgreSQL 18." in pg_env["version"]
    roles = pg_admin.execute(
        "SELECT rolname, rolsuper, rolbypassrls, rolcanlogin FROM pg_roles "
        "WHERE rolname IN "
        "('empire_athena_runtime', 'empiredb_migrator', 'empiredb_app') "
        "ORDER BY rolname"
    ).fetchall()
    assert roles == [
        ("empire_athena_runtime", False, False, False),
        ("empiredb_app", False, False, False),
        ("empiredb_migrator", False, False, False),
    ]
    tables = pg_admin.execute(
        "SELECT c.relname, c.relrowsecurity FROM pg_class c "
        "JOIN pg_namespace n ON n.oid=c.relnamespace "
        "WHERE n.nspname='public' AND c.relname IN "
        "('athena_cognitive_runs', 'athena_cognitive_run_checkpoints', "
        "'athena_cognitive_stage_lease_events') ORDER BY c.relname"
    ).fetchall()
    assert tables == [
        ("athena_cognitive_run_checkpoints", True),
        ("athena_cognitive_runs", True),
        ("athena_cognitive_stage_lease_events", True),
    ]
    policies = pg_admin.execute(
        "SELECT tablename, policyname, roles::text FROM pg_policies "
        "WHERE schemaname='public' AND tablename IN "
        "('athena_cognitive_runs', 'athena_cognitive_run_checkpoints', "
        "'athena_cognitive_stage_lease_events') ORDER BY policyname"
    ).fetchall()
    assert [row[1] for row in policies] == [
        "athena_cognitive_checkpoints_runtime",
        "athena_cognitive_runs_runtime",
        "athena_cognitive_stage_leases_runtime",
    ]
    assert all("empire_athena_runtime" in row[2] for row in policies)
    triggers = pg_admin.execute(
        "SELECT tgname FROM pg_trigger WHERE NOT tgisinternal "
        "AND tgname LIKE 'guard_athena_cognitive_%' ORDER BY tgname"
    ).fetchall()
    assert [row[0] for row in triggers] == [
        "guard_athena_cognitive_checkpoints_append_only",
        "guard_athena_cognitive_stage_leases_append_only",
    ]
    signatures = pg_admin.execute(
        "SELECT p.proname || '(' || pg_get_function_identity_arguments(p.oid) "
        "|| ')' FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='public' AND p.proname = ANY(%s) ORDER BY 1",
        (list(RPC_NAMES),),
    ).fetchall()
    assert [row[0] for row in signatures] == list(RPC_SIGNATURES)
    recovery_def = pg_admin.execute(
        "SELECT p.prosecdef, p.provolatile FROM pg_proc p "
        "JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='public' "
        "AND p.proname='athena_recover_expired_cognitive_stage_lease'"
    ).fetchall()
    assert recovery_def == [(False, "v")]
    # Re-applying HELD migration 080 must fail and leave no partial duplicate.
    migration_sql = MIGRATION.read_text(encoding="utf-8")
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        with pytest.raises(psycopg.errors.DuplicateTable):
            conn.execute(migration_sql)
        try:
            conn.execute("ROLLBACK")
        except psycopg.Error:
            pass
        assert (
            conn.execute(
                "SELECT to_regclass('public.athena_cognitive_runs')"
            ).fetchone()[0]
            == "athena_cognitive_runs"
        )
        assert (
            conn.execute(
                "SELECT count(*) FROM pg_proc p "
                "JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname='public' "
                "AND p.proname='athena_recover_expired_cognitive_stage_lease'"
            ).fetchone()[0]
            == 1
        )


def test_pg02_grants_permissions_append_only_and_tenant_isolation(
    pg_env, pg_admin
):
    tenant_a, tenant_b = _tenant(), _tenant()
    clock = MutableClock()
    transport, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant_a, key="grants")
    role_check = pg_admin.execute(
        "SELECT rolsuper, rolbypassrls, rolcanlogin, rolinherit "
        "FROM pg_roles WHERE rolname='empire_athena_runtime'"
    ).fetchone()
    assert role_check == (False, False, False, False)
    table_checks = [
        ("empire_athena_runtime", "public.athena_cognitive_runs", "SELECT", True),
        ("empire_athena_runtime", "public.athena_cognitive_runs", "INSERT", True),
        ("empire_athena_runtime", "public.athena_cognitive_runs", "UPDATE", True),
        ("empire_athena_runtime", "public.athena_cognitive_runs", "DELETE", False),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_run_checkpoints",
            "SELECT",
            True,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_run_checkpoints",
            "INSERT",
            True,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_run_checkpoints",
            "UPDATE",
            False,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_run_checkpoints",
            "DELETE",
            False,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_stage_lease_events",
            "SELECT",
            True,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_stage_lease_events",
            "INSERT",
            True,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_stage_lease_events",
            "UPDATE",
            False,
        ),
        (
            "empire_athena_runtime",
            "public.athena_cognitive_stage_lease_events",
            "DELETE",
            False,
        ),
        ("empiredb_app", "public.athena_cognitive_runs", "SELECT", False),
        (
            "empiredb_app",
            "public.athena_cognitive_run_checkpoints",
            "SELECT",
            False,
        ),
        (
            "empiredb_app",
            "public.athena_cognitive_stage_lease_events",
            "SELECT",
            False,
        ),
    ]
    for role, table, privilege, expected in table_checks:
        actual = pg_admin.execute(
            "SELECT has_table_privilege(%s, %s, %s)",
            (role, table, privilege),
        ).fetchone()[0]
        assert actual is expected, (role, table, privilege, actual)
    function_rows = pg_admin.execute(
        "SELECT p.proname, "
        "has_function_privilege('empire_athena_runtime', p.oid, 'EXECUTE'), "
        "has_function_privilege('empiredb_app', p.oid, 'EXECUTE') "
        "FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace "
        "WHERE n.nspname='public' AND p.proname = ANY(%s) ORDER BY 1",
        (list(RPC_NAMES),),
    ).fetchall()
    assert function_rows == [(name, True, False) for name in sorted(RPC_NAMES)]
    guard_privileges = pg_admin.execute(
        "SELECT has_function_privilege('empire_athena_runtime', "
        "'public.guard_athena_cognitive_append_only()', 'EXECUTE'), "
        "has_function_privilege('empiredb_app', "
        "'public.guard_athena_cognitive_append_only()', 'EXECUTE')"
    ).fetchone()
    assert guard_privileges == (False, False)
    # empiredb_app is denied table and RPC access at the database level.
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute("SET ROLE empiredb_app")
        try:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT count(*) FROM public.athena_cognitive_runs")
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "SELECT public.athena_read_cognitive_checkpoints(%s, %s)",
                    ("tenant-x", "athena-crun:" + "0" * 32),
                )
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "SELECT public.athena_recover_expired_cognitive_stage_lease("
                    "%s,%s,%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s::jsonb)",
                    (
                        "tenant-x",
                        "athena-crun:" + "0" * 32,
                        "athena-lease:" + "0" * 32,
                        "owner",
                        1,
                        1,
                        1,
                        1,
                        EVAL,
                        "{}",
                        "{}",
                    ),
                )
        finally:
            conn.execute("RESET ROLE")
    # Runtime role cannot update/delete; table owner is blocked by triggers.
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute("SET ROLE empire_athena_runtime")
        try:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "DELETE FROM public.athena_cognitive_stage_lease_events "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute(
                    "UPDATE public.athena_cognitive_run_checkpoints "
                    "SET lifecycle_state='ACTIVE' "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
        finally:
            conn.execute("RESET ROLE")
    with psycopg.connect(ADMIN_DSN, autocommit=True) as conn:
        conn.execute("SET ROLE empiredb_migrator")
        try:
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                conn.execute(
                    "UPDATE public.athena_cognitive_run_checkpoints "
                    "SET lifecycle_state='ACTIVE' "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                conn.execute(
                    "DELETE FROM public.athena_cognitive_run_checkpoints "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                conn.execute(
                    "UPDATE public.athena_cognitive_stage_lease_events "
                    "SET event='{}'::jsonb "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
            with pytest.raises(psycopg.errors.RaiseException, match="append-only"):
                conn.execute(
                    "DELETE FROM public.athena_cognitive_stage_lease_events "
                    "WHERE tenant_id=%s AND cognitive_run_id=%s",
                    (tenant_a, run_id),
                )
        finally:
            conn.execute("RESET ROLE")
    # Tenant isolation: tenant B cannot read or recover tenant A data.
    assert [
        row["cognitive_run_id"] for row in store.list_runs(tenant_b)["runs"]
    ] == []
    with pytest.raises(CognitiveRunNotFound):
        store.load_latest(run_id, tenant_b)
    with pytest.raises(CognitiveRunNotFound):
        store.recover_expired_stage(
            run_id,
            tenant_b,
            lease["lease_id"],
            recorded_at=EVAL,
            **_recover_args(lease),
        )
    assert transport.execute(
        "read_checkpoints",
        {"p_tenant_id": tenant_b, "p_cognitive_run_id": run_id},
    ) == []
    assert transport.execute(
        "read_stage_lease_events",
        {"p_tenant_id": tenant_b, "p_cognitive_run_id": run_id},
    ) == []
    assert transport.execute(
        "list_runs", {"p_tenant_id": tenant_b, "p_limit": 200}
    ) == []
    assert [
        row["cognitive_run_id"] for row in store.list_runs(tenant_a)["runs"]
    ] == [run_id]


def test_pg03_single_transaction_recovery_records_evidence_and_replays_idempotently(
    pg_env, pg_admin
):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="single-txn")
    clock.advance(31)
    result = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert result["schema_version"] == "athena.cognitive_stage_lease_recovery_result.v1"
    assert result["storage_atomicity"] == "single_database_transaction"
    assert result["database_transaction"] is True
    assert result["single_transaction"] is True
    assert result["atomic_transaction"] is True
    assert result["created"] is True
    assert result["idempotent_replay"] is False
    assert result["lease_created"] is True
    assert result["checkpoint_created"] is True
    assert result["healed_partial_recovery"] is False
    assert result["reconciliation_performed"] is False
    assert result["stage_replay_performed"] is False
    assert result["execution_authority"] == "none"
    assert result["lease"]["status"] == "RECOVERY_REQUIRED"
    assert result["lease"]["lease_version"] == 2
    assert result["checkpoint"]["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert result["checkpoint"]["checkpoint_version"] == 2
    assert result["run_lifecycle_state"] == "RECOVERY_REQUIRED"
    assert result["run_checkpoint_version"] == 2
    evidence = f"stage_lease:{lease['lease_id']}:v2"
    assert result["recovery_evidence_ref"] == evidence
    assert result["recovery_owner"] == "recovery-worker"
    assert result["requested_recovery_owner"] == "recovery-worker"
    state = _db_state(pg_admin, tenant, run_id)
    assert state["events"] == [
        (
            lease["lease_id"],
            1,
            lease["event_digest"],
            None,
            "ACTIVE",
            None,
            None,
            "none",
        ),
        (
            lease["lease_id"],
            2,
            result["lease"]["event_digest"],
            lease["event_digest"],
            "RECOVERY_REQUIRED",
            "recovery-worker",
            "stage_lease_expired",
            "none",
        ),
    ]
    assert len(state["checkpoints"]) == 2
    assert state["checkpoints"][0][0] == 1
    assert state["checkpoints"][1][0] == 2
    assert state["checkpoints"][1][1] == result["checkpoint"]["checkpoint_digest"]
    assert state["checkpoints"][1][2] == state["checkpoints"][0][1]
    assert state["checkpoints"][1][3] == "RECOVERY_REQUIRED"
    assert state["run"] == (
        2,
        "RECOVERY_REQUIRED",
        result["checkpoint"]["checkpoint_digest"],
        "lease-test",
    )
    recovered_row = pg_admin.execute(
        "SELECT checkpoint->'recovery_state'->>'state', "
        "checkpoint->'recovery_state'->>'interrupted_stage', "
        "checkpoint->'recovery_state'->>'recovery_evidence_ref', "
        "checkpoint->'lifecycle_history'->-1->>'event' "
        "FROM public.athena_cognitive_run_checkpoints "
        "WHERE tenant_id=%s AND cognitive_run_id=%s AND checkpoint_version=2",
        (tenant, run_id),
    ).fetchone()
    assert recovered_row == (
        "RECONCILIATION_REQUIRED",
        "planning",
        evidence,
        "STAGE_INTERRUPTED",
    )
    clock.advance(5)
    replay = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recovery_owner="other-owner",
        recorded_at=clock(),
        expected_lease_version=lease["lease_version"],
        expected_checkpoint_version=1,
        expected_lease_epoch=1,
        expected_engine_run_revision=1,
    )
    assert replay["created"] is False
    assert replay["idempotent_replay"] is True
    assert replay["lease_created"] is False
    assert replay["checkpoint_created"] is False
    assert replay["healed_partial_recovery"] is False
    assert replay["storage_atomicity"] == "single_database_transaction"
    assert replay["lease"]["lease_version"] == 2
    assert replay["checkpoint"]["checkpoint_version"] == 2
    assert replay["recovery_evidence_ref"] == evidence
    assert replay["recovery_owner"] == "recovery-worker"
    assert replay["requested_recovery_owner"] == "other-owner"
    assert _db_state(pg_admin, tenant, run_id) == state
    summary = recover_expired_stage_leases(
        store,
        tenant,
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["reconciliation_performed"] is False
    assert summary["stage_replay_performed"] is False
    assert summary["automatic_supervision"] is False
    assert _db_state(pg_admin, tenant, run_id) == state


def test_pg04_concurrent_recovery_requests_serialize_and_stay_idempotent(
    pg_env, pg_admin
):
    tenant = _tenant()
    clock = MutableClock()
    _, seed_store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(seed_store, tenant, key="concurrent")
    clock.advance(31)
    recorded_at = clock()
    barrier = threading.Barrier(4)

    def worker():
        _, store = _live_store(
            pg_env["runtime_dsn"], MutableClock(recorded_at)
        )
        barrier.wait(timeout=10)
        return store.recover_expired_stage(
            run_id,
            tenant,
            lease["lease_id"],
            recorded_at=recorded_at,
            **_recover_args(lease),
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = [pool.submit(worker) for _ in range(4)]
        results = [future.result(timeout=30) for future in futures]
    created = [row for row in results if row["created"] is True]
    replays = [row for row in results if row["idempotent_replay"] is True]
    assert len(created) == 1
    assert len(replays) == 3
    assert created[0]["lease_created"] is True
    assert created[0]["checkpoint_created"] is True
    for replay in replays:
        assert replay["lease_created"] is False
        assert replay["checkpoint_created"] is False
        assert replay["lease"]["lease_version"] == 2
        assert replay["checkpoint"]["checkpoint_version"] == 2
        assert replay["recovery_evidence_ref"] == created[0]["recovery_evidence_ref"]
    assert all(
        row["storage_atomicity"] == "single_database_transaction"
        for row in results
    )
    state = _db_state(pg_admin, tenant, run_id)
    assert len(state["events"]) == 2
    assert [row[1] for row in state["events"]] == [1, 2]
    assert [row[4] for row in state["events"]] == ["ACTIVE", "RECOVERY_REQUIRED"]
    assert len(state["checkpoints"]) == 2
    assert [row[0] for row in state["checkpoints"]] == [1, 2]
    assert state["run"][:2] == (2, "RECOVERY_REQUIRED")


def test_pg05_row_lock_blocks_recovery_until_holder_releases(pg_env, pg_admin):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="row-lock")
    clock.advance(31)
    holder = psycopg.connect(ADMIN_DSN, autocommit=False)
    try:
        with holder.cursor() as cursor:
            cursor.execute(
                "SELECT 1 FROM public.athena_cognitive_runs "
                "WHERE tenant_id=%s AND cognitive_run_id=%s FOR UPDATE",
                (tenant, run_id),
            )
            assert cursor.fetchone() == (1,)
        with ThreadPoolExecutor(max_workers=1) as pool:
            future = pool.submit(
                store.recover_expired_stage,
                run_id,
                tenant,
                lease["lease_id"],
                recorded_at=clock(),
                **_recover_args(lease),
            )
            time.sleep(1.5)
            assert not future.done(), "recovery did not wait for the run row lock"
            holder.rollback()
            result = future.result(timeout=15)
    finally:
        holder.close()
    assert result["created"] is True
    assert result["lease_created"] is True
    assert result["checkpoint_created"] is True
    state = _db_state(pg_admin, tenant, run_id)
    assert len(state["events"]) == 2
    assert len(state["checkpoints"]) == 2
    assert state["run"][:2] == (2, "RECOVERY_REQUIRED")


def test_pg06_failure_inside_transaction_rolls_back_all_writes(pg_env, pg_admin):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="rollback")
    clock.advance(31)
    state_before = _db_state(pg_admin, tenant, run_id)
    pg_admin.execute(
        "CREATE OR REPLACE FUNCTION public.athena_test_fail_checkpoint() "
        "RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN "
        "RAISE EXCEPTION 'injected_checkpoint_failure'; END $$"
    )
    pg_admin.execute(
        "DROP TRIGGER IF EXISTS athena_test_fail_checkpoint "
        "ON public.athena_cognitive_run_checkpoints"
    )
    pg_admin.execute(
        "CREATE TRIGGER athena_test_fail_checkpoint BEFORE INSERT "
        "ON public.athena_cognitive_run_checkpoints FOR EACH ROW "
        "EXECUTE FUNCTION public.athena_test_fail_checkpoint()"
    )
    try:
        with pytest.raises(CognitiveRunStorageError):
            store.recover_expired_stage(
                run_id,
                tenant,
                lease["lease_id"],
                recorded_at=clock(),
                **_recover_args(lease),
            )
        # The lease event insert rolled back together with the failed checkpoint.
        assert _db_state(pg_admin, tenant, run_id) == state_before
    finally:
        pg_admin.execute(
            "DROP TRIGGER IF EXISTS athena_test_fail_checkpoint "
            "ON public.athena_cognitive_run_checkpoints"
        )
        pg_admin.execute(
            "DROP FUNCTION IF EXISTS public.athena_test_fail_checkpoint()"
        )
    retry = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert retry["created"] is True
    assert retry["lease_created"] is True
    assert retry["checkpoint_created"] is True
    assert retry["healed_partial_recovery"] is False
    state = _db_state(pg_admin, tenant, run_id)
    assert len(state["events"]) == 2
    assert len(state["checkpoints"]) == 2
    assert state["run"][:2] == (2, "RECOVERY_REQUIRED")


def test_pg07_expiry_fencing_epoch_version_and_tenant_rejections(
    pg_env, pg_admin
):
    tenant, tenant_b = _tenant(), _tenant()
    clock = MutableClock()
    transport, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="rejections")
    clock.advance(31)
    state_before = _db_state(pg_admin, tenant, run_id)
    with pytest.raises(CognitiveRunNotFound):
        store.recover_expired_stage(
            run_id,
            tenant_b,
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease),
        )
    with pytest.raises(StageLeaseConflict, match="stage_lease_not_expired"):
        store.recover_expired_stage(
            run_id,
            tenant,
            lease["lease_id"],
            recorded_at=EVAL,
            **_recover_args(lease),
        )
    with pytest.raises(StageLeaseConflict, match="stage_lease_epoch_stale"):
        store.recover_expired_stage(
            run_id,
            tenant,
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_lease_epoch=2),
        )
    with pytest.raises(
        StageLeaseConflict, match="stage_lease_engine_revision_stale"
    ):
        store.recover_expired_stage(
            run_id,
            tenant,
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_engine_run_revision=2),
        )
    with pytest.raises(StageLeaseConflict, match="stale_stage_lease_version"):
        store.recover_expired_stage(
            run_id,
            tenant,
            lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease, expected_lease_version=2),
        )
    assert _db_state(pg_admin, tenant, run_id) == state_before
    # Exercise the live SQL RPC validation directly with malformed inputs.
    prepared = store._build_stage_recovery(
        run_id,
        tenant,
        lease["lease_id"],
        recovery_owner="recovery-worker",
        expected_lease_version=1,
        expected_checkpoint_version=1,
        expected_lease_epoch=1,
        expected_engine_run_revision=1,
        recorded_at=clock(),
    )
    base_params = {
        "p_tenant_id": tenant,
        "p_cognitive_run_id": run_id,
        "p_lease_id": lease["lease_id"],
        "p_recovery_owner": "recovery-worker",
        "p_expected_lease_version": 1,
        "p_expected_checkpoint_version": 1,
        "p_expected_lease_epoch": 1,
        "p_expected_engine_run_revision": 1,
        "p_recorded_at": prepared["recorded_at"],
        "p_event": prepared["lease_event"],
        "p_checkpoint": prepared["checkpoint_to_store"],
    }

    def expect_rejected(overrides, reason):
        with pytest.raises(AthenaPersistenceRequestError, match=reason):
            transport.execute(
                "recover_expired_stage_lease", {**base_params, **overrides}
            )

    expect_rejected({"p_tenant_id": tenant_b}, "cognitive_run_not_found")
    expect_rejected({"p_expected_lease_epoch": 2}, "stage_lease_epoch_stale")
    expect_rejected(
        {"p_expected_engine_run_revision": 2},
        "stage_lease_engine_revision_stale",
    )
    expect_rejected(
        {"p_expected_lease_version": 2}, "stale_stage_lease_version"
    )
    expect_rejected(
        {"p_expected_checkpoint_version": 2}, "stale_checkpoint_version"
    )
    bad_tenant_event = dict(prepared["lease_event"])
    bad_tenant_event["tenant_id"] = tenant_b
    expect_rejected({"p_event": bad_tenant_event}, "stage_lease_event_invalid")
    bad_fencing_event = dict(prepared["lease_event"])
    bad_fencing_event["worker_id"] = "worker-spoof"
    expect_rejected(
        {"p_event": bad_fencing_event}, "stage_lease_fencing_mismatch"
    )
    early_event = dict(prepared["lease_event"])
    early_event["recorded_at"] = EVAL
    expect_rejected(
        {"p_recorded_at": EVAL, "p_event": early_event}, "stage_lease_not_expired"
    )
    bad_task_checkpoint = dict(prepared["checkpoint_to_store"])
    bad_task_checkpoint["task_id"] = "other-task"
    expect_rejected(
        {"p_checkpoint": bad_task_checkpoint}, "stage_lease_recovery_invalid"
    )
    bad_engine_checkpoint = dict(prepared["checkpoint_to_store"])
    bad_engine_checkpoint["engine_run_id"] = "athena-engine-run:spoof"
    expect_rejected(
        {"p_checkpoint": bad_engine_checkpoint}, "stage_lease_recovery_invalid"
    )
    assert _db_state(pg_admin, tenant, run_id) == state_before


def test_pg08_stale_worker_is_fenced_and_retired_run_is_rejected(
    pg_env, pg_admin
):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="fence-worker")
    clock.advance(31)
    recovered = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert recovered["created"] is True
    before_version = recovered["checkpoint"]["checkpoint_version"]
    before_engine_record = recovered["checkpoint"]["engine_record"]
    state_before = _db_state(pg_admin, tenant, run_id)
    with pytest.raises(StageLeaseConflict):
        store.heartbeat_stage(
            run_id,
            tenant,
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=clock(),
        )
    with pytest.raises(StageLeaseConflict):
        store.complete_stage(
            run_id,
            tenant,
            lease["lease_id"],
            worker_id="worker-a",
            expected_lease_version=1,
            recorded_at=clock(),
        )
    with pytest.raises((StageLeaseConflict, CognitiveRunRecoveryRequired)):
        store.append_stage_checkpoint(
            run_id,
            tenant,
            before_version,
            before_engine_record,
            stage="planning",
            lease_id=lease["lease_id"],
            lease_version=2,
            attempt=1,
            worker_id="worker-a",
            stage_result_digest=_digest({"stage": "planning"}),
            recorded_at=clock(),
        )
    with pytest.raises(CognitiveRunRecoveryRequired):
        store.append_checkpoint(
            run_id,
            tenant,
            before_version,
            before_engine_record,
            lifecycle_state="ACTIVE",
            recorded_at=clock(),
        )
    with pytest.raises(CognitiveRunRecoveryRequired):
        store.begin_stage(
            run_id,
            tenant,
            stage="planning",
            worker_id="worker-b",
            lease_seconds=30,
            recorded_at=clock(),
        )
    assert _db_state(pg_admin, tenant, run_id) == state_before
    # Retired run rejects recovery without side effects.
    tenant2 = _tenant()
    run2_id, lease2 = _active_expired_lease(store, tenant2, key="retired")
    clock.advance(31)
    latest2 = store.load_latest(run2_id, tenant2)
    store.retire_run(
        run2_id,
        tenant2,
        latest2["checkpoint_version"],
        reason="test_retire_atomic",
        recorded_at=clock(),
    )
    retired_state = _db_state(pg_admin, tenant2, run2_id)
    with pytest.raises(CognitiveRunRetired):
        store.recover_expired_stage(
            run2_id,
            tenant2,
            lease2["lease_id"],
            recorded_at=clock(),
            **_recover_args(lease2),
        )
    summary = recover_expired_stage_leases(
        store,
        tenant2,
        recovery_owner="recovery-worker",
        cognitive_run_id=run2_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["skipped_count"] == 1
    assert summary["actions"][0]["action"] == "skipped_retired"
    assert _db_state(pg_admin, tenant2, run2_id) == retired_state


def test_pg09_stale_epoch_after_restart_is_rejected(pg_env, pg_admin):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id = _seed_run(
        store,
        tenant,
        key="epoch",
        stages=("planning", "option_deliberation"),
    )
    downstream = store.begin_stage(
        run_id,
        tenant,
        stage="option_deliberation",
        worker_id="worker-old",
        lease_seconds=30,
        recorded_at=EVAL,
    )["lease"]
    clock.advance(31)
    latest = store.load_latest(run_id, tenant)
    store.mark_interrupted(
        run_id,
        tenant,
        latest["checkpoint_version"],
        stage="planning",
        reason="test_epoch_interrupt",
        recorded_at=clock(),
    )
    interrupted = store.load_latest(run_id, tenant)
    store.reconcile_interrupted(
        run_id,
        tenant,
        interrupted["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:epoch",
        stage="planning",
        recorded_at=clock(),
    )
    reconciled = store.load_latest(run_id, tenant)
    store.restart_reconciled_provisional_run(
        run_id,
        tenant,
        reconciled["checkpoint_version"],
        reconciled["engine_record"],
        recorded_at=clock(),
    )
    restarted = store.load_latest(run_id, tenant)
    assert restarted["checkpoint_version"] == 4
    assert restarted["lifecycle_state"] == "ACTIVE"
    new_lease = store.begin_stage(
        run_id,
        tenant,
        stage="planning",
        worker_id="worker-new",
        lease_seconds=300,
        recorded_at=clock(),
    )["lease"]
    assert new_lease["attempt"] == 1
    assert new_lease["checkpoint_version"] == 4
    with pytest.raises(StageLeaseConflict, match="stage_lease_epoch_stale"):
        store.recover_expired_stage(
            run_id,
            tenant,
            downstream["lease_id"],
            recovery_owner="recovery-worker",
            expected_lease_version=1,
            expected_checkpoint_version=restarted["checkpoint_version"],
            expected_lease_epoch=4,
            expected_engine_run_revision=restarted["engine_run_revision"],
            recorded_at=clock(),
        )
    summary = recover_expired_stage_leases(
        store,
        tenant,
        recovery_owner="recovery-worker",
        cognitive_run_id=run_id,
    )
    assert summary["reclaimed_count"] == 0
    assert summary["skipped_count"] == 1
    assert summary["actions"][0]["action"] == "skipped_stale_epoch"
    assert summary["actions"][0]["skipped_reason"] == "stage_lease_epoch_stale"
    assert summary["actions"][0]["lease_id"] == downstream["lease_id"]
    after = store.load_latest(run_id, tenant)
    assert after["checkpoint_version"] == 4
    assert after["lifecycle_state"] == "ACTIVE"
    leases = {
        row["lease_id"]: row
        for row in store.list_stage_leases(tenant, run_id, now=LATER)["leases"]
    }
    assert leases[downstream["lease_id"]]["status"] == "ACTIVE"
    assert leases[downstream["lease_id"]]["lease_version"] == 1


def test_pg10_newer_attempt_recovery_and_superseded_old_lease(
    pg_env, pg_admin
):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, first_lease = _active_expired_lease(store, tenant, key="attempt2")
    clock.advance(31)
    first = store.recover_expired_stage(
        run_id,
        tenant,
        first_lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(first_lease),
    )
    assert first["checkpoint"]["lifecycle_state"] == "RECOVERY_REQUIRED"
    clock.advance(5)
    store.reconcile_interrupted(
        run_id,
        tenant,
        first["checkpoint"]["checkpoint_version"],
        resolution="CONFIRMED_NOT_COMPLETED",
        evidence_ref="recovery:test:attempt2",
        stage="planning",
        recorded_at=clock(),
    )
    reconciled = store.load_latest(run_id, tenant)
    assert reconciled["lifecycle_state"] == "ACTIVE"
    assert reconciled["checkpoint_version"] == 3
    clock.advance(1)
    second_lease = store.begin_stage(
        run_id,
        tenant,
        stage="planning",
        worker_id="worker-b",
        lease_seconds=30,
        recorded_at=clock(),
    )["lease"]
    assert second_lease["attempt"] == 2
    assert second_lease["lease_version"] == 1
    clock.advance(31)
    second = store.recover_expired_stage(
        run_id,
        tenant,
        second_lease["lease_id"],
        recovery_owner="recovery-worker",
        expected_lease_version=second_lease["lease_version"],
        expected_checkpoint_version=reconciled["checkpoint_version"],
        expected_lease_epoch=1,
        expected_engine_run_revision=1,
        recorded_at=clock(),
    )
    assert second["created"] is True
    assert second["lease_created"] is True
    assert second["checkpoint_created"] is True
    assert second["healed_partial_recovery"] is False
    assert second["lease"]["status"] == "RECOVERY_REQUIRED"
    assert second["lease"]["lease_version"] == 2
    assert second["checkpoint"]["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert second["checkpoint"]["checkpoint_version"] == 4
    assert second["recovery_evidence_ref"] == (
        f"stage_lease:{second_lease['lease_id']}:v2"
    )
    latest = store.load_latest(run_id, tenant)
    assert latest["lifecycle_state"] == "RECOVERY_REQUIRED"
    assert latest["checkpoint_version"] == 4
    with pytest.raises(StageLeaseConflict, match="stage_lease_superseded"):
        store.recover_expired_stage(
            run_id,
            tenant,
            first_lease["lease_id"],
            recovery_owner="late-recovery",
            expected_lease_version=2,
            expected_checkpoint_version=4,
            expected_lease_epoch=1,
            expected_engine_run_revision=1,
            recorded_at=clock(),
        )
    state = _db_state(pg_admin, tenant, run_id)
    assert len(state["checkpoints"]) == 4
    assert [row[0] for row in state["checkpoints"]] == [1, 2, 3, 4]
    assert [row[3] for row in state["checkpoints"]] == [
        "ACTIVE",
        "RECOVERY_REQUIRED",
        "ACTIVE",
        "RECOVERY_REQUIRED",
    ]
    events_by_lease = {}
    for row in state["events"]:
        events_by_lease.setdefault(row[0], []).append(row)
    assert len(events_by_lease[first_lease["lease_id"]]) == 2
    assert len(events_by_lease[second_lease["lease_id"]]) == 2
    assert [
        row[4] for row in events_by_lease[second_lease["lease_id"]]
    ] == ["ACTIVE", "RECOVERY_REQUIRED"]
    assert state["run"][:2] == (4, "RECOVERY_REQUIRED")


def test_pg11_partial_state_healing_without_duplicate_records(
    pg_env, pg_admin
):
    tenant = _tenant()
    clock = MutableClock()
    _, store = _live_store(pg_env["runtime_dsn"], clock)
    run_id, lease = _active_expired_lease(store, tenant, key="partial-heal")
    clock.advance(31)
    prepared = store._build_stage_recovery(
        run_id,
        tenant,
        lease["lease_id"],
        recovery_owner="recovery-worker",
        expected_lease_version=1,
        expected_checkpoint_version=1,
        expected_lease_epoch=1,
        expected_engine_run_revision=1,
        recorded_at=clock(),
    )
    assert prepared["lease_event_created"] is True
    assert prepared["checkpoint_created"] is True
    event = prepared["lease_event"]
    pg_admin.execute(
        "INSERT INTO public.athena_cognitive_stage_lease_events "
        "(tenant_id, cognitive_run_id, lease_id, lease_version, event_digest, "
        "previous_event_digest, event) VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (
            tenant,
            run_id,
            lease["lease_id"],
            event["lease_version"],
            event["event_digest"],
            event["previous_event_digest"],
            Jsonb(event),
        ),
    )
    partial = _db_state(pg_admin, tenant, run_id)
    assert len(partial["events"]) == 2
    assert partial["events"][1][4] == "RECOVERY_REQUIRED"
    assert len(partial["checkpoints"]) == 1
    assert partial["run"][:2] == (1, "ACTIVE")
    healed = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert healed["created"] is True
    assert healed["lease_created"] is False
    assert healed["checkpoint_created"] is True
    assert healed["healed_partial_recovery"] is True
    assert healed["lease"]["status"] == "RECOVERY_REQUIRED"
    assert healed["lease"]["lease_version"] == 2
    assert healed["checkpoint"]["checkpoint_version"] == 2
    assert healed["recovery_evidence_ref"] == (
        f"stage_lease:{lease['lease_id']}:v2"
    )
    state = _db_state(pg_admin, tenant, run_id)
    assert len(state["events"]) == 2
    assert len(state["checkpoints"]) == 2
    assert state["run"][:2] == (2, "RECOVERY_REQUIRED")
    replay = store.recover_expired_stage(
        run_id,
        tenant,
        lease["lease_id"],
        recorded_at=clock(),
        **_recover_args(lease),
    )
    assert replay["created"] is False
    assert replay["idempotent_replay"] is True
    assert replay["lease_created"] is False
    assert replay["checkpoint_created"] is False
    assert replay["healed_partial_recovery"] is False
    assert _db_state(pg_admin, tenant, run_id) == state


def test_pg12_postgresql_matches_file_adapter_and_in_memory_mirror(
    tmp_path, pg_env
):
    def scenario(kind):
        clock = MutableClock()
        if kind == "file":
            store = FileCognitiveRunStore(
                repo_root=tmp_path / f"parity-{uuid4().hex}", clock=clock
            )
            tenant = "parity-tenant"
        elif kind == "memory":
            store = EmpireDbCognitiveRunStore(
                InMemoryEmpireDbTransport(), clock=clock
            )
            tenant = "parity-tenant"
        else:
            _, store = _live_store(pg_env["runtime_dsn"], clock)
            tenant = _tenant()
        run_id, first_lease = _active_expired_lease(
            store, tenant, key=f"parity-{kind}"
        )
        clock.advance(31)
        first = store.recover_expired_stage(
            run_id,
            tenant,
            first_lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(first_lease),
        )
        replay = store.recover_expired_stage(
            run_id,
            tenant,
            first_lease["lease_id"],
            recorded_at=clock(),
            **_recover_args(first_lease),
        )
        stale_worker_error = None
        try:
            store.heartbeat_stage(
                run_id,
                tenant,
                first_lease["lease_id"],
                worker_id="worker-a",
                expected_lease_version=1,
                recorded_at=clock(),
            )
        except Exception as exc:
            stale_worker_error = f"{type(exc).__name__}:{exc}"
        clock.advance(5)
        store.reconcile_interrupted(
            run_id,
            tenant,
            first["checkpoint"]["checkpoint_version"],
            resolution="CONFIRMED_NOT_COMPLETED",
            evidence_ref=f"recovery:test:parity:{kind}",
            stage="planning",
            recorded_at=clock(),
        )
        reconciled = store.load_latest(run_id, tenant)
        clock.advance(1)
        second_lease = store.begin_stage(
            run_id,
            tenant,
            stage="planning",
            worker_id="worker-b",
            lease_seconds=30,
            recorded_at=clock(),
        )["lease"]
        clock.advance(31)
        second = store.recover_expired_stage(
            run_id,
            tenant,
            second_lease["lease_id"],
            recovery_owner="recovery-worker",
            expected_lease_version=1,
            expected_checkpoint_version=reconciled["checkpoint_version"],
            expected_lease_epoch=1,
            expected_engine_run_revision=1,
            recorded_at=clock(),
        )
        late_error = None
        try:
            store.recover_expired_stage(
                run_id,
                tenant,
                first_lease["lease_id"],
                recovery_owner="late-recovery",
                expected_lease_version=2,
                expected_checkpoint_version=second["run_checkpoint_version"],
                expected_lease_epoch=1,
                expected_engine_run_revision=1,
                recorded_at=clock(),
            )
        except Exception as exc:
            late_error = f"{type(exc).__name__}:{exc}"
        final = store.load_latest(run_id, tenant)

        def summary(result):
            return {
                "created": result["created"],
                "idempotent_replay": result["idempotent_replay"],
                "lease_created": result["lease_created"],
                "checkpoint_created": result["checkpoint_created"],
                "healed_partial_recovery": result["healed_partial_recovery"],
                "run_lifecycle_state": result["run_lifecycle_state"],
                "run_checkpoint_version": result["run_checkpoint_version"],
                "lease_status": result["lease"]["status"],
                "lease_version": result["lease"]["lease_version"],
                "checkpoint_lifecycle_state": result["checkpoint"][
                    "lifecycle_state"
                ],
                "checkpoint_version": result["checkpoint"]["checkpoint_version"],
                "evidence_suffix": result["recovery_evidence_ref"].split(":")[-1],
                "recovery_owner": result["recovery_owner"],
                "requested_recovery_owner": result["requested_recovery_owner"],
                "reconciliation_performed": result["reconciliation_performed"],
                "stage_replay_performed": result["stage_replay_performed"],
                "execution_authority": result["execution_authority"],
            }

        return {
            "atomicity": (
                first["storage_atomicity"],
                first["database_transaction"],
                first["single_transaction"],
                first["atomic_transaction"],
            ),
            "first": summary(first),
            "replay": summary(replay),
            "stale_worker_error": stale_worker_error,
            "reconciled": [
                reconciled["lifecycle_state"],
                reconciled["checkpoint_version"],
            ],
            "second": summary(second),
            "late_error": late_error,
            "final": [final["lifecycle_state"], final["checkpoint_version"]],
        }

    results = {kind: scenario(kind) for kind in ("file", "memory", "pg")}
    assert results["file"]["atomicity"] == (
        "serialized_file_publication_with_crash_recovery_window",
        False,
        False,
        False,
    )
    assert results["memory"]["atomicity"] == (
        "single_database_transaction",
        True,
        True,
        True,
    )
    assert results["pg"]["atomicity"] == (
        "single_database_transaction",
        True,
        True,
        True,
    )
    for result in results.values():
        result.pop("atomicity")
    assert results["file"] == results["memory"] == results["pg"]


def test_pg13_checkpoint_one_replay_concurrent_append_and_task_binding(
    pg_env, pg_admin
):
    tenant = _tenant()
    transport, store = _live_store(pg_env["runtime_dsn"], MutableClock())
    first_run = store.make_run_id(tenant, "lease-test", "cp1-replay")
    record = _provisional_record(stages=("planning",))
    first = store.append_checkpoint(
        first_run,
        tenant,
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key="cp1-replay",
        recorded_at=EVAL,
    )
    assert first["created"] is True
    assert first["checkpoint"]["checkpoint_version"] == 1
    v1 = first["checkpoint"]
    state = _db_state(pg_admin, tenant, first_run)
    assert [row[0] for row in state["checkpoints"]] == [1]

    # Direct RPC replay with expected_version=0 exercises the SQL checkpoint-1
    # replay branch (the Python store resolves replays before calling SQL).
    replay = transport.execute(
        "append_checkpoint",
        {
            "p_tenant_id": tenant,
            "p_cognitive_run_id": first_run,
            "p_expected_version": 0,
            "p_checkpoint": v1,
        },
    )
    assert replay["created"] is False
    assert replay["checkpoint"]["checkpoint_version"] == 1
    assert replay["checkpoint"]["checkpoint_digest"] == v1["checkpoint_digest"]
    assert _db_state(pg_admin, tenant, first_run) == state

    # A valid chain whose task_id does not match the run row fails closed.
    bad_v2 = dict(v1)
    bad_v2.update(
        {
            "checkpoint_version": 2,
            "previous_checkpoint_digest": v1["checkpoint_digest"],
            "task_id": "other-task",
        }
    )
    with pytest.raises(
        AthenaPersistenceRequestError, match="checkpoint_task_mismatch"
    ):
        transport.execute(
            "append_checkpoint",
            {
                "p_tenant_id": tenant,
                "p_cognitive_run_id": first_run,
                "p_expected_version": 1,
                "p_checkpoint": bad_v2,
            },
        )
    assert _db_state(pg_admin, tenant, first_run) == state

    # A pre-existing run row missing checkpoint 1 must reject a fresh checkpoint.
    partial_tenant = _tenant()
    partial_run = "athena-crun:" + uuid4().hex
    pg_admin.execute(
        "INSERT INTO public.athena_cognitive_runs (tenant_id, cognitive_run_id, "
        "task_id, latest_checkpoint_version, lifecycle_state, checkpoint_digest) "
        "VALUES (%s, %s, %s, 1, 'ACTIVE', %s)",
        (partial_tenant, partial_run, "lease-test", "c" * 64),
    )
    partial_payload = dict(v1)
    partial_payload["tenant_id"] = partial_tenant
    partial_payload["cognitive_run_id"] = partial_run
    with pytest.raises(
        AthenaPersistenceRequestError, match="stale_checkpoint_version"
    ):
        transport.execute(
            "append_checkpoint",
            {
                "p_tenant_id": partial_tenant,
                "p_cognitive_run_id": partial_run,
                "p_expected_version": 0,
                "p_checkpoint": partial_payload,
            },
        )
    partial_state = _db_state(pg_admin, partial_tenant, partial_run)
    assert partial_state["checkpoints"] == []
    assert partial_state["events"] == []

    # Concurrent first-checkpoint requests: one insert and one SQL replay.
    concurrent_tenant = _tenant()
    concurrent_run = "athena-crun:" + uuid4().hex
    payload = dict(v1)
    payload["tenant_id"] = concurrent_tenant
    payload["cognitive_run_id"] = concurrent_run
    barrier = threading.Barrier(2)

    def append_first():
        worker_transport = AthenaEmpireDbTransport(
            pg_env["runtime_dsn"], connect_timeout_seconds=15
        )
        barrier.wait(timeout=10)
        return worker_transport.execute(
            "append_checkpoint",
            {
                "p_tenant_id": concurrent_tenant,
                "p_cognitive_run_id": concurrent_run,
                "p_expected_version": 0,
                "p_checkpoint": payload,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(append_first) for _ in range(2)]
        results = [future.result(timeout=30) for future in futures]
    created = [row for row in results if row["created"] is True]
    replays = [row for row in results if row["created"] is False]
    assert len(created) == 1
    assert len(replays) == 1
    for row in results:
        assert row["checkpoint"]["checkpoint_version"] == 1
        assert row["checkpoint"]["checkpoint_digest"] == v1["checkpoint_digest"]
    concurrent_state = _db_state(pg_admin, concurrent_tenant, concurrent_run)
    assert len(concurrent_state["checkpoints"]) == 1
    assert concurrent_state["checkpoints"][0][0] == 1
    assert concurrent_state["run"][:2] == (1, "ACTIVE")
