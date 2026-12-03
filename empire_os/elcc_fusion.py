"""ELCC internal evidence fusion adapter; no new engine, service or model.

Original spatial runtime, Data Foundry integrity reader and (when installed)
original Forge compiler remain authoritative. No worktree import fallback.
"""
from __future__ import annotations

import json
import hashlib
import io
import zipfile
import zlib
import os
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

from empire_os.data_brokerage_enterprise_packaging import (
    VIEWS as ORIGINAL_PRODUCT_VIEWS, inspect_foundry_view_integrity,
)
from empire_os.spatial_physical_runtime import build_spatial_physical_runtime

DATASET_ROOT = Path("/home/ubuntu/empire_research/enterprise_data_packs_20261118")
VIEWS = {
    "uk_healthcare_territory_coverage": "UK",
    "uk_renewable_projects_active_stage_research": "UK",
    "us_disaster_territory_activity_sample": "US",
    "us_fda_regulatory_enforcement_landscape": "US",
}
MAX_RECEIPT = 2_000_000


def _read(root, relative):
    p = root / relative
    if p.resolve(strict=True) != p:
        raise ValueError("UNSAFE_RECEIPT")
    fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        st = os.fstat(f.fileno())
        if not stat.S_ISREG(st.st_mode) or st.st_size > MAX_RECEIPT:
            raise ValueError("UNSAFE_RECEIPT")
        raw = f.read(MAX_RECEIPT + 1)
    if len(raw) > MAX_RECEIPT:
        raise ValueError("OVERSIZE_RECEIPT")
    obj = json.loads(raw)
    if not isinstance(obj, dict):
        raise ValueError("INVALID_RECEIPT")
    return obj


def _spatial(root, now):
    # Bound the original reader's input size before calling its own projection.
    runtime = root / "runtime"
    total = 0
    count = 0
    for p in (runtime / "revenue_strike").glob("*.json"):
        st = p.lstat()
        count += 1
        total += st.st_size
        if (not stat.S_ISREG(st.st_mode) or p.resolve(strict=True) != p
                or count > 128 or total > 8_000_000):
            raise ValueError("SPATIAL_INPUT_HELD")
    p = runtime / "feedback/satellite_damage.jsonl"
    if p.exists() or p.is_symlink():
        if p.resolve(strict=True) != p or not p.is_file() or p.stat().st_size > MAX_RECEIPT:
            raise ValueError("SPATIAL_INPUT_HELD")
    x = build_spatial_physical_runtime(root)
    if (x.get("schema_version") != "empire.spatial-physical-runtime.v1"
            or x.get("execution_authority") != "none"
            or x.get("mode") != "OBSERVE" or x.get("unknown_stays_unknown") is not True):
        raise ValueError("SPATIAL_AUTHORITY_HELD")
    dates = []
    for row in x.get("physical_rows", []):
        if row.get("phenomenon") != "storm_exposure":
            continue
        t = datetime.fromisoformat(row["observed_at"].replace("Z","+00:00"))
        if t.utcoffset() is None or t > now + timedelta(minutes=1):
            raise ValueError("SPATIAL_CLOCK_HELD")
        dates.append(t)
    historical = sum(t < now - timedelta(hours=24) for t in dates)
    current = len(dates) - historical
    # Original projection does not establish independent real imagery proof.
    return {"status": "ORIGINAL_SPATIAL_REVIEWED",
            "historical_storm_observations": historical,
            "recent_owner_storm_observations": current,
            "satellite_imagery_state": "HELD_NO_REAL_IMAGERY" if
                x.get("source_state",{}).get("satellite_real_imagery") is False
                else "HELD_IMAGERY_NOT_INDEPENDENTLY_ATTESTED",
            "volumetric_evidence_verified": False,
            "property_damage_proven": False,
            "observation_is_not_prediction": True,
            "source_freshness_threshold_hours": 24}


def _forge_api():
    from empire_os.intelligence_forge_capsule import (
        compile_foundry_capsule, compile_verified_group_counts, verify_capsule_receipt,
    )
    from empire_os.predictive_cloud_fabric import (
        PredictiveCloudFabricContext, TenantContextSource, ExecutionAuthority,
    )
    return (compile_foundry_capsule, compile_verified_group_counts, verify_capsule_receipt,
            PredictiveCloudFabricContext, TenantContextSource, ExecutionAuthority)


