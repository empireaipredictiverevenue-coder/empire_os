---
name: empire-agi-counterfactual-simulation
description: Use when comparing alternative futures, testing what-if questions or mentally simulating consequences before a decision.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Imagination and Counterfactual Reasoning

## Purpose
Generate explicit alternative scenarios from a shared starting state and distinguish simulations from observed reality.

## Procedure
1. Establish the verified starting state.
2. Define the intervention or changed assumption.
3. Keep unrelated assumptions consistent.
4. Simulate plausible trajectories.
5. Estimate uncertainty and sensitivity.
6. Compare outcomes and identify causal dependencies.
7. Label all outputs as simulated or counterfactual.
8. Reconcile later with observed outcomes.

## Inputs and outputs
Inputs: verified baseline, intervention, model/version, horizon and constraints.
Return: baseline, counterfactual assumptions, simulated trajectories, uncertainty, comparison and limitations.

## Validation
Test calibration, sensitivity, temporal consistency, counterfactual validity and decision usefulness. Preserve scenario assumptions and model versions.

## Failure modes
Do not change multiple assumptions without disclosure, treat a simulation as fact or present one imagined future as certain.

## Empire integration
Predictive Cloud owns scenario simulation; G-Brain reasons over alternatives; MEMOS preserves scenario provenance. No real-world action follows without separate authority.


## Evidence contract

Record the verified starting state, observation time, intervention, unchanged assumptions, branch-specific changes, model/version, horizon, simulated trajectories, uncertainty, sensitivity, comparison criteria and later outcome reconciliation. Mark every result as simulation/counterfactual, never observed fact.


## Authority

Simulation guidance only. It does not authorise external actions, spending, production changes or real-world experiments. Predictive Cloud remains the scenario owner; execution requires separate governance approval.


## Dependencies

Predictive Cloud scenario/simulation interface; verified common starting state; model/version and horizon metadata; later observed outcomes for reconciliation.

## Deterministic acceptance checks

Require an identical baseline state for each compared branch; record only the declared intervention as changed; label all generated trajectories SIMULATION/COUNTERFACTUAL; report uncertainty and sensitivity; reconcile only against subsequent observations.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
