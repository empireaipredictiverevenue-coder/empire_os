import pytest

from empire_os.audio_provider_adapters import MossTranscribeDiarizeAdapter
from empire_os.cognitive_fusion import CognitiveFusionKernel


def test_moss_adapter_normalises_anonymous_speaker_segments():
    adapter = MossTranscribeDiarizeAdapter()
    segments = adapter.parse(
        {"sentence_info": [
            {"start": 0.4, "end": 1.7, "spk": "01", "text": "Hello there."},
            {"start": 2.0, "end": 3.2, "spk": "02", "text": "Good morning."},
        ]},
        audio_ref="media:audio:meeting-1", observed_at="2026-12-27T12:00:00Z",
    )
    assert len(segments) == 2
    assert segments[0].speaker_label == "S01"
    assert segments[1].speaker_label == "S02"
    assert segments[0].evidence_ref.endswith("#t=0.400-1.700")
    assert segments[0].segment_id != segments[1].segment_id


def test_moss_adapter_accepts_verbose_json_segments():
    adapter = MossTranscribeDiarizeAdapter()
    segments = adapter.parse(
        {"segments": [{"start": 1, "end": 2, "speaker_id": "S03", "text": "Test."}]},
        audio_ref="media:audio:test", observed_at="2026-12-27T12:00:00Z",
    )
    assert segments[0].speaker_label == "S03"


def test_moss_adapter_does_not_treat_raw_provider_score_as_calibrated():
    adapter = MossTranscribeDiarizeAdapter()
    segments = adapter.parse(
        {"sentence_info": [{"start": 0, "end": 1, "spk": "01", "text": "Hi", "score": 0.99}]},
        audio_ref="media:audio:raw-score", observed_at="2026-12-27T12:00:00Z",
    )
    observations = adapter.to_observations(
        segments, calibrated_confidence={}, calibration_ref="calibration:none",
    )
    assert segments[0].provider_score == 0.99
    assert observations == []


def test_moss_adapter_promotes_only_explicitly_calibrated_segments():
    adapter = MossTranscribeDiarizeAdapter()
    segments = adapter.parse(
        {"sentence_info": [{"start": 0, "end": 1, "spk": "01", "text": "Hi"}]},
        audio_ref="media:audio:calibrated", observed_at="2026-12-27T12:00:00Z",
    )
    observations = adapter.to_observations(
        segments,
        calibrated_confidence={segments[0].segment_id: 0.91},
        calibration_ref="calibration:bench-v1",
    )
    assert len(observations) == 2
    assert {item.predicate for item in observations} == {"transcript_segment", "speaker_turn"}
    assert all(item.confidence == 0.91 for item in observations)
    assert all(item.attributes["speaker_label_is_anonymous"] for item in observations)


def test_moss_adapter_observations_flow_into_cognitive_fusion():
    adapter = MossTranscribeDiarizeAdapter()
    segments = adapter.parse(
        {"sentence_info": [{"start": 0, "end": 1, "spk": "01", "text": "Please help."}]},
        audio_ref="media:audio:distress-test", observed_at="2026-12-27T12:00:00Z",
    )
    observations = adapter.to_observations(
        segments,
        calibrated_confidence={segments[0].segment_id: 0.88},
        calibration_ref="calibration:distress-v1",
    )
    kernel = CognitiveFusionKernel()
    kernel.ingest_many(observations)
    result = kernel.evaluate("2026-12-27T12:00:00Z")
    assert len(result["beliefs"]) == 2
    assert result["execution_authority"] == "none"


def test_moss_adapter_rejects_invalid_or_unordered_segments():
    adapter = MossTranscribeDiarizeAdapter()
    with pytest.raises(ValueError, match="ordered"):
        adapter.parse(
            {"sentence_info": [
                {"start": 2, "end": 3, "text": "Later"},
                {"start": 1, "end": 2, "text": "Earlier"},
            ]},
            audio_ref="media:audio:bad-order", observed_at="2026-12-27T12:00:00Z",
        )


def test_moss_adapter_requires_audio_reference():
    adapter = MossTranscribeDiarizeAdapter()
    with pytest.raises(ValueError, match="audio_ref"):
        adapter.parse({"sentence_info": []}, audio_ref="", observed_at="2026-12-27T12:00:00Z")



def test_moss_adapter_requires_timezone_aware_capture_time():
    adapter = MossTranscribeDiarizeAdapter()
    with pytest.raises(ValueError, match="timezone"):
        adapter.parse(
            {"sentence_info": []},
            audio_ref="media:audio:naive-time",
            observed_at="2026-12-27T12:00:00",
        )
