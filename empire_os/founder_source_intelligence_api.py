"""Read-only Founder Source Intelligence demo API."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request

from empire_os.geo_registry import acquisition_markets
from empire_os.source_intelligence import source_plan


def _latest_source_run(
    log_path: Path,
    *,
    source: str,
    niche: str,
) -> dict[str, Any]:
    try:
        lines = log_path.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return {
            "available": False,
            "source": source,
            "niche": niche,
            "candidates": [],
            "candidate_count": 0,
            "completed": False,
            "reason": "crawler_run_log_unavailable",
        }

    rows: list[dict[str, Any]] = []
    for raw in lines[-8000:]:
        try:
            row = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            continue
        if isinstance(row, dict):
            rows.append(row)

    start_index = None
    for index in range(len(rows) - 1, -1, -1):
        row = rows[index]
        if (
            row.get("msg") == "crawler_run_start"
            and str(row.get("source") or "") == source
        ):
            start_index = index
            break

    if start_index is None:
        return {
            "available": False,
            "source": source,
            "niche": niche,
            "candidates": [],
            "candidate_count": 0,
            "completed": False,
            "reason": "no_matching_crawler_run",
        }

    start = rows[start_index]
    candidates: list[dict[str, Any]] = []
    done: dict[str, Any] | None = None

    run_id = start.get("run_id")
    run_identity_verified = isinstance(run_id, str) and bool(run_id.strip())
    for row in rows[start_index + 1 :]:
        msg = str(row.get("msg") or "")
        if run_identity_verified:
            if row.get("run_id") != run_id:
                continue
        elif msg == "crawler_run_start":
            # Legacy logs lack correlation IDs; never attribute later events
            # to an uncorrelated run after another run begins.
            break
        if msg in {"candidate", "prospect_acquired", "prospect_matched"}:
            if str(row.get("source") or "") != source:
                continue
            row_niche = str(row.get("niche") or "")
            if row_niche and row_niche != niche:
                continue
            candidates.append(
                {
                    "event": msg,
                    "name": row.get("name"),
                    "source": row.get("source"),
                    "niche": row.get("niche") or niche,
                    "metro": row.get("metro"),
                    "quality_confidence": row.get("quality_confidence"),
                    "entity_kind": row.get("entity_kind"),
                    "decision": row.get("decision"),
                    "prospect_id": row.get("prospect_id"),
                    "country_code": row.get("country_code"),
                    "language_code": row.get("language_code"),
                    "timezone": row.get("timezone"),
                    "observed_at": row.get("ts"),
                }
            )
        if msg == "crawler_run_done":
            done = row
            break

    return {
        "available": True,
        "run_id": run_id,
        "run_identity_verified": run_identity_verified,
        "source": source,
        "niche": niche,
        "started_at": start.get("ts"),
        "dry_run": start.get("dry_run") if isinstance(start.get("dry_run"), bool) else None,
        "canonical_store": start.get("canonical_store"),
        "canonical_backend": start.get("canonical_backend"),
        "max_candidates": start.get("max_candidates"),
        "candidate_count": done.get("candidates") if done else None,
        "observed_event_count": len(candidates),
        "created_count": sum(1 for item in candidates if item.get("event") == "prospect_acquired" and item.get("decision") == "created"),
        "matched_count": sum(1 for item in candidates if item.get("event") == "prospect_matched" and item.get("decision") == "matched"),
        "candidates": candidates,
        "completed": done is not None,
        "reason": None if done is not None else "crawler_run_incomplete",
        "run_result": {
            "candidates": done.get("candidates") if done else None,
            "accepted": done.get("accepted") if done else None,
            "errors": done.get("errors") if done else None,
            "sources_ok": done.get("sources_ok") if done else None,
            "sources_err": done.get("sources_err") if done else None,
        },
        "actual_revenue": False,
        "execution_authority": "none",
    }


def build_solar_source_intelligence_snapshot(
    country: str = "GB",
    *,
    repo_root: Path | None = None,
) -> dict[str, Any]:
    """Build a read-only, provenance-bounded Solar source snapshot."""
    code = str(country or "").strip().upper()
    if len(code) != 2 or not code.isalpha():
        raise ValueError("country must be a two-letter ISO-style code")
    root = repo_root or Path(__file__).resolve().parents[1]
    plan = source_plan(code, "solar")
    markets = acquisition_markets(countries=[code])
    selected_source = "recc_solar" if code == "GB" else str(plan.get("selected_source") or "")
    log_path = root / "runtime" / "feedback" / "crawler_runs.jsonl"
    proof = _latest_source_run(log_path, source=selected_source, niche="solar")
    result = proof.get("run_result") or {}
    error_count = result.get("errors")
    source_error_count = result.get("sources_err")
    reported_candidates = proof.get("candidate_count")
    clean_completed_run = (
        proof.get("available") is True
        and proof.get("run_identity_verified") is True
        and proof.get("completed") is True
        and isinstance(error_count, int)
        and not isinstance(error_count, bool)
        and error_count == 0
        and isinstance(source_error_count, int)
        and not isinstance(source_error_count, bool)
        and source_error_count == 0
        and isinstance(reported_candidates, int)
        and not isinstance(reported_candidates, bool)
        and reported_candidates >= 0
    )
    verified_source_proof = bool(clean_completed_run)
    canonical_backend = str(proof.get("canonical_backend") or "").strip().casefold()
    canonical_write_observed = bool(
        clean_completed_run
        and proof.get("dry_run") is False
        and canonical_backend == "empiredb"
        and isinstance(result.get("accepted"), int)
        and not isinstance(result.get("accepted"), bool)
        and result.get("accepted", 0) >= proof.get("created_count", 0) + proof.get("matched_count", 0)
        and proof.get("created_count", 0) > 0
    )
    canonical_match_observed = bool(
        clean_completed_run
        and proof.get("dry_run") is False
        and canonical_backend == "empiredb"
        and isinstance(result.get("accepted"), int)
        and not isinstance(result.get("accepted"), bool)
        and result.get("accepted", 0) >= proof.get("created_count", 0) + proof.get("matched_count", 0)
        and proof.get("matched_count", 0) > 0
    )
    return {
        "schema_version": "empire.founder_source_intelligence.v1",
        "mode": "OBSERVE",
        "country_code": code,
        "niche": "solar",
        "market_anchor_count": len(markets),
        "source_plan": plan,
        "latest_proof": proof,
        "source_provenance": [
            {
                "source_ref": f"internal://empire_os/source_intelligence/solar/{code}",
                "source_type": "first_party_source_registry",
                "authority": "EmpireOS source registry",
            },
            {
                "source_ref": f"internal://empire_os/geo_registry/acquisition_markets/{code}",
                "source_type": "first_party_market_registry",
                "authority": "EmpireOS geo registry",
            },
            {
                "source_ref": f"internal://empire_os/crawler_runs/{selected_source}/latest",
                "source_type": "first_party_crawler_run_log",
                "authority": "EmpireOS crawler runtime",
            },
        ],
        "truth": {
            "verified_source_proof": verified_source_proof,
            "canonical_write_observed": canonical_write_observed,
            "canonical_match_observed": canonical_match_observed,
            "commercial_outcome_observed": False,
            "recognized_revenue_observed": False,
        },
        "execution_authority": "none",
        "actual_revenue": False,
        "outbound_sent": False,
        "payment_mutation": False,
    }


def create_founder_source_intelligence_router(
    repo_root: Path | None = None,
    *,
    authorizer: Any | None = None,
) -> APIRouter:
    """Create the read-only route; no Founder auth provider means fail closed."""
    root = repo_root or Path(__file__).resolve().parents[1]
    router = APIRouter(
        prefix="/v1/founder-source-intelligence",
        tags=["founder-source-intelligence"],
    )

    @router.get("/solar")
    def solar(
        request: Request,
        country: str = Query(default="GB", min_length=2, max_length=2),
    ):
        if authorizer is None:
            raise HTTPException(status_code=503, detail="founder_auth_not_configured")
        authorize = getattr(authorizer, "authorize", None)
        try:
            authorized = authorize(request) if callable(authorize) else (
                authorizer(request) if callable(authorizer) else False
            )
        except Exception:
            raise HTTPException(status_code=503, detail="founder_auth_unavailable") from None
        if authorized is not True:
            raise HTTPException(status_code=401, detail="founder_auth_required")
        return build_solar_source_intelligence_snapshot(country, repo_root=root)

    return router
