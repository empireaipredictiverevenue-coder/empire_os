"""No-network tests for pinned one-shot LLMGateway execution."""
from types import SimpleNamespace

import pytest

from empire_os.llm_gateway import GatewayError, LLMGateway


class FakeModel:
    model_id = "approved-model"
    provider = "gemini"
    model = "gemini-test"
    pricing_known = True
    cost_known = True
    cost_per_1k_input = 0.001
    cost_per_1k_output = 0.002


class FakeClient:
    api_key = "test-only-not-a-real-key"

    def __init__(self):
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return '{"component":"AthenaOverview","props":{}}'


def build_gateway(*, model=None):
    spec = model or FakeModel()
    registry = SimpleNamespace(
        all=lambda: [spec],
        providers=lambda: [spec.provider],
    )
    gateway = LLMGateway(registry=registry, router=object())
    decision = SimpleNamespace(model=spec, estimated_cost=0.002)
    route_calls = []
    gateway.route = lambda *args, **kwargs: (
        route_calls.append(kwargs) or decision
    )
    client = FakeClient()
    gateway._bounded_client = lambda provider, name, timeout: client
    return gateway, client, route_calls


def preflight(gateway, **overrides):
    values = {
        "prompt": "Render an evidence-backed ATHENA overview.",
        "system_prompt": "Only use allowlisted components.",
        "tenant_id": "tenant-1",
        "subject": "session-1",
        "request_id": "request-1",
        "policy_decision_id": "warden-1",
        "max_input_bytes": 4096,
        "max_output_tokens": 512,
        "max_cost_usd": 0.02,
        "allowed_model_ids": {"approved-model"},
        "allowed_providers": {"gemini"},
    }
    values.update(overrides)
    return gateway.preflight_bounded(**values), values


def test_preflight_pins_allowlisted_model_and_checks_untrusted_input_route():
    gateway, _client, route_calls = build_gateway()
    receipt, _values = preflight(gateway)
    assert receipt["model_id"] == "approved-model"
    assert receipt["provider"] == "gemini"
    assert receipt["credentials_verified"] is True
    assert receipt["max_cost_usd"] == pytest.approx(0.00512)
    assert route_calls[0]["untrusted_input"] is True
    assert route_calls[0]["remaining_queries"] == 1


def test_bounded_chat_uses_one_pinned_route_and_enforces_token_limits():
    gateway, client, _route_calls = build_gateway()
    receipt_events = []
    gateway._receipt = lambda **event: receipt_events.append(event)
    receipt, values = preflight(gateway)
    result = gateway.chat_bounded(
        prompt=values["prompt"],
        system_prompt=values["system_prompt"],
        tenant_id=values["tenant_id"],
        subject=values["subject"],
        max_input_bytes=values["max_input_bytes"],
        max_output_tokens=values["max_output_tokens"],
        max_cost_usd=receipt["max_cost_usd"],
        route_receipt_id=receipt["route_receipt_id"],
        expected_model_id=receipt["model_id"],
        expected_provider=receipt["provider"],
        allowed_model_ids=values["allowed_model_ids"],
        allowed_providers=values["allowed_providers"],
        reservation_id="budget-1",
        authorization_audit_receipt_id="audit-receipt-1",
        request_id=values["request_id"],
        policy_decision_id=values["policy_decision_id"],
    )
    assert result["content"].startswith('{"component"')
    assert result["settled_cost_usd"] == pytest.approx(0.00512)
    assert result["cost_basis"] == "worst_case_reserved"
    assert result["authorization_audit_receipt_id"] == "audit-receipt-1"
    assert receipt_events[0]["authorization_audit_receipt_id"] == "audit-receipt-1"
    assert len(client.calls) == 1
    assert client.calls[0]["max_tokens"] == 512


