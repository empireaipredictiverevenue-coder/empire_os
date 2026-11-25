"""ELCC internal evidence fusion adapter; no new engine, service or model.

Original spatial runtime, Data Foundry integrity reader and (when installed)
original Forge compiler remain authoritative. No worktree import fallback.
"""
from __future__ import annotations

import json
import os
import stat
from datetime import datetime, timedelta, timezone
from pathlib import Path

from empire_os.data_brokerage_enterprise_packaging import inspect_foundry_view_integrity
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
                capsule = compile_capsule(context=Context(trace_id="elcc-fusion",
                    tenant_id="empire_internal", tenant_source=Tenant.SYSTEM,
                    authority=Authority.OBSERVE),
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
        except (OSError, ValueError, TypeError, KeyError, AttributeError, RuntimeError, RecursionError):
            if api is not None:
                result["forge_state"]="HELD_ORIGINAL_COMPILER_OR_SOURCE"
        views[name]=result
    return {"schema_version":"empire.elcc.evidence_fusion.v1",
            "generated_at":now.isoformat(),"mode":"OBSERVE",
            "spatial":spatial,"views":views,
            "original_forge_installed":api is not None,
            "forecast_verified":False,"customer_delivery_authorized":False,
            "raw_records_exported":False,"execution_authority":"none"}
