---
name: empire-agi-transfer-generalization
description: Use when applying knowledge or strategies from one task or domain to another, or testing performance on unfamiliar cases.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Transfer Learning and Generalisation

## Purpose
Transfer useful structure while detecting negative transfer and unsupported assumptions.

## Procedure
1. Describe source and target tasks/domains.
2. Identify shared structure and material differences.
3. State which knowledge is transferable and why.
4. Check distribution, objective, causal and terminology shifts.
5. Apply transfer conservatively.
6. Compare against a target-only baseline.
7. Test unfamiliar and adversarial examples.
8. Retain only supported transfer rules.

## Inputs and outputs
Inputs: source/target task definitions, source evidence, target evidence and baseline.
Return: transfer hypothesis, mapped similarities/differences, risk of negative transfer, test results and limitations.

## Validation
Compare target performance with baseline; measure positive/negative transfer, out-of-domain robustness, calibration and subgroup performance.

## Failure modes
Do not assume surface similarity implies structural equivalence, import source-domain bias or evaluate only familiar examples.

## Empire integration
G-Brain maps concepts and relationships; OLATH DB retains domain datasets; MEMOS records transfer provenance; EIF executes candidate models.


## Evidence contract

Record source and target task definitions, data provenance, shared structure, material domain/objective/causal differences, transfer hypothesis, target-only baseline, held-out and adversarial results, positive/negative transfer, subgroup effects, uncertainty and limitations.


## Authority

Transfer guidance only. It does not authorise moving restricted data across tenants/domains, changing model weights, fine-tuning, promoting a model or changing production behaviour. Rights, privacy, owner and approval controls remain mandatory.


## Dependencies

Source and target task/domain definitions; rights-cleared datasets; target-only baseline; held-out/adversarial cases; EIF model/version receipts; OLATH DB lineage.

## Deterministic acceptance checks

State shared structure and material domain differences before transfer; compare with target-only baseline on identical held-out cases; report positive and negative transfer separately; reject unsupported transfer claims; enforce tenant and rights boundaries.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
