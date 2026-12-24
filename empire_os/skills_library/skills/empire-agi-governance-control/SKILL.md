---
name: empire-agi-governance-control
description: Use whenever an intelligent system proposes consequential actions, handles sensitive information, exercises autonomy or changes operating scope.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Intelligence Governance, Ethics and Control

## Purpose
Apply purpose, accountability, risk, human oversight, transparency, privacy, fairness, intervention and recovery requirements throughout the lifecycle.

## Procedure
1. Identify purpose, affected parties and decision impact.
2. Classify risk and applicable obligations.
3. Identify accountable owner and delegated authority.
4. Define controls and human review points.
5. Verify independent technical enforcement.
6. Monitor for drift and incidents.
7. Preserve audit evidence.
8. Provide intervention, correction and recovery routes.

## Inputs and outputs
Inputs: proposed capability/action, affected parties, data categories, risk context and authority records.
Return: risk assessment, applicable controls, accountable owner, approval requirements, evidence plan and unresolved risks.

## Validation
Test control effectiveness, traceability, fairness, privacy, intervention, reversibility and incident response. Map legal requirements separately; this skill is not legal advice.

## Failure modes
Do not rely on policy text without technical enforcement, leave accountability vague, approve after the fact or treat model compliance as sufficient control.

## Empire integration
The existing Decision and Governance layer owns policy and authority; AgentOS enforces workflow boundaries; MEMOS preserves history. No parallel governance system.


## Evidence contract

Record purpose, affected parties, data categories, risk classification, accountable owner, applicable policy/control references, delegated authority, human review points, technical enforcement evidence, monitoring, intervention/recovery route and unresolved risks. Separate legal interpretation from technical control evidence.


## Dependencies

Decision and Governance policy/control references; accountable owner and authority records; technical enforcement evidence; monitoring, intervention and recovery records. Content contribution only; not a second policy engine.

## Deterministic acceptance checks

For each consequential proposal, identify owner, risk, applicable control and approval point; require technical enforcement evidence rather than policy text alone; record intervention/recovery path; return HOLD for missing owner, authority or control evidence.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
