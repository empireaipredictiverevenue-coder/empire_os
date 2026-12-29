"""Tests for governed harness contracts and workflow state transitions."""
import json
from pathlib import Path
import pytest
from empire_os.harness import ContractError, WorkflowRun, WorkflowStateError, validate_harness, validate_workflow
from empire_os.harness.contracts import validate_agent_workflow_map
from empire_os.harness.runtime import evaluate_metrics, learning_candidate


def sample_workflow():
    return {"id": "test.workflow", "version": "1.0.0", "status": "active",
        "owner_agent": "test-agent", "objective": "Complete a verifiable research task",
        "risk": "low", "inputs": ["question"],
        "steps": [
            {"id": "research", "action": "gather evidence", "side_effect": "read"},
            {"id": "publish", "action": "publish externally", "side_effect": "external",
             "requires_approval": True}],
        "acceptance_criteria": ["Evidence-backed result"],
        "failure_policy": {"retry_limit": 1, "escalate_after": 1}}



def sample_evidence(source_ref):
    return {
        "source_ref": source_ref,
        "source_type": "test_fixture",
        "retrieved_at": "2026-12-29T00:00:00+00:00",
        "authority": "synthetic test fixture",
        "observation": "Deterministic evidence used only by automated tests.",
        "epistemic_status": "observed",
        "confidence": 1.0,
        "limitations": ["Synthetic fixture; not real-world evidence."],
    }

@pytest.mark.parametrize("status", ["proposed", "verified", "retired"])
def test_non_active_workflow_versions_cannot_start(status):
    workflow = sample_workflow()
    workflow["status"] = status
    run = WorkflowRun(workflow, f"run-inactive-{status}")
    with pytest.raises(WorkflowStateError, match="workflow must be active"):
        run.start()
    assert run.state.value == "pending"


def test_workflow_deactivation_blocks_further_step_progress():
    run = WorkflowRun(sample_workflow(), "run-deactivated")
    run.start()
    run.workflow["status"] = "retired"
    with pytest.raises(WorkflowStateError, match="workflow must be active"):
        run.begin_step()


def test_workflow_rejects_external_side_effect_without_approval():
    workflow = sample_workflow()
    workflow["steps"][1]["requires_approval"] = False
    with pytest.raises(ContractError):
        validate_workflow(workflow)


def test_workflow_requires_evidence_before_step_completion():
    run = WorkflowRun(sample_workflow(), "run-1")
    run.start()
    run.begin_step()
    with pytest.raises(WorkflowStateError):
        run.complete_step()
    run.complete_step(evidence=[sample_evidence("source-1")])
    assert run.state.value == "running"


def test_external_step_blocks_until_approval():
    run = WorkflowRun(sample_workflow(), "run-2")
    run.start()
    run.begin_step()
    run.complete_step(evidence=[sample_evidence("source-1")])
    assert run.begin_step()["status"] == "approval_required"
    run.approve("publish", "owner", "Approved for test")
    run.begin_step()
    run.complete_step(evidence=[sample_evidence("publication-record")])
    assert run.state.value == "completed"


def test_workflow_completion_rejects_evidence_without_source_lineage():
    run = WorkflowRun(sample_workflow(), "run-no-lineage")
    run.start()
    run.begin_step()
    incomplete = sample_evidence("source-1")
    incomplete.pop("authority")
    with pytest.raises(ValueError, match="source_ref, source_type, authority and observation"):
        run.complete_step(evidence=[incomplete])


@pytest.mark.parametrize("field, value, message", [
    ("confidence", True, "confidence must be a finite number"),
    ("confidence", 1.5, "confidence must be a finite number"),
    ("epistemic_status", "guess", "epistemic_status is invalid"),
    ("epistemic_status", [], "epistemic_status is invalid"),
    ("retrieved_at", "not-a-date", "retrieved_at must be an ISO-8601 timestamp"),
    ("limitations", [""], "limitations must be a list of non-empty strings"),
])
def test_workflow_completion_rejects_invalid_evidence_metadata(field, value, message):
    run = WorkflowRun(sample_workflow(), "run-invalid-evidence")
    run.start()
    run.begin_step()
    record = sample_evidence("source-1")
    record[field] = value
    with pytest.raises(ValueError, match=message):
        run.complete_step(evidence=[record])


