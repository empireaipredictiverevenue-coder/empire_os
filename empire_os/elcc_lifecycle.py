"""ELCC lifecycle adapter for the existing department heartbeat.

Return an output field for the original owner's atomic cycle receipt.
No new queue, writer, daemon, timer, or authority. Previous state is supplied
by that owner. Previous evidence never becomes current when a source fails.
"""
from __future__ import annotations

import hashlib
import json
import os
import stat
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from empire_os.elcc_runtime import build_elcc_runtime

SCHEMA = "empire.elcc.lifecycle.v1"
LANES = ("UK", "US", "department", "cloud")


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def _prior_fingerprints(previous: Any) -> dict[str, str]:
    if not isinstance(previous, dict):
        return {}
    if (previous.get("schema_version") != SCHEMA or
            previous.get("execution_authority") != "none"):
        return {}
    old = previous.get("lane_fingerprints")
    if not isinstance(old, dict):
        return {}
    return {k: v for k, v in old.items() if k in LANES and
            isinstance(v, str) and len(v) == 64 and all(c in "0123456789abcdef" for c in v)}


def advance_elcc_cycle(repo_root: Path, *, previous: Any = None,
                       now: datetime | None = None) -> dict:
    """Reprocess current evidence every cycle; distinguish material changes.

    Owner heartbeat must persist the returned field in its existing receipt.
    A prior fingerprint is a dedupe hint only, never an admission decision.
    """
    now = now or datetime.now(timezone.utc)
    review = build_elcc_runtime(repo_root, now=now)
    old = _prior_fingerprints(previous)
    fingerprints = {}
    transitions = {}
    results = {}
    for name in LANES:
        lane = review["lanes"][name]
        # Exclude receipt timestamps and hashes that advance on unchanged
        # owner heartbeat output. Always retain the latest actual proof.
        fingerprint = _digest({k: lane.get(k) for k in ("state", "result", "reason")})
        fingerprints[name] = fingerprint
        transitions[name] = ("INITIAL" if name not in old else
                             "UNCHANGED" if old[name] == fingerprint else "CHANGED")
        results[name] = lane
    admitted = sum(v["state"] == "OWNER_RECEIPT_REVIEWED" for v in results.values())
    # An admitted owner receipt is not a verified model or actual opportunity.
    return {
        "schema_version": SCHEMA,
        "generated_at": now.isoformat(),
        "status": "OWNER_RECEIPTS_REVIEWED" if admitted == len(LANES) else
                  "PARTIAL_SOURCE_HOLD" if admitted else "ALL_SOURCES_HELD",
        "execution_owner": "existing_department_cycle",
        "frontend_required": False,
        "lanes": results,
        "lane_fingerprints": fingerprints,
        "transitions": transitions,
        "reviewed_lanes": admitted,
        "held_lanes": len(LANES) - admitted,
        "material_changes": sum(v == "CHANGED" for v in transitions.values()),
        "market_comparison": "DIFFERENT_METRICS_NOT_COMPARABLE",
        "forecast_verified": False,
        "customer_delivery_authorized": False,
        "recognized_revenue_verified": False,
        "raw_records_exported": False,
        "jobs_dispatched": 0,
        "execution_authority": "none",
    }


# Existing department owner persists the complete cycle receipt atomically.
# No ELCC-specific state file, second writer or scheduled job is required.
def review_elcc_for_department_cycle(repo_root: Path) -> dict:
    root = Path(repo_root).resolve(strict=True)
    path = root / "runtime/astra/department_cycle_latest.json"
    previous = None
    try:
        if path.resolve(strict=True) != path:
            raise ValueError("unsafe prior path")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_size > 8_000_000:
                raise ValueError("unsafe prior receipt")
            raw = stream.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("oversize prior receipt")
        payload = json.loads(raw)
        if (isinstance(payload, dict) and
                payload.get("schema_version") == "empire.department_cycle.v1" and
                payload.get("execution_authority") == "none"):
            previous = payload.get("elcc_intelligence")
    except (OSError, ValueError, TypeError, AttributeError, RecursionError):
        # Bad previous state is not evidence admission and cannot prevent
        # independent current source review.
        pass
    result = advance_elcc_cycle(root, previous=previous)
    # Reuse the original compiler/spatial engine inside this SAME heartbeat.
    # A failed optional source cannot erase the four independently admitted lanes.
    try:
        from empire_os.elcc_fusion import build_elcc_fusion
        options = {} if root == Path("/srv/empire_os") else {
            "dataset_root": root / "runtime/data_brokerage"
        }
        fusion = build_elcc_fusion(root, **options)
        if (fusion.get("schema_version") != "empire.elcc.evidence_fusion.v1"
                or fusion.get("execution_authority") != "none"
                or fusion.get("forecast_verified") is not False
                or fusion.get("customer_delivery_authorized") is not False
                or fusion.get("raw_records_exported") is not False):
            raise ValueError("FUSION_AUTHORITY_HELD")
        # Capsule digests bind time-dependent evidence; they are retained for
        # audit but do not turn every unchanged analytical result into new work.
        stable = {k: v for k, v in fusion.items() if k not in ("generated_at", "views")}
        stable["views"] = {
            k: {a: ({x: y for x, y in b.items() if x != "receipt_sha256"}
                     if a == "fabric_research_readback" and isinstance(b, dict) else b)
                for a, b in v.items() if a != "capsule_sha256"}
            for k, v in fusion["views"].items()
        }
        fingerprint = _digest(stable)
        prior = previous if isinstance(previous, dict) and (
            previous.get("schema_version") == SCHEMA
            and previous.get("execution_authority") == "none") else {}
        old = prior.get("fusion_fingerprint")
        result["evidence_fusion"] = fusion
        result["fusion_fingerprint"] = fingerprint
        result["fusion_transition"] = (
            "INITIAL" if not isinstance(old, str) else
            "UNCHANGED" if old == fingerprint else "CHANGED")
    except Exception as exc:
        result["evidence_fusion"] = {
            "schema_version": "empire.elcc.evidence_fusion.v1",
            "status": "HELD_FUSION_UNAVAILABLE",
            "reason_class": type(exc).__name__,
            "execution_authority": "none",
            "forecast_verified": False,
            "customer_delivery_authorized": False,
            "raw_records_exported": False,
        }
        result["fusion_fingerprint"] = None
        result["fusion_transition"] = "HELD"
    return result
