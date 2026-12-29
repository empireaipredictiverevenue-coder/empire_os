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
        "execution_attempted": True,
        "ok": True,
    }

    def authenticate(_request):
        events.append("authenticated")
        return principal

    def rate_limit(_principal, action, request_id):
        events.append(("rate_limit", action, request_id))
        return {"allowed": True, "receipt_id": "rate-limit-receipt-1"}

    def record_audit(event):
        events.append(("audit", dict(event)))
        return {"receipt_id": "audit-receipt-1", "durable": True}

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
        return {
            **result,
            "authorization_audit_receipt_id": kwargs["authorization_audit_receipt_id"],
        }

    def settle(reservation, cost, usage):
        events.append(("settled", cost))
        return {"receipt_id": "budget-settlement-1", "settled": True, "durable": True}

    def release(reservation, reason):
        events.append(("released", reason))
        return True

    service = AgiGenerationService(
        authenticate=authenticate,
        rate_limit=rate_limit,
        authorize=authorize,
        preflight_gateway=preflight,
        reserve_budget=reserve,
        bounded_generate=bounded_generate,
        settle_budget=settle,
        release_budget=release,
        record_audit=record_audit,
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
    assert result["authorization_audit_receipt_id"] == "audit-receipt-1"
    assert result["budget_settlement_receipt_id"] == "budget-settlement-1"
    assert any(isinstance(event, tuple) and event[0] == "settled" for event in events)
    call = next(event[1] for event in events if isinstance(event, tuple) and event[0] == "generated")
    assert call["max_input_bytes"] == 4096
    assert call["route_receipt_id"] == "route-receipt-1"
    assert call["expected_model_id"] == "approved-model"
    assert call["max_output_tokens"] == 512
    assert call["allowed_model_ids"] == frozenset({"approved-model"})
    assert call["authorization_audit_receipt_id"] == "audit-receipt-1"


def test_generation_rejects_cost_over_reservation_but_consumes_attempt_budget():
    service, events = build_service(generated={
        "content": "ui",
        "model_id": "approved-model",
        "provider": "approved-provider",
        "usage": {"input_tokens": 100, "output_tokens": 50},
        "settled_cost_usd": 0.021,
        "cost_basis": "worst_case_reserved",
        "execution_attempted": True,
        "ok": True,
    })
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 502
    assert any(isinstance(event, tuple) and event[0] == "settled" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)


def test_generation_rejects_provider_and_model_outside_allowlist():
    service, events = build_service(generated={
        "content": "ui",
        "model_id": "other-model",
        "provider": "approved-provider",
        "usage": {"input_tokens": 100, "output_tokens": 50},
        "settled_cost_usd": 0.02,
        "cost_basis": "worst_case_reserved",
        "execution_attempted": True,
        "ok": True,
    })
    with pytest.raises(AgiGenerationError):
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert any(isinstance(event, tuple) and event[0] == "settled" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)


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


def test_generation_requires_rate_limit_before_warden_and_budget():
    service, events = build_service()
    service.rate_limit = lambda *_args: {"allowed": False, "receipt_id": "denied"}
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 429
    assert not any(isinstance(event, tuple) and event[0] == "authorized" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)


def test_generation_requires_durable_authorization_audit_before_gateway_call():
    service, events = build_service()
    service.record_audit = lambda _event: (_ for _ in ()).throw(RuntimeError("audit offline"))
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.code == "generation_audit_unavailable"
    assert any(isinstance(event, tuple) and event[0] == "released" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)


def test_failed_provider_attempt_consumes_worst_case_reservation():
    service, events = build_service(generated={
        "content": "", "model_id": "approved-model", "provider": "approved-provider",
        "usage": {"input_bytes_upper_bound": 4096, "output_tokens_max": 512},
        "settled_cost_usd": 0.02, "cost_basis": "worst_case_reserved",
        "execution_attempted": True, "ok": False,
        "error_code": "bounded_provider_call_failed:TimeoutError",
    })
    with pytest.raises(AgiGenerationError):
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert ("settled", 0.02) in events
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)

def test_generation_rejects_audit_callback_without_durable_receipt():
    service, events = build_service()
    service.record_audit = lambda _event: False
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.code == "generation_audit_receipt_unverified"
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)
    assert any(isinstance(event, tuple) and event[0] == "released" for event in events)


