"""Persistent model/provider health derived from LLM gateway receipts.

This owner also defines the shared inference failure taxonomy used by the
gateway and the structured inference service, so reliability evidence keeps
one vocabulary. Health records are observational receipt summaries, not proof
of model quality or business authority.
"""
from __future__ import annotations

from collections import Counter, defaultdict, deque
import json
import math
import os
import time
from pathlib import Path
from typing import Any, Mapping


RECEIPT_PATH = Path(os.environ.get(
    "LLM_RECEIPT_PATH",
    "/srv/empire_os/runtime/llm/receipts.jsonl",
))

HEALTH_PATH = Path(os.environ.get(
    "LLM_HEALTH_PATH",
    "/srv/empire_os/runtime/llm/model_health.json",
))

WINDOW = int(os.environ.get("LLM_HEALTH_WINDOW", "50"))

FAILURE_CLASSES = (
    "timeout",
    "rate_limited",
    "authentication_or_permission",
    "no_eligible_model",
    "budget_or_context",
    "provider_unavailable",
    "invalid_structured_output",
    "concurrency_limit",
    "context_budget_exceeded",
    "inference_backend_error",
    "unspecified",
)


def classify_inference_failure(message: str) -> str:
    """Map an error message to one stable reliability failure class."""
    lower = str(message or "").lower()
    if any(marker in lower for marker in ("timeout", "timed out", "deadline")):
        return "timeout"
    if any(
        marker in lower
        for marker in ("429", "rate limit", "rate_limit", "free tier", "freetier", "quota")
    ):
        return "rate_limited"
    if any(
        marker in lower
        for marker in (
            "401",
            "403",
            "unauthorized",
            "forbidden",
            "permission denied",
            "no_gemini_key",
            "no_api_key",
            "credentials",
        )
    ):
        return "authentication_or_permission"
    if any(
        marker in lower
        for marker in ("no_policy_eligible_llm_models", "no eligible model")
    ):
        return "no_eligible_model"
    if any(marker in lower for marker in ("budget", "context window", "context_token")):
        return "budget_or_context"
    if any(
        marker in lower
        for marker in (
            "503",
            "502",
            "504",
            "unavailable",
            "connection",
            "urlopen",
            "circuit",
            "provider_error",
            "provider error",
        )
    ):
        return "provider_unavailable"
    return "inference_backend_error"


def _percentile(sorted_values: list[float], percentile: float) -> float | None:
    if not sorted_values:
        return None
    rank = max(1, math.ceil((percentile / 100.0) * len(sorted_values)))
    return sorted_values[min(rank, len(sorted_values)) - 1]


