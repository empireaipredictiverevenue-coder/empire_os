import pytest

from empire_os.completion_capability_registry import WORKSTREAMS
from empire_os.subsystem_convergence import (
    build_subsystem_convergence_report,
    classify_subsystem,
)


def evidence(disposition="CANONICAL"):
    return {
        "architecture": {"disposition": disposition, "ref": "decision:42", "current": True},
        "runtime": {"ref": "observation:42", "current": True, "connected": True,
                    "canonical_backend": "empiredb", "boundaries_verified": True,
                    "authority_verified": True},
    }


def test_connected_requires_explicit_live_proof_and_grants_no_authority():
    result = classify_subsystem("example", evidence())
    assert result["state"] == "CONNECTED"
    assert result["blockers"] == []
    assert result["mode"] == "OBSERVE"
    assert result["execution_authority"] == "none"
    assert result["production_write"] is False
    assert result["next_integration_action"]


@pytest.mark.parametrize("field,value", [
    ("connected", False), ("connected", 1), ("canonical_backend", "supabase"),
    ("boundaries_verified", False), ("authority_verified", None),
    ("current", False), ("ref", "empire_os/example.py"),
])
def test_incomplete_or_invalid_runtime_never_proves_connection(field, value):
    item = evidence()
    item["runtime"][field] = value
    result = classify_subsystem("example", item)
    assert result["state"] == "NEEDS_WIRING"
    assert result["blockers"]
    if field in ("current", "ref"):
        assert result["evidence"]["runtime_connected"] is None


def test_architecture_designation_does_not_prove_runtime():
    item = evidence()
    del item["runtime"]
    result = classify_subsystem("example", item)
    assert result["state"] == "NEEDS_WIRING"
    assert result["evidence"]["runtime_connected"] is None
    assert "runtime_connection_unverified" in result["blockers"]


def test_legacy_is_designation_not_runtime_proof():
    item = {"architecture": evidence("LEGACY")["architecture"]}
    result = classify_subsystem("example", item)
    assert result["state"] == "LEGACY"
    assert result["evidence"]["runtime_connected"] is None
    assert "runtime_reference_required" in result["blockers"]
    assert result["next_integration_action"]
    item["runtime"] = evidence()["runtime"]
    result = classify_subsystem("example", item)
    assert result["state"] == "NEEDS_WIRING"
    assert "architecture_runtime_conflict" in result["blockers"]


def test_retirement_requires_current_disconnection():
    item = evidence("RETIRED")
    assert classify_subsystem("example", item)["state"] == "NEEDS_WIRING"
    item["runtime"] = {"ref": "observation:retired", "current": True, "connected": False}
    result = classify_subsystem("example", item)
    assert result["state"] == "RETIRED"
    assert result["blockers"] == []
    item["runtime"]["boundaries_verified"] = True
    assert "runtime_evidence_conflict" in classify_subsystem("example", item)["blockers"]
    del item["runtime"]["boundaries_verified"]
    item["runtime"]["current"] = False
    assert classify_subsystem("example", item)["state"] == "NEEDS_WIRING"


def test_conflict_and_malformed_evidence_fail_closed():
    item = evidence()
    item["runtime"]["connected"] = False
    result = classify_subsystem("example", item)
    assert "runtime_evidence_conflict" in result["blockers"]
    assert result["state"] == "NEEDS_WIRING"
    item = evidence("LEGACY")
    item["runtime"] = "invalid"
    result = classify_subsystem("example", item)
    assert result["state"] == "NEEDS_WIRING"
    assert "runtime_evidence_malformed" in result["blockers"]
    item["runtime"] = {"ref": "observation:old", "current": False, "connected": True}
    assert classify_subsystem("example", item)["state"] == "NEEDS_WIRING"
    assert classify_subsystem("example", [])["state"] == "NEEDS_WIRING"


def test_registry_coverage_unknown_and_extras():
    report = build_subsystem_convergence_report({"extra": evidence()})
    rows = {row["subsystem"]: row for row in report["subsystems"]}
    assert set(rows) == {spec.key for spec in WORKSTREAMS} | {"extra"}
    assert rows["extra"]["state"] == "CONNECTED"
    for spec in WORKSTREAMS:
        assert rows[spec.key]["state"] == "NEEDS_WIRING"
        assert rows[spec.key]["evidence"]["runtime_connected"] is None
        assert rows[spec.key]["name"] == spec.name
        assert rows[spec.key]["owner"] == spec.owner
    assert sum(report["counts"].values()) == len(rows)
    with pytest.raises(ValueError):
        build_subsystem_convergence_report({" extra ": {}})
