"""Read-only Solar market-intelligence workflow composed on the universal harness.

The catalogue workflow remains proposed. No run can start until its exact
catalogue version is explicitly activated. When activated, run state is
persisted through the tenant-bound canonical EmpireDB store. This adapter reads
first-party source-plan, market-registry and crawler-run evidence only; it does
not crawl the public web, mutate prospect records, send outreach, approve
buyers, request payments or recognise revenue.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Callable, Mapping
import uuid

from empire_os.founder_source_intelligence_api import build_solar_source_intelligence_snapshot
from empire_os.harness.runtime import WorkflowRun, WorkflowStateError

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_ID = "market-intelligence"


def _load_workflow(workflow_id: str, *, repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    catalog_path = repo_root / "config" / "workflow_catalog.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    rows = catalog.get("workflows") if isinstance(catalog, Mapping) else None
    if not isinstance(rows, list):
        raise ValueError("workflow catalogue is unavailable or malformed")
    matches = [row for row in rows if isinstance(row, Mapping) and row.get("id") == workflow_id]
    if len(matches) != 1:
        raise ValueError("workflow definition is missing or ambiguous")
    return dict(matches[0])


def _evidence(
    source_ref: str,
    source_type: str,
    authority: str,
    observation: str,
    *,
    epistemic_status: str = "observed",
    confidence: float = 1.0,
    limitations: list[str] | None = None,
) -> dict[str, Any]:
    return {
        "source_ref": source_ref,
        "source_type": source_type,
        "authority": authority,
        "observation": observation,
        "epistemic_status": epistemic_status,
        "confidence": confidence,
        "limitations": list(limitations or []),
        "retrieved_at": datetime.now(timezone.utc).isoformat(),
    }


class SolarMarketIntelligenceWorkflow:
    """Execute one governed Solar evidence workflow; no agent tool dispatch."""

    def __init__(
        self,
        *,
        repo_root: str | Path | None = None,
        workflow_loader: Callable[[str], Mapping[str, Any]] | None = None,
        source_snapshot: Callable[..., Mapping[str, Any]] = build_solar_source_intelligence_snapshot,
        store_factory: Callable[[], Any] | None = None,
        policy_authorizer: Callable[..., Mapping[str, Any]] | None = None,
    ) -> None:
        self.repo_root = Path(repo_root or REPO_ROOT)
        self._workflow_loader = workflow_loader or (
            lambda workflow_id: _load_workflow(workflow_id, repo_root=self.repo_root)
        )
        self._source_snapshot = source_snapshot
        self._store_factory = store_factory
        self._policy_authorizer = policy_authorizer

    def _store(self):
        if self._store_factory is not None:
            return self._store_factory()
        from empire_os.harness.empiredb_store import EmpireDbWorkflowRunStore
        return EmpireDbWorkflowRunStore.from_environment()

    def run(self, *, country: str = "GB", run_id: str | None = None) -> dict[str, Any]:
        code = str(country or "").strip().upper()
        if len(code) != 2 or not code.isalpha():
            raise ValueError("country must be a two-letter ISO-style code")
        workflow = self._workflow_loader(WORKFLOW_ID)
        inputs = {
            "market_question": (
                f"What first-party solar source evidence is currently observed in {code}, "
                "and what remains unverified?"
            ),
            "target_segment": "solar PV installers and related market participants",
            "geography": code,
            "time_horizon": "latest available source run; no forecast horizon assumed",
        }
        run = WorkflowRun(workflow, run_id or uuid.uuid4().hex, inputs)
        # Activation and WARDEN authorization both fail closed before source access.
        run.start()
        if self._policy_authorizer is None:
            raise WorkflowStateError("WARDEN policy authorization is unavailable")
        store = self._store()
        tenant_id = store.current_tenant_id()
        decision = self._policy_authorizer(
            tenant_id=tenant_id,
            purpose="solar_market_intelligence",
            workflow=workflow,
            inputs=inputs,
        )
        if (
            not isinstance(decision, Mapping)
            or decision.get("allowed") is not True
            or decision.get("tenant_id") != tenant_id
            or decision.get("purpose") != "solar_market_intelligence"
            or decision.get("authority") != "WARDEN"
            or not isinstance(decision.get("policy_ref"), str)
            or not decision.get("policy_ref").strip()
            or not isinstance(decision.get("decision_id"), str)
            or not decision.get("decision_id").strip()
        ):
            raise WorkflowStateError("WARDEN policy denied or returned an invalid decision")
        store.save_for_current_tenant(run)
        context: dict[str, Any] = {"policy_decision": dict(decision)}
        for step in workflow["steps"]:
            previous_updated_at = run.updated_at
            run.begin_step()
            store.save_for_current_tenant(
                run, expected_updated_at=previous_updated_at
            )
            try:
                output, evidence = self._execute_step(step["id"], code, run, context)
                previous_updated_at = run.updated_at
                run.complete_step(output=output, evidence=evidence)
                store.save_for_current_tenant(
                    run, expected_updated_at=previous_updated_at
                )
            except Exception as exc:
                if run.state.value == "running":
                    previous_updated_at = run.updated_at
                    run.fail(
                        f"{step['id']}:{type(exc).__name__}",
                        retryable=False,
                    )
                    store.save_for_current_tenant(
                        run, expected_updated_at=previous_updated_at
                    )
                raise
        return {
            "workflow_id": workflow["id"],
            "workflow_version": workflow["version"],
            "run": run.snapshot(),
            "summary": deepcopy(context.get("brief") or {}),
            "execution_authority": "internal_read_only_evidence_review",
            "outbound_sent": False,
            "payment_mutation": False,
            "recognized_revenue": False,
        }

    def _execute_step(
        self,
        step_id: str,
        country: str,
        run: WorkflowRun,
        context: dict[str, Any],
    ) -> tuple[dict[str, Any], list[dict[str, Any]]]:
        if step_id == "decompose":
            questions = [
                "Is a completed first-party Solar source run available?",
                "What candidate observations and run errors were recorded?",
                "Was an EmpireDB write explicitly recorded, or is the backend unknown/legacy?",
                "Which market, buyer, commercial and revenue claims remain unsupported?",
            ]
            policy = context.get("policy_decision") or {}
            return (
                {"research_questions": questions, "scope": country},
                [
                    _evidence(
                        f"internal://workflow-input/{run.run_id}",
                        "workflow_input",
                        "founder_scoped_request",
                        f"Solar source-evidence review scoped to country {country}.",
                        limitations=["Scope definition is not market evidence."],
                    ),
                    _evidence(
                        str(policy.get("policy_ref") or "internal://missing-policy-reference"),
                        "governance_policy_decision",
                        str(policy.get("authority") or "unknown_policy_authority"),
                        "Tenant-bound purpose authorization decision " + str(policy.get("decision_id")) + " allowed the read-only Solar market-intelligence workflow.",
                        limitations=["Authorization does not grant external contact, commercial approval or payment authority."],
                    ),
                ],
            )

        if step_id == "gather":
            snapshot = dict(self._source_snapshot(country, repo_root=self.repo_root))
            context["source_snapshot"] = snapshot
            proof = snapshot.get("latest_proof") or {}
            provenance = snapshot.get("source_provenance") or []
            evidence = []
            for item in provenance:
                if not isinstance(item, Mapping):
                    continue
                evidence.append(_evidence(
                    str(item.get("source_ref") or "internal://unknown"),
                    str(item.get("source_type") or "internal_source"),
                    str(item.get("authority") or "EmpireOS"),
                    (
                        f"Latest proof available={proof.get('available')}; "
                        f"completed={proof.get('completed')}; "
                        f"run_reported_candidates={proof.get('candidate_count')}; "
                        f"observed_events={proof.get('observed_event_count')}; "
                        f"errors={(proof.get('run_result') or {}).get('errors')}."
                    ),
                    confidence=1.0 if proof.get("completed") is True else 0.6,
                    limitations=[
                        "Crawler log observations are not independent buyer verification.",
                        "Registry counts are not market demand, market share or revenue.",
                    ],
                ))
            if not evidence:
                raise ValueError("Solar source snapshot has no provenance records")
            return (
                {
                    "country_code": country,
                    "market_anchor_count": snapshot.get("market_anchor_count"),
                    "source_plan": snapshot.get("source_plan"),
                    "latest_proof": proof,
                    "truth": snapshot.get("truth"),
                },
                evidence,
            )

        if step_id == "analyse":
            snapshot = context.get("source_snapshot")
            if not isinstance(snapshot, Mapping):
                raise WorkflowStateError("source evidence must be gathered before analysis")
            proof = snapshot.get("latest_proof") or {}
            result = proof.get("run_result") or {}
            analysis = {
                "selected_source": (snapshot.get("source_plan") or {}).get("selected_source"),
                "proof_available": proof.get("available") is True,
                "run_identity_verified": proof.get("run_identity_verified") is True,
                "proof_completed": proof.get("completed") is True,
                "run_reported_candidate_count": proof.get("candidate_count"),
                "observed_prospect_event_count": proof.get("observed_event_count"),
                "created_prospect_event_count": proof.get("created_count", 0),
                "matched_prospect_event_count": proof.get("matched_count", 0),
                "accepted_count": result.get("accepted"),
                "run_error_count": result.get("errors"),
                "canonical_write_observed": (
                    (snapshot.get("truth") or {}).get("canonical_write_observed") is True
                ),
                "canonical_match_observed": (
                    (snapshot.get("truth") or {}).get("canonical_match_observed") is True
                ),
                "commercial_outcome_observed": False,
                "recognized_revenue_observed": False,
            }
            context["analysis"] = analysis
            return (
                analysis,
                [_evidence(
                    f"internal://empire_os/crawler_runs/{analysis['selected_source'] or 'unknown'}/latest",
                    "derived_operational_evidence",
                    "EmpireOS source intelligence",
                    "Analysis is limited to the recorded run, source selection and explicit truth flags.",
                    epistemic_status="inferred",
                    confidence=0.95,
                    limitations=[
                        "No buyer intent or buyer authority is inferred.",
                        "No TAM, ROI, market share, forecast or revenue is inferred.",
                    ],
                )],
            )

        if step_id == "validate":
            snapshot = context.get("source_snapshot")
            analysis = context.get("analysis")
            if not isinstance(snapshot, Mapping) or not isinstance(analysis, Mapping):
                raise WorkflowStateError("analysis is required before validation")
            proof = snapshot.get("latest_proof") or {}
            candidates = proof.get("candidates") or []
            truth = snapshot.get("truth") or {}
            run_result = proof.get("run_result") or {}
            candidate_count = proof.get("candidate_count")
            errors = run_result.get("errors")
            source_errors = run_result.get("sources_err")
            created_count = proof.get("created_count", 0)
            matched_count = proof.get("matched_count", 0)
            clean_run = (
                proof.get("available") is True
                and proof.get("run_identity_verified") is True
                and proof.get("completed") is True
                and isinstance(errors, int)
                and not isinstance(errors, bool)
                and errors == 0
                and isinstance(source_errors, int)
                and not isinstance(source_errors, bool)
                and source_errors == 0
            )
            checks = {
                "reported_candidate_count_matches_run_summary": (
                    proof.get("completed") is not True
                    or (
                        isinstance(candidate_count, int)
                        and not isinstance(candidate_count, bool)
                        and candidate_count >= 0
                        and candidate_count == run_result.get("candidates")
                    )
                ),
                "observed_event_count_matches_event_rows": (
                    proof.get("observed_event_count") == len(candidates)
                ),
                "created_and_matched_counts_do_not_exceed_observed_events": (
                    isinstance(created_count, int)
                    and not isinstance(created_count, bool)
                    and isinstance(matched_count, int)
                    and not isinstance(matched_count, bool)
                    and created_count >= 0
                    and matched_count >= 0
                    and created_count + matched_count <= proof.get("observed_event_count", -1)
                ),
                "verified_source_proof_requires_completed_clean_run": (
                    truth.get("verified_source_proof") is not True
                    or (
                        clean_run
                        and isinstance(candidate_count, int)
                        and not isinstance(candidate_count, bool)
                        and candidate_count >= 0
                    )
                ),
                "canonical_write_requires_empiredb_created_event": (
                    truth.get("canonical_write_observed") is not True
                    or (
                        clean_run
                        and proof.get("dry_run") is False
                        and str(proof.get("canonical_backend") or "").lower() == "empiredb"
                        and isinstance(created_count, int)
                        and not isinstance(created_count, bool)
                        and isinstance(run_result.get("accepted"), int)
                    and not isinstance(run_result.get("accepted"), bool)
                    and run_result.get("accepted", 0) >= created_count + matched_count
                    and created_count > 0
                    )
                ),
                "canonical_match_requires_empiredb_match_event": (
                    truth.get("canonical_match_observed") is not True
                    or (
                        clean_run
                        and proof.get("dry_run") is False
                        and str(proof.get("canonical_backend") or "").lower() == "empiredb"
                        and isinstance(matched_count, int)
                        and not isinstance(matched_count, bool)
                        and isinstance(run_result.get("accepted"), int)
                    and not isinstance(run_result.get("accepted"), bool)
                    and run_result.get("accepted", 0) >= created_count + matched_count
                    and matched_count > 0
                    )
                ),
                "policy_authorization_matches_tenant_and_purpose": (
                    context.get("policy_decision", {}).get("allowed") is True
                    and context.get("policy_decision", {}).get("purpose") == "solar_market_intelligence"
                    and context.get("policy_decision", {}).get("tenant_id") is not None
                    and context.get("policy_decision", {}).get("authority") == "WARDEN"
                    and bool(context.get("policy_decision", {}).get("policy_ref"))
                    and bool(context.get("policy_decision", {}).get("decision_id"))
                ),
                "commercial_outcome_not_inferred": (
                    truth.get("commercial_outcome_observed") is False
                ),
                "revenue_not_recognized": (
                    truth.get("recognized_revenue_observed") is False
                    and snapshot.get("actual_revenue") is False
                ),
                "no_outbound_or_payment_authority": (
                    snapshot.get("execution_authority") == "none"
                    and snapshot.get("outbound_sent") is False
                    and snapshot.get("payment_mutation") is False
                ),
            }
            validation = {"passed": all(checks.values()), "checks": checks}
            context["validation"] = validation
            if not validation["passed"]:
                raise WorkflowStateError("Solar source evidence failed truth-boundary validation")
            return (
                validation,
                [_evidence(
                    f"internal://empire_os/solar-validation/{run.run_id}",
                    "deterministic_validation",
                    "EmpireOS workflow verifier",
                    "All source-count, canonical-write and commercial-truth invariants passed.",
                    epistemic_status="observed",
                    confidence=1.0,
                    limitations=["Validation covers this bounded snapshot only."],
                )],
            )

        if step_id == "brief":
            snapshot = context.get("source_snapshot") or {}
            analysis = context.get("analysis") or {}
            validation = context.get("validation") or {}
            proof = snapshot.get("latest_proof") or {}
            brief = {
                "title": f"Solar source intelligence — {country}",
                "selected_source": analysis.get("selected_source"),
                "run_identity_verified": analysis.get("run_identity_verified") is True,
                "latest_run_state": (
                    "unavailable" if not analysis.get("proof_available") else
                    "unverified" if not analysis.get("run_identity_verified") else
                    "completed" if analysis.get("proof_completed") else "incomplete"
                ),
                "run_identity_verified": analysis.get("run_identity_verified") is True,
                "run_reported_candidate_count": analysis.get("run_reported_candidate_count"),
                "observed_prospect_event_count": analysis.get("observed_prospect_event_count"),
                "created_prospect_event_count": analysis.get("created_prospect_event_count", 0),
                "matched_prospect_event_count": analysis.get("matched_prospect_event_count", 0),
                "accepted_count": analysis.get("accepted_count"),
                "run_error_count": analysis.get("run_error_count"),
                "canonical_write_observed": analysis.get("canonical_write_observed") is True,
                "canonical_match_observed": analysis.get("canonical_match_observed") is True,
                "market_anchor_count": snapshot.get("market_anchor_count"),
                "validation_passed": validation.get("passed") is True,
                "policy_ref": (context.get("policy_decision") or {}).get("policy_ref"),
                "policy_decision_id": (context.get("policy_decision") or {}).get("decision_id"),
                "limitations": [
                    "Observed source candidates are not verified buyers or confirmed buyer intent.",
                    "Market anchors are not market size or demand estimates.",
                    "No commercial outcome, payment or revenue was observed by this workflow.",
                    "No external contact, approval, payment or publication occurred.",
                ],
                "run_started_at": run.created_at,
                "source_run_id": proof.get("run_id"),
                "source_run_started_at": proof.get("started_at"),
            }
            context["brief"] = brief
            return (
                brief,
                [_evidence(
                    f"internal://empire_os/workflow-runs/{run.run_id}/brief",
                    "workflow_output",
                    "EmpireOS governed workflow runtime",
                    "A bounded Solar source-evidence brief was produced from the recorded internal snapshot.",
                    epistemic_status="inferred",
                    confidence=0.95,
                    limitations=brief["limitations"],
                )],
            )

        raise WorkflowStateError(f"unsupported Solar market-intelligence step: {step_id}")
