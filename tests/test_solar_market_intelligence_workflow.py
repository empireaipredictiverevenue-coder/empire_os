"""Integration tests for the read-only Solar market-intelligence harness adapter."""
from copy import deepcopy
import json
from pathlib import Path

import pytest

from empire_os.harness.runtime import WorkflowStateError
from empire_os.solar_market_intelligence_workflow import SolarMarketIntelligenceWorkflow, _load_workflow


class FakeStore:
    def __init__(self):
        self.snapshots = []
        self.updated_at = None
        self.tenant_id = "8b1f4f44-68f0-4b61-bf26-1c650a3b1b9e"

    def current_tenant_id(self):
        return self.tenant_id

    def save_for_current_tenant(self, run, expected_updated_at=None):
        if not self.snapshots:
            assert expected_updated_at is None
        else:
            assert expected_updated_at == self.updated_at
        snapshot = run.snapshot()
        self.snapshots.append(snapshot)
        self.updated_at = snapshot["updated_at"]
        return len(self.snapshots)


def allow_policy(*, tenant_id, purpose, workflow, inputs):
    return {
        "allowed": True,
        "tenant_id": tenant_id,
        "purpose": purpose,
        "policy_ref": "test://warden/solar-market-intelligence",
        "authority": "WARDEN",
        "decision_id": "test-decision-001",
    }


def source_snapshot(_country, *, repo_root):
    return {
        "schema_version": "empire.founder_source_intelligence.v1",
        "mode": "OBSERVE",
        "country_code": "GB",
        "market_anchor_count": 3,
        "source_plan": {"selected_source": "recc_solar"},
        "latest_proof": {
            "available": True,
            "run_id": "solar-run-fixture-1",
            "run_identity_verified": True,
            "completed": True,
            "source": "recc_solar",
            "started_at": "2026-12-29T20:00:00+00:00",
            "dry_run": False,
            "canonical_store": "canonical_data_gateway",
            "canonical_backend": "empiredb",
            "candidate_count": 1,
            "observed_event_count": 1,
            "created_count": 1,
            "matched_count": 0,
            "candidates": [{"event": "prospect_acquired", "decision": "created", "name": "Example Solar Ltd"}],
            "run_result": {"candidates": 1, "accepted": 1, "errors": 0, "sources_err": 0},
        },
        "source_provenance": [
            {"source_ref": "internal://source-plan", "source_type": "source_registry", "authority": "EmpireOS"},
            {"source_ref": "internal://market-registry", "source_type": "market_registry", "authority": "EmpireOS"},
            {"source_ref": "internal://crawler-log", "source_type": "crawler_log", "authority": "EmpireOS"},
        ],
        "truth": {
            "verified_source_proof": True,
            "canonical_write_observed": True,
            "canonical_match_observed": False,
            "commercial_outcome_observed": False,
            "recognized_revenue_observed": False,
        },
        "execution_authority": "none",
        "actual_revenue": False,
        "outbound_sent": False,
        "payment_mutation": False,
    }


def test_proposed_catalogue_workflow_cannot_execute_or_read_solar_source(tmp_path):
    store_calls = []
    source_calls = []
    adapter = SolarMarketIntelligenceWorkflow(
        repo_root=Path(__file__).resolve().parents[1],
        store_factory=lambda: store_calls.append("store"),
        source_snapshot=lambda *args, **kwargs: source_calls.append("source"),
    )
    with pytest.raises(WorkflowStateError, match="workflow must be active"):
        adapter.run(country="GB", run_id="proposed-run")
    assert store_calls == []
    assert source_calls == []


def test_active_workflow_fails_closed_without_warden_policy_before_source_read(tmp_path):
    store_calls = []
    source_calls = []
    workflow = deepcopy(_load_workflow("market-intelligence", repo_root=Path(__file__).resolve().parents[1]))
    workflow["status"] = "active"
    adapter = SolarMarketIntelligenceWorkflow(
        repo_root=tmp_path,
        workflow_loader=lambda _workflow_id: workflow,
        source_snapshot=lambda *args, **kwargs: source_calls.append("source"),
        store_factory=lambda: store_calls.append("store"),
    )
    with pytest.raises(WorkflowStateError, match="WARDEN policy authorization"):
        adapter.run(country="GB", run_id="no-policy")
    assert store_calls == []
    assert source_calls == []


