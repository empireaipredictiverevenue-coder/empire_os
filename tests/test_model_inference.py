import json
import os
from types import SimpleNamespace

import pytest

from empire_os.llm_gateway import LLMGateway
from empire_os.model_inference import (
    InferenceBackendFailure,
    InferenceRequest,
    ModelInferenceService,
    classify_inference_failure,
    validate_structured_output,
)
from empire_os.model_registry import ModelRegistry
from empire_os.model_router import ModelRouter

SCHEMA = {"status": "string", "score": "number", "note": "string?"}


def make_request(content="hello", **overrides):
    kwargs = {
        "task": "reasoning",
        "system": "You are a test inference endpoint.",
        "messages": ({"role": "user", "content": content},),
        "schema_name": "test.structured.v1",
        "schema": SCHEMA,
        "max_output_tokens": 200,
    }
    kwargs.update(overrides)
    return InferenceRequest(**kwargs)


class ScriptedBackend:
    backend_id = "scripted_fixture"
    source = "test_fixture"

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, request, *, min_context_tokens, trace_id):
        self.calls.append({
            "request": request,
            "min_context_tokens": min_context_tokens,
            "trace_id": trace_id,
        })
        that = (
            self.responses.pop(0) if len(self.responses) > 1 else self.responses[0]
        )
        if isinstance(that, Exception):
            raise that
        if isinstance(that, dict) and that.get("__failure__"):
            raise InferenceBackendFailure(
                str(that.get("message") or "failure"),
                details=that.get("details") or {},
            )
        if isinstance(that, dict):
            payload = {
                "content": that.get("content"),
                "provider": "fixture-provider",
                "model": "fixture-model",
                "model_id": "fixture:model",
                "model_version": "fixture-1",
                "route": "ROUTE_REASONING",
                "backend_attempts": 1,
                "fallback_count": 0,
                "degraded": False,
            }
            payload.update(that)
            return payload
        return {
            "content": that,
            "provider": "fixture-provider",
            "model": "fixture-model",
            "model_id": "fixture:model",
            "model_version": "fixture-1",
            "route": "ROUTE_REASONING",
            "backend_attempts": 1,
            "fallback_count": 0,
            "degraded": False,
        }


def test_structured_inference_repairs_invalid_json_once():
    backend = ScriptedBackend([
        "this is not json",
        json.dumps({"status": "ok", "score": 0.5}),
    ])
    service = ModelInferenceService(backend=backend)
    result = service.structured_complete(make_request())

    assert result["status"] == "COMPLETED"
    assert result["content"] == {"status": "ok", "score": 0.5}
    assert result["attempt_count"] == 2
    assert result["repair_attempts"] == 1
    assert result["validation_errors"] == []
    assert result["structured_output_enforced"] is True
    assert result["provenance"]["source"] == "test_fixture"
    assert result["provenance"]["test_fixture"] is True
    assert result["provenance"]["live_inference_performed"] is False
    assert result["provenance"]["provider"] == "fixture-provider"
    assert result["provenance"]["model_id"] == "fixture:model"
    assert result["execution_authority"] == "none"
    assert result["execution_performed"] is False
    assert len(result["raw_output_digest"]) == 64
    assert len(backend.calls) == 2
    assert backend.calls[0]["trace_id"] == backend.calls[1]["trace_id"]
    assert len(backend.calls[1]["request"].messages) > len(
        backend.calls[0]["request"].messages
    )
    assert "Required fields" in backend.calls[0]["request"].messages[-1]["content"]
    metrics = service.metrics()
    assert metrics["requests"] == 1
    assert metrics["completed"] == 1
    assert metrics["structured_retries"] == 1
    assert metrics["by_task"]["reasoning"]["completed"] == 1
    assert service.health()["status"] == "healthy"
    assert service.describe()["streaming_supported"] is False
    assert service.describe()["execution_authority"] == "none"


def test_structured_inference_invalid_output_is_explicit_not_raised():
    backend = ScriptedBackend(["{}"])
    service = ModelInferenceService(backend=backend)
    result = service.structured_complete(make_request())

    assert result["status"] == "INVALID_OUTPUT"
    assert result["failure_class"] == "invalid_structured_output"
    assert result["content"] is None
    assert result["attempt_count"] == 2
    assert result["repair_attempts"] == 1
    assert any(
        error.startswith("missing_field:status")
        for error in result["validation_errors"]
    )
    assert service.metrics()["invalid_output"] == 1
    assert service.health()["status"] == "degraded"


