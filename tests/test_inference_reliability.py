import json
import threading
from types import SimpleNamespace

import pytest

from empire_os.llm_gateway import LLMGateway
from empire_os.model_health import (
    FAILURE_CLASSES,
    ModelHealth,
    classify_inference_failure,
)
from empire_os.model_inference import (
    InferenceRequest,
    ModelInferenceService,
)


def decision(model_id, provider):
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


class HardFail:
    model = "bad-model"

    def chat(self, **kwargs):
        return json.dumps({
            "error": "zen_failed HTTP 403 FreeTierError",
        })


class Good:
    model = "good-model"

    def chat(self, **kwargs):
        return "EMPIRE_FALLBACK_OK"


class TimedOut:
    model = "timeout-model"

    def chat(self, **kwargs):
        return json.dumps({"error": "request timed out"})


class RecordingClient:
    def __init__(self, reply):
        self.reply = reply
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(kwargs)
        return self.reply


def make_request(**overrides):
    kwargs = {
        "task": "reasoning",
        "system": "You are a test inference endpoint.",
        "messages": ({"role": "user", "content": "hello"},),
        "schema_name": "test.structured.v1",
        "schema": {"status": "string", "score": "number"},
        "max_output_tokens": 200,
    }
    kwargs.update(overrides)
    return InferenceRequest(**kwargs)


def test_health_aggregates_failure_classes_latencies_tasks_and_routing(tmp_path):
    receipts = tmp_path / "receipts.jsonl"
    health_path = tmp_path / "model_health.json"
    events = []
    base_ts = 1700000000.0
    for index, latency in enumerate([100, 105, 110, 115, 120, 125]):
        events.append({
            "ts": base_ts + index * 10,
            "task": "reasoning",
            "route": "ROUTE_REASONING",
            "provider": "p1",
            "model": "fast",
            "ok": True,
            "latency_ms": latency,
            "trace_id": f"t-{index}",
        })
    for index in range(6):
        event = {
            "ts": base_ts + index * 5,
            "task": "reasoning",
            "route": "ROUTE_FALLBACK",
            "provider": "p2",
            "model": "slow",
            "ok": index < 4,
            "latency_ms": 300 + index,
        }
        if index == 4:
            event["error"] = "HTTP 429 rate limit exceeded"
        elif index == 5:
            event["failure_class"] = "timeout"
            event["error"] = "request timed out"
        events.append(event)
    for index in range(2):
        events.append({
            "ts": base_ts + index,
            "task": "reasoning",
            "route": "ROUTE_REASONING",
            "provider": "p3",
            "model": "few",
            "ok": True,
            "latency_ms": 50,
        })
    events.append({
        "ts": base_ts + 1,
        "task": "classification",
        "route": "ROUTE_FAST",
        "provider": "p1",
        "model": "fast",
        "ok": True,
        "latency_ms": 20,
    })
    receipts.write_text(
        "\n".join(json.dumps(event) for event in events)
        + "\nnot-json\n\n[]\n",
        encoding="utf-8",
    )

    health = ModelHealth(receipt_path=receipts, health_path=health_path)
    health.load_receipts()
    health.load_receipts()  # reload is idempotent, not cumulative
    state = health.calculate()

    fast = state["p1:fast"]
    assert fast["samples"] == 7
    assert fast["successes"] == 7
    assert fast["failures"] == 0
    assert fast["success_rate"] == 1.0
    assert fast["status"] == "healthy"
    assert fast["latency_p50_ms"] == 110.0
    assert fast["latency_p95_ms"] == 125.0
    assert fast["max_latency_ms"] == 125.0
    assert fast["routes"] == {
        "route_fast": 1,
        "route_reasoning": 6,
    }
    assert fast["failure_classes"] == {}
    assert fast["tasks"]["reasoning"]["samples"] == 6
    assert fast["tasks"]["reasoning"]["avg_latency_ms"] == 112.5
    assert fast["tasks"]["classification"]["samples"] == 1
    assert fast["throughput_per_minute"] is not None
    assert fast["last_success_at"] == base_ts + 50

    slow = state["p2:slow"]
    assert slow["samples"] == 6
    assert slow["failures"] == 2
    assert slow["failure_classes"] == {
        "rate_limited": 1,
        "timeout": 1,
    }
    assert slow["status"] == "degraded"
    assert slow["last_failure_at"] == base_ts + 25
    assert all(
        label in FAILURE_CLASSES for label in slow["failure_classes"]
    )

    health.save()
    saved = json.loads(health_path.read_text(encoding="utf-8"))
    assert saved["schema_version"] == "model_health.v1"
    assert saved["models"]["p3:few"]["samples"] == 2

    comparison = health.routing_comparison(task="reasoning", min_samples=5)
    assert comparison["schema_version"] == "model_routing_comparison.v1"
    assert comparison["task"] == "reasoning"
    assert comparison["minimum_samples"] == 5
    assert comparison["eligible_count"] == 2
    assert [row["provider_model"] for row in comparison["ranked"]] == [
        "p1:fast",
        "p2:slow",
    ]
    assert comparison["ranked"][0]["success_rate"] == 1.0
    assert comparison["ranked"][1]["failure_classes"] == {
        "rate_limited": 1,
        "timeout": 1,
    }
    assert comparison["insufficient_samples"] == ["p3:few"]
    assert "observational" in comparison["evidence_basis"]
    assert comparison["execution_authority"] == "none"

    wider = health.routing_comparison(task="reasoning", min_samples=2)
    assert wider["eligible_count"] == 3
    assert [row["provider_model"] for row in wider["ranked"]] == [
        "p3:few",
        "p1:fast",
        "p2:slow",
    ]
    empty = health.routing_comparison(task="unknown-task")
    assert empty["compared_count"] == 0
    assert empty["ranked"] == []
    with pytest.raises(ValueError, match="routing_comparison_min_samples_invalid"):
        health.routing_comparison(min_samples=-1)
    with pytest.raises(ValueError, match="routing_comparison_task_invalid"):
        health.routing_comparison(task=" ")


