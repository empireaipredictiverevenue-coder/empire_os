# Empire AGI — Candidate Skill Owner and Overlap Review

**Status:** Read-only architecture and content reconciliation.  
**Draft branch:** `founder/empire-agi-skills-draft-20261212`  
**Purpose:** Decide where the 23 lesson-derived methods belong without duplicating existing Empire owners or creating new runtime services.

## Executive decision

The 23 lessons describe valuable methods, but they do not justify 23 independent runtime capabilities, agents, routers or governance systems.

**Preserve the 23 lesson topics as the learning/research curriculum. Do not treat the 23 SKILL.md files as 23 approved production skills.**

The following six candidates should not be promoted as independent operational skills because their core workflow belongs to an existing owner:
1. Cognitive orchestration → existing AGI orchestrator/control plane and Astra Executive.
2. Goal planning → Astra Executive and AgentOS.
3. Continual learning → MEMOS, Cortex learning loop and SkillForge.
4. Intelligence evaluation → SkillForge's existing evaluation/benchmark/promotion lifecycle.
5. Governance/control → Decision and Governance / Control Fabric.
6. Scientific discovery → extend the existing Scientific Agent and `empire-scientific-evidence-diligence` workflow; do not create a second scientific agent.

Other overlaps are capability-method relationships rather than duplicate owners. Retain them as advisory research candidates only where they add a distinct method and clearly call the canonical owner.

No existing approved skill, runtime code, registry, exact task mapping or architecture owner was changed by this review.

## 1. Owner decision matrix

