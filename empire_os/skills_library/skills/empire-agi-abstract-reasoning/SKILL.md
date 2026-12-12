---
name: empire-agi-abstract-reasoning
description: Use when several examples may share an underlying structure, when forming concepts, or when reasoning beyond surface features.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Abstract Reasoning and Concept Formation

## Purpose
Derive abstractions from evidence, generate testable implications and revise concepts when counterexamples appear.

## Procedure
1. Collect representative examples and counterexamples.
2. Identify invariant relationships rather than superficial similarities.
3. Propose a concise concept or rule.
4. Derive predictions that distinguish it from alternatives.
5. Test on withheld and unfamiliar cases.
6. Refine, split or reject the concept.
7. Record scope, assumptions and limitations.

## Inputs and outputs
Inputs: examples, domain context, source provenance and competing explanations.
Return: proposed concept, invariant structure, predicted implications, counterexamples, tests and evidence status.

## Validation
Evaluate compositional generalisation, counterexample handling, explanatory compression, prediction quality and reproducibility.

## Failure modes
Do not name a pattern without explaining it, select only confirming examples, mistake rediscovery for novelty or overstate scientific significance.

## Empire integration
G-Brain supports concept integration; OLATH DB stores evidence and experiment records; Predictive Cloud tests implications; MEMOS records validated concepts.

## Evidence contract
Evidence must retain the source examples and counterexamples, their provenance, the proposed invariant, predictions derived from it, held-out test results and known scope limits. Distinguish observed examples from generated examples and mark any untested abstraction as a hypothesis.


## Authority

Advisory reasoning only. A proposed concept or abstraction is not verified knowledge, a scientific discovery or authority to act. Preserve counterexamples and require independent validation before durable knowledge promotion or external use.


## Dependencies

G-Brain reasoning interface; provenance-bearing examples and counterexamples; a held-out set kept outside concept formation.

## Deterministic acceptance checks

Confirm every proposed invariant cites at least two source examples; include one counterexample or explicitly record none found; derive a prediction before revealing held-out cases; record pass/fail and scope limits for each held-out case.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
