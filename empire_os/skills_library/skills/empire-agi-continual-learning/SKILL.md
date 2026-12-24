---
name: empire-agi-continual-learning
description: Use when incorporating new experience or knowledge over time while preserving previously validated capabilities and preventing catastrophic forgetting.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Continual and Lifelong Learning

## Purpose
Manage learning as a controlled stability–plasticity problem. Preserve provenance and protect established capabilities against catastrophic forgetting.

## Procedure
1. Classify the learning item and its evidence quality.
2. Identify affected knowledge, tasks and capabilities.
3. Select a learning route: memory update, retrieval, strategy update or controlled model training.
4. Define retention and regression tests.
5. Evaluate new-task acquisition and old-task retention.
6. Record version, dataset lineage and rollback point.
7. Recommend promotion only after independent evaluation.

## Inputs and outputs
Inputs: candidate experience, provenance, consent/rights status, affected capability and prior baselines.
Return: learning classification, proposed update, retention tests, regression results, lineage, uncertainty and promotion recommendation.

## Validation
Measure acquisition, retention, forward/backward transfer, regression, calibration, reproducibility and resource cost. Keep unvalidated information out of trusted knowledge.

## Failure modes
Do not treat every interaction as training data, overwrite validated knowledge, ignore privacy/consent or train without evaluation and rollback.

## Empire integration
MEMOS owns durable memory/history; OLATH DB stores governed datasets and evaluation records; G-Brain integrates knowledge; EIF supports inference. No autonomous production training or model promotion.


## Evidence contract

Record the experience source and provenance, rights/consent status, evidence quality, affected capability, learning route selected, dataset/model/skill versions, baseline, retention and regression tests, independent results, uncertainty and rollback reference. Separate memory updates, retrieval changes, skill revisions and model-weight training.


## Authority

No interaction or observation is automatically training data. This skill cannot ingest customer data, change memory or embeddings, fine-tune models, promote models or activate skills. Those actions require their existing owner controls and separate explicit approval.


## Dependencies

MEMOS, Cortex and SkillForge owner contracts; OLATH DB dataset lineage; EIF model/version records; prior-task regression suite and rollback reference. Content contribution only; no autonomous learning controller.

## Deterministic acceptance checks

Classify proposed update as memory, retrieval, skill or model-weight change; require rights/provenance for every data item; require old-task regression results and rollback reference before recommending promotion; absent evidence means HOLD; no update is executed by this skill.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
