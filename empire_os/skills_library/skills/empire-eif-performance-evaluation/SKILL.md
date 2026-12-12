---
name: empire-eif-performance-evaluation
description: Use when designing, reviewing or interpreting EIF inference benchmarks, baseline comparisons, workload tests, hardware profiles, correctness evaluations, latency/throughput measurements, recovery tests or cost-per-verified-task analysis.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# EIF Performance and Quality Evaluation

## Purpose
Determine whether an EIF capability creates a reproducible improvement in real workloads without unacceptable regressions in correctness, safety, reliability, tenant isolation or total cost.

## Baselines
Compare the candidate against:
- A strong fixed-model or fixed-execution baseline.
- A simple capability-based routing/scheduling baseline where relevant.
- The proposed EIF capability.
- An experimental oracle or upper bound where useful, clearly labelled as non-production.

Use established external engines as controlled comparison targets where compatible, but do not assume their results transfer to Empire hardware or workloads.

## Evaluation dimensions
- Task success against explicit acceptance criteria.
- Factuality, reasoning reliability, tool-use correctness and calibration.
- Safety and security failures.
- Tenant isolation and data leakage tests.
- Queue time, TTFT, inter-token latency and end-to-end completion.
- Throughput and concurrency.
- GPU/VRAM, CPU, RAM, SSD and network use.
- Model load time, cache reuse, fragmentation and recovery.
- Energy consumption where measurable.
- Retry rate, failure rate and recovery correctness.
- Total cost per verified successful task.

## Procedure
1. Define the customer or agent workload and success criterion.
2. Record exact model, model version, precision, runtime, compiler, kernel, hardware and configuration.
3. Establish representative, held-out and adversarial datasets with provenance, rights and contamination controls.
4. Freeze a baseline and measurement protocol before candidate testing.
5. Run controlled repeated comparisons under equivalent conditions.
6. Measure full task outcomes, not just tokens per second or isolated model-call speed.
7. Report distribution and tail latency, variance, uncertainty and workload-specific results.
8. Investigate regressions and identify whether gains survive concurrency, memory pressure, long context and multi-round workflows.
9. Calculate total execution cost divided by verified successful tasks.
10. Recommend accept, reject or further research; preserve the baseline and rollback route.

## Benchmark suite
Include single-request, concurrent-agent, long-context, multimodal where supported, multi-round agent, memory-pressure, model-loading, cache-hit/miss, cancellation, partial failure, recovery and tenant-isolation scenarios.

## Evidence contract
Record source dataset and rights, split identities, protocol, repetitions, environment, exact digests, baseline/candidate results, raw metrics, aggregate metrics, tail latency, failure analysis, uncertainty, cost calculation, reviewer and limitations.

## Failure modes
Do not cherry-pick favourable workloads, mix hardware configurations, treat synthetic tasks as live customer proof, infer correctness from throughput, use unverified vendor claims as Empire results or claim customer savings without measured customer evidence.

## Empire integration
EIF supplies inference telemetry and runtime evidence. OLATH DB may retain evaluation records through its existing approved contracts. Skills Forge owns skill evaluation and promotion; this skill does not replace it.

## Authority
Advisory only. No benchmark execution, data ingestion, model training, production comparison, release decision or infrastructure change is authorised by this skill.
