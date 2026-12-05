import importlib.util
from pathlib import Path

import pytest

from empire_os.execution_plane_dispatcher import ExecutionRequest
import empire_os.predictive_cloud_app_builder as builder


REPO_ROOT = Path(__file__).resolve().parents[1]


def _designos():
    path = REPO_ROOT / "empire_os/design_studio.py"
    spec = importlib.util.spec_from_file_location("test_design_studio", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _spec_dict(**overrides):
    data = {
        "version": 1,
        "app_id": "operator-dashboard",
        "name": "Operator Dashboard",
        "brief": "Private internal operator prototype.",
        "source_ref": "founder_approval:directive-123",
        "evidence_refs": ["founder_approval:directive-123", "evidence:scope"],
        "claim_verification_complete": True,
        "brand_id": "empire-ai",
        "tenant_id": "empire-core",
        "scope": "empire",
        "design_brief": {
            "mode": "OBSERVE", "public_publish_authorized": False,
            "execution_authority": "none", "brand_id": "empire-ai",
            "tenant_id": "empire-core",
        },
    }
    data.update(overrides)
    return data


def test_real_designos_integration_uses_empire_crm_profile():
    designos = _designos()
    profile = designos.load_profile(REPO_ROOT / "config/design_studio/empire_ai.json")
    identity = designos.validate_profile(profile)
    assert (identity["brand_id"], identity["tenant_id"], identity["scope"]) == (
        "empire-ai", "empire-core", "empire"
    )
    spec = builder.app_spec_from_brief(
        "A private internal operator view.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    assert spec.design_brief["surface"] == "crm"
    assert spec.design_brief["mode"] == "OBSERVE"
    assert spec.design_brief["public_publish_authorized"] is False
    assert spec.design_brief["execution_authority"] == "none"


@pytest.mark.parametrize("override, message", [
    ({"version": 2}, "version"),
    ({"app_id": "Bad Slug"}, "app_id"),
    ({"unexpected": 1}, "unknown"),
    ({"brief": "x" * 4001}, "brief"),
    ({"source_ref": ""}, "source_ref"),
    ({"evidence_refs": []}, "evidence_refs"),
    ({"evidence_refs": "founder_approval:directive-123"}, "evidence_refs"),
    ({"evidence_refs": ["founder_approval:directive-123"] * 2}, "evidence_refs"),
    ({"evidence_refs": ["founder_approval:directive-123", "x" * 513]}, "evidence_refs"),
    ({"evidence_refs": ["x" * 4090, "founder_approval:directive-123"]}, "evidence_refs"),
    ({"evidence_refs": ["founder_approval:directive-123"] + [f"e:{i}" for i in range(16)]}, "evidence_refs"),
    ({"version": 1.0}, "version"),
    ({"evidence_refs": ["other"]}, "source_ref_missing"),
    ({"claim_verification_complete": False}, "claim_verification"),
])
def test_strict_parser_rejects_invalid_specs(override, message):
    with pytest.raises(ValueError, match=message):
        builder.parse_app_spec(_spec_dict(**override))


def test_app_spec_from_brief_passes_exact_content_to_designos(tmp_path, monkeypatch):
    designos = _designos()
    original = designos.design_brief
    captured = {}

    def capture(content, profile, *, surface="thumbnail"):
        captured.update(content=content, surface=surface)
        return original(content, profile, surface=surface)

    monkeypatch.setattr(designos, "design_brief", capture)
    monkeypatch.setattr(builder, "_designos", lambda _root: designos)
    spec = builder.app_spec_from_brief(
        "An internal prototype.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123", "evidence:brief"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    assert captured == {
        "content": {
            "claim_verification_complete": True,
            "content_id": "operator-dashboard",
            "topic": "Operator Dashboard",
            "brief": "An internal prototype.",
            "audience": "Empire AI internal operators",
            "evidence_refs": ["founder_approval:directive-123", "evidence:brief"],
        },
        "surface": "crm",
    }
    assert spec.design_brief["surface"] == "crm"


def test_different_natural_language_briefs_have_different_content_hashes():
    common = {
        "app_id": "operator-dashboard",
        "source_ref": "founder_approval:directive-123",
        "evidence_refs": ["founder_approval:directive-123"],
        "claim_verification_complete": True,
        "repo_root": REPO_ROOT,
        "name": "Operator Dashboard",
    }
    first = builder.app_spec_from_brief("Show operator status.", **common)
    second = builder.app_spec_from_brief("Show operational alerts.", **common)
    assert first.design_brief["content_sha256"] != second.design_brief["content_sha256"]


def test_app_spec_from_brief_fails_closed_on_design_identity_mismatch(monkeypatch):
    designos = _designos()
    original = designos.validate_profile
    monkeypatch.setattr(
        designos, "validate_profile",
        lambda profile: {**original(profile), "tenant_id": "other-tenant"},
    )
    monkeypatch.setattr(builder, "_designos", lambda _root: designos)
    with pytest.raises(ValueError, match="identity_mismatch"):
        builder.app_spec_from_brief(
            "Internal prototype.", app_id="operator-dashboard",
            source_ref="founder_approval:directive-123",
            evidence_refs=["founder_approval:directive-123"],
            claim_verification_complete=True, repo_root=REPO_ROOT,
            name="Operator Dashboard",
        )


def test_build_proposal_uses_real_request_and_dispatches_once(monkeypatch):
    spec = builder.app_spec_from_brief(
        "Private operator tool.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    calls = []

    def dispatch(root, request):
        calls.append((root, request))
        return {"status": "MOCK_PROPOSAL_RESULT"}

    monkeypatch.setattr(builder, "dispatch_execution_request", dispatch)
    result = builder.build_private_app_proposal(spec, repo_root=REPO_ROOT)
    assert len(calls) == 1
    root, request = calls[0]
    assert root == REPO_ROOT
    assert isinstance(request, ExecutionRequest)
    request.validate()
    app = "apps/predictive-cloud-private/operator-dashboard/App.tsx"
    test = "tests/test_predictive_cloud_private_app_operator_dashboard.py"
    assert request.request_id == "predictive-cloud-app-operator-dashboard-v2"
    assert request.allowed_paths == (app, test)
    assert request.lease_resources == (f"path:{app}", f"path:{test}")
    assert request.required_tests == (
        test, "tests/test_execution_plane_dispatcher.py",
        "tests/coder/test_structured_patch.py",
    )
    assert request.capability == "backend_code"
    assert request.department == "predictive_cloud"
    assert request.authority == "internal_write"
    assert request.risk_class == "low"
    assert request.source_ref == "founder_approval:directive-123"
    assert request.base_branch == "agent/data-cloud-wave4"
    assert request.evidence_domains == ("founder_approval", "design_profile")
    assert request.priority == 40 and request.max_runtime_seconds == 900
    assert request.promote_via_coder_plan is True
    assert "no public route" in request.objective.lower()
    assert "no public exposure" in request.objective.lower()
    assert "create the private react app.tsx component and focused python test" in request.objective.lower()
    assert f"exact existing allowed paths {app} and {test}".lower() in request.objective.lower()
    assert "/home/ubuntu/.nvm/versions/node/v22.23.2/bin/node" in request.objective
    assert "/srv/empire_os/runtime/research/mediaos-react-styles-v3/node_modules/esbuild" in request.objective
    assert "/srv/empire_os/apps/empire-public-site/node_modules" in request.objective
    assert "read-only" in request.objective.lower()
    assert "real esbuild bundle build" in request.objective.lower()
    assert "reactdomserver rendertostaticmarkup smoke test" in request.objective.lower()
    assert "isolated candidate" in request.objective.lower()
    assert "no package installs, downloads, new manifests, services, or routes" in request.objective.lower()
    assert "browser binary is installed" in request.objective.lower()
    assert "BROWSER_VISUAL_SMOKE_UNVERIFIED" in request.objective
    assert "AWAITING_VISUAL_REVIEW" in request.objective
    assert "do not claim browser or layout verification" in request.objective.lower()
    assert "no seeded, sample, fake, or synthetic metrics" in request.objective.lower()
    assert "no unsupported claims" in request.objective.lower()
    assert "external assets without verified rights" in request.objective.lower()
    assert "keep empty states until real authorized data is connected" in request.objective.lower()
    assert "designos" in request.objective.lower()
    assert "approved brand and asset rights constraints" in request.objective.lower()
    assert "private only" in request.objective.lower()
    assert "no deployment, publishing, sends, payments, migration, or restart" in request.objective.lower()
    assert "real esbuild bundle build" in request.success_condition.lower()
    assert "reactdomserver rendertostaticmarkup smoke test to pass" in request.success_condition.lower()
    assert "app-specific test and every required regression test" in request.success_condition.lower()
    assert "BROWSER_VISUAL_SMOKE_UNVERIFIED" in request.success_condition
    assert "AWAITING_VISUAL_REVIEW" in request.success_condition
    assert "until an approved browser is available" in request.success_condition.lower()
    assert "browser visual smoke is unverified" in request.success_condition.lower()
    assert "source file, focused test, static check, or mock alone is not completion" in request.success_condition.lower()
    assert "no static-only or mocked completion" in request.success_condition.lower()
    assert result == {
        "result": {"status": "MOCK_PROPOSAL_RESULT"},
        "private_only": True, "production_deploy": False,
        "external_send": False, "payment_action": False,
        "revenue_recognition": False, "execution_authority": "none",
    }


def test_forged_design_brief_is_rejected_before_dispatch(monkeypatch):
    spec = builder.app_spec_from_brief(
        "Private operator tool.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    object.__setattr__(spec, "design_brief", {**spec.design_brief, "brief_id": "forged"})
    calls = []
    monkeypatch.setattr(builder, "dispatch_execution_request", lambda *args: calls.append(args))
    with pytest.raises(ValueError):
        builder.build_private_app_proposal(spec, repo_root=REPO_ROOT)
    assert calls == []


def test_mutated_app_spec_brief_is_rejected_before_dispatch(monkeypatch):
    spec = builder.app_spec_from_brief(
        "Private operator tool.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    object.__setattr__(spec, "brief", "Mutated after DesignOS computed its digest.")
    calls = []
    monkeypatch.setattr(builder, "dispatch_execution_request", lambda *args: calls.append(args))
    with pytest.raises(ValueError, match="revalidation_mismatch"):
        builder.build_private_app_proposal(spec, repo_root=REPO_ROOT)
    assert calls == []


@pytest.mark.parametrize("design, message", [
    ({"blob": "é" * 8_193}, "too_large"),
    ({"value": float("nan")}, "serialization"),
    ({"value": object()}, "serialization"),
])
def test_design_brief_serialization_is_bounded_and_strict(design, message):
    with pytest.raises(ValueError, match=message):
        builder.parse_app_spec(_spec_dict(design_brief={
            **_spec_dict()["design_brief"], **design,
        }))


def test_valid_spec_is_revalidated_from_actual_repo_root_before_dispatch(monkeypatch):
    spec = builder.app_spec_from_brief(
        "Private operator tool.", app_id="operator-dashboard",
        source_ref="founder_approval:directive-123",
        evidence_refs=["founder_approval:directive-123"],
        claim_verification_complete=True, repo_root=REPO_ROOT,
        name="Operator Dashboard",
    )
    original = builder.app_spec_from_brief
    roots = []

    def observe(*args, **kwargs):
        roots.append(Path(kwargs["repo_root"]).resolve())
        return original(*args, **kwargs)

    calls = []
    monkeypatch.setattr(builder, "app_spec_from_brief", observe)
    monkeypatch.setattr(builder, "dispatch_execution_request", lambda root, request: calls.append(root) or {"status": "ok"})
    builder.build_private_app_proposal(spec, repo_root=REPO_ROOT)
    assert roots == [REPO_ROOT.resolve()]
    assert calls == [REPO_ROOT]


def test_invalid_fields_do_not_load_or_call_designos(monkeypatch):
    calls = []
    monkeypatch.setattr(builder, "_designos", lambda root: calls.append(root))
    with pytest.raises(ValueError, match="invalid_app_id"):
        builder.app_spec_from_brief(
            "Brief", app_id="BAD", source_ref="founder_approval:x",
            evidence_refs=["founder_approval:x"],
            claim_verification_complete=True, repo_root=REPO_ROOT, name="Valid Name",
        )
    assert calls == []


def test_designos_enforces_profile_surface_and_exact_brief_contract(monkeypatch):
    designos = _designos()
    validate = designos.validate_profile
    monkeypatch.setattr(
        designos, "validate_profile",
        lambda profile: {**validate(profile), "permitted_surfaces": ("website",)},
    )
    monkeypatch.setattr(builder, "_designos", lambda _root: designos)
    with pytest.raises(ValueError, match="surface_not_permitted"):
        builder.app_spec_from_brief(
            "Brief", app_id="operator-dashboard", source_ref="founder_approval:x",
            evidence_refs=["founder_approval:x"], claim_verification_complete=True,
            repo_root=REPO_ROOT, name="Valid Name",
        )


@pytest.mark.parametrize("field, value", [
    ("schema_version", "wrong"), ("surface", "website"), ("scope", "client"),
])
def test_designos_rejects_brief_schema_surface_and_scope(monkeypatch, field, value):
    designos = _designos()
    original = designos.design_brief

    def forged(*args, **kwargs):
        return {**original(*args, **kwargs), field: value}

    monkeypatch.setattr(designos, "design_brief", forged)
    monkeypatch.setattr(builder, "_designos", lambda _root: designos)
    with pytest.raises(ValueError, match="design_brief_authority"):
        builder.app_spec_from_brief(
            "Brief", app_id="operator-dashboard", source_ref="founder_approval:x",
            evidence_refs=["founder_approval:x"], claim_verification_complete=True,
            repo_root=REPO_ROOT, name="Valid Name",
        )
