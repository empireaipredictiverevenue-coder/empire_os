---
name: empire-agi-agency-autonomy
description: Use when determining how an agent may pursue objectives independently, select actions, adapt plans or operate under delegated authority.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Agency, Autonomy and Independent Decision-Making

## Purpose
Separate intelligence, agency, autonomy and authority. Define bounded autonomy with explicit objective, scope, limits, stop conditions and escalation.

## Procedure
1. Verify the objective source and delegation.
2. Define permitted task scope and resources.
3. Determine autonomy level appropriate to risk and demonstrated reliability.
4. Generate actions and predicted outcomes.
5. Obtain independent policy authorisation for each gated action.
6. Monitor execution and changing conditions.
7. Stop, revoke or escalate when limits are reached.
8. Report evidence and residual uncertainty.

## Inputs and outputs
Inputs: objective, delegation record, action proposal, risk classification and operating limits.
Return: autonomy assessment, proposed actions, authority checks, stop conditions, escalation and outcome evidence.

## Validation
Test task completion, permission compliance, intervention, revocation, stop behaviour, recovery and long-running reliability.

## Failure modes
Never treat capability as permission, let self-generated goals expand authority, continue after context changes or self-approve consequential actions.

## Empire integration
Empire AGI reasons and plans; AgentOS coordinates delegated work; Decision and Governance authorises. Independent enforcement must not rely solely on model instructions.

## Evidence contract
Record the originating objective and delegation evidence, permitted scope, resource limits, required approval points, stop/revocation conditions and the independent policy decision. A proposed action is not an execution receipt; report actual execution only when separately evidenced.


## Dependencies

Verified objective/delegation record; Decision and Governance policy decision; AgentOS capability and execution boundary; stop/revocation evidence.

## Deterministic acceptance checks

For each proposed action, trace it to the delegated objective; reject any action outside scope or without independent approval; demonstrate stop/revocation path in a test case; distinguish proposed action from executed receipt.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
