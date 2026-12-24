# Empire AI — Predictive Cloud / Predictive Revenue OS Blueprint v6

Date: 2026-09-17
Status: CANONICAL CURRENT ROADMAP
Supersedes blueprint_v5.md for current architecture decisions. v5 is retained as history only.

## Mission
Build **Predictive Cloud** as the governed intelligence and decision layer inside EmpireOS, with **Predictive Revenue** as its commercial engine. Empire must observe real-world and business signals, explain current state, predict economically relevant future states, detect opportunity and risk, evaluate uncertainty and expected economics, propose the next best decision, govern execution, verify outcomes, learn from prediction error, and compound that learning through Astra and Economic Memory.

## Build Principle
QUALITY → FIRST REVENUE → PROVE ECONOMICS → CAPTURE OUTCOMES → IMPROVE PREDICTIONS → AUTOMATE → SCALE.

## Predictive Cloud Strategic Lock

**Predictive Cloud is the umbrella intelligence architecture. Predictive Revenue is the commercial core inside it.**

Canonical hierarchy:

**Empire AI → EmpireOS → Predictive Cloud → Predictive Revenue + Market/Demand + Customer/Buyer + Conversion/Growth + Search/Attention/Recommendation + Operational/Fulfilment + Physical/Spatial + Risk/Resilience + Capital/Portfolio + Opportunity + Digital Twin/Scenario + Quantitative/Decision Intelligence + Economic Memory.**

Predictive Cloud must answer more than "what revenue will happen?" It must also answer what changed, why, what is likely next, where opportunity or risk is emerging, which constraint matters, what information is worth acquiring, what action has the strongest expected economics, what actually happened, and what the system should learn.

Canonical architecture: `docs/PREDICTIVE_CLOUD_ARCHITECTURE.md`.

Truth boundary: OBSERVED ≠ INFERRED ≠ FORECAST ≠ SCENARIO ≠ VERIFIED OUTCOME. No score, model, recommendation or simulation creates commercial intent, execution authority, payment or revenue.

## Global Growth Strategic Lock
Empire is a global Predictive Cloud intelligence company with Predictive Revenue as its commercial engine and revenue infrastructure layer. Global architecture is mandatory; market entry remains sequential, jurisdiction-aware and evidence-first.

Canonical strategy documents:
- docs/EMPIRE_MASTER_ARCHITECTURE.md — canonical top-level business/system architecture and autonomous operating-loop reference.
- docs/PREDICTIVE_CLOUD_ARCHITECTURE.md — canonical umbrella for Predictive Revenue, data/decision intelligence, Digital Twin, Quant, risk, capital, opportunity and learning.
- docs/AUTONOMOUS_PREDICTIVE_CLOUD_REVENUE_LOOP.md — canonical self-operating loop: sensors → opportunities → research/build/GTM → verified outcomes → learning, with governed authority.
- docs/EMPIRE_MASTER_ARCHITECTURE.txt — canonical plain-text map of the complete business and system architecture.
- docs/GLOBAL_OPPORTUNITY_GROWTH_DOCTRINE.md — Global Opportunity Graph, Opportunity Foundry, Market Entry OS, Buyer/Distribution/Pricing Intelligence, Productization, Economic Memory, Astra portfolio growth and anti-drift rules.
- docs/FOUNDER_CONSOLE_OPERATING_SPEC.md — Founder Console as the top-level truth/operating surface.
- docs/history/VULTR_BILLION_SCALE_ANALYSIS_RECOVERED_2026-09-20.txt — recovered historical strategy evidence only; old numbers/forecasts are not current truth.

Global growth loop:
SIGNALS → OPPORTUNITY GRAPH → OPPORTUNITY FOUNDRY → MARKET ENTRY → EXPERIMENT → VALIDATION → DISTRIBUTION/GTM → BUYER NETWORK → PAYMENT/FULFILMENT → RECOGNIZED REVENUE → REALIZED GP → ECONOMIC MEMORY → ATHENA → NEXT OPPORTUNITY.


## Canonical Architecture Decisions
- Truth/data plane: EmpireDB PostgreSQL is the canonical production business-data store. `EMPIRE_DATA_BACKEND=empiredb` is the active runtime authority. Historical Supabase project `owbeinlfcfdtwcwrttjy` is legacy/recovery evidence only and must not become a silent production fallback. EmpireOS business modules converge on the vendor-neutral Empire Data Fabric boundary. SQLite remains legacy/cache only.
- Central intelligence and command authority: ATHENA. Existing Astra Executive/observer/board components are preserved as bounded implementation under ATHENA; they are not a competing command authority. Deterministic/local first; premium AI only when economically justified.
- Execution bus: remain OBSERVE until explicit promotion approval.
- Public domain: `empire-ai.co.uk` through Cloudflare Tunnel `Empire-AI`.
- Public gateway: read-only, governed, no settlement/allocation/activation mutation endpoints.
- Agent Web: WebMCP + MCP + A2A share one capability catalogue and governance model.
- Operations connector: Empire Ops MCP is the canonical server-native control connector for EmpireOS. ChatGPT, Hermes, Founder Console and other AI/operator surfaces are clients of Empire Ops rather than infrastructure dependencies. Desktop Commander is retained only as bootstrap/emergency fallback. External connector quotas must never be allowed to stop core EmpireOS operations.
- Current payment rail: USDT on BNB Smart Chain. Solana/USDC/Phantom/Anchor settlement is retired from active architecture.
- Buyer/payment truth: only independently verified commercial evidence counts as actual revenue.
- Outbound: governed approvals, idempotency, DNC/opt-out/compliance controls.
- Voice: Vonage transport + self-hosted Empire Voice Lab (local STT, Decision Judge, local TTS) + Conversation OS; external voice vendors are not canonical dependencies.

## Current Live State
- Domain/tunnel restored and reboot-persistent.
- Public Agent Web health, A2A Agent Card and WebMCP manifest live.
- Canonical market intelligence reads are EmpireDB-backed through the governed data boundary; public surfaces remain aggregated/public-safe.
- `market.search`, aggregate `opportunity.search`, and revenue-backed SEO keyword intelligence execute live.
- AEO/GEO/citation evidence adapter ✅ local/tested: only observed citation/mention evidence is counted, missing evidence remains unknown, and no fabricated visibility score or ranking is emitted. Production observation ingestion remains gated.
- Astra bootstrap is deterministic/plan-only.
- Autonomous execution service remains OBSERVE.
- BSC payment verification, buyer-payment evidence binding, and separated payment
  proposal/human-approval/verifier roles are deployed fail-closed in canonical Supabase.
- BSC smart-contract escrow database rail is deployed fail-closed; contract mainnet deployment remains gated by external review and production roles.
- Empire Intelligence Fabric schema is being built as the shared temporal/provenance graph across intelligence domains.
- Protected untracked `recovery/` and `toop` remain untouched.
- Empire Ops MCP v0.2.0 foundation is in-repo with audited repo/file operations, allowlisted checks, protected-path enforcement, bearer-token support, founder-directive ingest, acquisition controls and privileged-helper mediated service control. Direct ChatGPT/custom-client registration is transport/client work; it is not allowed to become a dependency of the operating system itself.
- Empire Data Cloud foundation is under active isolated build: sovereign PostgreSQL-first data plane, private-first API/control plane, tenant/security contracts, HA/backup/PITR readiness, migration discovery and parallel engineering orchestration. No Data Cloud foundation code has production DB authority or canonical cutover authority by default.

## Autonomous Operating Model — ACTIVE

Autonomy is not a distant phase. EmpireOS should continuously advance safe,
reversible work without waiting for the founder to manually move each module.

Current autonomous spine:
SENSOR MESH → INTELLIGENCE FABRIC → OPPORTUNITY RADAR → BOUNDED OPPORTUNITY
RESEARCH → OPPORTUNITY FACTORY → PREDICTIVE CLOUD / QUANT → ASTRA → AI
RESEARCH/PLAN/BUILD → GTM/CONVERSATION → PAYMENT/FULFILMENT → VERIFIED OUTCOME
→ ECONOMIC MEMORY → NEXT OPPORTUNITY.

Current implementation state:
- Opportunity Radar aggregation ✅ coded;
- bounded Opportunity Research via Search Fabric ✅ coded;
- Astra allow-listed Radar → Research refresh ✅ coded;
- 15-minute Opportunity Radar systemd-user packaging ✅ staged;
- live EmpireOS pull/tests/runtime activation ⏳ pending;
- research evidence → Opportunity Factory normalized readiness ⏳ active next slice;
- Founder Console opportunity-radar surface ⏳ pending;
- broader sensor ingestion (storm, permit/property, Search recommendation,
  private capital, corporate/government/legal nodes) into Radar ⏳ pending.

Safe internal research/analysis/planning may run automatically. External
commercial actions remain within standing authority and canonical gates.

## Cross-Phase Intelligence Fabric — ACTIVE FOUNDATION
The Empire Intelligence Fabric is the shared substrate beneath all intelligence domains. It is not a replacement roadmap phase and does not move the CURRENT marker away from Phase 3F.

Core graph objects:
- canonical companies and people; employment and buying roles; verified contact points
- provenance-backed temporal facts with first/last seen and validity windows
- market, buyer, intent, opportunity, revenue, competitive, pricing, search, AEO/GEO, conversation, risk and governance signals
- TAM segments for software/MRR, high-ticket, managed services, white-label, enterprise and escrow/payment fit
- versioned Omega/Astra scores with confidence, feature evidence and explanations
- offer-fit and expected-value scoring per company
- commercial outcomes for calibration, causal learning and future Digital Twin simulation

Operating rule: intelligence records remain intelligence until a governed qualification step promotes them into CRM/outbound. No crawler, score or model may self-create buyer activation, outreach or settlement.

Moat direction: temporal graph + source provenance + signal fusion + commercial outcomes + causal models + execution history. Every future intelligence engine must read/write through this shared substrate rather than create isolated data silos.

Data Plane V1 ✅ local/tested foundation: canonical architecture now defines immutable raw evidence, versioned data contracts, lineage/replay, quality/freshness, point-in-time features, analytical/search/geospatial serving and measured activation gates for object storage, Kafka/Redpanda, ClickHouse, dedicated search/graph and multi-region. The mounted `/v1/data-plane/*` surface is OBSERVE/dry-run only and cannot deploy, provision, migrate or replay production data.

Competitive design target — business-web search plus closed-loop intelligence:
- crawl/index primary business websites directly at internet scale; retain source text and change history
- natural-language ICP, exact-phrase and domain-lookalike search across the company universe
- multilingual company discovery, technographics, domain health and open-web decision-maker discovery
- count-before-materialize queries, exclusions/suppression and confidence floors before CRM promotion
- agent-native API/MCP/SDK access, but all mutation remains governed
- exceed discovery-only platforms with temporal signal sequences, buying-committee reconstruction, multi-offer fit, expected deal value, next-best-action, payment/revenue truth, outcome-conditioned memory and causal learning
- learn from Empire-specific wins/losses/fulfilment/churn/revenue so ranking optimizes for probability of profitable Empire outcomes, not generic ICP similarity alone

## Founder Execution Lock — 2026-09-20
This section is the current operating order. It overrides local enthusiasm for side projects without deleting valid roadmap work.

### Priority 1 — Prove the commercial loop
Goal: complete one genuine buyer -> reply/conversation -> terms -> verified capacity/order -> USDT/BSC payment -> fulfilment -> recognized revenue -> outcome feedback loop.
Current work:
- keep real acquisition, qualification, buyer review materialization and governed email running;
- improve decision-maker/contact recovery;
- move genuine replies through the canonical closer/terms/payment path;
- preserve the existing outbound cap and approval boundaries unless the founder explicitly expands authority.
Exit condition: one fully verified commercial loop with recognized revenue and outcome evidence.

### Priority 2 — Build the Intelligence Fabric into sellable products
Goal: turn Empire's sensors, historical assets and external datasets into proprietary intelligence products rather than a lead-scraping identity.

