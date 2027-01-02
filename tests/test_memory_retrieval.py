from datetime import datetime, timezone
from hashlib import sha256
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.agi_memory import build_memory_query
from empire_os.completion_task_memory import task_key as completion_task_key
from empire_os.memory_retrieval import retrieve_memory
import empire_os.cognitive_planner as planner
from empire_os.cognitive_planner import (
    build_deliberative_plan,
    run_cognitive_cycle_preview,
)


EVAL = "2026-12-28T12:00:00Z"


def make_query(**overrides):
    memory_types = overrides.pop("memory_types", None)
    kwargs = {
        "task_type": "planning",
        "task_id": "athena-memory-1",
        "entity_refs": [],
        "topic_keys": [],
        "max_items_per_type": 20,
    }
    kwargs.update(overrides)
    query = build_memory_query(**kwargs)
    if memory_types is not None:
        query["memory_types"] = list(memory_types)
    return query


def episode_row(**overrides):
    row = {
        "memory_type": "episodic",
        "ref": "department_work:work-1",
        "evidence_refs": ["evidence:dashboard:1"],
        "work_id": "work-1",
        "tenant_id": "tenant-a",
        "plan_id": "plan-1",
        "step_id": "s1",
        "goal_key": "revenue_growth",
        "department_keys": ["engineering"],
        "target_component": "empire_coder",
        "action": "review",
        "status": "DONE",
        "verified_outcome": False,
        "synthetic": False,
        "department_done_is_verified_outcome": False,
        "execution_authority": "none",
    }
    row.update(overrides)
    return row


def outcome_row(**overrides):
    row = {
        "memory_type": "outcome_conditioned",
        "ref": "economic_outcome:abc",
        "evidence_refs": ["canonical:commercial_outcomes:o1"],
        "verified_outcome": True,
        "outcome_ref": "canonical:commercial_outcomes:o1",
        "synthetic": False,
        "entity_id": "company:1",
        "tenant_id": "tenant-a",
        "label_kind": "conversion",
        "conversion_outcome": "paid",
    }
    row.update(overrides)
    return row


def write_economic_snapshot(root, *, episodes=(), outcomes=()):
    path = root / "runtime/economic_memory/latest.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "empire.economic_memory.v1",
        "mode": "OBSERVE",
        "execution_authority": "none",
        "department_episodes": list(episodes),
        "outcome_conditioned_memories": list(outcomes),
    }
    raw = json.dumps(payload, sort_keys=True).encode("utf-8")
    path.write_bytes(raw)
    return path, sha256(raw).hexdigest()


def write_completion_receipt(
    root,
    *,
    section="ATest Section",
    item="Memory retrieval task",
    attempt_state="REVIEW_REQUIRED",
    evidence_refs=("pytest:tests/test_memory_retrieval.py",),
    owner="engineering",
    blocker="owner_review_required",
    recorded_at=None,
):
    core = {
        "task_key": completion_task_key(section, item),
        "section": section,
        "item": item,
        "attempt_state": attempt_state,
        "evidence_refs": list(evidence_refs),
        "owner": owner,
        "commit": None,
        "blocker": blocker if attempt_state == "REVIEW_REQUIRED" else None,
        "reopens": None,
    }
    material = json.dumps(core, sort_keys=True, separators=(",", ":"))
    attempt_id = "attempt_" + sha256(material.encode("utf-8")).hexdigest()[:24]
    packet = {
        "schema_version": "empire.completion-task-attempt-memory.v1",
        "scope": "task_attempt_memory",
        "stage": "TASK_MEMORY_EVENT",
        "state": "OBSERVED",
        "attempt_id": attempt_id,
        "recorded_at": (
            recorded_at or datetime.now(timezone.utc)
        ).isoformat(),
        **core,
        "read_only": True,
        "live_verified": False,
        "founder_approval_inferred": False,
        "external_action_performed": False,
        "execution_authority": "none",
    }
    directory = root / "runtime/execution_plane/completion_checkpoints"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"task_memory_{attempt_id}.json"
    path.write_text(
        json.dumps(packet, sort_keys=True, indent=2), encoding="utf-8"
    )
    return path, core, attempt_id


