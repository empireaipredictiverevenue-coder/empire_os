"""Solar Opportunity Map economics readiness from observed runtime evidence.

This module summarizes resource observations. It deliberately does not convert
CPU, memory, time, or bytes into money without a verified cash allocation rule.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from statistics import median
from typing import Any, Mapping

from empire_os.solar_economics_policy import build_market_economics_proposal


OBSERVATION_ROOT = Path(os.getenv(
    "EMPIRE_SOLAR_ECONOMICS_DIR",
    "/srv/empire_os/runtime/solar_opportunity_maps/economics",
))
SNAPSHOT_PATH = Path(os.getenv(
    "EMPIRE_SOLAR_ECONOMICS_LATEST",
    "/srv/empire_os/runtime/solar_opportunity_maps/economics_latest.json",
))


class EconomicsObservationLoadError(RuntimeError):
    """An observation directory could not be read completely and safely."""

    def __init__(
        self,
        *,
        attempted: int,
        loaded: int,
        failures: list[str],
    ) -> None:
        self.attempted = attempted
        self.loaded = loaded
        self.failures = tuple(failures)
        super().__init__(
            "solar economics observations incomplete: "
            f"attempted={attempted}, loaded={loaded}, failed={len(failures)}; "
            + "; ".join(failures[:5])
        )


def _read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("observation JSON root must be an object")
    return value


def load_observations(
    *,
    root: str | Path | None = None,
    product_code: str | None = None,
    limit: int = 200,
) -> list[dict[str, Any]]:
    target = Path(root or OBSERVATION_ROOT)
    try:
        paths = [
            path for path in target.iterdir()
            if path.name.endswith(".json")
        ]
    except FileNotFoundError:
        # A never-created observation directory is a valid UNKNOWN/empty state.
        return []
    except OSError as exc:
        raise EconomicsObservationLoadError(
            attempted=0,
            loaded=0,
            failures=[f"directory:{type(exc).__name__}"],
        ) from exc

    bounded = max(1, min(int(limit), 5000))
    failures: list[str] = []
    dated_paths: list[tuple[float, Path]] = []
    for path in paths:
        try:
            dated_paths.append((path.stat().st_mtime, path))
        except OSError as exc:
            failures.append(f"{path.name}:{type(exc).__name__}")

    if failures:
        raise EconomicsObservationLoadError(
            attempted=0,
            loaded=0,
            failures=failures,
        )

    dated_paths.sort(key=lambda item: item[0], reverse=True)
    selected = [path for _, path in dated_paths[:bounded]]
    rows: list[dict[str, Any]] = []
    attempted = 0
    loaded = 0
    for path in selected:
        attempted += 1
        try:
            row = _read(path)
        except (OSError, UnicodeError, json.JSONDecodeError, ValueError) as exc:
            failures.append(f"{path.name}:{type(exc).__name__}")
            continue
        loaded += 1
        if product_code and str(row.get("product_code") or "") != product_code:
            continue
        row["_path"] = str(path)
        rows.append(row)

    if failures:
        # Never publish a partial readiness summary as if the observation
        # sample were complete.
        raise EconomicsObservationLoadError(
            attempted=attempted,
            loaded=loaded,
            failures=failures,
        )
    return rows


def _number(row: Mapping[str, Any], key: str) -> float | None:
    resources = row.get("resource_observation")
    if not isinstance(resources, Mapping):
        return None
    value = resources.get(key)
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _median(rows: list[Mapping[str, Any]], key: str) -> float | None:
    values = [
        value
        for row in rows
        for value in [_number(row, key)]
        if value is not None
    ]
    return round(float(median(values)), 6) if values else None


def _approved_margin_policy(product_code: str | None) -> dict[str, Any] | None:
    if not product_code:
        return None
    proposal = build_market_economics_proposal()
    market = next(
        (
            row for row in proposal.get("markets", [])
            if str(row.get("product_code") or "") == product_code
        ),
        None,
    )
    if not isinstance(market, Mapping) or market.get("founder_approved") is not True:
        return None
    policy = market.get("margin_policy")
    if (
        not isinstance(policy, Mapping)
        or str(policy.get("state") or "").upper() != "FOUNDER_APPROVED"
    ):
        return None
    return {
        **dict(policy),
        "approval_date": proposal.get("founder_approval_date"),
        "source": "empire_os.solar_economics_policy",
    }


def build_economics_readiness(
    observations: list[Mapping[str, Any]],
    *,
    product_code: str | None = None,
) -> dict[str, Any]:
    matching = [
        dict(row)
        for row in observations
        if (
            not product_code
            or str(row.get("product_code") or "") == product_code
        )
    ]
    success = [
        row for row in matching
        if str(row.get("status") or "") == "success"
    ]
    failed = [
        row for row in matching
        if str(row.get("status") or "") == "failed"
    ]

    currencies = sorted({
        str(row.get("currency") or "").upper()
        for row in success
        if str(row.get("currency") or "").strip()
    })

    cash_cost_known = any(
        isinstance(row.get("monetary_cost"), Mapping)
        and str(row["monetary_cost"].get("state") or "").upper() == "VERIFIED"
        and row["monetary_cost"].get("amount_minor") is not None
        for row in success
    )
    acquisition_cost_known = any(
        isinstance(row.get("acquisition_cost_basis"), Mapping)
        and str(
            row["acquisition_cost_basis"].get("state") or ""
        ).upper() == "VERIFIED"
        for row in success
    )

    observed_product_codes = {
        str(row.get("product_code") or "").strip()
        for row in matching
        if str(row.get("product_code") or "").strip()
    }
    policy_product_code = product_code
    if not policy_product_code and len(observed_product_codes) == 1:
        policy_product_code = next(iter(observed_product_codes))
    approved_margin_policy = _approved_margin_policy(policy_product_code)

    blockers = []
    if not success:
        blockers.append("no_successful_fulfilment_resource_observation")
    if not cash_cost_known:
        blockers.append("cash_allocation_rule_unverified")
    if not acquisition_cost_known:
        blockers.append("acquisition_cost_basis_unverified")
    if not approved_margin_policy:
        blockers.append("founder_margin_policy_unverified")

    return {
        "schema_version": "empire.solar-economics-readiness.v1",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "product_code": product_code,
        "observation_count": len(matching),
        "successful_observation_count": len(success),
        "failed_observation_count": len(failed),
        "currencies_observed": currencies,
        "resource_summary": {
            "median_wall_seconds": _median(success, "wall_seconds"),
            "median_user_cpu_seconds": _median(
                success,
                "user_cpu_seconds",
            ),
            "median_system_cpu_seconds": _median(
                success,
                "system_cpu_seconds",
            ),
            "median_artifact_bytes": _median(
                success,
                "artifact_bytes",
            ),
            "max_observed_rss_kb": max(
                [
                    int(_number(row, "max_rss_kb") or 0)
                    for row in success
                ],
                default=0,
            ),
        },
        "fulfilment_resource_evidence": (
            "OBSERVED"
            if success
            else "UNKNOWN"
        ),
        "monetary_fulfilment_cost_state": (
            "VERIFIED"
            if cash_cost_known
            else "UNKNOWN"
        ),
        "acquisition_cost_state": (
            "VERIFIED"
            if acquisition_cost_known
            else "UNKNOWN"
        ),
        "margin_policy_state": (
            approved_margin_policy["state"]
            if approved_margin_policy
            else "UNKNOWN"
        ),
        "margin_policy_evidence": approved_margin_policy,
        "margin_policy_product_code": (
            policy_product_code if approved_margin_policy else None
        ),
        "binding_economics_ready": not blockers,
        "readiness_blockers": blockers,
        "cost_inferred_from_resource_usage": False,
        "margin_inferred": False,
        "actual_revenue": False,
        "execution_authority": "observe_only",
    }


def refresh_economics_snapshot(
    *,
    observation_root: str | Path | None = None,
    output: str | Path | None = None,
) -> dict[str, Any]:
    observations = load_observations(root=observation_root)
    payload = build_economics_readiness(observations)
    target = Path(output or SNAPSHOT_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    os.chmod(tmp, 0o600)
    tmp.replace(target)
    os.chmod(target, 0o600)
    return payload
