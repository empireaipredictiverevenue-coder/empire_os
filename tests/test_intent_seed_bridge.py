from datetime import datetime, timedelta, timezone
import pytest

from empire_os.intent_seed_bridge import (
    build_intent_seed_records,
    reserve_intent_scout_research_slots,
)


def _signal(
    *,
    signal_id="sig-1",
    source="reddit_intent",
    status="unresolved",
    niche="roofing",
    score=82,
    band="high",
    evidence_urls=None,
):
    return {
        "signal_id": signal_id,
        "status": status,
        "last_seen_at": "2026-10-04T08:00:00+00:00",
        "source": source,
        "niche": niche,
        "url": "https://www.reddit.com/r/roofing/comments/example/",
        "lead_score": score,
        "raw": {
            "entity_kind": "signal",
            "outreach_authority": "none",
            "evidence_urls": list(
                evidence_urls
                or ["https://3pointcontracting.com/roof-replacement/"]
            ),
            "community_intent": {
                "source": "reddit",
                "url": (
                    "https://www.reddit.com/r/roofing/comments/example/"
                ),
                "title": "Need more qualified roofing appointments",
                "text": (
                    "We need 2-4 more qualified appointments per week. "
                    "Google Ads have not been consistently profitable. "
                    "Our company website is "
                    "https://3pointcontracting.com/roof-replacement/."
                ),
                "observed_at": "2026-10-04T07:30:00+00:00",
                "niche": niche,
                "intent_score": score,
                "intent_band": band,
                "pain_points": [
                    "lead_generation",
                    "revenue_growth",
                ],
            },
        },
    }


def test_high_intent_roofing_signal_becomes_review_only_scout_seed():
    rows = build_intent_seed_records({"sig-1": _signal()})

    assert len(rows) == 1
    row = rows[0]
    assert row["business_name"] == ""
    assert row["website"] == (
        "https://3pointcontracting.com/roof-replacement/"
    )
    assert row["icp_profile_key"] == (
        "home_service_growth_intent"
    )
    assert row["seed_intent_signal_id"] == "sig-1"
    assert row["seed_intent_score"] == 82
    assert row["seed_intent_band"] == "high"
    assert row["seed_intent_pain_points"] == [
        "lead_generation",
        "revenue_growth",
    ]
    assert row["outreach_authorized"] is False
    assert row["execution_authority"] == "none"


def test_social_platform_urls_are_not_promoted_as_business_seeds():
    signal = _signal(
        evidence_urls=[
            "https://www.reddit.com/r/roofing/comments/example/",
            "https://www.linkedin.com/posts/example",
        ],
    )
    assert build_intent_seed_records({"sig-1": signal}) == []


def test_low_intent_without_medium_or_high_band_is_held_back():
    signal = _signal(score=20, band="low")
    assert build_intent_seed_records({"sig-1": signal}) == []


def test_resolved_signal_is_not_reseeded():
    signal = _signal(status="resolved")
    assert build_intent_seed_records({"sig-1": signal}) == []


def test_domains_are_deduplicated_using_freshest_signal():
    newer = _signal(signal_id="newer")
    older = _signal(signal_id="older")
    older["last_seen_at"] = "2026-10-03T08:00:00+00:00"

    rows = build_intent_seed_records({
        "older": older,
        "newer": newer,
    })

    assert len(rows) == 1
    assert rows[0]["seed_intent_signal_id"] == "newer"

def test_existing_domain_cap_reserves_two_intent_review_slots_without_spend():
    when = datetime(2026, 11, 22, 19, 0, tzinfo=timezone.utc)
    ranked = [f"search-{i}.example" for i in range(5)]
    ranked += [f"research-{i}.example" for i in range(25)]
    intent = {f"intent-{i}.example" for i in range(12)}
    selected = reserve_intent_scout_research_slots(
        ranked,
        intent_domains=intent,
        protected_domains=set(ranked[:5]),
        max_probes=12,
        as_of=when,
    )
    assert len(selected) == len(ranked) == len(set(selected)) == 30
    assert set(ranked[:5]).issubset(selected)
    assert len(set(selected) & intent) == 2
    assert len(set(ranked) - set(selected)) == 2
    assert ranked == [f"search-{i}.example" for i in range(5)] + [
        f"research-{i}.example" for i in range(25)
    ]


def test_intent_rotation_does_not_exhaust_held_domain_cap():
    base = [f"research-{i}.example" for i in range(30)]
    intent = {f"intent-{i}.example" for i in range(12)}
    moment = datetime(2026, 11, 22, 18, 0, tzinfo=timezone.utc)
    first = reserve_intent_scout_research_slots(
        base, intent_domains=intent,
        protected_domains=(), max_probes=12, as_of=moment,
    )
    later = reserve_intent_scout_research_slots(
        base, intent_domains=intent,
        protected_domains=(), max_probes=12,
        as_of=moment + timedelta(minutes=30),
    )
    assert len(first) == len(later) == 30
    assert len(set(first) & intent) == len(set(later) & intent) == 2
    assert set(first) & intent != set(later) & intent


