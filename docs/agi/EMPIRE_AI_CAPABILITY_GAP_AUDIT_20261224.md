# Empire AI — Integrated Intelligence Capability Gap Audit

**Date:** 24 December 2026  
**Status:** Source-reconciled architecture and research audit; documentation-only change.  
**Accountable command:** ATHENA, under current founder direction.  
**Canonical repository:** `empireaipredictiverevenue-coder/empire_os`  
**Working review branch:** `founder/empire-agi-skills-draft-20261212`  
**Related review:** PR #181 — Empire AGI 23-lesson skill portfolio.  
**Infrastructure target:** prepare for the planned server upgrade by March 2027.

## 1. Executive finding

Empire AI already has substantial architecture and implementation. The work is to reconcile, complete and integrate it—not restart it.

The recovered architecture has three different levels that must not be conflated:

1. **Ten strategic architecture layers** — the founder-approved top-level Empire AI architecture.
2. **Twenty-three lesson-derived AGI capabilities / candidate skills** — a research and methods portfolio mapped across those ten layers. These are not 23 architectural layers and are not 23 independent runtime services.
3. **The existing 19-stage cognitive/agentic decomposition** — the detailed lower-level cognitive and operational design in `docs/AGI_INTELLIGENCE_ARCHITECTURE.md` (20 September 2026). It remains a decomposition beneath the ten strategic layers, not a competing architecture.

The 23-skill portfolio already exists as 23 draft `SKILL.md` files and eight supporting documents in PR #181. The PR is open and unmerged. Six candidates overlap existing canonical owners and must remain method/content contributions, not new operational skills. The other 17 are advisory candidates only and still require the existing SkillForge evaluation and promotion lifecycle.

The existing codebase already contains AGI capability, cognitive packet, memory-query, orchestration, model-routing and agent-execution contracts. The largest integration gaps are not a lack of another framework: they are verified runtime interfaces between canonical owners, a production-grade inference execution path, a recoverable canonical memory interface, and independently evaluated World Model / JEPA integration.

## 2. Canonical ten-layer architecture

Preserve this exact top-level architecture:

1. **Foundation**
2. **Data and Knowledge**
3. **Intelligence Substrate**
4. **Cognitive Architecture**
5. **Intelligence Research**
6. **Agent Workforce**
7. **Decision and Governance**
8. **Commercial Intelligence**
9. **Products and Distribution**
10. **Experience and Control**

Capabilities can span multiple layers. The map is an ownership and integration guide, not a requirement to create one module, microservice or agent per layer.

## 3. The 23-capability / lesson portfolio

The existing portfolio records these 23 topics:

1. World Modelling
2. Causal Intelligence
3. Metacognition and Self-Evaluation
4. Continual and Lifelong Learning
5. Transfer Learning and Generalisation
6. Abstract Reasoning and Concept Formation
7. Autonomous Scientific Discovery
8. Unified Cognitive Orchestration
9. Artificial Curiosity
10. Goal Formation and Hierarchical Planning
11. Imagination and Counterfactual Reasoning
12. Parallel Scenario Intelligence
13. Unified Multimodal Intelligence
14. Spatial and Physical Intelligence
15. Embodied Intelligence
16. Social Intelligence
17. Collective Intelligence
18. Self-Model and Artificial Identity
19. Agency and Autonomy
20. Governance, Ethics and Control
21. Adversarial Robustness and Security
22. Intelligence Measurement and Benchmarking
23. Complete Architecture Integration

Canonical file: `docs/agi/EMPIRE_AGI_23_SKILL_PORTFOLIO.md`. The 23 candidate files are already in the existing `empire_os/skills_library/skills/` catalogue path. Do not create another skill registry, library, scheduler, memory, planner, inference runtime or agent workforce.

### 3.1 Existing owner boundaries

The owner-overlap review identifies six candidates that must not become independent operational routes:

- Cognitive orchestration → existing AGI orchestrator/control plane and executive coordinator.
- Goal planning → existing executive planner and AgentOS.
- Continual learning → MEMOS, Cortex learning loop and SkillForge.
- Intelligence evaluation → existing SkillForge evaluator, benchmark and promotion lifecycle.
- Governance/control → Decision and Governance / Control Fabric.
- Scientific discovery → existing Scientific Agent and `empire-scientific-evidence-diligence`.