def test_routing_comparison_task_filter_isolates_failure_classes(tmp_path):
    receipts = tmp_path / "receipts.jsonl"
    events = []
    for index in range(5):
        events.append({
            "ts": 1700000000.0 + index,
            "task": "reasoning",
            "route": "ROUTE_REASONING",
            "provider": "p",
            "model": "m",
            "ok": True,
            "latency_ms": 10,
        })
        events.append({
            "ts": 1700000000.0 + index,
            "task": "classification",
            "route": "ROUTE_FAST",
            "provider": "p",
            "model": "m",
            "ok": False,
            "latency_ms": 10,
            "error": "request timed out",
        })
    receipts.write_text(
        "\n".join(json.dumps(event) for event in events) + "\n",
        encoding="utf-8",
    )
    health = ModelHealth(
        receipt_path=receipts,
        health_path=tmp_path / "health.json",
    )
    health.load_receipts()
    state = health.calculate()
    row = state["p:m"]
    assert row["failure_classes"] == {"timeout": 5}
    assert row["tasks"]["reasoning"]["failure_classes"] == {}
    assert row["tasks"]["classification"]["failure_classes"] == {
        "timeout": 5,
    }

    reasoning = health.routing_comparison(task="reasoning", min_samples=5)
    assert reasoning["ranked"][0]["failure_classes"] == {}
    assert reasoning["ranked"][0]["success_rate"] == 1.0
    classification = health.routing_comparison(
        task="classification", min_samples=5
    )
    assert classification["ranked"][0]["failure_classes"] == {
        "timeout": 5,
    }
    assert classification["ranked"][0]["success_rate"] == 0.0


