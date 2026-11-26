"""Governed EmpireOS Swarm V6.

Swarm V6 replaces the retired public/file-backed Swarm 3.0 execution model.
It continuously assigns deterministic VERIFY work across bounded specialist
lanes. It cannot deploy, send outreach, mutate production data, move funds,
accept terms, fulfil work, or recognize revenue.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import hashlib
import fcntl
import os
from pathlib import Path
from typing import Any

from empire_os.coder import EmpireCoder
from empire_os.coder.jobs import JobKind, JobStatus, JobQueueError, LocalJobQueue
from empire_os.coder.verify_fastpath import drain_verify_jobs


@dataclass(frozen=True)
class SwarmLane:
    key: str
    role: str
    reviewed_files: tuple[str, ...]
    tests: tuple[str, ...]

    @property
    def changed_files(self) -> tuple[str, ...]:
        """Legacy QA lane selection, not evidence that a task patched these files."""
        return self.reviewed_files


LANES: tuple[SwarmLane, ...] = (
    SwarmLane(
        key="revenue_payments",
        role="Revenue / Payments specialist",
        reviewed_files=(
            "empire_os/commercial_terms_materializer.py",
            "empire_os/commercial_terms_readiness.py",
            "empire_os/bsc_payment_evidence.py",
            "empire_os/first_revenue_proof.py",
        ),
        tests=(
            "tests/test_commercial_terms_materializer.py",
            "tests/test_commercial_terms_readiness.py",
            "tests/test_bsc_payment_evidence.py",
            "tests/test_first_revenue_proof.py",
        ),
    ),
    SwarmLane(
        key="closer_outreach",
        role="Closer / Outreach specialist",
        reviewed_files=(
            "empire_os/closer_reply_worker.py",
            "empire_os/closer_reply_draft.py",
            "empire_os/buyer_capacity_intake.py",
            "empire_os/outbound_role_transport.py",
            "empire_os/gtm_swarm_v6.py",
            "empire_os/gtm_offer_strategy.py",
        ),
        tests=(
            "tests/test_closer_reply_worker.py",
            "tests/test_closer_reply_draft.py",
            "tests/test_buyer_capacity_intake.py",
            "tests/test_outbound_role_transport.py",
            "tests/test_gtm_swarm_v6.py",
            "tests/test_gtm_offer_strategy.py",
        ),
    ),
    SwarmLane(
        key="growth_conversion",
        role="Growth / Conversion specialist",
        reviewed_files=(
            "empire_os/conversion_intelligence.py",
            "empire_os/conversion_runtime.py",
            "empire_os/advertising_landing_feedback.py",
            "empire_os/experiment_business_impact.py",
            "empire_os/video_demo_plan.py",
            "empire_os/video_studio_v1.py",
        ),
        tests=(
            "tests/test_conversion_intelligence.py",
            "tests/test_conversion_runtime.py",
            "tests/test_advertising_landing_feedback.py",
            "tests/test_experiment_business_impact.py",
            "tests/test_video_demo_plan.py",
            "tests/test_video_studio_v1.py",
        ),
    ),
    SwarmLane(
        key="search_opportunity",
        role="Search / Opportunity specialist",
        reviewed_files=(
            "empire_os/search_intelligence/attribution.py",
            "empire_os/search_intelligence/attribution_review.py",
            "empire_os/search_intelligence/scoring.py",
            "empire_os/revenue_exchange.py",
        ),
        tests=(
            "tests/search_intelligence/test_attribution.py",
            "tests/search_intelligence/test_attribution_review.py",
            "tests/search_intelligence/test_scoring.py",
            "tests/test_revenue_exchange.py",
        ),
    ),
    SwarmLane(
        key="platform_saas",
        role="Platform / SaaS specialist",
        reviewed_files=(
            "empire_os/saas_readiness.py",
            "empire_os/saas_usage_billing.py",
            "empire_os/enterprise_readiness.py",
            "empire_os/enterprise_remediation.py",
        ),
        tests=(
            "tests/test_saas_readiness.py",
            "tests/test_saas_usage_billing.py",
            "tests/test_enterprise_review.py",
            "tests/test_enterprise_remediation.py",
        ),
    ),
    SwarmLane(
        key="integration_qa",
        role="Integration / QA specialist",
        reviewed_files=(
            "empire_os/astra_dispatcher.py",
            "empire_os/founder_dashboard.py",
            "empire_os/circuit_breaker.py",
        ),
        tests=(
            "tests/test_astra_dispatcher.py",
            "tests/test_founder_dashboard.py",
            "tests/test_circuit_breaker.py",
        ),
    ),
)


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _count_jobs(queue: LocalJobQueue) -> dict[str, int]:
    return {
        "pending": len(tuple(queue.pending.glob("coder_job_*.json"))),
        "running": len(tuple(queue.running.glob("coder_job_*.json"))),
        "completed": len(tuple(queue.completed.glob("coder_job_*.json"))),
        "failed": len(tuple(queue.failed.glob("coder_job_*.json"))),
    }


# Deliberately bounded to the existing predictive assignments. Other owners'
# requests remain untouched until their contracts are independently reconciled.
_PREDICTIVE_QA_ID = "predictive-algorithm-integration-qa-v1"
_PREDICTIVE_VERIFY_ID = "predictive-algorithm-verification-hardening-v1"
_PREDICTIVE_FAILED_JOB = "coder_job_d27cb4d541d44709a2a18c61530f0d83"


def _recover_predictive_requests(root, coder, queue):
    qa_path = root / "runtime/execution_plane/requests/swarm_v6" / (_PREDICTIVE_QA_ID + ".json")
    failed_path = queue.failed / (_PREDICTIVE_FAILED_JOB + ".json")
    if not qa_path.is_file() and not failed_path.is_file():
        return []
    from empire_os.predictive_coding_team import predictive_cloud_coding_team_requests
    requests = {r.request_id: r for r in predictive_cloud_coding_team_requests()}
    rows = []
    for request_id in (_PREDICTIVE_QA_ID, _PREDICTIVE_VERIFY_ID):
        spec = requests[request_id]
        if spec.authority != "observe" or spec.allowed_paths or spec.lease_resources:
            rows.append({"request_id": request_id, "status": "HELD_AUTHORITY"})
            continue
        try:
            if request_id == _PREDICTIVE_QA_ID:
                path = root / "runtime/execution_plane/requests/swarm_v6" / (request_id + ".json")
            else:
                path = queue.failed / (_PREDICTIVE_FAILED_JOB + ".json")
            if not path.is_file():
                continue
            # Lock the existing immutable request, not a new queue or scheduler.
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb") as handle:
                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
                raw = handle.read(65537)
                if len(raw) > 65536:
                    raise ValueError("oversize request")
                packet = json.loads(raw)
                digest = hashlib.sha256(raw).hexdigest()
                tests = tuple(spec.required_tests)
                if request_id == _PREDICTIVE_QA_ID:
                    req = packet["request"]
                    if (packet.get("schema_version") != "empire.execution-plane-request.v1"
                        or packet.get("lane") != "swarm_v6"
                        or packet.get("execution_authority") != "none"
                        or req.get("request_id") != request_id
                        or req.get("authority") != "observe"
                        or req.get("capability") != "integration_qa"
                        or req.get("objective") != spec.objective
                        or req.get("source_ref") != spec.source_ref
                        or req.get("allowed_paths") != []
                        or req.get("lease_resources") != []
                        or tuple(req.get("required_tests", ())) != tests):
                        raise ValueError("request contract mismatch")
                    task_id = None
                else:
                    payload = packet["payload"]
                    if (packet.get("id") != _PREDICTIVE_FAILED_JOB
                        or packet.get("status") != "FAILED"
                        or packet.get("kind") != "PLAN"
                        or "no healthy eligible zero-cost Hermes model candidates" not in str(packet.get("error"))
                        or payload.get("execution_plane_request_id") != request_id
                        or payload.get("execution_authority") != "none"
                        or payload.get("source_ref") != spec.source_ref
                        or payload.get("allowed_paths") != []
                        or payload.get("lease_resources") != []
                        or tuple(payload.get("required_tests", ())) != tests):
                        raise ValueError("failed plan contract mismatch")
                    task_id = packet["task_id"]
                    coder.load_task(task_id)
                # Stable identity is computed in the existing queue API. A
                # terminal result is preserved, not automatically retried.
                job_id = "coder_job_" + hashlib.sha256(
                    ("observe-verify:" + request_id).encode()
                ).hexdigest()[:32]
                if task_id is None:
                    try:
                        task_id = queue.get(job_id).task_id
                    except JobQueueError:
                        task_id = coder.create_task(
                            "Test-only evidence for existing request " + request_id
                            + ". No implementation or independent review claim."
                        ).id
                job = queue.enqueue_observe_verification_once(
                    task_id=task_id, request_id=request_id, tests=tests,
                    source_digest=digest, priority=spec.priority,
                )
                rows.append({"request_id": request_id, "job_id": job.id,
                             "task_id": job.task_id, "status": job.status.value,
                             "scope": "TEST_EXECUTION_ONLY",
                             "independent_review_completed": False})
        except (OSError, ValueError, KeyError, TypeError, JobQueueError):
            rows.append({"request_id": request_id, "status": "HELD_INVALID_OR_UNAVAILABLE"})
    return rows


def run_swarm_cycle(
    workspace: str | Path = "/srv/empire_os",
    *,
    runtime_root: str | Path | None = None,
    max_workers: int = 3,
    execute_verify: bool = True,
) -> dict[str, Any]:
    root = Path(workspace).resolve()
    runtime = (
        Path(runtime_root).resolve()
        if runtime_root is not None
        else root / "runtime" / "coder"
    )
    coder = EmpireCoder(root, runtime_root=runtime)
    queue = LocalJobQueue(root, runtime_root=runtime)
    before = _count_jobs(queue)

    targeted = _recover_predictive_requests(root, coder, queue)
    queued: list[dict[str, Any]] = []
    if (not any(row["status"] in ("PENDING", "RUNNING") for row in targeted)
        and before["pending"] == 0 and before["running"] == 0):
        for lane in LANES:
            task = coder.create_task(
                (
                    f"Swarm V6 lane {lane.key}: run observation-only tests "
                    f"for {lane.role} against existing repository code. "
                    "This is NOT implementation evidence or a changed-file "
                    "claim. Do not mutate production."
                ),
                blueprint_path="docs/BLUEPRINT_V6.md",
            )
            job = queue.enqueue(
                task_id=task.id,
                kind=JobKind.VERIFY,
                payload={
                    "swarm_lane": lane.key,
                    "swarm_role": lane.role,
                    "reviewed_files": list(lane.reviewed_files),
                    "verification_scope": "TEST_EXECUTION_ONLY",
                    "implementation_authority": "NONE",
                    "tests": list(lane.tests),
                },
            )
            queued.append(
                {
                    "lane": lane.key,
                    "role": lane.role,
                    "task_id": task.id,
                    "job_id": job.id,
                }
            )

    executions: list[dict[str, Any]] = []
    if execute_verify:
        # Reuse the dedicated deterministic fast-path rather than allowing
        # Swarm to consume unrelated work or claim implementation evidence.
        review = drain_verify_jobs(
            queue, max_jobs=max(1, min(int(max_workers), len(LANES))),
        )
        executions = [
            {"job_id": row["job_id"], "status": "TESTS_ONLY", "task_id": row["task_id"]}
            for row in review["completed"]
        ] + [
            {"job_id": row["job_id"], "status": "FAILED", "reason": row["reason"]}
            for row in review["failed"]
        ]

    after = _count_jobs(queue)
    payload = {
        "schema_version": "empire.swarm.v6",
        "observed_at": _now(),
        "mode": "OBSERVE_TESTS_ONLY",
        "commander": "astra",
        "lanes": [asdict(lane) for lane in LANES],
        "queued": queued,
        "targeted_verification": targeted,
        "executions": executions,
        "implementation_assignments": [],
        "implementation_authority_source": "EXPLICIT_EXECUTION_PLANE_ONLY",
        "queue_before": before,
        "queue_after": after,
        "authority": {
            "production_mutation": False,
            "outbound_send": False,
            "commercial_terms_acceptance": False,
            "fund_movement": False,
            "payment_confirmation": False,
            "fulfilment": False,
            "revenue_recognition": False,
            "authority_expansion": False,
        },
    }
    out = root / "runtime" / "swarm_v6" / "latest.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")
    tmp.replace(out)
    return payload
