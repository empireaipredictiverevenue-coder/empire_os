import pytest

from empire_os.cognitive_world_state import (
    SCHEMA_VERSION,
    WorldStateInputHeld,
    build_cognitive_world_state,
)


def fusion_packet(**overrides):
    packet = {
        "schema_version": "athena.cognitive_fusion.v1",
        "evaluated_at": "2026-12-27T12:00:00Z",
        "beliefs": [
            {
                "subject_ref": "entity:person:anonymous-1",
                "predicate": "located_at",
                "value": "place:room-1",
                "support_score": 0.91,
                "support_count": 2,
                "independent_source_count": 2,
                "observation_ids": ["obs:1", "obs:2"],
                "evidence_refs": ["media:audio:1#t=1.0-2.0", "media:video:1#t=1.0-2.0"],
                "modalities": ["audio", "video"],
                "observed_at": ["2026-12-27T11:59:59Z"],
                "temporal_spans": [
                    {"start_seconds": 1.0, "end_seconds": 2.0, "evidence_ref": "media:audio:1#t=1.0-2.0"}
                ],
                "epistemic_status": "SUPPORTED_HYPOTHESIS",
            },
            {
                "subject_ref": "scene:1",
                "predicate": "acoustic_event",
                "value": "glass_breaking",
                "support_score": 0.83,
                "support_count": 1,
                "independent_source_count": 1,
                "observation_ids": ["obs:event"],
                "evidence_refs": ["media:audio:1#t=2.1-3.4"],
                "modalities": ["audio"],
                "observed_at": ["2026-12-27T11:59:59Z"],
                "temporal_spans": [
                    {"start_seconds": 2.1, "end_seconds": 3.4, "evidence_ref": "media:audio:1#t=2.1-3.4"}
                ],
                "epistemic_status": "SUPPORTED_HYPOTHESIS",
            },
        ],
        "conflicts": [
            {
                "subject_ref": "scene:1",
                "predicate": "occupancy",
                "alternatives": [{"value": "occupied"}, {"value": "empty"}],
                "status": "UNRESOLVED_CONFLICT",
            }
        ],
        "risk_assessments": [
            {
                "subject_ref": "scene:1",
                "risk_cue": "hazard_cue",
                "cue_value": "glass_breaking",
                "status": "POSSIBLE_CUE",
                "confirmed_danger": False,
                "external_escalation_authorised": False,
            }
        ],
        "requested_observations": [
            {"subject_ref": "scene:1", "predicate": "hazard_cue", "reason": "risk cue lacks corroboration"}
        ],
        "evidence_count": 3,
        "execution_authority": "none",
        "external_actions_performed": False,
    }
    packet.update(overrides)
    return packet


def test_world_state_groups_entities_events_and_relationships():
    packet = fusion_packet()
    packet["beliefs"].append({
        "subject_ref": "entity:person:anonymous-1",
        "predicate": "related_to",
        "value": "entity:person:anonymous-2",
        "support_score": 0.76,
        "support_count": 1,
        "independent_source_count": 1,
        "observation_ids": ["obs:rel"],
        "evidence_refs": ["media:video:1#t=2.0-3.0"],
        "modalities": ["video"],
        "observed_at": ["2026-12-27T11:59:59Z"],
        "temporal_spans": [],
        "epistemic_status": "SUPPORTED_HYPOTHESIS",
    })
    state = build_cognitive_world_state(
        packet, generated_at="2026-12-27T12:00:01Z"
    )
    assert state["schema_version"] == SCHEMA_VERSION
    assert state["state"] == "EVIDENCE_PRESENT"
    assert len(state["entities"]) == 2
    assert len(state["events"]) == 1
    assert state["events"][0]["status"] == "HYPOTHESIS_NOT_CONFIRMED"
    assert state["events"][0]["confirmed_physical_event"] is False
    assert state["events"][0]["temporal_spans"][0]["start_seconds"] == 2.1
    assert len(state["relationships"]) == 2
    assert any(item["object_ref"] == "entity:person:anonymous-2" for item in state["relationships"])
    assert state["execution_authority"] == "none"
    assert state["persistence_performed"] is False


