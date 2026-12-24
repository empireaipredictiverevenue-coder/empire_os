# EmpireOS Master Remaining Checklist

_Last reviewed: 2026-10-17 (revenue-first, scoped production reconciliation; older item statuses remain historical unless rechecked)._

This is the canonical execution checklist for the remaining EmpireOS build.

## 18 December 2026 — Qwen Blueprint V7 execution crosswalk

The founder-approved Qwen Blueprint V7 / Master Executive Completion, Product Development, Intelligence & Revenue Activation Directive contains 18 parts and 56 sections. Its six executive execution workstreams below are mapped to the **existing 31-workstream** `empire_os/completion_capability_registry.py`. This is an index into the existing checklist and registry, not a second project tracker. No existing checkbox is changed or marked complete by this mapping.

| Qwen execution workstream | Existing capability-registry keys | Execution boundary |
|---|---|---|
| **A — Restore operational truth** | `control_plane`, `founder_console`, `observability_reliability`, `data_cloud`, `revenue_truth` | Reconcile blueprint, product/agent inventory, production and staging evidence, blocked/failed work, disconnected capabilities, approvals, accountable owners and existing queues. Revalidate historical findings against current runtime evidence. |
| **B — Restore and enhance intelligence** | `data_cloud`, `signal_sensor_mesh`, `intelligence_fabric`, `predictive_cloud_quant`, `search_intelligence`, `vertical_intelligence`, `digital_twin`, `experiment_causal`, `model_agent_intelligence`, `economic_memory`, `observability_reliability` | Complete Predictive Cloud, source freshness, Search Fabric, JEV, scientific intelligence, RAZOR, Data Foundry, Intelligence Graph, Intelligence Forge, memory, model routing, predictive validation and reliability using existing owners. |
| **C — Finish commercial products** | `commercial_exchange`, `product_factory`, `saas_network`, `a2a_commerce`, `fulfilment_outcomes`, `payments_settlement`, `revenue_truth` | Finish existing product functionality, customer experience, documentation, pricing, rights, fulfilment and product-specific acceptance. No duplicate catalogue, exchange or checkout. |
| **D — Activate revenue** | `buyer_acquisition`, `outreach_deliverability`, `conversation_closer`, `voice_calls`, `marketplace_auction`, `revenue_exchange`, `revenue_crm`, `payments_settlement`, `fulfilment_outcomes`, `revenue_truth` | Progress qualified buyers, eligible data distribution, diagnostics, subscriptions and approved campaigns through onboarding, payment, fulfilment and customer-outcome verification. Run legitimate revenue work alongside engineering. |
| **E — Close the learning loop** | `economic_memory`, `experiment_causal`, `revenue_truth`, `digital_twin`, `predictive_cloud_quant`, `revenue_crm` | Verify authenticated outcomes, delivery evidence, financial reconciliation, Economic Memory, forecast calibration, attribution, model/product improvement, retention and profitability. |
| **F — Scale proven capabilities** | `product_factory`, `saas_network`, `marketing_media`, `search_intelligence`, `buyer_acquisition`, `fulfilment_outcomes`, `capital_allocator`, `observability_reliability` | Expand only products and acquisition/delivery processes with legitimate demand, accepted delivery, verified economics, repeatability and operational capacity. |

### Revalidation rules

- The Qwen directive's reported AgentOS counts (1,463 blocked jobs and 227 failed jobs), inactive orchestrator and non-operational live Engineering bridge are historical findings through 23 November 2026, not current counts. Revalidate against the live runtime before acting or reporting.
- The historical Intelligence Forge `FORGE_SOURCE_OR_CLOUD_HOLD`, four compiled Data Foundry products, 97 tests, outstanding forecast validation, customer-value evidence, commercial data rights and restricted distribution must likewise be rechecked against current source, cloud, rights and customer evidence.
- Preserve the existing 31 registry workstreams and canonical owners. Add no duplicate department, agent platform, database, model router, marketplace, CRM, memory store or project tracker.
- A code path, checkbox, test pass, simulation or forecast is not production proof, customer acceptance, collected revenue or verified gross contribution.
- Keep founder approval gates for external communications, publishing, paid spend, payments, contracts, migrations, destructive changes, production activation and authority expansion.


## 17 October 2026 — Revenue-first founder checkpoint (work from here)

**Operating instruction:** `docs/FOUNDER_DIRECTIVE_OS.md`, commit `2058fcac`. Finish and reuse working systems before starting more infrastructure; remove unjustified internal bureaucracy; respect previous approvals, real privacy/security/financial responsibilities, and truthful production evidence. Work by commercial outcome, not checklist volume. The 595 historically checked and 285 historically open tasks are a backlog, **not** a direction to launch 285 new projects.

**Active execution order, using existing teams and existing release controls:**

- [x] Empire AI revenue-first operating priority saved to Founder Directive OS (17 Oct); no new agent or server.
- [x] Lead Smart US roofing buyer/founder go-live approvals and the exact published landing `/roofing` verified; buyer says its Direct route and original ANI are configured. This is not independent buyer-leg proof or payability.
- [ ] First genuine accepted and payable customer event. Lead Smart supervised 19 Oct 10:00–12:00 Chicago pilot remains **disabled**; stop and five-site-handoff tests passed. Resolve only factual recorded-call consent/handling, receiving route/ANI evidence, human monitor, and close-to-launch source freshness; no duplicate buyer approval, test calls or mandatory paid lawyer.
- [ ] Organic visitor acquisition: `/roofing` currently HTTP 200 **noindex**. The two homeowner-guide source pages are committed in `a7da3591` (17 Oct; two source tests and TypeScript passed), but the public URLs remain HTTP 404 until reviewed build/publication. Both guides remain `noindex` in source pending editorial/indexation approval. Complete ASTRA's existing flagship/SEO release without overwriting concurrent website changes; do not promise immediate Google traffic.
- [x] **Offline combined-site QA only (17 Oct):** ASTRA orbital-A homepage preview `81600461` + homeowner guide source `a7da3591` jointly built in an isolated temporary directory: 22/22 Next.js static pages, TypeScript PASS, and six Chromium desktop/mobile/small-screen checks PASS. The guides have no call links or forms and remain `noindex`. Source evidence: `docs/evidence/flagship_combined_roofing_guides_local_qa_20261017.json`. This is **not** ASTRA owner-worktree integration or production publication; public guide URLs remain 404.
- [x] **ASTRA isolated branch source integration (17 Oct):** reviewed source commit `a7da3591` cherry-picked safely into clean existing `feature/flagship-orbital-hero-20261017` at commit `03f847fc`; 22/22 static pages, TS PASS, 6/6 desktop/mobile/small roofing guide checks and 4/4 homepage viewport checks pass directly on integrated ASTRA branch. **Visual release still open:** actual header logo does not faithfully match the orbital-A rings in founder Library reference `Empire AI Buyer Readiness Guide(4).png`; resolve this exact branding difference before final founder review. Keep protected buyer-approved `/roofing` source unchanged. Add approved internal discovery links for guides only as part of the coordinated ASTRA release; no public deployment or indexation claim.
- [ ] Convert current warm buyer/consultancy/affiliate conversations into one actual scoped product/buyer agreement and verifiable payment/fulfilment. Prioritise follow-ups with buying intent; no general mass outreach or paid traffic until separately approved.
- [ ] **Main agent Git closeout:** 17 Oct audit found **192 changed/untracked working-tree paths**, including two files both staged and further edited (`MM`), plus generated `.next_pre_*` builds. Codex's current managed sandbox shows `.git` read-only; Git-capable operator must review and commit changes in narrowly owned, tested groups (website, CRM, commercial, SEO, docs) rather than using `git add .` or claiming all changes are ready. Preserve another agent's work and root-owned paths; no automatic live deployment/restart.
- [ ] Each completion needs a demonstrated real-world outcome and a concise evidence link: live URL/accepted buyer event/real payment when applicable. Tests and files alone do not equal revenue.

**Audit note:** This checkpoint supersedes the *priority order* of older architecture-heavy tasks, but does not silently mark historic tasks completed or waive real-world legal/authority restrictions. No new infrastructure is approved by this checklist.

**DONE rule:** code + tests + live runtime + canonical data + Founder surface where applicable. A file existing by itself is not completion.

## Current checkpoint

Competitor-audience intelligence is live through Account Intelligence Brief + Claim Critic. Buyer State, Next-Best Action and the Account / Buyer Digital Twin are live and verified in the Founder Console.

Current truth:
- research evidence is not buyer intent
- buyer/commercial intent remain false unless observed
- forecasts/scores are not revenue
- payment request is not payment
- payment is not recognized revenue
- recognized revenue is not realized gross profit

## Intelligence Router / Model Upgrade Layer — ACTIVE

Canonical rule:
**intelligence is replaceable; authority is separate.**

- [x] Existing provider/model registry retained
- [x] Existing cost/capability/reasoning-aware Model Router retained
- [x] Capability-level Intelligence Router — CODED
- [x] Quantitative tasks route to deterministic Quant Brain by default
- [x] Local-fast / local-reasoning intelligence classes
- [x] Frontier-fast / frontier-reasoning classes
- [x] Ensemble class
- [x] Future general-intelligence compatibility slot
- [x] Future superintelligence compatibility slot
- [x] No current AGI/ASI availability claim
- [x] Intelligence level does not inherit execution authority
- [x] AGI Control API exposes intelligence architecture and route preview
- [x] ATHENA plan steps (implemented through existing Astra Executive interfaces) request intelligence capability, not model/provider
- [x] Intelligence Router registered in Control Fabric
- [x] Intelligence Router assigned to Strategy, R&D and Engineering departments
- [x] Architecture regression locks router authority to OBSERVE
- [x] Live route verification against installed EmpireOS model registry
- [x] Benchmark current local model against stronger candidate model(s)
- [ ] Matched-pair workload calibration replaces model-quality priors
- [ ] Department-specific model routing profiles
- [ ] Shadow-evaluation path for newly discovered models
- [ ] Automatic promotion/demotion based on verified quality/cost/latency evidence

