"""Read existing original Cloud research evidence; never run/freeze a forecast.

The historical owner receipt pin authenticates local artifact identity, NOT an
independent model invocation or timestamp attestation. Those states stay held.
``original_root`` is internal dependency injection for original storage, never
customer input. Only the canonical root is accepted outside test fixtures.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
from typing import Any, Mapping

from empire_os import predictive_cloud_prospective_freeze as freeze
from empire_os import predictive_cloud_prospective_outcome_eval as outcome
from empire_os.data_brokerage_enterprise_feed import STATE, SCHEMA as SOURCE_SCHEMA
from empire_os.data_brokerage_enterprise_packaging import SNAPSHOT as VIEW_RECEIPT, SCHEMA as VIEW_SCHEMA
from empire_os.predictive_cloud_brokerage_research import (
    INDEX_PATH, _read_receipt, read_internal_brokerage_rows,
)
from empire_os.predictive_cloud_fabric import (
    ExecutionAuthority, FabricCapability, PredictiveCloudFabricContext, TenantContextSource,
)
from empire_os.predictive_cloud_temporal_research_pilot import (
    RELATIVE, _cloud_source, _validate_status_rows,
)
from empire_os.intelligence_forge_capsule import _canonical, _cloud_readiness

SCHEMA = "empire.intelligence_forge.predictive_evidence.v1"
ORIGINAL_ROOT = Path("/srv/empire_os")
# Original owner record: docs/predictive/BROKERAGE_TEMPORAL_RESEARCH_PILOT_20261118.md.
FREEZE_RECEIPT_SHA256 = "460624fd3c161b65592133bb5fe2f794cd3bc9a6ea9b46f3cf37b410f9b323f6"
VIEW = "uk_renewable_projects_active_stage_research"
_CAPABILITY = FabricCapability(
    name="intelligence_forge_original_research_observer",
    allowed_actions=frozenset({"read:original_predictive_research"}),
)
_PROOFS = {
    "SOURCE_VERIFIED": "fresh_original_foundry_and_cloud_bytes_with_exact_source_digest_binding",
    "MODEL_RUN_VERIFIED": "original_owner_authenticated_model_invocation_bound_to_source_model_and_score_digests",
    "PREDICTION_PROSPECTIVELY_FROZEN": "independent_pre_outcome_timestamp_custody_for_original_model_output",
    "OUTCOME_INDEPENDENTLY_OBSERVED": "independent_official_later_outcome_publication_and_observation_provenance",
    "CALIBRATION_VERIFIED": "original_model_owner_validation_of_independently_observed_nonzero_cohort",
    "CUSTOMER_VALUE_MEASURED": "consented_tenant_bound_observed_customer_result_and_economic_attribution",
}


def _require(condition: bool, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def _time(value: Any) -> datetime:
    _require(isinstance(value, str), "EVIDENCE_TIMESTAMP_REQUIRED")
    try:
        result = datetime.fromisoformat(value)
        _require(result.utcoffset() is not None, "EVIDENCE_TIMESTAMP_MUST_BE_AWARE")
        return result.astimezone(timezone.utc)
    except (TypeError, ValueError) as exc:
        raise ValueError("EVIDENCE_TIMESTAMP_INVALID") from exc


def _safe_path(root: Path, relative: Path) -> Path:
    _require(not relative.is_absolute() and ".." not in relative.parts,
             "ORIGINAL_ARTIFACT_PATH_INVALID")
    path = root
    for part in relative.parts:
        path = path / part
        _require(not path.is_symlink(), "ORIGINAL_ARTIFACT_SYMLINK_HELD")
    return path


def _private_bytes(root: Path, relative: Path, digest: str | None, limit: int) -> bytes:
    path = _safe_path(root, relative)
    _require(path.is_file() and path.stat().st_size <= limit,
             "ORIGINAL_ARTIFACT_MISSING_OR_OVERSIZE")
    # Unknown outcome receipts are checked for a stable read, never trusted as
    # attestations. Known freeze/model/score/label objects have historical pins.
    expected = digest if digest is not None else sha256(path.read_bytes()).hexdigest()
    return freeze._verified_private_file(path, expected, limit)


def _no_customer_scope(row: Mapping[str, Any]) -> None:
    _require(row.get("tenant_id") in (None, "empire_internal")
             and not any(row.get(k) is not None for k in (
                 "account_id", "customer_id", "buyer_id", "campaign_id")),
             "ORIGINAL_RESEARCH_TENANT_SCOPE_MISMATCH")


def _reject_caller_promotions(row: Mapping[str, Any], *, cloud: bool) -> None:
    """Caller metadata describes read-only health/source bytes, never proof grants.

    Reject unknown top-level fields rather than silently dropping a new claimed
    proof. Component summaries remain telemetry, but cannot carry authority or
    any of the six Forge proof states either.
    """
    source_fields = {
        "schema_version", "view", "status", "checks", "source_id", "view_sha256",
        "source_sha256", "source_url", "reason", "resale_rights_verified",
        "customer_delivery_authorized", "sales_authorized", "founder_release_required",
        "execution_authority", "tenant_id", "account_id", "customer_id", "buyer_id",
        "campaign_id",
    }
    cloud_fields = {
        "schema_version", "mode", "execution_authority", "generated_at", "components",
        "stale_components", "unavailable_components", "unknown_freshness_components",
        "future_untrusted_components", "organization", "component_count",
        "available_component_count", "fresh_component_count", "framework_operational",
        "runtime_all_sources_fresh", "commercial_prediction_authorized",
        "customer_forecast_verified", "original_frozen_forecast_registry_authenticated_by_status",
        "original_terminal_outcomes_authenticated_by_status", "outreach_sent_by_status",
        "payment_action_by_status", "revenue_recognized_by_status",
    }
    _require(isinstance(row, Mapping) and not set(row) - (cloud_fields if cloud else source_fields),
             "CALLER_UNRECOGNIZED_EVIDENCE_CLAIM_HOLD")

    def inspect(value: Any) -> None:
        if isinstance(value, Mapping):
            _no_customer_scope(value)
            for key, item in value.items():
                name = str(key).lower()
                if name == "execution_authority":
                    _require(item in (None, "none", "NONE"), "CALLER_EXECUTION_AUTHORITY_HOLD")
                elif (name.endswith(("_authorized", "_authenticated_by_status"))
                      or name in {state.lower() for state in _PROOFS}
                      or name in {"resale_rights_verified", "customer_forecast_verified",
                                  "model_invocation_verified", "model_executed_by_adapter",
                                  "customer_success", "customer_delivered", "outbound_sent",
                                  "outreach_sent_by_status", "payment_action_by_status",
                                  "revenue_recognized_by_status", "eligible_for_verified_memory"}):
                    _require(item is False or item is None or item == "HOLD",
                             "CALLER_UNPROVEN_PROMOTION_HOLD")
                elif name == "founder_release_required":
                    _require(item is True, "CALLER_RELEASE_GATE_HOLD")
                inspect(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                inspect(item)

    inspect(row)


def _inspect_existing_outcome(root: Path, frozen: dict, scores: list, model: dict,
                              now: datetime) -> dict:
    """Recompute an ALREADY committed research comparison; no owner writer calls."""
    path = _safe_path(root, outcome.EVIDENCE)
    _require(path.exists(), "NO_ORIGINAL_OUTCOME_RECEIPT")
    receipt = json.loads(_private_bytes(root, outcome.EVIDENCE, None, 25_000))
    _no_customer_scope(receipt)
    _require(receipt.get("schema") == outcome.SCHEMA
             and receipt.get("status") == "VERIFIED_PUBLISHER_STAGE_RESEARCH_PROSPECTIVE_OUTCOMES"
             and receipt.get("frozen_score_sha256") == frozen["score_object_sha256"]
             and receipt.get("customer_delivery_authorized") is False
             and receipt.get("production_model_training_authorized") is False
             and type(receipt.get("production_forecasts_produced")) is int
             and receipt["production_forecasts_produced"] == 0,
             "OUTCOME_RECEIPT_IDENTITY_OR_AUTHORITY_HOLD")
    digest = receipt.get("outcome_object_sha256")
    _require(isinstance(digest, str) and len(digest) == 64
             and all(c in "0123456789abcdef" for c in digest), "OUTCOME_DIGEST_INVALID")
    name = "repd_2026-11-13_q4_outcomes_" + digest + ".json"
    _require(receipt.get("outcome_object_filename") == name, "OUTCOME_PATH_NOT_PINNED")
    observed = json.loads(_private_bytes(root, freeze.FREEZE_DIR / name, digest, 65_000))
    _no_customer_scope(observed)
    _require(observed.get("schema") == outcome.SCHEMA
             and observed.get("status") == receipt["status"]
             and observed.get("publisher_release") == "Q4_2026"
             and observed.get("frozen_score_sha256") == frozen["score_object_sha256"]
             and observed.get("frozen_model_sha256") == frozen["model_object_sha256"]
             and observed.get("frozen_at") == frozen["frozen_at"]
             and observed.get("frozen_source_publisher_asof") == freeze.CUTOFF
             and all(observed.get(k) is False for k in (
                 "production_model_training_authorized", "customer_delivery_authorized",
                 "tenant_exposure_authorized", "outbound_sent",
                 "model_accuracy_approved_for_customer_products"))
             and observed.get("research_only") is True
             and type(observed.get("production_forecasts_produced")) is int
             and observed["production_forecasts_produced"] == 0,
             "OUTCOME_OBJECT_IDENTITY_OR_AUTHORITY_HOLD")
    _require(_time(frozen["frozen_at"]) < _time(observed["publisher_first_verified_at"])
             <= _time(observed["evaluated_at"]) <= _time(receipt["recorded_at"]) <= now,
             "OUTCOME_COMPARISON_TIME_LEAKAGE")
    source = _read_receipt(_safe_path(root, STATE), SOURCE_SCHEMA)["datasets"][outcome.DATASET]
    _no_customer_scope(source)
    _require(outcome._release_gate(source, frozen, now)
             == "OFFICIAL_NEW_Q4_EDITION_VERIFIED_BY_ORIGINAL_SOURCE",
             "OUTCOME_NOT_A_NEW_OFFICIAL_EDITION")
    _require(source["source_snapshot_sha256"] == receipt["source_snapshot_sha256"]
             == observed["normalized_brokerage_csv_sha256"]
             and source["source_url"] == observed["publisher_official_asset_url"]
             and source["last_success_at"] == observed["publisher_first_verified_at"],
             "OUTCOME_SOURCE_LINEAGE_MISMATCH")
    read_internal_brokerage_rows(root, outcome.DATASET, limit=1, now=now,
                                system_research_context=freeze.RESEARCH_CONTEXT)
    rows, _ = _cloud_source(root, outcome.DATASET)
    evidence = outcome._verify_official_q4_raw_source(root, source, rows)
    _require(evidence == observed.get("official_raw_publisher_source_evidence"),
             "OUTCOME_RAW_PUBLISHER_EVIDENCE_MISMATCH")
    states, _ = _validate_status_rows(
        rows, published=_time(source["last_success_at"]).date(), id_key="project_ref",
        stage_key="development_status", update_key="record_last_updated", technology_key="technology",
    )
    later = {sha256(("REPD:PROJECT:V1:" + key).encode()).hexdigest(): row["status"]
             for key, row in states.items()}
    metrics = outcome.compare_fixed_cohort(
        scores, later, expected_total=freeze.EXPECTED_ROWS,
        training_only_constant_rate=model["global_smoothed_rate"],
    )
    # Canonical serialization rejects NaN/Infinity and distinguishes bools,
    # zero counts, altered metrics and nested calibration-bin substitutions.
    _require(_canonical(metrics) == _canonical(observed.get("fixed_cohort_evaluation")),
             "OUTCOME_METRICS_DO_NOT_MATCH_ORIGINAL_RECOMPUTATION")
    return {"status": "RESEARCH_COMPARISON_RECOMPUTED_NOT_CALIBRATION_APPROVAL",
            "outcome_object_sha256": digest, "metrics": metrics}


def inspect_predictive_evidence(
    *, context: PredictiveCloudFabricContext, source: Mapping[str, Any],
    predictive_cloud_status: Mapping[str, Any], now: datetime,
    original_root: Path,
) -> dict[str, Any]:
    """Attach original research provenance; six independent proof states, no execution.

    Supplied metadata never serves as model confirmation. The reader uses the
    original APIs and actual bytes. Missing/corrupt/unavailable evidence HOLDs.
    """
    if (not isinstance(context, PredictiveCloudFabricContext)
            or context.authority is not ExecutionAuthority.OBSERVE
            or context.tenant_source is not TenantContextSource.SYSTEM
            or context.tenant_id != "empire_internal"
            or any(getattr(context, k) is not None for k in (
                "account_id", "opportunity_id", "buyer_id", "product_id", "campaign_id",
                "lead_id", "conversation_id"))
            or not _CAPABILITY.allows("read:original_predictive_research", context=context)):
        raise ValueError("internal unbound system-scope OBSERVE context required")
    if not isinstance(now, datetime) or now.utcoffset() is None:
        raise ValueError("timezone-aware observation time required")
    now = now.astimezone(timezone.utc)
    result: dict[str, Any] = {
        "schema_version": SCHEMA, "status": "HOLD", "scope": "empire_internal",
        "states": {key: "HOLD" for key in _PROOFS},
        "proof_requirements": list(_PROOFS.values()), "hold_reasons": [],
        "research_freeze": None, "research_outcome": None,
        "prediction": None, "prediction_accuracy": None,
        "execution_authority": "none", "data_writes": False,
        "model_executed_by_adapter": False, "customer_delivery_authorized": False,
        "calibration_verified": False, "eligible_for_verified_memory": False,
    }
    try:
        _reject_caller_promotions(source, cloud=False)
        _reject_caller_promotions(predictive_cloud_status, cloud=True)
        root = Path(original_root)
        _require(root == ORIGINAL_ROOT and not root.is_symlink()
                 and root.resolve() == ORIGINAL_ROOT, "NONCANONICAL_PREDICTIVE_ROOT")
        cloud = _cloud_readiness(predictive_cloud_status, now)
        _require(cloud["runtime_status"].startswith("STATUS_READABLE"),
                 "FRESH_CANONICAL_CLOUD_STATUS_REQUIRED")
        if cloud["runtime_status"].endswith("DEGRADED"):
            result["hold_reasons"].append("CLOUD_COMPONENT_FRESHNESS_DEGRADED")
        _require(source.get("status") == "INTERNAL_DATASET_BYTES_VERIFIED_RESALE_HELD"
                 and source.get("source_id") == outcome.DATASET and source.get("view") == VIEW,
                 "NO_ORIGINAL_FORECAST_ROUTE_FOR_CAPSULE_SOURCE")
        _no_customer_scope(source)
        # Check ancestors used by the existing readers as well as leaf files.
        for relative in (STATE, VIEW_RECEIPT, INDEX_PATH, INDEX_PATH.parent / "objects",
                         RELATIVE / "source_archives", RELATIVE / "label_objects"):
            _safe_path(root, relative)
        for relative, schema, collection, key in (
            (STATE, SOURCE_SCHEMA, "datasets", outcome.DATASET),
            (VIEW_RECEIPT, VIEW_SCHEMA, "views", VIEW),
        ):
            owner = _read_receipt(root / relative, schema)
            _no_customer_scope(owner)
            _no_customer_scope(owner[collection][key])
        for dataset, expected in ((VIEW, source["view_sha256"]),
                                  (outcome.DATASET, source["source_sha256"])):
            readback = read_internal_brokerage_rows(
                root, dataset, limit=1, now=now, system_research_context=freeze.RESEARCH_CONTEXT)
            _require(readback["dataset_sha256"] == expected
                     and readback["source_sha256"] == source["source_sha256"],
                     "CAPSULE_CLOUD_SOURCE_LINEAGE_MISMATCH")
        index = json.loads((root / INDEX_PATH).read_bytes())
        _no_customer_scope(index)
        for row in index["dataset_records"]:
            if row.get("dataset_id") in (VIEW, outcome.DATASET):
                _no_customer_scope(row)
        result["states"]["SOURCE_VERIFIED"] = "VERIFIED"
        result["proof_requirements"].remove(_PROOFS["SOURCE_VERIFIED"])
        raw = _private_bytes(root, freeze.RECEIPT, FREEZE_RECEIPT_SHA256, 25_000)
        frozen = json.loads(raw)
        verified = freeze.verify_frozen_cohort(root)
        _require(source["source_sha256"] == frozen["original_source_sha256"],
                 "CURRENT_SOURCE_DIFFERS_FROM_ORIGINAL_FROZEN_SOURCE")
        _require(_time(freeze.CUTOFF + "T00:00:00+00:00") < _time(frozen["frozen_at"]) <= now,
                 "FROZEN_RESEARCH_TIME_LEAKAGE")
        # The pinned receipt binds the original historical labels, too. Check
        # actual feature/label ordering; never fit/train or generate new scores.
        label_digest = frozen["original_private_label_ledger_sha256"]
        labels = _private_bytes(root, RELATIVE / "label_objects" /
                                ("repd_published_stage_" + label_digest + ".jsonl"),
                                label_digest, freeze.MAX_LABEL_BYTES)
        training = [json.loads(line) for line in labels.splitlines()]
        _require(len(training) == frozen["original_label_count"] and all(
            row.get("label_is_publisher_change_not_business_outcome") is True
            and row.get("training_admission_allowed") is False
            and _time(row["features_available_after_publisher_edition"] + "T00:00:00+00:00")
            < _time(row["label_available_after_publisher_edition"] + "T00:00:00+00:00")
            <= _time(freeze.CUTOFF + "T00:00:00+00:00") for row in training),
            "ORIGINAL_TRAINING_LINEAGE_OR_TIME_LEAKAGE")
        result["research_freeze"] = {
            "status": "ORIGINAL_RESEARCH_ARTIFACT_INTEGRITY_VERIFIED",
            "receipt_sha256": sha256(raw).hexdigest(),
            "source_sha256": frozen["original_source_sha256"],
            "model_object_sha256": verified["model_object_sha256"],
            "score_object_sha256": verified["score_object_sha256"],
            "label_object_sha256": label_digest,
            "claimed_frozen_at": frozen["frozen_at"], "publisher_asof": freeze.CUTOFF,
            "research_scored_projects": verified["research_scored_projects"],
            "recorded_time_order_checked": True, "independent_timestamp_verified": False,
            "model_invocation_verified": False, "production_forecasts_produced": 0,
        }
        scores = [json.loads(line) for line in _private_bytes(
            root, freeze.FREEZE_DIR / frozen["score_object_filename"],
            frozen["score_object_sha256"], freeze.MAX_SCORE_BYTES).splitlines()]
        model = json.loads(_private_bytes(root, freeze.FREEZE_DIR / frozen["model_object_filename"],
                                          frozen["model_object_sha256"], freeze.MAX_MODEL_BYTES))
        result["research_outcome"] = _inspect_existing_outcome(root, frozen, scores, model, now)
    except (OSError, ValueError, TypeError, KeyError, AttributeError) as exc:
        # No arbitrary exception text/paths/rows are copied to the capsule.
        reason = str(exc)
        result["hold_reasons"].append(reason if isinstance(exc, ValueError)
                                      and reason.isupper() and " " not in reason
                                      else "ORIGINAL_EVIDENCE_UNAVAILABLE_OR_MALFORMED")
    result["hold_reasons"].extend([
        "ORIGINAL_MODEL_INVOCATION_NOT_ATTESTED", "INDEPENDENT_PROSPECTIVE_CUSTODY_NOT_ATTESTED",
        "RESEARCH_SCORES_NOT_VALIDATED_PRODUCTION_FORECASTS",
    ])
    return result
