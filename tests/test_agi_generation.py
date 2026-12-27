"""Focused tests for the protected ATHENA generation boundary."""
import pytest

from empire_os.agi_generation import (
    AgiGenerationError,
    AgiGenerationRequest,
    AgiGenerationService,
)


def build_service(*, authorize_result=None, auth_result=None, generated=None):
    events = []
    principal = auth_result if auth_result is not None else {
        "subject": "founder-session",
        "tenant_id": "tenant-1",
    }
    decision = authorize_result if authorize_result is not None else {
        "permitted": True,
        "decision_id": "warden-decision-1",
        "policy_owner": "WARDEN",
    }
    result = generated if generated is not None else {
        "content": '{"component":"AthenaOverview","props":{}}',
        "model_id": "approved-model",
        "provider": "approved-provider",
        "usage": {"input_tokens": 100, "output_tokens": 50},
        "settled_cost_usd": 0.02,
        "cost_basis": "worst_case_reserved",
    }

    def authenticate(_request):
        events.append("authenticated")
        return principal

    def authorize(_principal, action, resource):
        events.append(("authorized", action, resource))
        return decision

    def preflight(**kwargs):
        events.append(("preflight", kwargs))
        return {
            "route_receipt_id": "route-receipt-1",
            "model_id": "approved-model",
            "provider": "approved-provider",
            "credentials_verified": True,
            "max_cost_usd": 0.02,
        }

    def reserve(tenant_id, request_id, amount):
        events.append(("reserved", tenant_id, request_id, amount))
        return {"reservation_id": "budget-reservation-1", "reserved_usd": amount}

    def bounded_generate(**kwargs):
        events.append(("generated", kwargs))
        return result

    def settle(reservation, cost, usage):
        events.append(("settled", cost))
        return True

    def release(reservation, reason):
        events.append(("released", reason))
        return True

    service = AgiGenerationService(
        authenticate=authenticate,
        authorize=authorize,
        preflight_gateway=preflight,
        reserve_budget=reserve,
        bounded_generate=bounded_generate,
        settle_budget=settle,
        release_budget=release,
        enabled=True,
        max_cost_usd=0.02,
        allowed_model_ids={"approved-model"},
        allowed_providers={"approved-provider"},
    )
    return service, events


def test_generation_requires_every_trusted_adapter():
    service = AgiGenerationService(enabled=True)
    assert service.ready() is False
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 503
    assert error.value.code == "athena_generation_runtime_not_configured"


def test_generation_requires_warden_decision_before_budget_reservation():
    service, events = build_service(authorize_result={
        "permitted": False,
        "decision_id": "warden-deny-1",
        "policy_owner": "WARDEN",
    })
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 403
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)


def test_generation_rejects_missing_verified_tenant_principal():
    service, events = build_service(auth_result=None)
    service.authenticate = lambda _request: None
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 401
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)


def test_generation_requires_policy_owner_and_decision_receipt():
    service, events = build_service(authorize_result={
        "permitted": True,
        "decision_id": "caller-asserted",
        "policy_owner": "CLIENT",
    })
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 403
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)


def test_generation_settles_budget_after_bounded_gateway_receipt():
    service, events = build_service()
    result = service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert result["execution_performed"] is True
    assert result["external_actions_performed"] is False
    assert result["model_id"] == "approved-model"
    assert any(isinstance(event, tuple) and event[0] == "settled" for event in events)
    call = next(event[1] for event in events if isinstance(event, tuple) and event[0] == "generated")
    assert call["max_input_tokens"] == 4096
    assert call["route_receipt_id"] == "route-receipt-1"
    assert call["expected_model_id"] == "approved-model"
    assert call["max_output_tokens"] == 512
    assert call["allowed_model_ids"] == frozenset({"approved-model"})


def test_generation_rejects_cost_over_reservation_and_releases_it():
    service, events = build_service(generated={
        "content": "ui",
        "model_id": "approved-model",
        "provider": "approved-provider",
        "usage": {"input_tokens": 100, "output_tokens": 50},
        "settled_cost_usd": 0.021,
        "cost_basis": "worst_case_reserved",
    })
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 502
    assert any(isinstance(event, tuple) and event[0] == "released" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "settled" for event in events)


def test_generation_rejects_provider_and_model_outside_allowlist():
    service, events = build_service(generated={
        "content": "ui",
        "model_id": "other-model",
        "provider": "approved-provider",
        "usage": {"input_tokens": 100, "output_tokens": 50},
        "settled_cost_usd": 0.02,
        "cost_basis": "worst_case_reserved",
    })
    with pytest.raises(AgiGenerationError):
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert any(isinstance(event, tuple) and event[0] == "released" for event in events)


def test_generation_request_rejects_unbounded_or_unknown_fields():
    with pytest.raises(Exception):
        AgiGenerationRequest(prompt="x" * 12_001)
    with pytest.raises(Exception):
        AgiGenerationRequest(prompt="Render status", max_output_tokens=513)
    with pytest.raises(Exception):
        AgiGenerationRequest(prompt="Render status", model="not-allowed")


def test_generation_preflight_requires_verified_credentials_before_reservation():
    service, events = build_service()
    service.preflight_gateway = lambda **kwargs: {
        "route_receipt_id": "route-receipt-1",
        "model_id": "approved-model",
        "provider": "approved-provider",
        "credentials_verified": False,
        "max_cost_usd": 0.01,
    }
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 503
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)


def test_generation_preflight_rejects_model_or_cost_outside_ceiling():
    service, events = build_service()
    service.preflight_gateway = lambda **kwargs: {
        "route_receipt_id": "route-receipt-2",
        "model_id": "unapproved-model",
        "provider": "approved-provider",
        "credentials_verified": True,
        "max_cost_usd": 0.01,
    }
    with pytest.raises(AgiGenerationError):
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)

    service, events = build_service()
    service.preflight_gateway = lambda **kwargs: {
        "route_receipt_id": "route-receipt-3",
        "model_id": "approved-model",
        "provider": "approved-provider",
        "credentials_verified": True,
        "max_cost_usd": 0.021,
    }
    with pytest.raises(AgiGenerationError):
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)


def test_generation_service_requires_gateway_preflight_adapter():
    service, _events = build_service()
    service.preflight_gateway = None
    assert service.ready() is False
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 503