def test_bounded_route_receipt_is_single_use():
    gateway, _client, _route_calls = build_gateway()
    receipt, values = preflight(gateway)
    kwargs = {
        "prompt": values["prompt"],
        "system_prompt": values["system_prompt"],
        "tenant_id": values["tenant_id"],
        "subject": values["subject"],
        "max_input_bytes": values["max_input_bytes"],
        "max_output_tokens": values["max_output_tokens"],
        "max_cost_usd": receipt["max_cost_usd"],
        "route_receipt_id": receipt["route_receipt_id"],
        "expected_model_id": receipt["model_id"],
        "expected_provider": receipt["provider"],
        "allowed_model_ids": values["allowed_model_ids"],
        "allowed_providers": values["allowed_providers"],
        "reservation_id": "budget-1",
        "authorization_audit_receipt_id": "audit-receipt-1",
        "request_id": values["request_id"],
        "policy_decision_id": values["policy_decision_id"],
    }
    gateway.chat_bounded(**kwargs)
    with pytest.raises(GatewayError, match="replayed"):
        gateway.chat_bounded(**kwargs)


def test_bounded_preflight_rejects_unapproved_provider_and_unknown_pricing():
    gateway, _client, _route_calls = build_gateway()
    with pytest.raises(GatewayError, match="allowlist"):
        preflight(gateway, allowed_providers={"openrouter"})

    unknown = FakeModel()
    unknown.pricing_known = False
    gateway, _client, _route_calls = build_gateway(model=unknown)
    with pytest.raises(GatewayError, match="pricing_unverified"):
        preflight(gateway)


def test_bounded_preflight_rejects_input_and_worst_case_cost_over_limit():
    gateway, _client, _route_calls = build_gateway()
    with pytest.raises(GatewayError, match="input_token_ceiling"):
        preflight(gateway, max_input_bytes=10)

    gateway, _client, _route_calls = build_gateway()
    with pytest.raises(GatewayError, match="worst_case_cost"):
        preflight(gateway, max_cost_usd=0.001)


def test_bounded_preflight_rejects_missing_provider_credentials():
    gateway, _client, _route_calls = build_gateway()
    gateway._bounded_client = lambda *_args: (_ for _ in ()).throw(
        GatewayError("bounded_provider_credentials_unavailable")
    )
    with pytest.raises(GatewayError, match="credentials_unavailable"):
        preflight(gateway)


def test_bounded_chat_requires_authorization_audit_receipt_before_provider_call():
    gateway, client, _route_calls = build_gateway()
    receipt, values = preflight(gateway)
    with pytest.raises(GatewayError, match="route_receipt_binding_mismatch"):
        gateway.chat_bounded(
            prompt=values["prompt"],
            system_prompt=values["system_prompt"],
            tenant_id=values["tenant_id"],
            subject=values["subject"],
            max_input_bytes=values["max_input_bytes"],
            max_output_tokens=values["max_output_tokens"],
            max_cost_usd=receipt["max_cost_usd"],
            route_receipt_id=receipt["route_receipt_id"],
            expected_model_id=receipt["model_id"],
            expected_provider=receipt["provider"],
            allowed_model_ids=values["allowed_model_ids"],
            allowed_providers=values["allowed_providers"],
            reservation_id="budget-1",
            authorization_audit_receipt_id="",
            request_id=values["request_id"],
            policy_decision_id=values["policy_decision_id"],
        )
    assert client.calls == []


def test_bounded_chat_reports_gateway_receipt_write_failure():
    gateway, client, _route_calls = build_gateway()
    gateway._receipt = lambda **_kwargs: (_ for _ in ()).throw(OSError("disk unavailable"))
    receipt, values = preflight(gateway)
    result = gateway.chat_bounded(
        prompt=values["prompt"],
        system_prompt=values["system_prompt"],
        tenant_id=values["tenant_id"],
        subject=values["subject"],
        max_input_bytes=values["max_input_bytes"],
        max_output_tokens=values["max_output_tokens"],
        max_cost_usd=receipt["max_cost_usd"],
        route_receipt_id=receipt["route_receipt_id"],
        expected_model_id=receipt["model_id"],
        expected_provider=receipt["provider"],
        allowed_model_ids=values["allowed_model_ids"],
        allowed_providers=values["allowed_providers"],
        reservation_id="budget-1",
        authorization_audit_receipt_id="audit-receipt-1",
        request_id=values["request_id"],
        policy_decision_id=values["policy_decision_id"],
    )
    assert len(client.calls) == 1
    assert result["execution_attempted"] is True
    assert result["ok"] is False
    assert result["error_code"] == "bounded_gateway_receipt_write_failed"
