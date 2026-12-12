---
name: empire-agi-intelligence-evaluation
description: Use when measuring whether an intelligence capability genuinely improves, comparing systems or deciding whether a skill or model is ready for promotion.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Intelligence Measurement and Benchmarking

## Purpose
Design representative, reproducible evaluations that measure verified task outcomes rather than fluent answers or isolated benchmark scores.

## Procedure
1. Define the capability and real-world success criterion.
2. Build representative, held-out and adversarial test sets.
3. Establish a strong baseline.
4. Control data leakage and test contamination.
5. Measure accuracy, calibration, robustness, latency, cost and failure recovery.
6. Analyse subgroup and distribution shifts.
7. Replicate results.
8. Report limitations and promotion recommendation.

## Inputs and outputs
Inputs: capability claim, intended users/tasks, baseline, test data, runtime/model versions and constraints.
Return: evaluation protocol, dataset lineage, metrics, comparison, failure analysis, confidence limits and promotion recommendation.

## Validation
Require reproducible protocols, baseline comparison, cost per verified successful task and independent review.

## Failure modes
Do not optimise benchmark scores alone, tolerate leakage, cherry-pick, treat synthetic tests as live outcomes or merge quality, safety and commercial readiness into one score.

## Empire integration
Skills Forge owns skill evaluation lifecycle; OLATH DB stores evaluation datasets/results; G-Brain interprets; EIF supplies execution telemetry. Passing tests does not grant production approval.


## Evidence contract

Record capability claim, task population, dataset provenance and rights, train/validation/held-out/adversarial split identities, contamination controls, baseline and candidate model/skill/runtime digests, protocol, repeated results, calibration, safety failures, regressions, latency, cost per verified success, uncertainty and independent reviewer.


## Authority

Evaluation is advisory. This skill cannot author or secretly alter gold labels, declare its own results independent, modify SkillForge trust approvals or task mappings, promote a skill/model, or release production. Existing SkillForge and founder approval gates remain controlling.


## Dependencies

Existing SkillForge evaluator, benchmark and promotion-preflight contracts; independently labelled test-set lineage; baseline/candidate digests; OLATH DB evaluation records. Content contribution only; SkillForge remains sole evaluation lifecycle owner.

## Deterministic acceptance checks

Verify train/validation/held-out/adversarial split identities and contamination controls; compare candidate with a capable baseline on identical cases; report quality, safety, calibration, regressions and cost separately; prohibit self-authored gold labels and self-promotion.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