def _commercial_binding(name, dataset_root, bundle_state, cost_catalog, result):
    """Verify the existing private Brokerage product package; never release it."""
    spec = ORIGINAL_PRODUCT_VIEWS[name]
    sku = spec["sku"]
    held = {"sku": sku, "status": "HELD_PRIVATE_BUNDLE",
            "catalogue_identity": "NOT_VERIFIED",
            "customer_delivery_authorized": False, "sales_authorized": False,
            "revenue_verified": False}
    try:
        if (bundle_state.get("schema") != "empire.data_brokerage.private_research_bundles.v1"
                or bundle_state.get("owner") != "ORIGINAL_DATA_BROKERAGE_SOURCE_MINING"
                or bundle_state.get("execution_authority") != "internal_research_only"
                or bundle_state.get("customer_delivery_authorized") is not False
                or bundle_state.get("automated_sales") is not False):
            raise ValueError("BUNDLE_OWNER_AUTHORITY_HELD")
        if result.get("forge_state") != "ORIGINAL_CAPSULE_GROUP_COUNTS_VERIFIED":
            raise ValueError("FORGE_EVIDENCE_HELD")
        row = bundle_state["bundles"][name]
        count = result["verified_view_rows"]
        path = Path(dataset_root) / "internal_bundles" / (sku + "_private_research.zip")
        if (row.get("status") != "PRIVATE_RESEARCH_BUNDLE_VERIFIED"
                or row.get("sku") != sku or row.get("bundle_format_version") != "V2"
                or row.get("archive_path") != str(path)
                or row.get("row_count") != count
                or type(row.get("row_count")) is not int
                or any(row.get(k) != result[k] for k in ("source_sha256", "view_sha256"))
                or any(row.get(k) is not False for k in
                    ("customer_delivery_authorized", "resale_licence_cleared", "revenue_verified"))
                or path.resolve(strict=True) != path):
            raise ValueError("BUNDLE_LINEAGE_HELD")
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(fd, "rb") as stream:
            st = os.fstat(stream.fileno())
            if not stat.S_ISREG(st.st_mode) or st.st_size > 5_000_000:
                raise ValueError("BUNDLE_FILE_HELD")
            raw = stream.read(5_000_001)
        digest = hashlib.sha256(raw).hexdigest()
        if len(raw) > 5_000_000 or digest != row.get("archive_sha256"):
            raise ValueError("BUNDLE_DIGEST_HELD")
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            members = z.infolist()
            if (sorted(m.filename for m in members) !=
                ["README.md", "data.csv", "field_dictionary.json", "manifest.json", "quality_report.json"]
                    or sum(m.file_size for m in members) > 20_000_000
                    or z.getinfo("manifest.json").file_size > 30_000
                    or any(m.flag_bits & 1 or m.is_dir() for m in members)):
                raise ValueError("BUNDLE_MEMBERS_HELD")
            manifest = json.loads(z.read("manifest.json"))
            if (manifest.get("schema") != "empire.data_brokerage.private_bundle.v1"
                    or manifest.get("bundle_format_version") != "V2"
                    or manifest.get("sku") != sku or manifest.get("view_id") != name
                    or manifest.get("source_id") != spec["source_id"]
                    or type(manifest.get("rows")) is not int or manifest["rows"] != count
                    or manifest.get("columns") != list(spec["columns"])
                    or any(manifest.get(k) != result[k] for k in ("source_sha256", "view_sha256"))
                    or manifest.get("distribution_prohibited_without_contract") is not True
                    or any(manifest.get(k) is not False for k in
                        ("raw_resale_approved", "customer_delivery_authorized",
                         "paid_order_verified", "founder_release_approved"))
                    or hashlib.sha256(z.read("data.csv")).hexdigest() != result["view_sha256"]
                    or z.testzip() is not None):
                raise ValueError("BUNDLE_CONTENT_HELD")
        held.update(status="EXISTING_PRIVATE_PRODUCT_EVIDENCE_VERIFIED",
                    archive_sha256=digest, verified_view_rows=count)
        if (cost_catalog.get("schema_version") == "empire.commercial-product-catalog.v1"
                and cost_catalog.get("execution_authority") == "none"
                and cost_catalog.get("actual_revenue") is False
                and isinstance(cost_catalog.get("products"), list)):
            matched = [p for p in cost_catalog["products"]
                       if isinstance(p, dict) and p.get("product_code") == sku]
            held["catalogue_identity"] = (
                "EXACT_CODE_FOUND_INTERNAL_REVIEW_ONLY" if len(matched) == 1
                else "HELD_NO_EXACT_CANONICAL_PRODUCT_CODE" if not matched
                else "HELD_AMBIGUOUS_CANONICAL_PRODUCT_CODE")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError,
            RecursionError, zipfile.BadZipFile, zlib.error, NotImplementedError, EOFError):
        pass
    return held


