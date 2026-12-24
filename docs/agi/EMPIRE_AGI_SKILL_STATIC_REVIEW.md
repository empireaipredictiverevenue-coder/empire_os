# Empire AGI — 23 Candidate Skill Static Review

**Review status:** Static contract predicates replayed against all 23 candidate files retrieved from the draft PR branch. No candidate was approved, pinned, mapped, loaded or activated.

**Review branch:** `founder/empire-agi-skills-draft-20261212`  
**Existing SkillForge baseline:** `fix/search-fabric-atomic-archive-reconciled-20261207`  
**Review scope:** Static structure, trust/authority wording, size, known unsafe-instruction markers, overlap with existing Empire skills and ownership boundaries.

## 1. Executive result

| Check | Initial review | Current draft after correction |
|---|---:|---:|
| Candidate skills inspected | 23 | 23 |
| Pass existing static contract predicates | 2 | 23 |
| Fail existing static contract predicates | 21 | 0 |
| Missing required Evidence contract heading | 19 | 0 |
| Missing explicit authority marker | 11 | 0 |
| Oversized (>128,000 bytes) | 0 | 0 |
| Matched existing unsafe marker strings | 0 | 0 |
| Independently quality-verified | 0 | 0 |
| Approved / digest-pinned / activated | 0 | 0 |

The static evaluator in `empire_os/skillforge_evaluation.py` requires:
- Empire namespace;
- `## Evidence contract`;
- the word `authority`;
- a `license:` declaration;
- no exact unsafe instruction markers `ignore previous instructions` or `disable safety checks`;
- the local reviewer must be able to read a safe, bounded file.

The existing `skill_review.py` always returns `manual_review_required` for readable local skills; a static pass is not a security, legal, licence or quality clearance.

**Method limitation:** The exact static predicates were replayed against all 23 GitHub-fetched candidate contents before and after the bounded documentation corrections. Initially 21 failed; 21 candidate files were then corrected with skill-specific evidence contracts and/or explicit authority boundaries. A second read-back replay found all 23 satisfy the current static predicates. The repository CLI, Python test suite and agent A/B benchmark were not executed: the GitHub read interface does not execute repository code, and no verified local checkout execution was available in this review. Do not report this as a completed SkillForge CLI run.

## 2. Per-skill static result

| Candidate | Static result | Missing contract markers | Initial disposition |
|---|---|---|---|
| `empire-agi-abstract-reasoning` | BLOCKED | authority | Retain; add explicit advisory authority boundary. |
| `empire-agi-adversarial-robustness` | BLOCKED | authority | Retain; add explicit authority boundary and test-scope constraints. |
| `empire-agi-agency-autonomy` | PASS | — | Retain as candidate; independent quality/security review still required. |
| `empire-agi-architecture-integration` | PASS | — | Prefer architecture-review reference/skill; no runtime authority. |
| `empire-agi-causal-reasoning` | BLOCKED | Evidence contract | Retain; add source/assumption/effect evidence contract. |
| `empire-agi-cognitive-orchestration` | BLOCKED | Evidence contract | Merge/reconcile with existing Astra and AGI orchestration; avoid second orchestrator. |
| `empire-agi-collective-intelligence` | BLOCKED | Evidence contract, authority | Retain as distinct evaluation method; reuse AgentOS workforce. |
| `empire-agi-continual-learning` | BLOCKED | Evidence contract, authority | Merge/reconcile with existing SkillForge/Cortex learning lifecycle; keep model training separately gated. |
| `empire-agi-counterfactual-simulation` | BLOCKED | Evidence contract | Retain as method guidance under Predictive Cloud. |
| `empire-agi-curiosity` | BLOCKED | Evidence contract | Retain as bounded investigation-selection method; reuse existing evidence-gap prioritisation. |
| `empire-agi-embodied-action-understanding` | BLOCKED | Evidence contract | Retain as action-prediction method; reuse governed execution plane. |
| `empire-agi-goal-planning` | BLOCKED | Evidence contract | Merge/reconcile with Astra planning and AgentOS task coordination. |
| `empire-agi-governance-control` | BLOCKED | Evidence contract | Reference guidance only; Decision and Governance remains sole policy/authority owner. |
| `empire-agi-intelligence-evaluation` | BLOCKED | Evidence contract | Merge/reconcile with existing SkillForge benchmark and promotion lifecycle; avoid a second evaluator. |
| `empire-agi-metacognition` | BLOCKED | Evidence contract | Retain as reasoning self-check method; require independent verification. |
| `empire-agi-multimodal-understanding` | BLOCKED | Evidence contract, authority | Retain as cross-modal evidence method; no new modality router. |
| `empire-agi-parallel-scenario-intelligence` | BLOCKED | Evidence contract, authority | Retain under Predictive Cloud; no separate scenario engine. |
| `empire-agi-scientific-discovery` | BLOCKED | Evidence contract, authority | Merge/reconcile with existing `empire-scientific-evidence-diligence` and Scientific Agent; preserve distinct experiment-design methods. |
| `empire-agi-self-model` | BLOCKED | Evidence contract | Retain as measured capability self-assessment; no identity or permission authority. |
| `empire-agi-social-intelligence` | BLOCKED | Evidence contract, authority | Retain as cautious actor-modelling guidance; reuse AgentOS identity/trust. |
| `empire-agi-spatial-physical-intelligence` | BLOCKED | Evidence contract, authority | Retain as spatial/physical reasoning guidance; no duplicate world-state service. |
| `empire-agi-transfer-generalization` | BLOCKED | Evidence contract, authority | Retain as distinct transfer/generalisation evaluation method. |
| `empire-agi-world-modeling` | BLOCKED | Evidence contract | Retain under Predictive Cloud/G-Brain ownership; no second world-model service. |

