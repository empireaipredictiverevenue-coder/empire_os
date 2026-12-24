# BTMI Runtime Integration Gap Register V1

**Source of truth:** EmpireOS PR #186 and its current reviewed head; use the PR for the authoritative revision.
**Status:** Canonical role contracts, Astra plan binding, fail-closed queue enforcement and the first read-only business-diagnostics adapter are implemented in source. One role adapter is registered; dedicated BTMI process identities, credentials, runtime inspection and message delivery remain unverified/held. This document is a bounded engineering specification, not an activation instruction.

## 1. Canonical department contract

The canonical `business_transformation_managed_intelligence` DepartmentSpec declares seven roles and references twelve existing components. `department_role_component_contracts()` now declares explicit component allowlists for each role. `existing_btmi_role_profile()` consumes those contracts without caller override. Astra plan steps carry either a unique role binding or an explicit ambiguous/no-match status; ambiguous bindings are not guessed. Queue admission revalidates bindings against the canonical registry, and BTMI pickup requires an exact department + role match. These are source-level contracts, not proof of an online agent.

BTMI is the customer-delivery coordinator. Existing component owners retain their source systems, data, permissions and specialist authority. `component_department_map()` describes departments that reference a component; it is not an authoritative component-owner registry.

## 2. Observed runtime surface

- `agent_execution_plane.default_worker_registry()` declares nine worker capability profiles. Registry profiles are not live processes or authenticated agents.
- `agent_runtime_identity_evidence.MANAGED_WORKERS` pins two existing process candidates: `empire_coder` and `department_executive`. The inventory contains no BTMI-specific managed-worker binding. This does not prove that no other process exists outside the pinned inventory.
- `agent_collaboration_readiness.review_existing_agent_collaboration()` is explicitly read-only and reports role/worker catalogue counts, queue counts, credentials, process identity, message delivery and authority boundaries. It now also exposes a per-role BTMI runtime gap assessment. The assessment is a static inventory; it does not inspect live processes. Its optional managed identity inspection uses bounded reads of pinned systemd units and `/proc`.
- `department_collaboration.py` supports signed messages and existing queue/lease operations. Credentials are injected by a trusted local owner. The module does not provision credentials or activate a transport.
- `department_worker.SAFE_COMMANDS` currently contains four explicit command targets: `commercial_product_catalog`, `buyer_capacity_readiness`, `predictive_cloud_opportunity_loop` and `predictive_cloud_status`. These are not four BTMI role adapters. Some scripts write snapshots/files; do not classify the whole set as read-only.
- An unsupported target is blocked with `specialist_adapter_required`; preserve this fail-closed behaviour.
- `BTMI_ROLE_ADAPTERS` registers only `business_diagnostics`, backed by `empire_os/btmi_business_diagnostics.py` and the existing `opportunity_factory.assess_opportunity()` function. Its worker adapter accepts a strict caller-supplied opportunity packet, requires at least two distinct caller-supplied evidence references, and returns the existing score/decision with `revenue_verified: false`. It marks evidence references and score inputs as caller-supplied and independently unverified. The worker adapter itself performs no tenant-data read, customer-data mutation, model call, buyer contact, payment action or implementation. This remains an opportunity-viability screen, not a customer business diagnosis.
- The same module now provides `build_btmi_customer_diagnostic_preview()`, exposed by the existing Revenue CRM router at `GET /v1/revenue-crm/prospects/{prospect_id}/business-diagnostic-preview`. The route is unavailable unless the router receives the existing authenticated request-scoped CRM resolver and a `PostgresRevenueCrmRepository`. It obtains one prospect row through the existing tenant-scoped CRM projection; it does not accept a tenant ID from the request.
- The preview deliberately returns `HOLD_CUSTOMER_RELATIONSHIP_AND_DIAGNOSTIC_EVIDENCE`, not a score or diagnosis. Its response now exposes a machine-readable six-domain evidence matrix: customer relationship, business identity, financial performance, operational performance, customer objectives and lawful-processing scope. Customer binding references and CRM identity fields may be present, but are explicitly marked not independently verified; the other four domains are marked not supplied to this preview. All six remain blockers, and the response reports zero requirements met and zero independently verified requirements. This is readiness transparency, not evidence collection or diagnosis. The projection still exposes business name, niche, metro and CRM status only. A minimal binding-evidence function is now prepared in migrations/empiredb/076_crm_prospect_binding_evidence_reader_held.sql. It derives tenant identity from the authenticated database session, requires exactly one active prospect/entity/tenant relationship with non-empty link and binding evidence, and returns only binding kind and provenance reference through a SECURITY DEFINER function granted to the existing CRM reader role. It does not grant direct access to either raw cross-tenant binding table. The preview consumes this interface and distinguishes a canonical customer binding from prospect, owned or managed relationships. The evidence reference is not independently verified, so customer_relationship_verified remains false and diagnosis remains unavailable. Migration 076 is prepared-only and has not been applied. Its existing predicate allows `owned`, `managed`, `customer` and `prospect` relationships, so it cannot prove this record is an actual BTMI customer. The response marks the source as one tenant-scoped record, not independent evidence, and lists the missing customer relationship, identity provenance, financial, operational, objective and lawful-processing evidence.
- The CRM read boundary reuses the signed CRM principal/membership verification and dedicated per-tenant database session checks already implemented in `revenue_crm_signed_auth.py` and `revenue_crm_transport.py`. This is a source-level integration only: migration `040_revenue_crm_tenant_reader_views.sql` is labelled prepared-only, and no current production application of that migration, active resolver configuration or live customer read has been verified. Do not run the preview against production until the existing database view, dedicated login, signed issuer and tenant binding have been independently verified through the established owner-controlled release process.
- No customer-data mutation, model invocation, buyer contact, payment action or implementation is performed by the preview. The worker queue remains disconnected from customer CRM credentials and cannot use caller-supplied queue data to impersonate an authenticated tenant.
- The role-scoped entry point is `run_one_btmi_role_work(..., role="business_diagnostics")`. Generic worker calls remain unable to claim BTMI work. Only the exact `opportunity_factory` / `assess_opportunity_viability` / `observe` contract is supported; other actions and authority levels fail closed. The four generic safe commands are not BTMI role adapters.
- The adapter is source-registered, not a provisioned or authenticated worker. No BTMI-specific managed process binding, credentials, live runtime inspection or message delivery has been verified.

