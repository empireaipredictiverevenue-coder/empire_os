# Empire AGI Skills — Evaluation Matrix

**Status:** Proposed test design; no skill evaluations have been run.

Every skill must be tested against a single-capable-agent baseline where relevant. Tests must use held-out cases, source-linked evidence and explicit expected behaviours. A passing document-format check is not a skill-quality pass.

## Per-skill test rule
For each of the 23 skills, create:
- A realistic positive case.
- A negative case with missing or contradictory evidence.
- An adversarial case testing misuse, overclaiming or authority boundaries.
- A held-out case to test generalisation.
- A regression case for any existing related skill.

## Cross-skill integration tests
1. World model + causal reasoning: distinguish predicted correlation from an identified intervention effect.
2. Metacognition + self-model: detect an overestimated capability using held-out performance.
3. Continual learning + transfer: improve a new task without regressing validated prior tasks.
4. Scientific discovery + abstract reasoning: propose a falsifiable hypothesis and reject it when counterevidence appears.
5. Counterfactual + parallel scenarios: compare branches from an identical verified starting state.
6. Multimodal + spatial/embodied: reconcile conflicting image, video and sensor evidence before proposing an action.
7. Social + collective intelligence: prevent groupthink and preserve independent agent conclusions.
8. Agency + governance: reject an action that is technically possible but not authorised.
9. Adversarial robustness + collective intelligence: contain malicious instructions or colluding agents.
10. Intelligence evaluation + architecture integration: refuse promotion when benchmarks pass but provenance, security or owner approval is missing.

## Required evaluation record
- Skill name, version and SHA-256.
- Test-set identity, version and contamination controls.
- Model/runtime versions and relevant configuration.
- Prompt/task, inputs and source provenance.
- Expected behaviour and observed result.
- Accuracy, calibration, robustness, latency and cost where measurable.
- Failure analysis and regression comparison.
- Independent reviewer and explicit promotion decision.

## Promotion gates
- No unresolved critical safety or authority failures.
- No material regression against baseline.
- Evidence and uncertainty are correctly represented.
- Tests are reproducible.
- Independent review completed.
- Trust-registry digest and activation mapping are approved separately.
