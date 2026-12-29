import unittest

from empire_os.agentos_evidence_adapter import (
    AgentOSWorkEvidenceError,
    read_agentos_completed_work_evidence,
)


def completed_work():
    return {
        "id": "work_123",
        "status": "DONE",
        "tenant_id": "tenant_a",
        "plan_id": "plan_1",
        "step_id": "step_1",
        "target_component": "agent_tool_execution_plane",
        "action": "build_candidate",
        "result_evidence_refs": ["evidence:one"],
        "intelligence_request": {
            "execution_plane": {
                "base_branch": "integration",
                "allowed_paths": ["empire_os"],
                "required_tests": ["tests/test_one.py"],
            },
        },
        "result": {
            "adapter": "agent_tool_execution_plane",
            "execution_authority": "none",
            "external_execution_performed": False,
            "dispatch": {
                "status": "CANDIDATE_GATE_PASSED",
                "execution_authority": "none",
                "external_send": False,
                "payment_action": False,
                "revenue_recognition": False,
                "production_deploy": False,
                "verification_plan": {"pytest_targets": ["tests/test_one.py"]},
                "worker_result": {"proposal_branch": "candidate/one"},
                "proposal_gate": {
                    "proposal_branch": "candidate/one",
                    "candidate_gate_passed": True,
                    "awaiting_promptfoo": False,
                    "candidate_verification": {
                        "proposal_branch": "candidate/one",
                        "base_branch": "integration",
                        "passed": True,
                        "production_mutation": False,
                        "production_merge": False,
                        "production_deploy": False,
                        "execution_authority": "none",
                        "proposal_commit": "a" * 40,
                        "changed_paths": ["empire_os/new_module.py"],
                        "rejected_paths": [],
                        "checks": [{
                            "kind": "pytest",
                            "targets": ["tests/test_one.py"],
                            "returncode": 0,
                        }],
                    },
                },
            },
        },
    }


class AgentOSEvidenceAdapterTests(unittest.TestCase):
    def call_adapter(self, work=None, **overrides):
        args = {
            "work_id": "work_123",
            "expected_tenant_id": "tenant_a",
            "expected_proposal_branch": "candidate/one",
            "expected_base_branch": "integration",
            "expected_allowed_paths": ["empire_os"],
            "expected_required_tests": ["tests/test_one.py"],
            "reader": lambda _root, _work_id: work or completed_work(),
        }
        args.update(overrides)
        return read_agentos_completed_work_evidence("/repo", **args)

    def test_candidate_gate_readback_never_authenticates_or_approves(self):
        result = self.call_adapter()
        self.assertEqual(result["status"], "UNAUTHENTICATED_CANDIDATE_READBACK")
        self.assertTrue(result["trust"]["queue_done_record_read"])
        self.assertTrue(result["trust"]["candidate_gate_reported_passed"])
        self.assertFalse(result["trust"]["candidate_gate_authenticity_verified"])
        self.assertFalse(result["trust"]["worker_identity_verified"])
        self.assertFalse(result["trust"]["warden_authorization_verified"])
        self.assertFalse(result["trust"]["founder_release_verified"])
        self.assertFalse(result["trust"]["production_promotion_allowed"])
        self.assertFalse(result["trust"]["learning_acceptance_allowed"])
        self.assertEqual(result["execution_authority"], "none")

    def test_rejects_tenant_mismatch(self):
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "tenant_binding_mismatch"):
            self.call_adapter(expected_tenant_id="tenant_b")

    def test_rejects_non_done_work(self):
        work = completed_work()
        work["status"] = "RUNNING"
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "canonical_done_work_required"):
            self.call_adapter(work=work)

    def test_rejects_branch_mismatch(self):
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "proposal_branch_binding_mismatch"):
            self.call_adapter(expected_proposal_branch="candidate/two")

    def test_rejects_test_binding_mismatch(self):
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "required_tests_request_binding_mismatch"):
            self.call_adapter(expected_required_tests=["tests/test_two.py"])

    def test_rejects_allowed_path_request_mismatch(self):
        work = completed_work()
        work["intelligence_request"]["execution_plane"]["allowed_paths"] = ["tests"]
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "allowed_paths_binding_mismatch"):
            self.call_adapter(work=work)

    def test_rejects_path_escape(self):
        work = completed_work()
        work["result"]["dispatch"]["proposal_gate"]["candidate_verification"]["changed_paths"] = [
            "../outside.py"
        ]
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "candidate_changed_path_outside_scope"):
            self.call_adapter(work=work)

    def test_rejects_absolute_path(self):
        work = completed_work()
        work["result"]["dispatch"]["proposal_gate"]["candidate_verification"]["changed_paths"] = [
            "/outside/file.py"
        ]
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "candidate_changed_path_outside_scope"):
            self.call_adapter(work=work)

    def test_rejects_failed_gate(self):
        work = completed_work()
        work["result"]["dispatch"]["proposal_gate"]["candidate_gate_passed"] = False
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "candidate_gate_not_passed"):
            self.call_adapter(work=work)

    def test_rejects_production_side_effect_claim(self):
        work = completed_work()
        work["result"]["dispatch"]["production_deploy"] = True
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "production_deploy_must_be_false"):
            self.call_adapter(work=work)

    def test_rejects_missing_test_execution(self):
        work = completed_work()
        work["result"]["dispatch"]["proposal_gate"]["candidate_verification"]["checks"] = []
        with self.assertRaisesRegex(AgentOSWorkEvidenceError, "single_pytest_check_required"):
            self.call_adapter(work=work)


if __name__ == "__main__":
    unittest.main()