def test_generation_never_retries_ambiguous_budget_settlement():
    service, events = build_service()

    def ambiguous_settlement(_reservation, _cost, _usage):
        events.append(("settlement_attempt", 1))
        raise TimeoutError("ledger response lost after possible commit")

    service.settle_budget = ambiguous_settlement
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.code == "generation_budget_settlement_uncertain"
    assert sum(1 for event in events if isinstance(event, tuple) and event[0] == "settlement_attempt") == 1
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)


def test_generation_rejects_budget_settlement_without_durable_receipt():
    service, events = build_service()
    service.settle_budget = lambda *_args: {"settled": True, "durable": False}
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.code == "generation_budget_settlement_unverified"
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)



def test_generation_maps_identity_dependency_outage_to_service_unavailable():
    from empire_os.agi_generation import AgiGenerationIdentityUnavailable

    service, events = build_service()
    service.authenticate = lambda _request: (_ for _ in ()).throw(
        AgiGenerationIdentityUnavailable("membership_reader_unavailable")
    )
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.status_code == 503
    assert error.value.code == "athena_generation_identity_unavailable"
    assert not any(isinstance(event, tuple) and event[0] == "reserved" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "generated" for event in events)


def test_generation_rejects_gateway_receipt_not_bound_to_authorization_audit():
    service, events = build_service()
    service.bounded_generate = lambda **_kwargs: {
        "execution_attempted": True,
        "authorization_audit_receipt_id": "different-audit-receipt",
    }
    with pytest.raises(AgiGenerationError) as error:
        service.generate(AgiGenerationRequest(prompt="Render status"), None)
    assert error.value.code == "gateway_execution_receipt_missing_or_unbound"
    assert any(isinstance(event, tuple) and event[0] == "settled" for event in events)
    assert not any(isinstance(event, tuple) and event[0] == "released" for event in events)


def test_generation_composes_with_existing_bounded_llm_gateway_without_wrapper():
    from types import SimpleNamespace

    from empire_os.llm_gateway import LLMGateway

    class Model:
        model_id = "approved-model"
        provider = "gemini"
        model = "gemini-test"
        pricing_known = True
        cost_known = True
        cost_per_1k_input = 0.001
        cost_per_1k_output = 0.002

    class Client:
        api_key = "test-only-not-a-real-key"

        def __init__(self):
            self.calls = []

        def chat(self, **kwargs):
            self.calls.append(kwargs)
            return '{"component":"AthenaOverview","props":{}}'

    model = Model()
    registry = SimpleNamespace(all=lambda: [model], providers=lambda: ["gemini"])
    gateway = LLMGateway(registry=registry, router=object())
    gateway.route = lambda *_args, **_kwargs: SimpleNamespace(
        model=model, estimated_cost=0.00512
    )
    client = Client()
    gateway._bounded_client = lambda *_args: client
    gateway_receipts = []
    gateway._receipt = lambda **event: gateway_receipts.append(event)

    service = AgiGenerationService(
        authenticate=lambda _request: {
            "subject": "verified-subject",
            "tenant_id": "tenant-1",
        },
        rate_limit=lambda *_args: {
            "allowed": True,
            "receipt_id": "rate-receipt-1",
        },
        authorize=lambda *_args: {
            "permitted": True,
            "decision_id": "warden-decision-1",
            "policy_owner": "WARDEN",
        },
        preflight_gateway=gateway.preflight_bounded,
        reserve_budget=lambda *_args: {
            "reservation_id": "budget-reservation-1",
            "reserved_usd": 0.02,
        },
        bounded_generate=gateway.chat_bounded,
        settle_budget=lambda *_args: {
            "receipt_id": "budget-settlement-1",
            "settled": True,
            "durable": True,
        },
        release_budget=lambda *_args: True,
        record_audit=lambda _event: {
            "receipt_id": "authorization-audit-1",
            "durable": True,
        },
        enabled=True,
        max_cost_usd=0.02,
        allowed_model_ids={"approved-model"},
        allowed_providers={"gemini"},
    )

    result = service.generate(AgiGenerationRequest(prompt="Render status"), None)

    assert result["authorization_audit_receipt_id"] == "authorization-audit-1"
    assert result["budget_settlement_receipt_id"] == "budget-settlement-1"
    assert result["content"] == '{"component":"AthenaOverview","props":{}}'
    assert len(client.calls) == 1
    assert gateway_receipts[0]["authorization_audit_receipt_id"] == "authorization-audit-1"
    assert gateway_receipts[0]["task"] == "athena_openui_generation:" + result["request_id"]