Canonical architecture:
`docs/INTELLIGENCE_ROUTER_ARCHITECTURE.md`

## AGI / World Model / JEPA integration — ACTIVE / RESEARCH

Canonical source documents:
- `docs/AGI_INTELLIGENCE_ARCHITECTURE.md` — detailed 19-stage cognitive/agentic decomposition.
- `docs/EMPIRE_WORLD_MODEL_AND_INTELLIGENCE_INTEGRATION_V1.md` — World Model, JEPA, IFOR/EIF/IFOS and Predictive Cloud integration contract.
- `docs/agi/EMPIRE_AGI_ARCHITECTURE_RECONCILIATION.md` and `docs/agi/EMPIRE_AGI_23_SKILL_PORTFOLIO.md` are in open draft PR #181; its ten strategic layers and 23 capability/skill topics are not yet merged.

Founder command-authority direction (24 December 2026):
**ATHENA is the central intelligence and command authority across Empire AI.** Preserve the existing Astra Executive implementation and interfaces as bounded components under ATHENA; Astra is not a peer or competing command authority. Do not create a second executive.

Architecture levels — keep distinct:
- 10 strategic architecture layers.
- 23 lesson-derived AGI capabilities / candidate skills mapped across those layers; these are not 23 separate architecture layers or runtime services.
- 19-stage detailed cognitive/agentic decomposition beneath the strategic layers.

Existing evidence:
- [x] Wave 26 active World-Model learner and Wave 27 scientific-agent/falsification handoff recovered; historical synthetic results and limitations recorded in the 24 December capability-gap audit. Original isolated source recovery remains blocked pending out-of-band verification of the old server host key.
- [x] World Model V1 read-only opportunity projection exists on open draft PR #185, reusing Opportunity Radar, Factory Intake, Evidence Router and Opportunity History; 13 focused test methods. The original code head passed EmpireOS CI run `50402705786`. Later CI run `51676675259` passed the World Model/Search Fabric and Fast Gate jobs but failed two CRM PostgreSQL jobs because the disposable fixture hard-coded role `ubuntu` without creating it. Corrected the test fixture only in commit `f941cc2d32146b5627be75e75b1e760fdf54e3aa` by pinning `initdb -U ubuntu`; new CI verification is pending. PR remains open/draft, unmerged and not production-activated.
- [x] The 18 December architecture note defines the wider physical, spatial, natural, social, scientific, digital and commercial World Model scope and JEPA research tracks; its current documentation-only PR head is awaiting CI.
- [ ] PR #186 is stacked on PR #185. Its last verified head `c3ef710986948910cc1586e20cbcd7dd5d543527` passed CI run `50918119676`, but PR #185 has since advanced with multiple documentation-only commits; sync the stack only through its existing owner workflow, not by an unapproved rebase or merge.
- [ ] Recover the original Wave 26/27 source worktree and reproduce the historical experiments after the old server identity is verified; do not bypass SSH host-key checks.
- [ ] Establish a reproducible JEPA experiment with rights-cleared data, pinned checkpoints, leakage-safe splits, baselines, calibration, OOD/falsification tests and cost measurements. No JEPA training implementation or production checkpoint is currently verified.
- [ ] Integrate the current World Model projection only through the existing canonical owners and after the existing draft PR receives its required approval; no new database, memory store, world-model service or timer.
- [ ] Recover the actual MEMOS source/API and verify its relationship to EmpireDB and the bounded OLATH connection contract. Keep MEMOS, G-Brain, OLATH and Economic Memory as distinct owners.
- [ ] Preserve IFOR as the wider intelligence system, EIF as the internal inference-execution capability and IFOS as a separate standalone product. Do not merge their repositories or release identities.

