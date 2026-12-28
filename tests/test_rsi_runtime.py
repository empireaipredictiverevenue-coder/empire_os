from empire_os.rsi_runtime import (
    RSIAdapters,
    RSIAdapterUnavailable,
    run_rsi_lifecycle,
    validate_rsi_adapters,
)


def adapters(*, isolation=True, receipts=True, independent=True, durable=True):
    counter = {"candidate": 0}

    def observe(baseline):
        return {"baseline_ref": baseline, "observation_ref": f"observation:{baseline}", "quality_signal": 0.6}

    def diagnose(objective, observation):
        return {"weakness": "low_quality", "objective": objective}

    def generate(objective, diagnosis, observation):
        counter["candidate"] += 1
        return {
            "artifact_ref": f"artifact:candidate-{counter['candidate']}",
            "candidate_scope": "adapter_candidate",
            "baseline_ref": observation["baseline_ref"],
            "observation_ref": observation["observation_ref"],
        }

    def experiment(candidate, observation):
        return {
            "isolation_verified": isolation,
            "baseline_ref": observation["baseline_ref"],
            "candidate_ref": candidate["artifact_ref"],
            "experiment_ref": f"experiment:{candidate['artifact_ref']}",
            "shadow_passed": True,
            "shadow_ref": f"shadow:{candidate['artifact_ref']}",
        }

    def evaluate(candidate, experiment_result):
        n = counter["candidate"]
        return {
            "cycle_id": f"cycle-{n}",
            "baseline_ref": experiment_result["baseline_ref"],
            "candidate_ref": candidate["artifact_ref"],
            "experiment_ref": experiment_result["experiment_ref"],
            "outcome_ref": f"outcome:{n}",
            "evaluation_ref": f"evaluation:{n}",
            "policy_review_ref": f"policy:{n}",
            "evaluator_ref": "independent-evaluator",
            "verified_outcome": True,
            "evaluation_passed": True,
            "policy_review_passed": True,
            "synthetic_only": False,
            "independent_evaluator": independent,
            "metrics": {
                "quality": {
                    "baseline": 0.6 + (n - 1) * 0.1,
                    "candidate": 0.7 + (n - 1) * 0.1,
                    "direction": "higher",
                }
            },
        }

    def verify(cycle):
        return receipts

    def retain(result):
        return {
            "learning_ref": f"learning:{result['cycle_id']}",
            "candidate_ref": result["candidate_ref"],
            "baseline_ref": result["baseline_ref"],
            "evaluation_ref": result["evidence"]["evaluation_ref"],
            "durable": durable,
            "verified": durable,
        }

    return RSIAdapters(
        observe=observe,
        diagnose=diagnose,
        generate_candidate=generate,
        run_isolated_experiment=experiment,
        evaluate_independently=evaluate,
        verify_receipts=verify,
        retain_learning=retain,
    )


def test_runtime_fails_closed_when_adapters_are_missing():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=None,
    )
    assert result["status"] == "BLOCKED"
    assert "required_rsi_adapters_unavailable" in result["blockers"]
    assert result["production_mutation_performed"] is False
    assert validate_rsi_adapters(None)["ready"] is False


def test_runtime_executes_two_verified_recursive_cycles():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=adapters(),
        max_cycles=2,
    )
    assert result["status"] == "PROPOSED_FOR_HUMAN_REVIEW"
    assert result["completed_cycles"] == 2
    assert result["cycles"][0]["baseline_ref"] == "artifact:baseline"
    assert result["cycles"][1]["baseline_ref"] == "artifact:candidate-1"
    assert result["next_cycle_baseline_ref"] == "artifact:candidate-2"
    assert len(result["learning_receipts"]) == 2
    assert result["production_mutation_performed"] is False
    assert result["execution_authority"] == "none"


def test_runtime_holds_when_isolation_is_not_verified():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=adapters(isolation=False),
    )
    assert result["status"] == "HELD"
    assert result["stop_reason"] == "isolated_experiment_not_verified"
    assert result["production_mutation_performed"] is False


def test_runtime_holds_when_receipts_are_not_verified():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=adapters(receipts=False),
    )
    assert result["status"] == "HELD"
    assert "trusted_evidence_receipts_unverified" in result["cycles"][0]["blockers"]


def test_runtime_requires_independent_evaluator():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=adapters(independent=False),
    )
    assert result["status"] == "HELD"
    assert result["stop_reason"] == "independent_evaluator_required"


def test_runtime_requires_verified_durable_learning_receipt():
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=adapters(durable=False),
    )
    assert result["status"] == "HELD"
    assert "durable_learning_receipt_not_verified" in result["cycles"][0]["blockers"]


def test_runtime_does_not_swallow_adapter_failures():
    broken = adapters()
    broken = RSIAdapters(
        observe=lambda _: (_ for _ in ()).throw(RuntimeError("private failure")),
        diagnose=broken.diagnose,
        generate_candidate=broken.generate_candidate,
        run_isolated_experiment=broken.run_isolated_experiment,
        evaluate_independently=broken.evaluate_independently,
        verify_receipts=broken.verify_receipts,
        retain_learning=broken.retain_learning,
    )
    try:
        run_rsi_lifecycle(
            objective="Improve audio scene understanding",
            baseline_ref="artifact:baseline",
            adapters=broken,
        )
    except RSIAdapterUnavailable as exc:
        assert str(exc) == "observe_adapter_failed"
    else:
        raise AssertionError("adapter failure must stop RSI")


def test_runtime_rejects_protected_candidate_scope_before_experiment():
    base = adapters()
    protected = RSIAdapters(
        observe=base.observe,
        diagnose=base.diagnose,
        generate_candidate=lambda *args: {
            "artifact_ref": "artifact:unsafe",
            "candidate_scope": "model_weights",
        },
        run_isolated_experiment=lambda *args: (_ for _ in ()).throw(
            AssertionError("protected scope must not be executed")
        ),
        evaluate_independently=base.evaluate_independently,
        verify_receipts=base.verify_receipts,
        retain_learning=base.retain_learning,
    )
    result = run_rsi_lifecycle(
        objective="Improve audio scene understanding",
        baseline_ref="artifact:baseline",
        adapters=protected,
    )
    assert result["status"] == "HELD"
    assert result["stop_reason"] == "candidate_scope_not_allowlisted"
