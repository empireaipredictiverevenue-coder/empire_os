from empire_os.founder_approved_commercial_sync import (
    _identity_rows,
    sync_founder_approved_commercial_pricing,
)


class FakeRequest:
    def __init__(self):
        self.catalog = {}
        self.proposals = []
        self.identity_writes = []

    def __call__(self, method, path, payload=None, **kwargs):
        if path.endswith("/register_commercial_product_identity"):
            self.identity_writes.append(payload["p_product_code"])
            return {
                "product_id": "product-" + payload["p_product_code"],
                "product_code": payload["p_product_code"],
            }

        if path.endswith("/get_commercial_product_catalog"):
            code = payload["p_product_code"]
            row = self.catalog.get(code)
            return [row] if row else []

        if path.endswith("/propose_commercial_product_version"):
            code = payload["p_product_code"]
            self.proposals.append(dict(payload))
            self.catalog[code] = {
                "product_code": code,
                "version_id": "version-" + code,
                "version_state": "PENDING",
                "binding_terms_ready": False,
                "price_basis": dict(payload["p_price_basis"]),
            }
            return {
                "decision": "proposed",
                "version_id": "version-" + code,
                "version_state": "PENDING",
            }

        raise AssertionError((method, path))


def test_founder_commercial_rows_cover_exchange_and_predictive_revenue():
    rows = {row["product_code"]: row for row in _identity_rows()}

    assert len(rows) == 9
    assert rows["exchange_seat_starter"]["amount_cents"] == 9900
    assert rows["exchange_seat_enterprise"]["amount_cents"] == 99900
    assert rows["predictive_revenue_diagnostic"]["amount_cents"] == 2_500_000
    assert (
        rows["predictive_revenue_private_strategic"]["amount_cents"]
        == 25_000_000
    )


def test_founder_commercial_sync_is_idempotent_on_matching_price():
    request = FakeRequest()

    first = sync_founder_approved_commercial_pricing(request=request)
    second = sync_founder_approved_commercial_pricing(request=request)

    assert first["error_count"] == 0
    assert first["result_count"] == 9
    assert len(request.proposals) == 4
    assert first["predictive_revenue_held_count"] == 5
    assert first["predictive_revenue_price_writes_held"] is True
    assert second["error_count"] == 0
    assert second["result_count"] == 9
    assert all(
        row["decision"] == ("held_revised_scope_policy_read_only"
            if row["product_code"].startswith("predictive_revenue_")
            else "existing_approved_price")
        for row in second["results"]
    )
    assert len(request.proposals) == 4
    assert all(code.startswith("exchange_") for code in request.identity_writes)
    assert all(p["p_product_code"].startswith("exchange_") for p in request.proposals)


def test_revised_scope_hold_never_rewrites_existing_or_missing_predictive_versions():
    request = FakeRequest()
    rows = [r for r in _identity_rows() if r["product_family"] == "predictive_revenue"]
    for i, row in enumerate(rows[:4]):
        code = row["product_code"]
        request.catalog[code] = {
            "product_id": "original-" + code,
            "product_code": code,
            "version_id": "original-version-" + code,
            "version_state": "VERIFIED" if i % 2 else "PENDING",
            "binding_terms_ready": bool(i % 2),
            "price_basis": {"state": "VERIFIED", "amount_cents": i*100+100},
        }
    import copy
    before = copy.deepcopy(request.catalog)
    result = sync_founder_approved_commercial_pricing(request=request)
    assert result["ok"] and result["predictive_revenue_held_count"] == 5
    for row in result["results"]:
        if row["product_code"].startswith("predictive_revenue_"):
            assert row["decision"] == "held_revised_scope_policy_read_only"
            assert row["binding_terms_ready"] is False
            assert row["actual_revenue"] is False
    assert all(request.catalog[k] == v for k,v in before.items())
    assert rows[-1]["product_code"] not in request.catalog
    assert all(k.startswith("exchange_") for k in request.identity_writes)
    assert all(p["p_product_code"].startswith("exchange_") for p in request.proposals)
    assert result["payment_mutation"] is False
    assert result["binding_terms_mutated"] is False
