"""Evidence-only Predictive Cloud V3 forecast preview and registry API."""
from __future__ import annotations

from datetime import date
import hashlib
from pathlib import Path
from typing import Any, Protocol

from fastapi import APIRouter, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field

from empire_os.predictive_calibration import (
    ForecastActualEvidence,
    review_forecast_calibration,
)
from empire_os.predictive_materializer import materialize_daily_actuals
from empire_os.predictive_registry import ForecastRegistryRecord
from empire_os.predictive_cloud_gateway_attestation import VerifiedPrincipal


class ObservedActualRequest(BaseModel):
    observed_date: str
    value: float = Field(ge=0)
    source: str


class ForecastPreviewRequest(BaseModel):
    metric: str
    horizon_days: int = Field(ge=1, le=365)
    points: list[ObservedActualRequest]


class ForecastCalibrationRequest(BaseModel):
    preview: ForecastPreviewRequest
    actual_observed_date: str
    actual_value: float = Field(ge=0)
    actual_source: str


class ForecastRegisterRequest(BaseModel):
    forecast_key: str
    model_name: str
    model_version: str
    dimension_key: str = "global"
    preview: ForecastPreviewRequest
    evidence: dict[str, Any] = Field(default_factory=dict)


class AppBuilderRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=4000)
    name: str = Field(min_length=2, max_length=80)
    app_id: str = Field(min_length=2, max_length=48)


class PredictiveRegistryRepository(Protocol):
    def record(self, item: ForecastRegistryRecord):
        ...

    def list_forecasts(self, *, limit: int):
        ...


def _execution_request_exists(root: Path, request_id: str) -> bool:
    intake = root / "runtime/execution_plane/coder_plan_intake" / f"{request_id}.json"
    if intake.is_file():
        return True
    requests = root / "runtime/execution_plane/requests"
    if not requests.is_dir():
        return False
    for receipt in requests.glob("*/*.json"):
        payload = __import__("json").loads(receipt.read_text(encoding="utf-8"))
        if (payload.get("request", {}).get("request_id") == request_id
                or payload.get("job_id") == request_id):
            return True
    return False


def _dispatch_private_app_proposal(spec, *, request_id: str):
    """Send a validated private app proposal through the existing adapter."""
    from empire_os.predictive_cloud_app_builder import build_private_app_proposal

    return build_private_app_proposal(
        spec,
        repo_root=Path(__file__).resolve().parents[1],
        request_id=request_id,
    )