def test_workflow_snapshot_rejects_evidence_provenance_tampering():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-evidence-provenance")
    run.start()
    run.begin_step()
    run.complete_step(evidence=[sample_evidence("source-1")])
    snapshot = run.snapshot()
    snapshot["evidence"]["research"][0]["provenance"]["step_id"] = "publish"
    with pytest.raises(ValueError, match="provenance does not match"):
        WorkflowRun.from_snapshot(workflow, snapshot)


def test_workflow_completion_stamps_immutable_execution_provenance():
    run = WorkflowRun(sample_workflow(), "run-evidence-stamp")
    run.start()
    run.begin_step()
    record = sample_evidence("source-1")
    record["provenance"] = {"run_id": "forged"}
    run.complete_step(evidence=[record])
    provenance = run.evidence["research"][0]["provenance"]
    assert provenance["run_id"] == "run-evidence-stamp"
    assert provenance["workflow_id"] == "test.workflow"
    assert provenance["workflow_version"] == "1.0.0"
    assert provenance["step_id"] == "research"
    assert provenance["agent_id"] == "test-agent"
    assert provenance["recorded_at"]

def test_metric_evaluation_fails_on_missing_or_out_of_range_values():
    result = evaluate_metrics({"accuracy": 0.91, "latency_ms": 900},
        {"accuracy": {"min": 0.9}, "latency_ms": {"max": 500}})
    assert result["passed"] is False
    assert result["checks"]["accuracy"]["passed"] is True
    assert result["checks"]["latency_ms"]["passed"] is False


def test_learning_candidate_is_review_only():
    candidate = learning_candidate("run-3", "workflow", "Step order improved",
        ["eval-12"], "Promote workflow v2")
    assert candidate["status"] == "pending_review"
    assert "owner_approval" in candidate["promotion_requires"]


def test_repository_harness_and_workflow_catalogs_are_consistent():
    root = Path(__file__).resolve().parents[1]
    harness_catalog = json.loads((root / "config/harness_catalog.json").read_text())
    workflow_catalog = json.loads((root / "config/workflow_catalog.json").read_text())
    workflow_ids = {item["id"] for item in workflow_catalog["workflows"]}
    known_agents = set(json.loads((root / "config/agent_registry.json").read_text())["agents"])
    for harness in harness_catalog["harnesses"]:
        validate_harness(harness)
        assert set(harness["workflow_refs"]) <= workflow_ids
    for workflow in workflow_catalog["workflows"]:
        validate_workflow(workflow)
        assert workflow["owner_agent"] in known_agents


def test_all_registered_agents_have_provisional_workflow_assignments():
    root = Path(__file__).resolve().parents[1]
    registry = json.loads((root / "config/agent_registry.json").read_text())
    mapping = json.loads((root / "config/agent_workflow_map.json").read_text())
    harness_catalog = json.loads((root / "config/harness_catalog.json").read_text())
    workflow_catalog = json.loads((root / "config/workflow_catalog.json").read_text())
    validate_agent_workflow_map(mapping, set(registry["agents"]))
    workflow_ids = {item["id"] for item in workflow_catalog["workflows"]}
    harness_ids = {item["id"] for item in harness_catalog["harnesses"]}
    for assignment in mapping["assignments"].values():
        assert assignment["primary_workflow"] in workflow_ids
        assert set(assignment["harnesses"]) <= harness_ids


def test_gtm_harness_is_composed_into_existing_agent_map():
    import json
    from pathlib import Path
    from empire_os.harness.contracts import validate_agent_workflow_map

    root = Path(__file__).resolve().parents[1]
    mapping = json.loads((root / "config/agent_workflow_map.json").read_text())
    registry = json.loads((root / "config/agent_registry.json").read_text())
    validate_agent_workflow_map(mapping, set(registry["agents"]))
    for agent_id in ("growth-agent", "marketing-agent", "sales-agent",
                     "funnel-agent", "conversion-agent", "traffic-agent",
                     "finance-agent", "predictive-agent", "business-agent",
                     "copywriting-agent"):
        assert "gtm-engineering" in mapping["assignments"][agent_id]["harnesses"]