def test_economic_memory_retrieval_is_scoped_validated_and_provenanced(tmp_path):
    snapshot_path, digest = write_economic_snapshot(
        tmp_path,
        episodes=[episode_row()],
        outcomes=[
            outcome_row(),
            outcome_row(ref="economic_outcome:unverified", verified_outcome=False),
            outcome_row(
                ref="economic_outcome:synthetic",
                synthetic=True,
                entity_id="company:2",
            ),
        ],
    )
    query = make_query(task_type="commercial_decision")
    result = retrieve_memory(
        query, repo_root=tmp_path, retrieved_at=EVAL
    )
    assert result["schema_version"] == "athena.memory_retrieval.v1"
    assert result["retrieval_only"] is True
    assert result["execution_authority"] == "none"
    assert result["memory_write_performed"] is False
    assert result["persistence_performed"] is False
    assert result["external_actions_performed"] is False
    assert result["evidence_authenticity_verified"] is False
    assert result["retrieved_items_are_verified_facts"] is False
    assert result["item_count"] == 2
    assert result["counts_by_type"] == {
        "episodic": 1,
        "outcome_conditioned": 1,
    }
    assert result["rejected_count"] == 2
    blockers = {
        row["ref"]: row["blockers"] for row in result["rejections"]
    }
    assert "verified_outcome_required" in blockers["economic_outcome:unverified"]
    assert (
        "synthetic_cannot_be_outcome_conditioned_memory"
        in blockers["economic_outcome:synthetic"]
    )
    items = {item["ref"]: item for item in result["items"]}
    episode = items["department_work:work-1"]
    assert episode["owner"] == "economic_memory"
    assert episode["memory_type"] == "episodic"
    assert episode["accepted_for_retrieval"] is True
    assert episode["tenant_id"] == "tenant-a"
    assert episode["source_snapshot_sha256"] == digest
    assert episode["source_ref"] == (
        f"runtime/economic_memory/latest.json#sha256:{digest}"
    )
    assert episode["metadata"]["department_done_is_verified_outcome"] is False
    outcome = items["economic_outcome:abc"]
    assert outcome["memory_type"] == "outcome_conditioned"
    assert outcome["verified_outcome"] is True
    assert outcome["outcome_ref"] == "canonical:commercial_outcomes:o1"
    assert outcome["owner"] == "economic_memory"

    economic_owner = {
        row["owner"]: row for row in result["owners"]
    }["economic_memory"]
    assert economic_owner["status"] == "AVAILABLE"
    assert economic_owner["candidate_count"] == 4
    assert economic_owner["accepted_count"] == 2
    assert economic_owner["rejected_count"] == 2
    assert sha256(snapshot_path.read_bytes()).hexdigest() == digest

    tenant_b = retrieve_memory(
        query, repo_root=tmp_path, tenant_id="tenant-b", retrieved_at=EVAL
    )
    assert tenant_b["tenant_filter_applied"] is True
    assert tenant_b["item_count"] == 0
    assert tenant_b["rejected_count"] == 0
    assert tenant_b["owners"][0]["candidate_count"] == 0

    tenant_a = retrieve_memory(
        query, repo_root=tmp_path, tenant_id="tenant-a", retrieved_at=EVAL
    )
    assert tenant_a["item_count"] == 2

    entity_query = make_query(
        task_type="commercial_decision",
        entity_refs=["company:1"],
        memory_types=["outcome_conditioned"],
    )
    entity_result = retrieve_memory(
        entity_query, repo_root=tmp_path, retrieved_at=EVAL
    )
    assert [item["ref"] for item in entity_result["items"]] == [
        "economic_outcome:abc"
    ]

    topic_query = make_query(
        entity_refs=["work:missing"], memory_types=["episodic"]
    )
    topic_miss = retrieve_memory(
        topic_query, repo_root=tmp_path, retrieved_at=EVAL
    )
    assert topic_miss["item_count"] == 0

    topic_hit = retrieve_memory(
        make_query(topic_keys=["revenue_growth"], memory_types=["episodic"]),
        repo_root=tmp_path,
        retrieved_at=EVAL,
    )
    assert [item["ref"] for item in topic_hit["items"]] == [
        "department_work:work-1"
    ]


