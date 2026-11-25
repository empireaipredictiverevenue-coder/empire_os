import pytest

from empire_os.commercial_usage_metering import (
    CommercialTermsEvidence,
    UsageMode,
    build_billable_observation,
)


def verified_terms(**overrides):
    data = {
        "verified": True,
        "source": "manual_contract",
        "reference": "contract:buyer-1",
        "verified_at": "2026-09-20T12:00:00Z",
        "unit_price_cents": 15000,
        "currency": "USD",
        "settlement_asset": "USDT",
        "settlement_chain": "BSC",
    }
    data.update(overrides)
    return CommercialTermsEvidence(**data)


@pytest.mark.parametrize(
    ("mode", "unit"),
    [
        (UsageMode.EVALUATION_SCORE, "evaluation"),
        (UsageMode.EVALUATION_OUTCOME, "verified_outcome"),
        (UsageMode.HOURLY_INTELLIGENCE, "hour"),
        (UsageMode.PAY_PER_LEAD, "verified_lead"),
        (UsageMode.PAY_PER_APPOINTMENT, "verified_appointment"),
        (UsageMode.PAY_PER_CALL, "verified_call"),
        (UsageMode.HYBRID_UPFRONT, "upfront_entitlement"),
        (UsageMode.HYBRID_BACKEND, "verified_backend_outcome"),
    ],
)
def test_recovered_usage_modes_are_evidence_observations(mode, unit):
    result = build_billable_observation(
        mode=mode,
        quantity=1,
        observed_at="2026-09-20T12:30:00Z",
        evidence_refs=["evidence:real:1"],
        terms=verified_terms(),
    )

    assert result.unit == unit
    assert result.billing_ready is True
    assert result.calculated_amount_cents == 15000
    assert result.actual_revenue is False
    assert result.charge_executed is False
    assert result.payment_execution is False
    assert result.revenue_recognition is False
    assert result.execution_authority == "none"


def test_unknown_price_stays_unknown_and_not_billing_ready():
    result = build_billable_observation(
        mode=UsageMode.EVALUATION_SCORE,
        quantity=1,
        observed_at="2026-09-20T12:30:00Z",
        evidence_refs=["omega:score:1"],
        terms=verified_terms(unit_price_cents=None),
    )

    assert result.billing_ready is False
    assert result.calculated_amount_cents is None
    assert "unit_price_unknown" in result.blockers


def test_unverified_terms_cannot_become_billable():
    result = build_billable_observation(
        mode=UsageMode.PAY_PER_LEAD,
        quantity=1,
        observed_at="2026-09-20T12:30:00Z",
        evidence_refs=["lead:verified:1"],
        terms=verified_terms(
            verified=False,
            verified_at=None,
        ),
    )

    assert result.billing_ready is False
    assert result.calculated_amount_cents is None
    assert "commercial_terms_unverified" in result.blockers
    assert "commercial_terms_verified_at_missing" in result.blockers


def test_hourly_usage_calculates_from_explicit_terms_only():
    result = build_billable_observation(
        mode=UsageMode.HOURLY_INTELLIGENCE,
        quantity="1.5",
        observed_at="2026-09-20T12:30:00Z",
        evidence_refs=["worklog:verified:1"],
        terms=verified_terms(unit_price_cents=15000),
    )

    assert result.quantity == "1.5"
    assert result.calculated_amount_cents == 22500
    assert result.actual_revenue is False


def test_billable_observation_requires_provenance():
    with pytest.raises(ValueError, match="evidence refs"):
        build_billable_observation(
            mode=UsageMode.PAY_PER_CALL,
            quantity=1,
            observed_at="2026-09-20T12:30:00Z",
            evidence_refs=[],
            terms=verified_terms(),
        )


@pytest.mark.parametrize("quantity", [0, -1, "NaN", "Infinity"])
def test_quantity_must_be_positive_and_finite(quantity):
    with pytest.raises(ValueError, match="quantity"):
        build_billable_observation(
            mode=UsageMode.PAY_PER_APPOINTMENT,
            quantity=quantity,
            observed_at="2026-09-20T12:30:00Z",
            evidence_refs=["appointment:1"],
            terms=verified_terms(),
        )


def test_commercial_event_projection_is_append_only_observation_shape():
    result = build_billable_observation(
        mode=UsageMode.EVALUATION_OUTCOME,
        quantity=1,
        observed_at="2026-09-20T12:30:00Z",
        evidence_refs=["outcome:verified:1"],
        terms=verified_terms(unit_price_cents=550),
    )

    event = result.to_commercial_event(
        buyer_id="buyer-1",
        product_id="product-evaluation",
    )

    assert event["event_type"] == "billable_usage_observed"
    assert event["amount_cents"] == 550
    assert event["cost_cents"] is None
    assert event["margin_cents"] is None
    assert event["payload"]["actual_revenue"] is False
    assert event["payload"]["payment_execution"] is False


