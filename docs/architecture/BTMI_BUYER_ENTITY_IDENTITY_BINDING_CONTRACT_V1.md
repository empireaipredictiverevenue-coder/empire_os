# BTMI Buyer-to-Entity Identity Binding Contract V1

**Status:** source contract defined; schema and runtime implementation not authorised or deployed.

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
2. Prepare a held schema/read contract for the single missing buyer-to-entity edge.
3. Add a source-owned verifier for exact registry and executed-counterparty evidence.
4. Add a narrow read-only tenant-scoped repository method and fail-closed API projection.
5. Test wrong tenant, mismatched buyer org, wrong entity, missing/expired evidence, conflicting links, multiple active links and intermediary relationships.
6. Keep migration application, data backfill, verifier identity provisioning, router activation and customer-record access behind their existing approval gates.

No schema, migration, customer data or runtime changes are made by this contract document.
