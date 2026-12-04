import json

from empire_os.media_research_bridge import (
    build_media_research_candidates,
    refresh_media_research_bridge,
)


def research_payload():
    return {
        "schema_version": "empire.opportunity_research_batch.v1",
        "mode": "OBSERVE",
        "generated_at": "2026-09-23T14:00:00+00:00",
        "actions": [
            {
                "opportunity_key": "community_pain:search_visibility",
                "opportunity_class": "community_pain",
                "title": "Search Visibility",
                "planned_query_count": 2,
                "queries": [
                    '"Search Visibility" businesses',
                    '"Search Visibility" software service',
                ],
                "observations": [
                    {
                        "query": '"Search Visibility" businesses',
                        "observation_type": "public_search_result",
                        "title": "Example result",
                        "snippet": "Observed public snippet",
                        "url": "https://example.test/a",
                        "verified_fact": False,
                    },
                    {
                        "query": '"Search Visibility" software service',
                        "observation_type": "public_search_result",
                        "title": "Second result",
                        "snippet": "Second observed snippet",
                        "url": "https://example.test/b",
                        "verified_fact": False,
                    },
                ],
            }
        ],
        "execution_authority": "none",
    }


def test_research_bridge_creates_claimless_evidence_pack():
    result = build_media_research_candidates(research_payload())

    assert result["source_available"] is True
    assert result["candidate_count"] == 1
    assert result["source_observation_count"] == 2
    assert result["verified_claim_count"] == 0
    assert result["script_ready_count"] == 0
    assert result["search_observations_are_verified_facts"] is False

    pack = result["candidates"][0]
    assert pack["topic"] == "Search Visibility"
    assert pack["claims"] == []
    assert len(pack["sources"]) == 2
    assert pack["source_observation_count"] == 2
    assert pack["verified_claim_count"] == 0
    assert pack["claim_verification_required"] is True
    assert pack["script_ready"] is False
    assert pack["source_observations_are_verified_facts"] is False
    assert pack["automatic_script_generation_authorized"] is False
    assert pack["public_publish_authorized"] is False
    assert pack["execution_authority"] == "none"


def test_missing_research_stays_unavailable():
    result = build_media_research_candidates(None)

    assert result["source_available"] is False
    assert result["candidate_count"] == 0
    assert result["verified_claim_count"] == 0
    assert result["script_ready_count"] == 0


def test_refresh_writes_only_media_runtime_input(tmp_path, monkeypatch):
    from empire_os import media_research_bridge as bridge
    monkeypatch.setattr(bridge, "_pinned_captured_packs", lambda: [])
    monkeypatch.setattr(bridge, "_read_greg_feed", lambda: (_ for _ in ()).throw(OSError("offline")))
    monkeypatch.setattr(bridge, "_verify_captured_search", lambda packs: None)
    source = tmp_path / "runtime/opportunity_radar/research_latest.json"
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps(research_payload()))

    result = refresh_media_research_bridge(tmp_path)

    assert result["candidate_count"] == 1
    assert result["external_action_performed"] is False
    assert result["database_write_performed"] is False

    path = (
        tmp_path
        / "runtime/media_os/input/research_pack_candidates.json"
    )
    assert path.exists()

    saved = json.loads(path.read_text())
    assert saved["candidate_count"] == 1
    assert saved["verified_claim_count"] == 0
    assert saved["automatic_script_generation_authorized"] is False
    assert saved["execution_authority"] == "none"