def test_failure_taxonomy_is_shared_between_gateway_and_inference():
    samples = {
        "request timed out": "timeout",
        "request_deadline_exceeded": "timeout",
        "HTTP 429 rate limit": "rate_limited",
        "HTTP 403 forbidden": "authentication_or_permission",
        "no_policy_eligible_llm_models": "no_eligible_model",
        "context window exceeded": "budget_or_context",
        "HTTP 503 Service Unavailable": "provider_unavailable",
        "mystery failure": "inference_backend_error",
    }
    for message, expected in samples.items():
        assert classify_inference_failure(message) == expected
        assert classify_inference_failure(message) in FAILURE_CLASSES


def test_gateway_circuit_cooldown_half_open_recovery_and_reset(
    monkeypatch,
):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "1")
    now = [0.0]
    gateway = LLMGateway(
        circuit_cooldown_seconds=30,
        clock=lambda: now[0],
    )
    route_calls = []
    opencode_ok = {"value": False}

    def fake_route(*args, **kwargs):
        route_calls.append(dict(kwargs))
        excluded = kwargs.get("excluded_providers") or set()
        if "opencode" not in excluded:
            return decision("bad", "opencode")
        return decision("good", "llamacpp")

    gateway.route = fake_route
    gateway._client = (
        lambda provider, model, timeout: (
            Good()
            if provider == "llamacpp"
            else (Good() if opencode_ok["value"] else HardFail())
        )
    )
    gateway._receipt = lambda **kwargs: None
    messages = [{"role": "user", "content": "test"}]

    assert gateway.chat(messages) == "EMPIRE_FALLBACK_OK"
    assert "opencode" in gateway._runtime_blocked_providers
    state = gateway.circuit_state()
    assert state["cooldown_seconds"] == 30.0
    assert state["providers"]["opencode"]["state"] == "open"
    assert state["providers"]["opencode"]["remaining_seconds"] == 30.0
    assert state["open_provider_count"] == 1

    # During cooldown the provider is excluded before routing.
    now[0] = 10.0
    route_calls.clear()
    assert gateway.chat(messages) == "EMPIRE_FALLBACK_OK"
    assert len(route_calls) == 1
    assert "opencode" in (route_calls[0].get("excluded_providers") or set())

    # After cooldown the circuit is half-open and ready for one probe.
    now[0] = 31.0
    ready = gateway.circuit_state()
    assert ready["providers"]["opencode"]["state"] == "half_open_ready"

    # A failed half-open probe re-opens the circuit with a fresh cooldown.
    assert gateway.chat(messages) == "EMPIRE_FALLBACK_OK"
    reopened = gateway.circuit_state()
    assert reopened["providers"]["opencode"]["state"] == "open"
    assert reopened["providers"]["opencode"]["open_count"] == 2
    assert reopened["providers"]["opencode"]["remaining_seconds"] == 30.0

    # A successful half-open probe closes the circuit and reports recovery.
    opencode_ok["value"] = True
    now[0] = 62.0
    traced = gateway.generate_traced(messages)
    assert traced["status"] == "COMPLETED"
    assert traced["provider"] == "opencode"
    assert traced["circuit_recovered"] is True
    assert "opencode" not in gateway._runtime_blocked_providers
    assert gateway.circuit_state()["open_provider_count"] == 0

    # Explicit reset clears manually opened circuit state.
    gateway._open_provider_circuit("opencode")
    assert gateway.circuit_state()["open_provider_count"] == 1
    cleared = gateway.reset_provider_circuit("opencode")
    assert cleared["cleared_providers"] == ["opencode"]
    assert cleared["execution_authority"] == "none"
    assert gateway._runtime_blocked_providers == set()
    with pytest.raises(ValueError, match="provider_required"):
        gateway.reset_provider_circuit(" ")
    with pytest.raises(ValueError, match="circuit_cooldown_seconds_invalid"):
        LLMGateway(circuit_cooldown_seconds=-1)


