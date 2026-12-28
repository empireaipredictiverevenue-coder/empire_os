from hashlib import sha256
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.agi_control_api import create_agi_control_router
from empire_os.agi_control_plane import build_frontier_task_packet
from empire_os.cognitive_decision import review_deliberative_plan
from empire_os.cognitive_planner import build_deliberative_plan
from empire_os.specialist_resolution import resolve_specialist_disciplines


EVAL = "2026-12-28T12:00:00Z"

SKILL_BODY = (
    b"---\n"
    b"name: empire-demo-verification\n"
    b"description: Demo advisory skill.\n"
    b"license: Internal EmpireOS authored instructions; ownership review required.\n"
    b"---\n\n"
    b"# Demo verification\n\nAdvisory instructions only.\n"
)


def make_skill(tmp_path, *, name="empire-demo-verification", body=SKILL_BODY):
    skills_root = tmp_path / "skills"
    folder = skills_root / name
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_bytes(body)
    registry = {
        "schema_version": "empire.skill_trust.v1",
        "approved_skills": {
            name: {
                "status": "approved",
                "sha256": sha256(body).hexdigest(),
                "trust_scope": "advisory_instruction_only",
                "external_execution_authority": "none",
            }
        },
    }
    registry_path = tmp_path / "skill_trust_registry.json"
    registry_path.write_text(json.dumps(registry), encoding="utf-8")
    return name, skills_root, registry_path


def make_task(**overrides):
    kwargs = {
        "task_id": "athena-specialist-1",
        "objective": "Plan a bounded verification review.",
        "problem_statement": "Decide the next safe verification step.",
        "task_mode": "analysis",
        "problem_source": "mixed",
        "domain_hints": ["verification"],
        "evidence_refs": ["evidence:brief:1"],
        "data_refs": ["media:audio:1"],
        "sensory_evidence_refs": ["media:audio:1"],
        "constraints": ["no external escalation"],
        "acceptance_criteria": ["grounded assessment"],
        "requested_artifacts": ["assessment report"],
        "input_modalities": ["text", "audio"],
        "output_modalities": ["text"],
    }
    kwargs.update(overrides)
    return build_frontier_task_packet(**kwargs)


def make_option(option_id="opt-review", *, discipline=None, **overrides):
    step = {
        "step_id": "s1",
        "description": "Review supplied evidence and draft the report.",
        "depends_on": [],
        "required_capabilities": ["evidence.read"],
        "evidence_refs": ["media:audio:1"],
        "produces": ["assessment report"],
    }
    if discipline is not None:
        step["specialist_discipline"] = discipline
    base = {
        "option_id": option_id,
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
        "evidence_refs": ["evidence:brief:1", "media:audio:1"],
        "addresses_criteria": ["grounded assessment"],
        "produces": ["assessment report"],
        "required_world_conditions": [],
        "steps": [step],
    }
    base.update(overrides)
    return base


def owner_plan(task, options, **overrides):
    kwargs = {
        "granted_capabilities": ["evidence.read"],
        "evaluated_at": EVAL,
        "specialist_source": "owners",
    }
    kwargs.update(overrides)
    return build_deliberative_plan(task, options, **kwargs)


def test_resolver_returns_owner_backed_worker_record_without_authentication():
    result = resolve_specialist_disciplines(
        ["worker:swarm_v6", "empire_coder", "agentos:unknown"]
    )
    assert result["schema_version"] == "athena.specialist_resolution.v1"
    assert result["specialist_availability_authenticated"] is False
    assert result["agent_identity_authenticated_count"] == 0
    assert result["execution_authority"] == "none"
    assert result["execution_performed"] is False
    assert result["scripts_executed"] is False
    rows = {row["discipline"]: row for row in result["specialists"]}
    worker = rows["worker:swarm_v6"]
    assert worker["resolution_status"] == "RESOLVED"
    assert worker["resolution_source"] == "agent_tool_execution_plane"
    assert worker["resolution_kind"] == "EXECUTION_PLANE_DECLARED_WORKER"
    assert worker["owner"] == "agent_tool_execution_plane"
    assert worker["owner_record_verified"] is True
    assert worker["agent_identity_authenticated"] is False
    assert worker["available_as_runtime_agent"] is False
    assert worker["execution_authority"] == "none"
    assert worker["evidence_ref"] == "execution_plane:worker:swarm_v6:v1"
    assert worker["record"]["kind"] == "verifier"
    assert worker["record"]["max_authority"] == "observe"
    assert "verification" in worker["record"]["capabilities"]

    plain = rows["empire_coder"]
    assert plain["resolution_source"] == "agent_tool_execution_plane"
    assert plain["record"]["worker_key"] == "empire_coder"

    unknown = rows["agentos:unknown"]
    assert unknown["resolution_status"] == "NOT_RESOLVED"
    assert unknown["reason"] == "unsupported_specialist_identifier_prefix"
    assert unknown["owner_record_verified"] is False
    assert result["resolved_count"] == 2
    assert result["unresolved_count"] == 1