The remaining 17 candidates may proceed as distinct advisory methods only after the existing owner review, evaluation, digest pinning and explicit approval. They do not receive execution authority.

### 3.2 Ten-layer mapping

The existing reconciliation maps the capabilities as follows:

| Strategic layer | Capability groups |
|---|---|
| 1. Foundation | Model/inference execution dependencies and EIF interface |
| 2. Data and Knowledge | Perception evidence, world-state data, provenance, memory and learning datasets |
| 3. Intelligence Substrate | World models, spatial/physical representations and multimodal grounding |
| 4. Cognitive Architecture | Causality, metacognition, abstract reasoning, curiosity, counterfactuals, goals, planning, self-model and orchestration |
| 5. Intelligence Research | Scientific discovery, transfer/generalisation, continual-learning research and capability evaluation |
| 6. Agent Workforce | Social and collective intelligence, embodied/digital action and specialist collaboration |
| 7. Decision and Governance | Agency/autonomy boundaries, ethics, adversarial robustness, policy, safety and recovery |
| 8. Commercial Intelligence | Predictive Cloud scenarios, causal business reasoning, calibration and verified commercial outcomes |
| 9. Products and Distribution | Validated intelligence delivered through existing Empire products |
| 10. Experience and Control | Founder oversight, evaluation visibility, approvals, audit and operator feedback |

## 4. Existing implementation recovered

The following source-level components already exist in the inspected EmpireOS source branch:

| Existing component | Verified source responsibility | Boundary / evidence limit |
|---|---|---|
| `agi_capabilities.py` | Typed capability registry and request review. Twelve explicit capability keys; no wildcard, unrestricted shell or unrestricted database capability. | Reviews requests; does not itself prove every capability is wired to a live service. |
| `agi_control_plane.py` | Typed cognitive packets, world-state and memory references, authority modes, side-effect classes and AGI readiness assessment. | Packet/readiness contract; no tool execution or production mutation. |
| `agi_orchestrator.py` | Composes specialist intelligence, evidence gaps, memory routing and verification requirements. Includes Predictive Revenue, Predictive Cloud and Economic Memory reviews. | Orchestration composition; no independent execution or commercial authority. |
| `agi_memory.py` | Typed retrieval query contract for working, episodic, semantic, procedural and outcome-conditioned memory. | Retrieval contract only; it does not persist memory. |
| `intelligence_router.py` | Capability-level intelligence classification and route preview. | Routing does not grant execution authority. |
| `model_router.py` / model registry / LLM gateway | Existing model eligibility and provider/model selection ownership. | The inspected gateway's chat path is synchronous; source adapters do not prove a healthy or production-ready provider/runtime. |
| `agent_execution_plane.py` | Worker registry, capability routing, authority limits and bounded internal execution jobs. | Its declared execution plane does not grant consequential external, payment or commercial authority. |
| `astra_executive.py` | Existing executive goal/state/plan/delegation composition in the inspected source. | Existing repository documents name Astra; see the ATHENA/Astra reconciliation item below. |
| SkillForge / Skills Library | Existing skill catalogue, exact task selector, SHA-256 trust checks, learning capture, review proposals, evaluation and promotion preflight. | Do not rebuild. Candidate skills remain untrusted until the existing lifecycle approves exact digests. |

Existing focused test files include `test_agi_capabilities.py`, `test_agi_control_plane.py`, `test_agi_layers.py`, `test_agi_memory.py`, `test_agi_orchestrator.py`, `test_intelligence_router.py`, `test_model_router_health_fallback.py`, `test_agent_execution_plane.py`, and the SkillForge/skill-trust suites. Their presence is not evidence that they were executed against the current PR head. No test execution is claimed in this audit.

### 4.1 Skill trust and activation state

- The current `config/skill_trust_registry.json` contains **12 approved entries**, each advisory-only, with `external_execution_authority=none`.
- The 23 AGI candidates in PR #181 have no trust-registry approvals and no task-selector mappings.
- The existing loader requires an exact approved SHA-256 digest.
- The earlier SkillForge completion document's zero-approved count is a historical 9 October 2026 snapshot, not the current checked-in registry count.
- The reconciliation document's inconsistent later reference to 11 entries has been corrected to 12 in this documentation update.

No candidate is activated by being present in Git.

## 5. Canonical system integration map

