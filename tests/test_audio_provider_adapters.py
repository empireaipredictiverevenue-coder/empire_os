import pytest

from empire_os.audio_provider_adapters import MossTranscribeDiarizeAdapter, MossTranscribeDiarizeClient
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


def test_moss_client_requires_explicit_transmission_consent(tmp_path):
    client = MossTranscribeDiarizeClient("http://127.0.0.1:8000")
    with pytest.raises(PermissionError, match="explicit consent"):
        client.transcribe(
            tmp_path / "audio.wav",
            audio_ref="media:audio:private",
            observed_at="2026-12-27T12:00:00Z",
            consent_to_transmit=False,
        )


def test_moss_client_rejects_unencrypted_remote_endpoint():
    with pytest.raises(ValueError, match="HTTPS"):
        MossTranscribeDiarizeClient("http://inference.example.com")


def test_moss_client_streams_to_openai_compatible_endpoint(tmp_path):
    import json
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers["Content-Length"])
            self.server.received_body = self.rfile.read(size)
            payload = {
                "sentence_info": [
                    {"start": 0.25, "end": 1.25, "spk": "01", "text": "Test audio."}
                ]
            }
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    audio_path = tmp_path / "sample.wav"
    audio_path.write_bytes(b"RIFF-test-audio")
    try:
        client = MossTranscribeDiarizeClient(
            f"http://127.0.0.1:{server.server_port}",
            api_key="test-token",
        )
        segments = client.transcribe(
            audio_path,
            audio_ref="media:audio:mock",
            observed_at="2026-12-27T12:00:00Z",
            consent_to_transmit=True,
            language="en",
        )
        assert len(segments) == 1
        assert segments[0].speaker_label == "S01"
        assert b'name="response_format"\r\n\r\nverbose_json' in server.received_body
        assert b'name="model"\r\n\r\nOpenMOSS-Team/MOSS-Transcribe-Diarize' in server.received_body
        assert b'name="file"; filename="sample.wav"' in server.received_body
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


def test_moss_client_validates_provenance_before_any_transmission(tmp_path):
    client = MossTranscribeDiarizeClient("https://inference.example.com")
    audio_path = tmp_path / "private.wav"
    audio_path.write_bytes(b"private-audio")
    with pytest.raises(ValueError, match="audio_ref is required before transmission"):
        client.transcribe(
            audio_path,
            audio_ref="",
            observed_at="2026-12-27T12:00:00Z",
            consent_to_transmit=True,
        )


def test_moss_adapter_parses_time_aligned_background_acoustic_events():
    adapter = MossTranscribeDiarizeAdapter()
    events = adapter.parse_acoustic_events(
        {"acoustic_events": [
            {"start": 2.1, "end": 3.4, "label": "glass breaking", "category": "environment", "description": "Sharp shattering sound", "score": 0.82},
            {"start": 4.0, "end": 5.2, "event": "traffic", "kind": "background", "score": 0.71},
        ]},
        audio_ref="media:audio:scene-1",
        observed_at="2026-12-27T12:00:00Z",
    )
    assert len(events) == 2
    assert events[0].label == "glass_breaking"
    assert events[0].category == "environment"
    assert events[0].evidence_ref.endswith("#t=2.100-3.400")
    assert events[1].label == "traffic"
    assert events[0].event_id != events[1].event_id


def test_moss_acoustic_event_raw_score_is_not_treated_as_calibrated():
    adapter = MossTranscribeDiarizeAdapter()
    events = adapter.parse_acoustic_events(
        {"events": [{"start": 0.0, "end": 1.0, "label": "siren", "score": 0.99}]},
        audio_ref="media:audio:raw-event-score",
        observed_at="2026-12-27T12:00:00Z",
    )
    observations = adapter.acoustic_events_to_observations(
        events, calibrated_confidence={}, calibration_ref="calibration:not-yet-available",
    )
    assert events[0].provider_score == 0.99
    assert observations == []


def test_moss_acoustic_event_calibration_marks_hazard_as_cue_not_confirmed_event():
    adapter = MossTranscribeDiarizeAdapter()
    events = adapter.parse_acoustic_events(
        {"acoustic_events": [
            {"start": 0.4, "end": 1.7, "label": "glass breaking", "category": "impact"}
        ]},
        audio_ref="media:audio:hazard-cue",
        observed_at="2026-12-27T12:00:00Z",
    )
    observations = adapter.acoustic_events_to_observations(
        events,
        calibrated_confidence={events[0].event_id: 0.87},
        calibration_ref="calibration:audio-hazard-v1",
    )
    assert len(observations) == 1
    assert observations[0].predicate == "hazard_cue"
    assert observations[0].value == "glass_breaking"
    assert observations[0].attributes["event_is_hypothesis_not_confirmed_truth"] is True
    kernel = CognitiveFusionKernel()
    kernel.ingest_many(observations)
    result = kernel.evaluate("2026-12-27T12:00:00Z")
    assert result["execution_authority"] == "none"


def test_moss_adapter_rejects_invalid_acoustic_event_bounds():
    adapter = MossTranscribeDiarizeAdapter()
    with pytest.raises(ValueError, match="invalid time bounds"):
        adapter.parse_acoustic_events(
            {"events": [{"start": 1.0, "end": 1.0, "label": "impact"}]},
            audio_ref="media:audio:bad-event",
            observed_at="2026-12-27T12:00:00Z",
        )


def test_moss_client_analyze_returns_transcript_and_acoustic_events(tmp_path):
    import json
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            size = int(self.headers["Content-Length"])
            self.server.received_body = self.rfile.read(size)
            payload = {
                "sentence_info": [
                    {"start": 0.25, "end": 1.25, "spk": "01", "text": "Are you okay?"}
                ],
                "acoustic_events": [
                    {"start": 1.4, "end": 2.0, "label": "glass breaking", "category": "environment"}
                ],
            }
            encoded = json.dumps(payload).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(encoded)))
            self.end_headers()
            self.wfile.write(encoded)

        def log_message(self, format, *args):
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    audio_path = tmp_path / "scene.wav"
    audio_path.write_bytes(b"RIFF-test-audio")
    try:
        client = MossTranscribeDiarizeClient(f"http://127.0.0.1:{server.server_port}")
        analysis = client.analyze(
            audio_path,
            audio_ref="media:audio:scene",
            observed_at="2026-12-27T12:00:00Z",
            consent_to_transmit=True,
            prompt="Transcribe speakers and annotate audible non-speech acoustic events.",
        )
        assert len(analysis.transcript_segments) == 1
        assert len(analysis.acoustic_events) == 1
        assert analysis.acoustic_events[0].label == "glass_breaking"
        assert b'name="prompt"\r\n\r\nTranscribe speakers and annotate audible non-speech acoustic events.' in server.received_body
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
