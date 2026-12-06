"""Private prompt-to-app proposal adapter for Predictive Cloud.

This module validates a bounded AppSpec, obtains the real Empire DesignOS
brief, and submits a scoped plan through the existing Execution Plane. It
does not execute, persist, deploy, publish, or otherwise operate the app.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import importlib.util
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Mapping, Sequence

from empire_os.execution_plane_dispatcher import (
    ExecutionRequest,
    dispatch_execution_request,
)

APP_SPEC_VERSION = 1
_DESIGN_BRIEF_CONTRACT = {
    "schema_version": "empire.design.brief.v1",
    "surface": "crm",
    "scope": "empire",
    "brand_id": "empire-ai",
    "tenant_id": "empire-core",
    "mode": "OBSERVE",
    "public_publish_authorized": False,
    "execution_authority": "none",
}
_APP_ID = re.compile(r"[a-z][a-z0-9-]{1,47}\Z")
_SPEC_KEYS = frozenset({
    "version", "app_id", "name", "brief", "source_ref", "evidence_refs",
    "claim_verification_complete", "brand_id", "tenant_id", "scope",
    "design_brief",
})
_MAX_DESIGN_BRIEF_BYTES = 16_384


@dataclass(frozen=True)
class AppSpec:
    version: int
    app_id: str
    name: str
    brief: str
    source_ref: str
    evidence_refs: tuple[str, ...]
    claim_verification_complete: bool
    brand_id: str
    tenant_id: str
    scope: str
    design_brief: Mapping[str, Any]

    def as_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["evidence_refs"] = list(self.evidence_refs)
        value["design_brief"] = dict(self.design_brief)
        return value


def _text(value: Any, label: str, minimum: int, maximum: int) -> str:
    if not isinstance(value, str) or not minimum <= len(value.strip()) <= maximum:
        raise ValueError(f"invalid_{label}")
    return value.strip()


def parse_app_spec(value: Mapping[str, Any] | str) -> AppSpec:
    """Strictly parse an AppSpec v1 mapping (or its JSON representation)."""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except json.JSONDecodeError as exc:
            raise ValueError("invalid_app_spec_json") from exc
    if not isinstance(value, Mapping):
        raise ValueError("app_spec_must_be_mapping")
    if set(value) - _SPEC_KEYS:
        raise ValueError("unknown_app_spec_keys")
    if type(value.get("version")) is not int or value.get("version") != APP_SPEC_VERSION:
        raise ValueError("unsupported_app_spec_version")
    app_id = value.get("app_id")
    if not isinstance(app_id, str) or not _APP_ID.fullmatch(app_id):
        raise ValueError("invalid_app_id")
    name = _text(value.get("name"), "name", 2, 80)
    brief = _text(value.get("brief"), "brief", 1, 4000)
    source_ref = value.get("source_ref")
    if (not isinstance(source_ref, str) or len(source_ref) > 512 or
            not source_ref.startswith("founder_approval:") or
            not source_ref[len("founder_approval:"):].strip()):
        raise ValueError("invalid_source_ref")
    refs = value.get("evidence_refs")
    if (not isinstance(refs, Sequence) or isinstance(refs, (str, bytes)) or
            not 1 <= len(refs) <= 16 or
            any(not isinstance(x, str) or not x.strip() or len(x) > 512 for x in refs)):
        raise ValueError("invalid_evidence_refs")
    refs = tuple(x.strip() for x in refs)
    if len(set(refs)) != len(refs) or sum(map(len, refs)) > 4096:
        raise ValueError("invalid_evidence_refs")
    if source_ref not in refs:
        raise ValueError("source_ref_missing_from_evidence")
    if value.get("claim_verification_complete") is not True:
        raise ValueError("claim_verification_incomplete")
    if (value.get("brand_id"), value.get("tenant_id"), value.get("scope")) != ("empire-ai", "empire-core", "empire"):
        raise ValueError("app_spec_identity_mismatch")
    design = value.get("design_brief")
    if not isinstance(design, Mapping):
        raise ValueError("design_brief_required")
    try:
        serialized_design = json.dumps(
            design, sort_keys=True, ensure_ascii=False, allow_nan=False,
        )
        design_bytes = serialized_design.encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError, RecursionError) as exc:
        raise ValueError("invalid_design_brief_serialization") from exc
    if len(design_bytes) > _MAX_DESIGN_BRIEF_BYTES:
        raise ValueError("design_brief_too_large")
    if any(design.get(key) != expected or type(design.get(key)) is not type(expected)
           for key, expected in _DESIGN_BRIEF_CONTRACT.items()):
        raise ValueError("design_brief_authority_or_identity_invalid")
    return AppSpec(APP_SPEC_VERSION, app_id, name, brief, source_ref, refs, True,
                   "empire-ai", "empire-core", "empire", dict(design))


def _designos(repo_root: Path):
    """Load DesignOS from the explicitly supplied repository checkout."""
    root = Path(repo_root).resolve()
    if not root.is_dir():
        raise ValueError("designos_repo_root_invalid")
    try:
        result = subprocess.run(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            check=True, capture_output=True, text=True, timeout=5,
        )
    except (OSError, subprocess.CalledProcessError) as exc:
        raise ValueError("designos_repo_root_not_worktree") from exc
    if Path(result.stdout.strip()).resolve() != root:
        raise ValueError("designos_repo_root_not_worktree")
    module_path = root / "empire_os" / "design_studio.py"
    profile_path = root / "config" / "design_studio" / "empire_ai.json"
    for path, error in ((module_path, "designos_module_missing"),
                        (profile_path, "designos_profile_missing")):
        if path.is_symlink() or not path.is_file():
            raise ValueError(error)
        if not path.resolve().is_relative_to(root):
            raise ValueError(error)
    if not module_path.is_file():
        raise ValueError("designos_module_missing")
    spec = importlib.util.spec_from_file_location(
        "_predictive_cloud_design_studio", module_path,
    )
    if spec is None or spec.loader is None:
        raise ValueError("designos_module_unavailable")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def app_spec_from_brief(
    brief: str, *, app_id: str, source_ref: str,
    evidence_refs: Sequence[str], claim_verification_complete: bool,
    repo_root: str | Path, name: str,
) -> AppSpec:
    # Validate all caller-controlled fields before importing or invoking DesignOS.
    parse_app_spec({
        "version": APP_SPEC_VERSION, "app_id": app_id, "name": name,
        "brief": brief, "source_ref": source_ref,
        "evidence_refs": evidence_refs,
        "claim_verification_complete": claim_verification_complete,
        "brand_id": "empire-ai", "tenant_id": "empire-core", "scope": "empire",
        "design_brief": dict(_DESIGN_BRIEF_CONTRACT),
    })
    root = Path(repo_root).resolve()
    designos = _designos(root)
    profile = designos.load_profile(root / "config/design_studio/empire_ai.json")
    identity = designos.validate_profile(profile)
    if (identity.get("brand_id"), identity.get("tenant_id"), identity.get("scope")) != (
            "empire-ai", "empire-core", "empire"):
        raise ValueError("design_profile_identity_mismatch")
    if "crm" not in identity.get("permitted_surfaces", ()):
        raise ValueError("design_profile_surface_not_permitted")
    if claim_verification_complete is not True:
        raise ValueError("claim_verification_incomplete")
    content = {
        "claim_verification_complete": True,
        "content_id": app_id,
        "topic": name,
        "brief": brief.strip(),
        "audience": "Empire AI internal operators",
        "evidence_refs": list(evidence_refs),
    }
    design = designos.design_brief(content, profile, surface="crm")
    if not isinstance(design, Mapping) or any(
            design.get(key) != expected or type(design.get(key)) is not type(expected)
            for key, expected in _DESIGN_BRIEF_CONTRACT.items()):
        raise ValueError("design_brief_authority_or_identity_invalid")
    return parse_app_spec({
        "version": APP_SPEC_VERSION, "app_id": app_id, "name": name,
        "brief": brief, "source_ref": source_ref,
        "evidence_refs": list(evidence_refs),
        "claim_verification_complete": claim_verification_complete,
        "brand_id": identity["brand_id"], "tenant_id": identity["tenant_id"],
        "scope": identity["scope"], "design_brief": design,
    })


def build_private_app_proposal(spec: AppSpec, *, repo_root: str | Path,
                              request_id: str | None = None) -> dict[str, Any]:
    if not isinstance(spec, AppSpec):
        raise TypeError("spec must be a validated AppSpec")
    # Recompute DesignOS from the actual checkout at the action boundary.
    supplied = spec.as_dict()
    parse_app_spec(supplied)
    fresh = app_spec_from_brief(
        supplied.get("brief"), app_id=supplied.get("app_id"),
        source_ref=supplied.get("source_ref"),
        evidence_refs=supplied.get("evidence_refs"),
        claim_verification_complete=supplied.get("claim_verification_complete"),
        repo_root=repo_root, name=supplied.get("name"),
    )
    if fresh != spec:
        raise ValueError("app_spec_revalidation_mismatch")
    spec = fresh
    app_path = f"apps/predictive-cloud-private/{spec.app_id}/App.tsx"
    test_path = f"tests/test_predictive_cloud_private_app_{spec.app_id.replace('-', '_')}.py"
    allowed = (app_path, test_path)
    resources = tuple(f"path:{path}" for path in allowed)
    tests = (test_path, "tests/test_execution_plane_dispatcher.py",
             "tests/coder/test_structured_patch.py")
    objective = (
        "Create the private React App.tsx component and focused Python test "
        f"in the exact existing allowed paths {app_path} and {test_path}. Use only "
        "a private internal candidate with no public route and no public exposure. "
        "Use only the existing Node/esbuild/React toolchain at /home/ubuntu/.nvm/versions/node/v22.23.2/bin/node, "
        "/srv/empire_os/runtime/research/mediaos-react-styles-v3/node_modules/esbuild, and "
        "/srv/empire_os/apps/empire-public-site/node_modules, read-only. In the isolated "
        "candidate, run a real esbuild bundle build and a real ReactDOMServer "
        "renderToStaticMarkup smoke test. Use no package installs, downloads, new "
        "manifests, services, or routes. No browser binary is installed: explicitly "
        "report BROWSER_VISUAL_SMOKE_UNVERIFIED and keep the proposal "
        "AWAITING_VISUAL_REVIEW; do not claim browser or layout verification. No "
        "seeded, sample, fake, or synthetic metrics; no unsupported claims; no "
        "external assets without verified rights; keep empty states until real "
        "authorized data is connected. Preserve DesignOS, approved brand and asset "
        "rights constraints. Keep the candidate private only, with no deployment, "
        "publishing, sends, payments, migration, or restart. Validated AppSpec and "
        "DesignOS brief follow as JSON.\nAPP_SPEC=" + json.dumps(spec.as_dict(), sort_keys=True) +
        "\nDESIGNOS_BRIEF=" + json.dumps(dict(spec.design_brief), sort_keys=True)
    )
    request = ExecutionRequest(
        request_id=request_id or f"predictive-cloud-app-{spec.app_id}-v2",
        capability="backend_code", department="predictive_cloud",
        objective=objective, authority="internal_write", risk_class="low",
        source_ref=spec.source_ref, base_branch="agent/data-cloud-wave4",
        allowed_paths=allowed, lease_resources=resources,
        evidence_domains=("founder_approval", "design_profile"),
        success_condition=("Require a real esbuild bundle build and ReactDOMServer "
                           "renderToStaticMarkup smoke test to pass in the isolated "
                           "candidate, along with the app-specific test and every required "
                           "regression test. Explicitly report "
                           "BROWSER_VISUAL_SMOKE_UNVERIFIED and keep status "
                           "AWAITING_VISUAL_REVIEW until an approved browser is available; "
                           "browser visual smoke is unverified. If an existing toolchain "
                           "step cannot run, return fail-closed HOLD naming the exact "
                           "blocker. No static-only or mocked completion; a source file, "
                           "focused test, static check, or mock alone is not completion."),
        required_tests=tests, priority=40, max_runtime_seconds=900,
        promote_via_coder_plan=True,
    )
    request.validate()
    result = dispatch_execution_request(repo_root, request)
    return {
        "result": result,
        "private_only": True,
        "production_deploy": False,
        "external_send": False,
        "payment_action": False,
        "revenue_recognition": False,
        "execution_authority": "none",
    }