def test_resolver_verifies_skillforge_digest_and_keeps_advisory_only(tmp_path):
    name, skills_root, registry_path = make_skill(tmp_path)
    result = resolve_specialist_disciplines(
        [f"skillforge:{name}", name],
        skills_root=skills_root,
        trust_registry_path=registry_path,
    )
    assert result["resolved_count"] == 2
    for row in result["specialists"]:
        assert row["resolution_status"] == "RESOLVED"
        assert row["resolution_source"] == "skillforge"
        assert row["resolution_kind"] == (
            "SKILLFORGE_APPROVED_PINNED_ADVISORY_INSTRUCTION"
        )
        assert row["owner"] == "empire_skillforge"
        assert row["owner_record_verified"] is True
        assert row["advisory_instruction_only"] is True
        assert row["agent_identity_authenticated"] is False
        assert row["available_as_runtime_agent"] is False
        assert row["execution_authority"] == "none"
        assert row["evidence_ref"].startswith(
            f"skillforge:approved:{name}:sha256:"
        )
        assert row["record"]["sha256"] == sha256(SKILL_BODY).hexdigest()
        assert row["record"]["scripts_executed"] is False
        assert "body" not in row
        assert "body" not in row["record"]
    assert result["skill_instructions_loaded"] is False


def test_resolver_fails_closed_for_tampered_unapproved_and_missing_skills(tmp_path):
    name, skills_root, registry_path = make_skill(tmp_path)
    (skills_root / name / "SKILL.md").write_bytes(SKILL_BODY + b"\ntampered\n")
    tampered = resolve_specialist_disciplines(
        [f"skillforge:{name}"],
        skills_root=skills_root,
        trust_registry_path=registry_path,
    )["specialists"][0]
    assert tampered["resolution_status"] == "NOT_RESOLVED"
    assert tampered["reason"] == (
        "skillforge_skill_not_approved_or_digest_mismatch"
    )
    assert tampered["verification_detail"] == "skill_digest_mismatch"
    assert tampered["agent_identity_authenticated"] is False

    name2, skills_root2, registry_path2 = make_skill(
        tmp_path / "second", name="empire-candidate-skill"
    )
    registry = json.loads(registry_path2.read_text(encoding="utf-8"))
    registry["approved_skills"][name2]["status"] = "candidate"
    registry_path2.write_text(json.dumps(registry), encoding="utf-8")
    candidate = resolve_specialist_disciplines(
        [f"skillforge:{name2}"],
        skills_root=skills_root2,
        trust_registry_path=registry_path2,
    )["specialists"][0]
    assert candidate["resolution_status"] == "NOT_RESOLVED"
    assert candidate["reason"] == "skillforge_skill_scope_not_advisory_only"

    missing = resolve_specialist_disciplines(
        ["skillforge:empire-missing-skill"],
        skills_root=skills_root,
        trust_registry_path=registry_path,
    )["specialists"][0]
    assert missing["resolution_status"] == "NOT_RESOLVED"
    assert missing["reason"] == "skillforge_skill_not_approved"


def test_resolver_rejects_invalid_inputs(tmp_path):
    with pytest.raises(ValueError, match="disciplines_must_be_a_sequence"):
        resolve_specialist_disciplines("worker:swarm_v6")
    with pytest.raises(ValueError, match="disciplines_required"):
        resolve_specialist_disciplines([])
    with pytest.raises(ValueError, match="duplicate_specialist_discipline"):
        resolve_specialist_disciplines(["worker:swarm_v6", "WORKER:swarm_v6"])
    with pytest.raises(ValueError, match="specialist_discipline_required"):
        resolve_specialist_disciplines(["   "])

    registry_missing = resolve_specialist_disciplines(
        ["skillforge:empire-evidence-verification"],
        trust_registry_path=tmp_path / "missing.json",
    )
    row = registry_missing["specialists"][0]
    assert row["resolution_status"] == "NOT_RESOLVED"
    assert row["reason"] == "skillforge_trust_registry_unavailable"


