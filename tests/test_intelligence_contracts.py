import json
from pathlib import Path

import pytest

from empire_os.intelligence.contracts import (
    ContractValidationError, HarnessSpec, WorkflowSpec,
    load_harness_catalog, load_workflow_catalog, validate_catalogs,
)

ROOT = Path(__file__).resolve().parents[1]


def test_initial_catalogs_load_and_cross_reference():
    harnesses = load_harness_catalog(ROOT / "config/intelligence/harness_catalog.json")
    workflows = load_workflow_catalog(ROOT / "config/intelligence/workflow_catalog.json")
    assert len(harnesses) == 6
    assert len(workflows) == 9
    validate_catalogs(harnesses, workflows)


def test_workflow_rejects_unknown_next_step():
    payload = {
        "id": "bad-flow", "version": "1.0.0", "title": "Bad flow",
        "objective": "Test invalid transition", "owner_agent_ids": ["engineering-agent"],
        "harness_refs": ["software-engineering"], "trigger": "test",
        "steps": [{"id": "start", "action": "Do work", "success_criteria": "Done",
                   "on_failure": "stop", "next_step": "missing"}],
        "output_contract": "result", "evaluation_metrics": ["quality"],
        "human_approval_required": True,
    }
    with pytest.raises(ContractValidationError, match="unknown next_step"):
        WorkflowSpec.from_dict(payload)


def test_harness_rejects_unsupported_status():
    payload = {
        "id": "bad", "version": "1", "title": "Bad", "domain": "test",
        "owner": "test", "status": "running", "scope": "test",
        "methods": ["test"], "workflow_refs": [],
        "evaluation_metrics": ["quality"], "approval_gates": [],
    }
    with pytest.raises(ContractValidationError, match="unsupported harness status"):
        HarnessSpec.from_dict(payload)


def test_catalog_rejects_unknown_harness_reference(tmp_path):
    catalog = {"workflows": [{
        "id": "orphan", "version": "1", "title": "Orphan", "objective": "test",
        "owner_agent_ids": ["engineering-agent"], "harness_refs": ["missing-harness"],
        "trigger": "test",
        "steps": [{"id": "start", "action": "work", "success_criteria": "done",
                   "on_failure": "stop"}],
        "output_contract": "result", "evaluation_metrics": ["quality"],
        "human_approval_required": True,
    }]}
    path = tmp_path / "workflow.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    workflows = load_workflow_catalog(path)
    harnesses = (HarnessSpec(
        id="known", version="1", title="Known", domain="test", owner="test",
        status="draft", scope="test", methods=("test",), workflow_refs=(),
        evaluation_metrics=("quality",), approval_gates=(),
    ),)
    with pytest.raises(ContractValidationError, match="unknown harnesses"):
        validate_catalogs(harnesses, workflows)