def test_workflow_run_snapshot_round_trip_preserves_inputs_and_approval_state():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-round-trip", {"question": "test"})
    run.start()
    run.begin_step()
    run.complete_step(output={"finding_count": 2}, evidence=[sample_evidence("source-1")])
    assert run.outputs["research"] == {"finding_count": 2}
    assert run.begin_step()["status"] == "approval_required"

    restored = WorkflowRun.from_snapshot(workflow, run.snapshot())
    assert restored.snapshot() == run.snapshot()
    assert restored.outputs["research"] == {"finding_count": 2}
    restored.approve("publish", "owner", "Approved after restore")
    assert restored.state.value == "running"
    assert restored.inputs == {"question": "test"}


def test_workflow_run_rejects_outputs_for_incomplete_or_unknown_steps():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-invalid-output")
    snapshot = run.snapshot()
    snapshot["outputs"] = {"publish": {"result": "not completed"}}
    with pytest.raises(ValueError, match="outputs"):
        WorkflowRun.from_snapshot(workflow, snapshot)


def test_workflow_run_snapshot_rejects_wrong_workflow_version():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-version-check")
    snapshot = run.snapshot()
    snapshot["workflow_version"] = "0.0.0"
    with pytest.raises(ValueError, match="workflow_version"):
        WorkflowRun.from_snapshot(workflow, snapshot)


@pytest.mark.parametrize("mutate, message", [
    (lambda snapshot: snapshot.update(step_index=1), "completed-step prefix"),
    (lambda snapshot: snapshot.update(evidence={"research": "not-a-list"}), "evidence must exist only for completed steps"),
    (lambda snapshot: (snapshot.update(step_index=1), snapshot["step_states"].update(research="completed"), snapshot.update(approvals={"publish": {"approved": True}})), "approval record is invalid"),
    (lambda snapshot: snapshot.update(state="failed"), "failed snapshot must identify"),
])
def test_workflow_snapshot_rejects_inconsistent_or_malformed_state(mutate, message):
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-adversarial-snapshot")
    snapshot = run.snapshot()
    mutate(snapshot)
    with pytest.raises(ValueError, match=message):
        WorkflowRun.from_snapshot(workflow, snapshot)


@pytest.mark.parametrize("field, value, message", [
    ("run_id", None, "run_id is required"),
    ("step_states", {"research": [] , "publish": "pending"}, "step_states do not match"),
])
def test_workflow_snapshot_rejects_malformed_identity_and_state_types(field, value, message):
    workflow = sample_workflow()
    snapshot = WorkflowRun(workflow, "run-malformed-snapshot").snapshot()
    snapshot[field] = value
    with pytest.raises(ValueError, match=message):
        WorkflowRun.from_snapshot(workflow, snapshot)

@pytest.mark.parametrize("field, value, message", [
    ("step_states", {"research": "pending", "publish": "running"}, "progressed steps beyond step_index"),
    ("evidence", {"research": [{"ref": "unearned"}]}, "evidence must exist only for completed steps"),
    ("outputs", {"research": {}}, "outputs must exist for every completed workflow step"),
    ("failure", {"reason": "", "retryable": "yes", "at": "2026-12-29T00:00:00+00:00"}, "failure record is invalid"),
])
def test_workflow_snapshot_rejects_orphaned_or_impossible_records(field, value, message):
    workflow = sample_workflow()
    snapshot = WorkflowRun(workflow, "run-orphan-record").snapshot()
    snapshot[field] = value
    with pytest.raises(ValueError, match=message):
        WorkflowRun.from_snapshot(workflow, snapshot)


@pytest.mark.parametrize("field, value, message", [
    ("step_states", [["research", "pending"], ["publish", "pending"]], "step_states must be an object"),
    ("created_at", "yesterday", "created_at must be an ISO-8601 timestamp"),
])
def test_workflow_snapshot_rejects_noncanonical_containers_and_timestamps(field, value, message):
    workflow = sample_workflow()
    snapshot = WorkflowRun(workflow, "run-invalid-container").snapshot()
    snapshot[field] = value
    with pytest.raises(ValueError, match=message):
        WorkflowRun.from_snapshot(workflow, snapshot)


