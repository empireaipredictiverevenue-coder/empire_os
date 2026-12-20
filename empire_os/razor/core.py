"""RAZOR's fail-closed browser-operation core.

This module deliberately does not contain browser-engine code. Camofox,
Playwright, or another engine implements BrowserAdapter. EmpireOS remains the
authority for permissions and approvals through GovernancePort.
"""
from __future__ import annotations

import hashlib
import json
import logging
import secrets
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Mapping, Protocol, runtime_checkable

logger = logging.getLogger("empire_os.razor")


class ActionKind(str, Enum):
    OBSERVE = "observe"
    NAVIGATE = "navigate"
    CLICK = "click"
    TYPE = "type"
    SCROLL = "scroll"
    PRESS = "press"
    BACK = "back"
    SUBMIT = "submit"
    DOWNLOAD = "download"
    UPLOAD = "upload"
    PURCHASE = "purchase"
    ACCOUNT_CHANGE = "account_change"
    PERMISSION_CHANGE = "permission_change"
    SEND_EXTERNAL = "send_external"


_HIGH_IMPACT = frozenset({
    ActionKind.SUBMIT, ActionKind.DOWNLOAD, ActionKind.UPLOAD,
    ActionKind.PURCHASE, ActionKind.ACCOUNT_CHANGE,
    ActionKind.PERMISSION_CHANGE, ActionKind.SEND_EXTERNAL,
})


class AuthorizationDeniedError(PermissionError):
    """EmpireOS governance refused an operation."""


class ApprovalRequiredError(AuthorizationDeniedError):
    """A high-impact operation lacks a valid approval grant."""


class SessionIsolationError(PermissionError):
    """A browser session was requested outside its owning tenant."""


@dataclass(frozen=True)
class BrowserSession:
    session_id: str
    tenant_id: str
    actor_id: str
    backend: str
    backend_user_id: str
    backend_session_key: str
    created_at: float
    expires_at: float | None = None


@dataclass(frozen=True)
class ActionRequest:
    tenant_id: str
    actor_id: str
    session_id: str
    kind: ActionKind
    approval_ref: str | None = None
    url: str | None = None
    element_ref: str | None = None
    text: str | None = None
    key: str | None = None
    direction: str | None = None
    metadata: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ActionResult:
    success: bool
    action_id: str
    session_id: str
    kind: str
    backend: str
    data: Mapping[str, Any] = field(default_factory=dict)
    error: str | None = None
    completed_at: float = field(default_factory=time.time)


@runtime_checkable
class GovernancePort(Protocol):
    """Authoritative EmpireOS permission/approval check.

    Implementations must verify tenant, actor, action and approval reference
    against EmpireOS policy. RAZOR does not mint or infer approvals.
    """

    def authorize(self, *, request: ActionRequest) -> bool: ...


@runtime_checkable
class BrowserAdapter(Protocol):
    """Backend contract. Implementations must not make policy decisions."""

    name: str

    def execute(
        self,
        *,
        session: BrowserSession,
        request: ActionRequest,
    ) -> Mapping[str, Any]: ...

    def close(self, *, session: BrowserSession) -> None: ...


class BrowserSessionRegistry:
    """In-memory, tenant-bound browser session registry.

    Backend identities are derived from a random per-session secret plus the
    tenant ID. They are not profile-global, preventing accidental reuse of
    browser cookies across tenants. Persistence can be added only behind an
    encrypted, tenant-aware store.
    """

    def __init__(self) -> None:
        self._sessions: dict[str, BrowserSession] = {}

    @staticmethod
    def _backend_identity(tenant_id: str, nonce: str) -> tuple[str, str]:
        digest = hashlib.sha256(f"{tenant_id}:{nonce}".encode()).hexdigest()[:24]
        return f"razor_{digest}", f"session_{digest}"

    def create(
        self,
        *,
        tenant_id: str,
        actor_id: str,
        backend: str,
        ttl_seconds: int | None = None,
    ) -> BrowserSession:
        if not tenant_id.strip() or not actor_id.strip() or not backend.strip():
            raise ValueError("tenant_id, actor_id and backend are required")
        nonce = secrets.token_urlsafe(32)
        user_id, session_key = self._backend_identity(tenant_id, nonce)
        now = time.time()
        session = BrowserSession(
            session_id=secrets.token_urlsafe(24),
            tenant_id=tenant_id,
            actor_id=actor_id,
            backend=backend,
            backend_user_id=user_id,
            backend_session_key=session_key,
            created_at=now,
            expires_at=(now + ttl_seconds) if ttl_seconds else None,
        )
        self._sessions[session.session_id] = session
        return session

    def get(self, session_id: str, *, tenant_id: str, actor_id: str) -> BrowserSession:
        session = self._sessions.get(session_id)
        if session is None:
            raise KeyError("Browser session not found")
        if session.tenant_id != tenant_id or session.actor_id != actor_id:
            raise SessionIsolationError("Browser session belongs to another tenant or actor")
        if session.expires_at is not None and session.expires_at <= time.time():
            self._sessions.pop(session_id, None)
            raise KeyError("Browser session expired")
        return session

    def remove(self, session_id: str, *, tenant_id: str, actor_id: str) -> BrowserSession:
        session = self.get(session_id, tenant_id=tenant_id, actor_id=actor_id)
        self._sessions.pop(session_id, None)
        return session


