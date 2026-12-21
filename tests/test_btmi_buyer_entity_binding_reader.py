"""Buyer legal-entity identity reader: authenticated, narrow and fail-closed."""
from pathlib import Path

import pytest

from empire_os.revenue_crm_transport import (
    BUYER_ENTITY_IDENTITY_BINDING_SQL,
    CRM_LOGIN_AUTHORITY_SQL,
    PostgresRevenueCrmRepository,
    RevenueCrmTransportError,
    ROLE,
)

TENANT = "00000000-0000-0000-0000-000000000101"
OTHER = "00000000-0000-0000-0000-000000000102"
BUYER = "00000000-0000-0000-0000-000000000201"
OTHER_BUYER = "00000000-0000-0000-0000-000000000202"
ENTITY = "00000000-0000-0000-0000-000000000301"


class Description:
    def __init__(self, name):
        self.name = name


class FakeCursor:
    def __init__(self, rows, columns, *, bound_tenant=TENANT):
        self.rows = rows
        self.description = [Description(name) for name in columns]
        self.bound_tenant = bound_tenant
        self.calls = []

    def __enter__(self): return self
    def __exit__(self, *args): return False

    def execute(self, sql, params=None):
        self.calls.append((sql, params))

    def fetchone(self):
        if self.calls[-1][0] == CRM_LOGIN_AUTHORITY_SQL:
            return (True, False, False, False)
        return (self.bound_tenant,)

    def fetchall(self):
        return self.rows


class FakeConnection:
    def __init__(self, cursor): self._cursor = cursor
    def __enter__(self): return self
    def __exit__(self, *args): return False
    def cursor(self): return self._cursor


COLUMNS = [
    "tenant_id", "buyer_id", "entity_id", "relationship_kind",
    "evidence_ref", "verified_at", "verified_by",
]


def repo(rows, *, columns=None, bound_tenant=TENANT, scope=TENANT):
    cursor = FakeCursor(
        rows, columns or COLUMNS, bound_tenant=bound_tenant,
    )
    repository = PostgresRevenueCrmRepository(
        "postgresql://test-only",
        tenant_id=scope,
        connect_factory=lambda dsn: FakeConnection(cursor),
    )
    return repository, cursor


def valid_row(**overrides):
    values = {
        "tenant_id": TENANT,
        "buyer_id": BUYER,
        "entity_id": ENTITY,
        "relationship_kind": "contracting_entity",
        "evidence_ref": "immutable-evidence:packet-123",
        "verified_at": "2026-12-21T10:00:00+00:00",
        "verified_by": "reviewer:independent-17",
    }
    values.update(overrides)
    return tuple(values[column] for column in COLUMNS)


def test_buyer_entity_binding_uses_authenticated_tenant_function_and_returns_minimal_projection():
    repository, cursor = repo([valid_row()])
    result = repository.buyer_entity_identity_binding(BUYER)

    assert result["tenant_id"] == TENANT
    assert result["buyer_id"] == BUYER
    assert result["entity_id"] == ENTITY
    assert result["relationship_kind"] == "contracting_entity"
    assert result["evidence_ref"] == "immutable-evidence:packet-123"
    assert result["verified_by"] == "reviewer:independent-17"
    assert cursor.calls[-1] == (
        BUYER_ENTITY_IDENTITY_BINDING_SQL, (BUYER,),
    )
    assert "public.empire_crm_buyer_entity_identity_binding" in (
        BUYER_ENTITY_IDENTITY_BINDING_SQL
    )
    assert "tenant_id = %s" not in BUYER_ENTITY_IDENTITY_BINDING_SQL
    assert ("SET TRANSACTION READ ONLY", None) in cursor.calls
    assert ("SET LOCAL ROLE " + ROLE, None) in cursor.calls


def test_missing_binding_is_not_inferred_from_buyer_or_prospect_context():
    repository, _ = repo([])
    assert repository.buyer_entity_identity_binding(BUYER) is None


def test_multiple_binding_rows_fail_closed():
    repository, _ = repo([valid_row(), valid_row()])
    with pytest.raises(RevenueCrmTransportError, match="ambiguous"):
        repository.buyer_entity_identity_binding(BUYER)


@pytest.mark.parametrize("overrides", [
    {"tenant_id": OTHER},
    {"buyer_id": OTHER_BUYER},
    {"relationship_kind": "customer"},
    {"evidence_ref": ""},
    {"verified_by": ""},
    {"verified_at": None},
])
def test_untrusted_or_incomplete_binding_projection_is_rejected(overrides):
    repository, _ = repo([valid_row(**overrides)])
    with pytest.raises(RevenueCrmTransportError):
        repository.buyer_entity_identity_binding(BUYER)


def test_invalid_entity_uuid_is_rejected():
    repository, _ = repo([valid_row(entity_id="not-a-uuid")])
    with pytest.raises(RevenueCrmTransportError, match="canonical entity_id UUID"):
        repository.buyer_entity_identity_binding(BUYER)


def test_invalid_buyer_id_is_rejected_before_database_connection():
    repository = PostgresRevenueCrmRepository(
        "postgresql://test-only",
        tenant_id=TENANT,
        connect_factory=lambda dsn: (_ for _ in ()).throw(
            AssertionError("must not connect")
        ),
    )
    with pytest.raises(RevenueCrmTransportError, match="canonical buyer_id UUID"):
        repository.buyer_entity_identity_binding("not-a-uuid")


def test_authenticated_tenant_mismatch_stops_before_identity_query():
    repository, cursor = repo(
        [valid_row()], bound_tenant=OTHER,
    )
    with pytest.raises(RevenueCrmTransportError, match="scope unverified"):
        repository.buyer_entity_identity_binding(BUYER)
    assert cursor.calls[-1][0] == "SELECT public.empire_current_tenant_id()"
    assert (BUYER_ENTITY_IDENTITY_BINDING_SQL, (BUYER,)) not in cursor.calls


def test_held_migration_is_narrow_and_has_no_writer_or_raw_reader_grants():
    migration = Path(
        "migrations/empiredb/077_buyer_entity_identity_binding_reader_held.sql"
    ).read_text(encoding="utf-8")
    assert "PREPARED ONLY. DO NOT APPLY" in migration
    assert "empire_crm_prospect_binding_evidence(uuid)" in migration
    assert "b.org_id=public.empire_current_tenant_id()" in migration
    assert "relationship_kind='contracting_entity'" in migration
    assert "verification_state='verified'" in migration
    assert "tenant_binding.tenant_id=public.empire_current_tenant_id()" in migration
    assert "tenant_binding.valid_from <= CURRENT_TIMESTAMP" in migration
    assert "CREATE UNIQUE INDEX buyer_entity_identity_bindings_one_verified_current" in migration
    assert "REVOKE ALL ON TABLE public.buyer_entity_identity_bindings" in migration
    assert "GRANT EXECUTE ON FUNCTION" in migration
    assert "TO empire_revenue_crm_reader" in migration
    assert "INSERT INTO" not in migration.upper()
    assert "UPDATE public.buyer_entity_identity_bindings" not in migration
    assert "GRANT SELECT ON public.buyer_entity_identity_bindings" not in migration
    assert "GRANT INSERT" not in migration.upper()
    assert "customer mandate" in migration.lower()
