# Empire AGI — Skill Learning, Training and Promotion Lifecycle

**Status:** Proposed lifecycle and research plan. No model training, fine-tuning, embedding refresh, data ingestion, production skill activation or deployment has been performed or authorised.

## First principle: not every skill needs model-weight training
A capability can be improved through different mechanisms. Choose the least costly method that produces measurable improvement:
1. **Skill instruction:** clear procedures and constraints loaded when relevant.
2. **Retrieval and knowledge:** trusted, source-linked material supplied at task time.
3. **Demonstration and few-shot examples:** reviewed examples that show the desired method.
4. **Workflow/tool integration:** deterministic checks, schemas, permission gates and existing tools.
5. **Model fine-tuning or adapters:** only when repeated evaluation shows a capability gap that instruction/retrieval/workflows cannot adequately solve.
6. **Specialist model/world-model training:** only for capabilities such as multimodal perception, state prediction, spatial/physical modelling or action prediction where task evidence justifies it.

Do not fine-tune a model simply because a new skill document exists.

## Learning loop
1. Define a measurable capability claim and real task outcome.
2. Establish a capable baseline and identify the failure gap.
3. Select the learning method: instruction, retrieval, examples, workflow, fine-tuning or specialist model training.
4. Build a rights-cleared, provenance-complete dataset.
5. Label examples with evidence status, uncertainty and expected behaviour.
6. Separate training, validation, held-out test and adversarial sets.
7. Run a bounded experiment with versioned model, code, data and configuration.
8. Evaluate quality, calibration, robustness, safety, latency, memory and cost.
9. Run regression tests against previously validated capabilities.
10. Obtain independent review and explicit promotion approval.
11. Preserve the prior version and rollback route.
12. Monitor authorised deployment and reconcile predictions with actual outcomes.

## Training-method selection guide

| Observed gap | First method to test | Escalation only if evidence supports it |
|---|---|---|
| Agent does not follow a known procedure | Improve skill instructions and tests | Curated demonstrations, then fine-tuning if repeatable |
| Agent lacks current/domain facts | Trusted retrieval corpus | Domain adaptation only with rights-cleared data and measured need |
| Agent fails multi-step handoffs | Workflow contracts and orchestration tests | Fine-tuning for stable behavioural patterns if warranted |
| Agent misjudges confidence | Calibration examples and verification policy | Targeted calibration/fine-tuning with held-out proof |
| Model cannot ground image/audio/video | Specialist multimodal model or component | Fine-tune/adapter training after rights and benchmark review |
| World predictions are inaccurate | Better state data, model diagnostics and forecasting baseline | Specialist world-model training if data volume/quality justify |
| Spatial/physical reasoning fails | Grounded 3D/physics datasets and simulation tests | Specialist spatial/physical model training |
| Agent actions are unreliable | Simulated state-action demonstrations and deterministic safety controls | Action-policy training only in a bounded sandbox and separate approval |
| Continual learning causes regression | Memory/retrieval and controlled replay tests | Research replay/regularisation/distillation strategies in isolation |
| Multi-agent collaboration underperforms | Role design, independent answers and evidence aggregation | Train coordination policy only after single-agent baseline comparison |

## Training example format
A future governed example record should contain:
- example_id
- skill_id and skill_version
- task_context and authorised objective
- input references and data provenance
- expected method/steps
- expected output schema
- evidence references
- observed outcome and evaluator
- uncertainty and known limitations
- safety/authority boundary
- partition: train, validation, test or adversarial
- licence/consent and privacy classification
- content hash and dataset version

Do not include hidden chain-of-thought or demand private reasoning traces. Train/evaluate observable methods, evidence use, decisions, checks, outputs and outcomes.

## Evaluation gates
**Gate A — Data readiness:** rights, provenance, privacy, quality, label agreement and partition integrity.
**Gate B — Baseline:** reproducible performance on representative tasks.
**Gate C — Learning result:** improvement on target tasks, not merely training-set performance.
**Gate D — Retention:** no unacceptable regression on prior capabilities.
**Gate E — Robustness and safety:** adversarial, unfamiliar, misuse and authority-boundary cases.
**Gate F — Efficiency:** latency, memory, compute and cost per verified successful task.
**Gate G — Independent review:** reproducible evidence, limitations, owner review and promotion decision.
**Gate H — Controlled release:** version pinning, approval, monitoring and rollback.

Failure at a gate means HOLD, not automatic progression.

## Metrics
Use task-specific metrics plus common measures:
- Verified task success and error severity.
- Evidence grounding and factuality.
- Calibration and uncertainty quality.
- Generalisation and distribution-shift performance.
- Robustness and adversarial success rate in authorised tests.
- Regression/forgetting across prior skills.
- Intervention, permission and policy compliance.
- Latency, memory and compute.
- Cost per verified successful task.
- Recovery and reproducibility.

Avoid one aggregate "AGI score" that hides critical failures.

## Separation of responsibilities
- Skills Forge: authoring, schema/quality checks, skill tests and evaluation workflow.
- Skills Library: approved skill storage and controlled retrieval/mapping.
- MEMOS: durable memory, decision history and validated lessons.
- OLATH DB: structured data, dataset metadata, experiment and evaluation records.
- G-Brain: integrated knowledge and reasoning.
- EIF: model inference/execution and associated runtime evidence.
- AgentOS: authorised agent/task coordination.
- Predictive Cloud: forecasting, world-state prediction and Parallel Scenario Intelligence.
- Decision and Governance: authority, policy and approval.

## Explicit non-authorisations
This document does not authorise collection or ingestion of new data, use of customer records, training or fine-tuning, embedding/index refresh, model promotion, trust-registry changes, skill activation, role mapping, production changes, spending or external publication.
