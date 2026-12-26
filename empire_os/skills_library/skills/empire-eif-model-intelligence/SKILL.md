---
name: empire-eif-model-intelligence
description: Use when designing or reviewing EIF model registries, task-aware model selection, adaptive routing, model capability profiles, routing confidence, escalation, fallback or multi-model workflows. Choose models by verified task suitability rather than popularity, parameter count or headline benchmark claims.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# EIF Model Intelligence

## Purpose
Design evidence-based model selection for EIF. Select the least costly eligible model or model sequence that reliably satisfies the task's quality, safety, modality, context, latency and policy requirements.

## Core design
Maintain a versioned model registry containing model identity/version, provenance, source and derived-model lineage, licence and usage restrictions, modalities, context limits, tool capabilities, supported hardware, quantisation profile, runtime compatibility, known limitations and evaluation evidence.

Maintain task-specific capability profiles. Do not collapse reasoning, coding, factuality, tool use, long-context retrieval, multimodal performance, calibration, safety and reliability into one opaque score.

## Routing procedure
1. Establish task class, acceptance criteria, risk, modality, context size, tool requirements, latency target and tenant policy.
2. Apply hard eligibility filters: permissions, licence, capability, context, hardware, safety and data-handling constraints.
3. Compare eligible candidates using representative Empire evaluation evidence tied to exact model, version, precision, runtime and hardware.
4. Estimate quality, failure/retry risk, latency, memory demand and total cost per verified successful task.
5. Select a suitable candidate or bounded sequence. Prefer a strong fixed-model baseline unless adaptive routing proves a repeatable improvement.
6. Preserve task continuity when related calls share an authorised workflow and context.
7. Escalate only for defined conditions such as capability gaps, acceptance-check failure, calibrated uncertainty thresholds or policy-defined risk. A model's self-reported uncertainty alone is not sufficient authority.
8. Use independent verification or deterministic checks when the task's risk and expected value justify the additional cost.
9. Record actual outcome, retries, resource use, quality and cost; update routing evidence only through controlled evaluation.
10. Retain a last-known-good routing policy and rollback path.

## Multi-model discipline
Do not assume an ensemble is better. Require genuine capability diversity, independent evidence and a demonstrated benefit greater than added latency, cost and complexity. Do not allow a weaker classifier model to be the sole authority for high-impact routing or policy decisions.

## Evaluation
Compare at least: a strong fixed-model baseline, a simple capability-based router, the proposed adaptive router and an experimental per-task best-model oracle. The oracle is an upper-bound reference, not a production policy. Evaluate complete agent workflows as well as individual calls.

## Evidence contract
Record task population, acceptance criteria, candidate eligibility, model/version/precision/runtime/hardware digests, dataset provenance and rights, baseline, quality metrics, calibration, latency, memory, retries, fallback, cost per verified success, confidence limits and regression results.

## Failure modes
Avoid popularity routing, parameter-count heuristics, stale benchmark transfer, uncalibrated confidence, hidden model substitution, cross-tenant context reuse, excessive escalation and routing policies that improve token throughput while degrading task success.

## Empire integration
EIF owns model registry semantics and inference routing. AgentOS owns agent workflow authority. Empire AGI supplies cognitive/task requirements. Skills Forge owns skill evaluation lifecycle. Use existing Empire data and governance contracts.

## Authority
Advisory only. This skill cannot download models, change production routes, alter model permissions, move tenant data, train or promote models, change registries or activate runtime policy.