| Capability / system | Canonical owner to preserve | Current evidence and gap |
|---|---|---|
| Executive intelligence and command | **ATHENA is the central intelligence and command authority**, per founder direction dated 24 December 2026. | Existing Astra Executive code and older documents are preserved as pre-existing implementation. Map Astra under ATHENA as a bounded component/compatibility path; it is not a competing or peer command authority. Do not duplicate, silently delete or silently replace it. |
| Cognitive architecture | Existing AGI control plane and orchestrator | Source contracts exist; full cross-system runtime integration remains to be verified. |
| Knowledge and reasoning | G-Brain | The connected `g-brain` repository is a Git-backed Markdown knowledge store. A supported, authenticated runtime API/adapter was not established by this audit. |
| Durable memory and continuity | MEMOS | Canonical ownership is established. Recovered 3 December design/evaluation notes describe a candidate memory layer, including versioned conversation state, provenance-aware deduplication, incremental retrieval, tenant-scoped budgets and cross-provider continuity. The architecture attempt explicitly records candidate-only status and open security requirements: database-enforced `session_user` binding, cryptographic/physical deletion, explicit supersede markers and strict OLATH/Honcho API boundaries with no automatic data flow. The local folder named `MEMOS-source-repo` is not the MEMOS implementation: its committed HEAD contains only a generic `empire-ai-os` README and unrelated API/sniper files, while its working tree has tracked deletions. A separate MEMOS candidate is referenced by OLATH's connection contract but has not yet been recovered. `agi_memory.py` is retrieval-only, not persistence. Preserve the dirty folder; do not reset it. |
| PostgreSQL-native data platform | OLATH DB | Separate private product (`olathdb/olathdb`), not the canonical EmpireDB and not a replacement enterprise data authority. Local `main` is clean at `b1e5a632` (4 December 2026); its README records private v0.1.0, isolated PostgreSQL 18.6 acceptance, and production readiness/release/licensing still outstanding. `REPOSITORY_CONNECTION_CONTRACT.md` defines a narrow bound connection seam for a separately preserved MEMOS candidate; it does not itself authenticate tenant/project or complete MEMOS integration. |
| Wider intelligence system | IFOR / Intelligence Forge | Owns the wider intelligence system/product; Empire Decision Engine is a component. It is not EIF or IFOS. |\n| Internal inference execution | Empire Inference Fabric (EIF) | Dedicated Empire AI engineering capability/repository for inference request, control, execution, state/KV, hardware abstraction, verification and evidence. Current repository is private engineering, not a production inference service. |\n| Separate inference product | IFOS (Inference Fabric OS) | Separate standalone product with distinct identity, repository and release decisions. Shared historical development does not imply integration into Empire AI or permission to merge EIF/IFOS repositories. |
| Model selection | Existing EmpireOS ModelRouter / IntelligenceRouter / registry | Reuse these; EIF owns execution, not a competing model-selection authority. |
| Agent workforce | AgentOS / Agent Reach / existing Agent & Tool Execution Plane | Existing execution-plane contracts and workers are present. Do not create another agent workforce. |
| Skills and method lifecycle | SkillForge / Skills Library / trust registry | Existing engineering is documented as closed/verified; use it. Do not create another skill system. |
| Prediction and world-state forecasting | Predictive Cloud | Canonical umbrella for prediction, simulation/scenario, physical/spatial and decision intelligence. |
| Commercial prediction | Predictive Revenue | Commercial engine within Predictive Cloud; preserve verified-outcome and revenue-truth boundaries. |
| Mathematical decision verification | Quant Brain | Existing quantitative intelligence architecture supplies calibrated probability, uncertainty, economics, downside, causal evidence and value-of-information methods. |
| Outcome learning | Cortex / Economic Memory / canonical commercial truth | Only independently verified outcomes can enter outcome-conditioned learning. Forecasts, synthetic data and simulations are not actual outcomes. Economic Memory is distinct from MEMOS. The local `economic-memory-p0-owner-review-20261129` package is explicitly `NOT APPROVED FOR EXECUTION`; do not apply its candidate patch or treat its isolated tests as production verification. |
| Inference runtime and execution evidence | IFOS / EIF | Owns execution lifecycle, EIF-IR, runtime/backend coordination and execution evidence. It must not become the master agent orchestrator or a second data/knowledge platform. |
| Product surfaces | Existing Empire product/client surfaces | Extend existing surfaces; no parallel chatbot, mobile app or backend. |

## 6. World Model, JEPA and Predictive Cloud

