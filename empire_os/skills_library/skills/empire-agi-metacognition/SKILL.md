---
name: empire-agi-metacognition
description: Use when an agent must check its reasoning, estimate confidence, detect mistakes, choose whether to verify or improve a strategy after feedback.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Metacognition and Self-Evaluation

## Purpose
Monitor and regulate reasoning without treating self-reported confidence as evidence of correctness.

## Procedure
1. State the task, assumptions and proposed method.
2. Identify uncertainty and likely failure points before solving.
3. Produce a provisional result.
4. Check calculations, sources, logic and constraints independently.
5. Compare confidence with relevant calibration evidence.
6. Correct errors and explain remaining uncertainty.
7. Record reusable learning separately from the task result.

## Inputs and outputs
Inputs: task, reasoning trace or concise rationale, evidence, prior performance and acceptance criteria.
Return: provisional result, checks performed, detected errors, corrected result, calibrated uncertainty and unresolved issues.

## Validation
Use held-out tasks, calibration, error-detection rate, correction quality and before/after strategy performance. Important self-assessments require independent evidence.

## Failure modes
Avoid self-approval, confidence inflation, circular verification using the same reasoning path and hiding failed checks.

## Empire integration
G-Brain handles reasoning review; MEMOS retains learning; AgentOS coordinates review roles; EIF supplies execution receipts. Self-evaluation never grants additional authority.


## Evidence contract

Record task and acceptance criteria, assumptions, provisional conclusion, pre-check confidence, independent checks and their sources, detected errors, corrections, calibration evidence and remaining uncertainty. Do not use the same reasoning path as the sole independent verifier.


## Dependencies

Task acceptance criteria; source/calculation checks; relevant held-out calibration history; independent verifier or alternative checking method; MEMOS record reference.

## Deterministic acceptance checks

Record confidence before verification; identify checks and independent sources; require at least one check not derived solely from the original reasoning path; log detected/corrected errors; if no independent check exists, label result SELF-CHECKED, NOT INDEPENDENTLY VERIFIED.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