class RazorOperator:
    """Coordinates policy-approved actions against a selected browser adapter."""

    def __init__(
        self,
        *,
        governance: GovernancePort,
        adapters: Mapping[str, BrowserAdapter],
        sessions: BrowserSessionRegistry | None = None,
        audit_sink: Any | None = None,
    ) -> None:
        if not isinstance(governance, GovernancePort):
            raise TypeError("A real EmpireOS GovernancePort implementation is required")
        if not adapters:
            raise ValueError("At least one browser adapter is required")
        self.governance = governance
        self.adapters = dict(adapters)
        self.sessions = sessions or BrowserSessionRegistry()
        self.audit_sink = audit_sink

    def open_session(
        self, *, tenant_id: str, actor_id: str, backend: str,
        ttl_seconds: int | None = None,
    ) -> BrowserSession:
        if backend not in self.adapters:
            raise ValueError(f"Unsupported browser backend: {backend}")
        session = self.sessions.create(
            tenant_id=tenant_id, actor_id=actor_id, backend=backend,
            ttl_seconds=ttl_seconds,
        )
        self._audit("session_opened", {
            "session_id": session.session_id, "tenant_id": tenant_id,
            "actor_id": actor_id, "backend": backend,
        })
        return session

    def execute(self, request: ActionRequest) -> ActionResult:
        action_id = secrets.token_urlsafe(16)
        if not isinstance(request.kind, ActionKind):
            raise ValueError("request.kind must be an ActionKind value")
        session = self.sessions.get(
            request.session_id, tenant_id=request.tenant_id,
            actor_id=request.actor_id,
        )
        if request.kind in _HIGH_IMPACT and not request.approval_ref:
            self._audit("action_blocked", {
                "action_id": action_id, "session_id": session.session_id,
                "tenant_id": request.tenant_id, "actor_id": request.actor_id,
                "kind": request.kind.value, "reason": "approval_missing",
            })
            raise ApprovalRequiredError(
                f"{request.kind.value} requires an explicit EmpireOS approval"
            )
        if not self.governance.authorize(request=request):
            self._audit("action_blocked", {
                "action_id": action_id, "session_id": session.session_id,
                "tenant_id": request.tenant_id, "actor_id": request.actor_id,
                "kind": request.kind.value, "reason": "governance_denied",
            })
            raise AuthorizationDeniedError(
                f"EmpireOS denied browser action: {request.kind.value}"
            )
        adapter = self.adapters[session.backend]
        try:
            data = adapter.execute(session=session, request=request)
            result = ActionResult(
                success=True, action_id=action_id, session_id=session.session_id,
                kind=request.kind.value, backend=session.backend, data=dict(data),
            )
        except Exception as exc:
            logger.exception("RAZOR adapter operation failed")
            result = ActionResult(
                success=False, action_id=action_id, session_id=session.session_id,
                kind=request.kind.value, backend=session.backend,
                error=f"{type(exc).__name__}: {exc}",
            )
        # Never persist page contents, typed text, URLs, or raw adapter errors
        # in the audit record. Those may contain customer data or credentials.
        self._audit("action_completed", {
            "action_id": result.action_id, "session_id": result.session_id,
            "kind": result.kind, "backend": result.backend,
            "success": result.success,
            "error_type": result.error.split(":", 1)[0] if result.error else None,
        })
        return result

    def close_session(self, *, session_id: str, tenant_id: str, actor_id: str) -> None:
        session = self.sessions.get(
            session_id, tenant_id=tenant_id, actor_id=actor_id,
        )
        adapter = self.adapters[session.backend]
        adapter.close(session=session)
        self.sessions.remove(
            session_id, tenant_id=tenant_id, actor_id=actor_id,
        )
        self._audit("session_closed", {
            "session_id": session_id, "tenant_id": tenant_id,
            "actor_id": actor_id, "backend": session.backend,
        })

    def _audit(self, event: str, payload: Mapping[str, Any]) -> None:
        if self.audit_sink is None:
            return
        record = {
            "component": "RAZOR", "event": event, "timestamp": time.time(),
            "payload": dict(payload),
        }
        # Audit is best-effort only for non-authoritative telemetry. Governance
        # decisions happen before execution and never depend on this sink.
        try:
            if callable(self.audit_sink):
                self.audit_sink(record)
            elif hasattr(self.audit_sink, "append"):
                self.audit_sink.append(json.dumps(record, default=str))
            else:
                raise TypeError("audit_sink must be callable or expose append()")
        except Exception:
            logger.exception("RAZOR audit sink failed")