def test_workflow_run_rejects_non_string_run_id_and_non_mapping_inputs():
    workflow = sample_workflow()
    with pytest.raises(ValueError, match="run_id is required"):
        WorkflowRun(workflow, 123)
    with pytest.raises(TypeError, match="inputs must be a mapping"):
        WorkflowRun(workflow, "run-invalid-inputs", ["not", "a", "mapping"])

def test_workflow_snapshot_rejects_approval_for_future_step():
    workflow = sample_workflow()
    snapshot = WorkflowRun(workflow, "run-future-approval").snapshot()
    snapshot["approvals"] = {"publish": {"approved": True, "approver": "owner", "reason": "ok", "at": "2026-12-29T00:00:00+00:00"}}
    with pytest.raises(ValueError, match="future step"):
        WorkflowRun.from_snapshot(workflow, snapshot)

def test_workflow_snapshot_rejects_approval_on_unprotected_step():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-invalid-approval")
    snapshot = run.snapshot()
    snapshot["approvals"] = {"research": {"approved": True, "approver": "owner", "reason": "ok", "at": "2026-12-29T00:00:00+00:00"}}
    with pytest.raises(ValueError, match="without an approval gate"):
        WorkflowRun.from_snapshot(workflow, snapshot)



class FakeWorkflowDbCursor:
    def __init__(self, row=None, rowcount=1):
        self.row = row
        self.rowcount = rowcount
        self.sql = None
        self.params = None
        self.closed = False

    def execute(self, sql, params):
        self.sql = sql
        self.params = params

    def fetchone(self):
        return self.row

    def close(self):
        self.closed = True


class FakeWorkflowDbConnection:
    def __init__(self, row=None, rowcount=1):
        self.fake_cursor = FakeWorkflowDbCursor(row=row, rowcount=rowcount)
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self.fake_cursor

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_postgres_workflow_store_saves_tenant_scoped_snapshot():
    import json
    from empire_os.harness import PostgresWorkflowRunStore

    workflow = sample_workflow()
    run = WorkflowRun(workflow, "persist-1", {"question": "value"})
    run.start()
    connection = FakeWorkflowDbConnection()
    store = PostgresWorkflowRunStore(lambda: connection)

    store.save("tenant-a", run)

    cursor = connection.fake_cursor
    assert "ON CONFLICT (tenant_id, run_id)" in cursor.sql
    assert "snapshot" in cursor.sql and "::jsonb" in cursor.sql
    assert cursor.params[0:5] == (
        "tenant-a", "persist-1", workflow["id"], workflow["version"], "running"
    )
    assert json.loads(cursor.params[5])["inputs"] == {"question": "value"}
    assert connection.committed and not connection.rolled_back and connection.closed


def test_postgres_workflow_store_loads_only_within_requested_tenant():
    import json
    from empire_os.harness import PostgresWorkflowRunStore

    workflow = sample_workflow()
    original = WorkflowRun(workflow, "persist-2", {"question": "tenant data"})
    original.start()
    connection = FakeWorkflowDbConnection(row=(json.dumps(original.snapshot()),))
    store = PostgresWorkflowRunStore(lambda: connection)

    restored = store.load("tenant-b", "persist-2", workflow)

    assert restored is not None
    assert restored.snapshot() == original.snapshot()
    assert "WHERE tenant_id = %s AND run_id = %s" in connection.fake_cursor.sql
    assert connection.fake_cursor.params == ("tenant-b", "persist-2")
    assert connection.closed


def test_postgres_workflow_store_requires_tenant_before_database_access():
    from empire_os.harness import PostgresWorkflowRunStore

    called = []
    store = PostgresWorkflowRunStore(lambda: called.append(True))
    with pytest.raises(ValueError, match="tenant_id"):
        store.load("", "persist-3", sample_workflow())
    assert called == []


def test_postgres_workflow_store_rejects_run_id_reuse_for_another_workflow():
    from empire_os.harness import PostgresWorkflowRunStore, WorkflowRunPersistenceError

    run = WorkflowRun(sample_workflow(), "persist-4")
    connection = FakeWorkflowDbConnection(rowcount=0)
    store = PostgresWorkflowRunStore(lambda: connection)

    with pytest.raises(WorkflowRunPersistenceError, match="stale workflow update"):
        store.save("tenant-a", run)
    assert connection.rolled_back and connection.closed


