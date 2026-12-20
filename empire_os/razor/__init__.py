"""RAZOR — Empire OS browser-operation control layer.

RAZOR owns browser workflow orchestration, session scope, policy checks and
operation evidence. Browser engines are replaceable execution adapters.
"""
from .core import (
    ActionKind,
    ActionRequest,
    ActionResult,
    ApprovalRequiredError,
    AuthorizationDeniedError,
    BrowserAdapter,
    BrowserSession,
    BrowserSessionRegistry,
    GovernancePort,
    RazorOperator,
    SessionIsolationError,
)

__all__ = [
    "ActionKind", "ActionRequest", "ActionResult", "ApprovalRequiredError",
    "AuthorizationDeniedError", "BrowserAdapter", "BrowserSession",
    "BrowserSessionRegistry", "GovernancePort", "RazorOperator",
    "SessionIsolationError",
]