### 6.1 Existing architecture to preserve

The existing AGI architecture already defines an evidence-grounded temporal World Model with current, historical and hypothetical states, entity/relationship graphs, change detection, uncertainty/conflict and provenance traversal. It includes volumetric and natural-physical intelligence.

The canonical Predictive Cloud architecture is broader than revenue. It owns market/demand, buyer/customer, conversion/growth, search/attention, operations/fulfilment, physical/spatial, risk/resilience, capital/portfolio, opportunity, Digital Twin/scenario, Quantitative/Decision Intelligence and Economic Memory domains. Predictive Revenue remains its commercial engine.

Prior founder-directed research decisions preserve the **Empire World Model + JEPA predictive representation + Predictive Cloud** direction, including I-JEPA/V-JEPA research, temporal/spatial prediction and Digital Twin/scenario integration. These must extend existing Predictive Engine, Decision Engine, Omega/Cortex, Digital Twin, Learning/Simulation Engines and OLIATH/OLATH data ownership—not replace them.

### 6.2 JEPA research update

Research reviewed for this audit:

- **V-JEPA 2.1**: Meta's official V-JEPA repository lists V-JEPA 2.1 model sizes of 80M, 300M and 1B parameters and describes dense, temporally consistent video representations. Official repository: https://github.com/facebookresearch/vjepa2 ; research paper: https://arxiv.org/abs/2603.14482 .
- **V-JEPA 2**: demonstrates self-supervised video representation and prediction, with an action-conditioned variant used for bounded robotic planning. Official research: https://ai.meta.com/research/publications/v-jepa-2-self-supervised-video-models-enable-understanding-prediction-and-planning/ .
- **RoboJEPA** (October 2026): investigates scaling latent action-conditioned robotic world models across 12 embodiments and reports scaling relationships between latent rollout error and downstream planning. Paper: https://arxiv.org/abs/2610.10515 ; code: https://github.com/facebookresearch/robo_jepa .

**Licensing gate:** the V-JEPA 2 repository describes the majority of code as MIT with certain dataset utilities under Apache-2.0, but model-weight terms must be checked independently for the exact checkpoint and intended commercial use. RoboJEPA's repository states CC BY-NC-SA 4.0; treat it as non-commercial research reference unless separate commercial rights are obtained. Do not download, train, deploy or redistribute any checkpoint before rights, provenance, security, hardware and cost review.

### 6.3 Correct integration boundary

- JEPA is a predictive representation/model family to evaluate inside the existing World Model / Intelligence Research ownership.
- Predictive Cloud remains the owner of world-state forecasting, scenarios and Digital Twin integration.
- EIF executes eligible model workloads; existing ModelRouter/IntelligenceRouter continue to select eligible inference routes.
- G-Brain provides knowledge/reasoning; MEMOS provides durable memory/history; OLATH DB records structured research/evaluation data.
- Quant Brain remains the mathematical verifier for probability, uncertainty, expected economics and calibration.
- Predictive Revenue consumes validated commercial predictions and verified outcomes.
- A JEPA encoder/predictor must not be treated as a complete general business forecaster. Video/physical latent prediction and structured commercial time-series/causal prediction are complementary workloads with different data and metrics.

### 6.4 Existing World Model work recovered

There are three distinct existing World Model assets. Preserve all three; they are not interchangeable and none should be rebuilt:

**Wave 26 — Active World-Model Learner (14 October 2026 handoff).** Historical commit `a59f2b16` added `empire_os/agi_active_world_model.py`, `scripts/benchmark_empire_active_world_model.py`, ARC-AGI-3 offline preflight and focused tests. It learned hidden action mappings in a deterministic 7×7 grid, transferred knowledge across goals and detected all 24 deliberately changed mappings. Recorded results: retained-memory learner 72/72 episodes, mean 6.667 actions; memory-reset learner 72/72, mean 8.000; fixed-assumption baseline 6/72, mean 22.333. This is a bounded synthetic environment, not visual understanding, general world intelligence or AGI.

**Wave 27 — Scientific Research Agent and falsification (14–15 October 2026 handoff).** Historical commits `81d87ef0` and `72e40ecd` added the existing scientific agent/operator and a paired negative-transfer study. The recorded falsification ran 120 synthetic episodes. Memory helped under unchanged dynamics (24/24 improvements, 96 actions saved) and showed no aggregate advantage after all 24 rule mappings changed (24/24 contradictions detected, 24 ties). The agent reused the existing ExperimentRegistryRecord, capability reviewer, cognitive-packet builder, Wave 26 environment and SHA-pinned scientific/engineering skills. It ran in OBSERVE with no side effects. These are recorded historical results; source and current branch presence still require recovery.

