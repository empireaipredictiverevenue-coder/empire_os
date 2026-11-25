"""Adversarial contract tests for the original Data Foundry + Predictive Cloud."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path

import pytest

from empire_os.data_brokerage_enterprise_packaging import SCHEMA as FOUNDRY_SCHEMA, VIEWS
from empire_os.intelligence_forge_capsule import (
    compile_foundry_capsule, verify_capsule_receipt,
)
from empire_os.predictive_cloud_fabric import (
    ExecutionAuthority, PredictiveCloudFabricContext, TenantContextSource,
)


NOW = datetime(2026, 11, 22, 23, 0, tzinfo=timezone.utc)
VIEW = "uk_renewable_projects_active_stage_research"


def _context(**kwargs):
    return PredictiveCloudFabricContext(
        trace_id="forge-fixture", tenant_id="empire_internal",
        tenant_source=TenantContextSource.SYSTEM,
        **kwargs,
    )


def _cloud():
    return {
        "schema_version": "empire.predictive_cloud.status.v2",
        "mode": "OBSERVE", "execution_authority": "none",
        "outreach_sent_by_status": False, "payment_action_by_status": False,
        "revenue_recognized_by_status": False,
        "generated_at": NOW.isoformat(),
        "components": {"fabric": {"available": True, "execution_authority": "none"}},
        "stale_components": [], "unavailable_components": [],
        "unknown_freshness_components": [],
    }


@pytest.fixture
def source(tmp_path: Path):
    csv = tmp_path / (VIEW + ".csv")
    csv.write_bytes(b"project_ref,source_url\n123,https://example.invalid\n")
    digest = sha256(csv.read_bytes()).hexdigest()
    manifest = {
        "schema": FOUNDRY_SCHEMA, "execution_authority": "research_only",
        "sales_authorized": False, "customer_delivery_authorized": False,
        "views": {VIEW: {
            "source_id": VIEWS[VIEW]["source_id"],
            "status": "VIEW_VERIFIED_INTERNAL", "view_sha256": digest,
            "source_sha256": "a" * 64,
            "publisher_source_url": "https://example.invalid/original",
        }},
    }
    return tmp_path, manifest


def _compile(source, **kwargs):
    root, manifest = source
    args = {
        "context": _context(), "question": "What research evidence is actually verified?",
        "view_name": VIEW, "views_state": manifest, "dataset_root": root,
        "predictive_cloud_status": _cloud(), "now": NOW,
    }
    args.update(kwargs)
    return compile_foundry_capsule(**args)


def test_verified_original_view_is_internal_research_not_sale(source):
    result = _compile(source)
    assert verify_capsule_receipt(result)
    assert result["ground_truth"]["status"] == "SOURCE_BYTES_VERIFIED_RESEARCH_ONLY"
    assert result["ground_truth"]["source_refs"][0]["source_id"] == VIEWS[VIEW]["source_id"]
    assert result["predictive_cloud"]["runtime_status"] == "STATUS_READABLE_NO_MODEL_VALIDATION"
    assert result["predictive_cloud"]["prediction"] is None
    assert result["economic_trace"]["realized_revenue_cents"] is None
    assert result["learning"]["eligible_for_verified_memory"] is False
    assert all(value is False for key, value in result["guards"].items() if key.endswith("_authorized"))
    assert result["decision"]["decision_authorized"] is False


def test_tampered_csv_and_manifest_fails_closed(source):
    root, _ = source
    (root / (VIEW + ".csv")).write_bytes(b"poisoned")
    result = _compile(source)
    assert result["ground_truth"]["status"] == "EVIDENCE_HELD"
    assert result["ground_truth"]["source_refs"] == []
    assert "canonical_view_bytes_and_source_lineage" in result["decision"]["unanswered_evidence_requirements"]


def test_spoofed_sales_flag_is_rejected_by_original_foundry(source):
    source[1]["sales_authorized"] = True
    assert _compile(source)["ground_truth"]["status"] == "EVIDENCE_HELD"


def test_cross_tenant_fabric_context_rejected(source):
    foreign = PredictiveCloudFabricContext(
        trace_id="evil", authority=ExecutionAuthority.OBSERVE,
        tenant_id="other_tenant", tenant_source=TenantContextSource.AUTHENTICATED)
    with pytest.raises(ValueError, match="internal system"):
        _compile(source, context=foreign)


def test_execute_fabric_context_rejected_even_with_gate(source):
    with pytest.raises(ValueError, match="internal system"):
        _compile(source, context=_context(authority=ExecutionAuthority.EXECUTE_BOUNDED,
                                          approved_gates=frozenset({"execute:live_outbound"})))


@pytest.mark.parametrize("flag", ["outreach_sent_by_status", "payment_action_by_status",
                                  "revenue_recognized_by_status"])
def test_dishonest_predictive_status_flags_never_authorize(flag, source):
    status = _cloud()
    status[flag] = True
    result = _compile(source, predictive_cloud_status=status)
    assert result["predictive_cloud"]["runtime_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert result["guards"]["outreach_authorized"] is False


def test_stale_cloud_status_cannot_claim_validated_prediction(source):
    status = _cloud()
    status["generated_at"] = (NOW - timedelta(days=2)).isoformat()
    result = _compile(source, predictive_cloud_status=status)
    assert result["predictive_cloud"]["runtime_status"] == "NOT_INDEPENDENTLY_VERIFIED"
    assert result["predictive_cloud"]["prediction"] is None
    assert "fresh_canonical_predictive_cloud_readiness_receipt" in result["decision"]["unanswered_evidence_requirements"]


def test_degraded_cloud_status_retains_known_health_and_holds_forecast(source):
    status = _cloud()
    status["stale_components"] = ["fabric"]
    result = _compile(source, predictive_cloud_status=status)
    assert result["predictive_cloud"]["runtime_status"] == "STATUS_READABLE_COMPONENTS_DEGRADED"
    assert result["predictive_cloud"]["stale_components"] == ["fabric"]
    assert result["predictive_cloud"]["forecast_execution"] == "NOT_RUN"


@pytest.mark.parametrize("future, expected", [
    (["fabric"], "CLOUD_COMPONENT_HOLD"),
    (["unknown"], "NOT_INDEPENDENTLY_VERIFIED"),
    ("fabric", "NOT_INDEPENDENTLY_VERIFIED"),
    (None, "NOT_INDEPENDENTLY_VERIFIED"),
    ([], "STATUS_READABLE_NO_MODEL_VALIDATION"),
])
def test_future_component_evidence(source, future, expected):
    status = dict(_cloud(), future_untrusted_components=future)
    result = _compile(source, predictive_cloud_status=status)
    assert result["predictive_cloud"]["runtime_status"] == expected
    assert result["predictive_cloud"]["prediction"] is None
    if future == ["fabric"]:
        assert result["predictive_cloud"]["future_untrusted_components"] == future
        assert "fresh_canonical_predictive_cloud_readiness_receipt" in result["decision"]["unanswered_evidence_requirements"]


def test_receipt_tampering_detected(source):
    result = _compile(source)
    result["guards"]["sales_authorized"] = True
    assert verify_capsule_receipt(result) is False


def test_capsule_deterministic_given_same_verified_receipts(source):
    left = _compile(source)
    right = _compile(source)
    assert left == right


def test_invalid_context_and_unbounded_question_fails_closed(source):
    with pytest.raises(ValueError):
        _compile(source, question="hi")
    with pytest.raises(ValueError):
        _compile(source, now=NOW.replace(tzinfo=None))

def test_original_cloud_uppercase_none_is_still_readonly(source):
    status = _cloud()
    status["components"]["fabric"]["execution_authority"] = "NONE"
    assert _compile(source, predictive_cloud_status=status)["predictive_cloud"]["runtime_status"] == "STATUS_READABLE_NO_MODEL_VALIDATION"


def test_executable_cloud_component_is_never_accepted(source):
    status = _cloud()
    status["components"]["fabric"]["execution_authority"] = "execute_bounded"
    result = _compile(source, predictive_cloud_status=status)
    assert result["predictive_cloud"]["runtime_status"] == "CLOUD_COMPONENT_HOLD"
    assert result["predictive_cloud"]["forecast_execution"] == "NOT_RUN"
