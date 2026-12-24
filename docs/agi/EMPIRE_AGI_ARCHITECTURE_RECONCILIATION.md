# Empire AGI — Existing Architecture Reconciliation

**Status:** Read-only source reconciliation recorded on the draft review branch. This document does not approve, activate, map, load, train, deploy or otherwise operationalise the 23 candidate skills.

**Repository baseline inspected:** `fix/search-fabric-atomic-archive-reconciled-20261207`  
**Draft portfolio:** PR #181, branch `founder/empire-agi-skills-draft-20261212`  
**Scope:** Existing AGI architecture, Astra, memory/learning, agent execution, governance, model routing and SkillForge ownership.

## 1. Executive finding

Empire already has a substantial agentic-intelligence architecture and a working SkillForge subsystem. The 23 lesson-derived skills belong inside the existing `empire_os/skills_library/skills/` catalogue and its existing trust, mapping and loader controls. They must not create another skill registry, learning pipeline, memory, planner, agent workforce, model router, simulator, evaluation platform or governance plane.

The 23 candidate `SKILL.md` files in PR #181 are placed in the existing Skills Library path. The PR changes no runtime code, task mappings or trust registry. In the inspected baseline, the task selector uses explicit mappings and the loader requires an approved SHA-256 digest. Therefore, the candidate files are not automatically loadable merely because they exist in the repository.

## 2. Canonical architecture reconciliation

### Ten-layer architecture is the strategic architecture

The founder-approved ten layers remain the top-level architecture:

1. Foundation
2. Data and Knowledge
3. Intelligence Substrate
4. Cognitive Architecture
5. Intelligence Research
6. Agent Workforce
7. Decision and Governance
8. Commercial Intelligence
9. Products and Distribution
10. Experience and Control

### Existing 19-stage AGI cognitive stack remains a lower-level decomposition

The existing `docs/AGI_INTELLIGENCE_ARCHITECTURE.md` (20 September 2026) describes evidence grounding, perception, world modelling, memory, goals, planning, model routing, specialists, deliberation, verification, simulation, policy, execution bus, runtime safety, learning, self-improvement, evaluation, identity/trust and decision audit.

This is not a competing ten-layer architecture. Preserve it as the detailed cognitive/operational decomposition and map its responsibilities into the ten layers. Do not replace it or create a second orchestration stack.

### Existing executive coordination remains intact

The source snapshot contains:
- `empire_os/agi_orchestrator.py`: composes specialist intelligence, evidence gaps, memory routing and verification requirements; declares no execution, commercial, financial, accounting or model-weight authority.
- `empire_os/agi_control_plane.py`: typed cognitive packets, memory references, authority modes and evidence-backed readiness assessment; no tool execution or production mutation.
- `empire_os/astra_executive.py`: current executive goal/state/plan/delegation composition using existing evidence and Control Fabric contracts.
- `empire_os/agent_execution_plane.py` and `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md`: governed worker routing, worker isolation, verification and control boundaries.

Empire AGI is the overarching cognitive architecture. The inspected source snapshot contains the existing Astra Executive implementation. **Founder direction dated 24 December 2026 establishes ATHENA as the central intelligence and command authority across Empire AI.** Preserve the existing Astra code and contracts as a bounded implementation/component to be mapped under ATHENA; Astra is not a competing or peer command authority. Do not create a second executive, silently delete Astra, or silently replace existing interfaces.

## 3. Existing owner and interface map

