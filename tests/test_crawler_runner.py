import json
from types import SimpleNamespace

from empire_os import crawler_runner
from empire_os.crawler_runner import ingest_candidate, run_source_safe
from empire_os.lead_sources import LeadCandidate


def candidate():
    return LeadCandidate(
        name="Real Roofing LLC",
        phone="512-555-0101",
        niche="roofing",
        metro="Austin",
        state="TX",
        source="overpass_osm",
        lead_score=82,
        url="https://source.example/record/123",
    )


def test_ingest_candidate_new_uses_atomic_writer():
    written = []

    def reader(path, params):
        assert path == "/rest/v1/prospects"
        return []

    def writer(payload):
        written.append(payload)
        return {
            "decision": "created",
            "prospect_id": "prospect-1",
        }

    result = ingest_candidate(candidate(), reader=reader, writer=writer)

    assert result["decision"] == "created"
    assert len(written) == 1
    assert written[0]["prospect"]["business_name"] == "Real Roofing LLC"
    assert written[0]["identity_keys"] == [
        "phone_metro:5125550101|austin",
        "name_metro:real roofing llc|austin",
    ]


def test_ingest_candidate_match_is_read_only():
    writer_calls = []

    def reader(path, params):
        return [{
            "id": "existing-1",
            "business_name": "Real Roofing LLC",
            "phone": "5125550101",
            "metro": "Austin",
            "niche": "roofing",
        }]

    def writer(payload):
        writer_calls.append(payload)
        raise AssertionError("matched prospect must not write")

    result = ingest_candidate(candidate(), reader=reader, writer=writer)

    assert result["decision"] == "matched"
    assert result["prospect"]["id"] == "existing-1"
    assert writer_calls == []


def test_run_source_safe_fails_closed_without_legacy_fallback(monkeypatch):
    candidates = [
        candidate(),
        LeadCandidate(
            name="Second Real Roofing LLC",
            niche="roofing",
            metro="Austin",
            source="overpass_osm",
            url="https://source.example/record/456",
        ),
    ]

    src = SimpleNamespace(
        name="permits",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter(candidates),
    )

    calls = []

    def fail_ingest(cand):
        calls.append(cand.name)
        raise RuntimeError("ingest_prospect_atomic unavailable")

    monkeypatch.setattr(
        "empire_os.crawler_runner.ingest_candidate",
        fail_ingest,
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda *args, **kwargs: None,
    )

    found, accepted, errors = run_source_safe(src, None, False)

    assert found == 2
    assert accepted == 0
    assert errors == 2
    assert calls == ["Real Roofing LLC", "Second Real Roofing LLC"]


def test_run_source_safe_dry_run_never_ingests(monkeypatch):
    src = SimpleNamespace(
        name="permits",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter([candidate()]),
    )

    monkeypatch.setattr(
        "empire_os.crawler_runner.ingest_candidate",
        lambda cand: (_ for _ in ()).throw(
            AssertionError("dry-run must not ingest")
        ),
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda *args, **kwargs: None,
    )

    found, accepted, errors = run_source_safe(src, None, True)

    assert (found, accepted, errors) == (1, 0, 0)

def test_ingest_candidate_accepts_direct_endpoint_payload():
    writes = []

    payload = {
        "name": "Observed Plumbing Ltd",
        "phone": "020 7946 0101",
        "niche": "plumbing",
        "metro": "London",
        "source": "aeo_form",
        "lead_score": 71,
        "url": "https://source.example/form/456",
    }

    def reader(path, params):
        return []

    def writer(body):
        writes.append(body)
        return {
            "decision": "created",
            "prospect": {"id": "prospect-real-2"},
        }

    result = ingest_candidate(payload, reader=reader, writer=writer)

    assert result["decision"] == "created"
    assert result["prospect"]["id"] == "prospect-real-2"
    assert writes[0]["prospect"]["business_name"] == "Observed Plumbing Ltd"
    assert writes[0]["prospect"]["contact_source"] == "aeo_form"