def _predictive_proof(capsule):
    """Report the six original owner proof states, never promote a forecast."""
    p = capsule.get("predictive_evidence") or {}
    if not isinstance(p, dict):
        return {"status": "HELD_PROOF_CONTRACT"}
    keys = ("SOURCE_VERIFIED", "MODEL_RUN_VERIFIED", "PREDICTION_PROSPECTIVELY_FROZEN",
            "OUTCOME_INDEPENDENTLY_OBSERVED", "CALIBRATION_VERIFIED", "CUSTOMER_VALUE_MEASURED")
    states = p.get("states") or {}
    allowed = ("HOLD", "VERIFIED")
    if not isinstance(states, dict) or not isinstance(p.get("hold_reasons"), list):
        return {"status": "HELD_PROOF_CONTRACT"}
    if (p.get("schema_version") != "empire.intelligence_forge.predictive_evidence.v1"
            or p.get("execution_authority") != "none" or p.get("customer_delivery_authorized") is not False
            or p.get("model_executed_by_adapter") is not False
            or not all(states.get(k) in allowed for k in keys)):
        return {"status": "HELD_PROOF_CONTRACT"}
    # Do not expose arbitrary error strings or underlying research records.
    known = {"CLOUD_COMPONENT_FRESHNESS_DEGRADED", "CURRENT_SOURCE_DIFFERS_FROM_ORIGINAL_FROZEN_SOURCE",
             "NO_ORIGINAL_FORECAST_ROUTE_FOR_CAPSULE_SOURCE", "ORIGINAL_MODEL_INVOCATION_NOT_ATTESTED",
             "INDEPENDENT_PROSPECTIVE_CUSTODY_NOT_ATTESTED", "RESEARCH_SCORES_NOT_VALIDATED_PRODUCTION_FORECASTS",
             "FRESH_CANONICAL_CLOUD_STATUS_REQUIRED", "ORIGINAL_EVIDENCE_UNAVAILABLE_OR_MALFORMED"}
    return {"status": "ORIGINAL_PROOF_STATES_REVIEWED",
            "states": {k: states[k] for k in keys},
            "hold_reasons": sorted({r if isinstance(r, str) and r in known else "OTHER_ORIGINAL_OWNER_HOLD"
                                    for r in p.get("hold_reasons", [])}),
            "forecast_verified": False, "customer_delivery_authorized": False}


def _renewable_readback(capsule, context, dataset_root, now, integrity, count):
    """Consume Forge's original research join without granting new authority."""
    try:
        from empire_os.intelligence_forge_capsule import (
            compile_fabric_research_readback, verify_capsule_receipt,
        )
        joined = compile_fabric_research_readback(
            capsule, context=context, dataset_root=dataset_root, now=now)
        r = joined["fabric_research_readback"]
        version = r.get("fabric_source_version_fingerprint")
        if (not verify_capsule_receipt(joined)
                or r.get("status") != "VERIFIED_SHARED_SOURCE_RESEARCH_JOIN"
                or r.get("dataset_id") != "uk_renewable_projects_active_stage_research"
                or r.get("source_id") != ORIGINAL_PRODUCT_VIEWS[r["dataset_id"]]["source_id"]
                or r.get("source_sha256") != integrity["source_sha256"]
                or r.get("view_sha256") != integrity["view_sha256"]
                or type(r.get("verified_view_rows")) is not int
                or r["verified_view_rows"] != count
                or not isinstance(version, str) or len(version) != 64
                or any(c not in "0123456789abcdef" for c in version)
                or r.get("internal_only") is not True
                or r.get("execution_authority") != "none"
                or any(r.get(k) is not False for k in (
                    "source_rights_verified", "signed_delivery_receipt",
                    "forecast_receipt", "customer_delivery_authorized"))):
            raise ValueError("FABRIC_READBACK_HELD")
        return {**r, "receipt_sha256": joined["receipt_sha256"]}
    except (ImportError, OSError, ValueError, TypeError, KeyError, AttributeError,
            RuntimeError, RecursionError):
        return {"status": "HELD_FABRIC_RESEARCH_READBACK"}