def test_planner_owner_resolution_remains_approval_gated_and_review_holds():
    task = make_task(specialist_disciplines=["worker:swarm_v6"])
    options = [
        make_option("opt-review", discipline="worker:swarm_v6"),
        make_option(
            "opt-risky",
            discipline="worker:swarm_v6",
            reversible=False,
            risk_score=0.5,
            expected_cost_cents=200,
            expected_value_cents=900,
        ),
    ]
    plan = owner_plan(task, options)
    assert plan["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert plan["specialist_resolution_source"] == "owners"
    assert plan["specialist_resolution_owner_records_verified"] == 1
    assert plan["specialist_availability_authenticated"] is False
    trace = plan["specialist_resolution_trace"]
    assert trace["resolved_count"] == 1
    assert trace["agent_identity_authenticated_count"] == 0
    assert trace["specialist_availability_authenticated"] is False
    step_resolution = plan["selected_plan"]["steps"][0][
        "specialist_resolution"
    ]
    assert step_resolution["status"] == (
        "RESOLVED_OWNER_DECLARED_EXECUTION_PLANE"
    )
    assert step_resolution["owner"] == "agent_tool_execution_plane"
    assert step_resolution["owner_record_verified"] is True
    assert step_resolution["authenticated"] is False
    assert step_resolution["agent_identity_authenticated"] is False
    assert step_resolution["execution_authority"] == "none"
    assert plan["execution_ready"] is False
    assert plan["execution_authority"] == "none"

    review = review_deliberative_plan(plan, evaluated_at=EVAL)
    assert review["review_state"] == "HOLD"
    assert "specialist_availability_authenticated" in review[
        "missing_criteria"
    ]
    assert (
        "specialist_resolution_owner_records_verified_but_agent_identity_"
        "unauthenticated"
    ) in review["known_unknowns"]
    assert (
        "specialist_resolution_is_caller_supplied_and_unauthenticated"
        not in review["known_unknowns"]
    )
    assert (
        "resolve_specialists_through_authenticated_agentos_or_skillforge_owner"
        in review["correction_actions"]
    )
    assert review["execution_ready"] is False


def test_planner_owner_resolution_holds_unresolved_and_rejects_ambiguity():
    discipline = "skillforge:does-not-exist"
    task = make_task(specialist_disciplines=[discipline])
    plan = owner_plan(task, [make_option(discipline=discipline)])
    assert plan["plan_state"] == "HELD"
    assert plan["selected_option_id"] is None
    blockers = plan["options"][0]["blockers"]
    assert f"specialist_not_resolved:{discipline}" in blockers
    assert f"requested_specialist_not_resolved:{discipline}" in blockers
    requested = plan["requested_specialist_resolution"][discipline]
    assert requested["status"] == "NOT_RESOLVED"
    assert requested["reason"] == (
        "owner_resolution_failed:skillforge_skill_not_approved"
    )
    assert requested["owner_record_verified"] is False

    with pytest.raises(ValueError, match="ambiguous_specialist_sources"):
        owner_plan(
            make_task(),
            [make_option()],
            available_specialists=[{
                "discipline": "acoustic analysis",
                "available": True,
                "owner": "skillforge:acoustic-analysis",
                "evidence_ref": "registry:skillforge:acoustic-analysis:v1",
            }],
        )
    with pytest.raises(ValueError, match="unsupported_specialist_source"):
        owner_plan(make_task(), [make_option()], specialist_source="agentos")


def _api_client():
    app = FastAPI()
    app.include_router(create_agi_control_router())
    return TestClient(app)


def test_specialist_resolution_and_owner_plan_api_fail_closed():
    client = _api_client()
    resolved = client.post(
        "/v1/agi-control/specialists/resolve/preview",
        json={"disciplines": ["worker:swarm_v6", "unknown discipline"]},
    )
    assert resolved.status_code == 200
    body = resolved.json()
    assert body["specialist_availability_authenticated"] is False
    assert body["execution_authority"] == "none"
    rows = {row["discipline"]: row for row in body["specialists"]}
    assert rows["worker:swarm_v6"]["resolution_status"] == "RESOLVED"
    assert rows["unknown discipline"]["resolution_status"] == "NOT_RESOLVED"

    invalid = client.post(
        "/v1/agi-control/specialists/resolve/preview",
        json={"disciplines": []},
    )
    assert invalid.status_code == 422

    task = make_task(specialist_disciplines=["worker:swarm_v6"])
    options = [make_option(discipline="worker:swarm_v6")]
    plan = client.post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": task,
            "options": options,
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
            "specialist_source": "owners",
        },
    )
    assert plan.status_code == 200
    plan_body = plan.json()
    assert plan_body["plan_state"] == "READY_FOR_INDEPENDENT_REVIEW"
    assert plan_body["specialist_resolution_source"] == "owners"
    assert plan_body["specialist_availability_authenticated"] is False
    assert plan_body["selected_plan"]["steps"][0]["specialist_resolution"][
        "owner_record_verified"
    ] is True

    ambiguous = client.post(
        "/v1/agi-control/plan/preview",
        json={
            "task_packet": task,
            "options": options,
            "granted_capabilities": ["evidence.read"],
            "evaluated_at": EVAL,
            "specialist_source": "owners",
            "available_specialists": [{
                "discipline": "worker:swarm_v6",
                "available": True,
                "owner": "caller",
                "evidence_ref": "caller:ref",
            }],
        },
    )
    assert ambiguous.status_code == 422
    assert ambiguous.json()["detail"] == "ambiguous_specialist_sources"
