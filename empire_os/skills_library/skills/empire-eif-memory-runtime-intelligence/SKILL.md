---
name: empire-eif-memory-runtime-intelligence
description: Use when designing or reviewing EIF proprietary runtime semantics, GPU/VRAM and CPU/RAM placement, SSD staging, network memory, KV-cache allocation, prefix reuse, model residency, fragmentation, safe reclamation, execution completion or result validation.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# EIF Memory and Runtime Intelligence

## Purpose
Design correct, efficient model and execution-state placement across memory tiers while preserving ownership, tenant isolation, lifecycle correctness and accepted-result integrity.

## Memory tiers
- GPU/VRAM: active weights, attention state, KV cache, temporary tensors and high-priority execution data.
- CPU/RAM: staging, offloaded model components, CPU execution and bounded overflow.
- SSD: model artifacts, persistent cache and selective staging/streaming.
- Network memory: authorised cross-node transfer and distributed execution state, subject to explicit isolation and lifecycle controls.

## Memory Intelligence capabilities
1. Model residency: decide which model components remain loaded using demand, load cost, reuse, capacity and fairness.
2. Predictive allocation: account for weights, context, output allowance, KV cache, batch, temporary tensors, multimodal inputs, runtime overhead and safety headroom.
3. KV-cache intelligence: block allocation, bounded prefix reuse, isolation, fragmentation detection, eviction and recovery.
4. Adaptive placement: compare access frequency, transfer cost, hardware capability, deadlines and active workload state.
5. Safe reclamation: reclaim only resources whose ownership and execution lifecycle permit release.

## Runtime correctness invariants
- Separate inference policy from numerical/hardware execution mechanisms.
- Distinguish submitted work, accepted state and published output.
- Reconcile execution completion and state ownership before accepting or publishing results.
- Cancellation prevents future work but does not imply submitted hardware work has completed or its resources can be released.
- A completed request may be rejected without discarding valid progress from peer requests.
- Loading must not implicitly download, serve or create workers.
- Library loading and serving should preserve a consistent execution path.
- Never silently discard active state or trade correctness for memory capacity.

## Procedure
1. Identify request, tenant, model, runtime, hardware and state ownership.
2. Estimate working-set and KV-cache requirements with headroom.
3. Check current capacity, fragmentation, reservations and active lifetimes.
4. Choose placement based on measured access and transfer cost.
5. Enforce strict tenant isolation for cache and memory reuse; prefix similarity is not authorisation to share data.
6. Monitor allocation, pressure, eviction, transfer, fragmentation and execution completion.
7. Rebalance only where lifecycle and policy permit.
8. Verify completion and state reconciliation before publishing accepted results.
9. Reclaim resources only after confirmed safe completion or a documented safe cancellation/recovery transition.

## Execution telemetry
Capture model/version, runtime/compiler/kernel versions, hardware, placement, memory allocations, queue time, prefill latency, TTFT, inter-token latency, generation time, throughput, validation, retries, recovery, energy where available and cost per verified successful task.

## Failure modes
Do not evict active KV state; do not reuse prefixes across tenants without an explicitly authorised isolation design; do not infer completion from cancellation; do not publish on a raw device-return signal; do not treat /health or process liveness as proof of correct output.

## Empire integration
EIF owns inference memory policy and runtime execution semantics. EmpireDB, MEMOS and G-Brain retain their established data, memory and reasoning ownership. Do not duplicate persistent knowledge or agent memory systems.

## Authority
Advisory only. No model loading, downloads, cache changes, runtime code changes, hardware allocation, deployment, migration, restart or production memory-policy changes are authorised.