def create_predictive_router(
    repository: PredictiveRegistryRepository | None = None,
    *, app_builder_verifier=None, app_builder_dispatch=None,
    approval_artifact: str | Path | None = None,
) -> APIRouter:
    if app_builder_dispatch is None:
        app_builder_dispatch = _dispatch_private_app_proposal
    if approval_artifact is None:
        approval_artifact = (
            Path(__file__).resolve().parents[1]
            / "docs/evidence/PREDICTIVE_CLOUD_LOVABLE_CAPABILITY_SCOPE_20261206.md"
        )
    router = APIRouter(
        prefix="/v1/predictive",
        tags=["predictive-cloud"],
    )

    def materialize(req: ForecastPreviewRequest):
        rows = [
            {
                "snapshot_date": point.observed_date,
                "actual_value": point.value,
                "source": point.source,
            }
            for point in req.points
        ]
        try:
            return materialize_daily_actuals(
                metric=req.metric,
                rows=rows,
                value_field="actual_value",
                date_field="snapshot_date",
                horizon_days=req.horizon_days,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    @router.get("/health")
    def health():
        return {
            "mode": "OBSERVE",
            "execution_authority": "none",
            "write_authority": (
                "forecast_registry_only"
                if repository is not None
                else "none"
            ),
            "synthetic_data_allowed": False,
            "registry_available": repository is not None,
            "commercial_execution": False,
        }

    @router.post("/forecast/preview")
    def forecast_preview(req: ForecastPreviewRequest):
        result = materialize(req)
        return {
            "mode": "OBSERVE",
            "execution_authority": "none",
            "write_authority": "none",
            "synthetic_data_allowed": False,
            "materialization": result.as_dict(),
        }

    @router.post("/forecast/calibration/preview")
    def forecast_calibration_preview(req: ForecastCalibrationRequest):
        result = materialize(req.preview)
        try:
            actual = ForecastActualEvidence(
                metric=req.preview.metric,
                observed_date=date.fromisoformat(req.actual_observed_date),
                actual_value=req.actual_value,
                source=req.actual_source,
            )
            review = review_forecast_calibration(
                materialization=result,
                actual=actual,
            )
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {
            "mode": "OBSERVE",
            "execution_authority": "none",
            "write_authority": "none",
            "synthetic_data_allowed": False,
            "forecast_mutation": False,
            "model_weight_mutation": False,
            "commercial_execution": False,
            "accounting_mutation": False,
            "creates_actual_revenue": False,
            "calibration": review.as_dict(),
        }

    @router.post("/forecast/register")
    def forecast_register(req: ForecastRegisterRequest):
        if repository is None:
            raise HTTPException(
                status_code=503,
                detail="predictive_registry_not_activated",
            )
        result = materialize(req.preview)
        item = ForecastRegistryRecord(
            forecast_key=req.forecast_key,
            model_name=req.model_name,
            model_version=req.model_version,
            dimension_key=req.dimension_key,
            forecast=result.forecast,
            evidence=dict(req.evidence),
        )
        try:
            item.validate()
            stored = repository.record(item)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        status = str(stored.get("status") or "").strip()
        if status not in {"recorded", "existing"}:
            raise HTTPException(
                status_code=502,
                detail="predictive_registry_invalid_repository_result",
            )
        return {
            "mode": "OBSERVE",
            "status": status,
            "forecast_id": stored.get("forecast_id"),
            "execution_authority": "none",
            "commercial_execution": False,
            "forecast": result.forecast.as_dict(),
        }

    @router.get("/forecasts")
    def forecasts(limit: int = Query(default=100, ge=1, le=500)):
        if repository is None:
            raise HTTPException(
                status_code=503,
                detail="predictive_registry_not_activated",
            )
        rows = list(repository.list_forecasts(limit=limit))
        return {
            "mode": "OBSERVE",
            "read_only": True,
            "execution_authority": "none",
            "count": len(rows),
            "items": [dict(row) for row in rows],
        }

    @router.post("/apps/build")
    def build_app(req: AppBuilderRequest, request: Request,
                  idempotency_key: str | None = Header(default=None, alias="Idempotency-Key")):
        # Authentication remains deliberately opt-in. The hub's default
        # router has no verifier and always returns 503.
        if app_builder_verifier is None or approval_artifact is None:
            raise HTTPException(503, "app_builder_dependencies_unavailable")
        token = request.headers.get("X-Empire-Data-Session")
        if not token:
            raise HTTPException(401, "founder_session_required")
        try:
            principal = app_builder_verifier.verify(token)
        except PermissionError:
            raise HTTPException(403, "founder_entitlement_revoked") from None
        except Exception:
            raise HTTPException(401, "invalid_founder_session") from None
        if (not isinstance(principal, VerifiedPrincipal)
                or principal.source != "empireos_trusted_gateway"
                or principal.audience != "empire-data-cloud"
                or principal.issuer != "empire-os"
                or principal.scopes != frozenset({"predictive_cloud:app_builder"})
                or principal.membership_checked is not True
                or not isinstance(principal.actor_id, str) or not principal.actor_id):
            raise HTTPException(403, "app_builder_scope_required")
        path = Path(approval_artifact)
        try:
            if path.is_symlink() or not path.is_file():
                raise ValueError
            approval = path.read_text(encoding="utf-8")
            digest = hashlib.sha256(approval.encode("utf-8")).hexdigest()
            exact = '"i auth and wewasnt building a dashboard we was build lovabel capabilities into preditive cloud"'
            if (path.name != "PREDICTIVE_CLOUD_LOVABLE_CAPABILITY_SCOPE_20261206.md"
                    or digest != "f3e16d12b040c0c8b0b26057ac735d4f414b63875cb2cea87ea9421817676737"
                    or "# Predictive Cloud prompt-to-application scope approval — 2026-12-06" not in approval
                    or exact not in approval):
                raise ValueError
        except (OSError, UnicodeError, ValueError):
            raise HTTPException(403, "founder_approval_artifact_invalid") from None
        if (not isinstance(idempotency_key, str) or not 1 <= len(idempotency_key) <= 128
                or any(ord(c) < 33 or ord(c) > 126 for c in idempotency_key)):
            raise HTTPException(400, "valid_idempotency_key_required")
        from empire_os.predictive_cloud_app_builder import app_spec_from_brief
        source_ref = "founder_approval:docs/evidence/PREDICTIVE_CLOUD_LOVABLE_CAPABILITY_SCOPE_20261206.md"
        try:
            spec = app_spec_from_brief(
                req.prompt, app_id=req.app_id, name=req.name,
                source_ref=source_ref, evidence_refs=(source_ref,),
                claim_verification_complete=True,
                repo_root=Path(__file__).resolve().parents[1],
            )
        except (ValueError, TypeError, OSError):
            raise HTTPException(422, "invalid_prompt_or_app_spec") from None
        request_id = "predictive-cloud-app-" + hashlib.sha256(
            (principal.tenant_id + ":" + idempotency_key).encode("utf-8")
        ).hexdigest()[:40]
        # Reuse the Execution Plane's durable request identity. A prior
        # receipt for this ID is authoritative and is never dispatched again.
        try:
            if _execution_request_exists(Path(__file__).resolve().parents[1], request_id):
                return {"request_id": request_id, "app_id": spec.app_id,
                        "status": "EXISTS", "private_only": True,
                        "execution_authority": "none"}
        except (OSError, ValueError, AttributeError, TypeError):
            raise HTTPException(503, "execution_plane_identity_unavailable") from None
        try:
            if callable(app_builder_dispatch):
                dispatch = app_builder_dispatch
            else:
                raise TypeError("Execution Plane dispatcher unavailable")
            result = dispatch(spec, request_id=request_id)
        except Exception:
            raise HTTPException(503, "execution_plane_dispatch_unavailable") from None
        if not isinstance(result, dict):
            raise HTTPException(503, "execution_plane_dispatch_invalid_result")
        return {"request_id": request_id, "app_id": spec.app_id,
                "status": result.get("result", result).get("status", "UNKNOWN")
                if isinstance(result.get("result", result), dict) else "UNKNOWN",
                "private_only": True, "execution_authority": "none"}

    return router