New first-class intelligence layers:
- Geo & Locale Intelligence ✅ live foundation: every acquired business/signal carries a conservative locale identity covering country, region/state, metro/city, IANA timezone, timezone candidates, language basis, outreach language, currency, calling code, measurement/date/number conventions where known. Country/timezone uses ISO/tzdata evidence; language is never guessed in multilingual/ambiguous markets. Unknown stays UNKNOWN. The adaptive acquisition scheduler now balances exploration across the US, UK, Canada, Australia, Ireland, New Zealand, Germany, France, Spain, Italy, Netherlands, Belgium and Portugal; governed first-touch and follow-up proposal timing uses recipient-local weekday/business-hour windows. Non-English automated follow-up remains fail-closed until localized copy is explicitly supported.
- Volumetric Intelligence: evidence-backed 3D/spatial understanding of properties, sites, assets, terrain and physical environments from sources such as satellite/drone imagery, LiDAR, depth maps, photogrammetry and digital-twin geometry.
- Natural Physical Intelligence: evidence-backed reasoning over real-world physical state and consequence including storm damage, roof/material condition, thermal loss, HVAC load, flood exposure, structural load, solar exposure, motion and degradation.
- These layers feed the shared Intelligence Fabric, Predictive Cloud, Digital Twin and Opportunity Foundry; they do not create commercial truth or execution authority.
- Missing measurements remain UNKNOWN. Modeled physical opportunities remain explicitly modeled_only until verified by observed evidence/outcomes.

Current work:
- Intelligence Nodes: Home Services, Solar & Energy, HVAC & Climate Services, Property, Market Intent, Corporate Change, Private Capital & Roll-Up, Government Spend, Healthcare Growth, Compliance/Risk, Legal & Mass Tort;
- Incubation node: Oil & Gas / Energy Infrastructure Intelligence. Reuse Permit, Property, Industrial, Satellite/Volumetric, Corporate Change and Market Intelligence foundations; remain read-only/research until source rights, canonical asset/operator identity, buyer demand, compliance, fulfilment and economics are validated;
- canonical entity/evidence reconciliation and temporal provenance;
- recover the existing Legal/Mass Tort firm dataset into canonical truth without promoting dry-run candidates blindly;
- define read-only product contracts for market maps, directories, opportunity feeds, trigger alerts, territory intelligence and buyer intelligence.
Exit condition: each priority node has canonical inputs, provenance, a stable product contract and a read-only API/export surface.

### Priority 3 — Founder Console / operating visibility
Goal: make the business operable from one truth surface rather than from logs, shells and scattered dashboards.
Current work:
- node/source health;
- commercial funnel from acquisition through recognized revenue;
- unresolved enrichment and buyer-readiness queues;
- agent/coder/swarm health;
- sellable data-product inventory and opportunity counts.
Exit condition: founder can see what is working, what is blocked, what is producing opportunities and what requires a genuine founder decision.

### Explicitly parked until the above moves
Vonage/live calling, broad authority expansion, public content auto-publishing, GPU video infrastructure, A2A commercial execution, new payment rails, speculative model/provider expansion and unrelated product experiments remain backlog work unless they directly unblock Priority 1-3.

### Parallel-work rule
Parallel coders may work only on isolated slices that advance Priority 1-3. They must not create a new roadmap branch, duplicate an existing subsystem, expand external authority, or turn prototype/dry-run data into production truth.

## Founder Revenue Strike — 30 / 60 / 90 Day Execution

### Next 30 days — prove revenue
- Prioritize trigger-backed accounts over broad cold volume.
- Use the canonical Storm Leads Multiplier for Roofing, Restoration, HVAC and adjacent emergency-service markets.
- Require real company, niche, market and evidence context before outbound.
- Improve decision-maker/contact recovery and attach an Opportunity Brief where real evidence exists.
- Activate the premium public site, Trust Center and governed sitemap recovery.
- Keep Founder Console focused on the current blocker: buyer conversation.
- No placeholder personalization, synthetic proof, or forecast-as-revenue.

Exit: one genuine commercial conversation -> agreed terms -> verified payment -> fulfilment -> recognized revenue -> outcome evidence.

### Days 31-60 — productize intelligence
- Ship sellable Node products: territory intelligence, trigger alerts, market maps, opportunity feeds and buyer intelligence.
- Launch premium Property, Private Capital, Solar, HVAC, Roofing and Legal/Mass Tort intelligence surfaces.
- Activate 30/90-day plus 6/12/18/24-month forecast and market-regime read models.
- Reconnect Search/AEO/GEO to the canonical Search Intelligence layer.
- Prepare Deal Room agreement/signature lifecycle and forecast-vs-actual learning.

### Days 61-90 — compound distribution
- Scale only niches, metros and offers with verified conversation/payment/GP evidence.
- Publish/index quality-approved intelligence pages and node-derived reports.
- Grow GEO/AI citation visibility and first-party search-to-revenue attribution.
- Turn genuine customer outcomes into proof packs/case studies.
- Expand Private Capital sponsor/portfolio/add-on intelligence and cross-node opportunity graphs.
- Keep Jev in shadow/evaluation until labelled evidence clears readiness thresholds.

### Revenue Strike rule
New work must improve one of: buyer conversations, close/payment/fulfilment probability, sellable intelligence, trust/distribution, or Founder decision quality.

### Revenue Pulse — RESTORATION ACTIVE
Revenue Pulse is a core operating layer, not a standalone legacy dashboard. The original Command Tower mission was storm/weather trigger -> property/commercial target -> evidence intelligence -> partner/closer payload -> revenue HUD.

Canonical V3 must now unify:
- storm opportunity pulse and Storm Leads Multiplier;
- revenue and pipeline velocity;
- trigger -> qualified buyer -> conversation -> terms -> payment -> fulfilment conversion;
- recognized revenue and realized GP only from verified truth;
- Node-level commercial pulse;
- forecast-vs-actual and regime-change visibility;
- current highest-priority revenue blocker;
- Founder Console readout and Astra learning.

The old standalone Supabase project, legacy SQLite delivery path and forecast-as-revenue behaviour remain retired. Revenue Pulse must consume current canonical Supabase truth and preserve OBSERVE/governed authority.

### Search Growth Product Suite — ACTIVE BUILD
Empire Search Intelligence is now being productized into sellable SEO/AEO/GEO products rather than remaining only an internal engine.

Organic + AI Recommendation Intelligence status:
- evidence contract and deterministic analysis: CODED;
- OBSERVE preview API: CODED;
- sellable product contract: CODED;
- Blueprint/Search Intelligence documentation: CODED;
- focused EmpireOS runtime tests: PENDING;
- real AI-answer observation adapters: PENDING;
- canonical observation history: PENDING;
- Search Command Centre / Founder Console surface: PENDING;
- commercial pricing and first real customer proof: PENDING.

The product must distinguish organic ranking evidence, AI answer presence, citation,
explicit recommendation and recognized-revenue attribution. It must never infer
hidden model preference, claim unobserved market share, or guarantee recommendation.

Initial product contracts:
- Technical Search Audit;
- SERP Intelligence API — monetised via API usage, prepaid credits, subscriptions, agency/reseller wholesale, white-label licensing and enterprise data/API contracts;
- Search Opportunity Map;
- Content Decay & Cannibalisation Monitor;
- Authority & Backlink Intelligence;
- AEO / GEO AI Visibility;
- Organic + AI Recommendation Intelligence — organic discovery + observed AI answer/citation/recommendation presence, competitor recommendation gaps and evidence-backed search-to-revenue attribution; no recommendation guarantees or inferred market share;
- Competitor Search Gap;
- Search Growth Command.

Product rules:
- canonical Search Intelligence remains the source of truth;
- unknown metrics stay unknown;
- no invented keyword volume, rankings, authority, citations, traffic or revenue;
- products expose readiness before production Search DB / GSC activation;
- open-source components may be reused only through license-aware adapters/patterns;
- paid third-party SEO providers remain optional adapters, not canonical dependencies.

Open-source intake currently includes OpenSEO, SEOnaut, SerpBear, Unlighthouse, Google Lighthouse, SiteOne Crawler, All-In-One Free SEO Tool and GPT Researcher. Empire Web Intelligence Crawler remains canonical. Firecrawl AGPL core is reference-only and is not adopted as a runtime or service dependency.

## Trust, Reputation & Proof Layer — ACTIVE DESIGN
Empire is new, so trust must be earned from verifiable evidence rather than claimed through vanity badges.

Trust architecture:
- internal Trust Readiness Score for operator guidance only;
- public Trust Center exposes verified claims and source evidence, not a self-awarded numeric rating;
- company/founder identity transparency and clear contact paths;
- domain/email authentication evidence;
- security/privacy posture and data-handling explanations;
- clear commercial terms, signed-agreement integrity and exact counterparty binding;
- independently verified payment, fulfilment and outcome evidence;
- genuine customer references, reviews and case studies only after observed outcomes;
- complaint/opt-out/incident-response history and remediation;
- uptime/service-health and audit/history evidence where available.

Operating rules:
- unknown trust evidence remains unknown;
- failed controls cannot be hidden by unrelated positive signals;
- testimonials, case studies, customer counts, savings, ROI and ratings must never be fabricated;
- trust evidence should be timestamped, provenance-backed and refreshable;
- public proof packs should link claims to evidence without exposing private buyer data;
- Documenso-signed agreements, verified BSC payment evidence and delivery/outcome records become high-value trust signals when genuinely observed.

Trust is cross-cutting across Priority 1-3: it should improve reply/conversion performance, increase the value of Intelligence products and become visible in Founder Console.

## Cross-Node Predictive Market Intelligence — ACTIVE DESIGN
Empire must forecast markets, not only detect current opportunity.

Required horizons:
- near-term: 30/90 days for operational demand and trigger timing;
- strategic: 6, 12, 18 and 24 months for market demand, buyer capacity, competitive intensity, pricing pressure, channel change and product opportunity.

Required outputs:
- baseline / upside / downside forecast ranges with confidence and evidence;
- trend velocity, acceleration/deceleration and structural-break detection;
- market-regime classification: expansion, saturation, consolidation, disruption, regulatory shift, channel shift or unknown;
- industry operating-model intelligence: how the niche is sold, bought, fulfilled and marketed today;
- future operating-model hypotheses: what is likely to become automated, agentic, embedded, marketplace-driven or data/API-driven;
- leading-indicator graph showing which observable signals precede demand, buyer spend, capacity, churn, pricing or conversion changes;
- forecast-vs-actual calibration so Omega/Astra learn from realized outcomes rather than preserving stale forecasts.

Forecasts are never actual revenue. Unknown inputs remain unknown; scenario output remains separate from probabilistic forecast output.

## Empire Deal Room & Signature Layer — ACTIVE DESIGN
One governed commercial backbone will support human clients and future A2A counterparties:

DISCOVERY -> QUOTE -> NEGOTIATION -> APPROVED TERMS -> AGREEMENT -> SIGNATURE -> BUYER ACTIVATION -> PAYMENT -> FULFILMENT -> REVENUE TRUTH.

Design:
- versioned commercial term sheets and agreement templates;
- evidence-linked offer, price, scope, territory, capacity and expiry;
- Documenso adapter for envelope creation, recipient routing, embedded signing and signed-status webhooks;
- signed agreement stored as evidence, never inferred from negotiation state;
- webhook verification/idempotency and exact counterparty binding;
- A2A negotiations may prepare a deal package but cannot sign on behalf of a human/company or create binding commitment without the configured approval authority;
- signed agreement alone does not equal payment or recognized revenue.

Provider activation, sending a binding agreement, or accepting binding terms remains a genuine founder/commercial authority gate.

## Phase Roadmap

### Phase 0 — Foundation ✅
EmpireOS core, canonical identity, Supabase truth, security controls, execution bus, observability, GitHub/deployment discipline, Cloudflare public gateway.

### Phase 1 — Signal + Acquisition ✅ / Expanding
Satellite Sniper, Storm Tracker, Warehouse Sniper, Market Scanner, Reddit/community intelligence, permits/weather/public data, Source Mesh, OpportunitySignal, entity resolution, quality/provenance, canonical prospect acquisition.