**Current World Model V1 — PR #185 (18 December 2026).** The open draft branch `founder/autonomous-intelligence-program-v1-20261218` contains `empire_os/world_model/opportunity_projection.py` and `tests/test_world_model_opportunity_projection.py`. The projection joins existing Opportunity Radar, Opportunity Factory Intake, Evidence Router and Opportunity History. It validates exact identities, tenant consistency, timestamps, source authority and lifecycle provenance; preserves missing evidence; and creates no predictions, buyers, outcomes, revenue, writes or side effects. Thirteen focused test methods are present. Original code head `ff6b3a77658540d6fa0fcc7376cc943fe241bd70` passed EmpireOS CI run `50402705786`. Later run `51676675259` passed the Search Fabric and Fast Gate jobs but failed two CRM PostgreSQL test jobs because the disposable fixture assumed a database role `ubuntu` that `initdb` had not created. A test-only correction now pins `initdb -U ubuntu` in commit `f941cc2d32146b5627be75e75b1e760fdf54e3aa`; the corrected head's CI rerun is pending. The PR remains open/draft and unmerged; CI is not production or commercial proof.

The Wave 26/27 source paths are not present in the current local `feat/search-fabric-auth-option-a` working branch. The 15 October handoff identifies their original isolated worktree as `/home/ubuntu/empire_worktrees/postfix_receiver_integration_20261014`. Read-only SSH recovery was attempted, but the server's host key did not match the saved known-host key. Connection was refused by strict host-key verification; no bypass or known-host change was attempted. Recover the host identity out of band before accessing that server or deciding whether the historical worktree is still available.

## 6.5 JEPA status and research gap

JEPA is an established research direction in the 18 December `docs/EMPIRE_WORLD_MODEL_AND_INTELLIGENCE_INTEGRATION_V1.md` architecture note on PR #185, with research tracks for image/video, spatial/3D, temporal/event, action-conditioned, multimodal, hierarchical, latent-dynamics, uncertainty/OOD and efficient deployment. The existing `empire_os/data/prompts/agent_world_model_architect.txt` is also present in the current EmpireOS source branch.

However, no Empire-owned JEPA training implementation, checkpoint, rights-cleared dataset manifest, reproducible JEPA experiment, benchmark result or production JEPA interface has been verified. The current PR #185 World Model projection is a commercial-domain evidence projection, not a JEPA model. The historical Wave 26 grid learner is not JEPA. Keep these distinctions explicit.

Required next evidence: recover the original JEPA research branch/assets and experiment registry; identify exact upstream methods/weights and commercial rights; record checkpoint hashes and dataset provenance; reproduce a bounded baseline comparison; and specify the World Model / Predictive Cloud interface before implementation.

## 7. Intelligence and inference ownership — preserve the product boundaries

The current ownership distinction is:

- **IFOR / Intelligence Forge:** wider intelligence system/product; the Empire Decision Engine is one component.
- **EIF / Empire Inference Fabric:** internal Empire AI engineering capability for inference execution. Its dedicated repository is `Empire-Inference-Fabric`; it is not a standalone commercial product in its current README.
- **IFOS / Inference Fabric OS:** separate standalone product with its own repository, product identity, branding and release decisions. Its README explicitly says that shared historical development does not imply integration or product inclusion.

Existing EmpireOS ModelRegistry / ModelRouter / IntelligenceRouter retain model identity, eligibility and route selection. EIF is the internal inference execution capability to integrate through explicit, versioned contracts. IFOS must not be silently treated as the runtime owner or merged into EIF.

### Current local repository evidence (read-only)

