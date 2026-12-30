# EmpireOS Solar redesign and governance continuity checkpoint

**Checkpoint date:** 2026-12-30  
**Purpose:** Preserve recovered decisions, designs, implementation lineage, evidence, blockers and next actions across expired ChatGPT conversations.  
**Canonical repository:** `empireaipredictiverevenue-coder/empire_os`  
**Active work:** PR #195 — `[DRAFT] Integrate universal harness with ATHENA and Solar`  
**PR branch:** `integration/universal-harness-athena-solar-20261229`  
**PR head at checkpoint creation:** `2df223333776a30d73a93660bca613c46650390`  
**PR base:** `integration/solar-fail-closed-athena-20261229`  
**PR state:** Open, draft, unmerged.  
**No deployment, production migration, external publication, live dispatch or database mutation is authorised by this checkpoint.**

## 1. Continuity rule

This file is a durable handoff, not a replacement for source code, founder approvals or canonical architecture. On every future resume:

1. Read this checkpoint and the linked canonical files before asking the founder to repeat decisions.
2. Re-read the current PR head and branch before editing; this checkpoint's commit is a historical snapshot.
3. Preserve the current owner, source-of-truth boundaries and all explicit holds.
4. Update this file at each material milestone with exact commit, changed files, test evidence, unresolved issues and next action.
5. Never infer completion from a chat transcript, a proposed design, a test stub or an old production snapshot.

## 2. Current PR #195 state

The PR head at checkpoint creation was `2df223333776a30d73a93660bca613c46650390`. Its 33 changed files include:

- `config/agent_workflow_map.json`, `config/workflow_catalog.json`, `config/harness_catalog.json`, `config/platform_architecture.json`;
- universal harness runtime and EmpireDB persistence adapters;
- `empire_os/solar_market_intelligence_workflow.py`;
- dedicated Founder Solar OIDC scope and configuration;
- prepared but held migration `migrations/empiredb/081_universal_workflow_run_persistence_held.sql`;
- focused ATHENA, Solar, harness and PostgreSQL tests.

The exact head had **6/6 GitHub check-runs completed successfully**: two Python ATHENA regression runs, two ATHENA OpenUI production-build runs and two harness-contract runs. This is CI evidence only; it does not establish production integration or authority.

Recorded catalogue facts:

- 67 registry agents; 67 mappings; 0 unmapped; 0 mappings outside the registry.
- 32 workflow definitions and 11 harness definitions.
- All workflow/harness references resolve.
- All 67 assignments remain `provisional`; verified assignments = 0.
- Runtime has no agent-tool dispatch.
- Catalogue workflows remain proposed unless their exact versions are activated.

Migration 081 remains held. The canonical EmpireDB connection factory, production tenant login/role setup, RLS integration and approved migration are not established by the PR.

## 3. Canonical architecture and ownership

The PR's `config/platform_architecture.json` defines the Solar Industry Intelligence Portfolio as **proposed** with `runtime_status: not_integrated`.

Solar is a composition of existing shared platform capabilities. Do not create a separate Solar harness, agent runtime, database, world model, memory system or governance engine.

The portfolio's domain capabilities are:

- global solar market and demand intelligence;
- property, land and site intelligence;
- solar feasibility and investment modelling;
- installer, supplier and buyer intelligence;
- lead acquisition and verification;
- buyer matching and commercial conversion;
- pricing, margin and unit economics;
- project pipeline and delivery intelligence;
- predictive demand and scenario simulation;
- continuous research and verified learning.

It composes existing harnesses and workflows, including market intelligence, lead operations, asset intelligence, buyer matching, sales conversion, predictive analysis, financial review, GTM engineering, research, software engineering and security/compliance.

Ownership boundaries recorded in the platform contract:

- **ATHENA:** central intelligence and architecture authority.
- **GHOST:** approved universal autonomous operator; original runtime/source and end-to-end integration are not verified in this repository inventory.
- **AgentOS:** agent identity, task lifecycle and workforce coordination.
- **WARDEN / Governor / Control Fabric:** external execution authority and governance/policy gates.
- **EmpireDB:** canonical data, tenant identity, schema and RLS owner.
- **EmpireOS universal harness:** reusable workflow/state/evidence contract, not an operator, agent workforce, scheduler, memory store or authority plane.

The 12 frontier capability references in the platform contract are approved architectural direction, not proof that every referenced system is operational.

## 4. Solar implementation and historical product evidence recovered

### Existing code lineage