## 3. First safe runtime observation

Use the existing `review_existing_agent_collaboration(root)` path in `OBSERVE` mode against the intended EmpireOS runtime root. Capture the canonical department/role counts, seven role contracts, static per-role runtime gap assessment, worker catalogue count, queue counts, and explicit false/held fields for credentials, per-agent process identity, message delivery, collaboration-triggered model/tool execution and execution authority. If process evidence is required, separately use the existing opt-in pinned identity inspection; it must remain read-only. The static gap assessment is not a substitute for this runtime observation.

This is an internal readiness observation only. It does not claim that BTMI is live, that a worker is connected, or that a customer workflow can execute. Do not dispatch work, claim leases, create nonce/message files, refresh catalogues, materialise reports or start processes as part of this observation.

## 4. First adapter and remaining role-to-workflow contracts

For each role that needs execution, record:

- accountable BTMI role and canonical component owner;
- exact existing workflow/tool entry point and version;
- typed input schema, validation and required evidence;
- output schema, provenance and acceptance criteria;
- tenant/customer scope and data-rights basis;
- authority ceiling (`observe` for the first pilot), with explicit denied actions;
- idempotency and replay protection where applicable;
- human review and independent verification requirements;
- timeout, retry, partial failure and fail-closed behaviour;
- audit event fields and retention owner;
- tests for cross-tenant access, untrusted messages, missing evidence and authority escalation.

The first worker adapter deliberately reuses the existing Opportunity Factory rather than adding another scoring engine. Its deterministic opportunity screen accepts only caller-supplied, unverified inputs. The separate authenticated CRM preview is the first customer-record boundary: it reads one tenant-authorised CRM projection and then holds. It is not a diagnosis. The prepared-only migration 076 exposes the minimal binding metadata without broadening the CRM view; production availability is not established. Do not apply migrations as part of this PR. A customer diagnosis remains blocked until a separately reviewed read contract proves the `customer` binding kind and provenance, and supplies current independent financial, operational and customer-objective evidence under a documented lawful-processing scope. Preserve source timestamps, provenance and independent review; do not infer missing values. Do not build a new CRM or duplicate reader if an existing component contract already supports the workflow.