def test_retrieval_rejects_unverified_outcome_query_and_invalid_queries(tmp_path):
    bad = make_query(include_unverified_outcome_memory=True)
    with pytest.raises(ValueError, match="unverified_outcome_memory_not_allowed"):
        retrieve_memory(bad, repo_root=tmp_path)

    with pytest.raises(ValueError, match="memory_query_schema_mismatch"):
        retrieve_memory({"schema_version": "wrong"}, repo_root=tmp_path)

    wrong_type = make_query()
    wrong_type["memory_types"] = ["unknown"]
    with pytest.raises(ValueError, match="unsupported_memory_type"):
        retrieve_memory(wrong_type, repo_root=tmp_path)

    zero_items = make_query()
    zero_items["max_items_per_type"] = 0
    with pytest.raises(ValueError, match="max_items_per_type_out_of_range"):
        retrieve_memory(zero_items, repo_root=tmp_path)

    with pytest.raises(ValueError, match="retrieved_at_must_be_timezone_aware"):
        retrieve_memory(
            make_query(), repo_root=tmp_path, retrieved_at="2026-12-28T12:00:00"
        )

    with pytest.raises(ValueError, match="tenant_id_required"):
        retrieve_memory(make_query(), repo_root=tmp_path, tenant_id="  ")


def test_retrieval_missing_or_invalid_owners_fail_closed(tmp_path):
    empty = retrieve_memory(make_query(), repo_root=tmp_path, retrieved_at=EVAL)
    assert empty["item_count"] == 0
    owners = {row["owner"]: row for row in empty["owners"]}
    assert owners["economic_memory"]["status"] == "UNAVAILABLE"
    assert owners["economic_memory"]["reason"] == (
        "economic_memory_snapshot_unavailable"
    )
    assert owners["completion_task_memory"]["status"] == "AVAILABLE"
    assert empty["execution_authority"] == "none"

    bad_path = tmp_path / "runtime/economic_memory/latest.json"
    bad_path.parent.mkdir(parents=True, exist_ok=True)
    bad_path.write_text(
        json.dumps({"schema_version": "wrong", "execution_authority": "none"}),
        encoding="utf-8",
    )
    invalid = retrieve_memory(
        make_query(), repo_root=tmp_path, retrieved_at=EVAL
    )
    owners = {row["owner"]: row for row in invalid["owners"]}
    assert owners["economic_memory"]["status"] == "INVALID_HOLD"
    assert owners["economic_memory"]["reason"] == (
        "economic_memory_snapshot_schema_invalid"
    )
    assert invalid["item_count"] == 0


