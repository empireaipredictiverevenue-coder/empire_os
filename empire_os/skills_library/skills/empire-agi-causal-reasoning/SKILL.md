---
name: empire-agi-causal-reasoning
description: Use when investigating why something happened, estimating intervention effects, identifying confounders or comparing counterfactual outcomes.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Causal Intelligence

## Purpose
Distinguish association, intervention and counterfactual claims. Build explicit causal hypotheses and test whether evidence supports them.

## Procedure
1. Define cause, outcome, population and time window.
2. Draw a causal graph or state assumptions explicitly.
3. Identify confounders, mediators, selection effects and reverse causality.
4. Separate observed associations from intervention estimates.
5. Select an appropriate identification strategy.
6. Run sensitivity and falsification checks.
7. Report what is and is not identified.

## Inputs and outputs
Inputs: research question, data provenance, time context and candidate causal variables.
Return: causal hypothesis/graph, assumptions, identification status, alternative explanations, effect estimate if identified, uncertainty and evidence gaps.

## Validation
Check identification assumptions, data quality, sensitivity, alternative explanations and uncertainty. Label non-identified effects UNKNOWN.

## Failure modes
Never claim causation from correlation, ignore selection bias, condition carelessly on colliders or present counterfactual estimates as observed facts.

## Empire integration
G-Brain owns integrated causal reasoning; Predictive Cloud models outcomes; OLATH DB supplies structured evidence; MEMOS records assumptions and provenance.

## Authority
Advisory only. No external action, data mutation or operational authority is granted.


## Evidence contract

Record the question, target population, cause and outcome definitions, time window, source provenance, causal graph and assumptions, confounders/selection risks, identification strategy, sensitivity checks, estimate and uncertainty where identified, alternative explanations, and explicit UNKNOWN/HOLD reasons. Distinguish observed association, intervention estimate and counterfactual claim.


## Dependencies

Source-linked dataset and variable definitions; causal graph/assumptions; identification strategy; sensitivity/falsification method; independent statistical review where consequential.

## Deterministic acceptance checks

Define population, treatment/cause, outcome and time window; list identification assumptions; if assumptions or required data are missing, return UNKNOWN/HOLD rather than an effect; separate association from intervention estimate; report sensitivity checks.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