def test_active_workflow_rejects_policy_decision_for_another_tenant(tmp_path):
    workflow = deepcopy(_load_workflow("market-intelligence", repo_root=Path(__file__).resolve().parents[1]))
    workflow["status"] = "active"
    store = FakeStore()
    source_calls = []
    def wrong_tenant_policy(*, tenant_id, purpose, workflow, inputs):
        return {
            "allowed": True,
            "tenant_id": "00000000-0000-0000-0000-000000000001",
            "purpose": purpose,
            "policy_ref": "test://warden/wrong-tenant",
            "authority": "WARDEN",
            "decision_id": "test-decision-wrong-tenant",
        }
    adapter = SolarMarketIntelligenceWorkflow(
        repo_root=tmp_path,
        workflow_loader=lambda _workflow_id: workflow,
        source_snapshot=lambda *args, **kwargs: source_calls.append("source"),
        store_factory=lambda: store,
        policy_authorizer=wrong_tenant_policy,
    )
    with pytest.raises(WorkflowStateError, match="WARDEN policy denied"):
        adapter.run(country="GB", run_id="wrong-tenant")
    assert source_calls == []
    assert store.snapshots == []


def test_active_fixture_completes_read_only_solar_workflow_with_durable_cas(tmp_path):
    workflow = deepcopy(_load_workflow("market-intelligence", repo_root=Path(__file__).resolve().parents[1]))
    workflow["status"] = "active"
    store = FakeStore()
    adapter = SolarMarketIntelligenceWorkflow(
        repo_root=tmp_path,
        workflow_loader=lambda _workflow_id: workflow,
        source_snapshot=source_snapshot,
        store_factory=lambda: store,
        policy_authorizer=allow_policy,
    )
    result = adapter.run(country="GB", run_id="solar-market-test")
    assert result["run"]["state"] == "completed"
    assert result["run"]["workflow_id"] == "market-intelligence"
    assert result["summary"]["validation_passed"] is True
    assert result["summary"]["policy_ref"] == "test://warden/solar-market-intelligence"
    assert result["summary"]["policy_decision_id"] == "test-decision-001"
    policy_evidence = result["run"]["evidence"]["decompose"]
    assert any(item["source_type"] == "governance_policy_decision" for item in policy_evidence)
    assert result["summary"]["canonical_write_observed"] is True
    assert result["recognized_revenue"] is False
    assert result["outbound_sent"] is False
    assert result["payment_mutation"] is False
    assert len(store.snapshots) == 11
    assert [item["state"] for item in store.snapshots[:3]] == ["running", "running", "running"]
    assert [result["run"]["step_states"][step] for step in ("decompose", "gather", "analyse", "validate", "brief")] == ["completed"] * 5


def test_incomplete_solar_source_run_remains_incomplete_in_brief(tmp_path):
    workflow = deepcopy(_load_workflow("market-intelligence", repo_root=Path(__file__).resolve().parents[1]))
    workflow["status"] = "active"
    store = FakeStore()
    payload = source_snapshot("GB", repo_root=tmp_path)
    payload["latest_proof"]["completed"] = False
    payload["latest_proof"]["run_result"] = {"candidates": None, "accepted": None, "errors": None}
    payload["truth"]["verified_source_proof"] = False
    payload["truth"]["canonical_write_observed"] = False
    adapter = SolarMarketIntelligenceWorkflow(
        repo_root=tmp_path,
        workflow_loader=lambda _workflow_id: workflow,
        source_snapshot=lambda *args, **kwargs: payload,
        store_factory=lambda: store,
        policy_authorizer=allow_policy,
    )
    result = adapter.run(country="GB", run_id="solar-market-incomplete")
    assert result["summary"]["latest_run_state"] == "incomplete"
    assert result["summary"]["canonical_write_observed"] is False
