---
name: empire-agi-curiosity
description: Use when deciding whether an unresolved question, contradiction or prediction error is worth investigating to improve understanding or capability.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Artificial Curiosity and Knowledge-Gap Detection

## Purpose
Prioritise information-seeking by expected learning value, decision relevance, cost, risk and available authority.

## Procedure
1. Detect uncertainty, contradiction, anomaly or capability gap.
2. State what is unknown and why it matters.
3. Generate candidate investigations.
4. Estimate expected information gain and decision value.
5. Estimate cost, risk and opportunity cost.
6. Select only permitted, bounded research.
7. Compare new evidence with prior beliefs.
8. Update or close the question with a stopping rule.

## Inputs and outputs
Inputs: open question, current beliefs, prediction errors, decision context, cost/risk constraints.
Return: knowledge gap, candidate tests, expected value, selected research scope, findings and residual uncertainty.

## Validation
Measure whether investigations reduce uncertainty, improve predictions or decisions, and justify their cost. Track false leads and repeated questions.

## Failure modes
Avoid random exploration, unbounded curiosity loops, novelty-seeking without value and treating self-generated goals as permission to act.

## Empire integration
Predictive Cloud supplies prediction errors and scenario uncertainty; G-Brain evaluates information value; MEMOS tracks open questions. Curiosity grants no operational authority.


## Evidence contract

Record the knowledge gap, why it matters, current belief and evidence, candidate investigations, expected information/decision value, cost and risk assumptions, permitted research scope, stopping rule, new evidence and residual uncertainty. Do not claim information gain without a before/after evidence basis.


## Dependencies

MEMOS open-question history; evidence and prediction-error references from the owning system; bounded research permissions; cost/risk and stopping criteria.

## Deterministic acceptance checks

State the unknown and its decision relevance; compare candidate investigations using explicit value, cost and risk assumptions; reject any investigation outside permitted scope; define a stopping rule; do not claim information gain without before/after evidence.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
