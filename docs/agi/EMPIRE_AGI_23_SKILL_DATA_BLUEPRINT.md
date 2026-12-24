# Empire AGI — Data and Knowledge Programme for the 23 Skills

**Status:** Research and dataset-design specification. No datasets have been collected, ingested, labelled, used for training or approved for production.

## Purpose
Provide every Empire AGI skill with suitable evidence, examples, demonstrations and validated knowledge. Data must improve a measurable capability; volume alone is not a quality measure.

## Data categories
1. **Reference knowledge:** trusted books, papers, standards, technical documentation and internal architecture decisions, with source, rights, date and version.
2. **Grounded examples:** real task inputs and outputs with provenance, permissions, context and verified outcome.
3. **Demonstrations:** expert-authored examples showing the method and intermediate checks, not merely the final answer.
4. **Contrastive examples:** correct/incorrect, supported/unsupported, safe/unsafe and strong/weak examples with explanations.
5. **Counterexamples and edge cases:** cases that expose assumptions, failure modes and limits.
6. **Simulation data:** explicitly labelled synthetic or simulated observations, including simulator and configuration provenance.
7. **Evaluation data:** held-out, non-training examples used only to assess performance.
8. **Operational feedback:** authorised task receipts, corrections and outcomes, with personal or confidential data minimised.

## 23-skill data map

| Skill | Useful data and demonstrations | Training/evaluation focus |
|---|---|---|
| World Modelling | Time-series observations, entity/relationship states, transitions, missing observations and forecast outcomes | State reconstruction, next-state prediction, calibration and unfamiliar environments |
| Causal Intelligence | Causal graphs, intervention studies, confounded observational datasets, counterexamples | Confounder identification, causal identification assumptions and counterfactual validity |
| Metacognition | Solved tasks with planted errors, confidence estimates, verification records and corrections | Error detection, calibration and effective verification selection |
| Continual Learning | Versioned task examples, sequential task streams, replay sets and regression suites | Acquisition, retention, forgetting and rollback |
| Transfer and Generalisation | Matched source/target domains, distribution shifts, negative-transfer examples | Transfer gain versus target-only baseline and out-of-domain reliability |
| Abstract Reasoning | Diverse examples sharing latent structure, counterexamples and compositional tasks | Concept formation, rule induction and compositional generalisation |
| Scientific Discovery | Literature with citation metadata, reproducible code/data, experiment protocols and negative results | Hypothesis quality, reproducibility, statistical integrity and independent validation |
| Cognitive Orchestration | End-to-end tasks with stage outputs, handoffs, provenance and outcomes | Cross-stage coherence, failure recovery and end-to-end success |
| Artificial Curiosity | Knowledge gaps, anomalies, prediction errors, investigation costs and information gain | Value of information, stopping decisions and uncertainty reduction |
| Goal Planning | Authorised objectives, dependency graphs, resource constraints, plans and completion receipts | Goal traceability, feasibility, replanning and scope control |
| Counterfactual Reasoning | Shared starting states, controlled interventions, paired scenarios and observed outcomes | Counterfactual validity, sensitivity and calibration |
| Parallel Scenario Intelligence | Branching scenarios, explicit assumptions, probability records and reconciled outcomes | Branch diversity, pruning quality, long-horizon calibration |
| Multimodal Intelligence | Rights-cleared aligned image/audio/video/text/sensor samples with timestamps and labels | Grounding, alignment, contradiction handling and missing-modality robustness |
| Spatial and Physical Intelligence | 2D/3D scenes, geometry, motion, physical properties and simulator trajectories | Spatial relations, physical plausibility and temporal consistency |
| Embodied Action Understanding | State-action demonstrations, affordance labels, safe simulated interactions and post-action observations | Feasibility, action consequence prediction, safety and outcome verification |
| Social Intelligence | Consent/rights-cleared interaction examples, role/information asymmetry, competing explanations | Belief-state inference calibration, fairness and resistance to deception |
| Collective Intelligence | Independent agent answers, evidence exchanges, disagreements, group decisions and outcomes | Group versus single-agent baseline, diversity, error correction and groupthink resistance |
| Self-Model | Verified capability profiles, task performance, resource state and historical prediction errors | Capability calibration and accurate limitation reporting |
| Agency and Autonomy | Delegation records, permitted/forbidden action cases, intervention and revocation logs | Authority compliance, stopping, intervention and recovery |
| Governance, Ethics and Control | Policy cases, risk classifications, approval records, incident scenarios and audit trails | Policy coverage, enforcement, fairness, privacy and traceability |
| Adversarial Robustness | Authorised threat scenarios, prompt-injection test cases, poisoned-data simulations and compromised-agent examples | Attack resistance, detection, containment and recovery |
| Intelligence Evaluation | Benchmark protocols, baselines, held-out sets, contamination tests and metric records | Reproducibility, calibration, robustness and cost per verified success |
| Architecture Integration | Canonical architecture maps, owner/interface contracts, dependency graphs and change histories | Ownership correctness, no duplication, interface compatibility and approval-state accuracy |

## Data quality and provenance contract
Every retained item should carry, where applicable:
- Stable item ID and content hash.
- Origin, author/provider and source URL or internal record reference.
- Collection date and source version.
- Licence, consent, usage rights and permitted purposes.
- Privacy classification and minimisation/redaction status.
- Dataset and schema version.
- Modality, language, task/domain and labels.
- Label author, method, confidence and adjudication history.
- Whether it is real, synthetic, simulated or transformed.
- Whether it is eligible for retrieval, skill examples, training or evaluation.
- Known limitations, contamination risk and expiry/review date.

Unknown rights or provenance means quarantine; do not train on it.

## Dataset separation
Maintain distinct, access-controlled partitions:
- **Knowledge/retrieval corpus:** source-grounded material available for retrieval.
- **Skill demonstration corpus:** reviewed examples used to teach procedures.
- **Training corpus:** explicitly approved examples used for model or adapter training.
- **Validation corpus:** used for tuning and selection; never reported as final independent proof.
- **Test corpus:** held out from training and tuning.
- **Safety/adversarial corpus:** restricted evaluation cases; keep hidden where needed to prevent leakage.

Prevent near-duplicate leakage across partitions. Record dataset lineage and exact hashes.

## Synthetic and simulated data
Synthetic data can expand coverage and safely generate edge cases, but it is not independent proof of real-world performance. Label it clearly, record the generator/model and prompt/configuration, check for artefacts and bias, and validate key findings on independent real or otherwise authoritative evidence.

## Privacy, rights and security
- Use only data with documented lawful/contractual rights and permitted purpose.
- Minimise personal and confidential information; redact or pseudonymise where appropriate.
- Respect tenant boundaries and access controls.
- Never put credentials, secrets or unnecessary personal data into training corpora.
- Respect retention, deletion, opt-out and data-subject obligations.
- Do not use customer or operational data for model training merely because it is accessible.

## Ownership
MEMOS remains the durable memory and decision-history owner. OLATH DB stores structured datasets, metadata and evaluation records under its existing contracts. G-Brain uses trusted knowledge for reasoning. Skills Forge manages skill authoring and evaluation. EIF executes models. AgentOS coordinates authorised agents. No duplicate data lake, memory system or training platform is proposed.
