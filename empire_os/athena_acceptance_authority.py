"""Trusted acceptance-verifier resolution boundary for ATHENA experience.

No authoritative acceptance owner or signed receipt custody exists in this
repository yet. Production resolution therefore returns no verifier and no
environment/time override; experience stays ``VERIFIED_PENDING_ACCEPTANCE``.

Tests may replace ``experience_memory._resolve_acceptance_context`` with an
explicit labeled test context. Application callers cannot pass verifier,
environment, clock or checkpoint-binding objects into the public recording API.
"""
from __future__ import annotations

from typing import Any


def resolve_acceptance_context() -> dict[str, Any]:
    """Return the configured trusted acceptance context (fail-closed default)."""
    return {
        "verifier": None,
        "environment": "production",
        "now": None,
        "reason": "authoritative_acceptance_owner_not_configured",
    }
