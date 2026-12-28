"""Offline paired RSI evaluation primitives for EmpireOS.

This module compares baseline and candidate outputs on identical labelled cases.
It does not verify source receipts, establish evaluator independence, promote a
candidate, mutate weights, or grant execution authority.
"""
from __future__ import annotations

from collections import defaultdict
from statistics import mean, median
from typing import Any, Mapping, Sequence


REQUIRED_FIELDS = (
    "case_id", "task_key", "provider_key", "model_key", "ground_truth",
    "predicted", "confidence", "latency_ms", "input_tokens", "cost_cents",
    "source_ref",
)


def _validate_rows(rows: Sequence[Mapping[str, Any]], lane: str) -> list[dict[str, Any]]:
    if not rows:
        raise ValueError(f"{lane}_rows_required")
    normalized: list[dict[str, Any]] = []
    seen: set[str] = set()
    for index, raw in enumerate(rows):
        if not isinstance(raw, Mapping):
            raise ValueError(f"{lane}_row_{index}_must_be_object")
        row = dict(raw)
        missing = [key for key in REQUIRED_FIELDS if row.get(key) is None or row.get(key) == ""]
        if missing:
            raise ValueError(f"{lane}_row_{index}_missing_fields:{','.join(missing)}")
        case_id = str(row["case_id"]).strip()
        if not case_id:
            raise ValueError(f"{lane}_row_{index}_case_id_required")
        if case_id in seen:
            raise ValueError(f"{lane}_duplicate_case_id:{case_id}")
        seen.add(case_id)
        if not 0 <= float(row["confidence"]) <= 1:
            raise ValueError(f"{lane}_row_{index}_confidence_out_of_range")
        for field in ("latency_ms", "input_tokens", "cost_cents"):
            value = float(row[field])
            if value < 0:
                raise ValueError(f"{lane}_row_{index}_{field}_must_be_nonnegative")
        normalized.append(row)
    return normalized


def _classification_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, float]:
    labels = sorted({str(row["ground_truth"]) for row in rows})
    correct = sum(row["ground_truth"] == row["predicted"] for row in rows)
    per_label = []
    for label in labels:
        tp = sum(row["ground_truth"] == label and row["predicted"] == label for row in rows)
        fp = sum(row["ground_truth"] != label and row["predicted"] == label for row in rows)
        fn = sum(row["ground_truth"] == label and row["predicted"] != label for row in rows)
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        per_label.append((precision, recall, f1))
    count = len(rows)
    return {
        "accuracy": correct / count,
        "macro_precision": mean(x[0] for x in per_label),
        "macro_recall": mean(x[1] for x in per_label),
        "macro_f1": mean(x[2] for x in per_label),
    }


def _lane_metrics(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = _classification_metrics(rows)
    result.update({
        "mean_latency_ms": mean(float(row["latency_ms"]) for row in rows),
        "median_latency_ms": median(float(row["latency_ms"]) for row in rows),
        "mean_input_tokens": mean(float(row["input_tokens"]) for row in rows),
        "mean_cost_cents": mean(float(row["cost_cents"]) for row in rows),
        "mean_confidence": mean(float(row["confidence"]) for row in rows),
        "case_count": len(rows),
    })
    return result


def evaluate_paired(
    baseline_rows: Sequence[Mapping[str, Any]],
    candidate_rows: Sequence[Mapping[str, Any]],
) -> dict[str, Any]:
    """Compare two model lanes on the exact same labelled holdout cases."""
    baseline = _validate_rows(baseline_rows, "baseline")
    candidate = _validate_rows(candidate_rows, "candidate")
    base_by_id = {str(row["case_id"]): row for row in baseline}
    candidate_by_id = {str(row["case_id"]): row for row in candidate}
    if set(base_by_id) != set(candidate_by_id):
        raise ValueError("baseline_and_candidate_case_sets_must_match")

    for case_id, base in base_by_id.items():
        other = candidate_by_id[case_id]
        if base["ground_truth"] != other["ground_truth"]:
            raise ValueError(f"ground_truth_mismatch_for_case:{case_id}")
        if base["task_key"] != other["task_key"]:
            raise ValueError(f"task_key_mismatch_for_case:{case_id}")

    base_metrics = _lane_metrics(baseline)
    candidate_metrics = _lane_metrics(candidate)
    metric_keys = tuple(base_metrics)
    deltas = {
        key: candidate_metrics[key] - base_metrics[key]
        for key in metric_keys
        if isinstance(base_metrics[key], (int, float))
    }
    task_keys = sorted({str(row["task_key"]) for row in baseline})
    return {
        "schema_version": "empire.rsi_paired_evaluation.v1",
        "available": True,
        "evaluation_mode": "offline_paired_holdout",
        "task_keys": task_keys,
        "same_cases_and_labels": True,
        "case_count": len(baseline),
        "baseline": {
            "provider_key": str(baseline[0]["provider_key"]),
            "model_key": str(baseline[0]["model_key"]),
        },
        "candidate": {
            "provider_key": str(candidate[0]["provider_key"]),
            "model_key": str(candidate[0]["model_key"]),
        },
        "metrics": {
            "baseline": base_metrics,
            "candidate": candidate_metrics,
            "delta_candidate_minus_baseline": deltas,
            "accuracy": {
                "baseline": base_metrics["accuracy"],
                "candidate": candidate_metrics["accuracy"],
                "delta": deltas["accuracy"],
            },
        },
        "trusted_evidence_receipts_verified": False,
        "independent_evaluator_verified": False,
        "promotion_decision": "NOT_MADE",
        "model_weight_mutation": False,
        "policy_mutation": False,
        "permission_expansion": False,
        "execution_authority": "none",
    }
