from pathlib import Path
from types import SimpleNamespace

from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.predictive_api import create_predictive_router
from empire_os.predictive_cloud_gateway_attestation import VerifiedPrincipal


ARTIFACT = Path(__file__).resolve().parents[1] / "docs/evidence/PREDICTIVE_CLOUD_LOVABLE_CAPABILITY_SCOPE_20261206.md"
TENANT = "00000000-0000-4000-8000-000000000123"


class Verifier:
    def __init__(self, principal=None, error=None):
        self.principal, self.error = principal, error

    def verify(self, token):
        if self.error:
            raise self.error
        return self.principal


def principal(scope="predictive_cloud:app_builder"):
    return VerifiedPrincipal(
        tenant_id=TENANT, actor_id="founder-test", issuer="empire-os",
        audience="empire-data-cloud", scopes=frozenset({scope}),
        membership_checked=True,
    )


def client(*, verifier=None, dispatch=None, artifact=ARTIFACT):
    app = FastAPI()
    app.include_router(create_predictive_router(
        app_builder_verifier=verifier, app_builder_dispatch=dispatch,
        approval_artifact=artifact,
    ))
    return TestClient(app)


def test_default_router_fails_closed_and_has_no_public_builder():
    app = FastAPI()
    app.include_router(create_predictive_router())
    test = TestClient(app)
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    assert test.post("/v1/predictive/apps/build", json=payload).status_code == 503
    assert test.post("/v1/data/apps/build", json={}).status_code == 404


def test_default_dispatch_helper_passes_repository_root_and_request_id(monkeypatch):
    import empire_os.predictive_api as api
    import empire_os.predictive_cloud_app_builder as builder

    captured = {}
    expected_root = Path(api.__file__).resolve().parents[1]

    def fake_build(spec, *, repo_root, request_id):
        captured.update(spec=spec, repo_root=repo_root, request_id=request_id)
        return {"result": {"status": "QUEUED"}}

    monkeypatch.setattr(builder, "build_private_app_proposal", fake_build)
    spec = object()
    result = api._dispatch_private_app_proposal(spec, request_id="request-test-123")

    assert result["result"]["status"] == "QUEUED"
    assert captured == {
        "spec": spec,
        "repo_root": expected_root,
        "request_id": "request-test-123",
    }


def test_missing_or_invalid_session_rejected():
    test = client(verifier=Verifier(principal()), dispatch=lambda *a, **k: {})
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    assert test.post("/v1/predictive/apps/build", json=payload).status_code == 401
    invalid_test = client(verifier=Verifier(error=ValueError("invalid")),
                          dispatch=lambda *a, **k: {})
    assert invalid_test.post("/v1/predictive/apps/build", json=payload,
                             headers={"X-Empire-Data-Session": "invalid"}).status_code == 401


def test_wrong_scope_revoked_entitlement_and_non_owner_rejected():
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    assert client(verifier=Verifier(principal("data:read")), dispatch=lambda *a, **k: {}).post(
        "/v1/predictive/apps/build", json=payload,
        headers={"X-Empire-Data-Session": "x", "Idempotency-Key": "k"}).status_code == 403
    for error in (PermissionError("revoked"), PermissionError("not owner")):
        assert client(verifier=Verifier(error=error), dispatch=lambda *a, **k: {}).post(
            "/v1/predictive/apps/build", json=payload,
            headers={"X-Empire-Data-Session": "x", "Idempotency-Key": "k"}).status_code == 403


def test_missing_or_changed_approval_rejected(tmp_path):
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    headers = {"X-Empire-Data-Session": "x", "Idempotency-Key": "k"}
    assert client(verifier=Verifier(principal()), dispatch=lambda *a, **k: {}, artifact=tmp_path / "missing.md").post(
        "/v1/predictive/apps/build", json=payload, headers=headers).status_code == 403
    changed = tmp_path / ARTIFACT.name
    changed.write_text(ARTIFACT.read_text() + "changed\n", encoding="utf-8")
    assert client(verifier=Verifier(principal()), dispatch=lambda *a, **k: {}, artifact=changed).post(
        "/v1/predictive/apps/build", json=payload, headers=headers).status_code == 403


def test_malformed_spec_and_missing_idempotency_rejected(monkeypatch):
    import empire_os.predictive_cloud_app_builder as builder
    monkeypatch.setattr(builder, "app_spec_from_brief", lambda *a, **k: (_ for _ in ()).throw(ValueError()))
    test = client(verifier=Verifier(principal()), dispatch=lambda *a, **k: {})
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    headers = {"X-Empire-Data-Session": "x", "Idempotency-Key": "k"}
    assert test.post("/v1/predictive/apps/build", json=payload, headers=headers).status_code == 422
    assert test.post("/v1/predictive/apps/build", json=payload,
                     headers={"X-Empire-Data-Session": "x"}).status_code == 400


def test_dispatch_failure_fails_closed(monkeypatch):
    import empire_os.predictive_cloud_app_builder as builder
    spec = SimpleNamespace(app_id="ops-tool")
    monkeypatch.setattr(builder, "app_spec_from_brief", lambda *a, **k: spec)
    calls = []
    def dispatch(value, *, request_id):
        calls.append(request_id)
        raise RuntimeError("unavailable")
    test = client(verifier=Verifier(principal()), dispatch=dispatch)
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    headers = {"X-Empire-Data-Session": "x", "Idempotency-Key": "failed-1"}
    assert test.post("/v1/predictive/apps/build", json=payload, headers=headers).status_code == 503
    assert len(calls) == 1


def test_duplicate_idempotency_uses_existing_execution_identity(monkeypatch):
    import empire_os.predictive_cloud_app_builder as builder
    import empire_os.predictive_api as api
    monkeypatch.setattr(builder, "app_spec_from_brief", lambda *a, **k: SimpleNamespace(app_id="ops-tool"))
    found = {"value": False}
    monkeypatch.setattr(api, "_execution_request_exists", lambda *a: found["value"])
    calls = []
    def dispatch(value, *, request_id):
        calls.append(request_id)
        found["value"] = True
        return {"result": {"status": "QUEUED"}}
    test = client(verifier=Verifier(principal()), dispatch=dispatch)
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    headers = {"X-Empire-Data-Session": "x", "Idempotency-Key": "repeat-1"}
    assert test.post("/v1/predictive/apps/build", json=payload, headers=headers).status_code == 200
    again = test.post("/v1/predictive/apps/build", json=payload, headers=headers)
    assert again.status_code == 200 and again.json()["status"] == "EXISTS"
    assert len(calls) == 1
    assert found["value"] is True


def test_successful_dispatch_returns_queued(monkeypatch):
    import empire_os.predictive_cloud_app_builder as builder
    monkeypatch.setattr(builder, "app_spec_from_brief", lambda *a, **k: SimpleNamespace(app_id="ops-tool"))
    calls = []
    def dispatch(value, *, request_id):
        calls.append(request_id)
        return {"result": {"status": "QUEUED"}}
    test = client(verifier=Verifier(principal()), dispatch=dispatch)
    payload = {"prompt": "Private internal tool", "name": "Ops Tool", "app_id": "ops-tool"}
    response = test.post("/v1/predictive/apps/build", json=payload,
                         headers={"X-Empire-Data-Session": "x", "Idempotency-Key": "queued-1"})
    assert response.status_code == 200
    assert response.json()["status"] == "QUEUED"
    assert len(calls) == 1
