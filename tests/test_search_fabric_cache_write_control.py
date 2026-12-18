"""Regression coverage for Search Fabric's explicit cache-write opt-out."""

from importlib import import_module

import pytest


search_module = import_module("empire_os.search_fabric.search")


def _install_isolated_provider(monkeypatch):
    engine = {
        "name": "test_engine",
        "type": "html",
        "base": "https://search.example.test/",
        "method": "GET",
        "query_param": "q",
        "requires_key": False,
        "auto": True,
    }
    monkeypatch.setattr(search_module, "ENGINES", [engine])
    monkeypatch.setattr(search_module, "BRAVE_API_KEY", "")
    monkeypatch.setattr(search_module, "_fetch", lambda *_args: "raw-response")
    monkeypatch.setattr(
        search_module,
        "PARSERS",
        {
            "test_engine": lambda _raw: [
                {
                    "title": "Roofing services",
                    "link": "https://roofing.example.test/services",
                    "snippet": "Roofing company services",
                    "position": 1,
                }
            ]
        },
    )


def test_use_cache_false_skips_cache_reads_and_writes(monkeypatch):
    _install_isolated_provider(monkeypatch)
    reads = []
    writes = []
    monkeypatch.setattr(
        search_module,
        "_get_cache",
        lambda *args: reads.append(args),
    )
    monkeypatch.setattr(
        search_module,
        "_set_cache",
        lambda *args: writes.append(args),
    )

    response = search_module.search("roofing", use_cache=False)

    assert response["organic"]
    assert response["searchParameters"]["cache"] is False
    assert reads == []
    assert writes == []


def test_default_cache_mode_still_reads_and_writes(monkeypatch):
    _install_isolated_provider(monkeypatch)
    reads = []
    writes = []
    monkeypatch.setattr(
        search_module,
        "_get_cache",
        lambda *args: reads.append(args),
    )
    monkeypatch.setattr(
        search_module,
        "_set_cache",
        lambda *args: writes.append(args),
    )

    response = search_module.search("roofing")

    assert response["organic"]
    assert len(reads) == 1
    assert len(writes) == 1


def test_serp_adapter_forwards_explicit_cache_opt_out():
    serp_module = import_module("empire_os.search_intelligence.serp")
    observed = {}

    def search_fn(query, **kwargs):
        observed["query"] = query
        observed.update(kwargs)
        return {
            "organic": [],
            "searchParameters": {"engine": "test_engine", "cache": False},
        }

    serp_module.SearchFabricSerpAdapter(search_fn=search_fn).snapshot(
        "roofing",
        use_cache=False,
    )

    assert observed == {
        "query": "roofing",
        "num": 10,
        "use_cache": False,
    }


def test_serp_adapter_default_preserves_existing_search_callable_contract():
    serp_module = import_module("empire_os.search_intelligence.serp")
    observed = {}

    def legacy_search_fn(query, *, num):
        observed["query"] = query
        observed["num"] = num
        return {
            "organic": [],
            "searchParameters": {"engine": "test_engine", "cache": False},
        }

    serp_module.SearchFabricSerpAdapter(
        search_fn=legacy_search_fn
    ).snapshot("roofing")

    assert observed == {"query": "roofing", "num": 10}


def test_serp_api_route_disables_cache_population(monkeypatch):
    api_module = import_module("empire_os.search_intelligence.api")
    observed = {}

    class FakeSnapshot:
        def as_dict(self):
            return {"cache": False}

    class FakeAdapter:
        def snapshot(self, query, **kwargs):
            observed["query"] = query
            observed.update(kwargs)
            return FakeSnapshot()

    monkeypatch.setattr(
        api_module,
        "configured_search_console_adapter",
        lambda: object(),
    )
    monkeypatch.setattr(api_module, "SearchFabricSerpAdapter", FakeAdapter)
    router = api_module.create_search_router()
    route = next(
        item for item in router.routes
        if item.path == "/v1/search/serp/snapshot"
    )

    result = route.endpoint(
        api_module.SerpQueryRequest(query="roofing")
    )

    assert result["snapshot"]["cache"] is False
    assert observed["query"] == "roofing"
    assert observed["use_cache"] is False
