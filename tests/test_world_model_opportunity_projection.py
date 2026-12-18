from __future__ import annotations

import copy
import unittest

from empire_os.world_model.opportunity_projection import (
    WORLD_SCHEMA,
    WorldModelInputHeld,
    build_opportunity_world_state,
)


NOW = "2026-12-18T12:00:00+00:00"
KEY = "market:roofing:london"


def fixtures():
    radar = {
        "schema_version": "empire.predictive_cloud.opportunity_radar.v1",
        "mode": "OBSERVE",
        "generated_at": NOW,
        "candidate_count": 1,
        "candidates": [{
            "opportunity_key": KEY,
            "opportunity_class": "market_research",
            "tenant_id": "tenant-1",
            "title": "Roofing / London",
            "niche": "roofing",
            "metro": "London",
            "trigger": "observed_market_evidence",
            "source": "market_sweeps_revenue_gps",
            "evidence_strength": "research_evidence",
            "observed_priority_score": 42.0,
            "evidence_refs": ["source:market-sweep-1"],
            "offer_key": None,
            "execution_authority": "none",
        }],
        "automatic_external_execution_allowed": False,
        "execution_authority": "none",
    }
    intake = {
        "schema_version": "empire.opportunity_factory_intake_batch.v1",
        "mode": "OBSERVE",
        "generated_at": NOW,
        "candidate_count": 1,
        "items": [{
            "opportunity_key": KEY,
            "opportunity_class": "market_research",
            "tenant_id": "tenant-1",
            "evidence_refs": ["canonical:market:1"],
            "blockers": ["buyer_intent_normalized_score_required"],
            "factory_ready": False,
            "execution_authority": "none",
        }],
        "automatic_external_execution_allowed": False,
        "execution_authority": "none",
    }
    routes = {
        "schema_version": "empire.opportunity_evidence_routes.v1",
        "mode": "OBSERVE",
        "generated_at": NOW,
        "opportunity_count": 1,
        "items": [{
            "opportunity_key": KEY,
            "opportunity_class": "market_research",
            "tenant_id": "tenant-1",
            "lifecycle": {
                "current_stage": "DISCOVER",
                "next_stage": "QUALIFY",
                "stage_reason": "initial observed signal exists",
                "discovered": True,
                "qualified": False,
                "validated": False,
                "experiment_ready": False,
                "proved": False,
                "scale_ready": False,
                "commercial_validation_observed": False,
                "factory_ready": False,
                "next_evidence_targets": ["buyer_intent_normalized_score_required"],
                "execution_authority": "none",
            },
            "route_count": 1,
            "routes": [{
                "blocker": "buyer_intent_normalized_score_required",
                "capability": "conversation_os",
                "action": "observe_genuine_commercial_reply_terms_or_payment",
                "mode": "commercial_observation",
                "automatic_internal_work": True,
                "blocker_can_be_satisfied_by_public_search": False,
            }],
            "decision_research_requirements": [],
            "automatic_external_execution_allowed": False,
            "execution_authority": "none",
        }],
        "automatic_external_execution_allowed": False,
        "execution_authority": "none",
        "history": {
            "schema_version": "empire.opportunity_evidence_history.v1",
            "mode": "OBSERVE",
            "generated_at": NOW,
            "tracked_identity_count": 1,
            "entries": [{
                "opportunity_key": KEY,
                "opportunity_class": "market_research",
                "tenant_id": "tenant-1",
                "first_seen_at": NOW,
                "last_seen_at": NOW,
                "observation_count": 1,
                "missed_cycles": 0,
                "active_in_latest_cycle": True,
                "last_observed_stage": "DISCOVER",
                "stage_transition_count": 0,
                "stage_source": "DERIVED_FROM_ROUTE_NOT_COMMERCIAL_PROOF",
                "execution_authority": "none",
            }],
            "automatic_external_execution_allowed": False,
            "execution_authority": "none",
        },
    }
    return radar, intake, routes