def test_captured_real_preview_replay_and_failure_in_isolated_process(tmp_path):
    import subprocess
    import sys
    from pathlib import Path

    module = Path('/srv/empire_os/empire_os/knowledge_factory_intake.py')
    if not module.is_file():
        import pytest
        pytest.skip('installed owner Knowledge Factory unavailable')
    script = r'''
import importlib.util, json, sys
from pathlib import Path
from empire_os import media_research_bridge as bridge
from empire_os.media_runtime import build_media_os_runtime
spec = importlib.util.spec_from_file_location('empire_os.knowledge_factory_intake', sys.argv[1])
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
root = Path(sys.argv[2])
source = root / bridge.OPPORTUNITY_RESEARCH
source.parent.mkdir(parents=True)
source.write_text(json.dumps({"generated_at":"2026-01-01T00:00:00+00:00", "actions": [{"opportunity_key":"existing", "title":"Existing", "observations":[{"observation_type":"public_search_result", "url":"https://example.test/"}]}]}))
first = bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)
assert first['captured_research_status'] == 'AVAILABLE'
assert first['candidate_count'] == 7
assert first['source_available'] and first['source_observation_count'] == 13
assert first['captured_source_reference_count'] == 12
packs = first['candidates'][1:]
assert [p['hypothesis_id'] for p in packs] == [f'MC-{n:02d}' for n in range(1,7)]
assert all(not p['claims'] and not p['script_ready'] and not p['source_rights_verified'] and not p['public_publish_authorized'] and not p['automatic_script_generation_authorized'] for p in packs)
assert all(p['examples'][0].startswith('Attributed research idea, not independently verified:') and p['sources'][-1]['lineage_ref'].startswith('https://') for p in packs)
assert packs == bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)['candidates'][1:]
output = root / bridge.OUTPUT
output.parent.mkdir(parents=True)
output.write_text(json.dumps(first))
runtime = build_media_os_runtime(root)
def contains(value):
    if isinstance(value, dict):
        return value.get('research_id') == 'captured-research:MC-06' or any(contains(v) for v in value.values())
    if isinstance(value, list): return any(contains(v) for v in value)
    return False
assert contains(runtime)
module.search_captured_research = lambda request: (_ for _ in ()).throw(ValueError('unavailable'))
failed = bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)
assert failed['captured_research_status'] == 'HELD_SEARCH_UNAVAILABLE_PINNED_REPLAY' and failed['candidates'] == first['candidates']
# A matching ID never authenticates arbitrary prior content.
forged = json.loads(json.dumps(first))
forged['candidates'][1]['claims'] = [{'text': 'fabricated'}]
forged['candidates'][1]['script_ready'] = True
forged['candidates'][1]['public_publish_authorized'] = True
output.write_text(json.dumps(forged))
replayed = bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)
assert replayed['candidate_count'] == 6 and replayed['source_observation_count'] == 11
assert replayed['captured_source_reference_count'] == 10
assert all(p['research_id'] != 'captured-research:MC-01' for p in replayed['candidates'])
assert replayed['candidates'][0] == first['candidates'][0]
# Pinned custody failure holds all captured packs, even if prior output was genuine.
output.write_text(json.dumps(first))
import shutil
custody = root / 'tampered_custody'
custody.mkdir()
for name in bridge._CAPTURED_FILES:
    shutil.copyfile(bridge._CAPTURED_ROOT / name, custody / name)
with (custody / next(iter(bridge._CAPTURED_FILES))).open('ab') as stream:
    stream.write(b' ')
bridge._CAPTURED_ROOT = custody
held = bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)
assert held['captured_research_status'] == 'HELD_PINNED_CUSTODY_UNAVAILABLE'
assert held['candidate_count'] == 1 and held['source_observation_count'] == 1
assert held['captured_source_reference_count'] == 0 and held['source_available']
source.unlink()
empty = bridge.refresh_media_research_bridge(root, preview=True, enable_last30days_fetch=False)
assert not empty['source_available'] and empty['source_observation_count'] == 0
'''
    subprocess.run([sys.executable, '-c', script, str(module), str(tmp_path)], check=True)