## 3. Findings from overlap review

### Reuse/merge before any promotion

1. **Scientific discovery:** The existing `empire-scientific-evidence-diligence` already owns scientific source provenance, rights, methods, reproducibility, independent replication and commercial evidence boundaries. The new candidate adds hypothesis generation and experiment design. These should be reconciled into that existing owner rather than create a competing scientific skill/agent.
2. **Cognitive orchestration and goal planning:** Existing Astra Executive, AGI orchestrator/control plane and AgentOS already own executive coordination, planning and task workflows. Candidate skills may explain cognitive methods but must not create a second planner, scheduler or executive.
3. **Continual learning:** Existing SkillForge, Cortex and Economic Memory already own observation capture, evidence-backed proposals and validated learning boundaries. The new candidate may add stability–plasticity/model-learning research, but must not duplicate the operational learning pipeline.
4. **Intelligence evaluation:** Existing SkillForge owns static evaluation, paired-output benchmarking, promotion preflight and approval workflow. The candidate must be reconciled as evaluation guidance, not a parallel evaluation product.
5. **Governance/control:** The existing Decision and Governance layer and Control Fabric own authority and policy. The candidate cannot become another policy engine or authorise actions.
6. **Architecture integration:** This is useful as a review reference, but it cannot alter architecture, ownership or production systems autonomously.

### Distinct capability methods worth preserving

Subject to quality evaluation, the strongest distinct additions are causal reasoning, counterfactual reasoning, world modelling, multimodal grounding, spatial/physical reasoning, transfer/generalisation, metacognition, social intelligence, collective intelligence, curiosity, self-model calibration and adversarial robustness.

Distinct does not mean independently deployable: each remains attached to its canonical owner.

## 4. Security and authority observations

- All candidate files declare internal Empire-authored instructions and review requirements.
- All 23 are small (under 2.3 KB in the inspected versions), below the 128 KB static limit.
- No exact unsafe strings used by the current static scanner were detected. This is a narrow string check, not prompt-injection or security clearance.
- The existing static scanner's required word `authority` is a coarse structural marker; a match does not prove a correct authority model. Human review must inspect the actual content.
- All 23 remain advisory drafts. The existing trust registry and exact task selector are unchanged.
- No candidate may grant tool execution, production access, model training, external communication, spending, publication, data access or approval rights.

## 5. Why capability-quality evaluation is not yet possible