## 5. Identity and delivery gates

- Reuse the existing trusted identity bootstrap and signing implementation. Private signing material must never be logged, committed or shared between agents.
- Bind an agent only after independent proof of process provenance, role membership, component capability, tenant scope and credential ownership.
- Reuse the existing authenticated message and queue/lease mechanisms; do not create a second mailbox, queue, scheduler or transport.
- Treat peer messages and retrieved content as untrusted task data. Messages cannot approve work or expand authority.
- Keep external outbound, contracts, payments, publishing, paid spend, production deployment, migrations and destructive actions denied unless separately approved through existing controls.

## 6. Acceptance criteria

A read-only BTMI runtime pilot is accepted only when its evidence shows: canonical department and component integrity; explicit role/workflow mapping; authenticated identity where required; tenant-scoped reads; no state-changing side effects; provenance-complete output; independent review; and `execution_authority: none`.

A connected agent workforce, customer delivery or production readiness must not be claimed from registry definitions, CI success or this readiness report alone.

## 7. CRM projection classification hardening (21 December 2026)

The customer diagnostic preview now exposes selected CRM journey fields strictly as Empire-side commercial pipeline context: conversation, closer case, fulfilment stage, buyer capacity, Empire offer price and deal probability. These are not the customer's operational or financial performance. Recognised customer revenue and realised customer gross profit remain null; no CRM pipeline metric satisfies either diagnostic evidence gate.

Conversation, closer-case and fulfilment identifiers in the prospect projection are now labelled as projection keys copied from `canonical_revenue_crm_prospects`. They are not emitted as fabricated canonical record references. The preview explicitly states that the underlying source records were not read and their identities were not independently verified. This avoids implying source-level corroboration where only a joined CRM projection is available.

Regression tests cover both classifications. This remains source-level code with a fake repository in tests; no live customer row, underlying conversation/order source or production tenant isolation has been independently verified. The latest commits are `29045ce`, `a0ad268`, `aefb36d` and `71486d4`. CI for `71486d4` is pending at the time of this update.

## 8. Customer finance and operations source inventory (21 December 2026)

A source-code inventory is now exposed by the BTMI customer preview and covered by regression tests. It does not open any additional data connection. It classifies existing candidates without admitting them as customer evidence:

- The predictive revenue canonical event reader is represented by migration 051, which is explicitly held/prepared-only; its intended scope is one recognised event/order match, not a complete customer ledger, day census, refund/reversal reconciliation or gross-profit statement. Its dedicated role has not been provisioned or verified.
- The paid-search fulfilment reader is an existing dedicated-role readback for one order and linked payment evidence. It is not a customer-wide financial statement or complete settlement/refund history.
- Economic Signal Fabric is an authenticated tenant-scoped signal reader, but it returns binding_kind as null; its signal classes are not ledger transactions or recognised customer revenue. Empty results do not prove binding existence.
- Revenue Pulse is an internal aggregate snapshot, not customer-level ledger custody or an authoritative event census.
- Customer-success retention/expansion is a readiness router over caller-supplied evidence fields and timestamps; it does not fetch the underlying customer payment, fulfilment or outcome records.
- CRM prospect journey fields are Empire pipeline projection context, not customer operational performance. The preview does not fetch the underlying conversation, closer or fulfilment records.

The diagnostic source inventory marks both financial and operational customer evidence as inadmissible. It records source-code inspection only, no live database inspection and no additional customer reads. A future source adapter must reuse the existing authenticated tenant/entity binding and dedicated least-privilege reader patterns, and must establish customer identity, source custody, period coverage and provenance before evidence can satisfy a diagnostic gate.

## 7. Existing financial and operational evidence contracts — integration decision

The customer diagnostic source inventory now records the following existing EmpireDB capabilities. They are reusable candidates, but none currently closes the BTMI customer evidence chain:

- **069 tenant order cohort:** prepared-only reader; bounded buyer-owned order counts and present-state order classifications. It does not return a canonical business entity ID or tenant-binding provenance, does not reconstruct historical status at the window end, and explicitly does not verify settled cash or refunds.
- **067 direct BSC cash candidate:** prepared-only restricted reader for up to eight explicitly selected buyer-owned orders. It can identify a direct transfer candidate from payment-request and on-chain evidence, but explicitly does not verify finance-confirmed collected cash, independent refund finality or a complete refund census.
- **068 operational reversal signals:** prepared-only per-order delivery outcome counts. A refunded-like delivery outcome is not a monetary refund or chargeback; the reader explicitly does not verify a complete refund census or net cash earned.
- **051 recognised revenue event reader:** prepared-only single event/order match. It is not a complete period ledger or customer financial statement and does not establish settlement/refund/reversal finality.
- **039 Economic Signal reader:** derives tenant identity from the authenticated database session and returns observed signal rows with a binding evidence reference, but its API reports binding_kind as unknown. An empty signal result does not prove that no binding exists.

**Join decision: NO CUSTOMER-LEVEL JOIN AUTHORISED OR CURRENTLY PROVEN.** The order/payment/reversal readers establish buyer-organisation scope through the authenticated tenant session and buyers.org_id; they do not expose the canonical tenant_business_entity_bindings entity identity and provenance required to join safely to BTMI's customer prospect/entity projection. The Economic Signal reader has a tenant/entity scope but does not supply a known binding kind and is not a ledger or complete operational record set. Joining on buyer ID, prospect ID, CRM pipeline identifiers, matching names, or caller-supplied evidence references would therefore be an unsupported identity inference.

Do not combine these sources into a customer financial or operational score. A future bounded integration requires a source-owned, authenticated mapping from the canonical customer/entity binding to the buyer identity, followed by period-complete financial evidence (including settlement, refunds and reversals) and customer operational outcome evidence. The mapping must be independently verified under the same tenant boundary; no raw cross-tenant table grants or weaker caller-supplied joins are acceptable.

All three held migrations remain unapplied. This is a source-contract review only; no live database, customer record, login or runtime was accessed.

## 8. Canonical buyer identity boundary — source inspection

The identity chain is now explicitly recorded in the BTMI diagnostic inventory:

- Migration 001 creates global `business_entities` and `prospect_entity_links`. The latter maps a source prospect to a canonical business entity; it is not a buyer identity table.
- Migration 037 creates `tenant_business_entity_bindings`, binding a canonical entity to a tenant with a relationship kind and evidence reference.
- Migration 018 scopes `buyers` through `buyers.org_id` and the authenticated `empire_current_tenant_id()` resolver. This establishes tenant ownership/scope for the buyer record, not its canonical business entity identity.
- Migration 040 deliberately applies separate read paths: prospect access is authorised through `prospect_entity_links` plus `tenant_business_entity_bindings`; buyer access is scoped through `org_id`. Its CRM views do not establish a buyer-to-entity join.
- Migration 004 links a buyer and prospect through `fulfilment_orders` for lead allocation. That relationship identifies the buyer as recipient of a lead, not as the owner of the lead business.

No `buyers.entity_id`, canonical buyer-to-entity link, or tenant-binding-to-buyer relation was found in the inspected EmpireDB migrations. This is a repository source-inspection finding only; no live database was queried, so it is not a claim that no such row or separately provisioned runtime mapping exists.

**Decision:** do not infer customer identity from lead allocation, buyer name, prospect name, website similarity, or CRM pipeline fields. Do not join buyer-level order/payment data to prospect-level customer diagnostics until a canonical, authenticated, independently evidenced buyer-to-business-entity relationship exists. The diagnostic inventory exposes this as `NO_CANONICAL_BUYER_TO_BUSINESS_ENTITY_MAPPING`, and the diagnostic evidence gate remains closed.

No migration, database read, customer-data access, runtime activation, or authority change was performed.

## 9. Buyer Scout candidate links — distinction from canonical customer identity

A further inspection of migration 010 found two candidate-stage relationships that must not be omitted from the identity map:

- `buyer_scout_candidates` stores `canonical_buyer_id` and `canonical_prospect_id`. It does not store `entity_id` or `tenant_id`. This is a reconciliation/candidate record, not a canonical tenant-bound buyer-to-business-entity relationship.
- `buyer_candidate_reviews` stores `prospect_id` and nullable `entity_id`, but no `buyer_id` or `tenant_id`. Its entity is the business identity attached to the prospect under buyer review; it does not prove that the buyer organisation owns or operates that business.
- Migration 035's Buyer Scout promotion explicitly promotes a candidate into a canonical prospect and states that it does not create a buyer. It therefore cannot establish buyer ownership of the promoted prospect.