def test_world_state_preserves_conflicts_and_unknown_risk_cues():
    state = build_cognitive_world_state(fusion_packet())
    assert state["conflicts"][0]["status"] == "UNRESOLVED_CONFLICT"
    assert any(item["kind"] == "conflicting_claims" for item in state["unknowns"])
    assert any(item["kind"] == "risk_cue_requires_corroboration" for item in state["unknowns"])
    assert state["risk_assessments"][0]["confirmed_danger"] is False


def test_empty_fusion_result_remains_unknown_not_false():
    state = build_cognitive_world_state(fusion_packet(beliefs=[], conflicts=[], risk_assessments=[]))
    assert state["state"] == "UNKNOWN"
    assert state["entities"] == []
    assert state["events"] == []
    assert state["unknowns"][0]["kind"] == "no_supported_world_observations"
    assert state["epistemic_policy"]["unknown_is_not_false"] is True


@pytest.mark.parametrize("override, message", [
    ({"schema_version": "wrong"}, "fusion_schema_mismatch"),
    ({"execution_authority": "execute"}, "fusion_execution_authority_not_none"),
    ({"external_actions_performed": True}, "fusion_external_action_state_invalid"),
])
def test_world_state_rejects_wrong_or_over_authorised_fusion_packet(override, message):
    with pytest.raises(WorldStateInputHeld, match=message):
        build_cognitive_world_state(fusion_packet(**override))


def test_world_state_rejects_verified_claims_without_verification_contract():
    packet = fusion_packet()
    packet["beliefs"][0]["epistemic_status"] = "VERIFIED"
    with pytest.raises(WorldStateInputHeld, match="epistemic_status"):
        build_cognitive_world_state(packet)


def test_world_state_rejects_invalid_temporal_spans():
    packet = fusion_packet()
    packet["beliefs"][0]["temporal_spans"] = [
        {"start_seconds": 4.0, "end_seconds": 3.0, "evidence_ref": "media:audio:bad"}
    ]
    with pytest.raises(WorldStateInputHeld, match="temporal_span_invalid"):
        build_cognitive_world_state(packet)


def test_world_state_requires_timezone_aware_snapshot_time():
    with pytest.raises(WorldStateInputHeld, match="generated_at_must_be_timezone_aware"):
        build_cognitive_world_state(
            fusion_packet(), generated_at="2026-12-27T12:00:00"
        )


def test_audio_affect_and_hazard_hypotheses_flow_through_fusion_into_world_state():
    from empire_os.audio_provider_adapters import MossTranscribeDiarizeAdapter
    from empire_os.cognitive_fusion import CognitiveFusionKernel
    from empire_os.sensevoice_provider_adapters import SenseVoiceOutputAdapter

    observed_at = "2026-12-27T12:00:00Z"
    audio_ref = "media:audio:integrated-scene"
    moss = MossTranscribeDiarizeAdapter()
    moss_events = moss.parse_acoustic_events(
        {"acoustic_events": [
            {"start": 2.0, "end": 3.0, "label": "glass breaking", "category": "environment"}
        ]},
        audio_ref=audio_ref,
        observed_at=observed_at,
    )
    moss_observations = moss.acoustic_events_to_observations(
        moss_events,
        calibrated_confidence={moss_events[0].event_id: 0.86},
        calibration_ref="calibration:moss-event-v1",
    )

    sensevoice = SenseVoiceOutputAdapter()
    affect_result = sensevoice.parse(
        {"text": "<|FEARFUL|><|Cry|>Please help."},
        audio_ref=audio_ref,
        observed_at=observed_at,
    )
    sensevoice_observations = sensevoice.to_observations(
        affect_result,
        calibrated_confidence={tag.tag_id: 0.81 for tag in affect_result.tags},
        calibration_ref="calibration:sensevoice-ser-aed-v1",
    )

    kernel = CognitiveFusionKernel()
    kernel.ingest_many(moss_observations + sensevoice_observations)
    fusion = kernel.evaluate(observed_at)
    world = build_cognitive_world_state(fusion, generated_at=observed_at)

    assert any(event["event_type"] == "hazard_cue" for event in world["events"])
    assert any(event["event_type"] == "acoustic_event" for event in world["events"])
    assert any(
        claim["predicate"] == "vocal_affect_cue"
        for entity in world["entities"] for claim in entity["claims"]
    )
    assert all(event["confirmed_physical_event"] is False for event in world["events"])
    assert all(risk["external_escalation_authorised"] is False for risk in world["risk_assessments"])
    assert world["execution_authority"] == "none"
