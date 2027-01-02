import pytest

from empire_os.sensevoice_provider_adapters import SenseVoiceOutputAdapter


def test_sensevoice_parses_emotion_event_language_tags_without_speaker_claims():
    adapter = SenseVoiceOutputAdapter()
    result = adapter.parse(
        {"text": "<|en|><|NEUTRAL|><|Speech|><|withitn|>Hello there."},
        audio_ref="media:audio:sensevoice-1",
        observed_at="2026-12-27T12:00:00Z",
    )
    assert result.transcript_text == "Hello there."
    assert [(tag.kind, tag.label) for tag in result.tags] == [
        ("language", "en"), ("affect", "neutral"), ("event", "speech")
    ]
    assert all("speaker" not in tag.evidence_ref for tag in result.tags)


def test_sensevoice_sentence_info_preserves_millisecond_time_bounds():
    adapter = SenseVoiceOutputAdapter()
    result = adapter.parse(
        {"sentence_info": [
            {"start": 450, "end": 1750, "text": "<|FEARFUL|><|Cry|>Please help."}
        ]},
        audio_ref="media:audio:distress",
        observed_at="2026-12-27T12:00:00Z",
    )
    assert result.transcript_text == "Please help."
    assert [(tag.kind, tag.label) for tag in result.tags] == [
        ("affect", "fearful"), ("event", "cry")
    ]
    assert result.tags[0].start_seconds == 0.45
    assert result.tags[0].end_seconds == 1.75
    assert result.tags[0].evidence_ref.endswith("#t=0.450-1.750")


def test_sensevoice_does_not_promote_uncalibrated_categorical_tags():
    adapter = SenseVoiceOutputAdapter()
    result = adapter.parse(
        {"text": "<|ANGRY|><|Speech|>Stop."},
        audio_ref="media:audio:uncalibrated",
        observed_at="2026-12-27T12:00:00Z",
    )
    assert adapter.to_observations(
        result, calibrated_confidence={}, calibration_ref="calibration:pending"
    ) == []


def test_sensevoice_affect_tag_becomes_probabilistic_vocal_cue_only_after_calibration():
    adapter = SenseVoiceOutputAdapter()
    result = adapter.parse(
        {"text": "<|FEARFUL|><|Speech|>I need help."},
        audio_ref="media:audio:affect",
        observed_at="2026-12-27T12:00:00Z",
    )
    affect = next(tag for tag in result.tags if tag.kind == "affect")
    observations = adapter.to_observations(
        result,
        calibrated_confidence={affect.tag_id: 0.83},
        calibration_ref="calibration:ser-v1",
    )
    assert len(observations) == 1
    assert observations[0].predicate == "vocal_affect_cue"
    assert observations[0].value == "fearful"
    assert observations[0].attributes["vocal_affect_is_probabilistic_not_internal_fact"] is True
    assert observations[0].attributes["not_a_clinical_diagnosis"] is True
    assert observations[0].attributes["must_not_infer_intent_credibility_or_consent"] is True


def test_sensevoice_cry_tag_is_not_automatically_a_hazard():
    adapter = SenseVoiceOutputAdapter()
    result = adapter.parse(
        {"text": "<|Cry|>"},
        audio_ref="media:audio:cry",
        observed_at="2026-12-27T12:00:00Z",
    )
    event = next(tag for tag in result.tags if tag.kind == "event")
    observations = adapter.to_observations(
        result,
        calibrated_confidence={event.tag_id: 0.9},
        calibration_ref="calibration:aed-v1",
    )
    assert len(observations) == 1
    assert observations[0].predicate == "acoustic_event"
    assert observations[0].value == "cry"
    assert observations[0].attributes["event_is_hypothesis_not_confirmed_truth"] is True


def test_sensevoice_rejects_invalid_timestamps_and_naive_capture_time():
    adapter = SenseVoiceOutputAdapter()
    with pytest.raises(ValueError, match="invalid event time bounds"):
        adapter.parse(
            {"sentence_info": [{"start": 2000, "end": 1000, "text": "<|HAPPY|>Hi"}]},
            audio_ref="media:audio:bad-time",
            observed_at="2026-12-27T12:00:00Z",
        )
    with pytest.raises(ValueError, match="timezone"):
        adapter.parse(
            {"text": "<|HAPPY|>Hi"},
            audio_ref="media:audio:naive",
            observed_at="2026-12-27T12:00:00",
        )
