# BTMI Buyer-to-Entity Identity Binding Contract V1

**Status:** migration 077 and the tenant-scoped reader are prepared but unapplied. Exact UK registry lookup and a digest-bound evidence packet/review gate are implemented in source. The Ed25519 reviewer verifier is implemented, but no trusted reviewer keys/key lifecycle, evidence writer, runtime activation or customer diagnostic authority is configured.

## Purpose

Provide the missing canonical identity edge between an existing tenant-scoped Empire buyer record and an existing canonical `business_entities` record. Reuse the existing identity layer and tenant-binding architecture. Do not create a parallel company directory or infer the edge from commercial activity.

## Canonical relationship

Initial relationship kind: `contracting_entity`.

The binding identifies the legal entity that is the buyer record's contracting counterparty. It does not imply that the buyer owns, manages, or is a customer of another entity. Representative/intermediary relationships are out of scope for the first implementation and must not be coerced into `contracting_entity`.

Only one current verified `contracting_entity` binding may be admitted per tenant/buyer. Missing, expired, conflicting or multiple active matches fail closed.

## Evidence admission contract

The packet builder in `empire_os/buyer_entity_evidence.py` requires an evidence-collector identity from the trusted intake context and:

1. Exact legal registration identifier and jurisdiction from an authoritative registry.
2. Exact registered legal name and current active registry status.
3. A fresh snapshot of the existing canonical `business_entities` row, matching the exact entity UUID, registration identifier and legal name.
4. A buyer-specific executed counterparty agreement naming the exact registration identifier and legal name, linked to the exact canonical buyer UUID and buyer record reference.
5. Signatory-authority evidence naming the agreement signatory, explicitly scoped to authority to bind the registered entity, with effective validity.
6. First-party company-domain evidence whose source host matches the company domain and whose registration identifier matches the registry observation.
7. HTTPS evidence references, SHA-256 content digests, timezone-aware capture/execution/validity timestamps and review-note references.

The builder enforces exact matching, freshness windows, source URL constraints and packet integrity. It returns `PENDING_INDEPENDENT_REVIEW`; it never self-approves. A caller-supplied `verified` flag is not accepted.

### UK registry source

`companies_house_identity.fetch_company_by_exact_number()` now queries Companies House by the supplied exact company number, rejects a returned identifier mismatch, and emits a timestamped SHA-256 registry observation. It does not fuzzy-match a company name. The result explicitly does not prove a buyer-record match or signatory authority.

The older name-search/officer helper remains a research seed only. Exact registry observation does not prove the buyer record is that entity.

No US or other jurisdiction-specific exact registry adapter has been established in this change. Unsupported jurisdictions remain held.

### Independent reviewer attestation

`SignedBuyerEntityReviewerVerifier` reuses the existing EmpireOS Ed25519 approach: pinned public keys, a pinned key-ID-to-reviewer identity map, strict compact signed-token parsing, exact audience/scope/digest binding, a short token lifetime and a unique attestation ID. `admit_buyer_entity_evidence_packet()` recomputes the packet digest and requires this verifier to validate an attestation over that exact digest. The verifier also performs a fresh trusted reviewer-authority lookup on every attestation, requiring the pinned reviewer identity to be active, hold the `legal_identity_reviewer` role and have the exact binding scope. It rejects a reviewer who is the evidence collector. The verified result must establish:

- a valid signature;
- an `APPROVE` decision for `buyer_entity_contracting_binding`;
- exact packet digest binding;
- an authorised and independent reviewer identity;
- review timestamp and unique attestation reference.

The Ed25519 verifier and live-authority lookup contract exist, but no trusted reviewer public keys, reviewer key lifecycle, active legal reviewer membership, production human-principal resolver or production verifier instance is configured. Membership migrations 041 and 078 remain prepared only. The verifier callback is an internal server-owned trust boundary and must never be supplied by a client or untrusted caller. Unit tests use ephemeral keys to prove signature verification mechanics, not production trust-anchor custody.

### Existing reviewer-authority gap

The existing `gtm_research_reviewer` role remains restricted to `gtm:independent-research-review`; it is not legal counterparty or signatory-authority approval. A separate `legal_identity_reviewer` role is now declared in `saas_scale.ROLE_PERMISSIONS` with exactly one permission: `buyer_entity_contracting_binding`. It grants no CRM read, admin, member-management or operational access.