def test_postgres_workflow_store_rejects_unsafe_table_identifier():
    from empire_os.harness import PostgresWorkflowRunStore

    with pytest.raises(ValueError, match="safe SQL identifier"):
        PostgresWorkflowRunStore(lambda: None, "runs; DROP TABLE si_tenant")


def test_postgres_workflow_store_updates_only_with_expected_timestamp():
    from empire_os.harness import PostgresWorkflowRunStore

    run = WorkflowRun(sample_workflow(), "persist-5")
    connection = FakeWorkflowDbConnection(rowcount=1)
    expected = "2026-12-29T12:00:00+00:00"
    store = PostgresWorkflowRunStore(lambda: connection)

    store.save("tenant-a", run, expected_updated_at=expected)

    assert "stored.updated_at = %s::timestamptz" in connection.fake_cursor.sql
    assert connection.fake_cursor.params[-1] == expected
    assert connection.committed and not connection.rolled_back


def test_postgres_workflow_store_initial_insert_does_not_claim_existing_version():
    from empire_os.harness import PostgresWorkflowRunStore, WorkflowRunPersistenceError

    run = WorkflowRun(sample_workflow(), "persist-6")
    connection = FakeWorkflowDbConnection(rowcount=0)
    store = PostgresWorkflowRunStore(lambda: connection)

    with pytest.raises(WorkflowRunPersistenceError, match="stale workflow update"):
        store.save("tenant-a", run)
    assert connection.rolled_back


def test_explicit_approval_gate_applies_to_write_steps_and_survives_restore():
    workflow = sample_workflow()
    workflow["steps"][1]["side_effect"] = "write"
    run = WorkflowRun(workflow, "run-write-approval")
    run.start()
    run.begin_step()
    run.complete_step(evidence=[sample_evidence("source-1")])

    blocked = run.begin_step()
    assert blocked["status"] == "approval_required"
    restored = WorkflowRun.from_snapshot(workflow, blocked["run"])
    restored.approve("publish", "owner", "Approved write operation")

    approved_snapshot = restored.snapshot()
    restored = WorkflowRun.from_snapshot(workflow, approved_snapshot)
    assert restored.begin_step()["status"] == "ready"


def test_workflow_rejects_non_boolean_explicit_approval_flag():
    workflow = sample_workflow()
    workflow["steps"][0]["requires_approval"] = "false"
    with pytest.raises(ContractError, match="requires_approval must be boolean"):
        validate_workflow(workflow)


def test_workflow_failure_rejects_invalid_reason_and_retryable_type():
    run = WorkflowRun(sample_workflow(), "run-invalid-failure")
    run.start()
    with pytest.raises(ValueError, match="failure reason is required"):
        run.fail("", retryable=False)

    with pytest.raises(TypeError, match="retryable must be a boolean"):
        run.fail("worker failed", retryable="false")


def test_valid_workflow_failure_snapshot_restores():
    workflow = sample_workflow()
    run = WorkflowRun(workflow, "run-failure-round-trip")
    run.start()
    run.begin_step()
    run.fail("source unavailable", retryable=True)

    restored = WorkflowRun.from_snapshot(workflow, run.snapshot())
    assert restored.state.value == "failed"
    assert restored.failure["reason"] == "source unavailable"
    assert restored.failure["retryable"] is True


def test_workflow_step_cannot_be_started_twice_without_completion():
    run = WorkflowRun(sample_workflow(), "run-duplicate-begin")
    run.start()
    first = run.begin_step()
    assert first["status"] == "ready"
    snapshot_before = run.snapshot()

    with pytest.raises(WorkflowStateError, match="already running"):
        run.begin_step()

    assert run.snapshot() == snapshot_before


