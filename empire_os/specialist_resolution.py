"""Owner-backed specialist resolution for ATHENA planning previews.

Composes existing canonical owners without creating a new registry or
workforce:

- Empire SkillForge digest-pinned advisory skills
  (``skill_trust``, ``skill_review``, ``config/skill_trust_registry.json``);
- Agent & Tool Execution Plane declared worker policy
  (``agent_execution_plane.default_worker_registry``).

Only exact identifiers resolve: ``skillforge:<skill-name>``, an exact approved
SkillForge skill name, ``worker:<worker-key>`` or an exact execution-plane
worker key. Unknown values fail closed with ``NOT_RESOLVED``.

A resolved SkillForge record is advisory instruction approval only. A resolved
execution-plane worker is a declared policy record only. Neither proves an
authenticated runtime agent identity or a WARDEN/Governor capability grant.
``specialist_availability_authenticated`` and ``agent_identity_authenticated``
therefore stay false and ``execution_authority`` stays ``none``.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Mapping, Sequence

from empire_os.agent_execution_plane import default_worker_registry
from empire_os.skill_exchange import SAFE_NAME
from empire_os.skill_review import review_local_skill
from empire_os.skill_trust import (
    SkillTrustError,
    is_vetted_external_advisory_skill,
    load_pinned_skill,
    read_trust_registry,
)


SCHEMA_VERSION = "athena.specialist_resolution.v1"
SKILLFORGE_SCHEMA_VERSION = "empire.skill_trust.v1"
EXECUTION_PLANE_SCHEMA_VERSION = "empire.agent-tool-execution-plane.v1"
SKILLS_ROOT = (
    Path(__file__).resolve().parent / "skills_library" / "skills"
)
TRUST_REGISTRY_PATH = (
    Path(__file__).resolve().parent.parent
    / "config"
    / "skill_trust_registry.json"
)

MAX_DISCIPLINES = 100
MAX_IDENTIFIER = 256
RESOLUTION_SOURCES = ("skillforge", "agent_tool_execution_plane")


def _text(value: Any, field: str, *, max_length: int = MAX_IDENTIFIER) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field}_invalid")
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{field}_required")
    if len(cleaned) > max_length:
        raise ValueError(f"{field}_too_long")
    return cleaned


def _not_resolved(
    discipline: str,
    reason: str,
    *,
    source: str | None = None,
    detail: str | None = None,
) -> dict[str, Any]:
    return {
        "discipline": discipline,
        "resolution_status": "NOT_RESOLVED",
        "resolution_source": source,
        "resolution_kind": None,
        "owner": None,
        "owner_record_verified": False,
        "evidence_ref": None,
        "agent_identity_authenticated": False,
        "available_as_runtime_agent": False,
        "execution_authority": "none",
        "reason": reason,
        "verification_detail": detail,
        "record": None,
    }


def _read_registry(
    path: Path,
) -> tuple[dict[str, Any] | None, str | None]:
    try:
        registry = read_trust_registry(path)
    except SkillTrustError:
        return None, "skillforge_trust_registry_unavailable"
    if registry.get("schema_version") != SKILLFORGE_SCHEMA_VERSION:
        return None, "skillforge_trust_registry_schema_invalid"
    approved = registry.get("approved_skills")
    if not isinstance(approved, dict):
        return None, "skillforge_trust_registry_schema_invalid"
    return registry, None


def _resolve_skillforge(
    discipline: str,
    skill_name: str,
    *,
    skills_root: Path,
    registry: dict[str, Any] | None,
    registry_error: str | None,
) -> dict[str, Any]:
    if registry is None:
        return _not_resolved(
            discipline, registry_error or "skillforge_trust_registry_unavailable",
            source="skillforge",
        )
    if SAFE_NAME.fullmatch(skill_name) is None:
        return _not_resolved(
            discipline, "skillforge_skill_name_invalid", source="skillforge"
        )
    record = registry.get("approved_skills", {}).get(skill_name)
    if not isinstance(record, Mapping):
        return _not_resolved(
            discipline, "skillforge_skill_not_approved", source="skillforge"
        )
    if (
        record.get("status") != "approved"
        or record.get("trust_scope") != "advisory_instruction_only"
        or record.get("external_execution_authority") != "none"
    ):
        return _not_resolved(
            discipline, "skillforge_skill_scope_not_advisory_only",
            source="skillforge",
        )
    if (
        not skill_name.startswith("empire-")
        and not is_vetted_external_advisory_skill(
            skill_name, dict(record), root=skills_root
        )
    ):
        return _not_resolved(
            discipline, "skillforge_external_skill_not_vetted", source="skillforge"
        )
    review = review_local_skill(skill_name, root=skills_root)
    if review.get("status") == "blocked":
        return _not_resolved(
            discipline, "skillforge_skill_static_review_blocked",
            source="skillforge",
        )
    try:
        loaded = load_pinned_skill(
            skill_name, root=skills_root, registry=registry
        )
    except SkillTrustError as exc:
        return _not_resolved(
            discipline,
            "skillforge_skill_not_approved_or_digest_mismatch",
            source="skillforge",
            detail=str(exc),
        )
    if (
        loaded.get("execution_authority") != "none"
        or loaded.get("scripts_executed") is not False
    ):
        return _not_resolved(
            discipline, "skillforge_skill_contract_invalid", source="skillforge"
        )
    digest = loaded.get("sha256")
    if (
        not isinstance(digest, str)
        or len(digest) != 64
        or digest != record.get("sha256")
    ):
        return _not_resolved(
            discipline, "skillforge_skill_digest_record_mismatch",
            source="skillforge",
        )
    return {
        "discipline": discipline,
        "resolution_status": "RESOLVED",
        "resolution_source": "skillforge",
        "resolution_kind": "SKILLFORGE_APPROVED_PINNED_ADVISORY_INSTRUCTION",
        "owner": "empire_skillforge",
        "owner_record_verified": True,
        "evidence_ref": f"skillforge:approved:{skill_name}:sha256:{digest}",
        "agent_identity_authenticated": False,
        "available_as_runtime_agent": False,
        "operational_availability": (
            "ADVISORY_INSTRUCTION_ONLY_NOT_A_RUNTIME_AGENT"
        ),
        "advisory_instruction_only": True,
        "execution_authority": "none",
        "reason": None,
        "verification_detail": None,
        "record": {
            "schema_version": SKILLFORGE_SCHEMA_VERSION,
            "skill_name": skill_name,
            "sha256": digest,
            "status": "approved",
            "trust_scope": "advisory_instruction_only",
            "external_execution_authority": "none",
            "static_review_status": review.get("status"),
            "scripts_executed": False,
        },
    }


def _resolve_worker(
    discipline: str,
    worker_key: str,
    *,
    registry: Sequence[Any],
) -> dict[str, Any]:
    workers = {worker.key: worker for worker in registry}
    worker = workers.get(worker_key)
    if worker is None:
        return _not_resolved(
            discipline,
            "worker_not_in_execution_plane_registry",
            source="agent_tool_execution_plane",
        )
    return {
        "discipline": discipline,
        "resolution_status": "RESOLVED",
        "resolution_source": "agent_tool_execution_plane",
        "resolution_kind": "EXECUTION_PLANE_DECLARED_WORKER",
        "owner": "agent_tool_execution_plane",
        "owner_record_verified": True,
        "evidence_ref": f"execution_plane:worker:{worker.key}:v1",
        "agent_identity_authenticated": False,
        "available_as_runtime_agent": False,
        "operational_availability": (
            "POLICY_DECLARED_WORKER_NOT_RUNTIME_AUTHENTICATED"
        ),
        "advisory_instruction_only": False,
        "execution_authority": "none",
        "reason": None,
        "verification_detail": None,
        "record": {
            "schema_version": EXECUTION_PLANE_SCHEMA_VERSION,
            "worker_key": worker.key,
            "name": worker.name,
            "kind": worker.kind,
            "capabilities": list(worker.capabilities),
            "max_authority": worker.max_authority,
            "isolation": worker.isolation,
            "mutates_repo": worker.mutates_repo,
            "production_deploy": worker.production_deploy,
        },
    }


def resolve_specialist_disciplines(
    disciplines: Sequence[str],
    *,
    worker_registry: Sequence[Any] | None = None,
    skills_root: str | Path | None = None,
    trust_registry_path: str | Path | None = None,
) -> dict[str, Any]:
    """Resolve exact specialist identifiers against existing owner records."""
    if isinstance(disciplines, (str, bytes)) or not isinstance(
        disciplines, Sequence
    ):
        raise ValueError("disciplines_must_be_a_sequence")
    if not disciplines:
        raise ValueError("disciplines_required")
    if len(disciplines) > MAX_DISCIPLINES:
        raise ValueError("disciplines_limit_exceeded")

    cleaned: list[str] = []
    seen: set[str] = set()
    for item in disciplines:
        discipline = _text(item, "specialist_discipline")
        key = discipline.casefold()
        if key in seen:
            raise ValueError("duplicate_specialist_discipline")
        seen.add(key)
        cleaned.append(discipline)

    root = Path(skills_root).resolve() if skills_root is not None else SKILLS_ROOT
    registry_path = (
        Path(trust_registry_path)
        if trust_registry_path is not None
        else TRUST_REGISTRY_PATH
    )
    skill_registry, registry_error = _read_registry(registry_path)
    workers = tuple(
        worker_registry
        if worker_registry is not None
        else default_worker_registry()
    )
    worker_keys = {worker.key for worker in workers}
    approved_skills = (
        skill_registry.get("approved_skills", {})
        if isinstance(skill_registry, Mapping)
        else {}
    )

    entries: list[dict[str, Any]] = []
    for discipline in cleaned:
        if discipline.startswith("skillforge:"):
            skill_name = discipline.removeprefix("skillforge:").strip()
            entries.append(
                _resolve_skillforge(
                    discipline, skill_name, skills_root=root,
                    registry=skill_registry, registry_error=registry_error,
                )
            )
        elif discipline.startswith("worker:"):
            worker_key = discipline.removeprefix("worker:").strip()
            entries.append(
                _resolve_worker(discipline, worker_key, registry=workers)
            )
        elif ":" in discipline:
            entries.append(
                _not_resolved(
                    discipline, "unsupported_specialist_identifier_prefix"
                )
            )
        elif discipline in worker_keys:
            entries.append(
                _resolve_worker(discipline, discipline, registry=workers)
            )
        elif (
            isinstance(approved_skills, Mapping)
            and discipline in approved_skills
        ):
            entries.append(
                _resolve_skillforge(
                    discipline, discipline, skills_root=root,
                    registry=skill_registry, registry_error=registry_error,
                )
            )
        elif discipline.startswith("empire-"):
            entries.append(
                _resolve_skillforge(
                    discipline, discipline, skills_root=root,
                    registry=skill_registry, registry_error=registry_error,
                )
            )
        else:
            entries.append(
                _not_resolved(
                    discipline, "not_in_approved_owner_registries"
                )
            )

    resolved_count = sum(
        entry["resolution_status"] == "RESOLVED" for entry in entries
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "specialists": entries,
        "specialist_count": len(entries),
        "resolved_count": resolved_count,
        "unresolved_count": len(entries) - resolved_count,
        "specialist_availability_authenticated": False,
        "agent_identity_authenticated_count": 0,
        "owners_composed": [
            "empire_skillforge",
            "agent_tool_execution_plane",
        ],
        "authentication_gap": (
            "AgentOS authenticated worker identity and WARDEN/Governor "
            "capability grants are not connected"
        ),
        "execution_authority": "none",
        "execution_performed": False,
        "external_actions_performed": False,
        "scripts_executed": False,
        "skill_instructions_loaded": False,
        "persistence_performed": False,
    }

