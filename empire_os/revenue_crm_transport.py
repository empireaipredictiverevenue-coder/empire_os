"""Least-privilege PostgreSQL reader for canonical Revenue CRM views."""
from __future__ import annotations

from typing import Any, Callable
from uuid import UUID


class RevenueCrmTransportError(RuntimeError):
    """Dedicated Revenue CRM read transport is unavailable or unsafe."""


ROLE = "empire_revenue_crm_reader"

# Executed before SET LOCAL ROLE. Runtime must prove its session_user is
# dedicated to the CRM reader contract rather than reusing empiredb_app.
# Catalog-only; no tenant, customer row, role name, or credentials returned.
CRM_LOGIN_AUTHORITY_SQL = (
    "SELECT "
    "pg_catalog.pg_has_role(session_user, "
    "'empire_revenue_crm_reader'::pg_catalog.regrole,'MEMBER'), "
    "EXISTS ("
    " SELECT 1 FROM pg_catalog.pg_roles r "
    " WHERE r.rolname <> 'empire_revenue_crm_reader' "
    " AND r.rolname <> session_user "
    " AND pg_catalog.pg_has_role(session_user,r.oid,'MEMBER')"
    "), "
    "EXISTS ("
    " SELECT 1 FROM pg_catalog.pg_roles r WHERE r.rolname=session_user "
    " AND (NOT r.rolcanlogin OR r.rolinherit OR "
    " r.rolsuper OR r.rolcreatedb OR r.rolcreaterole "
    " OR r.rolbypassrls OR r.rolreplication)"
    "), "
    "pg_catalog.pg_has_role(session_user, "
    "'empire_revenue_crm_reader'::pg_catalog.regrole,'USAGE')"
)

PROSPECT_COLUMNS = (
    "tenant_id,prospect_id,business_name,niche,metro,prospect_status,"
    "conversation_id,conversation_channel,conversation_state,"
    "conversation_updated_at,closer_case_id,closer_state,"
    "closer_updated_at,fulfilment_order_id,fulfilment_state,"
    "fulfilment_updated_at,price_cents,buyer_id,"
    "buyer_activation_state,buyer_available_capacity,"
    "buyer_capacity_verified_at,deal_probability"
)

BUYER_COLUMNS = (
    "tenant_id,buyer_id,buyer_name,niche,metro,buyer_status,is_active,"
    "commercial_activation_state,daily_cap,calls_today,"
    "available_capacity,per_lead_rate,capacity_verified_at,"
    "delivery_verified_at,commercial_terms_verified_at"
)

PROSPECT_LIST_SQL = (
    "SELECT " + PROSPECT_COLUMNS
    + " FROM public.revenue_crm_prospects "
    "WHERE tenant_id = %s ORDER BY prospect_id LIMIT %s"
)

PROSPECT_ONE_SQL = (
    "SELECT " + PROSPECT_COLUMNS
    + " FROM public.revenue_crm_prospects "
    "WHERE tenant_id = %s AND prospect_id = %s LIMIT 1"
)

PROSPECT_BINDING_EVIDENCE_SQL = (
    "SELECT tenant_id,prospect_id,entity_id,binding_kind,binding_evidence_ref "
    "FROM public.empire_crm_prospect_binding_evidence(%s::uuid)"
)

BUYER_ENTITY_IDENTITY_BINDING_SQL = (
    "SELECT tenant_id,buyer_id,entity_id,relationship_kind,evidence_ref,"
    "verified_at,verified_by "
    "FROM public.empire_crm_buyer_entity_identity_binding(%s::uuid)"
)

BUYER_LIST_SQL = (
    "SELECT " + BUYER_COLUMNS
    + " FROM public.revenue_crm_buyers "
    "WHERE tenant_id = %s ORDER BY buyer_id LIMIT %s"
)


def _bounded_limit(value: int, *, maximum: int = 500) -> int:
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise RevenueCrmTransportError("invalid Revenue CRM limit") from exc
    if not 1 <= parsed <= maximum:
        raise RevenueCrmTransportError("Revenue CRM limit out of range")
    return parsed


def _uuid(value: str, *, field: str) -> str:
    try:
        return str(UUID(str(value or "").strip()))
    except (TypeError, ValueError, AttributeError) as exc:
        raise RevenueCrmTransportError(
            f"invalid canonical {field} UUID"
        ) from exc