def test_gateway_receipts_persist_failure_class_and_shared_trace_id(
    tmp_path, monkeypatch,
):
    receipt_path = tmp_path / "receipts.jsonl"
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "1")
    monkeypatch.setenv("LLM_RECEIPT_PATH", str(receipt_path))
    gateway = LLMGateway()

    def fake_route(*args, **kwargs):
        excluded = kwargs.get("excluded_providers") or set()
        if "opencode" not in excluded:
            return decision("bad", "opencode")
        return decision("good", "llamacpp")

    gateway.route = fake_route
    gateway._client = (
        lambda provider, model, timeout: (
            HardFail() if provider == "opencode" else Good()
        )
    )
    traced = gateway.generate_traced(
        [{"role": "user", "content": "test"}]
    )
    assert traced["status"] == "COMPLETED"

    rows = [
        json.loads(line)
        for line in receipt_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(rows) == 2
    failure_row, success_row = rows
    assert failure_row["ok"] is False
    assert failure_row["failure_class"] == "rate_limited"
    assert failure_row["trace_id"] == traced["trace_id"]
    assert success_row["ok"] is True
    assert success_row["trace_id"] == traced["trace_id"]
    assert "failure_class" not in success_row

    health = ModelHealth(
        receipt_path=receipt_path,
        health_path=tmp_path / "health.json",
    )
    health.load_receipts()
    state = health.calculate()
    assert state["opencode:bad-model"]["failure_classes"] == {
        "rate_limited": 1,
    }
    assert state["llamacpp:good-model"]["successes"] == 1


def test_gateway_deadlines_and_failure_traces(monkeypatch):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "0")
    monkeypatch.setenv("EMPIRE_LLM_TIMEOUT", "60")
    gateway = LLMGateway()
    captured_timeouts = []
    client = RecordingClient(json.dumps({"status": "ok", "score": 0.8}))
    gateway.route = lambda *args, **kwargs: decision("good", "llamacpp")

    def fake_client(provider, model, timeout):
        captured_timeouts.append(timeout)
        return client

    gateway._client = fake_client
    gateway._receipt = lambda **kwargs: None
    service = ModelInferenceService(gateway=gateway)

    result = service.structured_complete(make_request(timeout_seconds=7))
    assert result["status"] == "COMPLETED"
    assert result["timeout_seconds"] == 7
    assert result["effective_timeout_seconds"] == 7
    assert result["deadline_exceeded"] is False
    assert result["provenance"]["requested_timeout_seconds"] == 7
    assert result["provenance"]["effective_timeout_seconds"] == 7
    assert result["provenance"]["deadline_exceeded"] is False
    assert captured_timeouts[-1] == 7
    assert service.describe()["request_deadline_supported"] is True
    assert service.describe()["deadline_scope"] == (
        "end_to_end_request_deadline_in_llm_gateway"
    )
    assert service.describe()["cooperative_cancellation_supported"] is False

    capped_result = service.structured_complete(make_request(timeout_seconds=120))
    assert capped_result["status"] == "COMPLETED"
    assert capped_result["timeout_seconds"] == 120
    assert capped_result["effective_timeout_seconds"] == 60
    assert capped_result["provenance"]["requested_timeout_seconds"] == 120
    assert capped_result["provenance"]["effective_timeout_seconds"] == 60
    assert captured_timeouts[-1] == 60

    short = gateway.generate_traced(
        [{"role": "user", "content": "hello"}], timeout_seconds=5
    )
    assert short["status"] == "COMPLETED"
    assert short["timeout_seconds"] == 5
    assert short["effective_timeout_seconds"] == 5
    assert short["deadline_exceeded"] is False
    assert captured_timeouts[-1] == 5

    capped = gateway.generate_traced(
        [{"role": "user", "content": "hello"}], timeout_seconds=999
    )
    assert capped["timeout_seconds"] == 60
    assert capped["effective_timeout_seconds"] == 60
    assert captured_timeouts[-1] == 60

    with pytest.raises(ValueError, match="timeout_seconds_invalid"):
        gateway.chat(
            [{"role": "user", "content": "hello"}], timeout_seconds=0
        )
    with pytest.raises(ValueError, match="inference_timeout_seconds_invalid"):
        service.structured_complete(make_request(timeout_seconds=301))
    with pytest.raises(ValueError, match="inference_timeout_seconds_invalid"):
        service.structured_complete(make_request(timeout_seconds=True))

    failing = LLMGateway()
    failing.route = lambda *args, **kwargs: decision("slow", "opencode")
    failing._client = lambda provider, model, timeout: TimedOut()
    failing._receipt = lambda **kwargs: None
    timed_out = failing.generate_traced(
        [{"role": "user", "content": "hello"}], timeout_seconds=4
    )
    assert timed_out["status"] == "FAILED"
    assert timed_out["failure_class"] == "timeout"
    assert timed_out["timeout_seconds"] == 4
    assert timed_out["effective_timeout_seconds"] == 4
    assert timed_out["deadline_exceeded"] is False
    assert "request timed out" in timed_out["error"]

    failed_service = ModelInferenceService(gateway=failing).structured_complete(
        make_request(timeout_seconds=4)
    )
    assert failed_service["status"] == "UNAVAILABLE"
    assert failed_service["failure_class"] == "timeout"
    assert failed_service["timeout_seconds"] == 4
    assert failed_service["effective_timeout_seconds"] == 4
    assert failed_service["provenance"]["effective_timeout_seconds"] == 4
    assert failed_service["deadline_exceeded"] is False