Detailed source reconciliation and gap register: [PR #181 capability-gap audit](https://github.com/empireaipredictiverevenue-coder/empire_os/blob/founder/empire-agi-skills-draft-20261212/docs/agi/EMPIRE_AI_CAPABILITY_GAP_AUDIT_20261224.md). This is a draft evidence document, not a merge or activation approval.

## Quant Brain / Decision Verification — ACTIVE

- [x] Quant Brain deterministic core mounted in main EmpireOS Hub
- [x] Bayesian update primitive
- [x] Expected economics
- [x] Brier calibration
- [x] Log-loss calibration
- [x] Reliability/calibration bins
- [x] Risk-adjusted scoring
- [x] Deterministic Monte Carlo simulation
- [x] Value of Information
- [x] Portfolio concentration
- [x] Typed Quant Decision Packet — CODED
- [x] Decision Packet fails closed with explicit missing fields
- [x] Verified product policy economics flow into Quant inputs
- [x] Probability/uncertainty/confidence/time-to-revenue remain UNKNOWN unless supported
- [x] Automatic Opportunity Quant Review stage — CODED
- [x] Quant Review inserted into canonical Opportunity Loop — CODED
- [x] Astra Executive consumes Quant missing-evidence state — CODED
- [x] Predictive Intelligence registered as a Data/Quant capability
- [x] Quant/Predictive Intelligence remain OBSERVE-only in Control Fabric
- [x] Verified-cohort Predictive Intelligence engine — CODED; product-specific terminal outcomes only
- [x] Predictive Intelligence → Opportunity Normalizer Quant-input bridge — CODED
- [x] Targeted decision-maker department adapter — CODED; first-party/authoritative evidence only
- [x] Department worker field-level success checks for Predictive Intelligence — CODED
- [x] Cortex verified-outcome provenance exported for learning/memory — CODED
- [x] Astra department execution → episodic Economic Memory bridge — CODED
- [x] Verified Cortex outcome → outcome-conditioned Economic Memory bridge — CODED; DONE work alone is never outcome truth
- [x] Predictive Cloud status exposes Economic Memory read surface — CODED
- [x] Live Opportunity/Quant loop proof — 24 candidates, 13 research observations, 15 normalized scores, 21 QUALIFY / 3 DISCOVER, 0 fabricated Quant packets — 2026-09-22
- [x] Live EmpireOS verification of Quant endpoints and opportunity Quant Review
- [ ] Calibrated probability-of-success source from verified outcome cohorts
- [ ] Calibrated time-to-revenue distributions
- [ ] Prediction intervals / coverage monitoring
- [x] Forecast-vs-actual calibration board — CODED + LIVE-VERIFIED fail-closed on zero verified outcomes (2026-10-02)
- [ ] Causal/experiment decision packet integration
- [ ] Capital/portfolio packet integration
- [ ] Economic Memory feedback from Quant prediction → verified outcome

## Predictive Cloud convergence — ACTIVE / IMPORTANT

Master architecture: `docs/EMPIRE_MASTER_ARCHITECTURE.md`

Canonical name and hierarchy:
**Empire AI → EmpireOS → Predictive Cloud → Predictive Revenue + wider business/economic intelligence.**

Architecture:
- [x] Restore **Predictive Cloud** as the canonical umbrella name
- [x] Define `docs/PREDICTIVE_CLOUD_ARCHITECTURE.md`
- [x] Keep Predictive Revenue as the commercial/revenue-truth core
- [x] Preserve OBSERVED / INFERRED / FORECAST / SCENARIO / VERIFIED OUTCOME separation
- [x] Inventory existing modern analytics/intelligence modules
- [x] Align canonical architecture/strategy documents to Predictive Cloud naming; historical files may retain prior wording
- [x] Canonical Predictive Cloud runtime status contract — CODED
- [x] Read-only Founder API `/v1/predictive-cloud/status` — CODED
- [x] Predictive Cloud 5-minute status timer packaging — STAGED

Data & Decision Intelligence:
- [x] Revenue Intelligence scoring/expected-value foundation exists
- [x] Conversion Intelligence funnel/bottleneck analysis exists
- [x] Revenue Pulse foundation exists
- [x] Market Sweeps / Revenue GPS foundation exists
- [x] Search / AEO / GEO / recommendation intelligence foundation exists
- [x] Experiment Analysis foundation exists
- [x] Trend / Regime foundation exists
- [x] Digital Twin analysis foundation exists
- [x] Quantitative Intelligence architecture exists
- [x] TimesFM shadow forecast adapter exists
- [x] Omega / Cortex evidence + learning foundations exist
- [ ] Retire/migrate the legacy SQLite `agents/data_analysis_agent.py` concepts into canonical Supabase/Intelligence Fabric reads
- [ ] Unified descriptive analytics: counts, distributions, cohorts, trends, rolling windows, freshness/missingness
- [ ] Unified diagnostic analytics: funnel/segment/source/market/product decomposition and anomaly explanations
- [ ] Unified predictive analytics: demand/revenue/GP/conversion/churn/capacity/search forecasts with uncertainty
- [ ] Unified prescriptive layer: next-best decision + risk-adjusted expected value + value-of-information
- [ ] Unified causal layer: experiments/holdouts/incrementality/forecast-vs-actual
- [x] Calibration board: Brier/forecast error/interval coverage/drift where applicable — CODED + LIVE-VERIFIED; unsupported metrics remain UNKNOWN without verified cohort (2026-10-02)
- [ ] Risk & resilience read model: downside, concentration, capacity and operational risk
- [ ] Capital/portfolio read model: expected return, capital at risk, opportunity cost and diversification
- [ ] Economic Memory join across prediction → action → verified outcome
- [x] Predictive Cloud API/read-model convergence
- [x] Predictive Cloud Founder Console surface
- [ ] Real production evidence through the full prediction → outcome → calibration loop

Predictive Cloud truth rule:
**A prediction can guide a decision; only observed evidence can establish an actual, and only governed verified commercial evidence can establish revenue.**

## Autonomous Predictive Cloud / Opportunity Loop — ACTIVE

Operating model:
**Sensor Mesh → Opportunity Radar → Research → Opportunity Factory → Predictive
Cloud/Quant → ATHENA → AI research/plan/build → GTM/conversation → payment/
fulfilment → verified outcome → Economic Memory → next opportunity.**

Already implemented:
- [x] Opportunity Factory deterministic assessment foundation
- [x] Market Sweeps / Revenue GPS
- [x] Community Intent
- [x] competitor market-gap intelligence
- [x] Geo Scheduler exploration/exploitation policy
- [x] Astra Observer
- [x] Astra allow-listed internal dispatcher
- [x] Founder Directive OS automatic planner
- [x] Empire Coder orchestration foundation
- [x] Autonomous Execution Bus foundation
- [x] Predictive Cloud Opportunity Radar — CODED
- [x] bounded Opportunity Radar public-research executor — CODED
- [x] Astra Radar → Research → Factory Intake internal job chain — CODED
- [x] truth-preserving Opportunity Factory intake bridge — CODED
- [x] Evidence normalizer keeps per-score semantic class/provenance and refuses to use search-result counts or competitor gaps as demand — CODED
- [x] combined Radar → Research → Factory Intake → AI Planner loop runner — CODED
- [x] 30-minute autonomous Opportunity Loop user-timer packaging — STAGED; Astra may invoke more frequently but the loop freshness guard prevents duplicate work
- [x] Opportunity Loop freshness/dedupe guard — 15-minute minimum interval CODED
- [x] Astra dispatches one canonical Opportunity Loop refresh job — CODED
- [x] canonical autonomous-loop doctrine
- [x] canonical full-business plain-text architecture

Verification / activation:
- [x] Pull latest branch onto EmpireOS — VERIFIED at `219429cd`
- [x] Run Opportunity Radar / research / Factory Intake / AI Planner / loop / Astra focused tests — 28 passed
- [x] Run one real OBSERVE Opportunity Loop against current snapshots — 24 radar candidates / 5 researched / 7 observations / 3 AI plans queued
- [x] Confirm bounded real Opportunity Research produces observations only — VERIFIED; no buyer intent/revenue authority inferred
- [x] Confirm Factory Intake blocks missing normalized signals rather than inferring them — VERIFIED; 24/24 blocked, 0 factory-ready
- [x] Install/enable autonomous Opportunity Loop timer if tests pass
- [ ] Confirm Astra dispatcher invokes one deduped Opportunity Loop without external mutation

Next wiring:
- [x] Normalize Radar + research evidence into Opportunity Factory readiness contract — evidence-backed normalizer CODED for observed commercial stages, verified product economics and approved-buyer distribution; unsupported dimensions remain UNKNOWN
- [x] Automatically generate bounded missing-evidence plans per candidate — AI planner queued 3 deduplicated PLAN jobs from live cycle
- [ ] Feed validated candidates into Astra workstream ranking
- [ ] Add Storm / Permit / Property / Search AI Recommendation / Private Capital
      / Corporate Change / Government Spend / Legal node inputs to Radar
- [ ] Add TAM / new-industry / new-country opportunity classes
- [ ] Add productization / partner / distribution / pricing mismatch opportunity classes
- [ ] Dedupe opportunity history across cycles and preserve lifecycle
- [x] Add DISCOVER → QUALIFY → VALIDATE → EXPERIMENT → PROVE → SCALE lifecycle — CODED with evidence-first stage promotion
- [ ] Expose full Radar / research / blockers / opportunity lifecycle in Founder Console
- [x] Aggregate Predictive Cloud runtime status read surface — CODED
- [ ] Feed verified outcomes into opportunity calibration / Economic Memory
- [ ] Daily Results: what AI found, researched, advanced, blocked, proved and learned

Autonomy target:
- [ ] Safe internal work advances continuously without repeated founder approval
- [ ] Existing standing authority handles approved bounded external workflows
- [ ] Founder involvement is reserved for genuine consequential gates
- [ ] System keeps pursuing evidence-backed commercial opportunities while founder is away

## ATHENA Command / Existing Astra Executive & Department Operating System — ACTIVE

Canonical organization:
**Founder → ATHENA (central intelligence and command authority) → Department → Agent/Tool → Control Fabric → Outcome.**

The existing Astra Executive code and interfaces remain preserved as bounded implementation under ATHENA where applicable; they do not establish a second or peer command authority.

- [x] Astra Executive world-state / goal / plan / delegation foundation — CODED
- [x] Typed memory scope attached to executive plan steps — CODED
- [x] Department ownership attached to every Astra executive plan step — CODED
- [x] Canonical department registry — CODED
- [x] Strategy & Executive department
- [x] Marketing & Growth department
- [x] Sales & Revenue department
- [x] Research & Development department
- [x] Product department
- [x] Engineering & Platform department
- [x] Data, Quant & Predictive Intelligence department
- [x] Market & Opportunity Intelligence department
- [x] Customer & Revenue Operations department
- [x] Operations & Fulfilment department
- [x] Finance & Capital department
- [x] Risk, Legal & Compliance department
- [x] Partnerships & Distribution department
- [x] All canonical department components registered in Control Fabric — CODED
- [x] Architecture regression prevents orphaned Astra delegate targets — CODED
- [x] Predictive Cloud status exposes department organization/coverage — CODED
- [x] 13/13 canonical departments live-verified as fully registered with no missing components — 2026-09-22
- [x] Core intelligence/org regression — 73 passed, 1 dependency deprecation warning — 2026-09-22
- [x] Live runtime verification of Astra Executive snapshot on EmpireOS — VERIFIED 2026-09-22: primary goal `advance_first_verified_revenue`, 8 plan steps, 8 auto-dispatch eligible, 0 founder gates
- [ ] Department scorecards from live KPIs
- [x] Department work queues / budgets / review cadence — LIVE VERIFIED 2026-10-02; budget ledger fail-closes unconfigured resource caps and grants no spend authority
- [x] Astra automatic dispatch from executive plan into eligible department queues — LIVE VERIFIED 2026-09-22: 8/8 eligible steps queued, 0 authority-blocked, 0 unowned
- [x] Department execution spine live proof — 8 processed, 3 DONE, 5 BLOCKED, 0 FAILED; queue drained with 0 ready/running
- [x] Obsolete `specialist_adapter_required` work can reopen deterministically after adapter rollout — CODED
- [x] Genuine evidence blockers remain blocked and do not hot-loop — CODED
- [x] Department work queue persists across process restarts and uses atomic checkout/leases — CODED
- [x] Unsupported department adapters fail BLOCKED rather than fake completion — CODED
- [x] Safe internal adapters: Product Catalog, Buyer Capacity, Opportunity Loop, Predictive Cloud Status — CODED
- [x] Empire Coder department work bridges to governed PLAN jobs only — CODED
- [x] Astra plan evaluator reports DONE/BLOCKED/FAILED/IN_PROGRESS without claiming success — CODED
- [x] Department heartbeat systemd service/timer — STAGED, live activation pending
- [x] Executive plan-vs-outcome evaluation / feedback loop — LIVE VERIFIED 2026-10-02; causal attribution requires explicit canonical outcome refs and remains zero without verified outcomes
- [ ] Founder Console department command surface

Canonical docs:
- `docs/DEPARTMENT_OPERATING_ARCHITECTURE.md`
- `docs/MARKETING_DEPARTMENT_BLUEPRINT.md`
- `docs/RD_DEPARTMENT_BLUEPRINT.md`
- `docs/STRATEGY_DEPARTMENT_BLUEPRINT.md`

## Autonomous Business Loop — CURRENT PARALLEL FOUNDATION

Canonical objective: connect the existing systems into one continuously operating
business loop rather than continue building isolated modules.

- [x] Save canonical master architecture
- [x] Opportunity Radar code + 15-minute timer staged
- [x] Astra safe internal refresh path includes Opportunity Radar
- [x] Autonomous Revenue OS foundation exists
- [x] Autonomous Execution Bus foundation exists
- [x] Founder Directive OS exists
- [x] Empire Coder exists
- [x] Control Fabric exists
- [x] Canonical Opportunity Loop collapses Radar / research / Factory intake / AI planning into one scheduler path
- [x] Opportunity Loop continues discovery after the current commercial loop completes
- [x] Opportunity Loop has freshness/dedupe protection against repeated research/AI plans
- [ ] Classify every major subsystem: CONNECTED / NEEDS WIRING / LEGACY / RETIRED
- [ ] Wire remaining Sensor Mesh domains -> Opportunity Radar
- [x] Wire Opportunity Radar -> bounded research -> Opportunity Factory readiness
- [ ] Wire Opportunity Factory -> Astra work queue — CANONICAL Opportunity Loop registered with Astra/Control Fabric; normalized Factory evidence completion + live verification pending
- [x] Wire Astra -> automatic research / analysis / enrichment / planning — LIVE VERIFIED 2026-10-02
- [ ] Wire safe research/build tasks -> Empire Coder — AI planner now queues deduplicated PLAN jobs from Radar + research + Factory blockers; reversible IMPLEMENT promotion still pending
- [ ] Wire product/GTM preparation -> governed external execution
- [ ] Wire Conversation OS -> terms/payment/fulfilment progression
- [ ] Wire verified outcomes -> Economic Memory / calibration — verified Cortex outcome → Economic Memory CODED; opportunity/Quant prediction → action → outcome calibration join still pending
- [x] Expose aggregate autonomous-loop/Predictive Cloud status in Founder read API — CODED
- [ ] Build full visual autonomous-loop status in Founder Console
- [ ] Prove one real opportunity through the complete autonomous loop

Operating rule:
safe reversible internal work should continue automatically; founder attention is
reserved for genuine consequential gates.

## Competitor Audience Graph

- [x] Public evidence discovery
- [x] Company/entity resolution
- [x] Same-page competitor evidence
- [x] Canonical Supabase persistence
- [x] Dedupe across repeated sweeps
- [x] Relevance filtering / junk-result rejection
- [x] First-party direct-site observation
- [x] Founder Console projection

## Competitor Research Intelligence

- [x] Research-priority score
- [x] Evidence stacking
- [x] Omega/Cortex context adapter
- [x] Deep-account-research routing
- [x] Additional-evidence routing
- [x] Bounded public research executor
- [x] Account Intelligence Brief
- [x] Claim Critic
- [x] Unsupported commercial claims fail closed

## Buyer State Evidence Stack — DONE

- [x] Merge entity + prospect + qualification + supported claims
- [x] Represent factual states separately:
  DISCOVERED -> ICP_MATCH -> SIGNAL_ACTIVE -> RESEARCHED -> READY -> CONTACTED -> ENGAGED -> CONVERSATION -> COMMERCIAL_INTENT -> TERMS -> PAYMENT_PENDING -> PAID -> FULFILLED -> EXPANSION
- [x] Unknown states stay unknown
- [x] Competitor evidence must not equal buyer intent
- [x] Qualification score must not equal commercial intent
- [x] Expose buyer-state stack in Founder Console
- [x] Add tests against false promotion

## Next-Best Action engine — DONE

- [x] Research more
- [x] Enrich identity
- [x] Verify decision-maker
- [x] Prepare buyer review
- [x] Hold
- [x] Conversation follow-up
- [x] Terms candidate
- [x] Payment review
- [x] Fulfilment review
- [x] No autonomous jump across founder/commercial gates
- [x] Show NBA reasoning/evidence in Founder Console

## Account / Buyer Digital Twin — DONE

- [x] Company identity
- [x] Public evidence
- [x] Competitor relationships
- [x] Qualification history
- [x] Research history
- [x] Outreach history
- [x] Replies/conversation
- [x] Commercial state
- [x] Terms/payment/fulfilment
- [x] Outcomes
- [x] Realized revenue / GP
- [x] Uncertainty explicitly represented

## Cortex learning loop — IMPLEMENTATION DONE / REAL OUTCOME PROOF PENDING

- [x] Research evidence as features only
- [x] Replies as observed outcomes
- [x] Verified commercial outcomes as labels
- [x] Payment + fulfilment + recognized revenue required for verified-customer learning
- [x] No learning from forecasts as if they were outcomes
- [x] No synthetic commercial labels
- [x] Calibration / feedback loop

## Competitor mining at scale

- [x] More competitors per market
- [x] More Denver roofing companies
- [x] Customer/case-study ecosystem
- [x] Testimonial companies
- [x] Partner ecosystem
- [x] Public review/company overlap
- [x] Comparison pages
- [ ] Search overlap — PARKED: provider evidence unavailable; canonical roster is non-blocking
- [x] Ads/offers/creative tracking
- [x] Jobs/hiring signals
- [x] Events/webinars
- [x] Public company activity
- [x] Competitor audience overlap map
- [x] Underserved audience finder
- [x] Territory heatmap
- [ ] Share-of-voice / search presence — PARKED: optional SERP overlay; provider reliability does not block downstream intelligence
- [x] Feed TAM + Revenue GPS + GTM + Search Intelligence

## Automate recurring intelligence

- [ ] Scheduled competitor sweeps — execution cadence not independently verified in 17 Oct timer review; do not count a configured intention as a live schedule
- [ ] Evidence refresh
- [ ] Freshness/expiry
- [ ] Changed-page detection
- [ ] Research-on-change
- [x] Automatic Founder snapshot refresh
- [x] Service/timer health
- [ ] Bounded retry/provider fallback
- [ ] Search Fabric provider reliability improvement

## Buyer acquisition / commercial loop

- [ ] Continue real outbound
- [x] Improve target quality using account intelligence
- [x] Legitimate decision-maker enrichment
- [x] Buyer review creation
- [x] Governed outbound intent
- [ ] Genuine positive/commercial reply
- [x] Evidence-backed one-page opportunity brief
- [ ] Capacity/territory/delivery-route capture
- [ ] Closer case
- [ ] Actual product-bound order
- [ ] Commercial terms
- [ ] Founder gate where required
- [ ] USDT/BSC payment request
- [ ] Verified payment evidence
- [ ] Fulfilment
- [ ] Outcome capture
- [ ] Revenue recognition
- [ ] Realized gross profit

## Managed Service first-cash offer

- [x] Offer defined
- [x] $1,500 pilot economics defined
- [x] Acquisition/fulfilment ceilings defined
- [x] Move managed_service v2 through deterministic catalog verifier
- [x] Verify commercial evidence rows
- [x] Activate approved product version
- [ ] Bind first real buyer
- [ ] First verified paid pilot
- [ ] First fulfilled pilot
- [ ] First recognized revenue
- [ ] First measured GP

## Founder Console

- [x] Property surface
- [x] Private Capital surface
- [x] Permit surface
- [x] Competitor audience surface
- [x] Research-priority surface
- [x] Omega/Cortex context
- [x] Account research
- [x] Account Intelligence Brief
- [x] Buyer State
- [x] Next-Best Action
- [x] Account digital twin
- [x] Market opportunities
- [x] Competitor graph visualization
- [x] Real funnel
- [x] Terms/payment/fulfilment — LIVE FOUNDER SURFACE VERIFIED 2026-10-02; underlying commercial stages remain evidence-gated
- [x] Recognized revenue/GP — LIVE FOUNDER SURFACE VERIFIED 2026-10-02; current recognized revenue/GP truth remains zero
- [x] Revenue Pulse — LIVE VERIFIED 2026-10-02
- [x] Storm Leads Multiplier
- [x] Market Sweeps — LIVE VERIFIED 2026-10-02 via Revenue GPS
- [x] Live system/service health — LIVE VERIFIED 2026-10-02 via `/v1/founder-ops/status`
- [x] Premium frontend/3D interaction work

## Revenue Pulse

- [x] Canonical Supabase inputs only
- [x] Real funnel conversion
- [x] Real revenue
- [x] Realized GP
- [x] Leak detection
- [ ] Opportunity alerts
- [ ] Market/niche/territory rollups
- [x] Founder dashboard integration

## Market Sweeps / Revenue GPS

- [x] Scheduled market scanning — live hourly timer
- [x] Observed commercial-demand state from replies/terms/payments
- [x] Competitor-pressure research proxy from observed competitive evidence
- [ ] Supply gaps
- [x] Opportunity/research evidence queue
- [x] Product candidate recommendation when verified product + approved-buyer evidence exists
- [ ] Economics estimate clearly marked prediction
- [ ] Feed research/NBA
- [ ] Founder market-opportunity view

## Storm Leads Multiplier

- [ ] Restore/confirm storm tracker pipeline
- [ ] Storm/event detection
- [ ] Affected businesses/properties
- [ ] Scoring
- [ ] Enrichment
- [ ] Buyer/product matching
- [ ] Founder dashboard
- [ ] Commercial path
- [ ] No fake storm opportunities

## Permit Intelligence

- [x] Canonical evidence exists
- [ ] Convert observed permit signals into proper opportunities
- [ ] Buyer/product matching
- [ ] Economics
- [ ] Recurring feed/API product
- [ ] Monetization proof

## Property Intelligence

- [x] Evidence surface live
- [ ] Opportunity extraction
- [ ] Prioritization
- [ ] Economics
- [ ] Commercial offer
- [ ] Paid proof

## Private Capital / Roll-Up Intelligence

- [x] Runtime/snapshot infrastructure exists
- [ ] Acquire genuine canonical PE/company evidence
- [ ] Segment roll-up markets
- [ ] Target/member graph
- [ ] Opportunity detection
- [ ] Deal-intent evidence
- [ ] Enterprise offer
- [ ] Paid proof
- [ ] Never fabricate PE evidence

## Search / SEO / AEO / GEO product family

- [x] Core Search Intelligence foundation exists
- [ ] Finish native Rank-Math-style product
- [ ] Technical SEO audits
- [ ] Content opportunities
- [ ] SERP tracking
- [ ] AI citation tracking
- [ ] Competitor content gap
- [ ] AEO/GEO
- [ ] Reporting/dashboard
- [ ] Sellable plans/API/white-label
- [ ] Real customer proof

### Organic + AI Recommendation Intelligence — ACTIVE BUILD

Current product contract:
**organic search visibility + observed AI answer presence + citations + explicit
recommendations + competitor recommendation gaps + attributable commercial
outcomes.**

Truth boundary:
- observed recommendation evidence is not a hidden AI ranking;
- share-of-observed-recommendations is not market share;
- Empire never guarantees that ChatGPT, Google or another answer engine will
  recommend a business;
- missing captures remain UNKNOWN;
- only recognized canonical revenue can be reported as actual revenue.

Implementation state:
- [x] Evidence model for captured AI answers/recommendations — LIVE VERIFIED 2026-10-02
- [x] Recommendation visibility analysis — LIVE VERIFIED 2026-10-02
- [x] OBSERVE API: `/v1/search/recommendation-visibility/preview` — LIVE VERIFIED 2026-10-02
- [x] Sellable product contract: `organic_ai_recommendation_intelligence` — LIVE VERIFIED 2026-10-02
- [ ] Organic SERP baseline from Search Fabric
- [ ] Real AI-answer observation adapters / evidence capture
- [ ] Brand mention/citation/recommendation history
- [ ] Competitor share-of-observed-recommendations trend
- [ ] Recommendation-gap query portfolio
- [ ] Citation/source gap backlog
- [ ] Search Console + rank-history join where available
- [ ] Search/AI-touch -> recognized revenue attribution
- [ ] Search Command Centre / Founder Console product surface
- [ ] Scheduled monitoring + freshness/expiry
- [ ] Client report/export
- [ ] Commercial packaging / pricing evidence
- [ ] First real customer proof

## TAM / Market Intelligence

- [ ] TAM graph from canonical companies
- [ ] ICP clustering
- [ ] Decision-maker enrichment
- [ ] Competitor-derived lookalikes
- [ ] Territory segmentation
- [ ] Niche/metro opportunities
- [ ] White-label feed/API
- [ ] TAM numbers backed by evidence

## Commercial/product economics across Empire

- [x] Permit pricing
- [x] Property pricing
- [x] Search Intelligence pricing
- [ ] Storm pricing
- [x] Data/API pricing
- [x] Seats/territories
- [ ] Managed-growth pricing
- [x] Enterprise/private-capital pricing
- [ ] White-label/channel pricing
- [x] Usage/value-based pricing
- [ ] Actual cost tracking
- [ ] Realized margin tracking

## Production cleanup / infrastructure

- [ ] Inspect stray FETCH_HEAD file before removing it
- [ ] Continue leaving /recovery untouched
- [ ] Continue leaving /toop untouched
- [ ] Keep explicit-path Git staging only
- [ ] Service health/alerts
- [ ] Safe deployment path
- [ ] Direct Empire MCP/ops connection to reduce copy/paste
- [ ] No destructive authority expansion

## Phase exit / real-money proof

- [ ] Genuine buyer
- [ ] Genuine positive commercial conversation
- [ ] Accepted terms
- [ ] Verified USDT/BSC payment
- [ ] Fulfilled product/service
- [ ] Observed outcome
- [ ] Recognized revenue
- [ ] Realized GP
- [ ] Feed outcome back into Cortex
- [ ] Repeat with second customer
- [ ] Prove repeatability before scaling spend

## Salvage / half-built / gated completion lane — PRESERVE AND FINISH

Source-of-truth recovery references:
- `docs/ASSET_HOLDING_AND_SALVAGE_POLICY.md`
- `docs/LEGACY_ASSET_SALVAGE_AUDIT_2026-09-20.md`
- `docs/LEGACY_COMMERCIAL_INTELLIGENCE_RECOVERY_INDEX.md`
- `docs/COMMERCIAL_RECOVERY_AND_REVENUE_MAP.md`
- `empire_os/commercial_recovery_registry.py`

Operating rule:
**Blueprint v6 + live runtime are production truth. Historical assets are recovery memory: inspect, classify and component-mine them; never restore them wholesale or treat them as live without evidence.**

Protected paths remain untouched:
- `/srv/empire_os/recovery/`
- `/srv/empire_os/toop`

Completion backlog:
- [ ] Review every registered `ACTIVE_BUILD`, `SALVAGE_CANDIDATE`, `REBUILD_LATER` and `FOUNDER_GATE` asset against the current canonical architecture
- [x] Finish Permit Intelligence product/runtime integration
- [x] Finish Property Intelligence product/runtime integration
- [x] Finish Private Capital / Roll-Up Intelligence product/runtime integration
- [x] Finish Storm / Weather Intelligence and Storm Leads Multiplier integration
- [ ] Finish Satellite / Volumetric / spatial-intelligence recovery where evidence quality supports it
- [ ] Finish Warehouse / Industrial / Idle-Asset Radar recovery or explicitly retain as INCUBATE
- [ ] Finish Revenue Pulse restoration on canonical Revenue Truth
- [ ] Finish Search / SEO / AEO / GEO productization and monetized read surfaces
- [ ] Rebuild Revenue Leak / Commercial Audit tooling without fabricated loss estimates
- [ ] Rebuild Hourly Intelligence Retainer against current product catalog, usage/entitlement, BSC/USDT and Revenue Truth; historical $150/hour remains unapproved pricing
- [ ] Rebuild Omega Evaluation / Value Meter against Omega 2 + Quant + verified outcomes + canonical usage billing
- [ ] Recover buyer-waterfall / opportunity marketplace concepts only after verified buyer/capacity/terms/allocation controls are satisfied
- [ ] Finish Managed Growth / done-for-you product family against real scope, cost, margin and capacity
- [ ] Finish Enterprise / White Label / Partner product and reseller surfaces
- [ ] Component-mine Hermes-era Harvester / Snipers / Whale Finder / Whale Harvester into current Source Mesh, identity and enterprise-fit layers
- [ ] Recover strongest legacy usage-metering / pay-per-call / PPL / appointment/value-meter concepts without JSONL or legacy settlement becoming commercial truth
  - [x] Three partner-isolated, offline PPL + PPC review previews generated and verified (2026-10-10); public programme ≠ buyer approval; no live forms or numbers
  - [ ] Obtain one actual buyer-approved PPL form/API buy-box or PPC call buy-box (Connexis Monday priority; LeadBank, Validated and Polyares pending). Confirm source, geography, payout and settlement from the original partner
  - [ ] Implement and independently verify consent-bound homeowner/form enquiry identity and receipts in sovereign EmpireDB; BUSINESS `prospects` and legacy SQLite `si_ppl_leads` / `lane_leads` must not be relabelled as sellable consumer PPL leads; migration 025 is HELD and research-only
  - [ ] Bind per-buyer approved intake schema, duplicate/exclusivity rules, lawful consent proof, tracked call route where applicable, accepted/rejected lead postbacks and same-consumer PPL/PPC attribution before any real delivery
  - [ ] Obtain explicit founder go-live approval; verify accepted payable events, actual settlement and fulfilment before claiming PPL/PPC realised revenue
- [ ] Recover business-loop watchdog / circuit-breaker / kill-switch / real-time Founder-event patterns into current operating fabric
- [ ] Reconcile old GTM/marketing packs, Founding Partner patterns, enterprise campaigns, roofing/restoration/storm campaigns, account-based/whale GTM and inbound speed-to-lead against fresh contacts/evidence
- [ ] Review remaining half-built/gated phases 6–18 components and classify each as CONNECTED / NEEDS WIRING / INCUBATE / REBUILD_LATER / RETIRED / FOUNDER_GATE
- [ ] Surface recovery state, canonical replacement, readiness, blocker, evidence and next safe action in Founder Console
- [ ] Close salvage items only when the canonical replacement is proven; do not mark historical existence as completion

Explicit rejects:
- retired Solana/USDC settlement
- Phantom/Anchor/Jupiter payment paths
- legacy SQLite/JSON commercial truth
- synthetic/mock leads, fabricated revenue or fallback dollar-loss estimates
- stale/placeholder contacts
- Vapi/Twilio regressions where current Vonage/Voice Lab architecture is canonical
- duplicate Omega/Cortex systems instead of integration with current Omega 2 / Cortex / Quant
- unrestricted legacy direct-send, payment, allocation or autonomous execution paths

## Execution order

Parallel foundation: Predictive Cloud convergence + canonical Data & Decision Intelligence must advance without replacing the first-revenue priority.

1. Buyer State Evidence Stack
2. Next-Best Action
3. Account / Buyer Digital Twin
4. Cortex outcome loop
5. Scale competitor mining
6. Commercial conversion
7. Payment
8. Fulfilment
9. Recognized revenue / realized GP


## 2026-09-25 Agent / Tool / Business-System Reconciliation

This section extends the existing checklist; it does not replace or close any earlier unchecked item.

Current reconciliation truth:
- the pre-existing checklist contains 224 unchecked items as of this reconciliation;
- Blueprint V6 phases 6–18 remain queued/preserved unless independently proven complete;
- production completion still requires code + tests + live runtime + canonical data + Founder surface where applicable;
- external frameworks/tools never inherit Empire commercial, payment, outbound, revenue-recognition or authority rights.

### AI decision / safety foundation

- [x] Needle 3 shadow router installed and live-benchmarked
- [x] Needle routing benchmark: 5/5 raw, 5/5 safe, 0 unsafe accepts, no tool execution
- [x] Laya ONNX localhost sidecar installed and systemd-active
- [x] Laya general reply benchmark recorded: 4/6 raw, 6/6 safe, 0 unsafe accepts
- [x] Laya constrained to high-confidence negative/unsubscribe shadow-specialist lane
- [x] Laya specialist benchmark: 2 accepted / 2 correct / 0 misses
- [x] Local Qwen 1.5B restricted from untrusted inbound, revenue truth, payment/funds, identity/contact inference and tool-routing
- [x] Promptfoo policy regression foundation
- [ ] Expand Promptfoo into agent/model promotion matrix with adversarial suites and matched-pair evaluation
- [ ] Matched-pair benchmark stronger candidate models against current local models
- [ ] Department-specific evidence-backed model routing profiles
- [ ] Automatic model promotion/demotion from verified quality/cost/latency evidence

### Observability / control foundation

- [x] Provider-neutral W3C-compatible local telemetry primitives
- [x] Secret-redacting append-only JSONL telemetry sink
- [x] Fail-open OTLP/Langfuse exporter code
- [x] Pinned optional OpenTelemetry runtime
- [x] Observability smoke probe
- [ ] Live EmpireOS observability smoke verification
- [ ] Secure Langfuse credentials/environment wiring if chosen
- [ ] Live remote trace verification without prompt/secret leakage
- [ ] Agent/model latency, error, cost and evaluation Founder surfaces

### Business agents to build

- [ ] Buyer Reply / Conversation Operations Agent
- [ ] Deliverability & Sender Reputation Agent
- [ ] Revenue Truth / Settlement Agent
- [ ] Data Quality & Source Reliability Agent
- [ ] Growth & Experiment Agent
- [ ] Customer Success / Expansion Agent
- [ ] Cost / Capacity / Unit-Economics Agent
- [ ] Daily Results / Founder Operating Brief Agent

### Durable operating fabric

- [ ] Temporal durable workflow layer for long-running commercial flows
- [ ] NATS / JetStream event fabric
- [ ] OpenFGA authorization layer
- [ ] Unleash feature flags / kill switches / staged experiments
- [ ] Preserve Empire evidence/authority gates above all four external layers

### Cross-system integrations

- [ ] Wire Needle into eligible low-risk routing workloads
- [ ] Wire Laya specialist shadow lane into governed reply-analysis path
- [ ] Wire stronger reasoning model into positive/question/objection reply analysis
- [ ] Wire all new agents to OTEL/Langfuse and Promptfoo gates
- [ ] Wire verified outcomes from new agents into Cortex / Economic Memory
- [ ] Surface agent state, blockers, evidence and next-safe-action in Founder Console

### Blueprint phases 6–18 preservation

- [ ] Phase 6 — A2A Commerce Network remaining slices
- [ ] Phase 7 — Conversation OS remaining slices
- [ ] Phase 8 — Revenue CRM
- [ ] Phase 9 — Advertising Brain
- [ ] Phase 10 — Predictive Cloud V3 convergence
- [ ] Phase 11 — Experiment + Causal Engine
- [ ] Phase 12 — Demand Genesis
- [ ] Phase 13 — Revenue Exchange
- [ ] Phase 14 — Digital Twin
- [ ] Phase 15 — Capital Allocator
- [ ] Phase 16 — SaaS / Network Scale
- [ ] Phase 17 — Enterprise
- [ ] Phase 18 — Full Autonomous Revenue OS

### Reconciliation / anti-loss controls

- [ ] Generate machine-readable execution ledger from this checklist
- [ ] Reconcile live runtime against checklist without treating code existence as completion
- [ ] Reconcile Blueprint V6 phases against live runtime and canonical data
- [ ] Reconcile recovery/salvage registry against canonical replacements
- [ ] Mark every major subsystem CONNECTED / NEEDS_WIRING / LEGACY / RETIRED / INCUBATE / FOUNDER_GATE
- [ ] Founder Console master execution/readiness surface
- [ ] Require explicit evidence before any item moves to DONE

### Updated execution priority

1. First verified revenue / current buyer-conversation path
2. Buyer Reply / Conversation Operations Agent
3. Deliverability & Sender Reputation Agent
4. Revenue Truth / Settlement Agent
5. Data Quality & Source Reliability Agent
6. Revenue Pulse + Storm + Market Sweeps + Opportunity Radar convergence
7. Founder Console operational surfaces
8. Predictive/Quant/Cortex/Economic Memory calibration
9. Search/SEO/AEO/GEO product recovery + monetization
10. Temporal + NATS + OpenFGA + Unleash durable control fabric
11. Growth & Experiment Agent
12. Customer Success / Expansion Agent
13. Cost / Capacity / Unit-Economics Agent
14. Remaining verticals, products, media/content and salvage lanes
15. Blueprint phases 6–18 convergence toward Full Autonomous Revenue OS


## Architecture-first engineering doctrine — REQUIRED

- [x] Architecture-first engineering doctrine documented and bound to Master Architecture
- [ ] Every new material agent/tool/product/integration gets an architecture contract before implementation
- [ ] Every bounded extension records an architecture delta before implementation
- [ ] Mutating builder ownership/lease prevents overlapping edits
- [ ] Verification/promotion evidence is recorded before checklist DONE


## Agent & Tool Execution Plane — ACTIVE BUILD

Canonical architecture:
- `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md`
- `docs/ARCHITECTURE_FIRST_ENGINEERING_DOCTRINE.md`

Truth rule: code presence is not production completion. Items below remain unchecked until focused tests and live runtime verification prove them.

- [x] Execution-plane architecture diagrams and authority model
- [x] Worker-role architecture for Hermes / Pi / Empire Coder / Space Agent / Agent Reach / Swarm / Needle / Laya
- [x] Typed worker registry + capability router — focused server regression passed
- [x] Exclusive domain/path mutation lease manager — focused server regression passed
- [ ] Hermes central mutation-lease integration — CODED; regression/runtime verification pending
- [x] Governed Hermes control-job publisher — LIVE VERIFIED 2026-10-02
- [x] Execution-plane dispatcher — LIVE VERIFIED 2026-10-02
- [x] Pi pinned bootstrap + isolated full-clone/systemd sandbox runner — LIVE; local qwen2.5-coder:1.5b retained as planning-only until native structured tool calls are proven
- [x] Agent Reach isolated bootstrap — LIVE; doctor returns bounded source health
- [x] Agent Reach public sensor adapter — LIVE public observation proven with provenance/no truth authority
- [ ] Credentialed Agent Reach channels remain disabled pending separate architecture/risk contract
- [x] Space Agent pinned loopback service/bootstrap — LIVE on 127.0.0.1:3010
- [x] Space Agent founder workspace wired to local llama.cpp via authenticated proxy fallback — LIVE VERIFIED 2026-10-02
- [ ] Space Agent Founder/department Mission Control workspace
- [x] Founder Execution Plane read API — LIVE; tool-health read surface verified
- [x] Founder execution-ledger read API — LIVE VERIFIED 2026-10-02
- [x] Control Fabric execution-plane registration — LIVE VERIFIED 2026-10-02
- [x] Swarm V6 verification hook for candidate worker output — LIVE VERIFIED 2026-10-02
- [x] Promptfoo AI-policy/eval hook for agent-produced behavioral changes — LIVE VERIFIED 2026-10-02
- [ ] OTEL/Langfuse trace events for queue → route → lease → worker → verify → proposal → live result
- [x] Astra/department queue automatic dispatch into the execution plane — LIVE VERIFIED 2026-10-02
- [ ] Live parallel non-overlapping Hermes/Pi proof
- [x] Live collision test proving overlapping mutation leases fail closed — LIVE VERIFIED 2026-10-02
- [ ] First checklist items completed by the software factory and independently verified


## Agent & Tool Execution Plane — Architecture-First Build

- [x] Canonical architecture diagrams and execution-plane contract
- [x] Architecture-first engineering doctrine bound to Master Architecture
- [x] Typed worker registry for Hermes / Pi / Empire Coder / Space Agent / Agent Reach / Swarm / Needle / Laya
- [x] Capability-based execution router
- [x] Exclusive domain/path mutation lease manager
- [x] Protected path lease rejection
- [x] Hermes central lease integration
- [x] Pi sandbox runner with disposable clone, localhost-only model access, path policy and focused tests
- [x] Independent proposal-branch verifier
- [x] Hermes result reconciliation into independent candidate verification
- [x] Agent Reach bounded public sensor adapter with provenance and no truth authority
- [x] Agent Reach pinned isolated bootstrap
- [x] Space Agent pinned private/loopback Founder workspace bootstrap
- [x] Space Agent hardened systemd service
- [x] Founder execution-plane read API
- [x] Control Fabric execution-plane component registration
- [x] Execution-plane verification planning with Swarm/Promptfoo hooks
- [x] Static bootstrap/security contract tests
- [x] Pull execution-plane slice to live EmpireOS server
- [x] Run full focused architecture/execution-plane test suite on server
- [x] Install/verify Pi runtime — v0.87.1 healthy; coding promotion still gated by structured tool-call probe
- [x] Install/verify Agent Reach runtime — isolated runtime healthy
- [x] Install/verify Space Agent runtime — loopback 127.0.0.1:3010 healthy
- [x] Verify Founder execution-plane API live — VERIFIED 2026-10-02
- [ ] Run first bounded Hermes build through central mutation lease
- [ ] Run first bounded Pi build through sandbox + independent candidate verification — native Pi mutation demoted on current qwen2.5-coder:1.5b after repeated structured-tool-call probe failure
- [ ] Empire Coder disposable-clone structured-patch fallback — CODED; live capability probe + proposal proof pending
- [x] Run first Agent Reach public observation through quality/provenance gate
- [ ] Build first Space Agent Founder Mission Control workspace from read-only Empire APIs
- [ ] Verify post-merge Swarm V6 QA on first execution-plane candidate
- [ ] Verify Promptfoo gate on first AI-behavior-changing candidate
- [ ] Record OTel/Langfuse execution-plane traces
- [ ] Mark execution plane CONNECTED only after all live evidence exists


### 2026-09-25 Pi/Space live evidence update

- Pi runtime v0.87.1: LIVE and sandbox smoke green
- Space Agent: LIVE on loopback 127.0.0.1:3010
- Agent Reach: LIVE for bounded public sensing
- Pi local 1.5B tool-calling promotion blocked: model emitted textual pseudo-tool JSON rather than structured tool_calls
- Mutating Pi jobs must return NO_IMPLEMENTATION until the structured tool-call capability probe and mutation smoke both pass


### Batch 1 business-agent implementation — code complete / live verification pending

- [x] Buyer Reply Operations core implemented with deterministic reply classes, opt-out protection, governed reasoning escalation, Laya shadow-only annotation, and zero send/payment/revenue authority
- [x] Deliverability & Sender Reputation core implemented from observed provider events with explicit rates, suppression candidates, bounded review recommendations, and no fabricated reputation score
- [x] Source Reliability core implemented with observed health/quality/downstream metrics, unknown economics preserved, bounded scheduler recommendations, and no permanent-retirement/delete authority
- [x] Batch 1 agents registered in Control Fabric
- [x] Batch 1 Founder read-only status API coded
- [x] Batch 1 focused tests pass on live EmpireOS server
- [x] Founder business-agent status endpoint verified live
- [x] Builder capability ledger verified live after Pi + Empire Coder probes


## Digital Avatar / Empire Presence — Architecture-First Build

Canonical architecture:
- `docs/DIGITAL_AVATAR_ARCHITECTURE_CONTRACT_V1.md`
- `docs/DIGITAL_AVATAR_COPILOT_TURN_DELTA_V1.md`
- `docs/DIGITAL_AVATAR_CLOSE_AUTHORITY_DELTA_V1.md`

Truth rule: local/server worktree tests are not production activation. Live
meeting join, speech and commercial authority remain separately founder-gated.

- [x] Digital Avatar architecture contract + promotion ladder
- [x] Provider-neutral identity/session/mode/authority model
- [x] Verified Recall webhook HMAC ingress + fail-closed raw-body verification
- [x] Signed bot metadata binding to Empire meeting/avatar/platform/mode
- [x] Private verified event spool + async SHADOW worker
- [x] Monotonic lifecycle state; out-of-order provider events cannot roll back state
- [x] Founder-safe private meeting-state read model
- [x] Predictive Revenue private next-best-action guidance
- [x] Grounded response task with approved evidence refs
- [x] Buyer-safe production evidence resolver: meeting observations, products,
      verified price, approved commercial terms and canonical outcomes
- [x] Internal acquisition cost / fulfilment cost / margin stripped from buyer-facing evidence
- [x] Async private draft worker; incomplete evidence performs zero model calls
- [x] Content-addressed draft dedupe prevents repeated inference spend
- [x] Founder private draft read endpoint; no send/speech authority
- [x] Voice/visual identity profile and registry foundations
- [x] Recall Output Media Presence preparation + short-lived Presence token
- [x] Human-approved one-turn speech render/ticket architecture
- [x] PCM SHA-256/size/sample-rate binding + one-time ticket claim/finalization
- [x] Server-only Presence audio push; browser cannot mint/request speech turns
- [x] Playback timeout/error burns ticket into reconciliation-required state
- [x] Deterministic full approved-turn composition test + replay rejection
- [x] Digital Avatar/Recall server worktree regression: 407 tests passed, RC=0
- [x] Avatar/Recall compile + git diff whitespace verification clean

### Digital Avatar live promotion gates — NOT DONE

- [ ] Provision Recall region/API key/workspace verification secret without exposing values
- [ ] Install/activate bounded Recall webhook + SHADOW worker services
- [ ] Reload public gateway and verify signed Recall endpoint live
- [ ] First controlled real meeting join in SHADOW mode
- [ ] Verify signed lifecycle + transcript evidence in live runtime
- [ ] Verify Founder meeting-state surface against that live meeting
- [ ] Enable private grounded-draft worker only after explicit model/cost decision
- [ ] Verify first live private grounded draft from canonical evidence
- [ ] Provision Presence signing/audio-push secrets and activate Presence service
- [ ] Start Recall Output Media for one controlled COPILOT meeting
- [ ] Founder explicitly approves one exact turn/text fingerprint
- [ ] Execute one approved speech turn and verify browser playback/ticket finalization
- [ ] Confirm meeting-side audio heard; browser completion alone is not delivery proof
- [ ] Run bounded Copilot shadow period with latency/error/cost evidence
- [ ] Separate founder decision before REPRESENT authority
- [ ] Separate delegated authority contract before NEGOTIATE/CLOSE
- [ ] No Avatar payment/funds/revenue-recognition authority unless separately architected


## Digital Avatar Clone Fleet — Architecture-First Build

Canonical architecture:
- `docs/DIGITAL_AVATAR_CLONE_FLEET_ARCHITECTURE_V1.md`

Truth rule: Clone Fleet V1 is a deterministic tenant/identity policy layer only.
It does not activate canonical tenant persistence or modify Migration 018.

- [x] Clone Fleet architecture contract completed before implementation
- [x] Tenant-scoped avatar binding model
- [x] Existing TenantMembership + tenant_isolation policy reused
- [x] Cross-tenant avatar access fails closed
- [x] Disabled memberships/bindings fail closed
- [x] Avatar ID / owner / consent mismatch blocks runtime preparation
- [x] Duplicate identical bindings are idempotent
- [x] Conflicting or cross-tenant avatar rebinding fails closed
- [x] Fleet runtime binding grants OBSERVE / zero execution authority only
- [x] Focused Clone Fleet tests: 13 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression: 397 passed, RC=0
- [x] Compile + git diff check clean
- [x] Protected Migration 018 hash unchanged

### Clone Fleet live/persistence gates — NOT DONE

- [ ] Trusted authenticated tenant-membership source for fleet HTTP surfaces
- [ ] Founder/tenant read-only fleet surface against trusted membership
- [ ] Canonical EmpireDB fleet persistence architecture
- [ ] Explicit approval before any tenant-context migration or Migration 018 change
- [ ] Tenant-scoped voice/visual asset storage contract
- [ ] Usage/quota/metering integration from verified runtime events
- [ ] Multi-avatar scheduling / concurrency contract
- [ ] White-label tenant configuration contract
- [ ] Live cross-tenant isolation proof after canonical persistence exists

### Clone Fleet read model — engineering verified

- [x] Read-model architecture delta completed before implementation
- [x] Tenant-only fleet snapshot projection
- [x] Consent evidence references redacted from fleet read payload
- [x] Cross-tenant avatars invisible in list and item lookup
- [x] Disabled membership denied
- [x] Active/disabled clone status visible only inside owning tenant
- [x] Read model grants zero mutation/meeting/speech/commercial authority
- [x] Clone Fleet focused regression: 20 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression: 407 passed, RC=0
- [x] Compile/diff verification clean; Migration 018 unchanged
- [ ] HTTP exposure remains blocked until trusted tenant authentication exists

### Clone Fleet concurrency planner — engineering verified

- [x] Concurrency architecture delta completed before implementation
- [x] Same avatar overlapping meeting denied
- [x] Different tenant-owned avatars may overlap within verified tenant capacity
- [x] Capacity comes from explicit evidence-backed policy, not plan-name assumptions
- [x] Cross-tenant reservations do not consume another tenant's quota
- [x] Global canonical meeting-ID collision fails closed
- [x] Exact boundary end/start does not count as overlap
- [x] Identical reservation is idempotent and performs no provider call
- [x] SHADOW/COPILOT-only V1 mode ceiling; REPRESENT/NEGOTIATE/CLOSE rejected
- [x] Fleet-focused regression: 34 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression: 424 passed, RC=0
- [x] Compile/diff clean; Migration 018 unchanged
- [ ] Persistent reservation/scheduler remains a future separately approved architecture slice

### Clone Fleet workforce dispatch — engineering verified

- [x] Dispatch architecture delta completed before implementation
- [x] Deterministic clone routing composed with identity/consent validation
- [x] Concurrency/capacity check composed before dispatch readiness
- [x] Ambiguous routing stops before identity/provider work
- [x] Missing or mismatched clone identity/consent blocks dispatch
- [x] Same-avatar overlap and tenant-capacity exhaustion block dispatch
- [x] Preferred eligible clone supported without authority expansion
- [x] Dispatch request time validation fails closed before routing
- [x] Dispatch remains recommendation-only; no reservation/provider/calendar/join side effect
- [x] Fleet-focused regression: 56 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression: 446 passed, RC=0
- [x] Compile/diff clean; Migration 018 unchanged

### Clone Fleet concurrency / routing / assignment — engineering verified

- [x] Concurrency architecture delta completed before implementation
- [x] Same clone cannot overlap meetings
- [x] Different clones may overlap until evidence-backed tenant capacity is reached
- [x] Canonical meeting ID conflicts fail closed
- [x] Cross-tenant reservation conflicts fail closed without data exposure
- [x] SHADOW/COPILOT scheduling ceiling enforced
- [x] Concurrency focused regression: 14 passed
- [x] Routing architecture delta recorded and canonical router independently verified
- [x] Capability routing selects unique qualified clone only
- [x] Ambiguous qualified set requires human selection
- [x] Preferred clone must remain qualified
- [x] Routing focused regression: 13 passed, RC=0
- [x] Assignment architecture delta completed before composition implementation
- [x] Capability + validated runtime + concurrency composed into one assignment decision
- [x] Busy capable clone may be filtered while another capable available clone is selected
- [x] Preferred busy clone is not silently substituted
- [x] Runtime-binding absence blocks candidate
- [x] Idempotent duplicate reservation preserved without provider calls
- [x] Fleet combined regression: 59 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression after assignment: 458 passed, RC=0
- [x] Compile/diff checks clean; protected Migration 018 unchanged
- [ ] Reservation persistence/provider scheduling remains unimplemented and gated

### Digital Avatar specialist bridge — engineering verified

- [x] Specialist bridge architecture delta completed before implementation
- [x] One visible avatar remains the sole meeting-response owner
- [x] Specialist summaries require explicit truth class + evidence refs
- [x] Missing/unavailable specialist domains remain unresolved
- [x] Duplicate specialist ownership for one domain fails closed
- [x] Authority-bearing or externally acting specialist packets are rejected
- [x] Private chain-of-thought cannot enter the meeting advisory packet
- [x] Fleet + specialist focused regression: 80 passed, RC=0
- [x] Adjacent Digital Avatar/Recall regression: 474 passed, RC=0
- [x] Compile/diff clean; Migration 018 unchanged

### Clone Fleet continuity memory — engineering verified

- [x] Continuity-memory architecture delta completed before implementation
- [x] Tenant/avatar-scoped bounded history projection
- [x] Raw audio/transcript text excluded from continuity context
- [x] Same-tenant other-avatar history excluded
- [x] Same avatar under another tenant fails closed
- [x] Viewer/disabled membership denied for runtime continuity
- [x] Observed meeting history is not automatically commercial proof
- [x] Explicit verified commercial outcome + Cortex eligibility required for proof flag
- [x] Continuity focused regression: 10 passed
- [x] Combined fleet regression after memory: 69 passed, RC=0
- [x] Adjacent Avatar/Recall regression remained green

### Digital Avatar specialist consultation — engineering verified

- [x] Specialist consultation architecture delta completed before implementation
- [x] Reuses canonical Empire departments; no new specialist-agent registry
- [x] Sales/Product/Engineering/Data-Quant/R&D/Marketing/Strategy mappings verified
- [x] Duplicate domains dedupe deterministically
- [x] Specialist count bounded and truncation explicit
- [x] Unknown/missing department owner fails closed
- [x] SHADOW/COPILOT ceiling enforced
- [x] No department work queued and no external/speech/commercial authority granted
- [x] Specialist focused regression: 18 passed, RC=0
- [x] Adjacent Digital Avatar/Fleet/Recall regression: 509 passed, RC=0

### Clone Fleet verified usage metering — engineering verified

- [x] Metering architecture delta completed before implementation
- [x] Only VERIFIED provider lifecycle with done+joined+terminal+nonfatal state meters usage
- [x] Planned/assigned/dispatch-ready/waiting/active/fatal states do not meter
- [x] Deterministic tenant/avatar/meeting usage identity
- [x] UTC billing period derivation verified at month boundary
- [x] Exact duplicate usage dedupes; conflicting duplicate fails closed
- [x] Cross-tenant aggregation fails closed
- [x] Monthly verified usage converts to SaaS UsageObservation only
- [x] No commercial-terms binding, invoice, payment or revenue authority in meter
- [x] Legacy tenants.py SQLite metering is not used
- [x] Metering focused tests: 15 passed
- [x] Fleet/specialist focused regression after metering: 136 passed, RC=0
- [x] Full Digital Avatar/Recall regression after metering: 547 passed, RC=0
- [x] Compile/diff clean; protected Migration 018 unchanged
- [ ] Persisted canonical tenant usage remains gated on tenant-context architecture

### Clone Fleet SaaS readiness / role templates — engineering verified

- [x] SaaS quota/billing-readiness architecture reuses canonical freshness and billing-preview contracts
- [x] Verified clone usage feeds quota readiness without new quota arithmetic
- [x] Verified overage terms can produce USDT charge preview only
- [x] Stale usage/subscription/isolation evidence blocks readiness
- [x] Missing terms/pricing evidence blocks charge preview
- [x] SaaS metering/readiness focused tests: 26 passed
- [x] Full Digital Avatar/Recall regression after SaaS readiness: 558 passed, RC=0
- [x] Clone role-template architecture completed before implementation
- [x] Founder Executive / Sales Closer / Account Manager / Product / Technical templates defined
- [x] Templates contain capabilities + consultation defaults only
- [x] Templates do not create identity, consent or execution authority
- [x] Routing uses materialized validated fleet binding, not template name
- [x] Role-template focused tests: 11 passed
- [x] Full Digital Avatar/Recall regression after role templates: 569 passed, RC=0

### Clone Fleet tenant-scoped multimodal media binding — engineering verified

- [x] Media-binding architecture delta completed before final hardening
- [x] Reuses immutable voice/visual registries; does not move/store raw media
- [x] Voice-only, visual-only and voice+visual bindings supported
- [x] Fleet runtime / identity / owner / consent coherence enforced
- [x] Deterministic self-verifying media binding key
- [x] Explicit voice_ready / visual_ready / multimodal_ready state
- [x] Voice/visual profile refs cannot be reused across tenant/avatar bindings
- [x] Provider engine voice/avatar IDs cannot be reused across tenant/avatar bindings
- [x] Exact duplicate media binding is idempotent
- [x] No render, meeting transmission, speech, commercial, payment or revenue authority
- [x] Media + underlying registry focused regression: 21 passed, RC=0
- [x] Full Digital Avatar/Recall regression after media binding: 588 passed, RC=0

### Digital Avatar multimodal activation readiness — engineering verified

- [x] Activation-readiness architecture delta completed before implementation
- [x] Uses tenant-scoped media binding + canonical voice/visual engine registries
- [x] Voice readiness requires self-hosted + streaming + clone-capable + explicitly available engine
- [x] Visual readiness requires self-hosted + realtime + audio-driven + commercially ready + explicitly available engine
- [x] Voice / visual / multimodal requirements evaluated independently
- [x] No fallback engine silently selected
- [x] No render, provider call, join, output-media start, speech or visual execution authority
- [x] Activation focused regression: 22 passed, RC=0
- [x] Full Digital Avatar/Recall regression after activation readiness: 598 passed, RC=0

### Fleet Recall launch preparation / activation scoping — engineering verified

- [x] Tenant-scoped Recall launch-preparation architecture completed before implementation
- [x] Launch preparation reuses canonical Recall bot plan + session manifest
- [x] SHADOW-only launch; COPILOT/REPRESENT/NEGOTIATE/CLOSE rejected
- [x] Fleet tenant/avatar/owner/consent coherence enforced
- [x] Mandatory visible AI bot identity preserved
- [x] Recording consent and webhook-verification evidence required
- [x] No session persistence, provider call, bot creation, join or speech at launch-prep layer
- [x] Launch-focused tests: 27 passed, RC=0
- [x] Full Digital Avatar/Recall regression after launch preparation: 612 passed, RC=0
- [x] Existing Recall time-bounded join approval/activation chain reused rather than duplicated
- [x] Fleet-scoped activation wrapper validates tenant/avatar/owner/consent + approval owner
- [x] Fleet activation focused regression: 18 passed
- [ ] Live Recall materialization/execution remains gated by explicit meeting-bound approval and production activation

### Fleet Recall materialization / live-execution adapter — engineering verified

- [x] Tenant-namespaced activation materialization architecture completed before implementation
- [x] Tenant scope derived from SHA-256 tenant identity; raw tenant ID is not a filesystem path component
- [x] Same meeting ID across different tenants materializes to isolated roots
- [x] Same tenant/meeting conflicting activation fingerprint fails closed
- [x] Exact materialization is idempotent
- [x] Materialization performs no Recall provider call or meeting join
- [x] Fleet activation/materialization focused regression: 28 passed, RC=0
- [x] Fleet-scoped live-execution adapter architecture completed before implementation
- [x] Execution adapter default-off unless live_execution_requested=true
- [x] Existing time-bounded meeting owner approval is still revalidated at provider boundary
- [x] Tenant scope + activation fingerprint validated before provider transport
- [x] Canonical one-time execution and reconciliation-required semantics reused
- [x] Live-execution adapter tested with fake Recall transport only: 19 passed, RC=0
- [x] Replay produces zero second provider calls
- [x] Ambiguous provider failure requires reconciliation and forbids blind retry
- [x] Full Digital Avatar/Meeting Gateway/Recall regression: 632 passed, RC=0
- [ ] REAL Recall provider execution remains explicitly approval-gated for a named meeting

### Empire Digital Avatar commercial packaging / pricing proposal — founder decision pending

- [x] Founder approved product packaging: Copilot / Workforce / White-Label Workforce
- [x] Commercial packaging bridge implemented without hard-coded active pricing
- [x] No verified Digital Avatar product currently exists in canonical runtime catalog
- [x] Missing/unverified catalog product fails closed as not commercially ready
- [x] Pricing/economics proposal V1 written as PROPOSED only
- [x] Proposed monthly pricing: Copilot $1,500 / Workforce $5,000 / White-Label $12,500
- [x] Proposed implementation fees: $1,500 / $5,000 / $15,000
- [x] Proposed included active avatars: 1 / 5 / 15
- [x] Proposed verified meetings/month: 40 / 150 / 400
- [x] Proposed concurrency entitlement targets: 1 / 3 / 10
- [x] Proposed verified-meeting overage: $35 / $30 / $25
- [x] Proposed enterprise expansion recurring floor: $15,000/month
- [x] Proposed target policy margin 75%; minimum policy margin 70%
- [x] Cost ceilings explicitly policy proposals, not observed actual costs
- [x] Founder price approval can verify price only; cost/margin/binding remains gated
- [x] Pricing/package/catalog focused regression: 29 passed
- [x] Full Digital Avatar/Recall/catalog regression: 661 passed, RC=0
- [ ] FOUNDER APPROVAL REQUIRED: exact Digital Avatar pricing/economics ladder
- [ ] Observe/verify real fulfilment cost + meeting-duration + concurrency capacity
- [ ] Governed canonical product/version proposal after pricing approval
- [ ] Independent catalog verification before binding_terms_ready
- [ ] Checkout/payment activation remains separately gated

### All-products pre-market testing — campaigns remain gated

- [x] All-products pre-market architecture contract added
- [x] 86/86 canonical product rows classified individually
- [x] Catalog split verified: 26 verified sellable / 9 active pending / 51 inactive recovery
- [x] Digital Avatar 3 products remain proposal-only/off-catalog
- [x] Cross-product + strict product-code/smoke-gate gauntlet: 211 passed, RC=0
- [x] Campaign gate hardened: catalog verification alone is insufficient
- [x] Exact product-code live-smoke evidence now required for campaign readiness
- [x] Live Search Intelligence service healthy; 9 canonical non-solar search products READY
- [x] Self-serve checkout live-smoked: HTTP 200 but product count=0; no instant-purchase campaign claims allowed
- [x] UK solar artefacts exist but current verified source proof=false; solar remains smoke-blocked
- [x] Private Capital current snapshot fail-closes with zero evidence; remains smoke-blocked
- [x] Permit/Property product contracts live but fulfilment packet not yet proven; remain smoke-blocked
- [x] Managed Opportunity Intelligence live demo shows 22 candidates but 0 factory-ready; remains smoke-blocked
- [x] 9 Predictive Revenue/Commercial Exchange active-pending products remain campaign-blocked
- [x] 51 recovered MRR products remain inactive/campaign-blocked
- [ ] Campaign activation stays paused until all 26 commercially verified products pass Stage-2 live production smoke, per founder direction

### Stage-2 vertical / solar product smoke refinement

- [x] Permit real production runtime: 6,657 signals / 6,104 resolved / current 2026-10-02 evidence
- [x] Permit deeper product integration: 6,495 provenance-backed opportunities; no fabricated buyer/delivery truth
- [x] Property real production runtime: 6,658 evidence items; evidence available
- [x] Founder vertical intelligence read router added and tested: 12 passed, RC=0
- [ ] Founder dashboard service restart required to deploy new Permit/Property/Private-Capital read routes
- [ ] Live loopback verify new vertical routes after restart
- [x] Private Capital remains correctly UNKNOWN with zero canonical evidence
- [x] All 13 localized Solar SKUs classified individually
- [x] Solar-specific source contracts: GB/AU/IE/DE/FR
- [x] Solar source research gaps: CA/NZ/ES/IT/NL/BE/PT
- [x] US Solar source pack missing and explicitly blocked
- [x] GB has 2 exact-product ready artifacts but retained source provenance is incomplete
- [x] Solar exact-SKU focused regression: 9 passed
- [x] No Solar SKU currently campaign-ready under strict product-code proof gate
- [x] Current strict campaign-ready count remains 9