def test_structured_inference_backend_failure_is_classified_unavailable():
    backend = ScriptedBackend([RuntimeError("HTTP Error 503: Service Unavailable")])
    service = ModelInferenceService(backend=backend)
    result = service.structured_complete(make_request())

    assert result["status"] == "UNAVAILABLE"
    assert result["failure_class"] == "provider_unavailable"
    assert result["content"] is None
    assert result["attempt_count"] == 1
    assert result["provenance"]["degraded"] is True
    assert result["provenance"]["live_inference_performed"] is False
    assert result["execution_authority"] == "none"
    assert service.metrics()["unavailable"] == 1
    assert service.health()["status"] == "unavailable"

    detailed = ScriptedBackend([{
        "__failure__": True,
        "message": "HTTP 429 rate limit exceeded",
        "details": {
            "attempts": 2,
            "provider": "rate-limited-provider",
            "model_id": "limited:model",
        },
    }])
    detailed_result = ModelInferenceService(backend=detailed).structured_complete(
        make_request()
    )
    assert detailed_result["status"] == "UNAVAILABLE"
    assert detailed_result["failure_class"] == "rate_limited"
    assert detailed_result["provenance"]["provider"] == "rate-limited-provider"
    assert detailed_result["provenance"]["backend_attempts"] == 2

    assert classify_inference_failure("request timed out") == "timeout"
    assert classify_inference_failure("HTTP 403 forbidden") == (
        "authentication_or_permission"
    )
    assert classify_inference_failure("no_policy_eligible_llm_models") == (
        "no_eligible_model"
    )


def test_context_budget_preflight_rejects_before_backend_call():
    backend = ScriptedBackend([json.dumps({"status": "ok", "score": 1})])
    service = ModelInferenceService(backend=backend)
    result = service.structured_complete(make_request(
        content="x" * 5000,
        max_context_tokens=1000,
    ))

    assert result["status"] == "CONTEXT_BUDGET_EXCEEDED"
    assert result["failure_class"] == "context_budget_exceeded"
    assert result["attempt_count"] == 0
    assert backend.calls == []
    assert service.metrics()["context_budget_exceeded"] == 1


def test_concurrency_limit_returns_explicit_unavailable():
    class NestedBackend:
        backend_id = "nested_fixture"
        source = "test_fixture"

        def __init__(self):
            self.service = None
            self.nested_result = None

        def complete(self, request, *, min_context_tokens, trace_id):
            self.nested_result = self.service.structured_complete(make_request())
            return {
                "content": json.dumps({"status": "outer", "score": 1.0}),
                "provider": "fixture-provider",
                "model": "fixture-model",
                "model_id": "fixture:model",
                "route": "ROUTE_REASONING",
                "backend_attempts": 1,
            }

    backend = NestedBackend()
    service = ModelInferenceService(backend=backend, max_concurrency=1)
    backend.service = service
    outer = service.structured_complete(make_request())

    assert outer["status"] == "COMPLETED"
    assert backend.nested_result["status"] == "UNAVAILABLE"
    assert backend.nested_result["failure_class"] == "concurrency_limit"
    assert backend.nested_result["attempt_count"] == 0
    metrics = service.metrics()
    assert metrics["completed"] == 1
    assert metrics["unavailable"] == 1


def test_registry_and_router_enforce_declared_context_window(tmp_path, monkeypatch):
    registry_path = tmp_path / "registry.json"
    health_path = tmp_path / "missing-health.json"
    registry_path.write_text(json.dumps({
        "models": [
            {
                "model_id": "small-window",
                "provider": "test",
                "model": "small",
                "capabilities": ["general", "classification"],
                "quality": {"default": 0.99, "classification": 0.99},
                "free": True,
                "enabled": True,
                "metadata": {"context_tokens": 1000, "model_version": "v1"},
            },
            {
                "model_id": "large-window",
                "provider": "test",
                "model": "large",
                "capabilities": ["general", "classification"],
                "quality": {"default": 0.50, "classification": 0.50},
                "free": True,
                "enabled": True,
                "metadata": {"context_tokens": 100000},
            },
        ]
    }))
    monkeypatch.setenv(
        "EMPIRE_ZEN_CATALOG_CACHE", str(tmp_path / "missing-zen.json")
    )
    registry = ModelRegistry(
        path=str(registry_path), health_path=str(health_path)
    )
    assert registry.capabilities() == ["classification", "general"]
    small = registry.get("small-window")
    assert small.context_tokens == 1000
    assert small.provenance()["version"] == "v1"
    assert small.provenance()["model_id"] == "small-window"
    router = ModelRouter(registry)
    messages = [{"role": "user", "content": "classify this"}]

    default = router.route(task="classification", messages=messages)
    assert default.model.model_id == "small-window"
    filtered = router.route(
        task="classification",
        messages=messages,
        min_context_tokens=5000,
    )
    assert filtered.model.model_id == "large-window"
    assert "min_context_tokens=5000" in filtered.rationale
    with pytest.raises(ValueError, match="min_context_tokens_invalid"):
        router.route(
            task="classification",
            messages=messages,
            min_context_tokens=-1,
        )


def _gateway_decision(model_id="good", provider="llamacpp"):
    return SimpleNamespace(
        model=SimpleNamespace(
            model_id=model_id,
            provider=provider,
            model=f"{model_id}-model",
        ),
        route="ROUTE_REASONING",
        score=1.0,
        reasoning_gain=0.1,
        estimated_cost=0.0,
    )