def test_platform_architecture_preserves_approved_frontier_and_product_composition():
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    harness_catalog = json.loads((root / "config/harness_catalog.json").read_text())
    workflow_catalog = json.loads((root / "config/workflow_catalog.json").read_text())

    result = validate_platform_architecture(
        architecture,
        known_harness_ids={item["id"] for item in harness_catalog["harnesses"]},
        known_workflow_ids={item["id"] for item in workflow_catalog["workflows"]},
    )

    assert result["implementation_status"] == "proposed"
    assert result["canonical_stack"]["platform_substrate"] == "Predictive Cloud Fabric"
    assert result["shared_platform"]["id"] == "predictive-cloud-fabric"
    assert len(result["shared_platform"]["existing_assets"]) >= 10
    assert result["shared_platform"]["inventory_scope"]["commit_sha"] == "df76a9cad78241c07b087f26368502aeb818466b"
    assert result["canonical_stack"]["canonical_architecture_source"]["integration_status"] == "not_present_on_harness_pr_branch"
    assert len(result["shared_platform"]["frontier_systems"]) == 12
    assert result["shared_platform"]["reality_states"] == [
        "observed", "predicted", "simulated", "target"
    ]
    assert len(result["shared_platform"]["node_lifecycle"]) == 10
    assert {item["id"] for item in result["product_profiles"]} == {
        "smb-autonomous-business", "enterprise-intelligence-platform"
    }
    assert all(item["operator_product"] == "GHOST" for item in result["product_profiles"])
    smb = next(item for item in result["product_profiles"] if item["id"] == "smb-autonomous-business")
    assert smb["legacy_agent_reference"]["status"] == "legacy_limited_not_active_operator"
    assert result["cognitive_architecture_source"]["strategic_layers"] == 10
    assert result["cognitive_architecture_source"]["cognitive_stages"] == 19
    solar = result["vertical_portfolios"][0]
    assert solar["runtime_status"] == "not_integrated"
    assert "gtm-engineering" in solar["harness_refs"]
    assert "buyer-matching" in solar["workflow_refs"]


def test_platform_architecture_rejects_missing_frontier_system():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["shared_platform"]["frontier_systems"].pop()
    with pytest.raises(ContractError, match="all 12 approved frontier systems"):
        validate_platform_architecture(broken)


def test_platform_architecture_rejects_reality_state_collapse():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["shared_platform"]["reality_states"] = ["observed", "actual"]
    with pytest.raises(ContractError, match="reality_states"):
        validate_platform_architecture(broken)


def test_platform_architecture_rejects_unknown_solar_workflow_reference():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["vertical_portfolios"][0]["workflow_refs"].append("invented-solar-workflow")
    known = {item["id"] for item in json.loads(
        (root / "config/workflow_catalog.json").read_text()
    )["workflows"]}
    with pytest.raises(ContractError, match="unknown workflow references"):
        validate_platform_architecture(broken, known_workflow_ids=known)


def test_platform_architecture_rejects_missing_enterprise_controls():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    enterprise = next(
        item for item in broken["product_profiles"]
        if item["id"] == "enterprise-intelligence-platform"
    )
    enterprise["controls"].remove("abac")
    with pytest.raises(ContractError, match="Enterprise profile is missing"):
        validate_platform_architecture(broken)


def test_platform_architecture_never_claims_unverified_runtime_activation():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["implementation_status"] = "active"
    with pytest.raises(ContractError, match="must not claim platform implementation is live"):
        validate_platform_architecture(broken)


def test_platform_architecture_rejects_parallel_platform_identity():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["shared_platform"]["id"] = "new-independent-platform"
    with pytest.raises(ContractError, match="canonical Predictive Cloud Fabric"):
        validate_platform_architecture(broken)


def test_platform_architecture_rejects_unverified_cross_branch_asset_presence():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    broken["shared_platform"]["existing_assets"][0]["availability_on_harness_pr_branch"] = "present"
    with pytest.raises(ContractError, match="cross-branch existing asset provenance"):
        validate_platform_architecture(broken)


def test_platform_architecture_rejects_legacy_business_agent_as_operator():
    from copy import deepcopy
    from empire_os.harness.platform import validate_platform_architecture

    root = Path(__file__).resolve().parents[1]
    architecture = json.loads((root / "config/platform_architecture.json").read_text())
    broken = deepcopy(architecture)
    smb = next(item for item in broken["product_profiles"] if item["id"] == "smb-autonomous-business")
    smb["operator_product"] = "business-agent"
    with pytest.raises(ContractError, match="approved GHOST operator"):
        validate_platform_architecture(broken)