These candidate links are now represented in the BTMI diagnostic source inventory and regression-tested as inadmissible customer identity evidence. The previous conclusion remains: no canonical buyer-to-business-entity binding is proven by the inspected schema. A separately evidenced buyer's own legal entity/ownership/management relationship is required before buyer-level financial data can be joined to customer business diagnostics.

No schema change, migration, customer read or runtime action was performed.

## 10. Buyer/entity co-reference in closer and conversation records

A wider pass found additional existing relationships that contain both buyer and entity identifiers:

- `closer_cases` (migration 012) stores `buyer_id`, `entity_id`, `prospect_id`, `outbound_intent_id` and `reply_id`.
- `empire_conversations` (migration 015) stores `buyer_id`, `entity_id`, `prospect_id` and `closer_case_id`.
- `commercial_evidence_registry` (migration 012) stores `buyer_id` plus closer-case/order lineage, but no `entity_id`.

These are real existing co-reference paths and are now included in the source inventory. They are not ownership evidence: closer cases are anchored to an outbound intent/reply; conversations describe participants/context; commercial evidence is attached to a buyer and case/order. None defines a tenant-bound, independently verified legal ownership or management relationship between the buyer and the entity. Joining through these paths would turn commercial interaction context into an ownership assertion.

The canonical buyer row in migration 000 includes `buyer_name`, `email`, `contact_name` and `org_id` among its identity-related fields. The inspected definition does not define a legal entity identifier, company registration number, verified company domain or `entity_id`. `org_id` remains tenant scope, not buyer legal identity.

The diagnostic inventory and tests now distinguish these existing contextual relationships from an admissible buyer/entity binding. No new identity platform or schema change was introduced.

## 11. Buyer legal-entity identity — existing pipeline review and minimum extension

A wider review of the existing Buyer Scout and identity components now clarifies why the remaining join cannot be inferred:

- `buyer_scout_reconciliation.py` labels a candidate `EXISTING_CANONICAL_BUYER` when its website host matches a non-free email domain on a buyer record. This is a useful reconciliation hint, not legal-entity evidence.
- `buyer_scout_review_readiness.py` verifies first-party business-name corroboration and official-source name consistency for new external candidates. It deliberately excludes candidates already carrying `canonical_buyer_id`; it is a research/review gate, not a legal buyer-to-entity binding.
- `companies_house_identity.py` searches by company name, applies a conservative fuzzy match, and returns active officer records and company number. Its result explicitly leaves `buyer_authority_proven=false`; officer research does not prove the buyer record is the contracting entity or that a signatory can bind it.
- `buyer_scout_canonical_person_bridge.py` resolves a canonical prospect to an existing business entity and binds first-party person/contact evidence to that entity. It does not bind a buyer ID to the entity.
- `tenant_business_entity_bindings` (migration 037) has tenant/entity, relationship kind, evidence reference and validity fields, but no buyer ID. It establishes tenant scope, not which buyer record relates to the entity.
- Migration 040's `revenue_crm_buyers` view derives tenant scope from `buyers.org_id` and the authenticated tenant resolver. Its buyer projection has no entity ID and remains separate from the prospect/entity projection.

**Minimum safe extension prepared in source (migration held):** one canonical, tenant-scoped buyer-to-entity relationship has been added to the source contract and migration 077, initially limited to `contracting_entity`. The relationship must carry tenant ID, buyer ID, canonical entity ID, an immutable evidence reference, verifier identity/time and effective validity. It must be supported by an exact authoritative legal registration identifier, matching legal name, a buyer-specific executed agreement/counterparty record, verified signatory authority and first-party domain/entity corroboration. The authenticated read path must derive tenant from the database session, confirm `buyers.org_id`, require the existing tenant/entity scope binding, and reject missing, stale, conflicting or multiple active links. Raw cross-tenant binding tables must remain inaccessible to application readers.