### Phase 2 — Commercial Control Plane ✅
Commercial products, buyer records/capacity, commercial events, fulfilment, idempotency, approval gates, buyer evidence, atomic allocation, activation gate, locked GTM RPCs.

### Phase 3 — First Revenue — IMPLEMENTATION FROZEN / PRODUCTION PROOF GATES CARRIED FORWARD
3A Qualification ✅
3B Market materialization ✅ mostly
3C Canonical acquisition ✅
3D Buyer matching/allocation ✅
3E Governed outbound ✅ implementation complete; production Resend/runtime/webhook path active with real delivery evidence
3F Outcome feedback ✅ implementation complete; production revenue/outcome proof gates carried forward

Phase 3 no longer blocks later engineering. Its remaining finish line is one genuine governed buyer → agreement → verified payment → delivery → outcome → recognized revenue loop. As of 2026-09-21, production contains 23 approved outreach-ready buyer reviews and 20 governed outbound intents: 15 provider-confirmed delivered, 1 suppressed, 1 failed and 3 cancelled. One canonical reply has been observed and is classified as an unsubscribe; it is not a buyer conversation. No positive/question/objection commercial reply, commercial terms review, verified buyer capacity, BSC USDT payment request/evidence, fulfilment order, commercial outcome, recognized revenue or realized GP has yet been observed. That proof remains mandatory before expanding consequential commercial authority.
First-revenue proof readiness ✅ local/tested: `/v1/first-revenue/readiness/preview` now evaluates the exact evidence chain for verified buyer identity + terms + human approval + approved outbound intent + send/delivery + agreement + verified USDT/BSC payment + fulfilment + outcome + recognized revenue. It is preview-only and never sends, charges, fulfils or recognizes revenue itself.

Phase 3E deliverables:
- Buyer discovery from real businesses, not placeholder/public-data pseudo-buyers. Canonical buyer discovery includes business-web evidence, structured Person extraction, decision-maker authority ranking, current-role reconciliation, personhood-quality guards, domain-integrity checks, offer-fit routing, provenance-aware decision-maker-bound contact evidence, hard-bounded batch site review, separate review-ready/outreach-ready contact gates, recent exact public-record/press-release contact provenance, and governed candidate review. First-party people-page probing now includes bounded common team/about/contact paths. Fifteen genuine buyer email intents have progressed through governed approval, Resend send and provider-confirmed delivery. A live audit found that several later intents lost company/niche/metro context and degraded to placeholder copy; GTM now hydrates missing context from the canonical prospect and fails closed rather than proposing placeholder personalization. Follow-up proposals now use recipient-local business windows and keep non-English automation fail-closed until localized copy is supported.
- Buyer-discovery website evidence now shares the first-party rule with Lead Scoring/Search Fabric: directory/social platform URLs contribute no website score, cannot seed generated work-email patterns, and are never probed as company sites. Accepted `identity_or_direct` acquisition evidence can provide a provenance-preserving first-party website fallback without mutating the canonical prospect row, and canonical first-party evidence wins when present. Public decision-maker evidence is separately fail-closed: official-site role evidence may stand alone, otherwise two independent business-correlated sources must agree on the same person/authority; this never creates contact/outreach authority by itself. An OBSERVE-only buyer-readiness dossier now combines company, decision-maker/contact and existing commercial-activation gates into ordered blockers. All Star Roofing currently reaches corroborated Terry Paris/Owner but remains blocked on a verified person-bound contact, then buyer-record creation. ✅ local/tested
- Governed Resend outbound with approval, idempotency, opt-out and postal-footer compliance. Canonical DB layer + fail-closed Resend provider adapter + dedicated sender transport are live/tested. Outbound Governor policy engine now automates evidence/compliance decisions across OBSERVE, ASSIST and explicitly enabled GUARDED_EXECUTE modes while preserving role-separated approval/send boundaries.
- Outreach Intelligence v1 ✅ local/tested: OBSERVE-only account packets now combine fresh evidence-backed triggers, buyer/corridor context, Predictive Revenue economics, verified channel paths, buying-committee evidence, warm-intro options, sequence fatigue/cooldown, proof packs, deliverability review, message constraints, reply routing and attribution. Predictions cannot be represented as actual revenue; no send/SMS/call/booking/CRM/buyer-activation authority is introduced.
- Reply/provider lifecycle capture. Signed-webhook normalization + per-intent reply alias + exact-sender binding + deterministic reply classification + provider delivery/bounce/complaint/open/click capture are local/tested. Three forward-only DB hardening migrations, reply-ingest credentials, service routing and live webhook enablement remain the final activation work.
- New Supabase-backed AI Closer; legacy SQLite closer execution is retired from active flow. Canonical case/recommendation/human-advance state machine + separated observer/planner/approver runtime identities + OBSERVE-only closer worker are local/tested; canonical migration/credential/service activation remains gated.
- Commercial proposal states without fabricated prices or fake settlement.
- Buyer activation only after verified commercial evidence.
- USDT/BSC payment request + independent on-chain verification.
- First genuine paid buyer recorded as actual revenue in Supabase.

Phase 3F deliverables:
- Append-only delivery outcome, conversion and buyer-satisfaction evidence. ✅ local/tested
- Evidence-derived actual revenue, cost and gross profit from verified BSC direct payment or released escrow only. ✅ local/tested
- Exact approved USD price ↔ USDT settlement invariant; overpayment is not silently counted as revenue. ✅ local/tested
- Canonical feedback projection + Python adapter for Omega/revenue intelligence and Astra priorities. ✅ local/tested
- Hard commercial figures scorecard: actual revenue/cost/gross profit/margin, conversion, buyer satisfaction and buyer/niche profitability via a dedicated read-only role. ✅ local/tested
- OBSERVE-first bounded revenue-recognition worker + systemd timer. ✅ local/tested
- Canonical Lead Intelligence convergence: both lead intake compatibility URLs now feed canonical prospects; evidence-preserving read projection over prospects → acquisition provenance → identity → Intelligence Fabric → qualification is local/tested with a dedicated SELECT-only role. ✅ local/tested
- Read-only canonical-vs-legacy parity engine/CLI is local/tested; it uses only the dedicated Lead Intelligence DSN plus SQLite mode=ro, reports ambiguity/mismatches without reconciling or mutating data. ✅ local/tested
- Lead Intelligence SELECT-only reader role migration is applied in canonical Supabase; runtime credential activation remains gated. Production inspection found 29,807 prospects, 12,184 active identity links, 1,177 qualifications, 466 prospects with both identity + qualification, and only 1 acquisition-ledger row; legacy SQLite crm_leads/lane_leads are empty.
- Intelligence Materializer planner + dedicated append-only writer contract are local/tested: observed prospect facts plus evidence-aware v2 qualification scores (legacy v1 compatibility only), deterministic evidence hashes, v2 confidence sourced from persisted evidence_confidence, unknown dimensions preserved, INSERT-only facts/scores, and no unrelated commercial authority. ✅ local/tested
- Intelligence Materializer schema/role migrations are active in canonical Supabase. One explicitly approved All Star Roofing proof materialized four canonical prospect facts plus one v2 qualification score; runtime credential activation and any bulk historical materialization remain gated. ✅ bounded production proof
- Lead Scoring v2 evidence-aware qualification is local/tested: missing evidence remains unknown instead of zero, directory/social profile URLs cannot count as first-party website evidence, quality and evidence confidence are separated, and low-confidence records become insufficient_evidence. Corrected read-only production inspection shows all 466 identity+qualification prospects still require first-party enrichment: all 466 populated website fields are directory/platform URLs, 164 have phone evidence, none has a first-party website candidate, and the maximum currently observable completeness is 30. ✅ local/tested
- Lead Scoring v2 schema is active in canonical Supabase. One explicitly approved bounded All Star Roofing v2 qualification now coexists with its unchanged v1 row. Buyer allocation now prefers v2 with v1 fallback, independently enforces the v2 evidence-confidence floor, and requires active canonical identity/entity agreement before allocation planning; allocation execution and bulk v2 writes remain gated. ✅ local/tested consumer cutover
- Evidence Enrichment Planner is local/tested: converts v2 confidence gaps into bounded first-party evidence targets, counts only scorer-consumed fields, treats projections as upper bounds, and never performs network work or mutation. ✅ local/tested
- Bounded real-web enrichment execution remains separate from planning; evidence must pass canonical acquisition/Search Fabric discovery + identity guard + site-probe checks before v2 can count it.
- Evidence-backed singleton identity planning is local/tested and fail-closed; it does not relax the bulk duplicate resolver. All Star Roofing (Austin) satisfied accepted direct acquisition provenance + exact phone/name + verified first-party domain corroboration, reached quality 86.3 with decision confidence 0.55, and was explicitly approved for one bounded production entity/link + v2 qualification + Intelligence Fabric projection. Outreach remains production-gated. ✅ bounded production proof
- Supabase production security audit found materially over-broad client grants on legacy/internal public-schema tables. First bounded lockdown slice for b2b_leads, empire_revenue_ledger and legacy crypto_payment_requests is local/tested. A second internal operational/control-plane slice covering agent telemetry/config/task, watcher/healer, pipeline-run and business-action tables is also local/tested. Both revoke anon/authenticated access, enable RLS, preserve service_role/admin access and preserve rows. Production application remains gated.
- Remaining production gates: Intelligence Materializer runtime credential activation and bulk materialization, bulk v2 qualification, security-lockdown migrations, buyer-allocation execution, outbound contact, commercial terms and payment execution.

### Empire Coder — Developer Intelligence Layer (HIGH PRIORITY PARALLEL FOUNDATION)
Empire Coder is the governed internal engineering system for building, debugging, testing, improving and maintaining EmpireOS itself.

Foundation status — local/tested, production activation gated:
- OBSERVE-first capability profile and protected-path/secret-file enforcement.
- Targeted repository intelligence with Blueprint-aware context windows.
- Durable task/plan/checkpoint/proposal state plus versioned compact recovery context for long-running engineering jobs.
- Mandatory best-of-N rule: at least two model candidates -> comparative critique -> synthesized final; first output is never actionable.
- The same best-of-N rule governs proposed next commands before command-policy evaluation.
- Knowledge Garden with canonical precedence, ACTIVE/REVIEW/QUARANTINED states, duplicate/stale guidance detection and active-only default retrieval; Blueprint v6 is the highest roadmap/status authority when canonical sources disagree.
- Provider-agnostic model router with local Ollama support.
- Local qwen3-coder:30b installed and benchmarked on the EmpireOS host; Ollama chat requests explicitly disable model-native thinking because Empire Coder already enforces two-candidate + critique + synthesis reasoning and CPU latency is the bottleneck.
- Read-before-write patching, atomic writes and rollback checkpoints.
- Python AST-aware symbol patching plus dependency/reverse-dependency and impacted-test selection.
- Best-of-N structured patch proposals with strict JSON schema, live-file validation and mandatory revalidation immediately before local application.
- Task-scoped knowledge promotion for REVIEW sources only, with explicit approval, reason, content-hash pinning and automatic invalidation after source changes; QUARANTINED sources remain non-promotable.
- Restricted subprocess runner with filtered environment, timeouts and secret-output scrubbing.
- Specialist Architect/Backend/Frontend/QA/Security/Reviewer role definitions with writer/verifier separation.
- Role-aware model routing now separates `planner`, `writer`, and `verifier`: qwen3-coder:30b is the capability-3 writer + hard-plan fallback; optional qwen2.5-coder:14b is auto-detected as capability-2 planner-only when installed; advisory verification must use a distinct configured provider/model or remain explicitly unavailable. ✅ local/tested routing
- Independent verifier with security, diff and test checks.
- Controlled self-build scope that cannot silently widen authority.
- Staged canonical coder_* Supabase schema with a dedicated least-privilege engineering-state role.
- Localhost-only Ollama systemd packaging is installed and enabled for reboot persistence on the EmpireOS host; an already-healthy pre-existing Ollama process remains undisturbed until reboot.
- Disabled-by-default, internal-token-gated `/v1/coder/*` API for task state and proposal-job queueing only; no remote execution/patch/deploy endpoint.
- Resumable local job queue with stale-job recovery and proposal-only PLAN / NEXT_COMMAND worker.
- Coder worker service/timer is installed and enabled; the timer runs one proposal-only worker pass per minute with localhost-only network access and a 30-minute bounded oneshot start timeout for CPU-local 30B jobs. First live PLAN proof completed with two independent candidates, comparative critique, refined persisted proposal, and zero patch execution. ✅ live governed proof