| Candidate | Canonical owner / existing implementation | Actual overlap | Recommended disposition |
|---|---|---|---|
| `empire-agi-abstract-reasoning` | G-Brain; AGI cognitive architecture | Reasoning/concept formation is a method within existing reasoning capability, not a new service. | Keep as an advisory method candidate; no separate reasoning engine. |
| `empire-agi-adversarial-robustness` | Security/Decision and Governance; Control Fabric; existing AI evaluation/red-team controls | Threat modelling and robustness testing cross existing security and evaluation owners. | Keep as security/evaluation method guidance; no new security plane and no offensive authority. |
| `empire-agi-agency-autonomy` | AGI capability registry; AgentOS; Agent & Tool Execution Plane; Decision and Governance | Agency and autonomy are bounded by existing capability declarations and execution authority. | Keep as architecture/assessment guidance; never create autonomous privileges or new execution loop. |
| `empire-agi-architecture-integration` | EmpireOS and canonical ten-layer architecture | Integration is architecture governance, not a separate runtime skill domain. | Keep as architecture review reference; not an independently dispatched runtime capability. |
| `empire-agi-causal-reasoning` | G-Brain; Quant Brain; Predictive Cloud; OLATH DB | Causal inference methods inform existing reasoning, quantitative analysis and scenario work. | Keep as a distinct advisory method; store structured evidence/results in OLATH DB through existing contracts. |
| `empire-agi-cognitive-orchestration` | `agi_orchestrator.py`; `agi_control_plane.py`; `astra_executive.py`; AgentOS | Candidate describes the same perception-to-plan-to-governance cycle already composed by these owners. | Do not promote as an independent skill route. Retain its useful checklist in the architecture/curriculum; no second orchestrator. |
| `empire-agi-collective-intelligence` | AgentOS; Agent & Tool Execution Plane; independent verification | Multi-agent collaboration is a method over the existing workforce. | Keep as an advisory evaluation method; no new workforce, council scheduler or authority. |
| `empire-agi-continual-learning` | MEMOS; Cortex learning loop; SkillForge proposals; OLATH DB; EIF | Candidate spans memory updates, skill revisions, dataset curation and model-weight training, which have separate existing owners and gates. | Keep as research/design guidance only. Do not promote as an operational learning controller or authorize training. |
| `empire-agi-counterfactual-simulation` | Predictive Cloud; G-Brain; MEMOS | Counterfactual branches are part of the existing scenario/simulation capability. | Keep as a distinct reasoning method under Predictive Cloud; no separate simulator. |
| `empire-agi-curiosity` | AGI orchestrator evidence-gap/workstream selection; G-Brain; SkillForge research | Knowledge-gap detection is a method for proposing bounded research. | Keep as advisory method; no autonomous task dispatch or permission. |
| `empire-agi-embodied-action-understanding` | World-model architecture; Agent & Tool Execution Plane; Decision and Governance | Action prediction and post-action observation relate to the existing governed execution cycle. | Keep as action-understanding method; no physical or digital execution authority. |
| `empire-agi-goal-planning` | `astra_executive.py`; AgentOS; Decision and Governance | Astra already derives goals and builds plans; AgentOS owns task/workflow coordination. | Do not promote as a separate planner. Retain method details as Astra/AGI design guidance. |
| `empire-agi-governance-control` | Decision and Governance; Control Fabric; capability registry | Candidate restates authority, policy, approval and intervention boundaries. | Do not promote as a second policy skill/engine. Preserve as a governance reference only. |
| `empire-agi-intelligence-evaluation` | SkillForge static evaluator, benchmark process and promotion preflight; OLATH DB for records | Candidate provides a useful evaluation methodology, but SkillForge already owns the evaluation lifecycle. | Do not create a second evaluator or promotion workflow. Reuse the candidate's measurement checklist inside existing SkillForge procedures after owner review. |
| `empire-agi-metacognition` | G-Brain; AGI orchestrator; `empire-evidence-verification` | Self-checking is related to evidence verification but is not independent verification. | Keep as distinct self-evaluation guidance; require a separate verifier and calibrated evidence. |
| `empire-agi-multimodal-understanding` | Data and Knowledge layer; G-Brain; EIF inference execution | Modality grounding/fusion is a capability across existing data and inference owners. | Keep as advisory method; do not add another modality router or duplicate data store. |
| `empire-agi-parallel-scenario-intelligence` | Predictive Cloud; G-Brain; MEMOS | Candidate explicitly states this is an integrated Predictive Cloud capability. | Keep as Predictive Cloud method documentation; no independent scenario service. |
| `empire-agi-scientific-discovery` | Existing Scientific Agent; `empire-scientific-evidence-diligence`; OLATH DB; Predictive Cloud | Existing skill already owns scientific evidence, rights, reproducibility, independent replication and readiness. Candidate adds hypothesis generation and experiment design. | Do not create a second scientific agent. Reconcile its hypothesis/experiment-design steps into the existing scientific workflow only through a separately reviewed, digest-controlled change. |
| `empire-agi-self-model` | G-Brain; capability registry; SkillForge evaluation; model/runtime telemetry | Capability self-assessment must derive from measured evidence and existing records. | Keep as an advisory calibration method; no self-declared capability or authority. |
| `empire-agi-social-intelligence` | AgentOS identity/trust; Search Fabric; Decision and Governance | Actor modelling must use verified identity and sourced observations. | Keep as cautious advisory reasoning; no sensitive profiling, impersonation or autonomous contact. |
| `empire-agi-spatial-physical-intelligence` | Canonical AGI world-model architecture; Predictive Cloud | Spatial/physical state is already a declared world-model sublayer. | Keep as a distinct reasoning method under the existing world model; no duplicate spatial service or physical control. |
| `empire-agi-transfer-generalization` | G-Brain; EIF; SkillForge evaluation; OLATH DB | Transfer is a model/capability evaluation method, not a new runtime owner. | Keep as advisory research method; no cross-tenant data movement or model training/promotion. |
| `empire-agi-world-modeling` | Predictive Cloud world-state prediction; G-Brain; MEMOS | Candidate explicitly assigns world-state prediction to Predictive Cloud. | Keep as world-model method documentation; no second world-model service. |

## 2. Existing owner evidence

### Cognitive coordination and planning
- `agi_orchestrator.py` describes a governed cognitive coordination layer and explicitly does not execute tools or perform commercial/financial actions.
- `agi_control_plane.py` owns typed cognitive packets and authority/readiness contracts.
- `astra_executive.py` implements a world-state → goals → priority → plan → delegate → review contract. Its module documentation states that a plan is not authority.
- `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md` places the governed worker plane beneath Astra and explicitly says it does not replace Astra or Control Fabric.