def test_run_source_safe_respects_max_candidates(monkeypatch):
    candidates = [
        candidate(),
        LeadCandidate(
            name="Second Real Roofing LLC",
            niche="roofing",
            metro="Austin",
            source="overpass_osm",
        ),
    ]

    src = SimpleNamespace(
        name="permits",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter(candidates),
    )

    calls = []

    monkeypatch.setattr(
        "empire_os.crawler_runner.ingest_candidate",
        lambda cand: calls.append(cand.name) or {
            "decision": "created",
            "prospect": {"id": "prospect-1"},
        },
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda *args, **kwargs: None,
    )

    found, accepted, errors = run_source_safe(
        src,
        None,
        False,
        max_candidates=1,
    )

    assert (found, accepted, errors) == (1, 1, 0)
    assert calls == ["Real Roofing LLC"]


def test_run_source_safe_rejects_signal_before_ingest(monkeypatch):
    signal_candidate = LeadCandidate(
        name="Example Property Owner LLC (Queens)",
        phone="212-555-0101",
        niche="roofing",
        metro="NYC",
        source="permits_nyc",
        url="https://example.test/permit/123",
        raw={"job__": "123"},
    )

    src = SimpleNamespace(
        name="permits",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter([signal_candidate]),
    )

    calls = []
    queued = []

    monkeypatch.setattr(
        "empire_os.crawler_runner.ingest_candidate",
        lambda cand: calls.append(cand.name),
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.enqueue_signal",
        lambda cand, quality=None: queued.append(cand.name) or {
            "signal_id": "test-signal-1",
            "decision": "created",
            "locale": {},
        },
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda *args, **kwargs: None,
    )

    found, accepted, errors = run_source_safe(
        src,
        None,
        False,
        max_candidates=1,
    )

    assert (found, accepted, errors) == (1, 1, 0)
    assert calls == []
    assert queued == ["Example Property Owner LLC (Queens)"]



def test_main_returns_nonzero_when_only_source_errors_and_accepts_nothing(
    monkeypatch,
):
    import sys
    import empire_os.crawler_runner as crawler
    import empire_os.lead_sources as lead_sources

    src = SimpleNamespace(
        name="overpass",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter(()),
    )
    monkeypatch.setitem(lead_sources._REGISTRY, "overpass", src)
    monkeypatch.setattr(crawler, "_import_sources", lambda: None)
    monkeypatch.setattr(
        crawler,
        "run_source_safe",
        lambda *args, **kwargs: (0, 0, 1),
    )
    monkeypatch.setattr(crawler, "log", lambda *args, **kwargs: None)
    monkeypatch.setattr(crawler.signal, "signal", lambda *args, **kwargs: None)
    monkeypatch.setattr(crawler.signal, "alarm", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["crawler_runner", "--source", "overpass", "--max-candidates", "1"],
    )

    assert crawler.main() == 1


def test_main_keeps_healthy_zero_result_as_success(monkeypatch):
    import sys
    import empire_os.crawler_runner as crawler
    import empire_os.lead_sources as lead_sources

    src = SimpleNamespace(
        name="overpass",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter(()),
    )
    monkeypatch.setitem(lead_sources._REGISTRY, "overpass", src)
    monkeypatch.setattr(crawler, "_import_sources", lambda: None)
    monkeypatch.setattr(
        crawler,
        "run_source_safe",
        lambda *args, **kwargs: (0, 0, 0),
    )
    monkeypatch.setattr(crawler, "log", lambda *args, **kwargs: None)
    monkeypatch.setattr(crawler.signal, "signal", lambda *args, **kwargs: None)
    monkeypatch.setattr(crawler.signal, "alarm", lambda *args, **kwargs: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["crawler_runner", "--source", "overpass", "--max-candidates", "1"],
    )

    assert crawler.main() == 0