def build_elcc_fusion(repo_root: Path, *, now=None, dataset_root=DATASET_ROOT):
    """Internal aggregate-only read; explicit independent source/Forge holds."""
    root = Path(repo_root).resolve(strict=True)
    now = now or datetime.now(timezone.utc)
    if now.utcoffset() is None:
        raise ValueError("CLOCK_REQUIRED")
    try:
        spatial = _spatial(root, now)
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError):
        spatial = {"status":"HELD_SPATIAL_SOURCE", "satellite_imagery_state":"HELD_UNKNOWN"}
    try:
        manifest = _read(root, "runtime/data_brokerage/enterprise_product_views_latest.json")
    except (OSError, ValueError, TypeError, RecursionError):
        manifest = {}
    try:
        cloud = _read(root, "runtime/predictive_cloud/status_latest.json")
    except (OSError, ValueError, TypeError, RecursionError):
        cloud = {}
    try:
        bundle_state = _read(root, "runtime/data_brokerage/enterprise_private_bundles_latest.json")
    except (OSError, ValueError, TypeError, RecursionError):
        bundle_state = {}
    try:
        cost_catalog = _read(root, "runtime/commercial_catalog/latest.json")
    except (OSError, ValueError, TypeError, RecursionError):
        cost_catalog = {}
    try:
        api = _forge_api()
    except (ImportError, AttributeError):
        api = None
    views = {}
    for name, market in VIEWS.items():
        result = {"market":market, "source_state":"HELD",
                  "forge_state":"HELD_ORIGINAL_COMPILER_NOT_INSTALLED" if api is None
                    else "HELD_SOURCE", "verified_view_rows":None}
        try:
            p = Path(dataset_root) / (name + ".csv")
            if (p.resolve(strict=True) != p or not p.is_file()
                    or p.stat().st_size > 20_000_000):
                raise ValueError("VIEW_INPUT_HELD")
            integrity = inspect_foundry_view_integrity(view_name=name,
                views_state=manifest,dataset_root=dataset_root)
            if (integrity.get("status") != "INTERNAL_DATASET_BYTES_VERIFIED_RESALE_HELD"
                    or integrity.get("execution_authority") != "none"
                    or integrity.get("resale_rights_verified") is not False
                    or integrity.get("customer_delivery_authorized") is not False):
                raise ValueError("VIEW_INTEGRITY_HELD")
            result.update(source_state="ORIGINAL_VIEW_BYTES_VERIFIED_RESEARCH_ONLY",
                          source_sha256=integrity["source_sha256"],
                          view_sha256=integrity["view_sha256"])
            if api is not None:
                compile_capsule, group, verify, Context, Tenant, Authority = api
                context = Context(trace_id="elcc-fusion",
                    tenant_id="empire_internal", tenant_source=Tenant.SYSTEM,
                    authority=Authority.OBSERVE)
                capsule = compile_capsule(context=context,
                    question="What factual aggregate evidence is supported by this original research view?",
                    view_name=name, views_state=manifest,dataset_root=dataset_root,
                    predictive_cloud_status=cloud,now=now,predictive_root=root)
                if not verify(capsule):
                    raise ValueError("FORGE_CAPSULE_HELD")
                grouped = group(capsule,dataset_root=dataset_root)
                guard = grouped["guards"]
                metric = grouped["verified_research_insight"]
                n = metric["total_verified_view_rows"]
                if (not verify(grouped) or guard.get("execution_authority") != "none"
                    or any(v is not False for k,v in guard.items() if k.endswith("_authorized"))
                    or metric.get("non_predictive") is not True
                    or metric.get("internal_only") is not True
                    or metric.get("source_sha256") != integrity["view_sha256"]
                    or type(n) is not int or not 0 <= n <= 100_000):
                    raise ValueError("FORGE_OUTPUT_HELD")
                result.update(forge_state="ORIGINAL_CAPSULE_GROUP_COUNTS_VERIFIED",
                    verified_view_rows=n, capsule_sha256=grouped["receipt_sha256"])
                result["predictive_proof"] = _predictive_proof(capsule)
                if name == "uk_renewable_projects_active_stage_research":
                    result["fabric_research_readback"] = _renewable_readback(
                        grouped, context, dataset_root, now, integrity, n)
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, RecursionError):
            if api is not None:
                result["forge_state"]="HELD_ORIGINAL_COMPILER_OR_SOURCE"
        if name == "uk_renewable_projects_active_stage_research":
            result.setdefault("fabric_research_readback", {"status": "HELD_FABRIC_RESEARCH_READBACK"})
        result["commercial_product"] = _commercial_binding(name, dataset_root, bundle_state, cost_catalog, result)
        views[name]=result
    return {"schema_version":"empire.elcc.evidence_fusion.v1",
            "generated_at":now.isoformat(),"mode":"OBSERVE",
            "spatial":spatial,"views":views,
            "original_forge_installed":api is not None,
            "forecast_verified":False,"customer_delivery_authorized":False,
            "raw_records_exported":False,"execution_authority":"none"}