### Skill evaluation and learning
- `skillforge_evaluation.py` is deterministic and side-effect-free. Its output labels the result `static_contract_only`, sets `agent_quality_verified=false`, `approved=false`, and `authority=none`.
- `skillforge_proposals.py` is a review-only draft proposal mechanism; it does not change the approved library, registry, department queue or agent authority.
- `empire-skill-authoring` already requires narrow scope, inputs/outputs, deterministic checks, dependencies, licence inventory, isolated benchmarking and digest-pinned approval.
- `empire-scientific-evidence-diligence` already defines original-source provenance, rights, experiment methods, replication, evidence stages and scientific execution restrictions.

These are actual source-level ownership contracts, not assumptions based on product names.

## 3. Promotion grouping

### Not standalone operational skill promotions
- Cognitive orchestration
- Goal planning
- Continual learning
- Intelligence evaluation
- Governance/control
- Scientific discovery

These six may remain in the draft branch as lesson-aligned research artifacts, but their methods should be folded into owner documentation or existing skills only through separately reviewed changes. Their presence in the Skills Library draft is not a reason to dispatch or activate them.

### Distinct advisory method candidates
The other 17 candidates can remain distinct method documents for further evaluation, provided their integration sections continue to name the existing owner and their authority remains advisory. This is not approval to promote them.

## 4. Safe consolidation sequence

1. Preserve this matrix as the source of truth for the current overlap review.
2. Do not edit any existing approved skill or change its SHA-256 trust pin as part of this draft review.
3. For the six non-standalone candidates, decide through owner review whether the useful method belongs in an existing owner document, the AGI architecture reference or the lesson curriculum. Do not merge automatically.
4. Reconcile the remaining 17 method candidates against their actual task triggers and existing exact selector mappings. Do not add broad/fuzzy dispatch mappings.
5. Run the repository's existing SkillForge evaluator and regression suite from a verified checkout. A GitHub file read is not a code execution environment.
6. Build independently labelled positive, negative, adversarial and held-out cases; compare baseline and candidate outputs. Do not let the candidate skill author its own gold labels or certify itself.
7. Run existing promotion preflight against exact candidate digests. Any trust registry, selector, role mapping, Knowledge Garden activation or runtime change requires its own explicit approval.

## 5. Evaluation execution boundary

The existing scripts were inspected at source level:
- `scripts/skillforge_evaluate.py` enumerates the local SkillForge catalogue and calls the deterministic static evaluator. It is read-only and reports `agent_quality_verified=false` and `approved=false`; it still requires execution in a verified checkout.
- `scripts/skillforge_benchmark.py` scores already-produced baseline/candidate outputs against supplied holdout labels. It does not run agents or independently verify label provenance.
- `scripts/skillforge_promotion_preflight.py` renders a blocked/ready review plan; it has no trust-registry write path and still requires independent labels, security/privacy/IP review and founder approval for the exact digest.
- The current CI workflow targets pull requests into `main` and `agent/data-cloud-wave4`. PR #181 currently targets `fix/search-fabric-atomic-archive-reconciled-20261207`; no workflow run exists for its current HEAD. The workflow's test list does not run the SkillForge evaluator or paired benchmark.
- The repository contains related tests for department skill preflight and Astra skill advice, but those do not establish candidate quality for these 23 skills.

Therefore this review did not claim a CLI/test/benchmark run. The GitHub file interface is read-only and no verified repository execution environment was available. No workflow was dispatched and no CI configuration was changed.

## 6. Non-actions

No existing approved skill was edited. No digest pin, trust registry entry, selector mapping, role mapping, Knowledge Garden state, runtime code or production configuration was changed. No new agent, service, router, scheduler, database, simulator, memory or governance system was created. No model training, ingestion, embedding refresh, deployment, migration, restart, spending or external action occurred.

**Disposition:** Owner overlap review documented. The 23-lesson research curriculum remains intact. Six candidate skills are classified as owner-method consolidation candidates rather than standalone operational promotions. The other 17 remain unapproved advisory method candidates. Source-level evaluation contracts are verified; actual SkillForge CLI execution, relevant regression tests and independent quality evaluation remain outstanding.