- `C:\Users\thepr\Empire-Inference-Fabric`: branch `main`, HEAD `6db32b35fdfe609054f723d2b543cf450a01b74b` (17 December 2026). Its README records a substantial bounded reference implementation and a 679-passed / 1-skipped / 1-native-test-deselected regression result, but explicitly says it is not a production inference service. The working tree currently has an uncommitted deletion of 329 lines from `src/ifos_runtime/kv_transaction.py`. **Preserve this change; do not restore, edit or overwrite it.**
- `C:\Users\thepr\IFOS`: branch `review/eif-021`, HEAD `0213af885e3c2467a684d14270253b5965f9428b` (18 December 2026). Its working tree contains multiple uncommitted modifications and new files, including qualification/serving work through EIF-078. **Preserve this worktree; do not reset, merge, rebase or edit it as part of this audit.**
- The 18 December World Model integration note on PR #185 describes later IFOS/EIF branch milestones and a recorded 716-test result. Treat that as branch-recorded evidence, not a fresh test run or production qualification. The IFOS review branch and EIF engineering repository have distinct identities and active work.

**Integration decision:** use EIF only through its actual current request/result, model-registry, identity, tenant, resource-admission, cancellation, evidence and versioning contracts. No guessed API. IFOS remains separate unless a future explicit product/integration decision is made. Do not introduce another gateway or move orchestration, memory, knowledge, skills or commercial authority into EIF/IFOS.

## 8. Hermes and OpenCode Go integration

The existing EmpireHermes repository is a Nous Research Hermes Agent fork at package version **0.18.0** in the inspected source. Hermes contains its own memory/session search, skill-learning, scheduler, subagent and tool-execution features. These overlap with MEMOS, SkillForge, AgentOS and existing workflow owners; reuse must therefore be selective. The connected Windows engineering workstation has neither `hermes` nor `opencode` available as a command on PATH; no local CLI installation was verified.

OpenCode's official Hermes integration documentation describes the `opencode-go` provider and OpenCode CLI handoff. OpenCode Go requires a session ID on each request; Hermes v0.21.6 and later send it automatically. The existing EmpireHermes 0.18.0 source is below that documented compatibility threshold. Before connecting Go/Go Plus, upgrade or rebase the existing fork through a reviewed, pinned change and test session handling, provider routing, secrets, usage limits and failover.

References:
- OpenCode Hermes harness: https://opencode.ai/docs/console/harnesses/hermes/
- Hermes provider documentation: https://hermes-agent.nousresearch.com/docs/integrations/providers

OpenCode Go Plus has not been purchased or configured in this workstream. Preserve the founder's plan to consider it after payment; do not incur spend now. The local `EmpireHermes` fork's 0.18.0 package version is below the documented OpenCode Go session-ID compatibility threshold; the portable Hermes folder did not expose a verified CLI version in the read-only check. Upgrade/rebase only after source and compatibility review. Hermes must not become a second memory system, skill registry, scheduler, command authority or agent workforce.

## 8.1 Multi-model inference portfolio

The founder's candidate portfolio includes Qwen, GLM, DeepSeek (including separately evaluated abliterated variants), Muse Glimmer 1.5 and additional models selected by future research. These are candidate models to evaluate, not a claim that each is installed, available through a current provider, or approved for production.

Integration boundary:
- Existing ModelRegistry owns canonical model identity, version, provider metadata, licence and eligibility.
- Existing ModelRouter / IntelligenceRouter select the model capability and route.
- EIF executes the selected inference workload and returns execution evidence.
- ATHENA coordinates task selection and evaluates the result; model choice never changes execution authority.
- Predictive Cloud and Quant Brain remain the owners of forecasting, mathematical evaluation and calibration.

Use a shared, versioned benchmark suite with independently labelled and held-out cases. Evaluate each model by task class: general reasoning, coding, research, structured extraction, multimodal understanding, tool-call reliability and domain-specific prediction support. Record:
- task success and severity-weighted error;
- evidence grounding, citation correctness and unsupported-claim rate;
- calibration and uncertainty quality;
- false-refusal and missed-boundary rates, measured against an explicit policy test set;
- prompt-injection and adversarial robustness;
- structured-output and tool-call validity;
- latency, throughput, context limits, memory/VRAM and resource consumption;
- privacy/residency, provider retention, licence and permitted commercial use;
- cost per independently verified successful task.

"Uncensored" is not a quality metric and does not grant authority. Measure whether a model handles permitted requests accurately without unnecessary refusal while still respecting security, privacy, legal and execution-policy boundaries. Do not select or promote a model solely because it is less restrictive, scores well on synthetic examples or performs well on one benchmark.

## 9. Priority capability gaps