class PostgresRevenueCrmRepository:
    """Static, read-only repository over canonical Revenue CRM views."""

    def __init__(
        self,
        dsn: str,
        *,
        tenant_id: str,
        connect_factory: Callable | None = None,
    ) -> None:
        self.dsn = str(dsn or "").strip()
        self.tenant_id = _uuid(tenant_id, field="tenant_id")
        if not self.dsn:
            raise RevenueCrmTransportError(
                "dedicated Revenue CRM database DSN required"
            )
        if connect_factory is None:
            try:
                import psycopg
            except ImportError as exc:
                raise RevenueCrmTransportError(
                    "psycopg is required for Revenue CRM transport"
                ) from exc
            connect_factory = psycopg.connect
        self._connect = connect_factory

    def _fetch_all(
        self,
        sql: str,
        params: tuple[Any, ...],
    ) -> list[dict[str, Any]]:
        try:
            with self._connect(self.dsn) as connection:
                with connection.cursor() as cursor:
                    cursor.execute("SET TRANSACTION READ ONLY")
                    # Prospect and identity evidence reads have one bounded
                    # 8s budget; ordinary buyer catalogue reads remain at 4s.
                    cursor.execute(
                        "SET LOCAL statement_timeout = '8000ms'"
                        if sql in (
                            PROSPECT_LIST_SQL,
                            PROSPECT_ONE_SQL,
                            PROSPECT_BINDING_EVIDENCE_SQL,
                            BUYER_ENTITY_IDENTITY_BINDING_SQL,
                        )
                        else "SET LOCAL statement_timeout = '4000ms'"
                    )
                    cursor.execute(CRM_LOGIN_AUTHORITY_SQL)
                    login_authority = cursor.fetchone()
                    if (
                        not isinstance(login_authority, (tuple, list))
                        or len(login_authority) != 4
                        or login_authority[0] is not True
                        or login_authority[1] is not False
                        or login_authority[2] is not False
                        or login_authority[3] is not False
                    ):
                        raise RevenueCrmTransportError(
                            "dedicated CRM login membership or privilege invalid"
                        )
                    cursor.execute("SET LOCAL ROLE " + ROLE)
                    # Trusted tenant foundation resolves session_user, never
                    # a caller-supplied GUC or email/domain relationship.
                    cursor.execute("SELECT public.empire_current_tenant_id()")
                    resolved = cursor.fetchone()
                    if (
                        not isinstance(resolved, (tuple, list))
                        or len(resolved) != 1
                        or not resolved[0]
                        or str(resolved[0]) != self.tenant_id
                    ):
                        raise RevenueCrmTransportError(
                            "authenticated CRM tenant scope missing or mismatched"
                        )
                    cursor.execute(sql, params)
                    columns = [
                        description.name
                        for description in cursor.description
                    ]
                    if "tenant_id" not in columns or len(columns) != len(set(columns)):
                        raise RevenueCrmTransportError(
                            "canonical CRM view lacks unique tenant projection"
                        )
                    rows = cursor.fetchall()
                    result = [
                        dict(zip(columns, row, strict=True))
                        for row in rows
                    ]
                    if any(
                        str(row.get("tenant_id") or "") != self.tenant_id
                        for row in result
                    ):
                        raise RevenueCrmTransportError(
                            "cross-tenant CRM row rejected"
                        )
                    return result
        except Exception:
            # Do not expose credentials, identifiers or driver diagnostics.
            raise RevenueCrmTransportError(
                "dedicated CRM read unavailable or tenant scope unverified"
            ) from None

    def prospects(self, *, limit: int):
        bounded = _bounded_limit(limit)
        return self._fetch_all(PROSPECT_LIST_SQL, (self.tenant_id, bounded))

    def buyers(self, *, limit: int):
        bounded = _bounded_limit(limit)
        return self._fetch_all(BUYER_LIST_SQL, (self.tenant_id, bounded))

    def prospect(self, prospect_id: str):
        canonical_id = _uuid(prospect_id, field="prospect_id")
        rows = self._fetch_all(
            PROSPECT_ONE_SQL,
            (self.tenant_id, canonical_id),
        )
        return rows[0] if rows else None

    def prospect_binding_evidence(self, prospect_id: str):
        """Read one unique tenant-scoped CRM relationship without raw table access."""
        canonical_id = _uuid(prospect_id, field="prospect_id")
        rows = self._fetch_all(
            PROSPECT_BINDING_EVIDENCE_SQL,
            (canonical_id,),
        )
        if not rows:
            return None
        if len(rows) != 1:
            raise RevenueCrmTransportError(
                "canonical CRM prospect binding is ambiguous"
            )
        row = rows[0]
        if str(row.get("prospect_id") or "") != canonical_id:
            raise RevenueCrmTransportError(
                "canonical CRM prospect binding identity mismatch"
            )
        if str(row.get("entity_id") or "") == "":
            raise RevenueCrmTransportError(
                "canonical CRM prospect entity binding missing"
            )
        _uuid(row.get("entity_id"), field="entity_id")
        kind = row.get("binding_kind")
        if kind not in {"owned", "managed", "customer", "prospect"}:
            raise RevenueCrmTransportError(
                "canonical CRM prospect binding kind invalid"
            )
        evidence_ref = row.get("binding_evidence_ref")
        if not isinstance(evidence_ref, str) or not evidence_ref.strip():
            raise RevenueCrmTransportError(
                "canonical CRM prospect binding provenance missing"
            )
        return row

    def buyer_entity_identity_binding(self, buyer_id: str):
        """Read one verified legal-entity binding through the authenticated tenant boundary."""
        canonical_id = _uuid(buyer_id, field="buyer_id")
        rows = self._fetch_all(
            BUYER_ENTITY_IDENTITY_BINDING_SQL,
            (canonical_id,),
        )
        if not rows:
            return None
        if len(rows) != 1:
            raise RevenueCrmTransportError(
                "canonical CRM buyer/entity identity binding is ambiguous"
            )
        row = rows[0]
        if str(row.get("buyer_id") or "") != canonical_id:
            raise RevenueCrmTransportError(
                "canonical CRM buyer identity mismatch"
            )
        if str(row.get("tenant_id") or "") != self.tenant_id:
            raise RevenueCrmTransportError(
                "canonical CRM buyer identity tenant mismatch"
            )
        _uuid(row.get("entity_id"), field="entity_id")
        if row.get("relationship_kind") != "contracting_entity":
            raise RevenueCrmTransportError(
                "canonical CRM buyer relationship kind invalid"
            )
        evidence_ref = row.get("evidence_ref")
        verified_by = row.get("verified_by")
        if not isinstance(evidence_ref, str) or not evidence_ref.strip():
            raise RevenueCrmTransportError(
                "canonical CRM buyer identity provenance missing"
            )
        if not isinstance(verified_by, str) or not verified_by.strip():
            raise RevenueCrmTransportError(
                "canonical CRM buyer identity verifier missing"
            )
        if row.get("verified_at") is None:
            raise RevenueCrmTransportError(
                "canonical CRM buyer identity verification time missing"
            )
        return row