def test_completion_attempt_memory_is_read_as_episodic_without_write(tmp_path):
    path, core, attempt_id = write_completion_receipt(tmp_path)
    before = path.read_bytes()
    result = retrieve_memory(
        make_query(memory_types=["episodic"]),
        repo_root=tmp_path,
        retrieved_at=EVAL,
    )
    assert result["item_count"] == 1
    item = result["items"][0]
    assert item["owner"] == "completion_task_memory"
    assert item["memory_type"] == "episodic"
    assert item["ref"] == f"completion_attempt:{attempt_id}"
    assert item["evidence_refs"] == ["pytest:tests/test_memory_retrieval.py"]
    assert item["verified_outcome"] is False
    assert item["accepted_for_retrieval"] is True
    assert item["metadata"]["task_key"] == core["task_key"]
    assert item["metadata"]["attempt_state"] == "REVIEW_REQUIRED"
    assert item["metadata"]["owner"] == "engineering"
    assert item["metadata"]["blocker"] == "owner_review_required"
    assert item["source_ref"] == (
        "runtime/execution_plane/completion_checkpoints"
    )
    assert path.read_bytes() == before

    scoped = retrieve_memory(
        make_query(memory_types=["episodic"]),
        repo_root=tmp_path,
        tenant_id="tenant-a",
        retrieved_at=EVAL,
    )
    assert scoped["item_count"] == 0

    by_task = retrieve_memory(
        make_query(
            memory_types=["episodic"], entity_refs=[core["task_key"]]
        ),
        repo_root=tmp_path,
        retrieved_at=EVAL,
    )
    assert by_task["item_count"] == 1

    path.write_text("{corrupt", encoding="utf-8")
    corrupt = retrieve_memory(
        make_query(memory_types=["episodic"]),
        repo_root=tmp_path,
        retrieved_at=EVAL,
    )
    assert corrupt["item_count"] == 0
    owners = {row["owner"]: row for row in corrupt["owners"]}
    assert owners["completion_task_memory"]["status"] == "INVALID_HOLD"
    assert owners["completion_task_memory"]["reason"] == (
        "corrupt_or_unbound_receipt"
    )
    assert corrupt["execution_authority"] == "none"


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-memory-plan-1",
        "objective": "Plan a bounded memory-informed review.",
        "problem_statement": "Decide the next safe verification step.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["revenue_growth"],
        "evidence_refs": ["evidence:brief:1"],
        "data_refs": [],
        "sensory_evidence_refs": [],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["grounded assessment"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option():
    return {
        "option_id": "opt-review",
        "summary": "Review grounded evidence and prepare the report.",
        "rationale": "Uses only grounded evidence in a reversible internal step.",
        "reversible": True,
        "risk_score": 0.2,
        "expected_value_cents": 1000,
        "expected_cost_cents": 100,
        "required_authority_mode": "OBSERVE",
        "side_effect_class": "none",
        "required_capabilities": ["evidence.read"],
        "assumptions": ["supplied evidence is authentic for preview purposes"],
        "stop_conditions": ["stop if evidence is missing or conflicting"],
        "evidence_refs": ["evidence:brief:1"],
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [{
            "step_id": "s1",
            "description": "Review supplied evidence and draft the report.",
            "depends_on": [],
            "required_capabilities": ["evidence.read"],
            "evidence_refs": ["evidence:brief:1"],
            "produces": ["assessment report"],
        }],
    }


def test_planner_and_cycle_retrieve_owner_memory_read_only(tmp_path, monkeypatch):
    write_economic_snapshot(
        tmp_path, episodes=[episode_row()], outcomes=[outcome_row()]
    )
    original = planner.retrieve_memory
    monkeypatch.setattr(
        planner,
        "retrieve_memory",
        lambda query: original(query, repo_root=tmp_path),
    )
    plan = build_deliberative_plan(
        make_task(),
        [make_option()],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        memory_source="owners",
    )
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert plan["memory_source"] == "owners"
    retrieval = plan["memory_retrieval"]
    assert retrieval["schema_version"] == "athena.memory_retrieval.v1"
    assert [item["ref"] for item in retrieval["items"]] == [
        "department_work:work-1"
    ]
    assert plan["execution_authority"] == "none"
    assert plan["persistence_performed"] is False
    assert plan["execution_performed"] is False

    default_plan = build_deliberative_plan(
        make_task(),
        [make_option()],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
    )
    assert default_plan["memory_source"] == "query_only"
    assert default_plan["memory_retrieval"] is None

    with pytest.raises(ValueError, match="unsupported_memory_source"):
        build_deliberative_plan(
            make_task(),
            [make_option()],
            granted_capabilities=["evidence.read"],
            evaluated_at=EVAL,
            memory_source="memos",
        )

    cycle = run_cognitive_cycle_preview(
        make_task(),
        [make_option()],
        granted_capabilities=["evidence.read"],
        evaluated_at=EVAL,
        memory_source="owners",
    )
    assert cycle["memory_source"] == "owners"
    assert cycle["memory_retrieval"]["item_count"] == 1
    stages = {row["stage"]: row["status"] for row in cycle["pipeline_stages"]}
    assert stages["memory_query_contract"] == "PERFORMED_READ_ONLY"
    assert cycle["execution_authority"] == "none"
    assert cycle["persistence_performed"] is False


def test_memory_retrieval_api_preview_is_read_only_and_fails_closed():
    app = FastAPI()
    app.include_router(create_agi_control_router())
    client = TestClient(app)

    response = client.post(
        "/v1/agi-control/memory/retrieve/preview",
        json={
            "query": make_query(memory_types=["episodic"]),
            "retrieved_at": EVAL,
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["schema_version"] == "athena.memory_retrieval.v1"
    assert body["retrieval_only"] is True
    assert body["execution_authority"] == "none"
    assert body["memory_write_performed"] is False
    assert set(body["owners_queried"]) == {
        "economic_memory",
        "completion_task_memory",
        "athena_verified_experience",
    }
    assert body["retrieved_at"] == "2026-12-28T12:00:00+00:00"

    invalid = client.post(
        "/v1/agi-control/memory/retrieve/preview",
        json={"query": {"schema_version": "wrong"}},
    )
    assert invalid.status_code == 422
    assert invalid.json()["detail"] == "memory_query_schema_mismatch"

    plan = client.post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": make_task(),
            "options": [make_option()],
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
            "memory_source": "owners",
        },
    )
    assert plan.status_code == 200
    plan_body = plan.json()
    assert plan_body["memory_source"] == "owners"
    assert plan_body["memory_retrieval"]["schema_version"] == (
        "athena.memory_retrieval.v1"
    )
    assert plan_body["execution_authority"] == "none"

    bad_plan = client.post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": make_task(),
            "options": [make_option()],
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
            "memory_source": "memos",
        },
    )
    assert bad_plan.status_code == 422
    assert bad_plan.json()["detail"] == "unsupported_memory_source"
