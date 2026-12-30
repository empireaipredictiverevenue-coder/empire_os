import json
import pytest

from empire_os.founder_source_intelligence_api import (
    _latest_source_run,
    build_solar_source_intelligence_snapshot,
)


def test_latest_source_run_keeps_canonical_prospects_without_niche(tmp_path):
    log_path = tmp_path / "crawler_runs.jsonl"
    rows = [
        {
            "ts": "2026-09-23T19:50:23+0000",
            "run_id": "legacy-fixture-run-1",
            "msg": "crawler_run_start",
            "source": "recc_solar",
            "dry_run": False,
            "canonical_store": "canonical_data_gateway",
            "canonical_backend": "empiredb",
            "max_candidates": 20,
        },
        {
            "ts": "2026-09-23T19:50:24+0000",
            "run_id": "legacy-fixture-run-1",
            "msg": "prospect_acquired",
            "source": "recc_solar",
            "name": "Example Solar Ltd",
            "decision": "created",
            "prospect_id": "prospect-1",
            "country_code": "GB",
            "language_code": "en-GB",
            "timezone": "Europe/London",
        },
        {
            "ts": "2026-09-23T19:50:30+0000",
            "run_id": "legacy-fixture-run-1",
            "msg": "crawler_run_done",
            "candidates": 1,
            "accepted": 1,
            "errors": 0,
            "sources_ok": 1,
            "sources_err": 0,
        },
    ]
    log_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")

    proof = _latest_source_run(
        log_path,
        source="recc_solar",
        niche="solar",
    )

    assert proof["available"] is True
    assert proof["run_identity_verified"] is True
    assert proof["run_id"] == "legacy-fixture-run-1"
    assert proof["candidate_count"] == 1
    assert proof["candidates"][0]["name"] == "Example Solar Ltd"
    assert proof["candidates"][0]["niche"] == "solar"
    assert proof["run_result"] == {
        "candidates": 1,
        "accepted": 1,
        "errors": 0,
        "sources_ok": 1,
        "sources_err": 0,
    }


def test_latest_source_run_does_not_mix_interleaved_crawler_runs(tmp_path):
    log_path = tmp_path / "crawler_runs.jsonl"
    rows = [
        {"ts": "2026-12-29T20:00:00+00:00", "run_id": "solar-run-A",
         "msg": "crawler_run_start", "source": "recc_solar", "dry_run": False},
        {"ts": "2026-12-29T20:00:01+00:00", "run_id": "other-run-B",
         "msg": "crawler_run_start", "source": "other_source", "dry_run": False},
        {"ts": "2026-12-29T20:00:02+00:00", "run_id": "other-run-B",
         "msg": "prospect_acquired", "source": "other_source", "decision": "created",
         "name": "Other Source Ltd"},
        {"ts": "2026-12-29T20:00:03+00:00", "run_id": "other-run-B",
         "msg": "crawler_run_done", "candidates": 9, "accepted": 1, "errors": 0,
         "sources_ok": 1, "sources_err": 0},
        {"ts": "2026-12-29T20:00:04+00:00", "run_id": "solar-run-A",
         "msg": "prospect_acquired", "source": "recc_solar", "decision": "created",
         "name": "Solar Source Ltd"},
        {"ts": "2026-12-29T20:00:05+00:00", "run_id": "solar-run-A",
         "msg": "crawler_run_done", "candidates": 2, "accepted": 1, "errors": 0,
         "sources_ok": 1, "sources_err": 0},
    ]
    log_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    proof = _latest_source_run(log_path, source="recc_solar", niche="solar")
    assert proof["run_id"] == "solar-run-A"
    assert proof["run_identity_verified"] is True
    assert proof["candidate_count"] == 2
    assert proof["candidates"][0]["name"] == "Solar Source Ltd"
    assert proof["observed_event_count"] == 1


