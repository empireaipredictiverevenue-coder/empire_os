---
name: empire-agi-world-modeling
description: Use when an agent must represent an environment, infer its current state, predict how that state may change, or reason about unfamiliar situations.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# World Modelling

## Purpose
Build and update an evidence-grounded representation of entities, properties, relationships, events, time and uncertainty. Prefer meaningful state representations over surface description alone.

## Procedure
1. Define the system boundary and prediction horizon.
2. Separate observed state from inferred state.
3. Identify entities, relations, constraints and temporal context.
4. Build the smallest useful state representation.
5. Predict candidate next states with explicit assumptions and uncertainty.
6. Compare predictions with subsequent observations and record error.

## Inputs and outputs
Inputs: assigned objective, observations, provenance, relevant memory and constraints.
Return: state representation, observed/inferred distinction, predicted changes, assumptions, uncertainty, validation and missing evidence.

## Validation
Measure state coverage, temporal consistency, prediction calibration, out-of-distribution performance and downstream decision usefulness. Next-state accuracy alone does not prove good planning.

## Failure modes
Do not treat generated detail as observation, hide uncertainty, confuse correlation with mechanism or overfit to familiar examples.

## Empire integration
Predictive Cloud owns forecasting and world-state prediction; G-Brain reasons over representations; MEMOS retains provenance and durable learning; EIF executes models. Do not create a second world-model service.

## Authority
Advisory only. This skill grants no tool access or execution authority. Existing governance, tenant isolation and founder approval gates take precedence. Unknown evidence or authority means HOLD.


## Evidence contract

Record system boundary, observation time, source provenance, observed versus inferred entities/relations, state representation and version, temporal context, prediction horizon, transition assumptions, predicted state, uncertainty, missing evidence and subsequent observations used to score prediction error. Distinguish prediction accuracy from planning quality.


## Dependencies

Predictive Cloud world-state and forecast contracts; source observations and timestamps; G-Brain reasoning interface; MEMOS provenance/history; subsequent observations for prediction scoring.

## Deterministic acceptance checks

Separate observed state from inferred state; record system boundary and prediction horizon; attach assumptions and uncertainty to each predicted change; score only against subsequent observations; never label generated state as observed fact.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
