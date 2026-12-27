"""Normalisation adapter for MOSS-Transcribe-Diarize / FunASR outputs.

The adapter does not load model weights or contact an inference service. It
normalises the documented speaker-attributed segment payload and only promotes
segments into the cognitive fusion kernel when an explicit calibration mapping
is supplied. Raw model scores are never silently treated as probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from http.client import HTTPConnection, HTTPSConnection
import json
import mimetypes
from math import isfinite
from pathlib import Path
from secrets import token_hex
from typing import Any, Mapping, Sequence
from urllib.parse import urlsplit
import ssl

from .cognitive_fusion import PerceptionObservation


DEFAULT_MODEL_ID = "OpenMOSS-Team/MOSS-Transcribe-Diarize"


@dataclass(frozen=True)
class AudioTranscriptSegment:
    segment_id: str
    start_seconds: float
    end_seconds: float
    text: str
    speaker_label: str | None
    evidence_ref: str
    observed_at: str
    provider_score: float | None = None


class MossTranscribeDiarizeAdapter:
    """Parse anonymous speaker turns and preserve source/time provenance."""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID) -> None:
        if not model_id.strip():
            raise ValueError("model_id is required")
        self.model_id = model_id

    @staticmethod
    def _number(value: Any, field_name: str) -> float:
        try:
            result = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{field_name} must be numeric") from None
        if not isfinite(result):
            raise ValueError(f"{field_name} must be finite")
        return result

    def parse(
        self,
        payload: Mapping[str, Any],
        *,
        audio_ref: str,
        observed_at: str,
    ) -> list[AudioTranscriptSegment]:
        if not audio_ref.strip():
            raise ValueError("audio_ref is required")
        if not observed_at.strip():
            raise ValueError("observed_at is required")
        from datetime import datetime
        try:
            parsed_time = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("observed_at must be ISO-8601") from None
        if parsed_time.tzinfo is None or parsed_time.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")
        if not isinstance(payload, Mapping):
            raise ValueError("provider payload must be a mapping")
        raw_segments = payload.get("sentence_info")
        if raw_segments is None:
            raw_segments = payload.get("segments")
        if not isinstance(raw_segments, Sequence) or isinstance(raw_segments, (str, bytes)):
            raise ValueError("provider payload must contain sentence_info or segments")

        parsed: list[AudioTranscriptSegment] = []
        previous_start = -1.0
        for index, raw in enumerate(raw_segments):
            if not isinstance(raw, Mapping):
                raise ValueError(f"segment {index} must be an object")
            start = self._number(raw.get("start"), "start")
            end = self._number(raw.get("end"), "end")
            if start < 0 or end <= start:
                raise ValueError(f"segment {index} has invalid time bounds")
            if start < previous_start:
                raise ValueError("segments must be ordered by start time")
            previous_start = start
            text = str(raw.get("text") or "").strip()
            if not text:
                raise ValueError(f"segment {index} text is required")
            speaker = raw.get("spk", raw.get("speaker", raw.get("speaker_id")))
            speaker_label = str(speaker).strip() if speaker is not None else None
            if speaker_label and not speaker_label.startswith("S"):
                speaker_label = f"S{speaker_label}"
            provider_score = raw.get("confidence", raw.get("score"))
            if provider_score is not None:
                provider_score = self._number(provider_score, "provider_score")
                if not 0 <= provider_score <= 1:
                    raise ValueError("provider_score must be between 0 and 1")

            evidence_ref = f"{audio_ref}#t={start:.3f}-{end:.3f}"
            identity = "|".join((
                self.model_id, audio_ref, str(index), f"{start:.6f}",
                f"{end:.6f}", speaker_label or "", text,
            ))
            segment_id = sha256(identity.encode("utf-8")).hexdigest()
            parsed.append(AudioTranscriptSegment(
                segment_id=segment_id,
                start_seconds=start,
                end_seconds=end,
                text=text,
                speaker_label=speaker_label,
                evidence_ref=evidence_ref,
                observed_at=observed_at,
                provider_score=provider_score,
            ))
        return parsed

    def to_observations(
        self,
        segments: Sequence[AudioTranscriptSegment],
        *,
        calibrated_confidence: Mapping[str, float],
        calibration_ref: str,
    ) -> list[PerceptionObservation]:
        """Promote only explicitly calibrated segment scores into fusion evidence."""
        if not calibration_ref.strip():
            raise ValueError("calibration_ref is required")
        observations: list[PerceptionObservation] = []
        for segment in segments:
            confidence = calibrated_confidence.get(segment.segment_id)
            if confidence is None:
                continue
            confidence = self._number(confidence, "calibrated_confidence")
            if not 0 <= confidence <= 1:
                raise ValueError("calibrated_confidence must be between 0 and 1")
            common = {
                "modality": "audio",
                "subject_ref": f"audio-segment:{segment.segment_id}",
                "confidence": confidence,
                "observed_at": segment.observed_at,
                "source_id": self.model_id,
                "evidence_ref": segment.evidence_ref,
                "attributes": {
                    "start_seconds": segment.start_seconds,
                    "end_seconds": segment.end_seconds,
                    "model_id": self.model_id,
                    "calibration_ref": calibration_ref,
                    "speaker_label_is_anonymous": True,
                },
            }
            observations.append(PerceptionObservation(
                observation_id=f"{segment.segment_id}:transcript",
                predicate="transcript_segment",
                value=segment.text,
                **common,
            ))
            if segment.speaker_label:
                observations.append(PerceptionObservation(
                    observation_id=f"{segment.segment_id}:speaker",
                    predicate="speaker_turn",
                    value=segment.speaker_label,
                    **common,
                ))
        return observations


class MossTranscribeDiarizeClient:
    """Streaming multipart client for a governed MOSS vLLM/SGLang endpoint.

    Remote endpoints must use HTTPS. Plain HTTP is restricted to loopback.
    Audio transmission requires an explicit per-call consent flag. The file is
    streamed in bounded chunks rather than read fully into memory.
    """

    def __init__(
        self,
        base_url: str,
        *,
        model_id: str = DEFAULT_MODEL_ID,
        api_key: str | None = None,
        timeout_seconds: float = 300.0,
        max_upload_bytes: int = 256 * 1024 * 1024,
        max_response_bytes: int = 8 * 1024 * 1024,
    ) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url must be an HTTP(S) URL")
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("base_url cannot contain credentials, query or fragment")
        if parsed.scheme == "http" and parsed.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("remote inference endpoints must use HTTPS")
        if timeout_seconds <= 0 or max_upload_bytes <= 0 or max_response_bytes <= 0:
            raise ValueError("timeouts and size limits must be positive")
        self.base_url = base_url.rstrip("/")
        self.model_id = model_id
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds
        self.max_upload_bytes = max_upload_bytes
        self.max_response_bytes = max_response_bytes
        self.adapter = MossTranscribeDiarizeAdapter(model_id=model_id)

    def transcribe(
        self,
        audio_path: str | Path,
        *,
        audio_ref: str,
        observed_at: str,
        consent_to_transmit: bool,
        language: str | None = None,
        max_new_tokens: int = 8192,
    ) -> list[AudioTranscriptSegment]:
        if consent_to_transmit is not True:
            raise PermissionError("explicit consent_to_transmit=true is required")
        if not audio_ref.strip():
            raise ValueError("audio_ref is required before transmission")
        if not observed_at.strip():
            raise ValueError("observed_at is required before transmission")
        from datetime import datetime
        try:
            capture_time = datetime.fromisoformat(observed_at.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("observed_at must be ISO-8601") from None
        if capture_time.tzinfo is None or capture_time.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")
        path = Path(audio_path)
        if not path.is_file():
            raise ValueError("audio_path must reference an existing file")
        file_size = path.stat().st_size
        if file_size <= 0 or file_size > self.max_upload_bytes:
            raise ValueError("audio file is empty or exceeds max_upload_bytes")
        if max_new_tokens < 1:
            raise ValueError("max_new_tokens must be positive")
        parsed = urlsplit(self.base_url)
        host = parsed.hostname or ""
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        prefix_path = parsed.path.rstrip("/")
        endpoint_path = f"{prefix_path}/v1/audio/transcriptions"
        boundary = f"----ATHENA{token_hex(16)}"
        filename = path.name.replace('"', "").replace("\\", "_")
        mime_type = mimetypes.guess_type(filename)[0] or "application/octet-stream"

        fields = {
            "model": self.model_id,
            "response_format": "verbose_json",
            "temperature": "0",
            "max_new_tokens": str(max_new_tokens),
        }
        if language:
            fields["language"] = language
        chunks = []
        for name, value in fields.items():
            chunks.append(
                f"--{boundary}\r\n"
                f'Content-Disposition: form-data; name="{name}"\r\n\r\n'
                f"{value}\r\n".encode("utf-8")
            )
        file_header = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {mime_type}\r\n\r\n"
        ).encode("utf-8")
        closing = f"\r\n--{boundary}--\r\n".encode("utf-8")
        content_length = sum(map(len, chunks)) + len(file_header) + file_size + len(closing)

        if parsed.scheme == "https":
            connection = HTTPSConnection(
                host, port, timeout=self.timeout_seconds,
                context=ssl.create_default_context(),
            )
        else:
            connection = HTTPConnection(host, port, timeout=self.timeout_seconds)

        try:
            connection.putrequest("POST", endpoint_path)
            connection.putheader("Content-Type", f"multipart/form-data; boundary={boundary}")
            connection.putheader("Content-Length", str(content_length))
            connection.putheader("Accept", "application/json")
            if self.api_key:
                connection.putheader("Authorization", f"Bearer {self.api_key}")
            connection.endheaders()
            for chunk in chunks:
                connection.send(chunk)
            connection.send(file_header)
            with path.open("rb") as audio_file:
                while True:
                    block = audio_file.read(1024 * 1024)
                    if not block:
                        break
                    connection.send(block)
            connection.send(closing)
            response = connection.getresponse()
            payload_bytes = response.read(self.max_response_bytes + 1)
            if len(payload_bytes) > self.max_response_bytes:
                raise ValueError("inference response exceeds max_response_bytes")
            if response.status < 200 or response.status >= 300:
                detail = payload_bytes.decode("utf-8", errors="replace")[:1000]
                raise RuntimeError(f"inference endpoint returned HTTP {response.status}: {detail}")
            try:
                payload = json.loads(payload_bytes.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise ValueError("inference endpoint did not return valid JSON") from None
            if not isinstance(payload, Mapping):
                raise ValueError("inference endpoint JSON must be an object")
            return self.adapter.parse(
                payload,
                audio_ref=audio_ref,
                observed_at=observed_at,
            )
        finally:
            connection.close()