def test_greg_feed_validation_dedupe_and_replay(monkeypatch, tmp_path):
    from empire_os import media_research_bridge as bridge

    def entry(video="fEq_UxAnMVg", channel=bridge._GREG_CHANNEL, title="Publisher title", published="2026-12-03T16:00:03Z"):
        return f"<entry><yt:videoId>{video}</yt:videoId><yt:channelId>{channel}</yt:channelId><title>{title}</title><published>{published}</published></entry>"
    def feed(entries, channel=bridge._GREG_CHANNEL[2:], prefix="yt:channel:"):
        return (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015"><id>{prefix}{channel}</id><yt:channelId>{channel}</yt:channelId>{entries}</feed>').encode()
    data = feed(entry() + entry() + entry(video="bad") + entry(channel="wrong") + entry(title="") + entry(published="invalid"))
    first = bridge._greg_feed_packs(data, "2026-12-04T00:00:00+00:00")
    assert len(first) == 1
    assert first == bridge._greg_feed_packs(data, "2026-12-04T00:00:00+00:00")
    pack = first[0]
    assert pack["video_id"] == "fEq_UxAnMVg" and pack["claims"] == []
    assert not pack["script_ready"] and not pack["public_publish_authorized"] and not pack["source_rights_verified"]
    assert pack["sources"][0]["lineage_ref"] == "https://www.youtube.com/watch?v=fEq_UxAnMVg"
    import pytest
    for invalid in (b"", b"<!DOCTYPE x><x/>", feed(entry(), "other"), feed(entry(), prefix="yt:video:"),
                    feed(entry(), channel=bridge._GREG_CHANNEL)):
        with pytest.raises(ValueError):
            bridge._greg_feed_packs(invalid, "2026-12-04T00:00:00+00:00")
    assert bridge._greg_feed_packs(feed(""), "2026-12-04T00:00:00+00:00") == []
    monkeypatch.setattr(bridge, "_read_greg_feed", lambda: data)
    payload = bridge.build_media_research_candidates(research_payload())
    original = payload["candidates"][0]
    bridge._merge_greg_feed(payload, enabled=True)
    bridge._merge_greg_feed(payload, enabled=True)
    assert payload["candidate_count"] == 2 and payload["candidates"][0] == original
    assert payload["source_observation_count"] == 3
    assert payload["greg_feed_health"]["status"] == "AVAILABLE"
    monkeypatch.setattr(bridge, "_read_greg_feed", lambda: (_ for _ in ()).throw(OSError("offline")))
    prior = list(payload["candidates"])
    bridge._merge_greg_feed(payload, enabled=True)
    assert payload["greg_feed_health"]["status"] == "UNAVAILABLE" and payload["candidates"] == prior
    bridge._merge_greg_feed(payload, enabled=False)
    assert payload["greg_feed_health"]["status"] == "NOT_FETCHED"


def test_greg_existing_cycle_preserves_other_sources(monkeypatch, tmp_path):
    from empire_os import media_research_bridge as bridge
    channel = bridge._GREG_CHANNEL
    data = (f'<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015">'
            f'<id>yt:channel:{channel[2:]}</id><yt:channelId>{channel[2:]}</yt:channelId><entry><yt:channelId>{channel}</yt:channelId>'
            '<yt:videoId>fEq_UxAnMVg</yt:videoId><title>Voice AI</title>'
            '<published>2026-12-03T16:00:03Z</published></entry></feed>').encode()
    source = tmp_path / bridge.OPPORTUNITY_RESEARCH
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps(research_payload()))
    monkeypatch.setattr(bridge, '_read_greg_feed', lambda: data)
    monkeypatch.setattr(bridge, 'read_and_refresh_last30days', lambda *a, **k: ([{}], {'enabled': False, 'state': 'NOT_CONFIGURED'}))
    def merge(payload, reports):
        payload['candidates'].extend({'research_id': f'media-research:last30days:{n}', 'sources': [{'source_ref': str(n)}]} for n in range(4))
        return payload
    monkeypatch.setattr(bridge, 'merge_last30days_reports', merge)
    captured = bridge._pinned_captured_packs()
    monkeypatch.setattr(bridge, '_pinned_captured_packs', lambda: captured)
    monkeypatch.setattr(bridge, '_verify_captured_search', lambda packs: None)
    result = bridge.refresh_media_research_bridge(tmp_path, enable_last30days_fetch=True)
    assert result['candidate_count'] == 12
    assert sum(p['research_id'].startswith('captured-research:MC-') for p in result['candidates']) == 6
    assert sum(p['research_id'].startswith('media-research:last30days:') for p in result['candidates']) == 4
    assert result['greg_feed_health']['valid_video_count'] == 1
    replay = bridge.refresh_media_research_bridge(tmp_path, enable_last30days_fetch=True)
    assert [p['research_id'] for p in replay['candidates']] == [p['research_id'] for p in result['candidates']]
    monkeypatch.setattr(bridge, '_read_greg_feed', lambda: (_ for _ in ()).throw(AssertionError('preview fetched')))
    preview = bridge.refresh_media_research_bridge(tmp_path, preview=True)
    assert preview['greg_feed_health']['status'] == 'NOT_FETCHED'
