from datetime import datetime, timedelta, timezone

import pytest

from empire_os.data_cloud_cutover_manifest import build_cutover_manifest


def _green():
    proof = {"observed_at": datetime.now(timezone.utc).isoformat(), "proof_scope": "current"}
    result = {
        "health": {
            "canonical_backend": "empiredb",
            "schema_version": "empire.data-cloud-runtime-health.v1",
            "read_only": True,
            "candidate_runtime_healthy": True,
            "pitr_verified": True,
            "backup": {
                "healthy": True,
                "encrypted": True,
                "recent_completed_backup_verified": True,
                "off_node_repository_verified": True,
            },
        },
        "rollback": {"rollback_ready": True},
        "runtime_canary": {"verified": True},
        "tenant": {"verified": True},
        "recovery": {"verified": True},
        "compatibility": {"verified": True},
        "vendor_coupling": {"verified": True},
    }
    for name, receipt in result.items():
        receipt.update(proof)
        if name != "health":
            receipt["canonical_backend"] = "empiredb"
    result["health"].pop("proof_scope")
    return result


def test_manifest_is_technically_ready_but_never_infers_founder_approval():
    g = _green()

    manifest = build_cutover_manifest(
        health=g["health"],
        rollback=g["rollback"],
        runtime_canary=g["runtime_canary"],
        tenant=g["tenant"],
        recovery=g["recovery"],
        compatibility=g["compatibility"],
        vendor_coupling=g["vendor_coupling"],
        founder_approved=False,
    )

    assert manifest["technical_ready_for_founder_approval"] is True
    assert manifest["canonical_cutover_approved"] is False
    assert manifest["production_cutover_ready"] is False
    assert manifest["production_cutover_authority"] is False
    assert manifest["founder_gate"]["status"] == "OPEN"


def test_manifest_fails_closed_when_off_node_backup_is_open():
    g = _green()
    g["health"]["backup"]["off_node_repository_verified"] = False
    g["health"]["pitr_verified"] = False

    manifest = build_cutover_manifest(
        health=g["health"],
        rollback=g["rollback"],
        runtime_canary=g["runtime_canary"],
        tenant=g["tenant"],
        recovery=g["recovery"],
        compatibility=g["compatibility"],
        vendor_coupling=g["vendor_coupling"],
    )

    gates = {row["name"]: row for row in manifest["technical_gates"]}
    assert gates["off_node_backup"]["status"] == "OPEN"
    assert gates["wal_pitr"]["status"] == "OPEN"
    assert manifest["technical_ready_for_founder_approval"] is False


def test_manifest_marks_missing_evidence_unknown():
    manifest = build_cutover_manifest(
        health={},
        rollback={},
        runtime_canary={},
        tenant={},
        recovery={},
        compatibility={},
        vendor_coupling={},
    )

    assert all(
        row["status"] == "UNKNOWN"
        for row in manifest["technical_gates"]
    )
    assert manifest["technical_ready_for_founder_approval"] is False
    assert manifest["production_cutover_authority"] is False



def test_manifest_requires_compatibility_and_vendor_neutrality():
    g = _green()
    g["compatibility"]["verified"] = False
    g["vendor_coupling"]["verified"] = False

    manifest = build_cutover_manifest(
        health=g["health"],
        rollback=g["rollback"],
        runtime_canary=g["runtime_canary"],
        tenant=g["tenant"],
        recovery=g["recovery"],
        compatibility=g["compatibility"],
        vendor_coupling=g["vendor_coupling"],
    )

    gates = {row["name"]: row for row in manifest["technical_gates"]}
    assert gates["compatibility"]["status"] == "OPEN"
    assert gates["vendor_neutrality"]["status"] == "OPEN"
    assert manifest["technical_ready_for_founder_approval"] is False


@pytest.mark.parametrize("metadata", [
    {},
    {"observed_at": "invalid", "proof_scope": "current"},
    {"observed_at": "2020-01-01T00:00:00Z", "proof_scope": "current"},
    {"observed_at": (datetime.now(timezone.utc) + timedelta(days=1)).isoformat(), "proof_scope": "current"},
    {"observed_at": "2026-12-01T00:00:00", "proof_scope": "current"},
])
def test_positive_receipt_requires_fresh_current_proof(metadata):
    g = _green()
    g["rollback"] = {"rollback_ready": True, "canonical_backend": "empiredb", **metadata}
    manifest = build_cutover_manifest(**g)
    gate = next(row for row in manifest["technical_gates"] if row["name"] == "rollback")
    assert gate["status"] == "UNKNOWN"
    assert gate["historical_positive"] is True
    assert manifest["technical_ready_for_founder_approval"] is False


@pytest.mark.parametrize("receipt, gate_name", [
    ("rollback", "rollback"), ("runtime_canary", "runtime_canary"),
    ("tenant", "tenant_isolation"), ("recovery", "recovery_restore"),
    ("compatibility", "compatibility"), ("vendor_coupling", "vendor_neutrality"),
])
@pytest.mark.parametrize("backend, status", [("supabase_legacy", "OPEN"), (None, "UNKNOWN")])
def test_external_receipts_require_matching_backend(receipt, gate_name, backend, status):
    g = _green()
    if backend is None:
        del g[receipt]["canonical_backend"]
    else:
        g[receipt]["canonical_backend"] = backend
    manifest = build_cutover_manifest(**g)
    gate = next(row for row in manifest["technical_gates"] if row["name"] == gate_name)
    assert gate["status"] == status
    assert gate["historical_positive"] is True
    assert manifest["technical_ready_for_founder_approval"] is False
    assert manifest["production_cutover_authority"] is False


def test_genuine_health_v1_and_legacy_pre_cutover_context():
    g = _green()
    g["health"]["canonical_backend"] = "supabase_legacy"
    for name, receipt in g.items():
        if name != "health":
            receipt["canonical_backend"] = "supabase_legacy"
    manifest = build_cutover_manifest(**g)
    gates = {gate["name"]: gate for gate in manifest["technical_gates"]}
    assert gates["candidate_runtime"]["status"] == "GREEN"
    assert gates["local_encrypted_backup"]["status"] == "GREEN"
    assert manifest["canonical_backend"] == "supabase_legacy"
    assert manifest["technical_ready_for_founder_approval"] is True
    assert manifest["production_cutover_ready"] is False
    assert manifest["production_cutover_authority"] is False


def test_conflicting_backend_alias_is_open():
    g = _green()
    g["rollback"]["current_backend"] = "supabase_legacy"
    gate = next(row for row in build_cutover_manifest(**g)["technical_gates"] if row["name"] == "rollback")
    assert gate["status"] == "OPEN"


def test_explicit_scope_mismatch_is_open():
    g = _green()
    g["rollback"]["proof_scope"] = "historical"
    gate = next(row for row in build_cutover_manifest(**g)["technical_gates"] if row["name"] == "rollback")
    assert gate["status"] == "OPEN"
    assert gate["historical_positive"] is True


@pytest.mark.parametrize("fresh, status", [(False, "OPEN"), (None, "UNKNOWN")])
def test_local_backup_requires_fresh_completed_backup(fresh, status):
    g = _green()
    if fresh is None:
        del g["health"]["backup"]["recent_completed_backup_verified"]
    else:
        g["health"]["backup"]["recent_completed_backup_verified"] = fresh
    manifest = build_cutover_manifest(**g)
    gate = next(row for row in manifest["technical_gates"] if row["name"] == "local_encrypted_backup")
    assert gate["status"] == status
    assert manifest["technical_ready_for_founder_approval"] is False