Candidate engineering changes stop at human approval. Commit/push/merge/deploy, production DB changes, service control, outbound, payment/funds and production credentials remain gated.

### Current Launch Checkpoint — 2026-09-20
- Real provider-confirmed delivered buyer outreach: **9**.
- Canonical replies observed: **1 unsubscribe; 0 commercial buyer conversations**.
- Commercial terms accepted: **0**.
- Verified buyer capacity / fulfilment orders: **0**.
- Verified BSC USDT payments: **0**.
- Recognized revenue / realized GP: **0**.
- Astra: observer + bounded internal `GUARDED_EXECUTE` dispatcher live.
- Founder Console: private read-only services live on loopback; specialist Search Command Centre remains a drill-down surface.
- Empire Coder: Hermes provider available; deterministic VERIFY jobs are live and passing on buyer/outbound/closer/acquisition/BSC slices. Model-generated IMPLEMENT patches remain unreliable because Hermes structured-patch calls can time out, so deterministic verification is the dependable Coder lane today.
- Launch focus: widen verified buyer volume while waiting for replies, then move real replies through closer → terms → capacity/order → BSC payment → fulfilment → Revenue Truth → learning.

### Swarm V6 — Governed Parallel Specialist Layer ✅ ACTIVE
Swarm V6 is the bounded parallel execution/verification layer under ATHENA's command, using the existing Astra implementation where applicable. It replaces the retired public/file-backed Swarm 3.0 model and runs six specialist lanes: Revenue/Payments, Closer/Outreach, Growth/Conversion, Search/Opportunity, Platform/SaaS and Integration/QA. The runtime continuously feeds deterministic Empire Coder VERIFY work when the queue is idle and writes `runtime/swarm_v6/latest.json`. Swarm V6 has no production mutation, outbound-send, terms-acceptance, fund-movement, payment-confirmation, fulfilment, revenue-recognition or authority-expansion rights. ATHENA remains the central commander; existing Astra runtime components are bounded implementation, and governed domain workers retain their separately defined execution authority. Operating spec: `docs/SWARM_V6_OPERATING_SPEC.md`.

### Multi-Niche GTM Swarm Extension ✅ LOCAL/TESTED
Historical GTM-swarm and agency-revenue blueprints have been reconciled into the current architecture rather than restored wholesale. Native `empire_os/gtm_swarm_v6.py` now provides per-niche ICP/metro/channel/threshold configuration, intent-driven micro lead-magnet selection, evidence-backed score gating, governed outbound handoff and engagement rescoring. `empire_os/gtm_offer_strategy.py` adds evidence-first niche tiering, technical-demo/pre-nurture planning and high-ticket offer framing without inventing price/ROI. LangGraph, Redis, PostHog, Lago/OpenMeter, Authentik/Keycloak and Playwright/FFmpeg remain optional adapters gated by measured need. Solana/USDC, firewall-bypass proxy tactics, synthetic benchmarks and legacy Swarm 3.0 remain retired. Reconciliation: `docs/GTMSWARM_V4_SALVAGE_2026-09-20.md`.
AI Video Studio ✅ local/tested planning layer: Empire combines real product/data captures with optional generated motion/b-roll, narration, captions, chapters, CTA and niche-specific social cuts. Real capture/evidence remains the proof layer; generated scenes cannot become pricing, revenue or commercial-outcome evidence. Viewer progress and CTA telemetry feed Conversion Intelligence. Rendering adapters (Playwright/FFmpeg/local-or-governed video models) remain disabled until intentionally activated.
Content Distribution Automation ⏳ deferred until first-revenue proof: recover the historical YouTube/social syndication concepts behind the new recorder so one real Empire demo can be transformed into long-form YouTube, Shorts and social variants, queued through governed publishing adapters, and measured through Conversion Intelligence. OpenMontage/OpenCut remain legacy references only; the renderer/editor stack will be re-selected on current open-source quality and operational fit.
GPU Video Worker ⏳ deferred infrastructure slice: video capture/render/generation will execute on an isolated GPU worker, while EmpireOS remains the control plane for manifests, evidence, queues, governance and telemetry. GPU availability must never block the revenue engine; workers are replaceable/provider-agnostic and return immutable artifacts to the canonical system.


### Phase 4 — ATHENA Operating Layer ← CURRENT
ATHENA is the central coordinator for business priorities, agent routing, bottleneck detection, expected-value decisions, resource allocation, cost control and approval policies. Existing Astra observer, decision and operating-board components are preserved as bounded implementation under ATHENA. Premium AI is used only when expected value justifies the cost.

Agentic Intelligence Control Plane V1 ✅ local/tested foundation: Empire now separates grounding, perception, temporal world model, memory, goals, planning, model routing, specialists, deliberation, independent verification, simulation, external policy, typed execution, runtime safety, learning, self-improvement, evaluation, agent identity and cognitive audit. The system does not claim proven human-level AGI/ASI; legacy `agi_*` naming grants no authority. Cognitive packets persist evidence/decision summaries rather than private chain-of-thought and cannot execute while OBSERVE.

Phase 4 observer/calibration implementation status — ✅ production observer active + bounded internal GUARDED_EXECUTE dispatcher active:
1. Astra Observer DB Role ✅ — restricted read-only `empire_astra_observer` is live in canonical Supabase; direct DB login remains unused in production.
2. Astra Role Transport ✅ production — live HTTPS token-authenticated RPC transport permits only feedback and operational-evidence reads; raw observer token stays on EmpireOS and Supabase stores only its SHA-256 hash.
3. Outcome Calibration Engine ✅ — real Phase 3F conversion/revenue/cost/gross-profit/satisfaction/repeat-purchase calibration with explicit readiness thresholds.
4. Astra Observer Worker ✅ — bounded feedback read, OBSERVE-only runtime, atomic local snapshot, no fabricated operational counts.
5. Astra Decision Integration ✅ — verified negative-margin outcomes can elevate a review recommendation without changing prices, budgets, model weights or commercial state.
6. Astra Operating Board V1 ✅ — deterministic ranked executive work queue across observed workstreams, preserving approval boundaries and intelligence routing while `decide()` remains backward-compatible through the board's primary item. The decision core remains evidence-first; a separate bounded dispatcher may execute only allowlisted internal launch jobs.
7. Phase 4 Test Suite ✅ — Python, isolated PostgreSQL role/permission, fail-closed CLI and systemd verification are green.
8. Runtime Packaging ✅ production — owner-only env/token files are active; five-minute cron scheduling with `flock` is live. Systemd service/timer packaging remains staged for a future root-managed install.
9. Documentation ✅ — `docs/PHASE4_ASTRA_OBSERVER.md`.
10. Activation Readiness Gate ✅ local/tested — preview-only readiness distinguishes OBSERVE deployment prerequisites from consequential-authority prerequisites; the latter cannot pass until the genuine first-revenue loop is verified.
11. Secret-safe Activation Preflight ✅ production — owner-only env permissions, OBSERVE mode, HTTPS token transport, policy bindings and persistent scheduler all verify with zero blockers; no secrets are emitted.
12. Production Observer Activation ✅ — explicit approval granted 2026-09-19; Phase 3F/4 canonical migrations are live, token-authenticated read RPCs are verified, and the live observer cycle succeeds against fresh canonical evidence. On 2026-09-20 a separate allowlisted `GUARDED_EXECUTE` dispatcher was activated for internal launch preparation only: source-health refresh, buyer-review materialization, GTM pipeline handoff and closer-reply handoff.
13. Operational Evidence Hardening ✅ production — known smoke/diagnostic GTM failures are audit-visible but excluded from the live failure priority; `buyer_candidates_due` now counts only explicitly `outreach_ready=true` pending reviews; unhealthy real-data sources block buyer sourcing instead of producing a false sourcing recommendation. Live evidence currently shows 0 real failed jobs, 2 diagnostic failures, 0 outreach-ready buyer candidates, 1 pending buyer review, and 0 commercially activated buyer capacity.
14. Intelligence Cost Routing Review ✅ local/tested — Astra now exposes an OBSERVE-only explanation of rules/local/premium routing with explicit premium budget headroom, expected-value multiple and the 5x premium ROI hurdle. Deterministic/language tasks stay bounded to rules/local; premium routing still requires observed actual revenue, explicit budget, known premium cost and sufficient expected value. The review cannot activate a provider, spend budget, mutate policy or promote a model.

Phase 4 consequential authority remains gated. Astra now has bounded `GUARDED_EXECUTE` authority for explicitly allowlisted internal launch-preparation jobs, but it may not bypass the outbound governor, accept binding commercial terms, move funds, confirm payment, recognize revenue, mutate pricing/allocation/model weights, expand its own authority or make destructive infrastructure changes. A genuine buyer → verified payment → delivery/outcome → recognized revenue → feedback loop is still required before any broader authority expansion.

### Cross-Phase Company Operating System — Marketing / R&D / Chief of Staff

Marketing Department Blueprint ✅ canonical design: category/positioning, Product Marketing, Growth/Demand, Search/SEO/AEO/GEO, Content, Brand/Creative, Lifecycle, Community/PR and Partner functions now share one revenue-attributed operating model. Marketing is measured by qualified demand, recognized revenue, realized gross profit, MRR/ARR contribution, retention/expansion and incrementality rather than content/impression volume alone.

Conversion Intelligence / CRO Specialist ✅ canonical design + local/tested foundation: a dedicated evidence-only specialist owns conversion measurement across visitor→lead, lead→qualified, qualified→buyer review, review→delivered outreach, delivered→reply, reply→qualified conversation, conversation→terms, terms→acceptance, acceptance→payment, payment→fulfilment, fulfilment→positive outcome and outcome→repeat purchase. It consumes Search, Advertising, landing-page, Experiment, GTM/Closer, payment and Revenue Truth evidence; preserves UNKNOWN instead of zero; only ranks bottlenecks when minimum sample evidence exists; and proposes CRO experiments without auto-mutating traffic, pages, outreach, pricing, payment or revenue. The legacy `/root/conversion/experiments.jsonl` synthetic runner is non-canonical and must not drive production state.

R&D Department Blueprint ✅ canonical design: research now runs as a governed portfolio across Predictive Revenue, Quant, AGI, Data/Intelligence, causal/experiment, multimodal/satellite/permit and product innovation. Lifecycle is IDEA → TRIAGE → RESEARCH → HYPOTHESIS → PROTOTYPE → EVALUATION → SHADOW → VALIDATED → TRANSFER_READY; prototype/research status cannot imply production or product readiness.

Chief of Staff Operating System ✅ canonical design: founder attention, maximum-three priority stack, decision register, dependencies/blockers, operating cadence and cross-functional ownership are separated from Astra's machine-runtime coordination. Chief of Staff coordinates human/company priorities; Astra coordinates machine work.

