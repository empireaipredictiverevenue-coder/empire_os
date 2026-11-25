"""Read-only execution adapters for the public Empire Agent Web."""
from __future__ import annotations

import json
from datetime import datetime, timezone, timedelta
from urllib.parse import urlsplit
import math
import os
from pathlib import Path
from typing import Any

from empire_os.commercial_product_catalog import public_catalog_projection
from empire_os.predictive_revenue_products import predictive_revenue_product_catalog

SNAPSHOT_PATH = Path(os.getenv(
    "EMPIRE_AGENT_WEB_SNAPSHOT",
    "/srv/empire_os/runtime/agent_web/canonical_snapshot.json",
))
CATALOG_SNAPSHOT_PATH = Path(os.getenv(
    "EMPIRE_COMMERCIAL_CATALOG_LATEST",
    "/srv/empire_os/runtime/commercial_catalog/latest.json",
))


def load_snapshot() -> dict[str, Any]:
    try:
        snapshot = json.loads(SNAPSHOT_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        snapshot = {
            "generated_at": None,
            "counts": {},
            "markets": [],
            "seo_keywords": [],
        }
    if not isinstance(snapshot, dict):
        snapshot = {
            "generated_at": None,
            "counts": {},
            "markets": [],
            "seo_keywords": [],
        }
    try:
        catalog = json.loads(
            CATALOG_SNAPSHOT_PATH.read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        catalog = {
            "schema_version": "empire.commercial-product-catalog.v1",
            "products": [],
            "product_count": 0,
            "binding_terms_ready_count": 0,
        }
    snapshot["commercial_catalog"] = (
        catalog if isinstance(catalog, dict) else {"products": []}
    )
    return snapshot


def _norm(value: Any) -> str:
    return str(value or "").strip().lower()


def _market_score(row: dict[str, Any]) -> float:
    qual = float(row.get("avg_qualification_score") or 0)
    signal = min(float(row.get("avg_buy_signal") or 0), 100.0)
    volume = min(100.0, math.log10(max(float(row.get("prospect_count") or 1), 1)) / 3 * 100)
    rating = min(100.0, float(row.get("avg_rating") or 0) / 5 * 100)
    return round(qual * .45 + signal * .25 + volume * .20 + rating * .10, 2)


def _market_rows(snapshot: dict[str, Any], niche: str, metro: str) -> list[dict[str, Any]]:
    n, m = _norm(niche), _norm(metro)
    exact = [r for r in snapshot.get("markets", []) if _norm(r.get("niche")) == n and _norm(r.get("metro")) == m]
    if exact:
        return exact
    return [r for r in snapshot.get("markets", []) if _norm(r.get("niche")) == n]


def _fresh_stamp(value: Any) -> bool:
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
        age = datetime.now(timezone.utc) - stamp
        return timedelta(0) <= age <= timedelta(hours=36)
    except (AttributeError, TypeError, ValueError):
        return False


def _public_snapshot_valid(snapshot: dict) -> bool:
    return (snapshot.get("schema_version") == "empire.agent-web-snapshot.v1"
            and snapshot.get("privacy") == "aggregated_public_safe"
            and snapshot.get("source") == "empiredb_current_aggregate_and_public_search_fabric"
            and snapshot.get("ok") is True
            and _fresh_stamp(snapshot.get("generated_at")))


def _owned_page_evidence(snapshot: dict, url: Any) -> dict:
    from empire_os.search_intelligence.four_surface_discovery import BASE, PATHS
    if not isinstance(url, str):
        return {"status": "unsupported_url"}
    allowed = {BASE + path: path for path in PATHS[:3]}
    allowed.update({BASE + path.rstrip("/"): path for path in PATHS[:3]})
    path = allowed.get(url)
    if path is None:
        return {"status": "unsupported_url", "scope": "approved_owned_pages_only"}
    packet = snapshot.get("owned_page_audits")
    if (not _public_snapshot_valid(snapshot) or not isinstance(packet, dict)
            or packet.get("source") != "four_surface_discovery"
            or not _fresh_stamp(packet.get("observed_at"))):
        return {"status": "evidence_unavailable_or_stale"}
    pages = packet.get("pages")
    page = pages.get(path) if isinstance(pages, dict) else None
    if not isinstance(page, dict) or page.get("http") != 200 or page.get("available") is not True or page.get("error") is not None:
        return {"status": "page_observation_unavailable"}
    flags = ("title_present", "self_canonical", "noindex", "link_to_roofing_pillar")
    counts = ("h1_count", "h2_count", "relevant_commercial_links")
    if not all(type(page.get(k)) is bool for k in flags) or not all(type(page.get(k)) is int and page[k] >= 0 for k in counts):
        return {"status": "page_observation_unavailable"}
    return {"status": "observed_owned_page_structure", "observed_at": packet["observed_at"],
            "source_url": BASE + path, "checks": {k: page[k] for k in flags + counts}}


def _search_source_candidates(snapshot: dict, query: Any) -> list[dict]:
    # Only exact matches to bounded, dated public-search observations. Never
    # reinterpret organic search results as AI-answer citations or rankings.
    if not isinstance(query, str) or not query.strip() or len(query) > 300 or not _public_snapshot_valid(snapshot):
        return []
    result = []
    observations = snapshot.get("search_observations")
    for observation in observations[:3] if isinstance(observations, list) else []:
        if not isinstance(observation, dict) or _norm(observation.get("query")) != _norm(query) or not _fresh_stamp(observation.get("observed_at")):
            continue
        engine = observation.get("engine")
        if not isinstance(engine, str) or not engine:
            continue
        domains = set()
        rows = observation.get("results")
        for row in rows[:5] if isinstance(rows, list) else []:
            if not isinstance(row, dict) or row.get("synthetic"):
                continue
            try:
                parsed = urlsplit(row.get("url", ""))
                if parsed.scheme in ("http", "https") and parsed.hostname and not parsed.username and not parsed.password:
                    domains.add(parsed.hostname.lower())
            except (ValueError, TypeError):
                continue
        if domains:
            result.append({"engine": engine, "observed_at": observation["observed_at"], "public_search_source_domains": sorted(domains)})
    return result


def execute_public_capability(name: str, args: dict[str, Any]) -> dict[str, Any]:
    snapshot = load_snapshot()
    provenance = {
        "source": snapshot.get("source", "canonical snapshot"),
        "snapshot_generated_at": snapshot.get("generated_at"),
        "privacy": snapshot.get("privacy", "aggregated_public_safe"),
    }

    if name == "market.search":
        rows = _market_rows(snapshot, args.get("niche", ""), args.get("metro", ""))
        return {"capability": name, "markets": rows[:10], "count": len(rows), "provenance": provenance}

    if name == "market.forecast":
        rows = _market_rows(snapshot, args.get("niche", ""), args.get("metro", ""))
        return {
            "capability": name,
            "horizon_days": int(args.get("horizon_days", 30)),
            "baseline": rows[:5],
            "direction": "insufficient_time_series",
            "note": "Current canonical snapshot is real; directional forecasting needs temporal history before a trend is asserted.",
            "provenance": provenance,
        }

    if name == "opportunity.search":
        rows = _market_rows(snapshot, args.get("niche", ""), args.get("metro", ""))
        min_score = float(args.get("min_score", 60))
        limit = max(1, min(int(args.get("limit", 10)), 25))
        scored = []
        for row in rows:
            item = dict(row)
            item["opportunity_score"] = _market_score(row)
            item["score_type"] = "modeled_market_score"
            if item["opportunity_score"] >= min_score:
                scored.append(item)
        scored.sort(key=lambda x: x["opportunity_score"], reverse=True)
        return {
            "capability": name,
            "opportunities": scored[:limit],
            "count": len(scored),
            "scope": "aggregated_market_only_no_prospect_identity",
            "provenance": provenance,
        }

    if name in {"growth.seo.audit", "growth.aeo.audit"}:
        evidence = _owned_page_evidence(snapshot, args.get("url"))
        return {"capability": name, **evidence,
                "scope": "bounded_first_party_page_structure_only",
                "question_specific_answer_quality": None,
                "search_indexation_verified": None,
                "ai_citations_verified": None,
                "provenance": provenance}

    if name in {"growth.geo.visibility", "citation.search"}:
        query = args.get("query") or (args.get("entity") if name == "citation.search" else None)
        candidates = _search_source_candidates(snapshot, query)
        return {"capability": name,
                "status": "public_search_candidates_only" if candidates else "no_matching_verified_evidence",
                "source_candidates": candidates, "ai_visibility_available": False,
                "ai_citation_count": None, "brand_cited": None,
                "note": "Ordinary search observations are not AI-answer citations; authenticated AI-answer evidence is not yet integrated.",
                "provenance": provenance}

    if name == "product.catalog":
        public = public_catalog_projection(
            snapshot.get("commercial_catalog") or {}
        )
        return {
            "capability": name,
            **public,
            "provenance": provenance,
        }

    if name == "product.predictive_revenue":
        return {
            "capability": name,
            **predictive_revenue_product_catalog(),
            "commercial_action": "non_binding_discovery_only",
            "interest_url": "/predictive-revenue",
            "provenance": {
                **provenance,
                "pricing_authority": "founder_approved_2026_09_24",
            },
        }

    return {"error": "unknown_public_capability", "capability": name}