@pytest.mark.parametrize(("mode", "unit"), [
    (UsageMode.API_REQUEST, "completed_api_request"),
    (UsageMode.DATASET_QUERY, "completed_dataset_query"),
    (UsageMode.MCP_TOOL_CALL, "completed_mcp_tool_call"),
])
def test_machine_usage_is_counted_but_never_billed_without_canonical_receipts(mode, unit):
    result = build_billable_observation(mode=mode, quantity=3,
        observed_at="2026-11-25T17:00:00Z", evidence_refs=["test:unverified-completion"],
        terms=verified_terms())
    assert result.unit == unit and result.quantity == "3"
    assert not result.billing_ready and result.calculated_amount_cents is None
    assert "canonical_machine_completion_receipt_not_integrated" in result.blockers
    event = result.to_commercial_event(product_id="test-product")
    assert event["amount_cents"] is None
    for key in ("actual_revenue", "charge_executed", "payment_execution", "settlement_execution", "revenue_recognition"):
        assert event["payload"][key] is False
    assert event["payload"]["execution_authority"] == "none"


@pytest.mark.parametrize("mode", [UsageMode.API_REQUEST, UsageMode.DATASET_QUERY, UsageMode.MCP_TOOL_CALL])
@pytest.mark.parametrize("quantity", ["1.5", True, False, 0, -1, "NaN"])
def test_machine_usage_requires_positive_whole_count(mode, quantity):
    with pytest.raises(ValueError, match="quantity"):
        build_billable_observation(mode=mode, quantity=quantity,
            observed_at="2026-11-25T17:00:00Z", evidence_refs=["test:unverified"], terms=verified_terms())

from datetime import datetime, timezone, timedelta
from empire_os.commercial_usage_metering import review_machine_completion_receipts

def _review(reader, ids=("r1",)):
    return review_machine_completion_receipts(tenant_id="t1", agent_id="a1", product_id="p1",
        mode=UsageMode.MCP_TOOL_CALL, receipt_ids=ids, read_receipt=reader,
        now=datetime(2026,11,25,19,tzinfo=timezone.utc))

def _receipt(**updates):
    row=dict(receipt_id="r1", tenant_id="t1", agent_id="a1", product_id="p1",
        mode="mcp_tool_call", identity_verified=True, entitlement_verified=True,
        tenant_isolation_verified=True, completed=True, synthetic=False, discovery_only=False,
        execution_authority="none", units=1, completed_at="2026-11-25T18:59:00Z",
        completion_evidence_ref="fixture:completion")
    row.update(updates)
    return row

def test_machine_receipt_reader_not_bound_stays_unknown():
    r=_review(None)
    assert r.verified_count is None and not r.billing_ready
    assert "canonical_completion_reader_unavailable" in r.blockers

def test_machine_receipt_exact_binding_is_observation_only():
    calls=[]
    def read(tenant, rid):
        calls.append((tenant,rid))
        return _receipt()
    r=_review(read)
    assert calls==[("t1","r1")] and r.verified_count==1
    assert not r.billing_ready and not r.charge_executed and not r.actual_revenue

@pytest.mark.parametrize("updates", [
    {"tenant_id":"t2"},{"agent_id":"a2"},{"product_id":"p2"},{"receipt_id":"r2"},
    {"mode":"api_request"},{"identity_verified":False},{"entitlement_verified":False},
    {"tenant_isolation_verified":False},{"completed":False},{"synthetic":True},
    {"discovery_only":True},{"execution_authority":"payment"},{"units":True},
    {"units":2},{"completed_at":"2026-11-24T18:59:00Z"},{"completed_at":"2026-11-25T19:01:00Z"},
    {"completion_evidence_ref":""},
])
def test_invalid_completion_never_counted(updates):
    r=_review(lambda tenant,rid:_receipt(**updates))
    assert r.verified_count is None and not r.billing_ready and not r.receipt_refs

def test_duplicate_receipts_and_evidence_fail_closed():
    assert _review(lambda t,r:_receipt(), ("r1","r1")).verified_count is None
    assert _review(lambda t,r:_receipt(receipt_id=r), ("r1","r2")).verified_count is None

def test_reader_exception_does_not_expose_private_error():
    def reader(*args): raise RuntimeError("private fixture")
    r=_review(reader)
    assert r.blockers==("completion_receipt_not_verified",)