Earlier Solar implementation assets were recovered from the separate branch:

`agent/solar-commercial-owner-release-review-20261027`  
Commit: `aef456f77eaa350177164d74e8be8b3e75d9a99b`

This branch is not the PR #195 branch. Do not blindly merge it or claim its source is integrated.

Relevant existing modules include:

- `empire_os/solar_opportunity_map.py`
- `empire_os/solar_opportunity_map_automation.py`
- `empire_os/solar_sku_premarket.py`
- `empire_os/source_intelligence.py`
- `empire_os/source_qualification_bridge.py`
- `empire_os/source_buyer_review_bridge.py`
- `empire_os/solar_economics_policy.py`
- `empire_os/solar_economics_readiness.py`
- `empire_os/solar_fulfilment_observation.py`
- `empire_os/workspace_solar_founder_review.py`
- `empire_os/workspace_solar_crm_readiness.py`

The historic Solar Opportunity Map generator was merged into the original `feature/revenue-intelligence-v2` lineage at commit `07409132`; its recorded focused tests passed (13 tests) and two internal-only map artifacts were generated. Those maps contained observed evidence only, left unavailable sections explicitly unavailable, used no synthetic metrics and did not send outreach, request payment or recognise revenue.

### Localised product and source readiness

Historical catalogue records show 13 localised Solar Opportunity Map SKUs: AU, BE, CA, DE, ES, FR, GB, IE, IT, NL, NZ, PT and US. These are historical catalogue entries, not proof of current commercial readiness or currently approved public pricing.

The 2026-10-03 readiness handoff recorded:

- 13 SKUs; 0 campaign-ready.
- Solar-specific source contracts: GB `gb_recc_solar`, AU `au_saa_solar`, IE `ie_seai_solar`, DE `de_mastr`, FR `fr_france_renov_rge`.
- Other country source selections were general company-register sources, not Solar-specific evidence.
- US source pack was missing.
- GB was the closest candidate: source pack and Solar-specific source configured, two exact-product artifacts existed, but retained canonical acquisition provenance was missing. It must not be promoted without tracing the exact artifacts to genuine canonical source provenance and rerunning the exact-SKU premarket gate.

The relevant premarket module explicitly requires retained source provenance and exact-product artifact evidence before campaign smoke readiness. Do not fabricate or backfill provenance.

A later historical pricing/economics review records that customer value and delivery cost were not independently measured, no reliable direct comparator existed, and evidence-backed price justification was not established. Do not assume old catalogue prices are ready to publish or change automatically.

### Existing Solar UI and brand history

Recovered founder-console Solar UI source (separate owner-review branch):

- `apps/search-command-centre/src/app/founder/solar/page.tsx`
- Blob SHA: `7343cc44a34107ba64d6e6888b20170c89de3fd2`

It is a UK Solar Intelligence evidence dashboard with source proof, market anchors, observed candidates, source waterfall, canonical-write truth and a Discover → Resolve → Verify → Opportunity → Revenue progression. It is a historical implementation reference, not automatic approval of its current visual treatment.

The archived website design-system bundle `UPLOAD_THIS_EMPIRE_WEBSITE_DESIGN_SYSTEM.txt` contains the public route `/industries/solar` and a shared generic `IndustryIntelligencePage.tsx` template. The recovered metadata used the title “SOLAR & ENERGY | Empire AI” and described “Market signals, property triggers and commercial intelligence for solar growth.” This is a design/source baseline, not a complete approved Solar product redesign.

**Brand rejection is binding:** the 2026-10-27 Solar + Commercial V2 public release candidate was explicitly superseded after the founder rejected its old branding. The old publisher and public-readback path are terminally blocked by `SOLAR_COMMERCIAL_V2_BRAND_SUPERSESSION_HOLD_20261027.json`. Do not revive the old V2 page by merely changing its logo. Reconcile only appropriate functional content, consent/idempotency and source attribution into the founder's later canonical brand source; obtain fresh visual evidence and fresh approval before any publication. The old V2 founder approval is historical and is not publication authority for the superseded design.

## 5. Current Solar workflow and exact WARDEN contract

PR #195 adds `empire_os/solar_market_intelligence_workflow.py`. It is a read-only source-evidence workflow using the existing universal harness and `market-intelligence` workflow ID.

The adapter:

- refuses to run a proposed/inactive workflow version before source access;
- requires a supplied `policy_authorizer`;
- fails closed if no authorizer is injected;
- obtains tenant identity from the store's authenticated current-tenant context;
- requires a WARDEN decision with `allowed is True`, exact tenant match, purpose `solar_market_intelligence`, authority `WARDEN`, non-empty `policy_ref` and non-empty `decision_id`;
- preserves source provenance and explicit epistemic limitations;
- distinguishes observed source events, canonical create/match evidence, commercial outcomes and recognised revenue;
- grants no external contact, buyer approval, payment, publication or revenue-recognition authority.

The test suite deliberately uses a **test-only fake WARDEN authorizer**. It proves fail-closed behaviour and tenant/purpose binding in the adapter; it does not prove that a real WARDEN service or production policy integration exists.

The real WARDEN implementation/interface remains unresolved. Do not substitute a similarly named subsystem.

## 6. Governance source recovery — what exists and what does not

The older owner-review branch contains real governance-related foundations:

- `empire_os/control_fabric.py` — side-effect-free event/component registry and routing metadata with authority labels. It is not a universal authenticated policy authorizer.
- `empire_os/control_fabric_snapshot.py` — read-only snapshot of that registry.
- `empire_os/agent_execution_plane.py` — worker capability routing; accepts observe/internal-write only and explicitly leaves canonical authority with Control Fabric/governed domain systems.
- `empire_os/predictive_cloud_fabric.py` — typed authority levels, tenant-context constraints and bounded capability checks; not a full WARDEN policy service.
- `empire_os/agi_control_plane.py` — evidence-grounded cognitive packets and readiness checks; it expects an external policy engine and does not execute tools or grant authority.
- `empire_os/execution_plane_dispatcher.py` — observe/internal-write dispatcher; consequential work remains behind a domain authority gate.
- `empire_os/gtm_agent_policy.py` — GTM-specific standing-authority policy, not universal WARDEN.
- `empire_os/outbound_governor.py` — outbound/email-specific policy, not universal WARDEN.
- `empire_os/agent_runtime_identity_evidence.py` and `empire_os/agent_peer_identity.py` — bounded read-only/identity-preflight primitives; they do not establish 67 verified production AgentOS principals.
- `empire_os/agent_owner_authority_review.py` on branch `review/agent-owner-authority-scoped-20261027` (branch head at last recovery: `4a6de52eb172264131ff65938bc4e6159e1f48bd`) — private, undeployed Ed25519 founder-policy and signed job-ticket candidate for exact internal-write ownership and path leases. Its own handoff says production issuer, trusted key custody, service identity separation, all mutation-entry-point integration and direct-write denial remain on hold. It is not universal WARDEN.

The WARDEN source search did not recover a WARDEN-named implementation, production service, canonical policy schema or live authorizer. This is a source-recovery blocker, not permission to create a replacement. The original WARDEN repository/source backup or an independently verified canonical contract is still required.

## 7. Security and activation holds

Do not:

- mark any of the 67 mappings verified from catalogue structure, process inventory or synthetic tests;
- inject the fake WARDEN test authorizer into a production runtime;
- treat Control Fabric routing metadata, GTM policy, Outbound Governor or the private owner-authority candidate as universal WARDEN;
- enable Solar source access, agent dispatch or external execution before real policy authorisation and canonical tenant/purpose controls are verified;
- apply migration 081 or any production migration;
- configure production credentials, change services, publish the superseded website candidate, send outreach, issue payment requests or recognise revenue without their separate authority gates.

## 8. Next execution sequence

1. **Recover original WARDEN source/contract.** Search the actual original repository, branch, deployment source or founder-held backup. Record exact repository, commit, files and service/interface. Do not rebuild it from inferred requirements.
2. **Map WARDEN to the existing control architecture.** Compare its real contracts with Control Fabric, AgentOS identity, the execution plane, tenant/purpose policy and Solar's injected `policy_authorizer`. Preserve one authority owner.
3. **Integrate only at the original trusted policy boundary.** Verify authenticated principal, tenant, purpose, workflow/version, capability, approval, expiry/revocation, replay protection and decision audit. Check every relevant mutating entry point; no partial integration may be labelled universal enforcement.
4. **Verify AgentOS identities and assignments.** Establish canonical principals, accountable owners, capabilities and actual runtime identity; only then reconsider provisional mappings.
5. **Resolve EmpireDB integration.** Have the canonical EmpireDB owner verify connection factory, tenant login mapping, RLS, migration 081 and backup/rollback. Migration remains held until separate founder approval.
6. **Re-run Solar workflow security and data tests** with the real policy adapter in an isolated environment. Confirm no source read occurs without WARDEN approval and no cross-tenant/purpose substitution is possible.
7. **Resume Solar product redesign** by reconciling the current approved Empire AI brand source with the recovered founder-console UI and existing public-site components. Preserve functional evidence and truth boundaries; do not revive the rejected V2 branding. Independently verify rendered desktop/mobile output against the approved reference before requesting publication approval.
8. **Only after all gates pass** consider workflow activation, migration, deployment or production release through the original owners and explicit founder approvals.

