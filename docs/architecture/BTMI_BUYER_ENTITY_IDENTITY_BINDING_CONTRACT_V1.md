# BTMI Buyer-to-Entity Identity Binding Contract V1

**Status:** source contract, held schema migration 077 and read-only repository method prepared in PR #186; migration unapplied, no evidence writer, no runtime activation or customer diagnostic authority.

## Purpose

Provide the missing canonical identity edge between an existing tenant-scoped Empire buyer record and an existing canonical `business_entities` record. Reuse the existing identity layer and tenant-binding architecture. Do not create a parallel company directory or infer the edge from commercial activity.

## Canonical relationship

Initial relationship kind: `contracting_entity`.

The binding identifies the legal entity that is the buyer record's contracting counterparty. It does not imply that the buyer owns, manages, or is a customer of another entity. Representative/intermediary relationships are out of scope for the first implementation and must not be coerced into `contracting_entity`.

Minimum relationship fields:

- `tenant_id`
- `buyer_id`
- `entity_id` (existing canonical `business_entities.id`)
- `relationship_kind`
- `evidence_ref` to an immutable, independently reviewed evidence packet
- `verification_state`, `verified_at`, `verified_by`
- `valid_from`, `valid_until`, `active`

Only one current verified `contracting_entity` binding may be admitted per tenant/buyer. Missing, expired, conflicting or multiple active matches fail closed.

## Evidence admission

The immutable evidence packet must contain:

1. Exact legal registration identifier and jurisdiction from an authoritative registry.
2. Exact registered legal name and current legal status.
3. A buyer-specific executed agreement or equivalent authoritative counterparty record naming the same legal entity.
4. Independent verification that the signatory or representative is authorised to bind that entity.
5. First-party company-domain and canonical-entity corroboration.
6. Source references, capture/verification times, reviewer identity and evidence integrity metadata.

A website buying statement, a buyer name, a corporate email domain, an officer search result, a Companies House fuzzy name match, a prospect link, or a lead allocation is not sufficient by itself.

The existing Companies House helper is a useful UK officer-research seed, not yet an admissible verification packet: it searches by company name and explicitly sets `buyer_authority_proven=false`. Jurisdictions without an authoritative, exact-identifier verification source remain held.

## Tenant-safe read boundary

- Derive tenant identity from authenticated PostgreSQL `session_user` using the existing tenant resolver. Never accept tenant scope from a request header or payload.
- Require the buyer row's `org_id` to equal that tenant.
- Require the entity to have a current row in existing `tenant_business_entity_bindings` with non-empty provenance and valid dates.
- Return only the exact buyer/entity binding through a narrow tenant-scoped reader.
- Do not grant application readers direct access to raw cross-tenant identity-binding tables.
- Reject zero, stale, conflicting or multiple active bindings.

## BTMI diagnostic boundary

The binding identifies a buyer's legal counterparty; it does not establish a BTMI customer relationship. Before any customer diagnostic, separately verify the customer mandate, the tenant's permitted relationship to the entity, lawful processing purpose, permitted data categories and retention/access scope.

A lead buyer, broker or intermediary must not be linked to a downstream prospect/business through a closer case, conversation, email-domain match or fulfilment order. Those records remain commercial context only.

## Implementation sequence

1. Preserve the existing `business_entities` and `tenant_business_entity_bindings` owners.
2. Prepare held migration 077 and a narrow read-only tenant-scoped reader for the single missing buyer-to-entity edge. Migration 077 requires the existing 040/076 tenant and CRM boundaries and grants the CRM reader execute access only to its SECURITY DEFINER projection; it grants no raw table access and creates no writer.
3. Add a source-owned verifier for exact registry and executed-counterparty evidence.
4. Add a narrow read-only tenant-scoped repository method; a customer-facing API projection remains held until an independently controlled evidence verifier and customer-mandate gate exist.
5. Test wrong tenant, mismatched buyer org, wrong entity, missing/expired evidence, conflicting links, multiple active links and intermediary relationships.
6. Keep migration application, data backfill, verifier identity provisioning, router activation and customer-record access behind their existing approval gates.

## Prepared source implementation (21 December 2026)\n\n- `migrations/empiredb/077_buyer_entity_identity_binding_reader_held.sql` defines `buyer_entity_identity_bindings` and the narrow `empire_crm_buyer_entity_identity_binding(uuid)` projection. It is explicitly prepared-only and depends on the existing trusted tenant resolver and migration 076 boundary.\n- The table permits only the `contracting_entity` relationship. A partial unique index limits each tenant/buyer to one active verified contracting-entity row. The reader additionally requires the buyer's `org_id` to equal the authenticated tenant and exactly one current, evidenced tenant/entity scope binding. Missing, stale, ambiguous or cross-tenant rows return no projection.\n- The table is not granted to application or CRM reader roles. Only function execution is granted to `empire_revenue_crm_reader`; no insert/update/delete writer or verifier is included.\n- `PostgresRevenueCrmRepository.buyer_entity_identity_binding()` uses the existing read-only transaction, dedicated CRM login checks and authenticated `session_user` tenant resolution. It accepts only a buyer UUID, never a tenant argument.\n- Tests cover tenant mismatch before query, buyer/entity UUID validation, incomplete/incorrect projections, ambiguity, missing rows and migration privilege boundaries.\n- A `verified` database state is only a schema admission state; the trusted evidence verifier and evidence packet are not implemented. Do not insert or mark any row verified until that separate verifier is designed and authorised. The binding does not establish a BTMI customer mandate or authorise diagnostics.\n\nMigration 077 has not been applied. No database, customer data, identity credentials, runtime or external workflow has been changed.
