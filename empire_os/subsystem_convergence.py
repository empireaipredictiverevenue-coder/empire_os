"""Read-only Autonomous Business Loop subsystem convergence classifier.

Architecture delta (Control Fabric / Astra, engineering owner):
    supplied architecture + runtime evidence -> classifier -> Founder read report
The existing completion registry supplies inventory only, never connectivity.
Inputs are caller-attested snapshots scoped to one subsystem and deployment;
the caller must reconcile freshness and provenance before setting ``current``.
Architecture records contain disposition (CANONICAL/LEGACY/RETIRED), ref and
current=True. Runtime records contain ref, current=True, connected (bool), and
for canonical connections, canonical_backend='empiredb', boundaries_verified
and authority_verified (both True). Boundaries cover the contracted upstream
and downstream loop handoffs; authority verification covers Control Fabric.
References identify actual decisions/observations, not simply module paths.

Outputs are INFERRED assessments, not independently verified production truth.
Missing, malformed or conflicting evidence fails closed to NEEDS_WIRING.
No persistence, IO, retries, scheduling, tenant discovery or external actions;
callers must supply tenant-scoped evidence where applicable. Authority is
OBSERVE with no execution permission, including for CONNECTED subsystems.
Focused tests verify decisions and authority invariants. Rollback: remove this
read surface. Live verification and checklist completion remain separate gates.
Operational value: expose remaining loop handoffs without inventing readiness.
"""
from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from empire_os.completion_capability_registry import WORKSTREAMS


STATES = ("CONNECTED", "NEEDS_WIRING", "LEGACY", "RETIRED")


def _record(value: Any) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _reference(record: Mapping[str, Any]) -> str | None:
    ref = record.get("ref")
    if not isinstance(ref, str) or not ref.strip():
        return None
    ref = ref.strip()
    # A source file path is inventory, not a decision or observation.
    if ref.endswith((".py", ".pyc")):
        return None
    return ref


def classify_subsystem(
    subsystem: str, evidence: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Assess supplied evidence without reading files or invoking the subsystem.

LEGACY requires a current explicit architectural designation. RETIRED also
requires current runtime evidence of disconnection. Neither is inferred from
absence, filenames, age, test results or backend names. Unknowns retain None
in the evidence summary; NEEDS_WIRING does not assert a proven wiring defect.
"""
    if not isinstance(subsystem, str) or not subsystem.strip():
        raise ValueError("subsystem must be a non-empty identifier")
    ev = _record(evidence)
    architecture = _record(ev.get("architecture"))
    runtime = _record(ev.get("runtime"))
    blockers: list[str] = []
    if evidence is not None and not isinstance(evidence, Mapping):
        blockers.append("evidence_malformed")
    for name in ("architecture", "runtime"):
        if name in ev and not isinstance(ev[name], Mapping):
            blockers.append(f"{name}_evidence_malformed")
    for name, record in (("architecture", architecture), ("runtime", runtime)):
        if not _reference(record):
            blockers.append(f"{name}_reference_required")
        if record.get("current") is not True:
            blockers.append(f"{name}_current_evidence_required")

    for field in ("connected", "boundaries_verified", "authority_verified"):
        if field in runtime and type(runtime[field]) is not bool:
            blockers.append(f"runtime_{field}_malformed")
    if "canonical_backend" in runtime and (
        not isinstance(runtime["canonical_backend"], str)
        or not runtime["canonical_backend"].strip()
    ):
        blockers.append("runtime_canonical_backend_malformed")

    disposition = architecture.get("disposition")
    if disposition not in ("CANONICAL", "LEGACY", "RETIRED"):
        blockers.append("explicit_architecture_disposition_required")
    connected = runtime.get("connected")
    if type(connected) is not bool:
        connected = None
    state = "NEEDS_WIRING"
    architecture_valid = not any(b.startswith("architecture_") for b in blockers)
    runtime_valid = bool(_reference(runtime)) and runtime.get("current") is True
    if disposition == "LEGACY" and architecture_valid:
        # A legacy designation alone is meaningful, but a complete current
        # canonical connection claim contradicts that designation.
        if (runtime_valid and connected is True
                and runtime.get("canonical_backend") == "empiredb"
                and runtime.get("boundaries_verified") is True
                and runtime.get("authority_verified") is True):
            blockers.append("architecture_runtime_conflict")
        elif (not any(b.endswith("_malformed") for b in blockers)
              and ("runtime" not in ev or runtime_valid)):
            state = "LEGACY"
    elif disposition == "RETIRED":
        if runtime_valid and connected is False and (
            runtime.get("boundaries_verified") is True
            or runtime.get("authority_verified") is True
        ):
            blockers.append("runtime_evidence_conflict")
        if connected is not False:
            blockers.append("retirement_runtime_disconnection_required")
        if not blockers:
            state = "RETIRED"
    elif disposition == "CANONICAL":
        if runtime_valid and connected is False and (
            runtime.get("boundaries_verified") is True
            or runtime.get("authority_verified") is True
        ):
            blockers.append("runtime_evidence_conflict")
        if connected is not True:
            blockers.append("runtime_connection_unverified")
        if runtime.get("canonical_backend") != "empiredb":
            blockers.append("canonical_empiredb_path_unverified")
        for field in ("boundaries_verified", "authority_verified"):
            if runtime.get(field) is not True:
                blockers.append(f"{field}_required")
        if not blockers:
            state = "CONNECTED"

    actions = {
        "CONNECTED": "Maintain current runtime and handoff evidence; monitor for drift.",
        "NEEDS_WIRING": "Reconcile listed evidence gaps/conflicts against the architecture contract before proposing wiring.",
        "LEGACY": "Review a canonical replacement and remaining consumers; do not promote the legacy path.",
        "RETIRED": "Keep excluded from the active loop; retain retirement evidence.",
    }
    return {
        "subsystem": subsystem.strip(),
        "state": state,
        "blockers": blockers,
        "next_integration_action": actions[state],
        "evidence_class": "INFERRED",
        "evidence": {
            "architecture_ref": _reference(architecture),
            "runtime_ref": _reference(runtime),
            "runtime_connected": connected if runtime_valid else None,
        },
        "mode": "OBSERVE",
        "execution_authority": "none",
        "production_write": False,
    }


def build_subsystem_convergence_report(
    evidence: Mapping[str, Mapping[str, Any]] | None = None,
) -> dict[str, Any]:
    """Classify every registry subsystem plus explicitly supplied extra systems.

No default production claims are seeded. Registry module patterns and states
are intentionally unused; missing evidence remains a visible integration gap.
"""
    if evidence is not None and not isinstance(evidence, Mapping):
        raise ValueError("evidence must be a mapping")
    supplied = dict(evidence or {})
    if any(not isinstance(key, str) or not key.strip() or key != key.strip() for key in supplied):
        raise ValueError("subsystem keys must be non-empty strings")
    specs = {spec.key: spec for spec in WORKSTREAMS}
    rows = []
    for key in sorted(specs.keys() | supplied.keys()):
        row = classify_subsystem(key, supplied.get(key))
        spec = specs.get(key)
        row.update(name=spec.name if spec else key, owner=spec.owner if spec else None)
        rows.append(row)
    return {
        "schema_version": "subsystem_convergence.v1",
        "mode": "OBSERVE",
        "execution_authority": "none",
        "production_write": False,
        "canonical_backend": "empiredb",
        "subsystems": rows,
        "counts": {state: sum(row["state"] == state for row in rows) for state in STATES},
    }