| Priority | Gap | Required next action | Promotion condition |
|---|---|---|---|
| P0 | Astra implementation mapping under ATHENA | Document the exact relationship between existing Astra Executive code/contracts and ATHENA's central command role; preserve existing behavior and interfaces while removing any ambiguity about authority. | One ATHENA command authority, one mapped implementation path, no parallel executive. |
| P0 | MEMOS source and persistence interface | Recover the actual separately preserved MEMOS candidate referenced by OLATH's connection contract; distinguish it from the unrelated/dirty `MEMOS-source-repo` folder. Verify tenant-scoped read/write, retention, export and deletion receipts. | Authenticated owner-confirmed round-trip and cross-tenant negative tests. |
| P0 | G-Brain runtime interface | Recover actual runtime owner/API and verify source-linked retrieval, provenance and permissions. | Owner-confirmed read canary and access-boundary tests. |
| P0 | OLATH DB interface | Resolve canonical spelling and retrieve schema/API, experiment and dataset contracts. | Owner-confirmed structured record/read-back and lineage tests. |
| P0 | IFOR / EIF / IFOS ownership boundary | Keep IFOR as intelligence owner, EIF as internal inference-execution capability and IFOS as separate product; reconcile contracts without repository/product conflation. | Owner-approved interface map, authenticated isolated EIF canary and failure/recovery tests; no IFOS merge implied. |
| P1 | 23-skill candidate quality | Run existing SkillForge CLI, regression suite and independent per-skill positive/negative/adversarial/held-out evaluation for the 17 distinct candidates. | Independent quality review and exact digest approval; six overlap topics remain with existing owners. |
| P1 | JEPA provenance and reproducibility | Recover original research branch/assets and experiment registry; inventory checkpoints/datasets; evaluate V-JEPA 2.1 and other candidates under rights review. | Reproducible benchmark against a capable baseline, with rights-cleared data and no regression. |
| P1 | World Model ↔ Predictive Cloud contracts | Retrieve current state/event/forecast/uncertainty contracts; bind model outputs to evidence, time and provenance. | Prediction-vs-observation calibration and Digital Twin scenario tests. |
| P1 | Private data advantage | Define rights-cleared source manifests, tenant/purpose boundaries, immutable lineage and locked train/validation/test/adversarial partitions using existing data owners. | Independent data-quality, privacy, rights and leakage review. |
| P2 | Hermes/OpenCode Go | Upgrade the existing Hermes fork from 0.18.0 to a Go-compatible version, then test OpenCode Go provider and CLI delegation. | Pinned compatibility tests and owner/authority/security review. |
| P2 | March 2027 server | Size from measured model/JEPA workloads, memory, storage, redundancy, network and recovery requirements. | Capacity benchmark, cost approval, backup/restore and security acceptance. |

## 10. Data and learning contract

EmpireDB remains the canonical enterprise data authority. OLATH is a separate PostgreSQL-native product and a possible bounded storage/connector dependency for MEMOS; it is not an EmpireDB replacement or automatically the canonical experiment registry. The OLATH connection contract is deliberately narrow: it opens a dedicated nonpooled connection and issues no SQL; the consuming repository must perform authenticated project/tenant binding, transaction isolation, rollback and closure itself. The contract's disposable acceptance is not a MEMOS integration test.

The recovered MEMOS efficiency review reports a **68.25% synthetic review-payload byte reduction and 29 passing regression tests**, but the underlying source checkout and test logs were not recovered in this audit. Treat those as document-reported results, not independently verified implementation or production performance. The earlier MEMOS architecture attempt also identifies candidate-only status and outstanding tenant isolation, deletion and conflict-resolution controls. The efficiency review's proposals (adaptive context budgets, provenance-aware semantic deduplication, incremental retrieval and model-call reuse) must be evaluated against the actual MEMOS source before adoption; do not assume that a design document is implemented.

Empire's durable advantage is permissioned, provenance-complete task/outcome data—not raw volume. Use existing data and memory owners.

For every dataset or example, retain source identity, owner, collection time, content hash, licence/consent/contract, permitted purpose, jurisdiction, privacy class, tenant scope, transformation lineage, labels/adjudication, synthetic-versus-real status, partition and expiry/review state.

Keep retrieval knowledge, demonstrations, training, validation, locked test and adversarial data partitions separate. Prevent near-duplicate leakage. Customer data is not training data merely because Empire can access it. Synthetic/simulated data cannot establish real-world prevalence or become verified outcome memory. No model training, fine-tuning, embedding refresh or model promotion is authorised by this audit.