A buyer's legal entity is still **not automatically a BTMI customer**. Customer diagnostics additionally require a separately verified customer mandate and lawful processing scope. A lead buyer or intermediary must never be joined to a downstream lead supplier/customer business merely because they share a closer case, conversation, email domain or fulfilment order.

The older UK Companies House name-search helper remains an officer-research seed. A separate exact-number lookup now returns a timestamped registry observation and rejects identifier mismatch; it still does not prove buyer-record identity or signatory authority. US registry support is not established by this inspected path. Unsupported jurisdictions or unverified counterparties must remain held.

This is a source-contract and repository inspection only. No migration was added or applied, no live database or customer record was accessed, and no reader, login, credential or runtime was activated.


## 12. Buyer legal-entity binding — held schema and reader prepared (21 December 2026)

The minimum buyer-to-entity relationship is now implemented as source-only, held work in migration 077 and the existing Revenue CRM transport. This extends the canonical identity architecture; it does not add a company directory or a second CRM.

- `migrations/empiredb/077_buyer_entity_identity_binding_reader_held.sql` defines `buyer_entity_identity_bindings` with tenant, buyer, canonical entity, the single initial relationship kind `contracting_entity`, evidence reference, verification state, verifier/time and validity. It has a partial unique index for one active verified contracting-entity binding per tenant/buyer.
- Migration 077 fails closed unless the existing trusted tenant resolver, migration 040/076 CRM boundary, canonical buyer/entity tables and safe migrator/reader roles are present. It must be applied only after its prerequisites have been independently verified through the owner-controlled migration process.
- `public.empire_crm_buyer_entity_identity_binding(uuid)` is a stable SECURITY DEFINER projection with an empty search path. It derives tenant from authenticated `session_user`, requires `buyers.org_id` to match, requires one current verified contracting-entity binding and exactly one current evidenced tenant/entity scope binding, and returns only the narrow identity/evidence projection.
- The CRM reader receives function execution only. The new table is not granted to the application, tenant-reader or CRM-reader roles. No writer, verifier, backfill or credential path is included.
- `PostgresRevenueCrmRepository.buyer_entity_identity_binding()` reuses the existing dedicated CRM login checks and read-only transaction. It accepts only a canonical buyer UUID; tenant identity is checked using the established authenticated database session. The new regression suite is included in Fast Gate.
- A stored `verification_state='verified'` is not self-authenticating. No trusted evidence verifier exists in this change; no row may be marked verified until the exact-registration, executed-counterparty and signatory-authority evidence process is separately implemented and reviewed.
- The legal-entity edge does not prove a BTMI customer mandate and must not be used to join lead buyers/intermediaries to downstream prospect businesses or to unlock customer diagnostics.

**Status:** migration 077 and source reader prepared in PR #186 only. Migration unapplied; no data backfill, live DB access, customer-record read, runtime activation, verifier identity, credentials, customer mandate or diagnostic authority. CI results must be tied to the exact final PR head before this change is considered tested.


## 13. Buyer legal-entity evidence packet and reviewer gate (21 December 2026)

Source-only implementation has advanced beyond the initial schema contract:

- `companies_house_identity.fetch_company_by_exact_number()` calls the exact Companies House company-number endpoint, rejects mismatched returned identifiers, records legal name/status, capture time and SHA-256 of the registry response. It does not fuzzy-match and explicitly leaves buyer identity and signatory authority unproven.
- `buyer_entity_evidence.build_buyer_entity_evidence_packet()` builds a digest-bound `contracting_entity` packet from the exact registry observation, canonical `business_entities` row snapshot, buyer-specific executed agreement, signatory-authority evidence and first-party domain evidence. The packet binds the exact buyer UUID and a trusted evidence-collector identity.
- Admission checks enforce exact registration/name and canonical entity UUID matches, buyer UUID linkage, matching buyer email/company domain, active current registry status, timestamp freshness/validity, HTTPS evidence sources and SHA-256 evidence digests.
- Packet construction always returns `PENDING_INDEPENDENT_REVIEW`. It does not accept a caller-supplied verified flag. Packet tampering invalidates the digest.
- `SignedBuyerEntityReviewerVerifier` implements the existing EmpireOS Ed25519 pattern: pinned public keys and reviewer IDs, strict signed-token claims, exact packet digest/audience/scope, short token lifetime, reviewer-versus-collector independence and a fresh active-role/scope authority lookup. `admit_buyer_entity_evidence_packet()` requires that verifier to approve the exact packet digest. The verifier and live-authority lookup contract exist, but no production public keys, reviewer key lifecycle, active legal reviewer membership, reviewer credentials, human-principal resolver or configured verifier instance exist. Membership migrations 041, 078 and 079 remain held. Default outcome is `HOLD_TRUSTED_REVIEWER_NOT_CONFIGURED`.
- The verifier callback is an internal server-owned trust boundary; it must never be exposed to or selected by an API client. Test callbacks validate the interface contract only, not cryptographic security.
- US/other jurisdiction exact registry adapters are not implemented. No registry result, fuzzy match, officer record, domain match or agreement upload alone proves the buyer/entity relationship.