## 9. Key source references

- PR #195: `https://github.com/empireaipredictiverevenue-coder/empire_os/pull/195`
- PR #195 current head at checkpoint creation: `2df223333776a30d73a93660bca613c46650390`
- PR #195 Solar workflow: `empire_os/solar_market_intelligence_workflow.py`
- PR #195 Solar tests: `tests/test_solar_market_intelligence_workflow.py`
- PR #195 Solar portfolio: `config/platform_architecture.json`
- PR #195 workflow and harness contracts: `config/workflow_catalog.json`, `config/harness_catalog.json`, `config/agent_workflow_map.json`
- Canonical execution-plane architecture: `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md`
- Canonical persistence boundary: `docs/EMPIREDB_WORKFLOW_PERSISTENCE_CONTRACT.md`
- Earlier Solar owner-review source branch: `agent/solar-commercial-owner-release-review-20261027` at `aef456f77eaa350177164d74e8be8b3e75d9a99b`
- Earlier Agent Owner Authority candidate: `review/agent-owner-authority-scoped-20261027` at `4a6de52eb172264131ff65938bc4e6159e1f48bd`
- Historical Solar product readiness handoff: Library artifact `Pasted text(20261003-004938).txt`, section 14.
- Historical Solar map implementation/test evidence: Library artifact `Pasted text(20260923-214223).txt`.
- Historical website design-system bundle: Library artifact `UPLOAD_THIS_EMPIRE_WEBSITE_DESIGN_SYSTEM.txt`.
- Solar + Commercial V2 supersession and terminal hold: `docs/website/SOLAR_COMMERCIAL_V2_ORIGINAL_OWNER_RELEASE_OPERATOR_20261027.md` and `docs/website/release_candidates/SOLAR_COMMERCIAL_V2_BRAND_SUPERSESSION_HOLD_20261027.json` on the earlier owner-review source branch.

**Checkpoint status:** historical context recovered and documented; no new WARDEN implementation, production activation, migration or publication performed.


## 10. Founder-approved Solar product direction recovered from the 2026-12-29 planning chat

This section preserves the strategic decisions that were not fully captured in the earlier checkpoint sections.

### Locked product ambition

The target is a **global Solar Opportunity & Commercial Intelligence Network**, not a basic solar lead-generation site or a standalone report generator. Lead generation is a core engine within the larger product.

The accepted ambition is a dual-sided global demand/buyer network spanning:

- opportunity and market discovery;
- source and entity verification;
- homeowner, commercial-property and business demand identification;
- installer, supplier and buyer discovery;
- qualification and buyer-readiness;
- opportunity-to-capability matching;
- commercial conversion and attribution;
- agreements, contracts and payment milestones;
- project delivery and outcome capture;
- continuous learning through a Solar World Model.

The Solar World Model is intended to connect markets, properties, energy, physical assets, companies, buyers/suppliers, planning, relationships, enquiries/projects and verified outcomes. It must be composed from the shared EmpireOS intelligence, property/geospatial, Search Fabric, CRM, acquisition, economics and governance systems—not built as a parallel world model.

### First commercial pilot

The founder explicitly selected a friend's solar side business as the first lead-generation pilot and real commercial case study.

The pilot's intended proof loop is:

1. Find homeowners and businesses with evidence-backed solar opportunities.
2. Identify and qualify genuine demand.
3. Match opportunities to the friend's actual installation capabilities and service area.
4. Track enquiry → qualification → appointment → quotation → accepted work → installation.
5. Measure acquisition cost, conversion, fulfilment and independently verified revenue.
6. Use actual outcomes to improve sourcing, qualification, matching and economics.

This is a pilot direction, not permission for live marketing, distribution, outreach, binding agreements, payments or external contact. Those actions retain their separate approvals and WARDEN/governance gates.

### Existing foundations that must be reused

