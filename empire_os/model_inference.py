"""Provider-independent structured model inference for ATHENA.

This module composes the existing model owners instead of adding another
execution runtime:

- ``model_registry`` owns model/provider capability records, pricing and health;
- ``model_router`` owns task-aware model selection and context-window fit;
- ``llm_gateway`` owns provider adapters, bounded retries, fallback, receipts
  and provider circuit behaviour.

``ModelInferenceService`` adds the shared contracts ATHENA cognitive consumers
need: explicit request/result envelopes, JSON schema validation with bounded
repair, context-budget preflight, bounded concurrency, failure classification,
provenance, request traces and in-memory metrics. It never grants execution
authority. A deterministic test backend can be injected; its ``source`` must be
``test_fixture`` so fixture output is never mistaken for live inference.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from hashlib import sha256
import json
import math
import threading
import time
import uuid
from typing import Any, Mapping, Protocol, Sequence

from empire_os.llm_gateway import LLMGateway
from empire_os.model_health import classify_inference_failure

SCHEMA_VERSION = "athena.model_inference.v1"
RESULT_STATUSES = frozenset({
    "COMPLETED",
    "INVALID_OUTPUT",
    "UNAVAILABLE",
    "CONTEXT_BUDGET_EXCEEDED",
})
FIELD_TYPES = frozenset({
    "string",
    "number",
    "integer",
    "boolean",
    "array",
    "object",
    "any",
})
STAKES = frozenset({"normal", "high", "critical"})
MESSAGE_ROLES = frozenset({"user", "assistant"})

MAX_MESSAGES = 32
MAX_SCHEMA_FIELDS = 32
MAX_OUTPUT_TOKENS_DEFAULT = 2048
MAX_OUTPUT_TOKENS_CEILING = 8192
MAX_CONTEXT_TOKENS_DEFAULT = 120_000
MAX_CONTEXT_TOKENS_CEILING = 2_000_000
MIN_CONTEXT_TOKENS = 1_000
STRUCTURED_ATTEMPTS_DEFAULT = 2
STRUCTURED_ATTEMPTS_CEILING = 3
MAX_CONCURRENCY_DEFAULT = 4
MAX_CONCURRENCY_CEILING = 16
MAX_MESSAGE_CHARS = 200_000
MAX_SYSTEM_CHARS = 200_000


def estimate_text_tokens(text: str) -> int:
    """Conservative character-based token estimate; never claims tokenizer accuracy."""
    if not text:
        return 0
    return (len(text) + 3) // 4


def estimate_messages_tokens(
    messages: Sequence[Mapping[str, Any]],
    system: str = "",
) -> int:
    total = estimate_text_tokens(system)
    for message in messages:
        if isinstance(message, Mapping):
            total += estimate_text_tokens(str(message.get("content", ""))) + 4
    return total


def _type_matches(value: Any, base: str) -> bool:
    if base == "any":
        return True
    if base == "string":
        return isinstance(value, str)
    if base == "boolean":
        return isinstance(value, bool)
    if base == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        )
    if base == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if base == "array":
        return isinstance(value, list)
    if base == "object":
        return isinstance(value, Mapping)
    return False


def validate_structured_output(
    payload: Any,
    schema: Mapping[str, str],
) -> list[str]:
    """Validate a JSON object against a flat required-field type schema.

    A trailing ``?`` marks a nullable optional field. Nested semantics remain
    the responsibility of the calling capability.
    """
    if not isinstance(schema, Mapping) or not schema:
        raise ValueError("inference_schema_invalid")
    for key, spec in schema.items():
        if not isinstance(key, str) or not key or not isinstance(spec, str):
            raise ValueError("inference_schema_invalid")
        base = spec[:-1] if spec.endswith("?") else spec
        if base not in FIELD_TYPES:
            raise ValueError("inference_schema_invalid")
    if not isinstance(payload, Mapping):
        return ["response_not_a_json_object"]
    errors: list[str] = []
    for key, spec in schema.items():
        optional = spec.endswith("?")
        base = spec[:-1] if optional else spec
        if key not in payload:
            if not optional:
                errors.append(f"missing_field:{key}")
            continue
        value = payload[key]
        if value is None and optional:
            continue
        if not _type_matches(value, base):
            errors.append(f"invalid_type:{key}:{base}")
    return errors


@dataclass(frozen=True)
class InferenceRequest:
    task: str
    system: str
    messages: tuple[Mapping[str, Any], ...]
    schema_name: str
    schema: Mapping[str, str]
    max_output_tokens: int = MAX_OUTPUT_TOKENS_DEFAULT
    temperature: float = 0.2
    stakes: str = "normal"
    require_reasoning: bool = True
    max_context_tokens: int = MAX_CONTEXT_TOKENS_DEFAULT
    timeout_seconds: int | None = None


class InferenceBackendFailure(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        details: Mapping[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.details = dict(details or {})


class InferenceBackend(Protocol):
    backend_id: str
    source: str

    def complete(
        self,
        request: InferenceRequest,
        *,
        min_context_tokens: int,
        trace_id: str,
    ) -> dict[str, Any]:
        ...


def _parse_json_object(text: str) -> tuple[dict[str, Any] | None, str | None]:
    if not isinstance(text, str) or not text.strip():
        return None, "empty_response"
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`").strip()
        if cleaned[:4].lower() == "json":
            cleaned = cleaned[4:].strip()
    try:
        parsed = json.loads(cleaned)
    except (json.JSONDecodeError, TypeError):
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            return None, "invalid_json"
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except (json.JSONDecodeError, TypeError):
            return None, "invalid_json"
    if not isinstance(parsed, dict):
        return None, "response_not_a_json_object"
    return parsed, None


class GatewayModelInferenceBackend:
    """Live provider adapter backed by the existing LLMGateway owner.

    Routing, retries, model fallback, receipts and provider circuit state stay
    in ``LLMGateway``. The backend only translates its result envelope.
    """

    backend_id = "llm_gateway"
    source = "live_gateway"

    def __init__(self, gateway: LLMGateway | None = None) -> None:
        self.gateway = gateway or LLMGateway()

    def complete(
        self,
        request: InferenceRequest,
        *,
        min_context_tokens: int,
        trace_id: str,
    ) -> dict[str, Any]:
        extra_kwargs: dict[str, Any] = {}
        if request.timeout_seconds is not None:
            extra_kwargs["timeout_seconds"] = request.timeout_seconds
        result = self.gateway.generate_traced(
            [dict(message) for message in request.messages],
            task=request.task,
            system=request.system,
            temperature=request.temperature,
            max_tokens=request.max_output_tokens,
            stakes=request.stakes,
            require_reasoning=request.require_reasoning,
            min_context_tokens=min_context_tokens,
            **extra_kwargs,
        )
        if result.get("status") != "COMPLETED":
            raise InferenceBackendFailure(
                str(
                    result.get("error")
                    or result.get("failure_class")
                    or "inference_backend_failed"
                ),
                details=result,
            )
        return {
            "content": result.get("content"),
            "provider": result.get("provider"),
            "model": result.get("model"),
            "model_id": result.get("model_id"),
            "model_version": result.get("model_version"),
            "route": result.get("route"),
            "backend_attempts": int(result.get("attempts") or 0),
            "fallback_count": int(result.get("fallback_count") or 0),
            "degraded": bool(result.get("degraded")),
            "timeout_seconds": result.get("timeout_seconds"),
            "effective_timeout_seconds": result.get(
                "effective_timeout_seconds", result.get("timeout_seconds")
            ),
            "deadline_exceeded": bool(result.get("deadline_exceeded")),
            "circuit_recovered": bool(result.get("circuit_recovered")),
        }


class ModelInferenceService:
    """Structured inference facade over an injected provider backend."""

    def __init__(
        self,
        *,
        backend: InferenceBackend | None = None,
        gateway: LLMGateway | None = None,
        max_concurrency: int = MAX_CONCURRENCY_DEFAULT,
        max_context_tokens: int = MAX_CONTEXT_TOKENS_DEFAULT,
        max_output_tokens: int = MAX_OUTPUT_TOKENS_DEFAULT,
        structured_attempts: int = STRUCTURED_ATTEMPTS_DEFAULT,
    ) -> None:
        if backend is not None and gateway is not None:
            raise ValueError("ambiguous_inference_backend")
        self.backend = backend if backend is not None else GatewayModelInferenceBackend(gateway)
        if not callable(getattr(self.backend, "complete", None)):
            raise ValueError("inference_backend_invalid")
        for name, value, low, high in (
            ("max_concurrency", max_concurrency, 1, MAX_CONCURRENCY_CEILING),
            ("max_context_tokens", max_context_tokens, MIN_CONTEXT_TOKENS, MAX_CONTEXT_TOKENS_CEILING),
            ("max_output_tokens", max_output_tokens, 1, MAX_OUTPUT_TOKENS_CEILING),
            ("structured_attempts", structured_attempts, 1, STRUCTURED_ATTEMPTS_CEILING),
        ):
            if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
                raise ValueError(f"{name}_invalid")
        self.backend_id = str(getattr(self.backend, "backend_id", "unknown"))[:64]
        self.source = str(getattr(self.backend, "source", "unknown"))[:64]
        self.max_concurrency = max_concurrency
        self.max_context_tokens = max_context_tokens
        self.max_output_tokens = max_output_tokens
        self.structured_attempts = structured_attempts
        self._semaphore = threading.BoundedSemaphore(max_concurrency)
        self._metrics_lock = threading.Lock()
        self._metrics: dict[str, Any] = {
            "requests": 0,
            "completed": 0,
            "invalid_output": 0,
            "unavailable": 0,
            "context_budget_exceeded": 0,
            "backend_attempts": 0,
            "structured_retries": 0,
            "total_latency_ms": 0.0,
            "by_task": {},
            "failure_classes": {},
        }

    def describe(self) -> dict[str, Any]:
        return {
            "schema_version": SCHEMA_VERSION,
            "backend_id": self.backend_id,
            "source": self.source,
            "test_fixture": self.source == "test_fixture",
            "live_gateway_connected": self.source == "live_gateway",
            "structured_output_enforced": True,
            "streaming_supported": False,
            "cancellation_supported": False,
            "request_deadline_supported": True,
            "deadline_scope": "end_to_end_request_deadline_in_llm_gateway",
            "cooperative_cancellation_supported": False,
            "max_concurrency": self.max_concurrency,
            "max_context_tokens": self.max_context_tokens,
            "max_output_tokens": self.max_output_tokens,
            "structured_attempts": self.structured_attempts,
            "execution_authority": "none",
        }

    def metrics(self) -> dict[str, Any]:
        with self._metrics_lock:
            snapshot = json.loads(json.dumps(self._metrics))
        return {
            "schema_version": SCHEMA_VERSION,
            "backend_id": self.backend_id,
            "source": self.source,
            **snapshot,
        }

    def health(self) -> dict[str, Any]:
        snapshot = self.metrics()
        requests = snapshot["requests"]
        if requests == 0:
            status = "unknown"
        elif snapshot["unavailable"] and not snapshot["completed"]:
            status = "unavailable"
        elif snapshot["unavailable"] or snapshot["invalid_output"]:
            status = "degraded"
        else:
            status = "healthy"
        return {
            "status": status,
            "requests": requests,
            "completed": snapshot["completed"],
            "invalid_output": snapshot["invalid_output"],
            "unavailable": snapshot["unavailable"],
            "context_budget_exceeded": snapshot["context_budget_exceeded"],
            "backend_id": self.backend_id,
            "source": self.source,
            "failure_classes": dict(snapshot["failure_classes"]),
            "execution_authority": "none",
        }

    def _validate_request(self, request: InferenceRequest) -> int:
        if not isinstance(request, InferenceRequest):
            raise ValueError("inference_request_invalid")
        if not isinstance(request.task, str) or not 1 <= len(request.task.strip()) <= 64:
            raise ValueError("inference_task_invalid")
        if not isinstance(request.system, str) or not request.system.strip():
            raise ValueError("inference_system_required")
        if len(request.system) > MAX_SYSTEM_CHARS:
            raise ValueError("inference_system_too_long")
        if not isinstance(request.schema_name, str) or not 1 <= len(request.schema_name.strip()) <= 128:
            raise ValueError("inference_schema_name_invalid")
        messages = request.messages
        if isinstance(messages, (str, bytes)) or not isinstance(messages, Sequence):
            raise ValueError("inference_messages_invalid")
        if not 1 <= len(messages) <= MAX_MESSAGES:
            raise ValueError("inference_messages_invalid")
        has_user_message = False
        for message in messages:
            if not isinstance(message, Mapping):
                raise ValueError("inference_message_invalid")
            if message.get("role") not in MESSAGE_ROLES:
                raise ValueError("inference_message_role_invalid")
            content = message.get("content")
            if not isinstance(content, str) or len(content) > MAX_MESSAGE_CHARS:
                raise ValueError("inference_message_content_invalid")
            if message.get("role") == "user":
                has_user_message = True
        if not has_user_message:
            raise ValueError("inference_user_message_required")
        schema = request.schema
        if not isinstance(schema, Mapping) or not 1 <= len(schema) <= MAX_SCHEMA_FIELDS:
            raise ValueError("inference_schema_invalid")
        for key, spec in schema.items():
            if not isinstance(key, str) or not key or not isinstance(spec, str):
                raise ValueError("inference_schema_invalid")
            base = spec[:-1] if spec.endswith("?") else spec
            if base not in FIELD_TYPES:
                raise ValueError("inference_schema_invalid")
        if (
            isinstance(request.max_output_tokens, bool)
            or not isinstance(request.max_output_tokens, int)
            or not 1 <= request.max_output_tokens <= self.max_output_tokens
        ):
            raise ValueError("inference_max_output_tokens_invalid")
        if (
            isinstance(request.temperature, bool)
            or not isinstance(request.temperature, (int, float))
            or not math.isfinite(float(request.temperature))
            or not 0.0 <= float(request.temperature) <= 2.0
        ):
            raise ValueError("inference_temperature_invalid")
        if request.stakes not in STAKES:
            raise ValueError("inference_stakes_invalid")
        if not isinstance(request.require_reasoning, bool):
            raise ValueError("inference_require_reasoning_invalid")
        if (
            isinstance(request.max_context_tokens, bool)
            or not isinstance(request.max_context_tokens, int)
            or not MIN_CONTEXT_TOKENS <= request.max_context_tokens <= MAX_CONTEXT_TOKENS_CEILING
        ):
            raise ValueError("inference_max_context_tokens_invalid")
        if request.timeout_seconds is not None and (
            isinstance(request.timeout_seconds, bool)
            or not isinstance(request.timeout_seconds, int)
            or not 1 <= request.timeout_seconds <= 300
        ):
            raise ValueError("inference_timeout_seconds_invalid")
        return min(request.max_context_tokens, self.max_context_tokens)

    def _estimate_request_tokens(self, request: InferenceRequest) -> int:
        schema_chars = len(json.dumps(dict(request.schema), sort_keys=True))
        return (
            estimate_messages_tokens(request.messages, request.system)
            + (schema_chars + 3) // 4
            + 32
        )

    def _record_metrics(self, base: Mapping[str, Any], request: InferenceRequest) -> None:
        status = str(base.get("status"))
        counter_key = {
            "COMPLETED": "completed",
            "INVALID_OUTPUT": "invalid_output",
            "UNAVAILABLE": "unavailable",
            "CONTEXT_BUDGET_EXCEEDED": "context_budget_exceeded",
        }.get(status)
        latency = float(base.get("latency_ms") or 0.0)
        with self._metrics_lock:
            metrics = self._metrics
            metrics["requests"] += 1
            metrics["backend_attempts"] += int(base.get("attempt_count") or 0)
            metrics["total_latency_ms"] = round(
                metrics["total_latency_ms"] + latency, 1
            )
            if counter_key:
                metrics[counter_key] += 1
            task_row = metrics["by_task"].setdefault(
                request.task,
                {
                    "requests": 0,
                    "completed": 0,
                    "invalid_output": 0,
                    "unavailable": 0,
                    "context_budget_exceeded": 0,
                },
            )
            task_row["requests"] += 1
            if counter_key:
                task_row[counter_key] += 1
            failure_class = base.get("failure_class")
            if isinstance(failure_class, str) and failure_class:
                failure_counts = metrics["failure_classes"]
                failure_counts[failure_class] = (
                    failure_counts.get(failure_class, 0) + 1
                )

    def _apply_failure(
        self,
        base: dict[str, Any],
        details: Mapping[str, Any],
        message: str,
    ) -> None:
        provenance = base["provenance"]
        for key in ("provider", "model", "model_id", "model_version", "route"):
            value = details.get(key)
            if value:
                provenance[key] = value
        backend_attempts = details.get("attempts")
        if isinstance(backend_attempts, int) and not isinstance(backend_attempts, bool):
            provenance["backend_attempts"] = backend_attempts
            if backend_attempts > int(base.get("attempt_count") or 0):
                base["attempt_count"] = backend_attempts
        provenance["degraded"] = True
        provenance["live_inference_performed"] = self.source == "live_gateway"
        base["status"] = "UNAVAILABLE"
        base["failure_class"] = classify_inference_failure(message)
        base["failure_detail"] = str(message or "inference_backend_failure")[:300]
        effective_timeout = details.get("effective_timeout_seconds")
        if effective_timeout is None:
            effective_timeout = details.get("timeout_seconds")
        if effective_timeout is not None:
            base["effective_timeout_seconds"] = effective_timeout
            provenance["effective_timeout_seconds"] = effective_timeout
        provenance["deadline_exceeded"] = bool(
            details.get("deadline_exceeded")
        )
        base["deadline_exceeded"] = bool(
            details.get("deadline_exceeded")
        )
        provenance["circuit_recovered"] = bool(
            details.get("circuit_recovered")
        )

    def structured_complete(self, request: InferenceRequest) -> dict[str, Any]:
        """Run one structured inference request and return an explicit envelope.

        Provider/backend failures never raise; they return ``UNAVAILABLE`` with
        a failure class. Only invalid caller requests raise ``ValueError``.
        """
        effective_max_context = self._validate_request(request)
        trace_id = "inf:" + uuid.uuid4().hex
        estimated_input = self._estimate_request_tokens(request)
        min_context_tokens = estimated_input + request.max_output_tokens
        base: dict[str, Any] = {
            "schema_version": SCHEMA_VERSION,
            "trace_id": trace_id,
            "task": request.task.strip(),
            "schema_name": request.schema_name.strip(),
            "status": None,
            "content": None,
            "validation_errors": [],
            "failure_class": None,
            "failure_detail": None,
            "attempt_count": 0,
            "repair_attempts": 0,
            "estimated_input_tokens": estimated_input,
            "min_context_tokens": min_context_tokens,
            "max_context_tokens": effective_max_context,
            "timeout_seconds": request.timeout_seconds,
            "effective_timeout_seconds": None,
            "deadline_exceeded": False,
            "raw_output_chars": 0,
            "raw_output_digest": None,
            "latency_ms": 0.0,
            "structured_output_enforced": True,
            "provenance": {
                "backend_id": self.backend_id,
                "source": self.source,
                "test_fixture": self.source == "test_fixture",
                "live_inference_performed": False,
                "provider": None,
                "model": None,
                "model_id": None,
                "model_version": None,
                "route": None,
                "degraded": False,
                "backend_attempts": 0,
                "fallback_count": 0,
                "requested_timeout_seconds": request.timeout_seconds,
                "effective_timeout_seconds": None,
                "deadline_exceeded": False,
                "circuit_recovered": False,
            },
            "execution_authority": "none",
            "execution_performed": False,
        }
        if min_context_tokens > effective_max_context:
            base["status"] = "CONTEXT_BUDGET_EXCEEDED"
            base["failure_class"] = "context_budget_exceeded"
            self._record_metrics(base, request)
            return base
        if not self._semaphore.acquire(blocking=False):
            base["status"] = "UNAVAILABLE"
            base["failure_class"] = "concurrency_limit"
            base["provenance"]["degraded"] = True
            self._record_metrics(base, request)
            return base
        started = time.monotonic()
        try:
            self._execute(
                request,
                base,
                trace_id=trace_id,
                min_context_tokens=min_context_tokens,
            )
        finally:
            self._semaphore.release()
        base["latency_ms"] = round((time.monotonic() - started) * 1000, 1)
        self._record_metrics(base, request)
        return base

    def _execute(
        self,
        request: InferenceRequest,
        base: dict[str, Any],
        *,
        trace_id: str,
        min_context_tokens: int,
    ) -> None:
        working_messages = [dict(message) for message in request.messages]
        working_messages.append({
            "role": "user",
            "content": (
                "Return one JSON object only. No markdown fences, no prose and no "
                "hidden reasoning. Required fields and JSON types: "
                + json.dumps(dict(request.schema), sort_keys=True)
            ),
        })
        last_errors: list[str] = []
        for attempt in range(1, self.structured_attempts + 1):
            current = replace(request, messages=tuple(working_messages))
            base["attempt_count"] = attempt
            try:
                response = self.backend.complete(
                    current,
                    min_context_tokens=min_context_tokens,
                    trace_id=trace_id,
                )
            except InferenceBackendFailure as exc:
                self._apply_failure(base, exc.details, str(exc))
                base["repair_attempts"] = max(0, attempt - 1)
                return
            except Exception as exc:
                self._apply_failure(base, {}, f"{type(exc).__name__}: {exc}")
                base["repair_attempts"] = max(0, attempt - 1)
                return
            if not isinstance(response, Mapping):
                self._apply_failure(base, {}, "inference_backend_invalid_response")
                base["repair_attempts"] = max(0, attempt - 1)
                return
            effective_timeout = response.get("effective_timeout_seconds")
            if effective_timeout is None:
                effective_timeout = response.get("timeout_seconds")
            base["effective_timeout_seconds"] = effective_timeout
            base["deadline_exceeded"] = bool(response.get("deadline_exceeded"))
            base["provenance"].update({
                "provider": response.get("provider"),
                "model": response.get("model"),
                "model_id": response.get("model_id"),
                "model_version": response.get("model_version"),
                "route": response.get("route"),
                "degraded": bool(response.get("degraded")),
                "backend_attempts": int(response.get("backend_attempts") or 0),
                "fallback_count": int(response.get("fallback_count") or 0),
                "live_inference_performed": self.source == "live_gateway",
                "effective_timeout_seconds": effective_timeout,
                "deadline_exceeded": bool(response.get("deadline_exceeded")),
                "circuit_recovered": bool(response.get("circuit_recovered")),
            })
            response_status = response.get("status")
            if response_status not in (None, "COMPLETED"):
                self._apply_failure(
                    base,
                    response,
                    str(response.get("error") or response_status),
                )
                base["repair_attempts"] = max(0, attempt - 1)
                return
            content = response.get("content")
            raw_text = content if isinstance(content, str) else (
                "" if content is None else str(content)
            )
            base["raw_output_chars"] = len(raw_text)
            base["raw_output_digest"] = (
                sha256(raw_text.encode("utf-8")).hexdigest() if raw_text else None
            )
            parsed, parse_error = _parse_json_object(raw_text)
            if parse_error:
                errors = [parse_error]
            else:
                errors = validate_structured_output(parsed, request.schema)
            if not errors:
                base["status"] = "COMPLETED"
                base["content"] = parsed
                base["validation_errors"] = []
                base["failure_class"] = None
                base["repair_attempts"] = max(0, attempt - 1)
                return
            last_errors = errors
            if attempt < self.structured_attempts:
                with self._metrics_lock:
                    self._metrics["structured_retries"] += 1
                working_messages.append({
                    "role": "assistant",
                    "content": raw_text[:2000] or "(empty response)",
                })
                working_messages.append({
                    "role": "user",
                    "content": (
                        "Your previous response did not satisfy the required JSON "
                        "schema. Errors: " + ", ".join(errors) + ". Return only "
                        "the corrected JSON object."
                    ),
                })
        base["status"] = "INVALID_OUTPUT"
        base["failure_class"] = "invalid_structured_output"
        base["validation_errors"] = last_errors[:10]
        base["repair_attempts"] = max(0, base["attempt_count"] - 1)
