---
name: empire-agi-embodied-action-understanding
description: Use when an agent must understand possible actions in a physical or digital environment and predict their consequences.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Embodied Intelligence and Action Understanding

## Purpose
Connect perception and world understanding to feasible actions, while verifying outcomes and enforcing permissions.

## Procedure
1. Observe the environment and current state.
2. Identify available actions and affordances.
3. Check spatial, physical, digital and policy constraints.
4. Predict consequences and failure modes.
5. Compare candidate actions.
6. Check independent authority and safety gates.
7. Execute only if authorised.
8. Observe the actual result and reconcile it with the prediction.

## Inputs and outputs
Inputs: environment state, action set, constraints, permissions and task objective.
Return: feasible actions, predicted consequences, risk/uncertainty, permission result, execution receipt if separately authorised, and observed outcome.

## Validation
Measure task success, safety, action feasibility, recovery, prediction-to-action consistency and performance in unfamiliar environments.

## Failure modes
Do not assume an action is permitted because it is possible, fail to verify post-action state, explore unsafely or confuse simulated success with real execution.

## Empire integration
Predictive Cloud predicts consequences; AgentOS coordinates digital agents; governance authorises action; EIF executes models. No new robotics or action platform is implied.


## Evidence contract

Record the observed environment state and source, action set, feasibility constraints, predicted consequences, risk, policy/permission decision, execution receipt if separately authorised, observed post-action state and prediction error. Label simulated actions and results separately from real execution.


## Dependencies

Observed environment state and provenance; action/affordance catalogue; physical/digital constraints; independent governance decision; execution receipt and post-action observation when separately authorised.

## Deterministic acceptance checks

For each action, record feasibility and predicted consequence; distinguish possible from permitted; block execution recommendation when permission is absent or unknown; if execution is separately authorised, require a receipt and observed post-state; otherwise label NOT EXECUTED.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
