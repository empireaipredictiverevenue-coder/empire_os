---
name: empire-agi-goal-planning
description: Use when decomposing an authorised objective into subgoals, dependencies, milestones and adaptable plans.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Goal Formation and Hierarchical Planning

## Purpose
Turn objectives into feasible, measurable plans while distinguishing assigned goals from proposed subgoals.

## Procedure
1. Identify the source and authority of the objective.
2. Define the desired outcome and constraints.
3. Decompose into measurable subgoals.
4. Map dependencies, resources and risks.
5. Prioritise by value, confidence, cost, time and risk.
6. Define completion evidence and stop conditions.
7. Monitor progress and replan when evidence changes.
8. Escalate scope changes.

## Inputs and outputs
Inputs: authorised objective, constraints, available resources, dependencies and deadlines.
Return: goal tree, milestones, dependency graph, resource/risk assumptions, completion criteria and escalation points.

## Validation
Check goal traceability, dependency validity, feasibility, plan stability, resource estimates and outcome completion.

## Failure modes
Do not create objectives unrelated to the mandate, replan indefinitely, hide scope expansion or confuse task completion with outcome achievement.

## Empire integration
Empire AGI coordinates goal reasoning; AgentOS owns task/workflow coordination; governance controls authority; MEMOS records decisions. Derived goals do not authorise external action.


## Evidence contract

Record the objective source and authority, desired outcome, constraints, subgoal tree, dependencies, resource/risk assumptions, milestones, completion evidence, stop conditions, delegated scope and any escalation. Keep assigned objectives distinct from derived or proposed subgoals.


## Dependencies

Authoritative objective/delegation record; Astra Executive and AgentOS planning/task contracts; resource and dependency evidence; completion and stop criteria. Content contribution only; not a standalone planner.

## Deterministic acceptance checks

Trace every subgoal to the assigned objective; identify dependencies and resource assumptions; ensure each milestone has completion evidence and a stop condition; flag any scope expansion for approval; do not dispatch or execute tasks.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