class ModelHealth:
    """Track recent success/failure/latency per provider/model."""

    def __init__(
        self,
        *,
        receipt_path: str | Path | None = None,
        health_path: str | Path | None = None,
    ) -> None:
        self.receipt_path = Path(receipt_path or RECEIPT_PATH)
        self.health_path = Path(health_path or HEALTH_PATH)
        self.samples: dict[str, deque[dict[str, Any]]] = defaultdict(
            lambda: deque(maxlen=WINDOW)
        )
        self.state: dict[str, dict[str, Any]] = {}

    def _key(self, provider: str, model: str) -> str:
        return f"{provider}:{model}"

    def load_receipts(self) -> None:
        self.samples.clear()
        if not self.receipt_path.exists():
            return

        try:
            with self.receipt_path.open("r", encoding="utf-8") as fh:
                for line in fh:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        event = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, Mapping):
                        continue

                    provider = str(event.get("provider") or "")
                    model = str(event.get("model") or "")
                    if not provider or not model:
                        continue

                    key = self._key(provider, model)
                    self.samples[key].append(dict(event))
        except OSError:
            return

    def calculate(self) -> dict[str, dict[str, Any]]:
        now = time.time()
        result: dict[str, dict[str, Any]] = {}

        for key, samples in self.samples.items():
            total = len(samples)
            successes = sum(1 for x in samples if x.get("ok") is True)
            failures = total - successes

            latencies = [
                float(x["latency_ms"])
                for x in samples
                if isinstance(x.get("latency_ms"), (int, float))
                and not isinstance(x.get("latency_ms"), bool)
                and math.isfinite(float(x["latency_ms"]))
            ]
            sorted_latencies = sorted(latencies)
            avg_latency = (
                sum(latencies) / len(latencies)
                if latencies else None
            )

            recent = list(samples)[-10:]
            recent_failures = sum(
                1 for x in recent if x.get("ok") is not True
            )

            # Existing circuit-oriented status rule; preserved for the
            # registry overlay contract.
            if total == 0:
                status = "unknown"
            elif recent_failures >= 5:
                status = "degraded"
            elif total and successes / total < 0.80:
                status = "degraded"
            elif total and successes / total >= 0.95:
                status = "healthy"
            else:
                status = "warning"

            success_rate = successes / total if total else 0.0
            failure_rate = failures / total if total else 0.0

            failure_counts: Counter[str] = Counter()
            route_counts: Counter[str] = Counter()
            task_acc: dict[str, dict[str, Any]] = {}
            timestamps: list[float] = []
            last_success_at: float | None = None
            last_failure_at: float | None = None

            for sample in samples:
                sample_ts = sample.get("ts")
                timestamp_valid = (
                    isinstance(sample_ts, (int, float))
                    and not isinstance(sample_ts, bool)
                    and math.isfinite(float(sample_ts))
                )
                if timestamp_valid:
                    timestamps.append(float(sample_ts))

                route_name = str(sample.get("route") or "unspecified").strip().lower()[:64]
                route_counts[route_name or "unspecified"] += 1

                task_name = str(sample.get("task") or "unspecified").strip().lower()[:64]
                task_row = task_acc.setdefault(
                    task_name or "unspecified",
                    {
                        "samples": 0,
                        "successes": 0,
                        "failures": 0,
                        "failure_classes": {},
                        "_latencies": [],
                    },
                )
                task_row["samples"] += 1
                sample_latency = sample.get("latency_ms")
                if (
                    isinstance(sample_latency, (int, float))
                    and not isinstance(sample_latency, bool)
                    and math.isfinite(float(sample_latency))
                ):
                    task_row["_latencies"].append(float(sample_latency))

                if sample.get("ok") is True:
                    task_row["successes"] += 1
                    if timestamp_valid:
                        last_success_at = max(
                            last_success_at or float(sample_ts), float(sample_ts)
                        )
                else:
                    task_row["failures"] += 1
                    if timestamp_valid:
                        last_failure_at = max(
                            last_failure_at or float(sample_ts), float(sample_ts)
                        )
                    failure_class = sample.get("failure_class")
                    if not isinstance(failure_class, str) or failure_class not in FAILURE_CLASSES:
                        failure_class = classify_inference_failure(
                            str(sample.get("error") or "")
                        )
                    failure_counts[failure_class] += 1
                    task_failure_classes = task_row["failure_classes"]
                    task_failure_classes[failure_class] = (
                        task_failure_classes.get(failure_class, 0) + 1
                    )

            tasks: dict[str, dict[str, Any]] = {}
            for task_name, task_row in sorted(task_acc.items()):
                task_latencies = task_row.pop("_latencies")
                task_samples = task_row["samples"]
                task_row["success_rate"] = (
                    round(task_row["successes"] / task_samples, 4)
                    if task_samples else 0.0
                )
                task_row["avg_latency_ms"] = (
                    round(sum(task_latencies) / len(task_latencies), 1)
                    if task_latencies else None
                )
                task_row["failure_classes"] = dict(sorted(
                    task_row["failure_classes"].items()
                ))
                tasks[task_name] = task_row

            span_seconds = (
                max(timestamps) - min(timestamps)
                if len(timestamps) >= 2 else None
            )
            throughput = (
                round(total / (span_seconds / 60.0), 2)
                if span_seconds is not None and span_seconds > 0
                else None
            )

            p50 = _percentile(sorted_latencies, 50)
            p95 = _percentile(sorted_latencies, 95)

            result[key] = {
                "provider": key.split(":", 1)[0],
                "model": key.split(":", 1)[1],
                "samples": total,
                "successes": successes,
                "failures": failures,
                "success_rate": round(success_rate, 4),
                "failure_rate": round(failure_rate, 4),
                "avg_latency_ms": (
                    round(avg_latency, 1)
                    if avg_latency is not None else None
                ),
                "latency_p50_ms": round(p50, 1) if p50 is not None else None,
                "latency_p95_ms": round(p95, 1) if p95 is not None else None,
                "max_latency_ms": (
                    round(max(latencies), 1) if latencies else None
                ),
                "throughput_per_minute": throughput,
                "failure_classes": dict(sorted(failure_counts.items())),
                "routes": dict(sorted(route_counts.items())),
                "tasks": tasks,
                "last_success_at": last_success_at,
                "last_failure_at": last_failure_at,
                "recent_failures_10": recent_failures,
                "status": status,
                "updated_at": now,
            }

        self.state = result
        return result

    def routing_comparison(
        self,
        *,
        task: str | None = None,
        min_samples: int = 5,
    ) -> dict[str, Any]:
        """Rank models from persisted receipt evidence for one task or all tasks.

        This is observational reliability evidence. It does not measure answer
        quality and does not grant routing or execution authority.
        """
        if isinstance(min_samples, bool) or not isinstance(min_samples, int) or not (
            0 <= min_samples <= 10000
        ):
            raise ValueError("routing_comparison_min_samples_invalid")
        if task is not None and (
            not isinstance(task, str) or not task.strip()
        ):
            raise ValueError("routing_comparison_task_invalid")
        wanted = task.strip().lower()[:64] if isinstance(task, str) else None
        rows: list[dict[str, Any]] = []
        for key, row in sorted(self.state.items()):
            if not isinstance(row, Mapping):
                continue
            samples = row.get("samples", 0)
            success_rate = row.get("success_rate", 0.0)
            avg_latency = row.get("avg_latency_ms")
            failure_classes = row.get("failure_classes") or {}
            if wanted is not None:
                task_row = (row.get("tasks") or {}).get(wanted)
                if not isinstance(task_row, Mapping) or not task_row.get("samples"):
                    continue
                samples = task_row.get("samples", 0)
                success_rate = task_row.get("success_rate", 0.0)
                avg_latency = task_row.get("avg_latency_ms")
                failure_classes = task_row.get("failure_classes") or {}
            rows.append({
                "provider_model": key,
                "provider": row.get("provider"),
                "model": row.get("model"),
                "sample_count": samples,
                "success_rate": success_rate,
                "avg_latency_ms": avg_latency,
                "status": row.get("status"),
                "failure_classes": dict(failure_classes)
                if isinstance(failure_classes, Mapping) else {},
                "eligible_evidence": bool(
                    isinstance(samples, int) and samples >= min_samples
                ),
            })

        eligible = [row for row in rows if row["eligible_evidence"]]
        eligible.sort(
            key=lambda row: (
                -float(row.get("success_rate") or 0.0),
                float(row.get("avg_latency_ms"))
                if isinstance(row.get("avg_latency_ms"), (int, float))
                else math.inf,
                row["provider_model"],
            )
        )
        return {
            "schema_version": "model_routing_comparison.v1",
            "task": wanted,
            "minimum_samples": min_samples,
            "compared_count": len(rows),
            "eligible_count": len(eligible),
            "ranked": eligible,
            "insufficient_samples": sorted(
                row["provider_model"] for row in rows if not row["eligible_evidence"]
            ),
            "evidence_basis": "persisted_gateway_receipts_observational_not_quality_proof",
            "execution_authority": "none",
        }

    def save(self) -> None:
        self.health_path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.health_path.with_suffix(".tmp")
        tmp.write_text(
            json.dumps(
                {
                    "schema_version": "model_health.v1",
                    "generated_at": time.time(),
                    "models": self.state,
                },
                indent=2,
            ) + "\n",
            encoding="utf-8",
        )
        tmp.replace(self.health_path)


if __name__ == "__main__":
    h = ModelHealth()
    h.load_receipts()
    state = h.calculate()
    h.save()

    print("MODEL HEALTH: OK")
    print("TRACKED:", len(state))

    for value in state.values():
        print(
            f'{value["provider"]}/{value["model"]} '
            f'status={value["status"]} '
            f'success={value["success_rate"]:.2f} '
            f'failures={value["failures"]} '
            f'latency_ms={value["avg_latency_ms"]}'
        )