| Responsibility | Existing owner / source evidence | Reconciliation decision |
|---|---|---|
| Core orchestration and task state | EmpireOS; Astra Executive; AGI orchestrator/control plane | Reuse. No new orchestrator or task scheduler. |
| Skills and instruction loading | SkillForge; Skills Library; `skill_exchange.py`; `skill_trust.py` | All lesson skills remain candidates in this existing path. |
| Memory routing | `agi_memory.py`; `economic_memory.py`; Cortex learning | Preserve typed memory contracts and verified-outcome rules. MEMOS remains the founder-designated durable memory/history owner; this repository inspection does not prove a direct MEMOS runtime adapter. |
| Knowledge and reasoning | Existing G-Brain owner per founder architecture | Preserve G-Brain ownership. No separately named G-Brain implementation was identified in the inspected repository package; interface/runtime proof remains outstanding. |
| Learning capture | SkillForge observations/proposals; Cortex; Economic Memory | Reuse existing capture and review lifecycle. Do not create another learning loop. |
| Prediction and scenarios | Predictive Cloud; Quant Brain; existing AGI Predictive Cloud architecture contract | Predictive Cloud retains prediction, world-state forecasting and Parallel Scenario Intelligence. No second simulator or forecasting platform. |
| Model selection | `model_router.py`; `intelligence_router.py`; model registry and existing gateway/runtime | Reuse. EIF remains the founder-designated inference execution owner; this inspection does not establish the full EIF runtime implementation. |
| Agents and collaboration | AgentOS / Agent Reach per founder architecture; existing agent execution plane and specialist mesh | Reuse existing identities, routing, leases and execution controls. No second agent workforce. |
| Authority and policy | Decision and Governance per founder architecture; Control Fabric; AGI capability registry; execution-plane controls | Keep policy external to skill text and model prompts. No skill can grant authority. |
| Structured research/evaluation records | OLATH DB per founder architecture; existing dataset/evaluation contracts | Preserve OLATH DB ownership. This repository inspection does not establish the complete live OLATH DB integration. |
| Commercial outcomes | Predictive Revenue / existing commercial truth, Cortex and Economic Memory | Only verified outcomes qualify as outcome-conditioned learning. Forecasts and synthetic data are not actual outcomes. |

**Evidence limitation:** Names and contracts in founder-approved architecture are not proof that every named external/system owner is wired into this repository checkout or a live runtime. Where no direct adapter or runtime evidence was found, the mapping above records the canonical owner but does not claim integration.

## 4. SkillForge: existing capability, not a new build

The baseline contains:
- Existing Empire-owned skill packs under `empire_os/skills_library/skills/`.
- Explicit task-to-skill selection in `empire_os/skill_exchange.py`; no fuzzy text matching to expand authority.
- SHA-256 trust checks, safe-path checks and bounded context in `empire_os/skill_trust.py`.
- Explicit approval registry in `config/skill_trust_registry.json`.
- Evidence-backed learning capture in `empire_os/skillforge_learning.py`.
- Review-only proposal generation in `empire_os/skillforge_proposals.py`.
- Existing SkillForge catalogue, evaluation, benchmark and promotion-preflight scripts.

### Current registry fact versus historical documentation

The inspected baseline's `config/skill_trust_registry.json` contains **12 approved entries**. Each inspected approval is scoped to `advisory_instruction_only`, sets `external_execution_authority=none`, and does not claim independent skill quality verification. The SkillForge completion report's statement of zero approved packs describes its earlier 9 October 2026 acceptance snapshot; it must not be repeated as the current checked-in registry count.

The 23 new candidate skills have no trust-registry approvals and no task-selector mappings in this PR. The existing loader requires an exact approved digest. Therefore the PR does not activate or load these candidates.

### Existing skills that must be reused rather than duplicated

At minimum, reconcile against these existing skills:
- `empire-engineering-verification`
- `empire-evidence-verification`
- `empire-forecast-validation`
- `empire-scientific-evidence-diligence`
- `empire-skill-authoring`
- `empire-identity-resolution`
- `empire-revenue-readiness`
- `empire-revenue-reconciliation`
- `empire-search-source-reliability`
- `empire-seo-intelligence`
- `empire-commercial-email-copy`
- `empire-reply-triage`

The new AGI skills should add genuinely distinct cognitive methods. Where the procedure is already covered, link to or improve the existing owner skill through its review process rather than creating a competing instruction pack.

## 5. Twenty-three lesson-skill reconciliation