def test_gateway_enforces_end_to_end_deadline_across_retries_and_fallback(
    monkeypatch,
):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "3")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "3")
    now = [0.0]
    gateway = LLMGateway(clock=lambda: now[0])
    route_calls = []

    def fake_route(*args, **kwargs):
        route_calls.append(dict(kwargs))
        excluded = kwargs.get("excluded_providers") or set()
        if "opencode" not in excluded:
            return decision("slow", "opencode")
        return decision("good", "llamacpp")

    class SlowTimeout:
        model = "slow-model"

        def chat(self, **kwargs):
            now[0] += 10.0
            return json.dumps({"error": "request timed out"})

    gateway.route = fake_route
    gateway._client = (
        lambda provider, model, timeout: (
            SlowTimeout() if provider == "opencode" else Good()
        )
    )
    gateway._receipt = lambda **kwargs: None

    traced = gateway.generate_traced(
        [{"role": "user", "content": "x"}],
        timeout_seconds=5,
    )
    assert traced["status"] == "FAILED"
    assert traced["failure_class"] == "timeout"
    assert traced["deadline_exceeded"] is True
    assert traced["effective_timeout_seconds"] == 5
    assert traced["attempts"] == 1
    assert len(route_calls) == 1


def test_half_open_probe_is_released_when_aborted(monkeypatch):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "0")
    now = [0.0]
    gateway = LLMGateway(
        circuit_cooldown_seconds=30,
        clock=lambda: now[0],
    )
    gateway.route = lambda *args, **kwargs: decision("bad", "opencode")

    class AbortClient:
        model = "bad-model"

        def chat(self, **kwargs):
            raise KeyboardInterrupt()

    gateway._client = lambda provider, model, timeout: AbortClient()
    gateway._receipt = lambda **kwargs: None
    gateway._open_provider_circuit("opencode")
    now[0] = 31.0

    with pytest.raises(KeyboardInterrupt):
        gateway.chat([{"role": "user", "content": "x"}])
    assert gateway._provider_probe_inflight == set()
    state = gateway.circuit_state()
    assert state["providers"]["opencode"]["state"] == "half_open_ready"

    gateway._client = lambda provider, model, timeout: Good()
    traced = gateway.generate_traced([{"role": "user", "content": "x"}])
    assert traced["status"] == "COMPLETED"
    assert traced["circuit_recovered"] is True
    assert gateway.circuit_state()["open_provider_count"] == 0


