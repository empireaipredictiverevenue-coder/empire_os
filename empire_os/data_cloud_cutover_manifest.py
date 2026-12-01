"""Fail-closed EmpireDB cutover manifest.

Aggregates already-produced evidence only. It never mutates infrastructure,
changes EMPIRE_DATA_BACKEND, infers founder approval, or grants cutover
authority.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Mapping


ROOT = Path("/srv/empire_os")
HEALTH = ROOT / "runtime/data_cloud/health_latest.json"
ROLLBACK = ROOT / "runtime/data_cloud/rollback_readiness_latest.json"
RUNTIME_CANARY = ROOT / "runtime/data_cloud/runtime_canary_latest.json"
TENANT = ROOT / "runtime/data_cloud/tenant_isolation_latest.json"
RECOVERY = ROOT / "runtime/data_cloud/recovery_proof_latest.json"
COMPATIBILITY = ROOT / "runtime/data_cloud/compatibility_latest.json"
VENDOR_COUPLING = ROOT / "runtime/data_cloud/vendor_coupling_latest.json"


def _read(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _gate(
    name: str,
    value: bool | None,
    evidence: str,
    receipt: Mapping[str, Any] | None = None,
    now: datetime | None = None,
    observed_backend: str | None = None,
    health_receipt: bool = False,
) -> dict[str, Any]:
    historical_positive = value is True
    if value is True and receipt is not None:
        value = _current_proof(receipt, now, observed_backend, health_receipt)
    status = "GREEN" if value is True else "OPEN" if value is False else "UNKNOWN"
    return {
        "name": name,
        "status": status,
        "verified": value is True,
        "evidence": evidence,
        "historical_positive": historical_positive,
    }


def _boolean(value: Any) -> bool | None:
    return value if isinstance(value, bool) else None


def _current_proof(
    receipt: Mapping[str, Any], now: datetime | None,
    observed_backend: str | None, health_receipt: bool,
) -> bool | None:
    known_backends = ("empiredb", "supabase_legacy")
    if observed_backend not in known_backends:
        return None
    if health_receipt:
        if (receipt.get("schema_version") != "empire.data-cloud-runtime-health.v1"
                or receipt.get("read_only") is not True):
            return None
        if "proof_scope" in receipt and receipt["proof_scope"] != "current":
            return False if isinstance(receipt["proof_scope"], str) else None
    else:
        # All supplied backend claims must agree; aliases occur in existing receipts.
        claims = [receipt[key] for key in (
            "canonical_backend", "current_backend", "canonical_backend_before",
            "canonical_backend_after",
        ) if key in receipt]
        if any(isinstance(claim, str) and claim in known_backends
               and claim != observed_backend for claim in claims):
            return False
        if not claims or any(claim not in known_backends for claim in claims):
            return None
        if "candidate_backend" in receipt and receipt["candidate_backend"] != "empiredb":
            return False
        if receipt.get("proof_scope") != "current":
            return False if isinstance(receipt.get("proof_scope"), str) else None
    observed = receipt.get("observed_at")
    if not isinstance(observed, str):
        return None
    try:
        timestamp = datetime.fromisoformat(observed.replace("Z", "+00:00"))
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            return None
        age = (now or datetime.now(timezone.utc)) - timestamp
    except (ValueError, TypeError, OverflowError):
        return None
    return True if timedelta(0) <= age <= timedelta(hours=24) else None


def build_cutover_manifest(
    *,
    health: Mapping[str, Any],
    rollback: Mapping[str, Any],
    runtime_canary: Mapping[str, Any],
    tenant: Mapping[str, Any],
    recovery: Mapping[str, Any],
    compatibility: Mapping[str, Any],
    vendor_coupling: Mapping[str, Any],
    founder_approved: bool = False,
    now: datetime | None = None,
) -> dict[str, Any]:
    observed_backend = health.get("canonical_backend")
    backup = health.get("backup")
    backup = backup if isinstance(backup, Mapping) else {}

    gates = [
        _gate(
            "candidate_runtime",
            _boolean(health.get("candidate_runtime_healthy")) if health else None,
            "runtime/data_cloud/health_latest.json",
            health, now, observed_backend, True,
        ),
        _gate(
            "local_encrypted_backup",
            (
                False if False in (
                    _boolean(backup.get("healthy")),
                    _boolean(backup.get("encrypted")),
                    _boolean(backup.get("recent_completed_backup_verified")),
                ) else True if all(
                    _boolean(backup.get(key)) is True for key in (
                        "healthy", "encrypted", "recent_completed_backup_verified"
                    )
                ) else None
            ) if backup else None,
            "runtime/data_cloud/health_latest.json",
            health, now, observed_backend, True,
        ),
        _gate(
            "off_node_backup",
            _boolean(backup.get("off_node_repository_verified"))
            if backup else None,
            "runtime/data_cloud/health_latest.json",
            health, now, observed_backend, True,
        ),
        _gate(
            "wal_pitr",
            _boolean(health.get("pitr_verified"))
            if health else None,
            "runtime/data_cloud/health_latest.json",
            health, now, observed_backend, True,
        ),
        _gate(
            "rollback",
            _boolean(rollback.get("rollback_ready"))
            if rollback else None,
            "runtime/data_cloud/rollback_readiness_latest.json",
            rollback, now, observed_backend,
        ),
        _gate(
            "runtime_canary",
            _boolean(runtime_canary.get("verified"))
            if runtime_canary else None,
            "runtime/data_cloud/runtime_canary_latest.json",
            runtime_canary, now, observed_backend,
        ),
        _gate(
            "tenant_isolation",
            _boolean(tenant.get("verified"))
            if tenant else None,
            "runtime/data_cloud/tenant_isolation_latest.json",
            tenant, now, observed_backend,
        ),
        _gate(
            "recovery_restore",
            _boolean(recovery.get("verified"))
            if recovery else None,
            "runtime/data_cloud/recovery_proof_latest.json",
            recovery, now, observed_backend,
        ),
        _gate(
            "compatibility",
            _boolean(compatibility.get("verified"))
            if compatibility else None,
            "runtime/data_cloud/compatibility_latest.json",
            compatibility, now, observed_backend,
        ),
        _gate(
            "vendor_neutrality",
            _boolean(vendor_coupling.get("verified"))
            if vendor_coupling else None,
            "runtime/data_cloud/vendor_coupling_latest.json",
            vendor_coupling, now, observed_backend,
        ),
    ]

    technical_ready = all(gate["verified"] for gate in gates)
    founder_gate = _gate(
        "founder_cutover_approval",
        True if founder_approved else False,
        "external_explicit_founder_approval",
    )

    return {
        "schema_version": "empire.data-cloud-cutover-manifest.v1",
        "canonical_backend": health.get("canonical_backend") if health else None,
        "technical_gates": gates,
        "technical_ready_for_founder_approval": technical_ready,
        "founder_gate": founder_gate,
        "canonical_cutover_approved": bool(founder_approved),
        "production_cutover_ready": bool(technical_ready and founder_approved),
        "production_cutover_authority": False,
        "authority": {
            "backend_change": False,
            "database_mutation": False,
            "service_restart": False,
            "fund_movement": False,
            "founder_approval_inferred": False,
        },
    }


def main() -> int:
    manifest = build_cutover_manifest(
        health=_read(HEALTH),
        rollback=_read(ROLLBACK),
        runtime_canary=_read(RUNTIME_CANARY),
        tenant=_read(TENANT),
        recovery=_read(RECOVERY),
        compatibility=_read(COMPATIBILITY),
        vendor_coupling=_read(VENDOR_COUPLING),
        founder_approved=False,
    )
    print(json.dumps(manifest, indent=2, sort_keys=True))
    return 0 if manifest["technical_ready_for_founder_approval"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