Company Operating System V1 ✅ local/tested: the /v1/company-ops/* surface exposes OBSERVE-only initiative ranking, founder-brief preview, governed marketing-brief review and R&D-candidate review. It cannot publish, send outreach, spend, launch products, deploy research, staff roles or mutate commercial state.

Strategy Department Blueprint ✅ canonical design: Empire now has explicit corporate, market/corridor, competitive, portfolio, SEO/keyword and AI strategy ownership. Strategy chooses where to play, how to win, which strategic bets to test, which keyword/search portfolios to compound and which AI capabilities to build/buy/open-source. Chief of Staff converts those choices into priorities; Marketing/R&D/Product/Engineering execute them.

SEO/Keyword Strategy ✅ canonical design: keyword/query clusters are mapped to ICP, product, funnel stage, free tool/report, CTA and revenue attribution. Keyword priority is based on observed demand, commercial intent, product/buyer fit, coverage/competitor/AI-citation gaps, conversion evidence and strategic category value; unknown search metrics remain unknown and no page is auto-published/indexed.

AI Strategy ✅ canonical design: Empire manages AI as a capability portfolio across deterministic math, retrieval, statistical models, local/frontier models, multimodal, agents, planner/verifier and outcome learning. Build/buy/open-source decisions depend on proprietary-data advantage, quality, privacy, cost, switching flexibility and strategic value rather than model hype.

Strategy Operating System V6 ✅ local/tested: the /v1/strategy/* surface exposes OBSERVE-only market-thesis review, strategic-bet review, Market Domination, Competitive Intelligence, Keyword Universe, AI Capability Portfolio and Strategic Scenario Planning. Market Domination separately scores attractiveness, defensibility, expected economics and verified realized economics; classifies corridor progress as DISCOVER → VALIDATE → ESTABLISH → PROVE → DEEPEN → EXPAND; and can rank adjacent corridors only for review. Competitive Intelligence preserves observed facts separately from hypotheses and calculates observed search-presence share and AI-citation share without converting either into market share. Keyword Universe maps evidence-backed queries to ICP, product, funnel stage, asset, CTA/free-tool path and revenue attribution, exposes coverage gaps and draft-only asset backlog, and leaves missing search metrics unscored. AI Capability Portfolio tracks BUILD/BUY/HYBRID/WATCH decisions, evaluations, observed quality/cost/latency/privacy/switching factors and provider-concentration risk without activating providers or promoting models. Strategic Scenario Planning covers market, buyer, competitor, search/AI, model-cost, data-source, regulatory, infrastructure, pricing and partner-distribution shocks; keeps scenario != forecast != actual; and stress-tests response options without executing them. Strategy never infers market share, monopoly or control from internal scores and cannot enter markets, allocate territories, publish/index content, send outreach, commit capital, activate providers, promote models or expand authority.

### Phase 5 — Organic Growth Engine — FOUNDATION COMPLETE / PRODUCTION RECOVERY + ACTIVATION
SEO, AEO, GEO, keyword intelligence, topic clusters, programmatic pages, AI Cards, citation/mention monitoring, authority/backlink graph, competitor citation gaps, public publishing, first-party tracking and content→revenue attribution.

Phase 5 foundation work was completed locally/tested in earlier phases. Current work is not a rebuild. The old Vultr shutdown removed the disk-backed deployed AEO/sitemap surface that had lived under /srv/aeo. The repo currently preserves a 210-page Git/tarball batch, while historical code references a larger 308-page AEO estate and earlier runtime archaeology found other deployed/indexed snapshots. The full Vultr-era deployed page count is not recoverable from current Git alone and remains unknown until historical census completes. Search Intelligence modules, Search Command Centre and sitemap/robots governance logic survived in Git/repo assets.

Current Phase 5 work is therefore recovery/convergence:
- recover and quality-review legacy AEO assets as candidate content;
- reconnect sitemap/robots/public discovery to the current EmpireOS gateway/runtime;
- activate the staged canonical Search Intelligence repository/schema when approved;
- bind the Search Command Centre to the live governed API;
- restore Search Console/indexation observation;
- make GEO/AI citation visibility first-class alongside SEO/AEO;
- publish/index only evidence-backed, quality-approved pages.

#### Empire Search Intelligence Engine — FOUNDATION COMPLETE
The proprietary Search Intelligence foundation was built early in parallel with Phase 3F/4 because it is safe, reversible growth infrastructure and increases product value without bypassing revenue or autonomy gates.

Foundation scope:
- canonical Search Page + Search Opportunity models;
- deterministic opportunity scoring with unknown external metrics left null;
- mandatory Content Quality Firewall;
- metadata, JSON-LD, canonical and indexability recommendations;
- explicit auditable indexation lifecycle;
- OBSERVE-only SearchCommander;
- read-only/recommendation FastAPI surface under `/v1/search/*`, now with a stable `search-v1` repository contract/envelope and fail-closed default when no canonical repository is configured;
- forward-only canonical Supabase schema with tenant/site isolation and search→commercial attribution links; staged least-privilege `empire_search_reader` role + transaction-read-only PostgreSQL repository are local/tested, with RLS tenant scope enforced by `app.tenant_key` and no production credential/application yet;
- Search Console adapter contract + credential/status gate is local/tested and disabled by default; it exposes no credential contents and cannot fetch observations until a real adapter and credential activation are separately approved. Search Fabric-backed SERP snapshots are local/tested as evidence-only adapters: observed ranking positions/provenance are preserved, missing positions are never invented, and failed retrieval remains explicitly unavailable. Evidence-backed competitor gap analysis is also local/tested and derives only observed coverage/presence/gap/best-position/domain signals; broader market metrics stay unknown unless real evidence exists;
- programmatic SEO prohibited from auto-publishing or auto-indexing;
- legacy AEO direct-publish code is compatibility-only and will be governed behind the new layer rather than expanded.

Search Fabric remains the retrieval/discovery substrate. Search Intelligence is the quality, governance, AEO/GEO, opportunity and commercial-attribution layer above it.

Search Command Centre foundation ✅ local/tested: `apps/search-command-centre/` is a Next.js 16 + TypeScript + Tailwind server-rendered dashboard for Organic Revenue, opportunities, page intelligence, alerts and Search Console readiness. A `/technical` drill-down now covers repository-backed indexation, content-decay and cannibalisation evidence. It consumes governed `search-v1` APIs via a server-only API binding, renders gated/unknown states instead of fabricated zeros, and is not the source of truth.
AEO/GEO/citation evidence slice ✅ local/tested: staged tenant-scoped `seo_ai_visibility_observations`, read-only repository/API access and evidence-only preview analysis record observed cited URLs/positions/provenance. No observation means visibility is unavailable rather than zero; no publishing, provider mutation or synthetic AI-visibility score exists.
Authority/backlink graph slice ✅ local/tested: staged tenant-scoped `seo_backlink_observations`, read-only repository/API access and evidence-only graph analysis expose observed links, referring domains, rel state and provenance. Missing observations remain unavailable and no synthetic authority score or link-building execution exists.
Competitor citation-gap slice ✅ local/tested: observed AI-citation evidence now distinguishes competitor-cited/Empire-absent gaps from Empire-present results and no-evidence unknowns. No inferred mentions, synthetic visibility score or execution authority is introduced.
Search attribution chronology/profit slice ✅ local/tested: search→revenue review now requires an explicit observed search touch to precede recognized-revenue evidence inside a bounded attribution window. Revenue attribution and profit attribution are separated; realized GP remains unknown until observed-cost evidence is supplied. Publishing, indexation, revenue mutation and accounting mutation remain disabled.

Production database migration, Search Console credentials, sitemap/index submission, content publishing, redirects and robots/canonical mutation remain explicitly gated.

### Phase 6 — A2A Commerce Network

Second slice ✅ local/tested: signed-claim freshness, one-time nonce replay protection and persisted identity provenance are staged behind dedicated roles; no execution/payment/allocation authority is enabled.
A2A Agent Card/protocol, authenticated agent discovery, agent buyers/suppliers, AI-to-AI quoting, negotiation and tasks, commercial gates, marketplace and revenue attribution. Public discovery stays low-risk; activation/payment/allocation remain governed.

Foundation slice ✅ local/tested: `/a2a/v1/discovery` now publishes machine-readable separation between public read-only capabilities and future authenticated commercial capabilities. Quote/negotiation/task capabilities are discovery-only with authentication + human approval required; execution, payment and allocation remain unexposed.

Second slice ✅ local/tested: authenticated agent identity now supports a non-executing `commerce.intent` scope in addition to discovery. A staged append-only `a2a_commercial_intents` contract + dedicated NOLOGIN RPC role records quote/negotiation/task requests as `pending_approval`; the fail-closed `/v1/a2a-commerce/intents` API remains unbound by default. No approval, execution, payment or allocation RPC exists in this slice.

Third slice ✅ local/tested: deterministic A2A negotiation transition previews now enforce human approval and terminal-state rules. `approved_for_manual_execution` never grants payment, allocation or task-execution authority; all negotiation lifecycle outputs remain OBSERVE-only.

Fourth slice ✅ local/tested: evidence-only manual-handoff review now requires an approved-for-manual-execution negotiation plus signed-agent identity provenance, negotiation evidence, explicit human-approval evidence, counterparty acknowledgement and a manual-handoff reference. Passing the review only makes the packet ready for operator review; payment, allocation, task execution and autonomous handoff remain hard-disabled.

Fifth slice ✅ local/tested: manual-handoff readiness now validates chronology and freshness across negotiation, human approval, counterparty acknowledgement and operator-handoff evidence. Missing, stale, future-dated or out-of-order evidence blocks readiness; payment, allocation, task execution and autonomous handoff remain hard-disabled.

Sixth slice ✅ local/tested: evidence-only A2A commercial attribution now requires the explicit chain from governed intent/manual handoff through fulfilment order, BSC payment request, independently verified payment, commercial outcome and recognized-revenue evidence before revenue attribution is review-ready. Realized GP remains separately unknown until observed. The orphaned legacy Solana/USDC a2a_settle_bridge.py executable is hard-retired; no payment, allocation, revenue-recognition or accounting mutation authority is introduced.

### Phase 7 — Conversation OS

Second slice ✅ local/tested: provider ingestion now records deterministic payload hashes, requires timezone-aware event timestamps and treats exact replay as idempotent while rejecting altered payloads under the same provider-event ID. Persistence remains append-only and provider sends/calls/bookings stay disabled.

Vonage, ElevenLabs, streaming voice, barge-in, tone mirroring, summaries/transcripts, AI qualification/closing, human escalation, booking, objections, DISC/coaching, dynamic offers and unified conversation history across email/voice/A2A/CRM.

Foundation slice ✅ local/tested: canonical `empire_conversations` + append-only `empire_conversation_events` are staged as the shared channel-neutral history layer across email/SMS/voice/A2A, linked to existing prospects, entities, buyers, opportunities and closer cases. No provider ingestion writer, Vonage call, ElevenLabs streaming, outbound, booking or production migration is activated.

Second slice ✅ local/tested: provider-event ingestion now has a dedicated append-only NOLOGIN RPC role and fail-closed `/v1/conversations/events/ingest` boundary. Existing canonical conversation IDs are required; provider/external IDs are consistency-checked and provider event IDs are idempotent. The default hub binding remains unconfigured, and no provider activation, send, call, voice streaming or booking authority is introduced.

Third slice ✅ local/tested: dedicated SELECT-only Conversation reader plus `/timeline` and deterministic `/summary` surfaces now expose unified observed history. Missing events remain unknown, outbound-only history is explicitly unanswered, and no sentiment/qualification fact is invented; provider sends, calls, streaming and booking remain disabled.

Fourth slice ✅ local/tested: evidence-only qualification review now accepts qualification signals only when they are explicitly attached to an inbound canonical event with transcript and evidence references. Plain transcript text is never interpreted into interest, need, authority, timing, budget or sentiment; missing transcript/signal evidence remains explicit. Send, call, voice-streaming and booking authority stay disabled.

Fifth slice ✅ local/tested: qualification freshness review now checks every explicit inbound qualification signal timestamp against a bounded freshness window. Stale, future-dated or missing explicit qualification evidence blocks operator review, while plain transcript text still cannot create inferred qualification. Send, call, voice-streaming and booking authority stay disabled.

Sixth slice ✅ local/tested: human-escalation readiness now requires fresh explicit inbound qualification evidence plus an existing canonical closer-case link. Passing the review only makes the conversation eligible for human closer review; call execution, voice streaming, booking, sends and closer-state mutation remain disabled.

### Phase 8 — Revenue CRM

Second slice ✅ local/tested: next-action recommendations now require canonical conversation/closer/fulfilment/buyer evidence refs, preserve unknown capacity as unknown, and can cite verified buyer capacity without mutating CRM state or sending follow-up.

Prospect/buyer graph, conversations, pipeline, deal probability, next action, follow-ups, preferences, territory/capacity, offers/contracts/payments, retention, expansion and customer success.

Foundation slice ✅ local/tested: staged read-only `revenue_crm_prospects` and `revenue_crm_buyers` projections compose canonical prospects, Conversation OS, closer state, fulfilment state and buyer activation/capacity. `deal_probability` remains NULL until a calibrated evidence-backed model exists; no follow-up automation, payment action, CRM mutation or production migration is activated.

Second slice ✅ local/tested: Revenue CRM now exposes an evidence-backed `next-action` recommendation surface using only observed closer, conversation and fulfilment state. Unknown evidence yields no action; every recommendation is approval-required with `execution_authority=none` and cannot send follow-up or mutate CRM state.

Third slice ✅ local/tested: prospect close-readiness now requires an engaged canonical conversation, commercially-ready closer case, verified price, activated buyer with verified positive capacity, and fulfilment readiness. Missing evidence remains an explicit blocker; follow-up, payment and CRM mutation remain disabled.

Fourth slice ✅ local/tested: retention/expansion readiness now requires activated-buyer, verified-payment, delivered-fulfilment and observed-outcome evidence. Expansion additionally requires an explicitly verified successful outcome plus verified positive buyer capacity; unknown outcome success remains unknown. No follow-up, payment, CRM or offer mutation is introduced.

Fifth slice ✅ local/tested: retention/expansion freshness review now validates chronology across buyer activation, verified payment, fulfilment and observed outcome, and independently checks capacity freshness for expansion. Stale, future-dated, missing or out-of-order evidence blocks the relevant review while retention remains separable from expansion-only blockers. No follow-up, payment, CRM or offer mutation is introduced.

Sixth slice ✅ local/tested: Customer Success review routing now converts only fresh evidence-backed retention/expansion readiness into a retention-review or expansion-review route. Expansion remains blocked when successful outcome or buyer capacity is unknown/unverified; no follow-up, payment, CRM or offer mutation is introduced.

### Phase 9 — Advertising Brain

Second slice ✅ local/tested: canonical ad observations now carry deterministic payload provenance, timezone-aware observation timestamps, optional explicit canonical creative identity, and tamper-aware idempotency. Exact provider replays stay idempotent; changed metrics or creative identity under the same observation ID conflict. Campaign/budget/pause/retarget authority remains disabled.

Google/Meta integrations, video/ad factory, UGC/avatar creative, A/B testing, media buying, ROAS/profit optimisation, budget allocation, retargeting and landing-page feedback loops.

Foundation slice ✅ local/tested: staged canonical `ad_accounts`, `ad_campaigns`, `ad_creatives` and append-only `ad_performance_observations` provide a measurement spine for spend, attributed revenue, attributed gross profit, clicks, impressions and conversions. ROAS/profit-ROAS stay unknown when attribution is missing; no campaign launch, budget mutation, pause, retargeting or production migration is activated.

Second slice ✅ local/tested: provider observations can now be normalized into an existing canonical campaign through a dedicated append-only NOLOGIN RPC role. Provider observation IDs are idempotent, attribution nulls remain null, and the fail-closed ingest API has no campaign creation, budget, pause or retarget authority.

Third slice ✅ local/tested: campaign economics review now aggregates observed spend/conversions and exposes ROAS/profit-ROAS only when attribution evidence is complete. Partial attribution remains unknown rather than zero; budget, pause and retarget execution stay disabled.

Fourth slice ✅ local/tested: advertising evidence review now checks observation freshness and produces creative-level economics only from explicitly identified creatives. Creative comparison is available only when at least two creatives have complete revenue/profit attribution; stale/future observations, missing creative identity and incomplete attribution remain explicit blockers. No campaign creation, budget, pause or retarget mutation is introduced.

Fifth slice ✅ local/tested: creative economics drift review compares fresh baseline and current observation windows for the same canonical creative identities, deriving observed ROAS/profit-ROAS deltas only when attribution is complete. Missing creative matches, stale evidence or incomplete attribution blocks comparison; no campaign creation, budget, pause or retarget mutation is introduced.

Sixth slice ✅ local/tested: ad-to-landing-page feedback review now combines canonical campaign economics with explicit observed landing-page sessions/qualified actions and provenance. Landing conversion remains unknown when sessions/actions are missing, and incomplete ad revenue/GP attribution blocks review; no campaign, budget, pause, retarget, landing-page or publishing mutation is introduced.

### Phase 10 — Predictive Cloud V3
Trend Radar, market/demand/business/buyer/revenue/profit forecasts, churn, LTV, capacity, conversion, Horizon forecasts, Revenue GPS and connected Business/Buyer/Signal/Revenue graphs.

Quantitative Intelligence Brain V1 ✅ local/tested foundation: deterministic Bayesian updating from verified real outcomes, expected revenue/cost/gross-profit math, calibration scoring, risk/time/confidence-adjusted candidate ranking, Monte Carlo scenario distributions, value-of-information and portfolio concentration are mounted under `/v1/quant-brain/*`. All outputs remain prediction/simulation/recommendation only with zero capital/commercial execution authority.

Foundation slice ✅ local/tested: `predictive_cloud_v3` now supports bounded explainable directional forecasts from canonical observed time series only, with a seven-observation minimum gate, explicit trend slope/R²/evidence confidence, and `insufficient_history` instead of guessed direction. Staged forecast/signal tables are read-only to the current service role; no autonomous commercial execution or production migration is activated.

Second slice ✅ local/tested: an idempotent forecast registry now records only available forecasts that satisfy the seven-observation evidence gate, with model name/version, forecast key and provenance. Insufficient-history previews cannot be registered. The fail-closed registry/read API remains OBSERVE-only with no commercial execution authority.

Third slice ✅ local/tested: forecast realization calibration now compares an available evidence-backed forecast with a later canonical actual on the exact forecast target date, reporting signed/absolute/relative error and under-predicted/over-predicted/on-target bias. Insufficient-history forecasts and off-target-date actuals cannot calibrate; forecast/model/accounting/commercial mutation remain disabled.

### Phase 11 — Experiment + Causal Engine
Controlled experiments, counterfactuals, holdouts, creative/offer/pricing/page tests, incrementality and causal attribution.

Conversion Intelligence bridge ✅ local/tested: canonical conversion boundaries now produce evidence-backed rates/drop-off only when numerator, denominator and provenance exist. The CRO specialist selects a primary bottleneck only above a configurable sample floor, maps it to the responsible surface (landing, qualification, buyer discovery, outbound, closer, terms, payment, fulfilment, retention), and emits proposal-only experiment candidates into the Experiment Engine. No automatic rollout or commercial mutation is granted.

Foundation slice ✅ local/tested: deterministic holdout/treatment assignment planning and append-only experiment outcome observations are staged around the existing `gtm_experiments` model. Incrementality is computed only when each arm has sufficient observed samples; no live traffic mutation, automatic rollout, pricing change or production migration is activated.

Second slice ✅ local/tested: observed experiment analysis now gates causal-review eligibility on sample sufficiency plus verified assignment integrity, exposure integrity and a closed outcome window. Failed integrity remains observed lift only; no rollout, traffic or pricing mutation is exposed.

Third slice ✅ local/tested: append-only experiment registry records evidence-backed hypothesis/metric/variant definitions plus assignment/exposure integrity and outcome-window state. Registry writes are idempotent and OBSERVE-only; live traffic, rollout and pricing mutation remain unavailable.

Fourth slice ✅ local/tested: causal-review conclusion packets/history now require sufficient observed arm samples, verified assignment integrity, verified exposure integrity and a closed outcome window. The conclusion records observed lift direction/size while explicitly marking statistical significance unavailable; the staged append-only registry recomputes lift from observed means and cannot enable traffic, rollout or pricing mutation.

Fifth slice ✅ local/tested: causal-conclusion freshness review now requires the closed outcome window to occur after the experiment observation and remain within a bounded freshness window. Stale, future-dated or chronologically invalid conclusion evidence blocks current operator review without invalidating the historical observed lift packet; traffic, rollout and pricing mutation remain disabled.

Sixth slice ✅ local/tested: experiment commercial-impact review now links only fresh causal-review conclusions to explicit commercial-outcome, recognized-revenue and realized-GP evidence. Outcome linkage can be reviewed while revenue/GP remain unknown, and statistical significance remains explicitly unavailable; no traffic, rollout, pricing, revenue or accounting mutation is introduced.

### Phase 12 — Demand Genesis
Create demand through content, ads, offers, voice, AEO/GEO, communities, partnerships and agent distribution rather than only harvesting existing demand.

Foundation slice ✅ local/tested: governed demand-plan and evidence records are staged across content/AEO/GEO/community/partnership/agent-distribution/ads/voice channels. Plans require evidence, explicit success metrics and approval, while execution authority is hard-locked to `none`; no publishing, outbound, ad spend, provider activation or production migration is enabled.

Second slice ✅ local/tested: demand readiness analysis now requires observed demand signals, audience, conversion and cost evidence before a plan can be operator-review ready. Missing evidence remains explicit and publishing, outbound, ad-spend and provider activation stay disabled.

Third slice ✅ local/tested: governed demand-plan registry persists only review-ready evidence-backed plans with idempotent read-only history. Publishing, outbound, ad-spend and provider activation remain hard-disabled.

Fourth slice ✅ local/tested: observed demand outcome feedback now compares the plan success metric against later evidence-backed outcomes and preserves missing outcome evidence as unknown. Feedback never enables publishing, outbound, ad spend or provider activation.

Fifth slice ✅ local/tested: demand outcome evidence review now checks outcome freshness and plan→outcome chronology before exposing observed cost per positive incremental success-metric unit. Missing cost, stale/future outcomes, outcome-before-plan evidence and flat/negative incremental outcomes remain explicit/unknown rather than receiving synthetic efficiency. Publishing, outbound, ad spend and provider activation remain disabled.

Sixth slice ✅ local/tested: demand commercial-impact review now requires an explicit plan→commercial attribution reference plus recognized-revenue and realized-GP evidence before commercial impact is review-ready. Success-metric lift alone can never become revenue; zero-cost demand keeps return ratios unknown rather than dividing or inventing values. Publishing, outbound, ad spend, provider activation, revenue mutation and accounting mutation remain disabled.

Sixth slice ✅ local/tested: evidence-only Demand plan comparison now compares two fresh realized plans only when they share the same success metric and both expose complete observed cost-efficiency. It reports observed incremental-outcome and cost-efficiency deltas without selecting a winner or enabling publishing, outbound, ad spend or provider activation.

### Phase 13 — Revenue Exchange
Inventory marketplace, real-time pricing, exclusives, territories, human/agent buyers, supply-demand pricing, capacity-aware allocation and Revenue Lanes.

Foundation slice ✅ local/tested: staged `revenue_exchange_observations` and a typed exchange snapshot separate inventory/capacity/verified-price intelligence from execution. Supply-demand ratio and observed price ranges are derived only from canonical evidence; allocation, exclusivity enforcement, settlement and production migration remain governed and unexposed.

Second slice ✅ local/tested: Revenue Exchange market assessment now classifies observed inventory-vs-capacity balance and verified price ranges for review only. Allocation, pricing and settlement authority remain `none`.

Third slice ✅ local/tested: Revenue Exchange observations now support idempotent append-only ingestion through a dedicated NOLOGIN RPC role and fail-closed API. Observation keys, source provenance and evidence are preserved; allocation, pricing, exclusivity and settlement remain unexposed.

Fourth slice ✅ local/tested: exact source reconciliation now compares observed inventory, buyer capacity and verified-price sets against independent canonical evidence. Missing/mismatched evidence produces explicit blockers; allocation, pricing and settlement authority remain `none`.

Fifth slice ✅ local/tested: reconciled market-drift review now checks current/baseline evidence freshness and chronology before comparing inventory, buyer capacity, supply-demand ratio and observed verified-price ranges. Drift is unavailable when the current snapshot is stale/future, the baseline is invalid/stale, or canonical reconciliation fails; unsupported ratio/price deltas remain unknown. Allocation, pricing and settlement authority stay `none`.

Sixth slice ✅ local/tested: allocation-readiness review now requires a fresh current snapshot, exact canonical reconciliation, positive qualified inventory, positive verified buyer capacity and at least one verified price before an operator allocation review is considered ready. Allocation, pricing, exclusivity and settlement authority remain `none`; no matching or funds movement is introduced.

Seventh slice ✅ local/tested: proposal-only inventory-to-buyer match review now requires qualified inventory evidence, buyer-specific remaining capacity, a price inside the verified market set, territory eligibility and explicit exclusivity clearance. Passing the review creates no allocation, pricing, exclusivity or settlement authority and remains review-only.

### Phase 14 — Digital Twin
Simulate markets, campaigns, pricing, buyers, inventory, sales capacity, ad spend and offers before deploying real capital.

Foundation slice ✅ local/tested: deterministic market scenarios now require an observed baseline with provenance plus explicit demand/capacity/price assumptions. Results are permanently labeled `simulation_only=true` and `actual_revenue=false`; no real spend, campaign/pricing mutation or production execution is enabled.

Second slice ✅ local/tested: Digital Twin scenario comparison now quantifies simulated revenue delta versus the observed baseline while preserving `simulation_only=true`, `actual_revenue=false` and zero execution authority.

Third slice ✅ local/tested: append-only scenario/result registry persists immutable observed-baseline provenance plus simulated results with idempotent history. Capital, campaign and pricing execution remain hard-disabled.

Fourth slice ✅ local/tested: realization review compares simulated served units and projected revenue with later observed outcomes. Revenue error is calculated only when recognized-revenue evidence is explicit; missing recognition stays unknown, and the review itself never creates actual revenue or execution authority.

Fifth slice ✅ local/tested: append-only realization registry/history persists observed-vs-simulated review evidence behind dedicated NOLOGIN writer/reader roles. The database recomputes served-unit/revenue error from the registered scenario result, stores unrecognized revenue as NULL, and hard-locks actual-revenue creation plus capital/campaign/pricing execution to false. The migration is staged only and is not applied to production.

Sixth slice ✅ local/tested: Digital Twin calibration readiness now requires a realized outcome to occur after the observed baseline, remain within a bounded freshness window and expose recognized-revenue comparison before simulation error can be used for model-review feedback. Stale/future/pre-baseline outcomes or missing recognized revenue block calibration readiness; simulation cannot mutate model weights or execute capital, campaign or pricing actions.

Seventh slice ✅ local/tested: calibrated Digital Twin realization error now produces a model-review feedback packet that classifies served-unit and recognized-revenue bias as under-predicted, over-predicted, on-target or unknown. Feedback is eligible only after calibration readiness passes and cannot mutate model weights or execute capital, campaign or pricing actions.

### Phase 15 — Capital Allocator
Astra evaluates expected return, risk, cost, cash, confidence and time-to-revenue to decide where the next unit of capital should go.

Foundation slice ✅ local/tested: recommendation-only capital assessments now derive expected-return multiple, downside ratio, time factor and risk-adjusted score from explicit evidence-backed inputs. Recommendation records are hard-locked to `execution_authority=none`; no funds movement, budget mutation or production apply is enabled.

Second slice ✅ local/tested: operator capital-review policy now blocks recommendations below confidence/risk-adjusted thresholds or above downside limits. Review eligibility never moves funds or mutates budgets.

Third slice ✅ local/tested: append-only capital review registry records candidate economics, policy thresholds, blockers and evidence for operator review. Funds movement and budget mutation remain impossible from this surface.

Fourth slice ✅ local/tested: realized-return feedback now compares expected return against independently observed recognized revenue and observed cost. Missing revenue/cost evidence remains unknown; feedback cannot move funds or mutate budgets.

Fifth slice ✅ local/tested: capital outcome calibration now checks freshness and recommendation→outcome chronology before comparing the recorded expected-return multiple with later realized-return multiple. Missing recognized revenue/cost, stale/future outcomes and pre-recommendation outcomes keep calibration unavailable; no recommendation mutation, funds movement or budget mutation is introduced.

Sixth slice ✅ local/tested: append-only capital calibration history now preserves candidate-linked expected-vs-realized return error, realized gross profit, blockers and provenance for audit/model review. Both available and blocked calibrations may be retained, but only evidence-complete calibrations are marked eligible for later model review; recommendation mutation, model-weight mutation, funds movement and budget mutation remain disabled.

Seventh slice ✅ local/tested: capital calibration now produces an explicit model-review feedback packet that classifies realized return as under-estimated, over-estimated, on-target or unknown. Feedback remains recommendation-only and cannot mutate model weights, recommendations, budgets or funds.

### Phase 16 — SaaS / Network Scale
Canonical multi-tenant teams, RBAC, usage metering, subscriptions and network-scale tenancy controls.

Foundation slice ✅ local/tested: staged `saas_tenants`, `saas_memberships`, `saas_usage_observations` and subscription-state reads establish canonical tenant identity, RBAC and usage evidence. Existing billing/subscription mutation paths are not expanded; no billing execution, tenant migration or production credential change is activated.

Second slice ✅ local/tested: SaaS/network-scale readiness now reviews observed utilization, active subscription state, tenant-isolation evidence and optional white-label readiness. Output is approval-only with provisioning and billing execution hard-false.

Third slice ✅ local/tested: tenant-scoped readiness registry persists only review-ready scale evidence with idempotent history. Tenant provisioning, API-key issuance, billing and subscription mutation remain disabled.

Fourth slice ✅ local/tested: developer/API-access readiness now requires active membership, owner/admin role, active subscription, verified tenant isolation and allowlisted read scopes. Mutating scopes are rejected; no API-key secret material is generated and issuance/revocation stay disabled.

Fifth slice ✅ local/tested: SaaS quota readiness now checks freshness independently for observed usage, subscription state and tenant-isolation evidence before exposing utilization/headroom. Missing or zero limits, over-limit usage, inactive subscriptions, unverified isolation and stale/future evidence remain explicit blockers; no provisioning, billing, subscription mutation or API-key issuance is introduced.

Sixth slice ✅ local/tested: API-access freshness review now requires membership, subscription and tenant-isolation evidence to remain within a bounded freshness window in addition to the existing admin-role, active-subscription and read-scope gates. Stale or future-dated evidence blocks issuance review; API-key issuance/revocation, secret generation and subscription mutation remain disabled.

Seventh slice ✅ local/tested: append-only API-access review history now preserves tenant/user identity, requested/approved scopes, freshness blockers and provenance for audit/manual issuance review. Both eligible and blocked reviews can be retained, but no API key or secret material is generated and issuance, revocation, provisioning and subscription mutation remain disabled.

Multi-tenant architecture, teams/RBAC, usage billing, USDT subscriptions, white label, custom domains, affiliate/agency/client dashboards, API keys, developer platform and marketplace/partner network.

Eighth slice ✅ local/tested: tenant usage can now produce an evidence-only USDT overage-charge preview when usage/subscription/isolation evidence is fresh and commercial terms plus overage pricing are explicitly verified. Over-limit usage is billable evidence rather than a provisioning failure, while invoice creation, payment requests, funds movement, billing execution, subscription mutation and recognized revenue remain disabled.

### Phase 17 — Enterprise
Auditability, permissions/data isolation, SLA/compliance/security monitoring, backup/DR, multi-region, Kubernetes, Kafka, ClickHouse/Grafana, queues, model registry and retraining when justified by real load.

Foundation slice ✅ local/tested: tenant-scoped enterprise control evidence and SLO observations are staged for access control, data isolation, auditability, security monitoring, backup/DR, reliability and compliance. Missing telemetry remains `unknown`; no Kubernetes/Kafka/multi-region/infrastructure migration or production deployment is activated.

Second slice ✅ local/tested: Enterprise readiness aggregation now blocks review on any control/SLO failure or unknown and requires both control evidence and SLO observations. Execution authority remains `none`.

Third slice ✅ local/tested: append-only enterprise readiness registry stores observed control/SLO evidence snapshots and derived blockers without any infrastructure, identity, backup, SLO-target or compliance mutation authority.

Fourth slice ✅ local/tested: preview-only enterprise evidence review now checks control/SLO observation freshness and derives SLO margin trends only from comparable observed values. Stale/future evidence is explicit, insufficient or unknown SLO values preserve `unknown` trend state, and no infrastructure, identity, backup, SLO-target or compliance mutation authority is introduced.

Fifth slice ✅ local/tested: Enterprise drift review compares prior and current control/SLO evidence only when both snapshots are fresh, chronologically valid and structurally comparable. Control state direction and SLO margin trend are derived from observed evidence; missing matches, unknown SLO values and stale/future evidence remain explicit blockers. No infrastructure, identity, backup, SLO-target, compliance or control mutation authority is introduced.

Sixth slice ✅ local/tested: Enterprise remediation triage now converts fresh failed/unknown controls and SLO breaches into an operator review queue while preserving stale/future evidence blockers. Triage cannot mutate controls, infrastructure, identities, backups, SLO targets, compliance state or deployments.

### Phase 18 — Full Autonomous Revenue OS
Astra detects → predicts economics → selects market → creates acquisition/content/ads → finds buyers → runs conversations → closes → verifies payment → delivers → measures actual profit → learns → reallocates.

Foundation slice ✅ local/tested: OBSERVE-only `RevenueDecisionPacket` integration composes Astra workstream recommendations, Predictive Cloud direction, capital recommendation references, demand-plan references, enterprise blockers and explicit evidence refs. Missing signals remain unknown; packets are hard-locked to `side_effects=none` and `execution_authority=none`, so no autonomous spend, outreach, payment, allocation or deployment is enabled.

Second slice ✅ local/tested: Revenue OS readiness now gates operator review on complete Astra workstream/job, forecast direction, capital candidate, demand plan and zero enterprise blockers. Packets remain OBSERVE-only with no side effects.

Third slice ✅ local/tested: governed Revenue OS packet registry now persists composed packets together with readiness state and evidence while hard-locking spend, outreach, payment, allocation and deployment execution to false.

Fourth slice ✅ local/tested: component-level freshness review now gates Astra, Predictive, Capital, Demand and Enterprise evidence by explicit observed timestamps. Missing, stale or future-dated evidence blocks operator review; no execution path is introduced.

Fifth slice ✅ local/tested: OBSERVE-only Revenue OS learning feedback links a decision packet to later commercial outcome, recognized-revenue and observed-cost evidence. Gross profit is derived only when recognized revenue and cost are both present; missing evidence remains explicit and no model-weight mutation, capital reallocation, spend, outreach, payment, allocation or deployment authority is introduced.

Sixth slice ✅ local/tested: Revenue OS learning-readiness now requires outcome evidence to occur after the decision packet and remain within an explicit freshness window. Pre-decision, stale or future-dated outcomes block learning readiness even when revenue/cost evidence is otherwise complete; no model-weight mutation, capital reallocation, spend, outreach, payment, allocation or deployment authority is introduced.

Seventh slice ✅ local/tested: append-only learning-feedback registry contracts now preserve packet-linked outcome readiness, realized gross profit, blockers and provenance for audit/history. Both learning-ready and blocked outcomes can be retained, but only learning-ready records are marked eligible for later model review; model weights, capital, spend, outreach, payment, allocation and deployment remain non-mutable.

Eighth slice ✅ local/tested: learning-ready Revenue OS evidence now produces a typed model-review feedback packet that classifies realized profitability from actual recognized revenue and observed cost only. Positive, negative, breakeven and unknown realized-GP states are descriptive only; model weights, capital, spend, outreach, payment, allocation and deployment remain non-mutable.

### Governed Control-Plane API Layer — Phases 4–18
Second-pass API layer ✅ local/tested and mounted in the hub. Health/read/preview surfaces now exist for Astra, A2A identity, Conversation OS, Revenue CRM, Advertising Brain, Predictive Cloud, Experiment/Causal analysis, Demand Genesis, Revenue Exchange, Digital Twin, Capital Review, SaaS tenancy, Enterprise readiness and Revenue OS. Repository/provider-backed surfaces mount unbound and fail closed until their canonical reader or verifier is explicitly activated; pure analysis/simulation previews remain non-mutating. All routes expose OBSERVE/SIMULATION status and explicit zero execution authority.

Current route families: `/v1/astra/*`, `/v1/a2a-identity/*`, `/v1/conversations/*`, `/v1/revenue-crm/*`, `/v1/advertising/*`, `/v1/predictive/*`, `/v1/experiments/*`, `/v1/demand/*`, `/v1/revenue-exchange/*`, `/v1/digital-twin/*`, `/v1/capital/*`, `/v1/saas/*`, `/v1/enterprise/*`, `/v1/revenue-os/*`.

Production repositories, provider credentials, trusted keys, migrations and consequential execution remain separate approval gates.

## Retain and Upgrade
- Cinematic Landing, Truth Portal, Ghost Ledger privacy concepts, Hall of Fame, Sniper Leaderboard, Live Strike Zone and Partner Network.
- Self-improving landing pages, Whale Hunter, Storm Chaser, Satellite Scout, high-ticket cinematic demos and pay-per-call.
- Partner/affiliate, done-for-you ads + SEO, agency white-label and private-data/whale-data concepts.
- Treasury/commercial proof, on-chain verification, crypto billing and agent commerce — upgraded onto current USDT/BSC + governed architecture.
- Hermes remains useful as a specialist agent/prompt layer; ATHENA is the central command authority above the existing agent workforce.

## Retire from Active Architecture
- Solana/USDC/Phantom/Anchor/Solana Pay/Helius settlement paths.
- Legacy SQLite as business source of truth.
- Legacy AI closer behaviour that invents settlement amounts or changes funnel states without evidence.
- Simulated/fabricated settlement, fake revenue and placeholder buyer activation.
- Legacy synthetic runtime augmentation, finance replay, autonomous funnel mutation and mock marketplace settlement are retired/fail-closed.
- Direct public access to allocation, activation, settlement, treasury or campaign mutation endpoints.
- Legacy public marketing/AEO publish-delete, AGI marketing publish, Solana/USDC A2A negotiation and SQLite product-registration mutation routes are retired with explicit fail-closed responses.
- Legacy public tenant/billing, Solana payout submit/verify, buyer self-serve signup, lane seat/routing, PPC charge/invoice, SQLite outbox mutation, AGI sales tick and Innovator lane-creation routes are also retired fail-closed; canonical Supabase/BSC/governed replacements remain the only active architecture path.
- `/v1/hub/intake` now converges business leads onto canonical Supabase prospect ingestion with no `lane_leads` fallback; storm alerts no longer create fake CRM prospects, and legacy outreach register/touched SQLite mutations are retired.
- Canonical prospect consent is staged as append-only grant/revoke evidence with a latest-state view and governed `/v1/consent/*` API. The old damage-consent SQLite mutation/read routes are retired, the opt-in landing page now POSTs to canonical consent, and consent recording never implies outbound send authority.
- Public hub hardening milestone: direct SQL mutation calls have been eliminated from `empire_os/hub.py`; remaining legacy carrier roster inspection is read-only and public carrier scrape/batch writers are retired.
- Public execution hardening: direct shell video rendering, public cross-agent dispatch, legacy revenue worker ticks, remote delegated scanning, AGI scout ticks and unauthenticated swarm event-file writes are retired. Cinematic landing generation is now an escaped in-memory preview (`published=false`), and media scheduling is recommendation-only.
- Legacy funnel/traffic mutation, Solana buyer auto-onboarding, public swarm worker-config writes, homeowner job/match/status transitions and carrier-application create/update/autofill routes are retired; canonical acquisition, Revenue CRM, governed matching and partner flows are the active path.
- Direct decision approval/funnel transition, legacy damage/sweep execution, unsigned hub Resend webhook, strike-pack delivery, Telegram sends, direct enrichment and legacy CRM/ICP mutation/import routes are retired; signed webhook, Source Mesh, Evidence Enrichment, Revenue CRM and governed approval/fulfilment flows replace them.
- Canonical read-boundary milestone: legacy Solana/USDC commercial reads, SQLite tenant/lane/PPC/CRM/homeowner/carrier dashboards, payout transaction builders, stale pricing surfaces and legacy outreach/sample reads are retired with explicit canonical replacement pointers. Public hub no longer exposes legacy SQLite commercial truth as an authoritative read model.
- Internal-surface boundary: raw prompt-library bodies, agent topology/process metadata, SOUL files, file-backed swarm/debug histories, legacy Resend/damage/SEO histories and single legacy lead reads are retired. Public GET surfaces no longer expose absolute server paths, private agent IPs, PIDs/restarts or raw internal prompt files.
- Legacy SKU-entitlement delivery is retired across idle-watch, warehouse, lead-engine, Skillspector, OpenCut, templates, Hermes, lead-lane, satellite-wastage and Marketingskills routes. Duplicate FastAPI route registrations were removed and a regression invariant now requires unique method+path registrations.
- Final active hub surface contract: email/copy endpoints are draft-only (`sent=false`, no execution authority) and use the canonical USDT/BSC commercial rail; legacy file-backed SEO audit ingestion is retired; mass-tort direct intake is observation-only (`persisted=false`).

## Infrastructure Gated Until Economically Justified
Docker/Kubernetes, Kafka, Redis/queues, ClickHouse/Grafana, multi-region deployment, heavy model-serving infrastructure and continuous retraining remain later-stage tools. They activate only when measured scale, reliability or revenue requirements justify the complexity.

### Empire Mail — Post-Revenue First-Party Sending Fabric

Empire Mail activates only after verified commercial revenue justifies operating dedicated mail infrastructure. Until then, Empire continues using the governed existing sender stack to reach first cash.

The Founder/Pro mailbox remains reserved for highest-value founder-led outreach. Scaled outbound moves to a separate first-party sending fabric so founder reputation is never used as the bulk delivery pool.

Empire Mail scope:
- first-party sending subdomains and mailbox pools under Empire-controlled domains;
- owned SMTP/MTA and queue workers with horizontally scalable sending capacity;
- dedicated reputation pools rather than one overloaded sender identity;
- SPF, DKIM and DMARC alignment plus bounce/complaint processing;
- global suppression and prior-contact history shared across every sending lane;
- adaptive per-mailbox, per-domain and per-recipient-provider throttling;
- reputation scoring, automatic quarantine and controlled warm-up/ramp behaviour;
- reply routing back into the canonical Empire conversation/closer system;
- delivery, bounce, complaint and reply telemetry feeding the adaptive outreach learner;
- locale/time-zone windows, duplicate prevention, opt-out handling and sender-health gates retained as production controls.

Capacity principle:

Empire's internal processing capacity should not impose an arbitrary volume ceiling. Safe outbound throughput is derived from the number of healthy sending identities multiplied by evidence-backed throughput per identity, constrained by sender reputation, provider acceptance, recipient-domain behaviour and applicable compliance requirements.

Empire Mail is not a spam-bypass mechanism and does not weaken personhood, suppression, duplicate-history, commercial-authority or evidence gates.

Activation order:
1. first verified revenue;
2. measured outbound demand and mailbox/reputation requirements;
3. dedicated Empire Mail architecture and deliverability test environment;
4. bounded sending-pool pilot;
5. independent reputation/delivery verification;
6. controlled production ramp;
7. horizontal expansion only when observed delivery and reply quality justify it.

## Immediate Execution Order
1. Complete canonical Lead Intelligence convergence and security prerequisites: keep the dedicated reader/runtime identities least-privilege, apply only reviewed Supabase lockdown slices, then activate the Intelligence Materializer on bounded real prospects before any bulk historical write.
2. Activate the staged Phase 3E outbound/reply hardening migrations and inbound runtime under the existing production gates.
3. Activate Phase 3F outcome/revenue migration and dedicated runtime identities in OBSERVE first.
4. Send/deliver the first genuine governed buyer opportunity and capture real delivery/conversion evidence.
5. Recognize the first independently verified paid outcome as actual revenue and gross profit.
6. Feed the canonical Phase 3F outcome projection into Astra/Omega/revenue intelligence calibration.
7. Supabase-backed AI Closer production state-machine gate ✅ local/tested; activate its canonical migrations, separated runtime credentials and OBSERVE worker only under production gates.
8. Phase 4 Astra Operating Layer is CURRENT in OBSERVE/local-safe engineering mode; carry the first-revenue feedback loop as a production authority gate rather than an engineering blocker.
9. Continue Phase 5 organic intelligence and Phase 6 Agent Web/A2A capability execution in parallel where they do not bypass gates. Build the Search Intelligence foundation first; stabilize its API contract, then build the Search Command Centre frontend.
10. Expand Astra operating authority only after the genuine buyer → verified payment → outcome → feedback loop proves controls and economics.

11. BSC USDT smart-contract escrow: local contract + verifier + database rail ✅;
    canonical Supabase migration ✅; external audit, production identities and mainnet contract deployment pending.
12. Empire Intelligence Fabric: canonical schema + provenance/temporal graph ← ACTIVE SUPPORT WORK;
    integrate real source adapters and TAM segmentation while primary effort completes Phase 3F outcome/revenue feedback.

## Definition of Actual Revenue
Actual revenue requires independently verifiable payment evidence tied to a real buyer, real commercial terms and the relevant Empire request/order. Escrow funding is not revenue; a verified escrow release is only revenue-eligible until a separate governed accounting event recognizes it. Modeled, forecast, quoted, pending, simulated or manually asserted values are not actual revenue.


## Commercial Recovery / Salvage Continuity

`docs/COMMERCIAL_RECOVERY_AND_REVENUE_MAP.md` is the canonical recovery and
commercialization index for legacy/half-built products and marketing plans.

It preserves multi-revenue scope across Permit, Property, Private Capital,
Storm, Satellite, Warehouse/Industrial, Search, Revenue Pulse, recovered
Retainer/Evaluation/Audit/Marketplace concepts, Enterprise/White Label and
incubation opportunities such as Oil & Gas / Energy Infrastructure.

Recovery status is not production status. Historical pricing is not current
pricing. The governed commercial catalog, runtime and canonical Supabase remain
the final truth for what is sellable, executable or recognized as revenue.


## Predictive Revenue Commercial Hierarchy — Locked 2026-09-24

Predictive Revenue is the flagship commercial engine inside Predictive Cloud.

Commercial ladder:

1. **Self-Serve Intelligence**
   - fixed-price intelligence products;
   - low-friction entry and evidence wedge.

2. **Commercial Exchange**
   - Starter **$99/mo**;
   - Growth **$249/mo**;
   - Pro **$499/mo**;
   - Enterprise **$999/mo floor**;
   - monthly membership + usage/overage;
   - corridor, capacity, territory and exclusivity economics remain governed.

3. **Predictive Revenue Enterprise**
   - Diagnostic **$25k**;
   - Command Center **$50k starting deployment**;
   - Intelligence OS **$100k starting deployment**;
   - Autonomous OS **$200k starting deployment**;
   - Private Strategic Deployment **$250k+ floor**.

The $250k+ private deployment uses an internal direct-delivery budget ceiling of
$75k and enterprise acquisition ceiling of $25k, corresponding to a 70% gross
margin at the fulfilment ceiling and 60% contribution margin after the
acquisition ceiling. These are commercial budget ceilings, not observed
historical costs.

High-ticket deployment requests are qualification/scoping events only.
They do not create contracts, payment requests, deployments or actual revenue.

Distribution strategy:
- direct multi-brand / multi-location operators;
- PE portfolio operating teams;
- Neudata for institutional data discovery;
- Snowflake / Databricks marketplace data products;
- AWS Data Exchange / Marketplace and Google BigQuery sharing when seller/KYB
  requirements are commercially practical.

Canonical references:
- `docs/PREDICTIVE_REVENUE_COMMERCIAL_LADDER.md`
- `docs/PREDICTIVE_REVENUE_PRIVATE_250K_SCOPE.md`
- `docs/PREDICTIVE_REVENUE_BUYER_DISTRIBUTION_2026-09-24.md`
