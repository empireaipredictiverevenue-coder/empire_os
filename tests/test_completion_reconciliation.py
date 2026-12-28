from datetime import datetime, timezone

from empire_os.completion_reconciliation import _verification_result_summary


def _job(*, verdict="PASS", failed=False):
    checks = [
        {"name": "verification_commands_present", "passed": True},
        {"name": "substantive_validation_present", "passed": True},
        {"name": "pytest", "passed": not failed, "returncode": 0 if not failed else 1,
         "output": "private output is not exposed"},
    ]
    return {
        "bucket": "completed" if verdict != "FAIL" else "failed",
        "job_id": "coder_job_" + "a" * 32,
        "status": "COMPLETED" if verdict != "FAIL" else "FAILED",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "tests": ["tests/test_sample.py"],
        "result": {"verification": {"verdict": verdict, "checks": checks}},
    }


def test_verification_summary_exposes_bounded_result_and_digest_only():
    summary = _verification_result_summary(_job())

    assert summary is not None
    assert summary["schema_version"] == "empire.coder-verification-summary.v1"
    assert summary["verdict"] == "PASS"
    assert summary["check_count"] == 3
    assert summary["passed_check_count"] == 3
    assert summary["failed_check_names"] == []
    assert summary["verification_commands_present"] is True
    assert summary["substantive_validation_present"] is True
    assert len(summary["report_sha256"]) == 64
    assert summary["evidence_ref"].endswith(summary["report_sha256"])
    assert summary["record_authenticity_verified"] is False
    assert summary["production_outcome_verified"] is False
    assert "private output is not exposed" not in str(summary)


def test_failed_verification_is_preserved_as_failed_evidence():
    summary = _verification_result_summary(_job(verdict="FAIL", failed=True))

    assert summary is not None
    assert summary["job_status"] == "FAILED"
    assert summary["verdict"] == "FAIL"
    assert summary["failed_check_names"] == ["pytest"]
    assert summary["passed_check_count"] == 2


def test_invalid_job_identity_or_report_is_not_promoted_to_evidence():
    job = _job()
    job["job_id"] = "caller-supplied"
    assert _verification_result_summary(job) is None

    job = _job()
    job["result"]["verification"]["checks"] = [{"name": "pytest", "passed": "yes"}]
    assert _verification_result_summary(job) is None


def test_active_or_status_bucket_conflict_is_not_result_evidence():
    job = _job()
    job["bucket"] = "running"
    job["status"] = "RUNNING"
    assert _verification_result_summary(job) is None

    job = _job()
    job["bucket"] = "failed"
    assert _verification_result_summary(job) is None
