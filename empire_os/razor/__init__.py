"""RAZOR — Empire OS browser-operation control layer.

RAZOR owns browser workflow orchestration, session scope, policy checks and
operation evidence. Browser engines are replaceable execution adapters.
"""
from .camofox import CamofoxAdapter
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
    "CamofoxAdapter", "ActionKind", "ActionRequest", "ActionResult", "ApprovalRequiredError",
    "AuthorizationDeniedError", "BrowserAdapter", "BrowserSession",
    "BrowserSessionRegistry", "GovernancePort", "RazorOperator",
    "SessionIsolationError",
]
