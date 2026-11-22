"""Hold community-derived intent evidence until separately verified.

A social post or outbound link is a research observation, never independent
confirmation that the linked organisation wishes to buy a service.
"""
from __future__ import annotations

from typing import Any, Mapping


def intent_only_review_candidate(row: Mapping[str, Any]) -> bool:
    """Identify holding records exclusively grounded in community intent.

    A current first-party business identity, contact details or a popularity
    score do not independently establish a buyer. Only an independent source
    lane distinct from `intent_signal_seed` can make a mixed packet eligible
    for the original qualification gates. No data mutation or provider calls.
    """
    evidence = row.get("query_evidence")
    if not isinstance(evidence, list) or not evidence:
        return False
    parts = [item for item in evidence if isinstance(item, Mapping)]
    if not parts:
        return False
    has_intent = any(
        item.get("source") == "intent_signal_seed"
        or item.get("target_kind") == "intent_seed"
        for item in parts
    )
    independently_sourced = any(
        str(item.get("source") or "").strip() not in {"", "intent_signal_seed"}
        and item.get("target_kind") != "intent_seed"
        for item in parts
    )
    return has_intent and not independently_sourced