- The existing `gtm_research_reviewer` remains restricted to `gtm:independent-research-review`; it is not legal approval. A separate `legal_identity_reviewer` role is now declared in `saas_scale.ROLE_PERMISSIONS` with exactly one permission, `buyer_entity_contracting_binding`, and no CRM read, admin, membership-management or operational access.
- The existing `EmpireDbCrmMembershipReader` returns the legal-review role to the purpose-specific adapter; `SignedCrmTenantVerifier` still separately requires the `read` permission, so this role cannot authenticate CRM access. `BuyerEntityCanonicalReviewerMembership` checks the current active membership against the exact tenant, reviewer identity, role and permission, and fails closed for revoked, mismatched or over-privileged memberships. The signed Ed25519 token also binds the packet tenant and is rejected on mismatch. It does not reuse the GTM reviewer role. The verifier now requires a server-owned principal resolver for both reviewer and collector, with active tenant-bound records, distinct HMAC-SHA256 human-principal identities and immutable evidence references. Added `EmpireDbHumanPrincipalReader` on the existing membership LOGIN and held migration 079 to add the HMAC/evidence fields, unique active principal index and narrow reader function. The migration grants no EXECUTE; no HMAC key, principal records, writer or production resolver is provisioned. The existing GTM reviewer bundle is reviewer-only and is not reused as the collector identity source. Packet admission remains held.
- Prepared migration `078_legal_identity_reviewer_membership_role_held.sql` extends the existing 041 membership role constraint only. It creates no LOGIN, account, membership, credential, key, grant or reviewer record. Migration 078 remains unapplied; no reviewer is provisioned.

**Status:** exact UK registry source and evidence-packet/review-gate code prepared; no production trust anchors, evidence writer, migration application, data backfill, live DB/customer access, reviewer key provisioning, runtime activation or customer mandate. Migration 077 remains held. New regression tests are included in Fast Gate; final CI must be checked against the exact PR head.


## 12. Human-principal evidence writer — source-only preparation (21 Dec 2026)

- Added `empire_os/human_principal_identity.py` with a pinned Ed25519 first-party identity assertion verifier, exact tenant/subject binding, opaque canonical principal UUID, immutable evidence reference, bounded assertion lifetime, verifier identity and JTI.
- Added a strict HMAC key loader bound to the future dedicated systemd credential context `empire-human-principal-write.service`; no key, credential file or service unit exists.
- Added `EmpireDbHumanPrincipalWriter`. It verifies the exact future writer database `session_user`, derives tenant-scoped HMAC-SHA256 and calls only the expected narrow function `public.empire_crm_write_human_principal(...)`. It issues no direct membership-table DML.
- The database function and its attestation/replay ledger are NOT implemented. The dedicated writer LOGIN and EXECUTE grant are NOT provisioned. The source writer is intentionally non-operational until those separately reviewed controls exist.
- Required database contract and security gates are documented in `docs/architecture/BTMI_HUMAN_PRINCIPAL_EVIDENCE_WRITER_SOURCE_CONTRACT_V1.md`. No migration 080 or SQL write function was added, and no existing migration was changed.
- Tests in `tests/test_human_principal_identity.py` cover assertion signing/validation, tenant binding, self-attestation rejection, evidence freshness, key-file permissions, exact DB session identity, narrow function call, receipt validation and fail-closed absence of the function.
- No live identity provider, customer/member data, database, credential or runtime was accessed. This is source-level preparation, not a verified live writer.
