---
name: empire-agi-scientific-discovery
description: Use when conducting structured research, generating hypotheses, designing computational experiments or assessing a potential discovery.
status: draft
license: Internal Empire AI authored instructions; review required before activation.
---
# Autonomous Scientific Discovery

## Purpose
Run a reproducible scientific workflow while separating ideas, hypotheses, simulations and experimentally supported findings.

## Procedure
1. Form a precise research question.
2. Review prior work and identify a defensible gap.
3. Generate competing hypotheses.
4. Define models, variables and falsifiable predictions.
5. Design a bounded, reproducible experiment.
6. Run only authorised sandbox computations.
7. Analyse uncertainty and alternative explanations.
8. Replicate or seek independent validation.
9. Record methods, data lineage, code/version and limitations.

## Inputs and outputs
Inputs: research question, literature/evidence, datasets, permitted tools and experimental constraints.
Return: gap analysis, hypotheses, protocol, results, reproducibility record, uncertainty, limitations and evidence classification.

## Validation
Require reproducibility, appropriate controls, independent validation, statistical integrity, provenance and clear evidence status. Novelty claims require a separate literature review.

## Failure modes
Never fabricate citations or data, p-hack, present simulation as real-world evidence, run unsafe experiments or publish without approval.

## Empire integration
G-Brain coordinates scientific reasoning; OLATH DB stores research datasets; Predictive Cloud supports simulations; MEMOS preserves findings. Human approval is required for physical, human-subject, consequential or external experiments and publication.


## Evidence contract

Record the research question, literature/source versions, gap and competing hypotheses, data provenance/rights, preregistered protocol where applicable, controls, variables, code/model versions, sandbox conditions, results including negative findings, uncertainty, reproducibility, replication status and evidence classification. Distinguish idea, hypothesis, simulation, experiment and independent validation.


## Authority

Research guidance only. Run only authorised sandbox computation. Physical, human-subject, medical, financial, external or consequential experiments and publication require separate explicit approval. This skill cannot acquire restricted data, train or release models, contact participants or represent a hypothesis as a validated discovery.


## Dependencies

Existing Scientific Agent and empire-scientific-evidence-diligence workflow; source/literature provenance and rights; OLATH DB records; authorised sandbox protocol; independent replication evidence. Content contribution only; do not create a second scientific agent.

## Deterministic acceptance checks

Record question, competing hypotheses, controls, variables and preregistered protocol where applicable; distinguish simulation from experiment; retain negative results and source rights; mark replication status explicitly; no claim of discovery without independent validation.

These are review-time contract checks, not evidence of agent quality, security clearance, SkillForge CLI execution or production readiness.
