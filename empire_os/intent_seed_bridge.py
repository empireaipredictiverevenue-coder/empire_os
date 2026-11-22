"""Bridge durable pre-identity intent signals into bounded Buyer Scout seeds.

Public/community intent observations are evidence, not canonical identities.
This module only extracts first-party business URL candidates from the durable
signal inbox and prepares review-only Buyer Scout seed rows.

No prospect is created here. No outreach, terms, payment or revenue authority
is granted.
"""
from __future__ import annotations

import html
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Collection, Iterable, Mapping, Sequence
from urllib.parse import urlparse


def reserve_intent_scout_research_slots(
    ranked_domains: Sequence[str],
    *,
    intent_domains: Iterable[str],
    protected_domains: Collection[str],
    max_probes: int,
    as_of: datetime,
) -> list[str]:
    """Keep at most two existing site-probe opportunities for intent research.

    The original Scout still verifies first-party sites and supplies all CRM
    and outbound gates. This helper never discovers, fetches or sends anything.
    It only replaces low-priority domain candidates *within* the existing cap.
    """
    if as_of.utcoffset() is None:
        raise ValueError("timezone-aware source rotation required")
    selected = list(ranked_domains)
    intent = sorted(set(intent_domains))
    if not selected or not intent:
        return selected
    slots = min(2, max(0, int(max_probes) // 6), len(intent))
    if not slots:
        return selected
    tick = int(as_of.timestamp() // 1800)
    start = tick % len(intent)
    protected = set(protected_domains) | set(intent)
    for i in range(slots):
        target = intent[(start + i) % len(intent)]
        if target in selected:
            continue
        replaceable = next((
            domain for domain in reversed(selected)
            if domain not in protected
        ), None)
        if replaceable is None:
            continue
        selected.remove(replaceable)
        selected.append(target)
    return selected


SIGNAL_INBOX = Path("runtime/acquisition/signal_inbox.json")

HOME_SERVICE_INTENT_NICHES = {
    "roofing",
    "residential_roofing",
    "roof_repair",
    "hvac",
    "solar",
    "plumbing",
    "restoration",
    "water_damage_restoration",
    "general_contractor",
    "siding",
    "gutter",
}

NON_BUSINESS_HOSTS = {
    "reddit.com", "redd.it", "linkedin.com", "facebook.com",
    "x.com", "twitter.com", "youtube.com", "google.com",
    "cloudflare.com", "revenuecat.com", "vercel.app",
}

_OWNER_CLAIM = re.compile(
    r"\b(?:my|our)\s+(?:website|site|company|business|startup|saas|"
    r"app|product|service)\b|\b(?:i|we)\s+(?:built|build|run|"
    r"own|founded|started|launched|operate)\b",
    re.IGNORECASE,
)
_PERSONAL_COMMERCIAL_REQUEST = re.compile(
    r"\b(?:i|i'm|i've|we|we're|we've)\b[^.!?\n]{0,100}?"
    r"\b(?:need|looking for|struggl(?:e|ing)|trying to|"
    r"how (?:can|do) (?:i|we)|want(?:ing)?|can't|cannot|"
    r"having trouble)\b[^.!?\n]{0,120}?"
    r"\b(?:leads?|customers?|users?|clients?|appointments?|"
    r"sales?|signups?|sign-ups?|conversions?|traffic|seo|"
    r"marketing|visibility|revenue|growth)\b",
    re.IGNORECASE,
)


def _host(value: Any) -> str:
    try:
        host = urlparse(str(value or "").strip()).netloc.casefold()
    except ValueError:
        return ""
    host = host.split("@")[-1].split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _claimed_business_need(observation: Mapping[str, Any], domain: str) -> bool:
    """Do not mistake third-party links or promotional posts for buying intent.

    The poster must mention this specific site, claim a business/product link
    and ask for acquisition or commercial help in their own voice. Even a
    positive match is only a *self-claim* requiring independent verification.
    """
    message = html.unescape(
        str(observation.get("title") or "") + " "
        + str(observation.get("text") or "")
    ).casefold()[:24000]
    return (
        domain in message
        and bool(_OWNER_CLAIM.search(message))
        and bool(_PERSONAL_COMMERCIAL_REQUEST.search(message))
    )


def _score(value: Any) -> int:
    try:
        return max(0, min(100, int(value)))
    except (TypeError, ValueError):
        return 0


def _profile_for_niche(niche: str) -> tuple[str, list[str]]:
    key = str(niche or "").strip().casefold().replace(" ", "_")
    if key in HOME_SERVICE_INTENT_NICHES:
        return (
            "home_service_growth_intent",
            ["local_and_smb_buyers", "software_and_advisory_buyers"],
        )
    if "legal" in key or "law" in key:
        return (
            "legal_plaintiff_growth_firm",
            ["enterprise_and_data_buyers", "software_and_advisory_buyers"],
        )
    if "insurance" in key:
        return (
            "insurance_distribution_growth",
            ["enterprise_and_data_buyers", "software_and_advisory_buyers"],
        )
    return "enterprise_growth_data_team", ["software_and_advisory_buyers"]


def build_intent_seed_records(
    signals: Mapping[str, Any],
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    """Build deduplicated first-party scout seeds from durable intent signals."""
    bounded_limit = max(1, min(int(limit), 50))
    ordered = sorted(
        (
            (str(signal_id), raw)
            for signal_id, raw in signals.items()
            if isinstance(raw, Mapping)
        ),
        key=lambda item: str(item[1].get("last_seen_at") or ""),
        reverse=True,
    )

    rows: list[dict[str, Any]] = []
    seen_domains: set[str] = set()

    for signal_id, raw_value in ordered:
        raw = dict(raw_value)
        source = str(raw.get("source") or "").strip()
        if not source.endswith("_intent"):
            continue
        if raw.get("status") not in {"unresolved", "needs_review"}:
            continue

        candidate_raw = raw.get("raw")
        candidate_raw = (
            dict(candidate_raw)
            if isinstance(candidate_raw, Mapping)
            else {}
        )
        observation = candidate_raw.get("community_intent")
        observation = (
            dict(observation)
            if isinstance(observation, Mapping)
            else {}
        )

        score = _score(
            observation.get("intent_score")
            if observation.get("intent_score") is not None
            else raw.get("lead_score")
        )
        band = str(observation.get("intent_band") or "").strip()
        if score < 35 and band not in {"medium", "high"}:
            continue

        evidence_urls = (
            candidate_raw.get("evidence_urls")
            or observation.get("evidence_urls")
            or ()
        )
        website = ""
        domain = ""
        for value in evidence_urls:
            candidate = str(value or "").strip()
            host = _host(candidate)
            if (
                not candidate.startswith(("http://", "https://"))
                or not host
                or any(
                    host == excluded or host.endswith("." + excluded)
                    for excluded in NON_BUSINESS_HOSTS
                )
                or host in seen_domains
                or not _claimed_business_need(observation, host)
            ):
                continue
            website = candidate
            domain = host
            break
        if not website:
            continue

        niche = str(
            raw.get("niche")
            or observation.get("niche")
            or "commercial_intent"
        ).strip()
        profile_key, pools = _profile_for_niche(niche)
        title = str(observation.get("title") or "").strip()
        text = str(observation.get("text") or "").strip()
        summary = " ".join(value for value in (title, text) if value)[:1800]

        seen_domains.add(domain)
        rows.append({
            "id": None,
            "business_name": "",
            "niche": niche,
            "website": website,
            "icp_profile_key": profile_key,
            "seed_buyer_pools": pools,
            "seed_product_code": "managed_service",
            "seed_source": "community_intent_signal",
            "seed_intent_site_relation": "POSTER_SELF_CLAIM_NOT_VERIFIED",
            "seed_intent_need_relation": "FIRST_PERSON_REQUEST_OBSERVED",
            "seed_intent_signal_id": str(raw.get("signal_id") or signal_id),
            "seed_intent_source": source,
            "seed_intent_score": score,
            "seed_intent_band": band or None,
            "seed_intent_observed_at": (
                str(observation.get("observed_at") or "").strip() or None
            ),
            "seed_intent_pain_points": list(
                observation.get("pain_points") or ()
            ),
            "seed_intent_evidence_url": (
                str(raw.get("url") or observation.get("url") or "").strip()
                or None
            ),
            "seed_intent_summary": summary or None,
            "recovery_source": "signal_inbox",
            "outreach_authorized": False,
            "execution_authority": "none",
        })
        if len(rows) >= bounded_limit:
            break

    return rows


def load_intent_seed_records(
    repo_root: str | Path,
    *,
    limit: int = 12,
) -> list[dict[str, Any]]:
    root = Path(repo_root).resolve()
    try:
        payload = json.loads(
            (root / SIGNAL_INBOX).read_text(encoding="utf-8")
        )
    except (OSError, json.JSONDecodeError):
        return []
    signals = payload if isinstance(payload, dict) else {}
    return build_intent_seed_records(signals, limit=limit)
