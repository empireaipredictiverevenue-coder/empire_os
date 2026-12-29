"""Cross-module regression tests for fail-closed Solar evidence handling."""
import pytest

from empire_os.canonical_data_gateway import DataGatewayUnavailable


def test_solar_map_unavailable_read_is_not_empty():
    from empire_os.solar_opportunity_map import _get

    with pytest.raises(DataGatewayUnavailable):
        _get(lambda *args, **kwargs: None, "/rest/v1/prospects", {"id": "eq.x"})


def test_solar_map_rejects_malformed_rows_but_accepts_real_empty_list():
    from empire_os.solar_opportunity_map import _get

    assert _get(lambda *args, **kwargs: [], "/rest/v1/prospects", {}) == []
    with pytest.raises(ValueError, match="invalid row"):
        _get(lambda *args, **kwargs: [None], "/rest/v1/prospects", {})


def test_buyer_review_materializer_unavailable_read_fails_closed():
    from empire_os.buyer_review_materializer import _get

    with pytest.raises(DataGatewayUnavailable):
        _get(lambda *args, **kwargs: None, "/rest/v1/prospects", {})


def test_source_buyer_bridge_unavailable_read_fails_closed():
    from empire_os.source_buyer_review_bridge import _get

    with pytest.raises(DataGatewayUnavailable):
        _get(lambda *args, **kwargs: None, "/rest/v1/prospect_acquisitions", {})


def test_solar_automation_unavailable_read_fails_closed():
    from empire_os.solar_opportunity_map_automation import _read_rows

    with pytest.raises(DataGatewayUnavailable):
        _read_rows(lambda *args, **kwargs: None, "/rest/v1/prospects")


def test_market_pricing_repository_unavailable_responses_fail_closed():
    from empire_os.market_pricing_repository import _mapping, _rows

    with pytest.raises(DataGatewayUnavailable):
        _rows(None)
    with pytest.raises(DataGatewayUnavailable):
        _mapping(None, operation="test")


def test_solar_economics_apply_unavailable_catalog_fails_closed():
    from empire_os.solar_economics_apply import apply_market_economics

    with pytest.raises(DataGatewayUnavailable):
        apply_market_economics(
            "GB",
            request=lambda *args, **kwargs: None,
        )


def test_solar_economics_observation_loader_rejects_partial_unreadable_set(tmp_path, monkeypatch):
    from empire_os import solar_economics_readiness as readiness

    (tmp_path / "good.json").write_text('{"status":"success"}', encoding="utf-8")
    (tmp_path / "bad.json").write_text('{"status":"success"}', encoding="utf-8")
    original = readiness._read

    def selective_read(path):
        if path.name == "bad.json":
            raise PermissionError("simulated read failure")
        return original(path)

    monkeypatch.setattr(readiness, "_read", selective_read)
    with pytest.raises(readiness.EconomicsObservationLoadError):
        readiness.load_observations(root=tmp_path)


def test_solar_economics_observation_loader_rejects_non_object_json(tmp_path):
    from empire_os import solar_economics_readiness as readiness

    (tmp_path / "bad.json").write_text("[]", encoding="utf-8")
    with pytest.raises(readiness.EconomicsObservationLoadError):
        readiness.load_observations(root=tmp_path)


def test_recc_source_withholds_all_candidates_on_partial_detail_failure(monkeypatch):
    from empire_os.lead_sources import recc_solar

    members = [
        ("https://www.recc.org.uk/scheme/members/a", "A Solar"),
        ("https://www.recc.org.uk/scheme/members/b", "B Solar"),
    ]
    monkeypatch.setattr(recc_solar, "_get", lambda url: "<html></html>")
    monkeypatch.setattr(recc_solar, "_member_links", lambda html: members)

    def detail(name, url):
        if name == "A Solar":
            raise TimeoutError("source incomplete")
        return object()

    monkeypatch.setattr(recc_solar, "_detail", detail)
    with pytest.raises(recc_solar.ReccSourceIncomplete) as error:
        list(recc_solar.run())
    assert error.value.attempted == 2
    assert error.value.fetched == 1
    assert error.value.failed == 1



def test_solar_automation_rejects_malformed_rows():
    from empire_os.solar_opportunity_map_automation import _read_rows

    with pytest.raises(ValueError, match="invalid row"):
        _read_rows(lambda *args, **kwargs: [{"id": "valid"}, None], "/rest/v1/prospects")