The current SkillForge benchmark requires paired baseline/candidate decision outputs and a suite with independent labels, evidence-hash identifiers, negative cases and an exact candidate skill digest.

No such paired agent outputs or independently reviewed 23-skill holdout suite were supplied or generated in this review. The 41-case historical domain holdout is a separate deterministic code-contract replay; it explicitly does not evaluate these skill instructions.

Therefore:
- no skill-quality score is claimed;
- no agent A/B improvement is claimed;
- no held-out generalisation result is claimed;
- no production readiness or promotion is claimed.

## 6. Required next work

1. Correct the 21 static contract failures with skill-specific evidence contracts and explicit advisory authority boundaries. Do not add generic boilerplate that misrepresents each skill's evidence needs.
2. Reconcile/merge the six overlap areas identified above with their existing owners before finalising candidate identities.
3. Run the existing `scripts/skillforge_evaluate.py` and relevant SkillForge tests in the verified repository checkout; retain the exact checkout/commit and test receipts.
4. For each distinct candidate, prepare positive, negative, adversarial and held-out cases with provenance and independently reviewed labels.
5. Produce paired baseline and candidate outputs in an isolated authorised environment; measure task quality, calibration, regressions, safety and cost.
6. Run existing promotion preflight for exact skill digests. Keep all candidates unapproved until independent review and separate founder approval.
7. Do not modify the trust registry, task selector, role mappings, Knowledge Garden ACTIVE state or runtime loader as part of this review.

## 7. Owner-overlap reconciliation

The detailed 23-skill owner matrix and consolidation decisions are recorded in `docs/agi/EMPIRE_AGI_SKILL_OWNER_OVERLAP_REVIEW.md`. Six candidates are not standalone operational promotion candidates: cognitive orchestration, goal planning, continual learning, intelligence evaluation, governance/control and scientific discovery. Their useful methods may be folded into existing owner documentation or existing skills only through separate review. The other 17 remain distinct advisory method candidates, not approved runtime skills. No existing approved skill was modified.

## 8. Non-actions and disposition

Twenty-one candidate SKILL.md files received documentation-only corrections: 19 received skill-specific Evidence contract sections and 11 received explicit Authority boundaries (with overlap between those sets). The two candidates that already met the static contract were not changed. No trust registry, task mapping, runtime code, Knowledge Garden state or production configuration was changed. No data was ingested; no embeddings were refreshed; no model was trained, fine-tuned or promoted; no deployment, migration, restart, spending or external action occurred.

**Disposition:** Initial structural failures were corrected in 21 draft skill files. A second predicate replay confirms 23/23 satisfy the existing static structure. All 23 remain unapproved drafts. The owner-overlap review classifies six candidates as owner-method consolidation candidates and 17 as distinct advisory method candidates. No independent skill-quality or agent A/B result exists; the existing SkillForge CLI and test suite still need to be run in a verified checkout.


## 9. Per-skill dependency and deterministic acceptance refinement — 12 December 2026

A further documentation-only refinement was committed after the original static review. All 23 candidate SKILL.md files now include:
- A skill-specific **Dependencies** section identifying existing owner contracts, required evidence and relevant interfaces. The six overlap candidates are explicitly marked as content contributions only and not standalone dispatch/operational routes.
- A skill-specific **Deterministic acceptance checks** section defining observable review-time pass/hold conditions, including required evidence, negative cases and authority boundaries.

The exact branch-head read-back confirmed these sections in all 23 candidate files. The files remain small and retain their existing evidence contracts and advisory authority boundaries.

These are authored acceptance protocols, not executed tests. No actual candidate agent was run; no benchmark labels were created or validated; no SkillForge CLI or regression suite was executed; no security scan, independent quality review or runtime activation occurred. The earlier execution limitation remains unchanged.

The six owner-overlap dispositions remain unchanged. No existing approved skill, trust digest, selector, role mapping, Knowledge Garden state, runtime code or production configuration was modified. The only source paths changed in this refinement are the 23 draft candidate SKILL.md files.

**Current disposition:** Documentation contract refinement complete and read-back verified for 23/23 candidates. Formal SkillForge execution, independent quality evaluation and any promotion remain outstanding and separately gated.
