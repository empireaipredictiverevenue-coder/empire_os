"""Regression tests for SyntheticAgent anti-repetition execution gating."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from empire_os.synthetic_agents import SyntheticAgent


class _ProbeAgent(SyntheticAgent):
    def __init__(self, memory_path):
        self.context = SimpleNamespace(cycle=0, last_result=None)
        self._memory_path = Path(memory_path)
        self._skills_path = self._memory_path.with_name("skills.jsonl")
        self._memory_limit = 10
        self._anti_rep_window = 3
        self._skills_limit = 5
        self.role = "probe"
        self.act_calls = 0
        self.learn_calls = 0
        self.recorded_success = None

    def observe(self):
        return {}

    def reason(self, state):
        return json.dumps({"action": "publish_draft", "target": "same-target"})

    def act(self, decision):
        self.act_calls += 1
        return {"summary": "action executed", "ok": True}

    def learn(self, state, decision, result):
        self.learn_calls += 1
        return {"examples": []}

    def _log(self, msg, level="INFO"):
        pass

    def _record_outcome(self, action, decision, result, success):
        self.recorded_success = success


class SyntheticAgentAntiRepetitionTests(unittest.TestCase):
    def _seed_failure(self, agent, decision):
        signature = SyntheticAgent._action_signature("publish_draft", decision)
        agent._memory_path.write_text(
            json.dumps({"sig": signature, "success": False, "cycle": 1}) + "\\n",
            encoding="utf-8",
        )

    def test_repeated_failed_action_is_blocked_before_act(self):
        with tempfile.TemporaryDirectory() as tmp:
            memory = Path(tmp) / "memory.jsonl"
            agent = _ProbeAgent(memory)
            decision = agent.reason({})
            self._seed_failure(agent, decision)

            result = agent.tick()

            self.assertTrue(result["skipped_duplicate"])
            self.assertEqual(agent.act_calls, 0)
            self.assertEqual(agent.learn_calls, 0)
            self.assertFalse(agent.recorded_success)

    def test_non_repeated_action_still_executes_and_learns(self):
        with tempfile.TemporaryDirectory() as tmp:
            agent = _ProbeAgent(Path(tmp) / "memory.jsonl")

            result = agent.tick()

            self.assertFalse(result["skipped_duplicate"])
            self.assertEqual(agent.act_calls, 1)
            self.assertEqual(agent.learn_calls, 1)
            self.assertTrue(agent.recorded_success)


if __name__ == "__main__":
    unittest.main()
