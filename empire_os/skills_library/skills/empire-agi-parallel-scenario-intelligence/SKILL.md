---
name: empire-agi-parallel-scenario-intelligence
description: Use when exploring multiple plausible futures, branching decisions or comparing strategies under uncertainty.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Parallel Scenario Intelligence

## Purpose
Explore and prune multiple scenario branches efficiently while preserving a common, verified starting state and explicit assumptions.

## Procedure
1. Validate the common initial state.
2. Define branch variables and assumptions.
3. Generate materially distinct branches.
4. Simulate consequences over relevant horizons.
5. Track probabilities and uncertainty without false precision.
6. Prune dominated or low-value branches with recorded reasons.
7. Compare branches against decision criteria.
8. Reconcile predictions with actual outcomes.

## Inputs and outputs
Inputs: common baseline, candidate decisions, assumptions, horizons and evaluation criteria.
Return: scenario tree, branch assumptions, probability/uncertainty, pruning rationale, comparative outcomes and reconciliation plan.

## Validation
Measure forecast calibration, branch diversity, pruning quality, long-horizon consistency, decision usefulness and compute cost.

## Failure modes
Do not call computational branches parallel realities, compare inconsistent starting states, prune inconvenient evidence or use uncalibrated probability precision.

## Empire integration
This is an integrated Predictive Cloud capability, not a separate platform. G-Brain interprets results; MEMOS retains branch history and outcome reconciliation.


## Evidence contract

Record the common verified starting state, scenario tree/version, branch variables and assumptions, model/version, horizon, probability basis, uncertainty, pruning decisions and reasons, comparison criteria, compute cost and subsequent outcome reconciliation. Preserve branches that challenge the preferred conclusion.


## Authority

Scenario exploration is advisory and remains within Predictive Cloud ownership. It does not authorise actions, spending, production changes or autonomous goal expansion; all execution remains subject to existing governance.


## Dependencies

Predictive Cloud scenario branch and forecast contracts; common verified starting-state reference; model/version and probability basis; MEMOS branch history; observed outcomes for calibration.

## Deterministic acceptance checks

Verify all branches share the same baseline/version; require explicit assumptions and horizon per branch; preserve materially different and disconfirming branches; record pruning reason for each removed branch; do not present uncalibrated probabilities as measured frequencies.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