def test_run_source_safe_logs_matched_inventory_separately(monkeypatch):
    src = SimpleNamespace(
        name="overpass",
        tier="real",
        requires=[],
        run_fn=lambda metro=None: iter([candidate()]),
    )
    events = []

    monkeypatch.setattr(
        "empire_os.crawler_runner.ingest_candidate",
        lambda cand: {
            "decision": "matched",
            "prospect": {"id": "existing-1"},
        },
    )
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda level, msg, **kwargs: events.append((level, msg, kwargs)),
    )

    found, accepted, errors = run_source_safe(src, None, False)

    assert (found, accepted, errors) == (1, 1, 0)
    assert any(msg == "prospect_matched" for _, msg, _ in events)
    assert not any(msg == "prospect_acquired" for _, msg, _ in events)


def test_dry_run_signal_never_queues_or_ingests(monkeypatch):
    import empire_os.crawler_runner as crawler
    signal_candidate = LeadCandidate(
        name="Severe Thunderstorm Warning", niche="roofing", metro="Austin",
        source="nws_alerts", url="https://api.weather.gov/alerts/observed",
    )
    src = SimpleNamespace(name="nws_alerts", tier="real", requires=[],
                          run_fn=lambda metro=None: iter([signal_candidate]))
    def forbidden(*args, **kwargs):
        raise AssertionError("OBSERVE must not write")
    monkeypatch.setattr(crawler, "enqueue_signal", forbidden)
    monkeypatch.setattr(crawler, "ingest_candidate", forbidden)
    events = []
    monkeypatch.setattr(crawler, "log", lambda *args, **kwargs: events.append(args))
    assert crawler.run_source_safe(src, None, True) == (1, 0, 0)
    assert ("DRYRUN", "signal_candidate") in events
    assert not any("signal_queued" in event for event in events)

def test_log_serializes_native_uuid(capsys, tmp_path, monkeypatch):
    """Production DB UUID values must remain safe at the crawler JSON boundary."""
    from uuid import UUID
    import empire_os.crawler_runner as runner

    log_path = tmp_path / "crawler.jsonl"
    monkeypatch.setattr(runner, "LOG_PATH", log_path)

    value = UUID("12345678-1234-5678-1234-567812345678")
    runner.log("INFO", "uuid_boundary_test", prospect_id=value)

    output = capsys.readouterr().out
    assert str(value) in output
    assert str(value) in log_path.read_text()



def test_run_source_safe_records_incomplete_recc_source_as_error(monkeypatch):
    from empire_os.lead_sources.recc_solar import ReccSourceIncomplete

    def incomplete_run(metro=None):
        raise ReccSourceIncomplete(attempted=4, fetched=3, failed=1)
        yield

    src = SimpleNamespace(
        name="recc_solar",
        tier="real",
        requires=[],
        run_fn=incomplete_run,
    )
    events = []
    monkeypatch.setattr(
        "empire_os.crawler_runner.log",
        lambda level, msg, **kwargs: events.append((level, msg, kwargs)),
    )
    result = run_source_safe(src, None, False)
    assert result == (0, 0, 1)
    assert any(
        level == "ERROR" and msg == "source_crashed"
        and fields["source"] == "recc_solar"
        and "partial candidates withheld" in fields["error"]
        for level, msg, fields in events
    )
    assert any(
        msg == "source_run_done" and fields["errors"] == 1
        for _, msg, fields in events
    )


def test_crawler_run_backend_provenance_uses_canonical_runtime_env(monkeypatch):
    monkeypatch.setattr(
        crawler_runner,
        "load_runtime_env",
        lambda _path: {"EMPIRE_DATA_BACKEND": "empiredb"},
    )
    assert crawler_runner._canonical_backend_for_run() == "empiredb"

    monkeypatch.setattr(crawler_runner, "load_runtime_env", lambda _path: {})
    assert crawler_runner._canonical_backend_for_run() == "empiredb"


def test_crawler_log_attaches_current_run_id(monkeypatch, tmp_path):
    log_path = tmp_path / "crawler_runs.jsonl"
    monkeypatch.setattr(crawler_runner, "LOG_PATH", log_path)
    monkeypatch.setattr(crawler_runner, "CURRENT_RUN_ID", "run-proof-123")
    crawler_runner.log("INFO", "fixture_event", source="recc_solar")
    row = json.loads(log_path.read_text().strip())
    assert row["run_id"] == "run-proof-123"
    assert row["source"] == "recc_solar"
