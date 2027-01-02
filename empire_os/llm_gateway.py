"""Empire OS thin LLM execution gateway.

The gateway executes an already-selected route. It does not contain the
business policy for choosing a provider/model.
"""
from __future__ import annotations

import json
import math
import logging
import os
import time
import hashlib
import threading
import uuid
from typing import Any, Callable, Optional
from pathlib import Path

from empire_os.model_health import classify_inference_failure
from empire_os.model_registry import ModelRegistry
from empire_os.model_router import ModelRouter, RouteDecision

logger = logging.getLogger("llm_gateway")


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


class GatewayError(RuntimeError):
    pass


class GeminiClient:
    """Minimal Gemini generateContent adapter.

    The API key is read from /etc/empire_os/llm_secrets/gemini.env or GEMINI_API_KEY.
    """

    def __init__(
        self,
        model: str = "gemini-3.8-flash",
        timeout: int = 60,
    ) -> None:
        self.model = model
        self.timeout = timeout
        self.api_key = self._load_key()
        self.base = (
            "https://generativelanguage.googleapis.com/v1/models/"
            f"{self.model}:generateContent"
        )

    @staticmethod
    def _load_key() -> str:
        path = "/etc/empire_os/llm_secrets/gemini.env"
        try:
            text = Path(path).read_text(encoding="utf-8")
            for line in text.splitlines():
                line = line.strip()
                if line.startswith("GEMINI_API_KEY="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:
            pass
        return os.environ.get("GEMINI_API_KEY", "")

    def chat(
        self,
        messages: list[dict],
        system: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
    ) -> str:
        import urllib.error
        import urllib.request

        if not self.api_key:
            return json.dumps({
                "error": "no_gemini_key",
                "fallback": True,
            })

        contents = []
        if system:
            contents.append({
                "role": "user",
                "parts": [{"text": system}],
            })
            contents.append({
                "role": "model",
                "parts": [{"text": "Understood."}],
            })

        for message in messages:
            role = message.get("role", "user")
            if role == "assistant":
                role = "model"
            elif role not in {"user", "model"}:
                role = "user"

            content = str(message.get("content", ""))
            contents.append({
                "role": role,
                "parts": [{"text": content}],
            })

        payload = {
            "contents": contents,
            "generationConfig": {
                "temperature": temperature,
                "maxOutputTokens": max_tokens,
            },
        }

        req = urllib.request.Request(
            self.base,
            data=json.dumps(payload).encode(),
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
            },
            method="POST",
        )

        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode())
        except (urllib.error.URLError, urllib.error.HTTPError, OSError) as exc:
            return json.dumps({
                "error": f"gemini_request_failed:{exc}",
                "fallback": True,
            })

        candidates = data.get("candidates") or []
        if not candidates:
            return json.dumps({
                "error": "gemini_empty_candidates",
                "fallback": True,
            })

        parts = candidates[0].get("content", {}).get("parts", [])
        text = "".join(
            str(part.get("text", ""))
            for part in parts
            if isinstance(part, dict) and "text" in part
        )

        return text


