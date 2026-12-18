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
