"""RSI evaluation adapters that reuse EmpireOS's existing evaluators.

These functions compute paired metrics from already-produced model outputs.
They do not generate model responses, authenticate labels, certify evaluator
independence, or turn a numeric pass into a promotion decision.
"""
from __future__ import annotations

from hashlib import sha256
import json
from typing import Any, Iterable, Mapping

from empire_os.typed_decision_eval import (
    evaluate_provider_outputs,
    observation_from_mapping,
)


def build_paired_decision_evaluation(
    baseline_rows: Iterable[Mapping[str, Any]],
    candidate_rows: Iterable[Mapping[str, Any]],
    *,
    minimum_samples: int = 20,
) -> dict[str, Any]:
    """Compare baseline/candidate on identical labelled cases and source refs."""
    baseline = [dict(row) for row in baseline_rows]
    candidate = [dict(row) for row in candidate_rows]
    if not baseline or not candidate:
        raise ValueError("paired_evaluation_rows_required")
    if len(baseline) != len(candidate):
        raise ValueError("paired_evaluation_sample_count_mismatch")

    def index(rows: list[dict[str, Any]], label: str):
        observations = [observation_from_mapping(row) for row in rows]
        by_case = {}
        for item in observations:
            if item.case_id in by_case:
                raise ValueError(f"{label}_duplicate_case_id")
            by_case[item.case_id] = item
        return observations, by_case

    base_observations, base_index = index(baseline, "baseline")
    cand_observations, cand_index = index(candidate, "candidate")
    if set(base_index) != set(cand_index):
        raise ValueError("paired_evaluation_case_set_mismatch")

    for case_id in sorted(base_index):
        base = base_index[case_id]
        cand = cand_index[case_id]
        if base.ground_truth != cand.ground_truth:
            raise ValueError("paired_evaluation_label_mismatch")
        if base.source_ref != cand.source_ref:
            raise ValueError("paired_evaluation_source_ref_mismatch")
        if base.task_key != cand.task_key:
            raise ValueError("paired_evaluation_task_mismatch")

    baseline_report = evaluate_provider_outputs(
        baseline, minimum_samples=minimum_samples
    )
    candidate_report = evaluate_provider_outputs(
        candidate, minimum_samples=minimum_samples
    )
    if baseline_report.get("available") is not True or candidate_report.get("available") is not True:
        return {
            "schema_version": "athena.rsi.paired_decision_evaluation.v1",
            "available": False,
            "reason": "insufficient_paired_samples",
            "sample_count": len(baseline),
            "baseline_report": baseline_report,
            "candidate_report": candidate_report,
            "trusted_evidence_receipts_verified": False,
            "independent_evaluator_verified": False,
            "label_provenance_verified": False,
            "execution_authority": "none",
        }

    metric_rows = {
        "accuracy": ("higher", baseline_report["accuracy"], candidate_report["accuracy"]),
        "macro_f1": ("higher", baseline_report["macro_f1"], candidate_report["macro_f1"]),
        "confidence_brier_score": (
            "lower",
            baseline_report["confidence_brier_score"],
            candidate_report["confidence_brier_score"],
        ),
        "p95_latency_ms": (
            "lower",
            baseline_report["p95_latency_ms"],
            candidate_report["p95_latency_ms"],
        ),
    }
    base_cost = baseline_report.get("cost_per_million_input_tokens_cents")
    candidate_cost = candidate_report.get("cost_per_million_input_tokens_cents")
    if base_cost is not None and candidate_cost is not None:
        metric_rows["cost_per_million_input_tokens_cents"] = (
            "lower", base_cost, candidate_cost
        )

    metrics = {
        name: {
            "direction": direction,
            "baseline": before,
            "candidate": after,
        }
        for name, (direction, before, after) in sorted(metric_rows.items())
    }
    evidence_refs = sorted({item.source_ref for item in base_observations})
    identity = {
        "baseline_provider": baseline_report["provider_key"],
        "baseline_model": baseline_report["model_key"],
        "candidate_provider": candidate_report["provider_key"],
        "candidate_model": candidate_report["model_key"],
        "task_key": baseline_report["task_key"],
        "case_ids": sorted(base_index),
        "source_refs": evidence_refs,
        "metrics": metrics,
    }
    evaluation_digest = sha256(json.dumps(
        identity, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")).hexdigest()

    return {
        "schema_version": "athena.rsi.paired_decision_evaluation.v1",
        "available": True,
        "evaluation_digest": evaluation_digest,
        "sample_count": len(baseline),
        "baseline_report": baseline_report,
        "candidate_report": candidate_report,
        "metrics": metrics,
        "source_refs": evidence_refs,
        "same_cases_and_labels": True,
        "trusted_evidence_receipts_verified": False,
        "independent_evaluator_verified": False,
        "label_provenance_verified": False,
        "promotion_decision": "NOT_MADE",
        "execution_authority": "none",
    }
