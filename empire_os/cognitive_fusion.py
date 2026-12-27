"""Evidence-grounded multimodal cognitive fusion kernel for ATHENA.

This module fuses *outputs from independently governed perception providers*.
It does not perform speech recognition, vision inference, identity recognition,
emotion classification, hazard detection, persistence, or external actions.

The kernel is deliberately epistemic: it preserves provenance, discounts stale
or low-quality evidence, limits correlated double counting, exposes conflicts,
and requests additional observations when evidence is insufficient.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from math import exp, isfinite, log
from typing import Any, Mapping, Sequence


SUPPORTED_MODALITIES = frozenset({
    "audio", "video", "image", "screen", "text", "telemetry", "environment"
})
SENSITIVE_UNSUPPORTED_PREDICATES = frozenset({
    "emotion", "intent", "deception", "dangerousness", "fitness_for_work",
    "consent", "credibility", "mental_state",
})
RISK_PREDICATES = frozenset({
    "hazard_cue", "distress_cue", "threat_cue", "alarm_cue",
    "collision_cue", "fire_cue", "medical_distress_cue",
})


def _aware_datetime(value: str | datetime) -> datetime:
    parsed = value if isinstance(value, datetime) else datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError("observed_at must include a timezone")
    return parsed.astimezone(timezone.utc)


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _logit(probability: float) -> float:
    p = _clamp(probability, 1e-6, 1 - 1e-6)
    return log(p / (1 - p))


def _sigmoid(value: float) -> float:
    if value >= 0:
        z = exp(-min(value, 700))
        return 1 / (1 + z)
    z = exp(max(value, -700))
    return z / (1 + z)


@dataclass(frozen=True)
class PerceptionObservation:
    """A bounded, provenance-bearing hypothesis emitted by a perception provider."""

    observation_id: str
    modality: str
    subject_ref: str
    predicate: str
    value: str
    confidence: float
    observed_at: str
    source_id: str
    evidence_ref: str
    correlation_group: str | None = None
    quality: float = 1.0
    speaker_ref: str | None = None
    identity_consent: bool = False
    consent_evidence_ref: str | None = None
    attributes: Mapping[str, Any] = field(default_factory=dict)

    def validate(self) -> None:
        required = (
            self.observation_id, self.modality, self.subject_ref, self.predicate,
            self.value, self.source_id, self.evidence_ref,
        )
        if any(not str(item).strip() for item in required):
            raise ValueError("observation identifiers, claim and evidence_ref are required")
        if self.modality not in SUPPORTED_MODALITIES:
            raise ValueError("unsupported modality")
        if not isfinite(self.confidence) or not 0 <= self.confidence <= 1:
            raise ValueError("confidence must be finite and between 0 and 1")
        if not isfinite(self.quality) or not 0 <= self.quality <= 1:
            raise ValueError("quality must be finite and between 0 and 1")
        _aware_datetime(self.observed_at)
        if self.predicate in SENSITIVE_UNSUPPORTED_PREDICATES:
            raise ValueError("internal-state or sensitive judgement is not an admissible perception claim")
        if self.predicate == "speaker_identity" and not self.identity_consent:
            raise ValueError("speaker identity requires explicit enrolment consent")
        if self.predicate == "speaker_identity" and not self.speaker_ref:
            raise ValueError("consented speaker identity requires a speaker_ref")
        if self.predicate == "speaker_identity" and not self.consent_evidence_ref:
            raise ValueError("consented speaker identity requires consent_evidence_ref")


@dataclass(frozen=True)
class FusionConfig:
    max_observation_age_seconds: float = 120.0
    future_clock_skew_seconds: float = 5.0
    half_life_seconds: float = 45.0
    minimum_effective_confidence: float = 0.05
    conflict_probability_floor: float = 0.35
    possible_risk_threshold: float = 0.55
    corroborated_risk_threshold: float = 0.80
    minimum_independent_risk_sources: int = 2

    def validate(self) -> None:
        if self.max_observation_age_seconds <= 0 or self.half_life_seconds <= 0:
            raise ValueError("age and half-life values must be positive")
        if self.minimum_independent_risk_sources < 1:
            raise ValueError("minimum_independent_risk_sources must be at least one")
        for value in (
            self.minimum_effective_confidence, self.conflict_probability_floor,
            self.possible_risk_threshold, self.corroborated_risk_threshold,
        ):
            if not 0 <= value <= 1:
                raise ValueError("probability thresholds must be between 0 and 1")


class CognitiveFusionKernel:
    """Deterministic evidence fusion; no model inference or action execution."""

    def __init__(
        self,
        config: FusionConfig | None = None,
        source_reliability: Mapping[str, float] | None = None,
    ) -> None:
        self.config = config or FusionConfig()
        self.config.validate()
        self.source_reliability = dict(source_reliability or {})
        for source, reliability in self.source_reliability.items():
            if not source or not isfinite(reliability) or not 0 <= reliability <= 1:
                raise ValueError("source reliability values must be finite probabilities")
        self._observations: dict[str, PerceptionObservation] = {}

    def ingest(self, observation: PerceptionObservation) -> None:
        observation.validate()
        existing = self._observations.get(observation.observation_id)
        if existing is not None:
            if existing != observation:
                raise ValueError("observation_id collision with different content")
            return
        self._observations[observation.observation_id] = observation

    def ingest_many(self, observations: Sequence[PerceptionObservation]) -> None:
        # Validate the complete batch before mutating state.
        batch_seen: dict[str, PerceptionObservation] = {}
        for observation in observations:
            observation.validate()
            prior = batch_seen.get(observation.observation_id)
            if prior is not None and prior != observation:
                raise ValueError("observation_id collision within batch")
            batch_seen[observation.observation_id] = observation
            existing = self._observations.get(observation.observation_id)
            if existing is not None and existing != observation:
                raise ValueError("observation_id collision with different content")
        for observation in observations:
            self.ingest(observation)

    def _effective_weight(self, observation: PerceptionObservation, now: datetime) -> float:
        age = (now - _aware_datetime(observation.observed_at)).total_seconds()
        if age < -self.config.future_clock_skew_seconds:
            return 0.0
        if age > self.config.max_observation_age_seconds:
            return 0.0
        age = max(0.0, age)
        decay = 0.5 ** (age / self.config.half_life_seconds)
        reliability = self.source_reliability.get(observation.source_id, 1.0)
        return observation.quality * reliability * decay

    def _claim_probability(
        self,
        observations: Sequence[PerceptionObservation],
        now: datetime,
    ) -> tuple[float, list[PerceptionObservation]]:
        # Keep only the strongest observation per correlation group. Distinct
        # model heads over the same underlying clip must not count as independent.
        independent: dict[str, tuple[float, PerceptionObservation]] = {}
        for observation in observations:
            weight = self._effective_weight(observation, now)
            if weight <= 0 or observation.confidence < self.config.minimum_effective_confidence:
                continue
            group = observation.correlation_group or f"observation:{observation.observation_id}"
            score = _logit(observation.confidence) * weight
            current = independent.get(group)
            if current is None or score > current[0]:
                independent[group] = (score, observation)
        if not independent:
            return 0.5, []
        # Equal prior odds; evidence contributions are additive only across
        # declared independent groups. This is a transparent evidence score,
        # not a calibrated posterior unless providers are calibrated.
        combined_log_odds = sum(score for score, _ in independent.values())
        return _sigmoid(combined_log_odds), [item[1] for item in independent.values()]

    def evaluate(self, now: str | datetime | None = None) -> dict[str, Any]:
        evaluated_at = _aware_datetime(now or datetime.now(timezone.utc))
        claims: dict[tuple[str, str, str], list[PerceptionObservation]] = {}
        for observation in self._observations.values():
            claims.setdefault(
                (observation.subject_ref, observation.predicate, observation.value), []
            ).append(observation)

        beliefs: list[dict[str, Any]] = []
        by_slot: dict[tuple[str, str], list[dict[str, Any]]] = {}
        for (subject, predicate, value), items in claims.items():
            probability, supporting = self._claim_probability(items, evaluated_at)
            if not supporting:
                continue
            temporal_spans = []
            for item in supporting:
                start = item.attributes.get("start_seconds")
                end = item.attributes.get("end_seconds")
                if (
                    isinstance(start, (int, float))
                    and not isinstance(start, bool)
                    and isinstance(end, (int, float))
                    and not isinstance(end, bool)
                    and isfinite(float(start))
                    and isfinite(float(end))
                    and 0 <= float(start) < float(end)
                ):
                    temporal_spans.append({
                        "start_seconds": float(start),
                        "end_seconds": float(end),
                        "evidence_ref": item.evidence_ref,
                    })
            temporal_spans = sorted(
                temporal_spans,
                key=lambda span: (
                    span["start_seconds"], span["end_seconds"], span["evidence_ref"]
                ),
            )
            belief = {
                "subject_ref": subject,
                "predicate": predicate,
                "value": value,
                "support_score": round(probability, 6),
                "support_count": len(supporting),
                "independent_source_count": len({item.source_id for item in supporting}),
                "observation_ids": sorted(item.observation_id for item in supporting),
                "evidence_refs": sorted({item.evidence_ref for item in supporting}),
                "modalities": sorted({item.modality for item in supporting}),
                "observed_at": sorted({item.observed_at for item in supporting}),
                "temporal_spans": temporal_spans,
                "epistemic_status": "SUPPORTED_HYPOTHESIS",
            }
            beliefs.append(belief)
            by_slot.setdefault((subject, predicate), []).append(belief)

        conflicts: list[dict[str, Any]] = []
        for (subject, predicate), alternatives in by_slot.items():
            ranked = sorted(alternatives, key=lambda item: item["support_score"], reverse=True)
            if len(ranked) > 1 and all(
                item["support_score"] >= self.config.conflict_probability_floor
                for item in ranked[:2]
            ):
                conflicts.append({
                    "subject_ref": subject,
                    "predicate": predicate,
                    "alternatives": ranked,
                    "status": "UNRESOLVED_CONFLICT",
                    "resolution": "retain alternatives; request independent evidence",
                })

        risk_assessments: list[dict[str, Any]] = []
        for belief in beliefs:
            if belief["predicate"] not in RISK_PREDICATES:
                continue
            corroborated = (
                belief["support_score"] >= self.config.corroborated_risk_threshold
                and belief["independent_source_count"] >= self.config.minimum_independent_risk_sources
            )
            possible = belief["support_score"] >= self.config.possible_risk_threshold
            if possible:
                risk_assessments.append({
                    "subject_ref": belief["subject_ref"],
                    "risk_cue": belief["predicate"],
                    "cue_value": belief["value"],
                    "confidence_score": belief["support_score"],
                    "independent_source_count": belief["independent_source_count"],
                    "status": "CORROBORATED_CUE" if corroborated else "POSSIBLE_CUE",
                    "confirmed_danger": False,
                    "external_escalation_authorised": False,
                })

        requested_observations = []
        for conflict in conflicts:
            requested_observations.append({
                "subject_ref": conflict["subject_ref"],
                "predicate": conflict["predicate"],
                "reason": "conflicting hypotheses",
                "preferred_modalities": ["independent_sensor", "human_review"],
            })
        for risk in risk_assessments:
            if risk["status"] == "POSSIBLE_CUE":
                requested_observations.append({
                    "subject_ref": risk["subject_ref"],
                    "predicate": risk["risk_cue"],
                    "reason": "risk cue lacks independent corroboration",
                    "preferred_modalities": ["independent_sensor", "human_review"],
                })

        return {
            "schema_version": "athena.cognitive_fusion.v1",
            "evaluated_at": evaluated_at.isoformat(),
            "beliefs": sorted(
                beliefs, key=lambda item: (item["subject_ref"], item["predicate"], item["value"])
            ),
            "conflicts": conflicts,
            "risk_assessments": risk_assessments,
            "requested_observations": requested_observations,
            "evidence_count": len(self._observations),
            "execution_authority": "none",
            "external_actions_performed": False,
            "raw_media_persisted": False,
            "calibration_warning": (
                "support_score is an evidence-fusion score; calibrated probability "
                "requires provider-specific calibration and independent evaluation"
            ),
        }