def test_intent_review_never_displaces_protected_or_changes_tiny_budget():
    moment = datetime(2026, 11, 22, 19, 0, tzinfo=timezone.utc)
    base = ["existing-search.example", "verified-buyer.example"]
    assert reserve_intent_scout_research_slots(
        base, intent_domains={"intent.example"},
        protected_domains=set(base), max_probes=12, as_of=moment,
    ) == base
    assert reserve_intent_scout_research_slots(
        base, intent_domains={"intent.example"},
        protected_domains=(), max_probes=5, as_of=moment,
    ) == base
    with pytest.raises(ValueError, match="timezone-aware"):
        reserve_intent_scout_research_slots(
            base, intent_domains={"intent.example"},
            protected_domains=(), max_probes=12,
            as_of=datetime(2026, 11, 22, 19, 0),
        )

def test_editorial_link_cannot_become_the_commercial_buyer():
    signal = _signal(evidence_urls=["https://hackermrr.com/stories/example"])
    obs = signal["raw"]["community_intent"]
    obs["title"] = "He built a photo management tool"
    obs["text"] = (
        "Someone else founded LunaFinder, and the article discusses "
        "its development and revenue. Read https://hackermrr.com/stories/example"
    )
    assert build_intent_seed_records({"editorial": signal}) == []


def test_product_launch_not_confused_with_buying_request():
    signal = _signal(evidence_urls=["https://gotemail.net"])
    obs = signal["raw"]["community_intent"]
    obs["title"] = "GotEmail is a native mail app, now launched"
    obs["text"] = (
        "I built GotEmail. We launched the product and 500 people bought it. "
        "I need better inbox management for my ten accounts. "
        "See https://gotemail.net for the product."
    )
    assert build_intent_seed_records({"launch": signal}) == []


@pytest.mark.parametrize("url", [
    "https://preview.redd.it/example.png",
    "https://i.redd.it/example.png",
    "https://developers.cloudflare.com/docs/example",
    "https://chromewebstore.google.com/detail/example",
    "https://verified.revenuecat.com/app/example",
])
def test_platform_and_media_links_are_not_scout_businesses(url):
    signal = _signal(evidence_urls=[url])
    signal["raw"]["community_intent"]["text"] = (
        "We need new customers for our company and site at " + url
    )
    assert build_intent_seed_records({"platform": signal}) == []


def test_unattributed_link_cannot_become_self_claimed_buyer():
    signal = _signal()
    signal["raw"]["community_intent"]["text"] = (
        "We need more customers, but please look at this other "
        "company as a case study. It might be useful."
    )
    assert build_intent_seed_records({"unattributed": signal}) == []


def test_self_claim_remains_unverified_even_when_request_is_real():
    row = build_intent_seed_records({"request": _signal()})[0]
    assert row["seed_intent_site_relation"] == "POSTER_SELF_CLAIM_NOT_VERIFIED"
    assert row["seed_intent_need_relation"] == "FIRST_PERSON_REQUEST_OBSERVED"
    assert row["outreach_authorized"] is False
    assert row["execution_authority"] == "none"

def test_generic_founder_lesson_is_not_a_direct_request_for_customers():
    signal = _signal(evidence_urls=["https://aiforest.app/"])
    obs = signal["raw"]["community_intent"]
    obs["title"] = "Someone paid to list their startup on my website"
    obs["text"] = (
        "I launched AIForest, an AI tool directory. The second sale feels "
        "incredible. 3 things I've learned: traffic doesn't guarantee revenue. "
        "You don't need hundreds of customers to validate an idea. "
        "Still figuring out SEO, growth, and customer acquisition. "
        "See https://aiforest.app/"
    )
    assert build_intent_seed_records({"advice": signal}) == []


def test_first_person_growth_need_with_linked_product_is_research_only():
    signal = _signal(evidence_urls=["https://www.assetjay.com/"])
    obs = signal["raw"]["community_intent"]
    obs["title"] = "Finding users outside Reddit"
    obs["text"] = (
        "I've been struggling to figure out where to find my first users. "
        "My product, AssetJay.com, serves small businesses and I'd like "
        "advice about growing organically."
    )
    rows = build_intent_seed_records({"growth": signal})
    assert len(rows) == 1
    assert rows[0]["website"] == "https://www.assetjay.com/"
    assert rows[0]["seed_intent_site_relation"] == "POSTER_SELF_CLAIM_NOT_VERIFIED"
    assert rows[0]["outreach_authorized"] is False