- Public product route: `/industries/solar`.
- Solar Opportunity Map and its evidence/report generator.
- Solar economics, fulfilment observation and exact-SKU premarket controls.
- UK RECC source connector and other country source plans.
- Founder source-intelligence API and Founder Console.
- Search Fabric, buyer acquisition, opportunity radar and commercial exchange.
- Smart CRM and existing buyer-readiness / canonical evidence / buyer-matching flows.
- EmpireOS and canonical EmpireDB/PostgreSQL.

Supabase is retired. EmpireDB/PostgreSQL remains canonical.

### Recovered open design/operational gaps

The 2026-12-29 handoff identified these items for evidence-led audit, not assumptions:

- buyer agreements and the actual scope/authority of buyer commitments;
- publisher/source permissions and the lawful, contractually permitted use of each data source;
- geographic/postcode coverage and its real evidence resolution;
- verified prices versus indicative catalogue prices, quotes and signed contracts;
- exact current runtime/branch state and legacy dependency mapping;
- genuine workflow, CRM and commercial-outcome verification.

Do not invent postcode coverage, installer capacity, demand, buyer agreements, pricing or contract status. Preserve unknowns explicitly.

### Approved execution sequence

Use one tracker and continue the existing P0–P8 programme:

- **P0:** recover and audit the existing Solar implementation and current branch.
- **P1:** reconcile the shared EmpireOS/EmpireDB architecture and Solar product contract.
- **P2:** verify acquisition sources, permissions, geographic coverage and demand evidence.
- **P3:** verify buyer/installer identities, capabilities, service areas, agreements and matching rules.
- **P4:** build evidence-backed property/site opportunity intelligence and feasibility/economics.
- **P5:** redesign the Solar product surfaces using the current canonical Empire AI brand and approved design references.
- **P6:** connect governed commercial workflows and project lifecycle tracking.
- **P7:** prove the first pilot with real acquisition-cost, conversion, fulfilment and revenue evidence.
- **P8:** expand to additional countries only where source permissions, coverage, economics and delivery capability are verified.

The audit precedes redesign. Preserve all existing work. No live distribution, marketing, external contact, migration, deployment or production activation without the required explicit approvals.


## 11. Current public Solar page source audit (PR branch read-only)

The current public Solar page is **not** a dedicated `solar/page.tsx`. It is served through the shared dynamic industry route:

- `apps/empire-public-site/src/app/industries/[slug]/page.tsx` — blob SHA `cc6a99b24168d92874d56d137dd10676d47175bc`.
- `apps/empire-public-site/src/lib/industry-pages.ts` — blob SHA `351fe630bd5d21f2449cd00d77699915b56c20d1`.
- `apps/empire-public-site/src/components/IndustryIntelligencePage.tsx` — blob SHA `1b13d435f8c0c7616c173a0d5ad108baf730fce3`.
- `apps/empire-public-site/src/lib/industry-buying-editorial.ts` — blob SHA `5f1c7f35b747dbb83d1863e079b440b34b61d345`.

### Existing Solar page content

The current Solar data record already defines:

- **Eyebrow:** SOLAR & ENERGY INTELLIGENCE.
- **Headline:** “See solar opportunity before it becomes obvious.”
- **Positioning:** market signals, property triggers and commercial intelligence for solar growth.
- **Summary:** join installer coverage, permitting, property signals, weather events, market demand and commercial evidence into one decision layer; explicitly “not another lead list”.
- **Signal layers:** installer/territory coverage; permit/project activity; property suitability; weather/replacement triggers; commercial expansion; search and buyer-intent movement.
- **Decision questions:** strengthening demand; under-served territories; property/permit precursors; installer capacity; 6–24 month demand shifts.
- **Listed product applications:** solar territory intelligence; property solar opportunity maps; installer intelligence; permit-trigger alerts; commercial solar opportunity feeds.
- **Forecast topics:** 30/90-day operational demand; 6/12/18/24-month market direction; trend acceleration/structural breaks; channel, pricing and competitive change.
- **Connected pages:** HVAC and Property intelligence.

The page metadata describes **Solar Demand & Referral Qualification** and explicitly distinguishes organic clicks, accepted leads and paid referrals.

### Existing page structure and design treatment

The shared `IndustryIntelligencePage` renders:

1. A branded industry-intelligence navigation and hero.
2. A generic circular “market intelligence” visual with SIGNALS / FORECAST / BUYERS / SEARCH / MARKET / EVIDENCE labels.
3. The Solar summary.
4. A six-card evidence/signal layer grid.
5. Decision questions and forecast-horizon content.
6. Listed data-product cards and a current-catalogue/pricing qualification note.
7. Solar-specific buyer/publisher editorial.
8. Connected-intelligence links and a nonbinding proposal CTA.

