---
name: empire-eif-predictive-execution-intelligence
description: Use when designing or reviewing EIF workload classification, pre-execution resource forecasting, latency prediction, predictive admission, multi-round agent workload continuity, bottleneck prediction, adaptive allocation, predictive recovery or execution-plan comparison.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# EIF Predictive Execution Intelligence

## Purpose
Predict workload requirements before execution and select a safe, efficient execution plan while continuously reconciling predictions with actual runtime conditions.

## Capabilities
1. Workload classification: distinguish short classification, extraction, reasoning, long-context research, coding, multimodal and multi-agent workflows.
2. Resource forecasting: estimate GPU/VRAM, CPU, RAM, SSD and network demand, including weights, KV cache, staging, temporary tensors, batching and data transfer.
3. Latency prediction: estimate queue time, time-to-first-token, inter-token latency and completion time.
4. Workload continuity: recognise related model calls within the same authorised agent task, forecast likely follow-up stages and preserve useful computation safely.
5. Bottleneck prediction: identify memory pressure, bandwidth, compute saturation, transfer, fragmentation, queue contention and communication overhead.
6. Adaptive allocation: adjust reservations and admission while preserving active workload guarantees, fairness and tenant limits.
7. Predictive recovery: identify safe alternatives before failure where possible, without discarding active state or silently changing task semantics.
8. Execution-plan comparison: compare eligible single-GPU, multi-GPU, CPU/GPU hybrid, compressed and disaggregated strategies.
9. Lightweight execution digital twin: estimate candidate-plan consequences using a bounded model of current hardware and workload state; prediction overhead must remain below its expected benefit.

## Procedure
1. Validate workload identity, authority, tenant, policy and acceptance criteria.
2. Classify task type, modality, context length, output allowance, deadline, quality floor and expected workflow stages.
3. Estimate model, compute, memory, network and latency demand with uncertainty ranges and safety headroom.
4. Read current capacity and active reservations; predictions never prove that capacity is available.
5. Evaluate fairness, queue pressure, workload continuity, cache affinity and active-task protection.
6. Compare eligible execution plans and estimate end-to-end task cost, not just model-call latency.
7. Admit, queue, defer, choose a valid alternative or reject safely. Never over-admit based on optimistic forecasts.
8. Recheck live capacity before each resource commitment and during execution.
9. Monitor actual resource use and compare it with predictions.
10. Update forecasting models only through controlled, versioned evaluation; retain rollback and monitor drift.

## Scheduling principles
Protect latency-sensitive decode and active work from long prefill or research workloads. Consider chunked prefill, cache-aware admission, bounded priority, fairness, per-tenant limits and resource watermarks as research patterns, not automatic implementation choices. Treat prefill/decode coordination and multi-round agent workloads as related planning problems.

## Evidence contract
Record task/workload identity, tenant-safe metadata, model/runtime/hardware digests, predicted ranges, actual resource consumption, queue time, TTFT, inter-token latency, completion time, cache hits, admission decision, fairness impact, retries, failure/recovery, prediction error, uncertainty and cost per verified success.

## Failure modes
Do not let forecasts override real capacity checks; do not starve small urgent tasks; do not reserve resources indefinitely for speculative follow-ups; do not reclaim active state; do not assume more GPUs mean lower latency; do not let the digital twin consume more resources than it saves.

## Empire integration
EIF owns inference workload forecasting and execution scheduling. AgentOS owns agent workflow state and authority. Empire AGI supplies cognitive requirements. Use existing governance, identity and data contracts.

## Authority
Advisory only. No scheduler changes, resource reservations, workload admission changes, model execution, service restarts, infrastructure modifications or production policy changes are authorised by this skill.