def test_half_open_probe_allows_only_one_concurrent_probe(monkeypatch):
    monkeypatch.setenv("EMPIRE_LLM_RETRIES", "0")
    monkeypatch.setenv("EMPIRE_LLM_FALLBACK_MODELS", "1")
    now = [0.0]
    gateway = LLMGateway(
        circuit_cooldown_seconds=30,
        clock=lambda: now[0],
    )
    entered = threading.Event()
    release = threading.Event()
    calls = []

    def fake_route(*args, **kwargs):
        excluded = kwargs.get("excluded_providers") or set()
        if "opencode" in excluded:
            return decision("good", "llamacpp")
        return decision("bad", "opencode")

    class BlockingClient:
        model = "bad-model"

        def chat(self, **kwargs):
            calls.append("opencode")
            entered.set()
            assert release.wait(timeout=5)
            return "PROBE_OK"

    class FallbackClient:
        model = "good-model"

        def chat(self, **kwargs):
            calls.append("llamacpp")
            return "FALLBACK_OK"

    gateway.route = fake_route
    gateway._client = (
        lambda provider, model, timeout: (
            BlockingClient() if provider == "opencode" else FallbackClient()
        )
    )
    gateway._receipt = lambda **kwargs: None
    gateway._open_provider_circuit("opencode")
    now[0] = 31.0

    result = {}

    def probe_call():
        result["probe"] = gateway.chat(
            [{"role": "user", "content": "x"}]
        )

    thread = threading.Thread(target=probe_call)
    thread.start()
    try:
        assert entered.wait(timeout=5)
        assert gateway.chat(
            [{"role": "user", "content": "x"}]
        ) == "FALLBACK_OK"
        state = gateway.circuit_state()
        assert state["providers"]["opencode"]["state"] == (
            "half_open_probe_inflight"
        )
    finally:
        release.set()
        thread.join(timeout=5)
    assert result["probe"] == "PROBE_OK"
    assert calls == ["opencode", "llamacpp"]
    assert gateway.circuit_state()["open_provider_count"] == 0


def test_inference_service_metrics_track_failure_classes():
    class FailingBackend:
        backend_id = "fixture_fail"
        source = "test_fixture"

        def complete(self, request, *, min_context_tokens, trace_id):
            raise RuntimeError("HTTP 401 unauthorized")

    class InvalidBackend:
        backend_id = "fixture_invalid"
        source = "test_fixture"

        def complete(self, request, *, min_context_tokens, trace_id):
            return {
                "content": "{}",
                "provider": "fixture-provider",
                "model": "fixture-model",
                "model_id": "fixture:model",
                "route": "ROUTE_REASONING",
                "backend_attempts": 1,
            }

    class CountingBackend:
        backend_id = "fixture_count"
        source = "test_fixture"

        def __init__(self):
            self.calls = 0

        def complete(self, request, *, min_context_tokens, trace_id):
            self.calls += 1
            return {"content": json.dumps({"status": "ok", "score": 1})}

    failing = ModelInferenceService(backend=FailingBackend())
    failed = failing.structured_complete(make_request())
    assert failed["status"] == "UNAVAILABLE"
    assert failed["failure_class"] == "authentication_or_permission"
    assert failing.metrics()["failure_classes"] == {
        "authentication_or_permission": 1,
    }
    assert failing.health()["failure_classes"] == {
        "authentication_or_permission": 1,
    }

    invalid = ModelInferenceService(backend=InvalidBackend())
    rejected = invalid.structured_complete(make_request())
    assert rejected["status"] == "INVALID_OUTPUT"
    assert invalid.metrics()["failure_classes"] == {
        "invalid_structured_output": 1,
    }

    budget_backend = CountingBackend()
    over_budget = ModelInferenceService(
        backend=budget_backend
    ).structured_complete(make_request(
        messages=({"role": "user", "content": "x" * 5000},),
        max_context_tokens=1000,
    ))
    assert over_budget["status"] == "CONTEXT_BUDGET_EXCEEDED"
    assert budget_backend.calls == 0