class LLMGateway:
    """Execution facade behind the registry/router."""

    def __init__(
        self,
        registry: ModelRegistry | None = None,
        router: ModelRouter | None = None,
        *,
        circuit_cooldown_seconds: float | None = None,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self.registry = registry or ModelRegistry()
        self.router = router or ModelRouter(self.registry)
        self.calls = 0
        self.failures = 0

        # Compute-routing safety only. This does not grant business authority.
        self._runtime_blocked_providers: set[str] = set()
        self._bounded_route_receipts: dict[str, dict[str, Any]] = {}
        self._bounded_receipt_lock = threading.Lock()

        if circuit_cooldown_seconds is None:
            try:
                circuit_cooldown_seconds = float(
                    os.environ.get(
                        "EMPIRE_LLM_CIRCUIT_COOLDOWN_SECONDS",
                        "300",
                    )
                )
            except (TypeError, ValueError):
                circuit_cooldown_seconds = 300.0
        if (
            isinstance(circuit_cooldown_seconds, bool)
            or not isinstance(circuit_cooldown_seconds, (int, float))
            or not math.isfinite(float(circuit_cooldown_seconds))
            or float(circuit_cooldown_seconds) < 0
        ):
            raise ValueError("circuit_cooldown_seconds_invalid")
        self.circuit_cooldown_seconds = min(
            float(circuit_cooldown_seconds), 3600.0
        )
        self._clock = clock or time.monotonic
        self._provider_blocked_until: dict[str, float] = {}
        self._provider_open_counts: dict[str, int] = {}
        self._provider_probe_inflight: set[str] = set()
        self._circuit_lock = threading.Lock()

    def policy(self, task: str) -> tuple[str, str]:
        """Compatibility shim.

        New callers should use route(). The compatibility method now resolves
        through the registry instead of the old TASK_ENV task map.
        """
        decision = self.router.route(
            task=task,
            messages=[],
            system=None,
        )
        return decision.model.provider, decision.model.model

    def route(
        self,
        messages: list[dict[str, Any]],
        *,
        task: str = "reasoning",
        system: Optional[str] = None,
        stakes: str = "normal",
        require_reasoning: bool = False,
        require_vision: bool = False,
        budget_remaining: float | None = None,
        remaining_queries: int | None = None,
        excluded_model_ids: set[str] | frozenset[str] | None = None,
        excluded_providers: set[str] | frozenset[str] | None = None,
        untrusted_input: bool = False,
        min_context_tokens: int | None = None,
    ) -> RouteDecision:
        return self.router.route(
            task=task,
            messages=messages,
            system=system,
            stakes=stakes,
            require_reasoning=require_reasoning,
            require_vision=require_vision,
            budget_remaining=budget_remaining,
            remaining_queries=remaining_queries,
            excluded_model_ids=excluded_model_ids,
            excluded_providers=excluded_providers,
            untrusted_input=untrusted_input,
            min_context_tokens=min_context_tokens,
        )

    def _circuit_exclusions(self) -> set[str]:
        now = self._clock()
        excluded: set[str] = set()
        with self._circuit_lock:
            for provider in self._runtime_blocked_providers:
                deadline = self._provider_blocked_until.get(provider)
                if deadline is None or deadline > now:
                    excluded.add(provider)
                elif provider in self._provider_probe_inflight:
                    excluded.add(provider)
        return excluded

    def _claim_half_open_probe(self, provider_key: str) -> bool:
        with self._circuit_lock:
            if provider_key not in self._runtime_blocked_providers:
                return False
            deadline = self._provider_blocked_until.get(provider_key)
            if deadline is not None and deadline > self._clock():
                return False
            if provider_key in self._provider_probe_inflight:
                return False
            self._provider_probe_inflight.add(provider_key)
            return True

    def _open_provider_circuit(self, provider_key: str) -> None:
        now = self._clock()
        with self._circuit_lock:
            self._runtime_blocked_providers.add(provider_key)
            self._provider_blocked_until[provider_key] = (
                now + self.circuit_cooldown_seconds
            )
            self._provider_open_counts[provider_key] = (
                self._provider_open_counts.get(provider_key, 0) + 1
            )
            self._provider_probe_inflight.discard(provider_key)

    def _close_provider_circuit(self, provider_key: str) -> bool:
        with self._circuit_lock:
            was_blocked = provider_key in self._runtime_blocked_providers
            self._runtime_blocked_providers.discard(provider_key)
            self._provider_blocked_until.pop(provider_key, None)
            self._provider_probe_inflight.discard(provider_key)
            return was_blocked

    def _release_probe(self, provider_key: str) -> None:
        with self._circuit_lock:
            self._provider_probe_inflight.discard(provider_key)

    def reset_provider_circuit(
        self,
        provider: str | None = None,
    ) -> dict[str, Any]:
        target = None if provider is None else str(provider).strip().lower()
        if provider is not None and not target:
            raise ValueError("provider_required")
        with self._circuit_lock:
            if target is None:
                cleared = sorted(self._runtime_blocked_providers)
                self._runtime_blocked_providers.clear()
                self._provider_blocked_until.clear()
                self._provider_probe_inflight.clear()
            elif target in self._runtime_blocked_providers:
                cleared = [target]
                self._runtime_blocked_providers.discard(target)
                self._provider_blocked_until.pop(target, None)
                self._provider_probe_inflight.discard(target)
            else:
                cleared = []
        return {
            "schema_version": "empire.llm_circuit_reset.v1",
            "cleared_providers": cleared,
            "execution_authority": "none",
        }

    def circuit_state(self) -> dict[str, Any]:
        now = self._clock()
        providers: dict[str, dict[str, Any]] = {}
        with self._circuit_lock:
            keys = sorted(
                set(self._runtime_blocked_providers)
                | set(self._provider_blocked_until)
            )
            for key in keys:
                blocked = key in self._runtime_blocked_providers
                deadline = self._provider_blocked_until.get(key)
                if not blocked:
                    state = "closed"
                    remaining = 0.0
                elif deadline is None:
                    state = "open"
                    remaining = None
                elif deadline > now:
                    state = "open"
                    remaining = round(deadline - now, 1)
                elif key in self._provider_probe_inflight:
                    state = "half_open_probe_inflight"
                    remaining = 0.0
                else:
                    state = "half_open_ready"
                    remaining = 0.0
                providers[key] = {
                    "state": state,
                    "remaining_seconds": remaining,
                    "open_count": self._provider_open_counts.get(key, 0),
                }
        return {
            "schema_version": "empire.llm_circuit_state.v1",
            "cooldown_seconds": self.circuit_cooldown_seconds,
            "providers": providers,
            "open_provider_count": sum(
                1 for row in providers.values() if row["state"] != "closed"
            ),
            "execution_authority": "none",
        }

    def describe(self) -> dict:
        return {
            "models": self.registry.describe(),
            "providers": self.registry.providers(),
        }

    def _client(self, provider: str, model: str, timeout: int):
        from empire_os.agent_core import (
            OllamaClient,
            OpenRouterClient,
            OpenCodeZenClient,
            ApiClient,
        )

        provider = provider.lower()

        if provider in {"llamacpp", "llama_cpp"}:
            from empire_os.coder.llama_cpp_provider import (
                LlamaCppProvider,
            )

            return LlamaCppProvider(
                base_url=(
                    _env("EMPIRE_LLM_LLAMA_CPP_URL")
                    or _env("EMPIRE_CODER_LLAMA_CPP_URL")
                    or "http://127.0.0.1:11435"
                ),
                timeout_seconds=timeout,
                model=(
                    model
                    or _env("EMPIRE_LLM_LLAMA_CPP_MODEL")
                    or _env("EMPIRE_CODER_LLAMA_CPP_MODEL")
                    or "qwen2.5-coder:1.5b"
                ),
            )

        if provider == "ollama":
            return OllamaClient(
                base_url=(
                    _env("EMPIRE_LLM_OLLAMA_URL")
                    or _env("OLLAMA_BASE_URL")
                    or "http://127.0.0.1:11434"
                ),
                model=model or _env("OLLAMA_MODEL", "qwen2.5-coder:7b"),
                timeout=timeout,
            )

        if provider == "openrouter":
            return OpenRouterClient(
                model=model or _env(
                    "OPENROUTER_MODEL",
                    "cohere/north-mini-code:free",
                ),
                timeout=timeout,
            )

        if provider in {"opencode", "opencode_zen", "zen"}:
            return OpenCodeZenClient(
                model=model or _env(
                    "OPENCODE_ZEN_MODEL",
                    "deepseek-v4-flash-free",
                ),
                timeout=timeout,
            )

        if provider in {"api", "openai_compatible"}:
            base_url = _env("LLM_BASE_URL")
            api_key = _env("LLM_API_KEY") or _env("OPENAI_API_KEY")
            return ApiClient(
                base_url=base_url,
                model=model or _env("LLM_MODEL"),
                timeout=timeout,
                api_key=api_key,
            )

        if provider in {"gemini", "google", "google_gemini"}:
            return GeminiClient(
                model=model or _env("GEMINI_MODEL", "gemini-3.8-flash"),
                timeout=timeout,
            )

        raise GatewayError(f"unknown_llm_provider:{provider}")

    def chat(
        self,
        messages: list[dict],
        *,
        task: str = "reasoning",
        system: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        stakes: str = "normal",
        require_reasoning: bool = False,
        require_vision: bool = False,
        budget_remaining: float | None = None,
        remaining_queries: int | None = None,
        min_context_tokens: int | None = None,
        timeout_seconds: int | None = None,
        trace_out: dict[str, Any] | None = None,
    ) -> str:
        """Execute with bounded health-aware model fallback."""

        timeout = int(
            _env(
                "EMPIRE_LLM_TIMEOUT",
                "60",
            )
        )
        if timeout_seconds is not None:
            if (
                isinstance(timeout_seconds, bool)
                or not isinstance(timeout_seconds, (int, float))
                or not math.isfinite(float(timeout_seconds))
                or float(timeout_seconds) <= 0
            ):
                raise ValueError("timeout_seconds_invalid")
            timeout = max(1, min(timeout, int(timeout_seconds)))

        deadline = self._clock() + float(timeout)
        deadline_exceeded = False

        attempts = max(
            0,
            min(
                int(
                    _env(
                        "EMPIRE_LLM_RETRIES",
                        "2",
                    )
                ),
                5,
            ),
        )

        max_fallbacks = max(
            0,
            min(
                int(
                    _env(
                        "EMPIRE_LLM_FALLBACK_MODELS",
                        "2",
                    )
                ),
                5,
            ),
        )

        excluded_model_ids: set[str] = set()

        excluded_providers = self._circuit_exclusions()

        trace_id = uuid.uuid4().hex
        total_attempts = 0
        total_latency_ms = 0.0

        hard_failure_markers = (
            "http 401",
            "http 403",
            "freetiererror",
            "zen_failed",
            "unauthorized",
            "forbidden",
            "permission denied",
            "no_gemini_key",
            "no_api_key",
            "unknown_llm_provider",
        )

        last_error = ""

        for fallback_index in range(
            max_fallbacks + 1
        ):
            if deadline - self._clock() <= 0:
                deadline_exceeded = True
                last_error = last_error or "request_deadline_exceeded"
                break
            excluded_providers.update(self._circuit_exclusions())
            try:
                decision = self.route(
                    messages,
                    task=task,
                    system=system,
                    stakes=stakes,
                    require_reasoning=require_reasoning,
                    require_vision=require_vision,
                    budget_remaining=budget_remaining,
                    remaining_queries=remaining_queries,
                    excluded_model_ids=excluded_model_ids,
                    excluded_providers=excluded_providers,
                    **(
                        {"min_context_tokens": min_context_tokens}
                        if min_context_tokens is not None
                        else {}
                    ),
                )
            except Exception as exc:
                route_error = (
                    f"{type(exc).__name__}: {exc}"
                )

                if last_error:
                    raise GatewayError(
                        f"{last_error}; "
                        "fallback_route_failed:"
                        f"{route_error}"
                    ) from exc

                raise GatewayError(
                    route_error
                ) from exc

            provider = (
                decision.model.provider
            )

            model = (
                decision.model.model
            )

            model_id = str(
                getattr(
                    decision.model,
                    "model_id",
                    model,
                )
            )

            provider_key = str(provider).lower()
            half_open_probe = False
            if provider_key in self._runtime_blocked_providers:
                if not self._claim_half_open_probe(provider_key):
                    excluded_providers.add(provider_key)
                    continue
                half_open_probe = True

            if deadline - self._clock() <= 0:
                deadline_exceeded = True
                last_error = last_error or "request_deadline_exceeded"
                if half_open_probe:
                    self._release_probe(provider_key)
                break

            for attempt in range(
                attempts + 1
            ):
                remaining = deadline - self._clock()
                if remaining <= 0:
                    deadline_exceeded = True
                    last_error = "request_deadline_exceeded"
                    break
                self.calls += 1
                total_attempts += 1
                latency_ms = None
                attempt_timeout = max(
                    1,
                    int(math.ceil(min(float(timeout), remaining))),
                )

                try:
                    client = self._client(
                        provider,
                        model,
                        attempt_timeout,
                    )

                    kwargs = {
                        "messages": messages,
                        "system": system,
                        "temperature": temperature,
                    }

                    if provider.lower() in {
                        "openrouter",
                        "opencode",
                        "opencode_zen",
                        "zen",
                        "llamacpp",
                        "llama_cpp",
                    }:
                        kwargs[
                            "max_tokens"
                        ] = max_tokens

                    started = (
                        time.monotonic()
                    )

                    result = client.chat(
                        **kwargs
                    )

                    latency_ms = round(
                        (
                            time.monotonic()
                            - started
                        )
                        * 1000,
                        1,
                    )

                    if deadline - self._clock() <= 0:
                        deadline_exceeded = True
                        raise GatewayError(
                            "request_deadline_exceeded"
                        )

                    if (
                        result is None
                        or not str(
                            result
                        ).strip()
                    ):
                        raise GatewayError(
                            "empty_llm_response"
                        )

                    result_text = str(
                        result
                    ).strip()

                    try:
                        parsed = json.loads(
                            result_text
                        )
                    except (
                        json.JSONDecodeError,
                        TypeError,
                    ):
                        parsed = None

                    if (
                        isinstance(
                            parsed,
                            dict,
                        )
                        and parsed.get(
                            "error"
                        )
                    ):
                        raise GatewayError(
                            "provider_error:"
                            f"{parsed.get('error')}"
                        )

                    self._receipt(
                        task=task,
                        route=decision.route,
                        provider=provider,
                        model=getattr(
                            client,
                            "model",
                            model,
                        ),
                        score=decision.score,
                        reasoning_gain=(
                            decision.reasoning_gain
                        ),
                        estimated_cost=(
                            decision.estimated_cost
                        ),
                        ok=True,
                        attempt=attempt + 1,
                        latency_ms=latency_ms,
                        trace_id=trace_id,
                    )

                    circuit_recovered = False
                    if half_open_probe:
                        circuit_recovered = self._close_provider_circuit(
                            provider_key
                        )

                    if latency_ms is not None:
                        total_latency_ms += float(latency_ms)

                    if trace_out is not None:
                        trace_out.update({
                            "content": str(result),
                            "provider": provider,
                            "model": str(
                                getattr(client, "model", model)
                            ),
                            "model_id": model_id,
                            "route": decision.route,
                            "score": decision.score,
                            "reasoning_gain": (
                                decision.reasoning_gain
                            ),
                            "estimated_cost": (
                                decision.estimated_cost
                            ),
                            "attempts": total_attempts,
                            "fallback_count": fallback_index,
                            "latency_ms": round(
                                total_latency_ms, 1
                            ),
                            "trace_id": trace_id,
                            "degraded": (
                                total_attempts > 1
                                or fallback_index > 0
                            ),
                            "attempted": True,
                            "failure_class": None,
                            "timeout_seconds": timeout,
                            "effective_timeout_seconds": timeout,
                            "deadline_exceeded": False,
                            "circuit_recovered": circuit_recovered,
                        })

                    return str(result)

                except Exception as exc:
                    self.failures += 1

                    last_error = (
                        f"{type(exc).__name__}: "
                        f"{exc}"
                    )

                    failure_class = classify_inference_failure(
                        last_error
                    )
                    self._receipt(
                        task=task,
                        route=decision.route,
                        provider=provider,
                        model=model,
                        score=decision.score,
                        reasoning_gain=(
                            decision.reasoning_gain
                        ),
                        estimated_cost=(
                            decision.estimated_cost
                        ),
                        ok=False,
                        attempt=attempt + 1,
                        latency_ms=latency_ms,
                        error=last_error[:300],
                        failure_class=failure_class,
                        trace_id=trace_id,
                    )

                    lower_error = (
                        last_error.lower()
                    )

                    hard_failure = (
                        any(
                            marker in lower_error
                            for marker
                            in hard_failure_markers
                        )
                        or failure_class
                        == "authentication_or_permission"
                    )

                    if half_open_probe:
                        self._open_provider_circuit(provider_key)
                        excluded_providers.add(provider_key)
                        logger.warning(
                            "LLM provider circuit re-opened "
                            "provider=%s model=%s error=%s",
                            provider,
                            model,
                            last_error[:160],
                        )
                        break

                    if hard_failure:
                        self._open_provider_circuit(provider_key)
                        excluded_providers.add(
                            provider_key
                        )

                        logger.warning(
                            "LLM provider circuit opened "
                            "provider=%s model=%s "
                            "error=%s",
                            provider,
                            model,
                            last_error[:160],
                        )

                        break

                    if attempt < attempts:
                        remaining = deadline - self._clock()
                        if remaining <= 0:
                            deadline_exceeded = True
                            last_error = "request_deadline_exceeded"
                            break
                        delay = min(
                            2 ** attempt,
                            8,
                            remaining,
                        )

                        time.sleep(delay)
                        if deadline - self._clock() <= 0:
                            deadline_exceeded = True
                            last_error = "request_deadline_exceeded"
                            break

                except BaseException:
                    if half_open_probe:
                        self._release_probe(provider_key)
                    raise

            excluded_model_ids.add(
                model_id
            )

            if fallback_index < max_fallbacks:
                logger.warning(
                    "LLM fallback task=%s "
                    "failed_model=%s "
                    "failed_provider=%s "
                    "fallback=%d/%d",
                    task,
                    model_id,
                    provider,
                    fallback_index + 1,
                    max_fallbacks,
                )

        if deadline_exceeded and not last_error:
            last_error = "request_deadline_exceeded"
        error_message = last_error or "llm_failed_after_fallback"
        failure_class = (
            "timeout"
            if deadline_exceeded
            else classify_inference_failure(error_message)
        )
        if trace_out is not None:
            trace_out.update({
                "content": None,
                "attempts": total_attempts,
                "trace_id": trace_id,
                "latency_ms": round(total_latency_ms, 1),
                "degraded": True,
                "attempted": total_attempts > 0,
                "failure_class": failure_class,
                "error": error_message,
                "timeout_seconds": timeout,
                "effective_timeout_seconds": timeout,
                "deadline_exceeded": deadline_exceeded,
            })
        raise GatewayError(
            error_message
        )

    def generate_traced(
        self,
        messages: list[dict],
        *,
        task: str = "reasoning",
        system: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 2048,
        stakes: str = "normal",
        require_reasoning: bool = False,
        require_vision: bool = False,
        budget_remaining: float | None = None,
        remaining_queries: int | None = None,
        min_context_tokens: int | None = None,
        timeout_seconds: int | None = None,
    ) -> dict[str, Any]:
        """Execute one route and return content with model/route provenance.

        Delegates to ``chat`` so retries, fallback, receipts and provider
        circuit behaviour have one owner. Failures return an explicit
        ``FAILED`` result instead of raising, so callers can record degraded
        inference without corrupting a larger operation.
        """
        trace: dict[str, Any] = {}
        try:
            content = self.chat(
                messages,
                task=task,
                system=system,
                temperature=temperature,
                max_tokens=max_tokens,
                stakes=stakes,
                require_reasoning=require_reasoning,
                require_vision=require_vision,
                budget_remaining=budget_remaining,
                remaining_queries=remaining_queries,
                min_context_tokens=min_context_tokens,
                timeout_seconds=timeout_seconds,
                trace_out=trace,
            )
        except GatewayError as exc:
            details = dict(trace)
            details.setdefault("content", None)
            details.setdefault("attempts", 0)
            details.setdefault("attempted", False)
            details.setdefault("degraded", True)
            details.setdefault("latency_ms", 0.0)
            details.setdefault("failure_class", "inference_route_failed")
            details.setdefault(
                "effective_timeout_seconds",
                details.get("timeout_seconds"),
            )
            details.setdefault("deadline_exceeded", False)
            details.setdefault("circuit_recovered", False)
            details["status"] = "FAILED"
            details["error"] = str(exc)[:300]
            details["trace_id"] = (
                details.get("trace_id") or uuid.uuid4().hex
            )
            return details
        return {
            "status": "COMPLETED",
            **trace,
            "content": content,
        }


    def _bounded_client(self, provider: str, model: str, timeout: int = 60):
        """Build a bounded one-attempt provider client; never expose credentials."""
        from empire_os.agent_core import OpenRouterClient, OpenCodeZenClient

        normalized = str(provider or "").strip().lower()
        if normalized == "openrouter":
            client = OpenRouterClient(
                model=model, timeout=timeout, max_retries=1
            )
        elif normalized in {"opencode", "opencode_zen", "zen"}:
            client = OpenCodeZenClient(
                model=model, timeout=timeout, max_retries=1
            )
        elif normalized in {"gemini", "google", "google_gemini"}:
            client = GeminiClient(model=model, timeout=timeout)
        else:
            raise GatewayError("bounded_provider_not_supported")

        if not str(getattr(client, "api_key", "") or "").strip():
            raise GatewayError("bounded_provider_credentials_unavailable")
        return client

    @staticmethod
    def _bounded_text_fingerprint(prompt: str, system_prompt: str) -> str:
        return hashlib.sha256(
            (system_prompt + "\\0" + prompt).encode("utf-8")
        ).hexdigest()

    def preflight_bounded(
        self,
        *,
        prompt: str,
        system_prompt: str,
        tenant_id: str,
        subject: str,
        request_id: str,
        policy_decision_id: str,
        max_input_bytes: int,
        max_output_tokens: int,
        max_cost_usd: float,
        allowed_model_ids: set[str] | frozenset[str],
        allowed_providers: set[str] | frozenset[str],
    ) -> dict[str, Any]:
        """Resolve one pinned route and verify credentials/pricing without inference."""
        if not all(str(value or "").strip() for value in (
            prompt, system_prompt, tenant_id, subject, request_id, policy_decision_id
        )):
            raise GatewayError("bounded_preflight_identity_required")
        if (
            type(max_input_bytes) is not int
            or not 1 <= max_input_bytes <= 4096
            or type(max_output_tokens) is not int
            or not 1 <= max_output_tokens <= 512
        ):
            raise GatewayError("bounded_token_limit_rejected")
        # UTF-8 byte count is a conservative upper bound on byte-level token
        # counts. Reject rather than relying on a tokenizer approximation.
        input_bytes = len((system_prompt + prompt).encode("utf-8"))
        if input_bytes > max_input_bytes:
            raise GatewayError("bounded_input_token_ceiling_exceeded")

        try:
            ceiling = float(max_cost_usd)
        except (TypeError, ValueError) as exc:
            raise GatewayError("bounded_cost_ceiling_invalid") from exc
        if not (0 < ceiling <= 0.02):
            raise GatewayError("bounded_cost_ceiling_rejected")

        model_allowlist = frozenset(str(x).strip() for x in allowed_model_ids if str(x).strip())
        provider_allowlist = frozenset(str(x).strip().lower() for x in allowed_providers if str(x).strip())
        if not model_allowlist or not provider_allowlist:
            raise GatewayError("bounded_model_provider_allowlist_required")

        all_models = self.registry.all()
        excluded_models = {
            spec.model_id for spec in all_models
            if spec.model_id not in model_allowlist
        }
        all_providers = {str(spec.provider).lower() for spec in all_models}
        excluded_providers = all_providers - provider_allowlist
        messages = [{"role": "user", "content": prompt}]
        decision = self.route(
            messages,
            task="reasoning",
            system=system_prompt,
            stakes="normal",
            budget_remaining=ceiling,
            remaining_queries=1,
            excluded_model_ids=excluded_models,
            excluded_providers=excluded_providers,
            untrusted_input=True,
        )
        spec = decision.model
        model_id = str(spec.model_id)
        provider = str(spec.provider).lower()
        if model_id not in model_allowlist or provider not in provider_allowlist:
            raise GatewayError("bounded_route_outside_allowlist")
        if not bool(getattr(spec, "pricing_known", False)) or not bool(
            getattr(spec, "cost_known", False)
        ):
            raise GatewayError("bounded_model_pricing_unverified")

        input_rate = float(spec.cost_per_1k_input)
        output_rate = float(spec.cost_per_1k_output)
        if (
            not math.isfinite(input_rate) or input_rate < 0
            or not math.isfinite(output_rate) or output_rate < 0
        ):
            raise GatewayError("bounded_model_pricing_invalid")
        worst_case_cost = (
            (max_input_bytes / 1000.0) * input_rate
            + (max_output_tokens / 1000.0) * output_rate
        )
        if not math.isfinite(worst_case_cost) or worst_case_cost > ceiling:
            raise GatewayError("bounded_worst_case_cost_exceeds_ceiling")

        timeout = max(5, min(int(_env("EMPIRE_LLM_TIMEOUT", "60")), 60))
        self._bounded_client(provider, str(spec.model), timeout)
        receipt_id = str(uuid.uuid4())
        with self._bounded_receipt_lock:
            now = time.monotonic()
            self._bounded_route_receipts = {
                key: value for key, value in self._bounded_route_receipts.items()
                if value["expires_at"] > now
            }
            self._bounded_route_receipts[receipt_id] = {
                "expires_at": now + 60,
                "fingerprint": self._bounded_text_fingerprint(prompt, system_prompt),
                "tenant_id": tenant_id,
                "subject": subject,
                "request_id": request_id,
                "policy_decision_id": policy_decision_id,
                "model_id": model_id,
                "provider": provider,
                "model": str(spec.model),
                "max_input_bytes": max_input_bytes,
                "max_output_tokens": max_output_tokens,
                "max_cost_usd": worst_case_cost,
            }
        return {
            "route_receipt_id": receipt_id,
            "model_id": model_id,
            "provider": provider,
            "credentials_verified": True,
            "max_cost_usd": worst_case_cost,
        }

    def chat_bounded(
        self,
        *,
        prompt: str,
        system_prompt: str,
        tenant_id: str,
        subject: str,
        max_input_bytes: int,
        max_output_tokens: int,
        max_cost_usd: float,
        route_receipt_id: str,
        expected_model_id: str,
        expected_provider: str,
        allowed_model_ids: set[str] | frozenset[str],
        allowed_providers: set[str] | frozenset[str],
        reservation_id: str,
        authorization_audit_receipt_id: str,
        request_id: str,
        policy_decision_id: str,
    ) -> dict[str, Any]:
        """Execute exactly one preflighted route; no provider fallback or retry."""
        with self._bounded_receipt_lock:
            receipt = self._bounded_route_receipts.pop(str(route_receipt_id), None)
        if not isinstance(receipt, dict) or receipt["expires_at"] <= time.monotonic():
            raise GatewayError("bounded_route_receipt_missing_expired_or_replayed")

        if (
            receipt["fingerprint"] != self._bounded_text_fingerprint(prompt, system_prompt)
            or receipt["tenant_id"] != tenant_id
            or receipt["subject"] != subject
            or receipt["request_id"] != request_id
            or receipt["policy_decision_id"] != policy_decision_id
            or receipt["model_id"] != expected_model_id
            or receipt["provider"] != str(expected_provider).lower()
            or receipt["max_input_bytes"] != max_input_bytes
            or receipt["max_output_tokens"] != max_output_tokens
            or receipt["model_id"] not in set(allowed_model_ids)
            or receipt["provider"] not in {str(x).lower() for x in allowed_providers}
            or not str(reservation_id or "").strip()
            or not isinstance(authorization_audit_receipt_id, str)
            or not authorization_audit_receipt_id.strip()
            or float(max_cost_usd) + 1e-12 < receipt["max_cost_usd"]
        ):
            raise GatewayError("bounded_route_receipt_binding_mismatch")

        timeout = max(5, min(int(_env("EMPIRE_LLM_TIMEOUT", "60")), 60))
        client = self._bounded_client(receipt["provider"], receipt["model"], timeout)
        started = time.monotonic()
        try:
            result = client.chat(
                messages=[{"role": "user", "content": prompt}],
                system=system_prompt,
                temperature=0.2,
                max_tokens=max_output_tokens,
            )
            result_text = str(result or "").strip()
            try:
                parsed = json.loads(result_text)
            except (json.JSONDecodeError, TypeError):
                parsed = None
            error = ("bounded_empty_or_provider_error" if not result_text or (isinstance(parsed, dict) and parsed.get("error")) else None)
        except Exception as exc:
            result_text = ""
            error = f"bounded_provider_call_failed:{type(exc).__name__}"
        latency_ms = round((time.monotonic() - started) * 1000, 1)
        try:
            self._receipt(
                task=f"athena_openui_generation:{request_id}",
                route="ROUTE_BOUNDED_SINGLE",
                provider=receipt["provider"],
                model=receipt["model"],
                score=0.0,
                reasoning_gain=0.0,
                estimated_cost=receipt["max_cost_usd"],
                ok=error is None,
                attempt=1,
                latency_ms=latency_ms,
                error=error,
                authorization_audit_receipt_id=authorization_audit_receipt_id,
                raise_on_failure=True,
            )
        except Exception:
            error = "bounded_gateway_receipt_write_failed"
        return {
            "content": result_text if error is None else "",
            "model_id": receipt["model_id"],
            "provider": receipt["provider"],
            "usage": {"input_bytes_upper_bound": max_input_bytes, "output_tokens_max": max_output_tokens, "billing_basis": "worst_case_reserved"},
            "settled_cost_usd": receipt["max_cost_usd"],
            "cost_basis": "worst_case_reserved",
            "execution_attempted": True,
            "authorization_audit_receipt_id": authorization_audit_receipt_id,
            "ok": error is None,
            "error_code": error,
        }

    def structured_chat(
        self,
        messages: list[dict],
        *,
        task: str = "reasoning",
        system: Optional[str] = None,
        temperature: float = 0.2,
        stakes: str = "normal",
    ) -> dict:
        raw = self.chat(
            messages,
            task=task,
            system=system,
            temperature=temperature,
            stakes=stakes,
        )

        cleaned = raw.strip()

        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return {
                "error": "structured_parse_failed",
                "raw": raw[:4000],
            }

    def _receipt(
        self,
        *,
        task: str,
        route: str,
        provider: str,
        model: str,
        score: float,
        reasoning_gain: float,
        estimated_cost: float,
        ok: bool,
        attempt: int,
        latency_ms: float | None = None,
        error: str = "",
        failure_class: str = "",
        trace_id: str = "",
        authorization_audit_receipt_id: str = "",
        raise_on_failure: bool = False,
    ) -> None:
        path = _env(
            "LLM_RECEIPT_PATH",
            "/srv/empire_os/runtime/llm/receipts.jsonl",
        )

        try:
            parent = os.path.dirname(path)
            if parent:
                os.makedirs(parent, exist_ok=True)

            event = {
                "ts": time.time(),
                "task": task,
                "route": route,
                "provider": provider,
                "model": model or "(default)",
                "router_score": score,
                "reasoning_gain_prior": reasoning_gain,
                "estimated_cost": estimated_cost,
                "ok": ok,
                "attempt": attempt,
                "latency_ms": latency_ms,
            }

            if trace_id:
                event["trace_id"] = trace_id

            if authorization_audit_receipt_id:
                event["authorization_audit_receipt_id"] = authorization_audit_receipt_id

            if failure_class:
                event["failure_class"] = failure_class

            if error:
                event["error"] = error

            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(event) + "\n")

        except Exception as exc:
            logger.exception("failed to write llm receipt")
            if raise_on_failure:
                raise GatewayError("llm_receipt_write_failed") from exc


gateway = LLMGateway()