| # | Candidate skill | Existing owner / overlap | Disposition for review |
|---:|---|---|---|
| 1 | World modelling | Intelligence Fabric / existing AGI world-model contracts | Retain as a distinct capability candidate; consume canonical state and provenance. |
| 2 | Causal reasoning | Existing causal regression/evidence paths; scientific evidence diligence | Retain only for causal identification, interventions and counterfactual validity; reuse existing causal owner. |
| 3 | Metacognition | Evidence verification and engineering verification | Review for distinct calibration/error-detection methods; do not duplicate generic verification instructions. |
| 4 | Continual learning | SkillForge, Cortex and Economic Memory | Retain as learning-method guidance only; no second observation, memory or promotion pipeline. |
| 5 | Transfer/generalisation | Existing evaluation and benchmark infrastructure | Retain as a distinct evaluation/capability method; use existing benchmark owners. |
| 6 | Abstract reasoning | G-Brain / cognitive architecture | Retain as a candidate method; G-Brain remains the reasoning owner. |
| 7 | Scientific discovery | Existing Scientific Agent and `empire-scientific-evidence-diligence` | Merge/reconcile with the existing scientific diligence skill; no parallel research agent or evidence pipeline. |
| 8 | Cognitive orchestration | Astra Executive, AGI orchestrator and control plane | Treat primarily as architecture/integration guidance; do not create another runtime orchestrator. |
| 9 | Curiosity | Astra evidence-gap and workstream prioritisation; Predictive Cloud value-of-information inputs | Retain as a bounded investigation-selection method; no autonomous authority. |
| 10 | Goal planning | Astra Executive and existing planner/department dispatch | Reconcile with existing goal and plan contracts; no second planner or scheduler. |
| 11 | Counterfactual simulation | Predictive Cloud and Quant Brain | Retain as method guidance; use existing simulation/scenario owners. |
| 12 | Parallel Scenario Intelligence | Predictive Cloud (founder-designated owner) | Retain as a skill explaining use/evaluation of the existing capability; no separate engine. |
| 13 | Multimodal understanding | Existing multimodal and digital-avatar components; EIF execution | Retain as capability guidance; do not create a second modality router or model runtime. |
| 14 | Spatial/physical intelligence | Existing geospatial, volumetric and physical-world work; Predictive Cloud where forecasting applies | Retain as capability guidance; verify existing data and geometry contracts before proposing components. |
| 15 | Embodied action understanding | Existing typed agent/tool execution plane | Retain for state-action prediction and safe digital/simulated interaction; no assumption of physical-robot authority. |
| 16 | Social intelligence | AgentOS / Agent Reach; existing identity and trust contracts | Retain as reasoning guidance; use existing agent identity and trust. |
| 17 | Collective intelligence | Existing agent workforce, Astra deliberation and execution plane | Retain only where it adds measurable group-versus-single-agent value; no second agent mesh or council. |
| 18 | Self-model | Existing capability/readiness/evaluation and agent identity evidence | Retain as evidence-calibrated capability modelling; do not create new identity or credential authority. |
| 19 | Agency/autonomy | AGI capability registry, Control Fabric and execution plane | Retain as conceptual/decision guidance; actual authority remains external and separately granted. |
| 20 | Governance/control | Decision and Governance, Control Fabric and existing security controls | Review for explanatory coverage only; must not become a second policy engine or modify permissions. |
| 21 | Adversarial robustness | Existing Promptfoo/red-team, SkillForge trust controls, agent identity and security owners | Retain as threat-model/evaluation guidance; no new security platform. |
| 22 | Intelligence evaluation | Existing SkillForge benchmark, promotion preflight and domain holdouts | Reconcile into existing evaluation lifecycle; no duplicate benchmark platform or aggregate AGI score. |
| 23 | Architecture integration | Canonical ten-layer architecture and existing AGI architecture contracts | Retain as architecture-review guidance; no autonomous architecture mutation or implementation authority. |

## 6. Data, training and evaluation ownership

The draft data blueprint and training lifecycle are directionally compatible with the existing architecture, subject to these boundaries:

1. Reference knowledge and retrieval material require source provenance, rights, version and permitted-purpose metadata.
2. Skill demonstrations and task examples must be separated from held-out validation/test cases.
3. Synthetic and simulated data must remain labelled as such and cannot prove real-world performance or become actual outcome memory.
4. Operational/customer data is not training data merely because it is accessible.
5. Cortex/Economic Memory require verified outcomes for outcome-conditioned learning; forecast-derived and synthetic outcomes are excluded.
6. Start with skill instructions, retrieval, examples or deterministic workflow checks. Model-weight training is a separate, evidence-justified and explicitly approved activity.
7. Use existing SkillForge benchmark, promotion preflight and independent review. Passing static format checks is not proof of skill quality.
8. No model, skill, agent or benchmark may approve its own promotion.

## 7. Ten-layer mapping of the 23 capabilities

| Ten-layer owner | Capability groups |
|---|---|
| 1. Foundation | Multimodal/model execution dependencies, model efficiency and EIF interface |
| 2. Data and Knowledge | Perception evidence, world-state data, provenance, memory, continual-learning datasets |
| 3. Intelligence Substrate | World models, spatial/physical representations, multimodal grounding |
| 4. Cognitive Architecture | Causality, metacognition, abstract reasoning, curiosity, counterfactuals, goals, planning, self-model and orchestration |
| 5. Intelligence Research | Scientific discovery, transfer/generalisation, continual-learning research and capability evaluation |
| 6. Agent Workforce | Social intelligence, collective intelligence, embodied/digital action and specialist collaboration |
| 7. Decision and Governance | Agency/autonomy boundaries, ethics, adversarial robustness, policy, safety and recovery |
| 8. Commercial Intelligence | Predictive Cloud scenarios, causal business reasoning, calibration and verified commercial outcomes |
| 9. Products and Distribution | Domain-specific delivery of validated intelligence through existing Empire products |
| 10. Experience and Control | Founder oversight, evaluation visibility, approval surfaces, audit and operator feedback |

Capabilities may cross layers. This is an ownership map, not a requirement to create one software module per row.

## 8. Confirmed gaps and evidence limits

- The 23 candidate skills have not undergone the full per-skill Skills Forge benchmark, independent quality review or held-out evaluation.
- No new skill has been added to the trust registry, task mappings, role mappings or Knowledge Garden ACTIVE state by this portfolio.
- The current checked-in trust registry contains 12 approved advisory entries; their registry status does not establish independently verified skill-quality gains.
- The inspected source package contains `agi_memory.py`, Cortex and Economic Memory contracts. A direct MEMOS runtime adapter was not established in this inspection.
- No separately named G-Brain implementation was identified in the inspected `empire_os/` package. G-Brain ownership remains as founder-defined; integration evidence is outstanding.
- EIF is the founder-designated inference execution owner. The inspected `model_router.py` and `intelligence_router.py` confirm existing model selection ownership, but do not prove a complete proprietary EIF runtime.
- The inspected repository is a source snapshot, not proof of current production deployment or live runtime behavior.
- The existing SkillForge completion record says not to rebuild its engineering plumbing absent a failed acceptance gate or new requirement.

## 9. Explicit non-actions

This reconciliation performed no source-code edits, runtime changes, trust-registry changes, task/role mapping changes, Knowledge Garden activation, data ingestion, embedding refresh, model training/fine-tuning, model promotion, migration, deployment, restart, spending, external communication or publication.

## 10. Required next review sequence

1. Review each candidate against the existing owner skill and capability contract; merge duplicate procedure content into the existing owner where appropriate.
2. Run the existing SkillForge static catalogue and bounded evaluation workflow in its authorised environment; do not assume a documentation review equals a quality pass.
3. Build representative positive, negative, adversarial and held-out cases for each distinct capability, with provenance and independent labels.
4. Reconcile any candidate task mapping with the existing exact task selector and owner; do not add mappings merely to make all 23 skills loadable.
5. Obtain explicit approval for each exact skill digest before trust-registry changes or activation.
6. Separately verify MEMOS, G-Brain and EIF interfaces with their actual system owners before claiming end-to-end integration.

**Disposition:** Architecture reconciliation recorded. Preserve the 23 lesson skills as review candidates in the existing Skills Library. Reuse existing owners and controls. No activation or implementation authority is implied.
