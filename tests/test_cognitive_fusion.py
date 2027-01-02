from datetime import datetime, timezone

import pytest

from empire_os.cognitive_fusion import (
    CognitiveFusionKernel,
    PerceptionObservation,
)


NOW = "2026-12-27T12:00:00Z"


def obs(
    observation_id,
    *,
    source="audio-model-a",
    modality="audio",
    subject="scene:1",
    predicate="hazard_cue",
    value="glass_breaking",
    confidence=0.8,
    correlation_group=None,
    observed_at=NOW,
    quality=1.0,
    **kwargs,
):
    return PerceptionObservation(
        observation_id=observation_id,
        modality=modality,
        subject_ref=subject,
        predicate=predicate,
        value=value,
        confidence=confidence,
        observed_at=observed_at,
        source_id=source,
        evidence_ref=f"evidence:{observation_id}",
        correlation_group=correlation_group,
        quality=quality,
        **kwargs,
    )


def test_fusion_preserves_provenance_and_is_deterministic():
    kernel = CognitiveFusionKernel()
    kernel.ingest_many([
        obs("a1", source="audio-a", confidence=0.9),
        obs("v1", source="vision-b", modality="video", confidence=0.8),
    ])
    first = kernel.evaluate(NOW)
    second = kernel.evaluate(NOW)
    assert first == second
    belief = first["beliefs"][0]
    assert belief["independent_source_count"] == 2
    assert len(belief["evidence_refs"]) == 2
    assert belief["epistemic_status"] == "SUPPORTED_HYPOTHESIS"


def test_correlated_observations_do_not_double_count():
    kernel = CognitiveFusionKernel()
    kernel.ingest_many([
        obs("a1", source="model-a", confidence=0.9, correlation_group="same_clip"),
        obs("a2", source="model-b", confidence=0.9, correlation_group="same_clip"),
    ])
    result = kernel.evaluate(NOW)
    belief = result["beliefs"][0]
    assert belief["support_count"] == 1
    assert belief["support_score"] == pytest.approx(0.9)


def test_conflicting_claims_are_preserved_not_silently_resolved():
    kernel = CognitiveFusionKernel()
    kernel.ingest_many([
        obs("a1", predicate="scene_state", value="safe", confidence=0.9, source="sensor-a"),
        obs("b1", predicate="scene_state", value="unsafe", confidence=0.9, source="sensor-b"),
    ])
    result = kernel.evaluate(NOW)
    assert len(result["conflicts"]) == 1
    assert result["conflicts"][0]["status"] == "UNRESOLVED_CONFLICT"


def test_stale_and_future_observations_are_excluded():
    kernel = CognitiveFusionKernel()
    kernel.ingest_many([
        obs("old", observed_at="2026-12-27T11:00:00Z", confidence=0.99),
        obs("future", observed_at="2026-12-27T12:01:00Z", confidence=0.99),
    ])
    assert kernel.evaluate(NOW)["beliefs"] == []


def test_risk_cue_needs_independent_corroboration_and_is_never_confirmed():
    kernel = CognitiveFusionKernel()
    kernel.ingest(obs("a1", source="audio-a", confidence=0.95))
    result = kernel.evaluate(NOW)
    assert result["risk_assessments"][0]["status"] == "POSSIBLE_CUE"
    assert result["risk_assessments"][0]["confirmed_danger"] is False
    assert result["risk_assessments"][0]["external_escalation_authorised"] is False

    kernel.ingest(obs("v1", source="vision-b", modality="video", confidence=0.95))
    corroborated = kernel.evaluate(NOW)["risk_assessments"][0]
    assert corroborated["status"] == "CORROBORATED_CUE"
    assert corroborated["confirmed_danger"] is False


def test_speaker_identity_requires_explicit_consent():
    kernel = CognitiveFusionKernel()
    with pytest.raises(ValueError, match="explicit enrolment consent"):
        kernel.ingest(obs(
            "speaker-1", predicate="speaker_identity", value="Phillip",
            identity_consent=False, speaker_ref="speaker:1",
            consent_evidence_ref="consent:1",
        ))


def test_consented_speaker_identity_requires_consent_evidence_reference():
    kernel = CognitiveFusionKernel()
    with pytest.raises(ValueError, match="consent_evidence_ref"):
        kernel.ingest(obs(
            "speaker-2", predicate="speaker_identity", value="speaker:known",
            identity_consent=True, speaker_ref="speaker:known",
        ))


def test_sensitive_internal_state_claims_are_rejected():
    kernel = CognitiveFusionKernel()
    with pytest.raises(ValueError, match="internal-state"):
        kernel.ingest(obs(
            "affect-1", predicate="emotion", value="angry", confidence=0.9,
        ))


def test_batch_validation_is_atomic():
    kernel = CognitiveFusionKernel()
    with pytest.raises(ValueError):
        kernel.ingest_many([
            obs("valid"),
            obs("invalid", confidence=1.5),
        ])
    assert kernel.evaluate(NOW)["evidence_count"] == 0


def test_batch_duplicate_id_collision_is_atomic():
    kernel = CognitiveFusionKernel()
    with pytest.raises(ValueError, match="within batch"):
        kernel.ingest_many([
            obs("duplicate", value="glass_breaking"),
            obs("duplicate", value="fire"),
        ])
    assert kernel.evaluate(NOW)["evidence_count"] == 0


def test_observation_id_collision_is_rejected():
    kernel = CognitiveFusionKernel()
    kernel.ingest(obs("same", value="glass_breaking"))
    with pytest.raises(ValueError, match="collision"):
        kernel.ingest(obs("same", value="fire"))


def test_source_reliability_and_quality_reduce_support():
    kernel = CognitiveFusionKernel(source_reliability={"weak": 0.2})
    kernel.ingest(obs("weak-1", source="weak", confidence=0.9, quality=0.5))
    result = kernel.evaluate(NOW)
    assert result["beliefs"][0]["support_score"] < 0.9
