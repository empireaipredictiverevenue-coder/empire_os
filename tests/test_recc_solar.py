import pytest

from empire_os.lead_sources import recc_solar


def test_recc_detail_ignores_group_site_and_keeps_member_website(monkeypatch):
    html = """
    <html>
      <body>
        <a href="https://www.biofertiliser.org.uk">BCS</a>
        <h1>4 Seasons Air Conditioning Limited</h1>
        <a href="https://www.4seasonssolutions.co.uk">
          WWW.4SEASONSSOLUTIONS.CO.UK
        </a>
        <p>80 Langstone Drive Exmouth Devon EX8 4JD</p>
        <p>Tel: 01395266118</p>
        <h4>Sectors:</h4>
        <ul><li>Solar PV</li></ul>
      </body>
    </html>
    """
    monkeypatch.setattr(recc_solar, "_get", lambda _url: html)

    candidate = recc_solar._detail(
        "4 Seasons Air Conditioning Limited",
        "https://www.recc.org.uk/scheme/members/example",
    )

    assert candidate is not None
    assert candidate.raw["business_website"] == (
        "https://www.4seasonssolutions.co.uk"
    )
    assert candidate.phone == "01395266118"
    assert candidate.raw["postcode"] == "EX8 4JD"


def test_recc_label_host_match_rejects_generic_group_label():
    assert recc_solar._label_matches_host(
        "BCS",
        "www.biofertiliser.org.uk",
    ) is False
    assert recc_solar._label_matches_host(
        "WWW.4SEASONSSOLUTIONS.CO.UK",
        "www.4seasonssolutions.co.uk",
    ) is True


def test_recc_run_withholds_partial_candidates_when_detail_fetch_fails(monkeypatch):
    members = [
        ("https://www.recc.org.uk/scheme/members/one", "One Solar"),
        ("https://www.recc.org.uk/scheme/members/two", "Two Solar"),
    ]
    monkeypatch.setattr(recc_solar, "_get", lambda _url: "<html></html>")
    monkeypatch.setattr(recc_solar, "_member_links", lambda _html: members)

    def detail(name, url):
        if name == "One Solar":
            raise TimeoutError("member page unavailable")
        return object()

    monkeypatch.setattr(recc_solar, "_detail", detail)

    with pytest.raises(recc_solar.ReccSourceIncomplete) as captured:
        list(recc_solar.run())

    assert captured.value.attempted == 2
    assert captured.value.fetched == 1
    assert captured.value.failed == 1
    assert "partial candidates withheld" in str(captured.value)


def test_recc_run_yields_candidates_when_all_selected_details_are_fetched(monkeypatch):
    members = [
        ("https://www.recc.org.uk/scheme/members/one", "One Solar"),
        ("https://www.recc.org.uk/scheme/members/two", "Two Solar"),
    ]
    candidates = [object(), object()]
    monkeypatch.setattr(recc_solar, "_get", lambda _url: "<html></html>")
    monkeypatch.setattr(recc_solar, "_member_links", lambda _html: members)
    monkeypatch.setattr(
        recc_solar,
        "_detail",
        lambda name, url: candidates[0 if name == "One Solar" else 1],
    )

    assert list(recc_solar.run()) == candidates
