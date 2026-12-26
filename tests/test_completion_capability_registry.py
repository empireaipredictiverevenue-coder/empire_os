from pathlib import Path

from empire_os.completion_capability_registry import (
    WORKSTREAMS,
    build_completion_capability_registry,
)

ROOT = Path(__file__).resolve().parents[1]


def test_registry_covers_full_completion_programme():
    payload = build_completion_capability_registry(ROOT)
    assert payload["workstream_count"] == 31
    keys = {row["key"] for row in payload["workstreams"]}
    for required in {
        "predictive_cloud_quant",
        "marketplace_auction",
        "revenue_exchange",
        "commercial_exchange",
        "digital_twin",
        "capital_allocator",
        "saas_network",
        "revenue_truth",
    }:
        assert required in keys


def test_registry_preserves_checklist_truth_and_live_reconciliation_gate():
    payload = build_completion_capability_registry(ROOT)
    assert payload["checklist"]["total"] >= 591
    assert payload["checklist"]["pending"] > 0
    assert all(row["runtime_reconciliation_required"] is True for row in payload["workstreams"])
    assert all(row["code_presence_is_not_completion"] is True for row in payload["workstreams"])


def test_marketplace_and_bidding_are_first_class():
    payload = build_completion_capability_registry(ROOT)
    row = next(row for row in payload["workstreams"] if row["key"] == "marketplace_auction")
    assert any(path.endswith("marketplace.py") for path in row["module_evidence"])
    assert any(path.endswith("opportunity_auction.py") for path in row["module_evidence"])
    assert row["state"] in {"PARTIAL", "CONNECTED"}


def test_registry_never_grants_consequential_authority():
    payload = build_completion_capability_registry(ROOT)
    authority = payload["authority"]
    assert authority["registry_execution_authority"] == "none"
    assert authority["live_outbound"] == "founder_gate"
    assert authority["binding_terms"] == "founder_gate"
    assert authority["funds_mainnet"] == "founder_gate"
    assert len(WORKSTREAMS) == 31



def test_existing_registry_separates_inventory_from_runtime_connectivity():
    payload = build_completion_capability_registry(ROOT)
    assert payload["runtime_connectivity_independently_verified"] is False
    assert payload["runtime_convergence_counts"]["NEEDS_WIRING"] == len(WORKSTREAMS)
    for row in payload["workstreams"]:
        assert row["state_semantics"] == "CHECKLIST_AND_CODE_INVENTORY_ONLY"
        assessment = row["runtime_convergence"]
        assert assessment["subsystem"] == row["key"]
        assert assessment["state"] == "NEEDS_WIRING"
        assert assessment["evidence"]["runtime_connected"] is None
        assert assessment["execution_authority"] == "none"
        assert assessment["blockers"]



def test_current_commercial_observations_are_consumed_without_inventing_connectivity(tmp_path):
    import json
    from datetime import datetime, timezone

    path = tmp_path / "runtime/commercial_loop/latest.json"
    path.parent.mkdir(parents=True)
    data = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "OBSERVE", "execution_authority": "none",
        "outbound_execution": False, "payment_execution": False,
        "revenue_mutation": False, "allocation_execution": False,
        "model_weight_mutation": False,
        "stages": [
            {"stage": "real_acquisition", "observed": True,
             "evidence_ref": "canonical:prospect_acquisitions"},
            {"stage": "buyer_conversation", "observed": False,
             "evidence_ref": "canonical:outbound_replies:commercial"},
        ],
    }
    path.write_text(json.dumps(data))
    result = build_completion_capability_registry(tmp_path, ROOT / "docs/MASTER_REMAINING_CHECKLIST.md")
    observations = result["commercial_runtime_observations"]
    assert observations["status"] == "CURRENT_OWNER_OBSERVATIONS"
    assert observations["stages_by_workstream"]["buyer_acquisition"][0]["observed"] is True
    assert observations["stages_by_workstream"]["conversation_closer"][0]["observed"] is False
    rows = {row["key"]: row for row in result["workstreams"]}
    assessment = rows["buyer_acquisition"]["runtime_convergence"]
    assert assessment["evidence"]["runtime_ref"].startswith("runtime/commercial_loop/latest.json#")
    assert assessment["evidence"]["runtime_connected"] is None
    assert assessment["state"] == "NEEDS_WIRING"
    assert result["runtime_connectivity_independently_verified"] is False


