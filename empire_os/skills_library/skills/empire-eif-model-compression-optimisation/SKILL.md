---
name: empire-eif-model-compression-optimisation
description: Use when evaluating or designing EIF model sensitivity analysis, structured or unstructured pruning, adaptive or mixed-precision quantisation, knowledge distillation, specialist student models, sparse execution or hardware-aware compilation. Preserve task quality and model provenance while measuring real hardware benefits.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# EIF Model Compression and Optimisation

## Purpose
Reduce model memory, latency, energy or total execution cost without silently degrading required intelligence, reliability or safety. Optimise cost per verified successful task, not parameter count or theoretical compression ratio alone.

## Integrated capabilities
- Model Sensitivity Intelligence: measure sensitivity of weights, layers, attention heads, channels, experts, embeddings and activations to relevant tasks.
- Adaptive Pruning: assess structured, unstructured and dynamic pruning. Distinguish parameter reduction from actual hardware speedup.
- Adaptive Quantisation: assess FP16/BF16 baselines, INT8, INT4, mixed precision, activation-aware methods and quantisation-aware training where permitted.
- Knowledge Distillation: assess teacher/student transfer using curated, rights-cleared and quality-controlled data.
- Hardware-Aware Compilation: evaluate operator fusion, kernels, memory layout, supported precision, sparsity, vectorisation and data movement on target hardware.

## Procedure
1. Freeze and identify the original model, version, licence, runtime, hardware and evaluation baseline.
2. Define task-specific quality, safety, reliability, calibration, latency, memory, energy and cost constraints.
3. Build a sensitivity profile using representative and held-out tasks.
4. Select only techniques appropriate to the architecture and target hardware; not every model needs every technique.
5. Generate isolated candidate variants and preserve exact configurations and lineage.
6. Evaluate progressively against the uncompressed baseline and relevant adversarial/long-context/tool-use cases.
7. Measure actual runtime, memory, throughput, energy and failure behaviour on target hardware.
8. Reject candidates that breach required quality, calibration, safety or reliability limits, even if they are smaller or faster.
9. Promote only through the existing model governance and founder approval gates; retain rollback to the last known-good model.

## Distillation controls
Teachers can be wrong. Validate teacher outputs before training use, preserve source rights and provenance, avoid treating copied explanations as proof of learned reasoning, and independently evaluate student capabilities. Prefer bounded specialist students where the task domain and acceptance criteria are clear.

## Hardware controls
A compressed representation is not automatically faster. Confirm that the actual runtime and hardware exploit its format, sparsity or kernel path. Account for transfer, dequantisation, launch overhead, memory bandwidth, communication and load imbalance.

## Evidence contract
Record original and candidate model digests, teacher/student lineage, licences, dataset provenance and rights, training/evaluation configuration, sensitivity map, pruning and quantisation settings, compiler/runtime/kernel versions, hardware, task-level quality, factuality, reasoning, tool use, calibration, safety, memory, latency, throughput, energy, retries and cost per verified success.

## Failure modes
Do not equate fewer parameters with speed; do not rely on aggregate accuracy alone; do not distil unverified teacher errors; do not silently substitute precision; do not claim sparse acceleration without runtime evidence; do not lose original-model lineage.

## Empire integration
EIF owns inference-time model representation and execution optimisation. Training or weight updates remain subject to their existing model/data governance owners and separate approval. Skills Forge owns this skill's evaluation lifecycle.

## Authority
Advisory research/design only. No model downloads, training, fine-tuning, pruning runs, quantisation runs, compilation, benchmark execution, model promotion, registry updates or deployment are authorised by this skill.
