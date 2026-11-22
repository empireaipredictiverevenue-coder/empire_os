from empire_os.intent_review_hold import intent_only_review_candidate
from empire_os.buyer_scout_review_readiness import (
    review_readiness, quarantine_stale_official_readiness,
)


def _candidate(*, state="discovered", reconciliation="NEW_EXTERNAL_BUYER_CANDIDATE"):
    return {
        "id": "false-intent-only-candidate",
        "domain": "example-intent-product.test",
        "business_name": "Example Software Product",
        "website": "https://example-intent-product.test/",
        "review_state": state,
        "reconciliation_state": reconciliation,
        "canonical_prospect_id": None,
        "canonical_buyer_id": None,
        "query_evidence": [{
            "source": "intent_signal_seed",
            "recovery_source": "signal_inbox",
            "intent_signal_id": "some-social-post",
            "target_kind": "intent_seed",
        }],
        "site_evidence": {
            "site_evidence_score": 0.95,
            "business_name_source": "first_party_site_identity",
            "site_business_names": ["Example Software Product"],
            "first_party_email_count": 3,
            "first_party_phone_count": 1,
            "intent_signal_id": "some-social-post",
        },
        "target_buyer_pools": ["software_and_advisory_buyers"],
        "target_product_codes": ["managed_service"],
    }


def test_intent_only_source_must_not_become_review_ready_from_site_contacts():
    row = _candidate()
    assert intent_only_review_candidate(row) is True
    assert review_readiness(row) == (
        False, "community_intent_only_not_buyer_evidence"
    )


def test_historical_unpromoted_intent_only_false_ready_is_quarantined_cas():
    row = _candidate(state="review_ready", reconciliation="REVIEW_READY")
    writes = []
    def patch(method, path, payload):
        writes.append((method, path, payload))
        return [{"id": row["id"]}]
    observed = quarantine_stale_official_readiness([row])
    assert observed["mismatch_ids"] == [row["id"]]
    assert observed["database_write_performed"] is False
    fixed = quarantine_stale_official_readiness([row], patch_call=patch)
    assert fixed["quarantined_count"] == 1
    assert fixed["outbound_sent"] is False
    assert len(writes) == 1
    assert writes[0][0] == "PATCH"
    assert "review_state=eq.review_ready" in writes[0][1]
    assert "canonical_prospect_id=is.null" in writes[0][1]
    assert "canonical_buyer_id=is.null" in writes[0][1]
    assert writes[0][2]["review_state"] == "discovered"


def test_independently_sourced_record_not_blanket_quarantined():
    row = _candidate()
    row["query_evidence"].append({
        "source": "public_research_seed",
        "product_code": "managed_service",
        "buyer_pool": "software_and_advisory_buyers",
    })
    assert intent_only_review_candidate(row) is False
    current = _candidate(state="review_ready", reconciliation="REVIEW_READY")
    current["query_evidence"] = row["query_evidence"]
    preview = quarantine_stale_official_readiness([current])
    assert preview["mismatch_ids"] == []


def test_unknown_or_empty_source_is_not_independent_buying_proof():
    row = _candidate()
    row["query_evidence"].append({"intent_signal_id": "other"})
    assert intent_only_review_candidate(row) is True
