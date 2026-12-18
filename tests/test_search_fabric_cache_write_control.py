"""Regression coverage for Search Fabric's explicit cache read/write opt-out."""

from importlib import import_module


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


def _isolated_cache_dir(monkeypatch, tmp_path):
    cache_dir = tmp_path / "search-cache"
    monkeypatch.setattr(search_module, "CACHE_DIR", cache_dir)
    return cache_dir


def test_use_cache_false_writes_no_file_to_real_cache_store(
    monkeypatch,
    tmp_path,
):
    _install_isolated_provider(monkeypatch)
    cache_dir = _isolated_cache_dir(monkeypatch, tmp_path)

    response = search_module.search("roofing", use_cache=False)

    assert response["organic"]
    assert response["searchParameters"]["cache"] is False
    assert not cache_dir.exists()


def test_use_cache_false_does_not_read_existing_real_cache(
    monkeypatch,
    tmp_path,
):
    _install_isolated_provider(monkeypatch)
    cache_dir = _isolated_cache_dir(monkeypatch, tmp_path)
    cached = {
        "organic": [{
            "title": "Cached roofing services",
            "link": "https://cached.example.test/roofing",
            "snippet": "Cached roofing company services",
            "position": 1,
        }],
        "searchParameters": {
            "engine": "test_engine",
            "quality_gate": "lexical_v2",
            "cache": True,
        },
        "credits_left": 999999,
    }
    search_module._set_cache("test_engine", "roofing", 10, cached)
    cache_file = search_module._cache_key("test_engine", "roofing", 10)
    before = cache_file.read_bytes()

    response = search_module.search("roofing", use_cache=False)

    assert (
        response["organic"][0]["link"]
        == "https://roofing.example.test/services"
    )
    assert response["searchParameters"]["cache"] is False
    assert cache_file.read_bytes() == before
    assert sorted(
        item.name for item in cache_dir.iterdir()
    ) == [cache_file.name]


def test_default_cache_mode_writes_then_reads_real_cache(
    monkeypatch,
    tmp_path,
):
    _install_isolated_provider(monkeypatch)
    cache_dir = _isolated_cache_dir(monkeypatch, tmp_path)
    fetches = []

    def fake_fetch(*args):
        fetches.append(args)
        return "raw-response"

    monkeypatch.setattr(search_module, "_fetch", fake_fetch)

    first = search_module.search("roofing")
    cache_file = search_module._cache_key("test_engine", "roofing", 10)

    assert cache_file.exists()
    assert first["searchParameters"]["cache"] is False
    assert len(fetches) == 1
    before = cache_file.read_bytes()

    second = search_module.search("roofing")

    assert second["searchParameters"]["cache"] is True
    assert (
        second["organic"][0]["link"]
        == "https://roofing.example.test/services"
    )
    assert len(fetches) == 1
    assert cache_file.read_bytes() == before
    assert sorted(
        item.name for item in cache_dir.iterdir()
    ) == [cache_file.name]


def test_serp_api_route_with_real_adapter_writes_no_cache(
    monkeypatch,
    tmp_path,
):
    _install_isolated_provider(monkeypatch)
    cache_dir = _isolated_cache_dir(monkeypatch, tmp_path)
    api_module = import_module("empire_os.search_intelligence.api")
    monkeypatch.setattr(
        api_module,
        "configured_search_console_adapter",
        lambda: object(),
    )
    router = api_module.create_search_router()
    route = next(
        item for item in router.routes
        if item.path == "/v1/search/serp/snapshot"
    )

    result = route.endpoint(
        api_module.SerpQueryRequest(query="roofing")
    )

    assert result["snapshot"]["cache"] is False
    assert result["snapshot"]["available"] is True
    assert (
        result["snapshot"]["results"][0]["url"]
        == "https://roofing.example.test/services"
    )
    assert not cache_dir.exists()


def test_use_cache_false_skips_stale_cache_on_degraded_fallback(monkeypatch):
    public_fallback = import_module("empire_os.search_fabric.public_fallback")
    monkeypatch.setattr(
        search_module,
        "search",
        lambda *args, **kwargs: {
            "organic": [],
            "searchParameters": {
                "q": "roofing",
                "num": 10,
                "engine": "none",
                "search_state": "PROVIDER_DEGRADED",
            },
            "error": "All engines failed",
        },
    )
    monkeypatch.setattr(
        public_fallback,
        "search_public_web",
        lambda *args, **kwargs: [],
    )

    def forbidden_read(*args, **kwargs):
        raise AssertionError("use_cache=False read historical cache")

    monkeypatch.setattr(
        search_module,
        "_last_known_good_cache",
        forbidden_read,
    )

    result = search_module.search_resilient("roofing", use_cache=False)

    assert result["searchParameters"]["search_state"] == "PROVIDER_DEGRADED"
    assert result["search_operational_status"] == "DEGRADED"


def test_use_cache_false_skips_stale_cache_when_fallback_rows_rejected(
    monkeypatch,
):
    public_fallback = import_module("empire_os.search_fabric.public_fallback")
    monkeypatch.setattr(
        search_module,
        "search",
        lambda *args, **kwargs: {
            "organic": [],
            "searchParameters": {
                "q": "roofing",
                "num": 10,
                "engine": "none",
                "search_state": "PROVIDER_DEGRADED",
            },
            "error": "All engines failed",
        },
    )
    monkeypatch.setattr(
        public_fallback,
        "search_public_web",
        lambda *args, **kwargs: [{
            "title": "Unrelated cake recipe",
            "link": "https://unrelated.example.test/cake",
            "snippet": "A recipe for cake.",
            "position": 1,
            "engine": "brave_web",
        }],
    )

    def forbidden_read(*args, **kwargs):
        raise AssertionError("use_cache=False read historical cache")

    monkeypatch.setattr(
        search_module,
        "_last_known_good_cache",
        forbidden_read,
    )

    result = search_module.search_resilient("roofing", use_cache=False)

    assert result["searchParameters"]["search_state"] == "PROVIDER_DEGRADED"
    assert result["search_operational_status"] == "DEGRADED"


def test_default_mode_reads_stale_cache_on_degraded_fallback(monkeypatch):
    public_fallback = import_module("empire_os.search_fabric.public_fallback")
    stale = {
        "organic": [],
        "searchParameters": {
            "q": "roofing",
            "num": 10,
            "engine": "test_engine",
            "cache": True,
            "stale_cache": True,
            "search_state": "STALE_RESULTS",
        },
    }
    monkeypatch.setattr(
        search_module,
        "search",
        lambda *args, **kwargs: {
            "organic": [],
            "searchParameters": {
                "q": "roofing",
                "num": 10,
                "engine": "none",
                "search_state": "PROVIDER_DEGRADED",
            },
            "error": "All engines failed",
        },
    )
    monkeypatch.setattr(
        public_fallback,
        "search_public_web",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(search_module, "_get_cache", lambda *args: None)

    stale_reads = []

    def stale_cache(query, num):
        stale_reads.append((query, num))
        return stale

    monkeypatch.setattr(
        search_module,
        "_last_known_good_cache",
        stale_cache,
    )

    result = search_module.search_resilient("roofing")

    assert result is stale
    assert stale_reads == [("roofing", 10)]
