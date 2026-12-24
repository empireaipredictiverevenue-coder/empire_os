import pytest

from empire_os.btmi_business_diagnostics import assess_btmi_business_diagnostic
from empire_os.department_work_queue import DepartmentWorkQueue
import empire_os.department_worker as worker_module


def candidate(**overrides):
    row = {
        "opportunity_key": "btmi-roofing-growth-review",
        "niche": "roofing",
        "trigger": "qualified buyer demand",
        "offer_key": "roofing-revenue-diagnostic",
        "distribution_path": "founder-approved-sales-process",
        "evidence_refs": ["buyer-interview:1", "crm-cohort:2"],
        "buyer_intent": 0.8,
        "demand": 0.7,
        "urgency": 0.7,
        "margin_potential": 0.65,
        "distribution_strength": 0.7,
        "data_advantage": 0.6,
        "fulfilment_readiness": 0.7,
        "build_complexity": 0.25,
    }
    row.update(overrides)
    return row


def packet(**overrides):
    values = candidate()
    values.update(overrides)
    return {
        "btmi_business_diagnostics": {
            "assessment_type": "opportunity_viability",
            "candidate": values,
        }
    }


def binding():
    return {
        "status": "UNIQUE_DECLARED_SCOPE_MATCH",
        "department_key": "business_transformation_managed_intelligence",
        "role": "business_diagnostics",
        "allowed_components": [
            "opportunity_factory", "identity_enrichment", "revenue_pulse",
        ],
        "operating_mode": "OBSERVE",
        "execution_authority": "none",
        "worker_instance_proven": False,
        "credentials_proven": False,
    }


def enqueue_diagnostic(
    root, *, action="assess_opportunity_viability", authority="observe",
    evidence_refs=("buyer-interview:1", "crm-cohort:2"),
):
    queue = DepartmentWorkQueue(root)
    queue.enqueue_step(
        plan_id="btmi_business_diagnostics_test",
        step={
            "step_id": "exec_step_btmi_opportunity_assessment",
            "goal_key": "assess_customer_opportunity",
            "department_keys": ["business_transformation_managed_intelligence"],
            "target_component": "opportunity_factory",
            "action": action,
            "authority": authority,
            "btmi_role_binding": binding(),
            "intelligence_request": packet(),
            "evidence_refs": list(evidence_refs),
            "success_condition": "evidence-backed opportunity assessment returned",
        },
    )
    return queue


def test_btmi_diagnostic_reuses_opportunity_factory_without_execution():
    result = assess_btmi_business_diagnostic(packet())
    assert result["adapter"] == "btmi_business_diagnostics_opportunity_factory"
    assert result["assessment"]["decision"] == "build_smallest_useful_mvp"
    assert result["assessment"]["revenue_verified"] is False
    assert result["evidence_reference_count"] == 2
    assert result["evidence_references_independently_verified"] is False
    assert result["score_inputs_independently_verified"] is False
    assert result["mode"] == "OBSERVE"
    assert result["decision_semantics"] == "unverified_screening_recommendation_only"
    assert result["next_event_is_not_dispatched"] is True
    assert result["tenant_data_accessed"] is False
    assert result["customer_data_mutated"] is False
    assert result["external_execution_performed"] is False
    assert result["model_invoked"] is False
    assert result["implementation_authorised"] is False
    assert result["execution_authority"] == "none"


def test_btmi_diagnostic_holds_insufficient_independent_evidence():
    with pytest.raises(ValueError, match="two_distinct_evidence_refs"):
        assess_btmi_business_diagnostic(packet(evidence_refs=["one-source"]))


def test_btmi_diagnostic_rejects_unrecognised_candidate_fields():
    values = candidate()
    values["guessed_market_share"] = 0.9
    with pytest.raises(ValueError, match="schema_mismatch"):
        assess_btmi_business_diagnostic(packet(**values))


def test_generic_worker_cannot_claim_btmi_but_explicit_role_worker_can(tmp_path, monkeypatch):
    queue = enqueue_diagnostic(tmp_path)
    monkeypatch.setattr(
        worker_module.subprocess,
        "run",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            AssertionError("read-only diagnostic must not invoke subprocess")
        ),
    )

    generic = worker_module.run_one_department_work(tmp_path)
    assert generic["state"] == "IDLE"
    assert queue.counts()["ready"] == 1

    result = worker_module.run_one_btmi_role_work(
        tmp_path, role="business_diagnostics"
    )
    assert result["state"] == "DONE"
    assert result["target_component"] == "opportunity_factory"
    assert result["result"]["execution_authority"] == "none"
    assert result["result"]["external_execution_performed"] is False
    assert queue.counts()["done"] == 1


def test_btmi_diagnostic_worker_rejects_non_observe_authority(tmp_path):
    queue = enqueue_diagnostic(tmp_path, authority="internal_write")
    result = worker_module.run_one_btmi_role_work(
        tmp_path, role="business_diagnostics"
    )
    assert result["state"] == "BLOCKED"
    assert result["blocker"] == "btmi_adapter_contract_not_supported"
    assert queue.counts()["blocked"] == 1


def test_btmi_diagnostic_worker_rejects_unsupported_action(tmp_path):
    queue = enqueue_diagnostic(tmp_path, action="contact_customer")
    result = worker_module.run_one_btmi_role_work(
        tmp_path, role="business_diagnostics"
    )
    assert result["state"] == "BLOCKED"
    assert result["blocker"] == "btmi_adapter_contract_not_supported"
    assert queue.counts()["blocked"] == 1


def test_btmi_diagnostic_worker_holds_missing_evidence_packet(tmp_path):
    queue = DepartmentWorkQueue(tmp_path)
    invalid = packet(evidence_refs=["only-one"])
    queue.enqueue_step(
        plan_id="btmi_business_diagnostics_invalid",
        step={
            "step_id": "exec_step_btmi_invalid_evidence",
            "goal_key": "assess_customer_opportunity",
            "department_keys": ["business_transformation_managed_intelligence"],
            "target_component": "opportunity_factory",
            "action": "assess_opportunity_viability",
            "authority": "observe",
            "btmi_role_binding": binding(),
            "intelligence_request": invalid,
            "evidence_refs": ["one-source"],
        },
    )
    result = worker_module.run_one_btmi_role_work(
        tmp_path, role="business_diagnostics"
    )
    assert result["state"] == "BLOCKED"
    assert result["blocker"] == "btmi_business_diagnostic_evidence_hold"
    assert queue.counts()["blocked"] == 1


def test_btmi_diagnostic_rejects_evidence_not_bound_to_queue_item(tmp_path):
    queue = enqueue_diagnostic(
        tmp_path,
        evidence_refs=("queue-evidence:one", "queue-evidence:two"),
    )
    result = worker_module.run_one_btmi_role_work(
        tmp_path, role="business_diagnostics"
    )
    assert result["state"] == "BLOCKED"
    assert result["blocker"] == "btmi_business_diagnostic_evidence_hold"
    assert queue.counts()["blocked"] == 1


def test_btmi_diagnostic_rejects_malformed_or_boolean_score_inputs():
    with pytest.raises(ValueError, match="btmi_diagnostic_niche_invalid"):
        assess_btmi_business_diagnostic(packet(niche=None))
    with pytest.raises(ValueError, match="btmi_diagnostic_buyer_intent_invalid"):
        assess_btmi_business_diagnostic(packet(buyer_intent=True))