class OpportunityWorldProjectionTests(unittest.TestCase):
    def test_builds_deterministic_read_only_world_snapshot(self):
        inputs = fixtures()
        first = build_opportunity_world_state(*inputs)
        second = build_opportunity_world_state(*inputs)
        self.assertEqual(first, second)
        self.assertEqual(first["schema_version"], WORLD_SCHEMA)
        self.assertEqual(first["entity_count"], 1)
        self.assertEqual(first["relationship_count"], 3)
        self.assertEqual(first["entities"][0]["entity_type"], "commercial_opportunity")
        self.assertEqual(first["entities"][0]["state"]["current_stage"], "DISCOVER")
        self.assertEqual(first["entities"][0]["temporal_history"]["observation_count"], 1)
        self.assertEqual(first["entities"][0]["evidence_status"], "EVIDENCED")
        self.assertFalse(first["actual_revenue_created"])
        self.assertFalse(first["entities"][0]["prediction_created"])
        self.assertFalse(first["writes_performed"])
        self.assertEqual(first["execution_authority"], "none")
        self.assertEqual(first["predictions"], [])
        self.assertEqual(first["outcomes"], [])

    def test_preserves_missing_evidence_as_missing(self):
        radar, intake, routes = fixtures()
        radar["candidates"][0]["evidence_refs"] = []
        intake["items"][0]["evidence_refs"] = []
        result = build_opportunity_world_state(radar, intake, routes)
        self.assertEqual(result["entities"][0]["evidence_status"], "MISSING")
        self.assertEqual(result["entities"][0]["evidence_refs"], [])

    def test_rejects_non_observe_source(self):
        radar, intake, routes = fixtures()
        radar["mode"] = "EXECUTE"
        with self.assertRaisesRegex(WorldModelInputHeld, "NOT_OBSERVE"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_external_authority(self):
        radar, intake, routes = fixtures()
        routes["automatic_external_execution_allowed"] = True
        with self.assertRaisesRegex(WorldModelInputHeld, "EXTERNAL_EXECUTION"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_duplicate_keys(self):
        radar, intake, routes = fixtures()
        radar["candidates"].append(copy.deepcopy(radar["candidates"][0]))
        radar["candidate_count"] = 2
        with self.assertRaisesRegex(WorldModelInputHeld, "DUPLICATE"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_missing_source_identity(self):
        radar, intake, routes = fixtures()
        intake["items"][0]["opportunity_key"] = "market:other:london"
        with self.assertRaisesRegex(WorldModelInputHeld, "IDENTITY_SET_MISMATCH"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_cross_tenant_join(self):
        radar, intake, routes = fixtures()
        routes["items"][0]["tenant_id"] = "tenant-2"
        with self.assertRaisesRegex(WorldModelInputHeld, "CROSS_SOURCE_IDENTITY"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_untrusted_lifecycle_stage(self):
        radar, intake, routes = fixtures()
        routes["items"][0]["lifecycle"]["current_stage"] = "SOLD"
        with self.assertRaisesRegex(WorldModelInputHeld, "LIFECYCLE_UNTRUSTED"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_history_stage_conflict(self):
        radar, intake, routes = fixtures()
        routes["history"]["entries"][0]["last_observed_stage"] = "QUALIFY"
        with self.assertRaisesRegex(WorldModelInputHeld, "HISTORY_STAGE_MISMATCH"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_invalid_timestamp(self):
        radar, intake, routes = fixtures()
        routes["generated_at"] = "2026-12-18T12:00:00"
        with self.assertRaisesRegex(WorldModelInputHeld, "TIMESTAMP_INVALID"):
            build_opportunity_world_state(radar, intake, routes)


    def test_rejects_item_level_execution_authority(self):
        radar, intake, routes = fixtures()
        routes["items"][0]["execution_authority"] = "GUARDED_EXECUTE"
        with self.assertRaisesRegex(WorldModelInputHeld, "ITEM_AUTHORITY_INVALID"):
            build_opportunity_world_state(radar, intake, routes)

    def test_rejects_malformed_lifecycle_flag(self):
        radar, intake, routes = fixtures()
        routes["items"][0]["lifecycle"]["validated"] = "false"
        with self.assertRaisesRegex(WorldModelInputHeld, "LIFECYCLE_FLAG_INVALID"):
            build_opportunity_world_state(radar, intake, routes)

    def test_does_not_invent_buyer_or_revenue_entities(self):
        radar, intake, routes = fixtures()
        result = build_opportunity_world_state(radar, intake, routes)
        self.assertEqual(
            [entity["entity_type"] for entity in result["entities"]],
            ["commercial_opportunity"],
        )
        self.assertEqual(result["outcomes"], [])
        self.assertFalse(result["actual_revenue_created"])


if __name__ == "__main__":
    unittest.main()