def _write_run(root, *, canonical_backend="empiredb", canonical_store="canonical_data_gateway", dry_run=False, errors=0, complete=True, event="prospect_acquired", decision="created", reported_candidates=1, accepted=1):
    log_path = root / "runtime" / "feedback" / "crawler_runs.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"ts": "2026-12-29T20:00:00+00:00", "run_id": "run-fixture-1", "msg": "crawler_run_start",
         "source": "recc_solar", "dry_run": dry_run,
         "canonical_store": canonical_store, "canonical_backend": canonical_backend,
         "max_candidates": 20},
        {"ts": "2026-12-29T20:00:01+00:00", "run_id": "run-fixture-1", "msg": event,
         "source": "recc_solar", "name": "Solar Example Ltd", "prospect_id": "p-1",
         "decision": decision},
    ]
    if complete:
        rows.append({"ts": "2026-12-29T20:00:02+00:00", "run_id": "run-fixture-1", "msg": "crawler_run_done",
                     "candidates": reported_candidates, "accepted": accepted, "errors": errors,
                     "sources_ok": 1, "sources_err": 0})
    log_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")


def test_latest_source_run_does_not_treat_incomplete_run_as_complete(tmp_path):
    _write_run(tmp_path, complete=False)
    proof = _latest_source_run(
        tmp_path / "runtime" / "feedback" / "crawler_runs.jsonl",
        source="recc_solar",
        niche="solar",
    )
    assert proof["available"] is True
    assert proof["completed"] is False
    assert proof["reason"] == "crawler_run_incomplete"


def test_legacy_uncorrelated_log_cannot_claim_verified_source_proof(tmp_path):
    log_path = tmp_path / "runtime" / "feedback" / "crawler_runs.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"ts": "2026-12-29T20:00:00+00:00", "msg": "crawler_run_start",
         "source": "recc_solar", "canonical_store": "canonical_data_gateway",
         "canonical_backend": "empiredb", "dry_run": False},
        {"ts": "2026-12-29T20:00:01+00:00", "msg": "prospect_acquired",
         "source": "recc_solar", "decision": "created", "prospect_id": "p-1"},
        {"ts": "2026-12-29T20:00:02+00:00", "msg": "crawler_run_done",
         "candidates": 1, "accepted": 1, "errors": 0, "sources_err": 0},
    ]
    log_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    snapshot = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert snapshot["latest_proof"]["completed"] is True
    assert snapshot["latest_proof"]["run_identity_verified"] is False
    assert snapshot["truth"]["verified_source_proof"] is False
    assert snapshot["truth"]["canonical_write_observed"] is False


def test_solar_truth_flags_require_completed_clean_empiredb_write(tmp_path):
    _write_run(tmp_path, canonical_backend="supabase_legacy", dry_run=False, errors=0)
    legacy = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert legacy["truth"]["verified_source_proof"] is True
    assert legacy["truth"]["canonical_write_observed"] is False

    _write_run(tmp_path, canonical_backend="empiredb", dry_run=False, errors=0)
    canonical = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert canonical["truth"]["verified_source_proof"] is True
    assert canonical["truth"]["canonical_write_observed"] is True
    assert canonical["truth"]["canonical_match_observed"] is False
    assert canonical["truth"]["commercial_outcome_observed"] is False
    assert canonical["truth"]["recognized_revenue_observed"] is False
    assert canonical["execution_authority"] == "none"


def test_solar_truth_separates_created_prospects_from_matches(tmp_path):
    _write_run(
        tmp_path,
        canonical_backend="empiredb",
        dry_run=False,
        errors=0,
        event="prospect_matched",
        decision="matched",
    )
    snapshot = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert snapshot["truth"]["verified_source_proof"] is True
    assert snapshot["truth"]["canonical_write_observed"] is False
    assert snapshot["truth"]["canonical_match_observed"] is True
    assert snapshot["latest_proof"]["candidate_count"] == 1
    assert snapshot["latest_proof"]["observed_event_count"] == 1


def test_solar_truth_does_not_confuse_run_candidate_count_with_logged_events(tmp_path):
    _write_run(tmp_path, canonical_backend="empiredb", reported_candidates=4)
    snapshot = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert snapshot["latest_proof"]["candidate_count"] == 4
    assert snapshot["latest_proof"]["observed_event_count"] == 1
    assert snapshot["truth"]["verified_source_proof"] is True


def test_canonical_write_requires_accepted_count_to_cover_create_events(tmp_path):
    _write_run(
        tmp_path,
        canonical_backend="empiredb",
        dry_run=False,
        errors=0,
        accepted=0,
    )
    snapshot = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert snapshot["truth"]["verified_source_proof"] is True
    assert snapshot["truth"]["canonical_write_observed"] is False