## 11. Repository and approval integrity

- PR #181 remains **open and unmerged**. It contains 23 candidate skill documents plus eight supporting documents and this audit; its current head was updated by documentation-only commits. It targets `fix/search-fabric-atomic-archive-reconciled-20261207`, not `main`.
- The 12 December founder approval recorded in PR #181 applies in principle to candidate content at `f911b1a8ff0dc48b89c0eef3f84d20d234a4365d`, subject to owner boundaries. It does not authorise merge, trust-registry changes, mappings, Knowledge Garden activation, training, deployment or authority expansion.
- PR #181 targets `fix/search-fabric-atomic-archive-reconciled-20261207`, not `main`. GitHub reports that this base branch and `main` have diverged substantially. Do not retarget or merge without explicit branch/owner reconciliation.
- No workflow run was returned for PR #181's latest documentation-only head `747622375938dbcb2dd3ff6725425d0c75bd45f3`. This audit does not claim CI or tests passed.
- PR #185 (`founder/autonomous-intelligence-program-v1-20261218`) remains open/draft, base `agent/data-cloud-wave4`, current head `19ed5f846149b72e009b1cf3dab2d41635215776` (13 changed files, 55 commits). Original code CI run `50402705786` passed; later run `51676675259` exposed the CRM fixture role issue described above; the test-only correction is committed at `f941cc2d32146b5627be75e75b1e760fdf54e3aa`, followed by documentation-only tracker updates. No CI run has yet been returned for the latest head. It is unmerged and not production-activated.
- PR #186 (`founder/business-transformation-managed-intelligence-v1-20261218`) remains open/draft and stacked on PR #185. Its last verified head `c3ef710986948910cc1586e20cbcd7dd5d543527` passed CI run `50918119676`, but its base PR #185 has advanced with multiple documentation/test commits. It needs owner-managed stack synchronization; no rebase or merge was performed. It is unmerged and not production-activated.
- The current local EmpireOS working tree is clean on `feat/search-fabric-auth-option-a` at `5e8e0c0579f4e0a90602bb52fe42a610abf5609f` (19 December 2026). The PR #185 World Model projection is on its separate draft branch and is not in that current local branch.
- PR #183 is a separate open, draft, documentation-only private-assistant/mobile specification. It identifies the same MEMOS, G-Brain, EIF, identity and client-interface gaps. Coordinate with it and existing Conversation OS continuity issue #169; do not create a duplicate assistant backend or conversation ledger.

## 12. Execution sequence

1. Preserve this audit and the existing 10-layer / 23-skill / 19-stage source documents.
2. Recover the canonical ATHENA/Astra ownership decision and original World Model/JEPA assets.
3. Retrieve and verify MEMOS, G-Brain, OLATH DB, EIF, AgentOS and identity interfaces from their actual owners.
4. Reconcile contracts and produce a dependency/interface map using the existing owners.
5. Run SkillForge's existing acceptance command and focused/adjacent/negative tests in its authorised checkout; evaluate only the 17 distinct advisory candidates. Do not rebuild SkillForge.
6. Establish the JEPA research benchmark and rights-cleared dataset manifest; run isolated experiments only after environment and compute are available.
7. Integrate through existing ModelRouter/IntelligenceRouter, EIF, Predictive Cloud, Quant Brain, Digital Twin and Economic Memory contracts.
8. Verify prediction-versus-observation calibration, tenant isolation, security, failure recovery, cost and real outcomes.
9. Prepare the March 2027 server from measured requirements; promote no capability without evidence and its separate approval.

## 13. Explicit non-actions

This audit and documentation update do not merge PRs, alter trust pins or task mappings, activate skills, change production code, ingest data, refresh embeddings, train/fine-tune/promote models, download checkpoints, install Hermes/OpenCode, spend money, migrate databases, restart services, deploy infrastructure, publish products or expand authority. No local worktree was modified. The dirty `Empire-Inference-Fabric`, `IFOS` and `MEMOS-source-repo` worktrees are preserved. The old server's SSH host-key mismatch was not bypassed and `known_hosts` was not changed.

**Definition of completion:** each capability is either (a) integrated into its existing canonical owner and independently verified, or (b) explicitly recorded as a justified gap with owner, interface, evidence requirement, dependency and promotion gate. A diagram, draft skill, code file, benchmark proposal or passing unit test alone is not completion.
