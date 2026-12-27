"""Calibrated SenseVoice affect/event tag adapter for ATHENA.

This adapter normalises provider output only. It does not load SenseVoice
weights, infer emotion itself, identify speakers, or grant execution authority.
Raw categorical tags are hypotheses and require independent calibration before
they enter the cognitive fusion kernel.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import re
from math import isfinite
from typing import Any, Mapping, Sequence

from .cognitive_fusion import PerceptionObservation


DEFAULT_MODEL_ID = "iic/SenseVoiceSmall"
TAG_PATTERN = re.compile(r"<\\|([A-Za-z0-9_]+)\\|>")
EMOTION_TAGS = frozenset({
    "happy", "sad", "angry", "neutral", "fearful", "disgusted", "surprised",
})
EVENT_TAGS = frozenset({
    "bgm", "speech", "applause", "laughter", "cry", "sneeze", "breath", "cough",
})
LANGUAGE_TAGS = frozenset({"zh", "en", "yue", "ja", "ko"})


@dataclass(frozen=True)
class SenseVoiceTag:
    tag_id: str
    kind: str
    label: str
    start_seconds: float | None
    end_seconds: float | None
    evidence_ref: str
    observed_at: str


@dataclass(frozen=True)
class SenseVoiceAnalysis:
    model_id: str
    audio_ref: str
    observed_at: str
    transcript_text: str
    tags: tuple[SenseVoiceTag, ...]


class SenseVoiceOutputAdapter:
    """Parse raw SenseVoice tags while preserving audio provenance."""

    def __init__(self, model_id: str = DEFAULT_MODEL_ID) -> None:
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("model_id is required")
        self.model_id = model_id.strip()

    @staticmethod
    def _capture_time(value: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("observed_at is required")
        try:
            parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError("observed_at must be ISO-8601") from None
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("observed_at must include a timezone")

    @staticmethod
    def _bounds(row: Mapping[str, Any]) -> tuple[float | None, float | None]:
        start = row.get("start_ms", row.get("start"))
        end = row.get("end_ms", row.get("end"))
        if start is None and end is None:
            return None, None
        if start is None or end is None:
            raise ValueError("both event start and end are required")
        try:
            start_ms, end_ms = float(start), float(end)
        except (TypeError, ValueError):
            raise ValueError("event bounds must be numeric milliseconds") from None
        if not isfinite(start_ms) or not isfinite(end_ms) or start_ms < 0 or end_ms <= start_ms:
            raise ValueError("invalid event time bounds")
        return start_ms / 1000.0, end_ms / 1000.0

    def parse(
        self,
        payload: Mapping[str, Any],
        *,
        audio_ref: str,
        observed_at: str,
    ) -> SenseVoiceAnalysis:
        if not isinstance(audio_ref, str) or not audio_ref.strip():
            raise ValueError("audio_ref is required")
        self._capture_time(observed_at)
        if not isinstance(payload, Mapping):
            raise ValueError("provider payload must be a mapping")

        rows = payload.get("sentence_info")
        if rows is None:
            rows = [payload]
        if not isinstance(rows, Sequence) or isinstance(rows, (str, bytes)):
            raise ValueError("sentence_info must be a sequence")
        if not rows:
            rows = [payload]

        tags: list[SenseVoiceTag] = []
        transcript_parts: list[str] = []
        index = 0
        for row_number, row in enumerate(rows):
            if not isinstance(row, Mapping):
                raise ValueError(f"sentence_info row {row_number} must be an object")
            raw_text = row.get("text", "")
            if not isinstance(raw_text, str):
                raise ValueError(f"sentence_info row {row_number} text must be a string")
            start, end = self._bounds(row)
            evidence_ref = (
                f"{audio_ref}#t={start:.3f}-{end:.3f}"
                if start is not None and end is not None else audio_ref
            )
            raw_tags = [match.group(1).lower() for match in TAG_PATTERN.finditer(raw_text)]
            transcript = TAG_PATTERN.sub("", raw_text).strip()
            if transcript:
                transcript_parts.append(transcript)

            for label in raw_tags:
                if label in EMOTION_TAGS:
                    kind = "affect"
                elif label in EVENT_TAGS:
                    kind = "event"
                elif label in LANGUAGE_TAGS:
                    kind = "language"
                else:
                    continue
                identity = "|".join((
                    self.model_id, audio_ref, str(row_number), str(index),
                    kind, label, str(start), str(end),
                ))
                tag_id = sha256(identity.encode("utf-8")).hexdigest()
                tags.append(SenseVoiceTag(
                    tag_id=tag_id,
                    kind=kind,
                    label=label,
                    start_seconds=start,
                    end_seconds=end,
                    evidence_ref=evidence_ref,
                    observed_at=observed_at,
                ))
                index += 1

        return SenseVoiceAnalysis(
            model_id=self.model_id,
            audio_ref=audio_ref,
            observed_at=observed_at,
            transcript_text=" ".join(transcript_parts).strip(),
            tags=tuple(tags),
        )

    def to_observations(
        self,
        analysis: SenseVoiceAnalysis,
        *,
        calibrated_confidence: Mapping[str, float],
        calibration_ref: str,
    ) -> list[PerceptionObservation]:
        """Emit no perception evidence unless each tag has calibrated confidence."""
        if not isinstance(calibration_ref, str) or not calibration_ref.strip():
            raise ValueError("calibration_ref is required")
        observations: list[PerceptionObservation] = []
        predicates = {
            "affect": "vocal_affect_cue",
            "event": "acoustic_event",
            "language": "spoken_language",
        }
        for tag in analysis.tags:
            confidence = calibrated_confidence.get(tag.tag_id)
            if confidence is None:
                continue
            try:
                confidence = float(confidence)
            except (TypeError, ValueError):
                raise ValueError("calibrated_confidence must be numeric") from None
            if not isfinite(confidence) or not 0 <= confidence <= 1:
                raise ValueError("calibrated_confidence must be between 0 and 1")
            observations.append(PerceptionObservation(
                observation_id=f"{tag.tag_id}:{tag.kind}",
                modality="audio",
                subject_ref=f"audio-segment:{tag.tag_id}",
                predicate=predicates[tag.kind],
                value=tag.label,
                confidence=confidence,
                observed_at=tag.observed_at,
                source_id=analysis.model_id,
                evidence_ref=tag.evidence_ref,
                attributes={
                    "start_seconds": tag.start_seconds,
                    "end_seconds": tag.end_seconds,
                    "model_id": analysis.model_id,
                    "calibration_ref": calibration_ref,
                    "categorical_model_tag": True,
                    "vocal_affect_is_probabilistic_not_internal_fact": tag.kind == "affect",
                    "not_a_clinical_diagnosis": tag.kind == "affect",
                    "must_not_infer_intent_credibility_or_consent": tag.kind == "affect",
                    "event_is_hypothesis_not_confirmed_truth": tag.kind == "event",
                    "speaker_identity_not_provided_by_this_model": True,
                },
            ))
        return observations