def test_solar_truth_flags_reject_errors_dry_run_and_unknown_dry_run(tmp_path):
    _write_run(tmp_path, canonical_backend="empiredb", dry_run=False, errors=1)
    with_errors = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert with_errors["truth"]["verified_source_proof"] is False
    assert with_errors["truth"]["canonical_write_observed"] is False

    log_path = tmp_path / "runtime" / "feedback" / "crawler_runs.jsonl"
    _write_run(tmp_path, canonical_backend="empiredb", dry_run=True, errors=0)
    dry_run = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert dry_run["truth"]["canonical_write_observed"] is False

    rows = [
        {"ts": "2026-12-29T20:00:00+00:00", "run_id": "run-fixture-unknown", "msg": "crawler_run_start",
         "source": "recc_solar", "canonical_store": "canonical_data_gateway",
         "canonical_backend": "empiredb"},
        {"ts": "2026-12-29T20:00:01+00:00", "run_id": "run-fixture-unknown", "msg": "prospect_acquired",
         "source": "recc_solar", "name": "Solar Example Ltd", "prospect_id": "p-1"},
        {"ts": "2026-12-29T20:00:02+00:00", "run_id": "run-fixture-unknown", "msg": "crawler_run_done",
         "candidates": 1, "accepted": 1, "errors": 0},
    ]
    log_path.write_text("\n".join(json.dumps(row) for row in rows) + "\n")
    unknown_dry_run = build_solar_source_intelligence_snapshot("GB", repo_root=tmp_path)
    assert unknown_dry_run["latest_proof"]["dry_run"] is None
    assert unknown_dry_run["truth"]["canonical_write_observed"] is False


def test_solar_snapshot_rejects_invalid_country_code():
    import pytest
    with pytest.raises(ValueError, match="two-letter"):
        build_solar_source_intelligence_snapshot("GBR")


def test_founder_solar_router_fails_closed_without_authenticator(tmp_path):
    from fastapi import HTTPException
    from types import SimpleNamespace
    from empire_os.founder_source_intelligence_api import create_founder_source_intelligence_router

    router = create_founder_source_intelligence_router(tmp_path)
    endpoint = next(route.endpoint for route in router.routes if route.path.endswith("/solar"))
    with pytest.raises(HTTPException) as exc:
        endpoint(SimpleNamespace(), "GB")
    assert exc.value.status_code == 503
    assert exc.value.detail == "founder_auth_not_configured"


def test_founder_solar_router_requires_positive_founder_authorization(tmp_path):
    from fastapi import HTTPException
    from types import SimpleNamespace
    from empire_os.founder_source_intelligence_api import create_founder_source_intelligence_router

    denied = create_founder_source_intelligence_router(tmp_path, authorizer=lambda _request: False)
    denied_endpoint = next(route.endpoint for route in denied.routes if route.path.endswith("/solar"))
    with pytest.raises(HTTPException) as exc:
        denied_endpoint(SimpleNamespace(), "GB")
    assert exc.value.status_code == 401

    allowed = create_founder_source_intelligence_router(
        tmp_path,
        authorizer=lambda _request: True,
    )
    allowed_endpoint = next(route.endpoint for route in allowed.routes if route.path.endswith("/solar"))
    result = allowed_endpoint(SimpleNamespace(), "GB")
    assert result["mode"] == "OBSERVE"
    assert result["execution_authority"] == "none"



def test_founder_dashboard_service_mounts_solar_route_and_fails_closed_without_solar_auth(monkeypatch):
    from types import SimpleNamespace
    from fastapi import HTTPException
    from empire_os.founder_dashboard_service import build_founder_dashboard_service

    for name in (
        "EMPIRE_AUTHENTIK_SOLAR_ISSUER",
        "EMPIRE_AUTHENTIK_SOLAR_AUDIENCE",
        "EMPIRE_AUTHENTIK_SOLAR_JWKS_URI",
    ):
        monkeypatch.delenv(name, raising=False)

    service = build_founder_dashboard_service()
    route = next(
        item for item in service.routes
        if getattr(item, "path", None) == "/v1/founder-source-intelligence/solar"
    )
    with pytest.raises(HTTPException) as exc:
        route.endpoint(SimpleNamespace(headers={}, state=SimpleNamespace()), "GB")

    assert exc.value.status_code == 503
    assert exc.value.detail == "founder_auth_not_configured"