The signed Ed25519 attestation includes the packet's canonical `tenant_id`; the verifier rejects any tenant mismatch before reviewer authority is consulted. The `BuyerEntityCanonicalReviewerMembership` adapter receives both reviewer and packet tenant, reuses the existing dedicated `EmpireDbCrmMembershipReader`, binds lookup to the expected tenant, and requires an active membership with the exact legal reviewer role and scope. It fails closed for revoked, wrong-tenant, wrong-role or over-privileged memberships. It does not accept caller-supplied membership or a GTM research reviewer.

The required `load_human_principal(subject, tenant_id)` server callback must return exactly:
- `subject`: exact canonical account subject;
- `tenant_id`: the authenticated packet tenant;
- `principal_id_hmac_sha256`: canonical 64-character lowercase HMAC-SHA256 pseudonymous identity digest;
- `evidence_ref`: immutable source evidence reference;
- `verified_at`: timezone-aware verification timestamp, not in the future;
- `verified_by`: canonical verifier subject, distinct from the subject being bound;
- `active`: exactly `true`.

The callback is implemented by `EmpireDbHumanPrincipalReader`, using the same dedicated membership LOGIN and a narrow read-only function over the existing canonical tenant membership table. Migration `079_membership_human_principal_reader_held.sql` adds the HMAC/evidence columns, enforces one active principal per tenant, and creates the bounded reader; it grants no EXECUTE permission. The HMAC key remains with a separate trusted first-party identity authority and is never stored in EmpireDB. The source helper `derive_tenant_scoped_human_principal_hmac` uses a domain-separated HMAC-SHA256 over the canonical tenant UUID and an opaque canonical principal UUID, preventing cross-tenant correlation and avoiding raw email/name hashes. The existing `tam_isolated_credential.py` demonstrates the repository's systemd `LoadCredential` pattern for secret delivery; no HMAC key, credential file or unit is created or installed for this workflow. Both reviewer and collector records are required. Missing, inactive, malformed, future-dated, cross-tenant or same-principal records fail closed.

**Human-independence gate:** the verifier now requires a separate server-owned human-principal resolver for both reviewer and evidence collector. Each record must be active, tenant-bound, verified, carry a canonical SHA-256 principal identity and immutable evidence reference; the two principal identities must differ. The verifier only returns `reviewer_independent=true` when this check passes. No HMAC key, principal records, writer, production resolver or EXECUTE grant is configured; migrations 041, 078 and 079 remain held, so packet admission remains held. The existing GTM reviewer authority bundle carries reviewer principal hashes but has no collector-principal mapping and cannot satisfy this requirement alone. Do not treat a valid Ed25519 signature or separate account as sufficient.

Migration `078_legal_identity_reviewer_membership_role_held.sql` extends the existing 041 membership role constraint. It is prepared only and unapplied. No reviewer membership, identity, key, credential, production directory or verifier instance is provisioned. Do not reuse the GTM research role or broaden existing roles as a shortcut.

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
2. Keep migration 077 and the read-only tenant-scoped reader held until the existing 040/076 prerequisites and production grants are independently verified.
3. Implement a real trusted reviewer signature verifier and reviewer authorisation/key lifecycle under a separate owner-controlled security review.
4. Only then admit reviewed packets into the held binding table through a separately authorised writer; no writer is included here.
5. Keep customer-mandate and lawful-processing verification separate from legal buyer identity.
6. Keep migration application, data backfill, verifier identity provisioning, router activation and customer-record access behind their existing approval gates.

## Prepared source implementation (21 December 2026)

- `migrations/empiredb/077_buyer_entity_identity_binding_reader_held.sql` defines the buyer/entity relationship and narrow reader. It is prepared only and depends on the existing trusted tenant resolver and migration 076 boundary.
- `PostgresRevenueCrmRepository.buyer_entity_identity_binding()` reuses the dedicated CRM login check and read-only transaction. It accepts only a buyer UUID, never a tenant argument.
- `tests/test_btmi_buyer_entity_binding_reader.py` and `tests/test_buyer_entity_evidence.py` cover the read boundary, exact registry lookup, packet matching, freshness, tampering, Ed25519 signature verification, reviewer independence and token lifetime. Both are included in Fast Gate.
- A stored `verification_state='verified'` is not self-authenticating. Migration 077 has no evidence writer, and the source has no production signature verifier. Do not insert or mark any row verified until those controls are implemented and authorised.

**Current hold:** migration 077 unapplied; no live database or customer data accessed; no reviewer credentials or signing keys provisioned; no evidence written; no customer mandate or diagnostic authority established.