def test_commercial_observations_reject_stale_future_malformed_and_authorized_snapshots(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from empire_os.completion_capability_registry import _commercial_runtime_evidence

    path = tmp_path / "runtime/commercial_loop/latest.json"
    path.parent.mkdir(parents=True)
    now = datetime.now(timezone.utc)
    base = {
        "generated_at": now.isoformat(), "mode": "OBSERVE", "execution_authority": "none",
        "outbound_execution": False, "payment_execution": False,
        "revenue_mutation": False, "allocation_execution": False, "model_weight_mutation": False,
        "stages": [{"stage": "real_acquisition", "observed": True,
                    "evidence_ref": "canonical:prospect_acquisitions"}],
    }
    for changes in [
        {"generated_at": (now - timedelta(minutes=16)).isoformat()},
        {"generated_at": (now + timedelta(minutes=1)).isoformat()},
        {"payment_execution": True},
        {"stages": base["stages"] * 2},
        {"stages": [dict(base["stages"][0], observed="true")]},
    ]:
        path.write_text(json.dumps(dict(base, **changes)))
        evidence, summary = _commercial_runtime_evidence(tmp_path)
        assert evidence == {}
        assert summary["status"] != "CURRENT_OWNER_OBSERVATIONS"
    path.write_text(json.dumps(dict(base, stages=[dict(base["stages"][0], evidence_ref="unverified")])))
    assert _commercial_runtime_evidence(tmp_path)[0] == {}
    path.unlink()
    assert _commercial_runtime_evidence(tmp_path)[0] == {}


def test_qwen_blueprint_components_are_inventory_mapped_to_existing_workstreams():
    payload = build_completion_capability_registry(ROOT)
    rows = {row["key"]: row for row in payload["workstreams"]}
    assert payload["workstream_count"] == 31

    expected = {
        "control_plane": [
            "empire_os/astra_executive.py",
            "empire_os/departments.py",
            "empire_os/agent_web_runtime.py",
        ],
        "data_cloud": [
            "empire_os/data_brokerage_enterprise_feed.py",
            "empire_os/data_brokerage_source_mining.py",
        ],
        "commercial_exchange": [
            "empire_os/data_brokerage_enterprise_packaging.py",
            "empire_os/data_brokerage_product_catalog.py",
            "empire_os/data_exchange_canonical_rights_docket.py",
        ],
        "experiment_causal": [
            "empire_os/data_brokerage_scientific_evidence.py",
            "empire_os/data_brokerage_scientific_source_contracts.py",
        ],
        "search_intelligence": [
            "empire_os/acquisition_search_jev_bridge.py",
            "empire_os/intent_jev.py",
            "empire_os/jev_strategy.py",
        ],
        "model_agent_intelligence": [
            "empire_os/agi_orchestrator.py",
            "empire_os/agent_collaboration_readiness.py",
            "empire_os/agent_identity_root_adapter.py",
            "empire_os/agent_runtime_identity_evidence.py",
            "empire_os/agent_tool_runtime.py",
        ],
        "intelligence_fabric": [
            "empire_os/intelligence_forge_capsule.py",
            "empire_os/intelligence_forge_predictive_adapter.py",
        ],
        "marketing_media": [
            "empire_os/marketing_agency.py",
        ],
    }
    for key, paths in expected.items():
        evidence = set(rows[key]["module_evidence"])
        for path in paths:
            assert path in evidence, (key, path)
        assert rows[key]["code_presence_is_not_completion"] is True
        assert rows[key]["runtime_reconciliation_required"] is True