class GoodClient:
    model = "good-model"

    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return self.reply


def test_gateway_generate_traced_returns_provenance_and_forwards_context(
    monkeypatch,
):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "0")
    gateway = LLMGateway()
    route_calls = []

    def fake_route(*args, **kwargs):
        route_calls.append(kwargs)
        return _gateway_decision()

    client = GoodClient("TRACED_OK")
    gateway.route = fake_route
    gateway._client = lambda provider, model, timeout: client
    gateway._receipt = lambda **kwargs: None

    traced = gateway.generate_traced(
        [{"role": "user", "content": "hello"}],
        task="reasoning",
        require_reasoning=True,
        min_context_tokens=9000,
    )
    assert traced["status"] == "COMPLETED"
    assert traced["content"] == "TRACED_OK"
    assert traced["provider"] == "llamacpp"
    assert traced["model"] == "good-model"
    assert traced["model_id"] == "good"
    assert traced["route"] == "ROUTE_REASONING"
    assert traced["attempts"] == 1
    assert traced["degraded"] is False
    assert traced["trace_id"]
    assert route_calls[0]["min_context_tokens"] == 9000
    assert client.calls[0]["messages"] == [
        {"role": "user", "content": "hello"}
    ]
    assert gateway.chat(
        [{"role": "user", "content": "hello"}], task="reasoning"
    ) == "TRACED_OK"


def test_gateway_backend_service_uses_existing_gateway_path(monkeypatch):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "0")
    gateway = LLMGateway()
    route_calls = []
    gateway.route = lambda *args, **kwargs: (
        route_calls.append(kwargs) or _gateway_decision()
    )
    client = GoodClient(json.dumps({"status": "ok", "score": 0.8}))
    gateway._client = lambda provider, model, timeout: client
    gateway._receipt = lambda **kwargs: None
    service = ModelInferenceService(gateway=gateway)

    result = service.structured_complete(make_request())
    assert result["status"] == "COMPLETED"
    assert result["content"] == {"status": "ok", "score": 0.8}
    assert result["provenance"]["source"] == "live_gateway"
    assert result["provenance"]["test_fixture"] is False
    assert result["provenance"]["live_inference_performed"] is True
    assert result["provenance"]["provider"] == "llamacpp"
    assert result["provenance"]["model"] == "good-model"
    assert result["provenance"]["model_id"] == "good"
    assert result["provenance"]["route"] == "ROUTE_REASONING"
    assert route_calls[0]["min_context_tokens"] == result["min_context_tokens"]
    assert route_calls[0]["min_context_tokens"] > 0
    assert route_calls[0]["require_reasoning"] is True
    assert client.calls[0]["max_tokens"] == 200

    failing_gateway = LLMGateway()
    failing_gateway.route = lambda *args, **kwargs: _gateway_decision()
    failing_gateway._client = lambda provider, model, timeout: GoodClient(
        json.dumps({"error": "HTTP 503 Service Unavailable"})
    )
    failing_gateway._receipt = lambda **kwargs: None
    failed = ModelInferenceService(gateway=failing_gateway).structured_complete(
        make_request()
    )
    assert failed["status"] == "UNAVAILABLE"
    assert failed["failure_class"] == "provider_unavailable"
    assert failed["provenance"]["source"] == "live_gateway"
    assert failed["provenance"]["live_inference_performed"] is True


def test_inference_service_validates_requests_and_configuration():
    assert validate_structured_output(
        {"status": "ok", "score": 1}, SCHEMA
    ) == []
    assert validate_structured_output(
        {"status": "ok", "score": True}, SCHEMA
    ) == ["invalid_type:score:number"]
    with pytest.raises(ValueError, match="ambiguous_inference_backend"):
        ModelInferenceService(
            backend=ScriptedBackend(["{}"]), gateway=LLMGateway()
        )
    service = ModelInferenceService(backend=ScriptedBackend(["{}"]))
    with pytest.raises(ValueError, match="inference_system_required"):
        service.structured_complete(make_request(system=" "))
    with pytest.raises(ValueError, match="inference_messages_invalid"):
        service.structured_complete(make_request(messages=()))
    with pytest.raises(ValueError, match="inference_message_role_invalid"):
        service.structured_complete(make_request(
            messages=({"role": "tool", "content": "x"},)
        ))
    with pytest.raises(ValueError, match="inference_schema_invalid"):
        service.structured_complete(make_request(schema={"x": "nonsense"}))
    with pytest.raises(ValueError, match="inference_max_output_tokens_invalid"):
        service.structured_complete(make_request(max_output_tokens=5000))
    with pytest.raises(ValueError, match="inference_request_invalid"):
        service.structured_complete({"task": "x"})
    assert service.describe()["source"] == "test_fixture"
    assert service.describe()["cancellation_supported"] is False