This is a useful existing marketing and education surface, but it is still a shared template. It is not a live Solar command centre, interactive property/territory map, verified demand inventory, installer-capacity database or operational project pipeline. The text itself warns that listed applications are not all necessarily available to purchase; the current catalogue must be checked.

### Existing Solar buyer/publisher education to preserve

The Solar editorial in `industry-buying-editorial.ts` already establishes critical commercial truth boundaries:

- Solar referrals become revenue only when the buyer accepts the contractual outcome.
- Installer coverage is jurisdiction- and territory-specific; UK postcodes, US states/ZIP/utilities and Australian state/network coverage cannot be assumed interchangeable.
- Public programme pages do not prove Empire AI's accepted payout, signed rate or settled commission.
- A website visit is not a paid click unless a specific PPC agreement defines that event.
- Accepted enquiry, booked consultation and completed installation are separate events with different economics.
- Consent must exist before onward customer-data sharing.
- Buyer capacity, source restrictions, exclusions, settlement terms, cancellations and reversals require evidence.
- Commercial referral/affiliate relationships must be disclosed; no premature forms, redirects or payment claims.
- The existing page does not enable affiliate clickout or homeowner data transfer.

These controls are foundational content, not copy to remove during redesign.

### Design audit implications

- Do not rebuild the shared industry page or duplicate its content without first deciding which information belongs on the public product page versus the authenticated Founder Console.
- A dedicated Solar experience should expose only capabilities supported by the underlying data/workflows. A concept, forecast horizon, product label or marketing illustration must not appear as a live verified capability.
- Keep the public-facing buyer/publisher education and contractual distinctions.
- Connect the public surface to existing Opportunity Map, Search Fabric, source intelligence, buyer readiness, CRM and commercial workflow owners rather than inventing new subsystems.
- The internal Founder Console Solar UI from the separate owner-review branch is a different surface and must not be confused with the public `/industries/solar` route.
- The old Founder Console source has a hard-coded “VERIFIED SOURCE PROOF” label and renders `quality_confidence` as a percentage. Before reuse, verify the backing API's exact proof semantics and make status/confidence labels evidence-derived rather than unconditional.
- Forecast claims require actual calibrated forecast outputs and freshness/evaluation evidence; static horizon labels are not proof of an operational forecast.

**P0 audit finding:** the public Solar page and Solar-specific buyer editorial already exist in the current PR branch. The redesign should be an evidence-led extension of this existing surface, not a replacement website or another Solar platform.


## 12. Canonical brand reconciliation — explicit design blocker

The current PR branch contains `apps/empire-public-site/BRAND_SYSTEM.md` (blob SHA `3b7bea009d36f4a95193f7959f6a061b70aa2431`). It specifies:

- Empire Night `#020817`, Deep Infrastructure `#06112C`;
- Cobalt `#2563EB`, Signal Blue `#4F8CFF`, Intelligence Blue `#60A5FA`, Signal Cyan `#22D3EE`;
- Ice `#EAF6FF`, Primary White `#F8FBFF`;
- primary assets `public/brand/empire-mark.svg`, `empire-logo.svg`, `empire-mark-mono.svg` and `src/app/icon.svg`.

However, the current shared `IndustryIntelligencePage.tsx` uses a different visual treatment: lime `#7CFF00`, cyan `#00E5FF`, a literal “E” tile instead of the horizontal logo lockup, and lime/cyan gradients. The founder-provided saved Empire AI logo reference in ChatGPT also depicts a distinct blue/cyan angular peak/orbital mark and wordmark. The saved reference, the repository brand system and the current shared page therefore need explicit source-of-truth reconciliation; do not assume they are interchangeable.

The previous Solar + Commercial V2 design was explicitly rejected for its old branding. Do not reuse it. Before changing the public Solar UI:

1. Recover and verify the exact founder-approved canonical brand contract and asset hashes.
2. Resolve any discrepancy between the saved logo reference and repository `BRAND_SYSTEM.md`.
3. Use the approved logo assets and token palette in the Solar design.
4. Compare actual desktop/mobile renders against the approved reference.
5. Keep changes Solar-scoped unless the founder separately authorises a wider shared-template brand correction.

**Design hold:** brand source is not yet independently reconciled; no visual redesign code has been changed in this checkpoint.
