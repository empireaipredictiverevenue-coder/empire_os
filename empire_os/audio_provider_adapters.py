"""Normalisation adapter for MOSS-Transcribe-Diarize / FunASR outputs.

The adapter does not load model weights or contact an inference service. It
normalises the documented speaker-attributed segment payload and only promotes
segments into the cognitive fusion kernel when an explicit calibration mapping
is supplied. Raw model scores are never silently treated as probabilities.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from math import isfinite
from typing import Any, Mapping, Sequence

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
