import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from empire_os.founder_execution_ledger_api import (
    create_founder_execution_ledger_router,
    read_completion_task_monitor_snapshot,
)


def client(tmp_path: Path, *, progress=True, registry=True):
    checklist = tmp_path / "checklist.md"
    checklist.write_text("# X\n- [ ] pending\n", encoding="utf-8")
    progress_path = tmp_path / "progress.json"
    registry_path = tmp_path / "registry.json"
    if progress is True:
        progress_path.write_text(json.dumps({"program": "empire_os_full_completion", "current_stage": "IMPLEMENT"}), encoding="utf-8")
    elif progress == "invalid":
        progress_path.write_text("{broken", encoding="utf-8")
    if registry is True:
        registry_path.write_text(json.dumps({"workstream_count": 31, "workstreams": []}), encoding="utf-8")
    elif registry == "invalid":
        registry_path.write_text("[]", encoding="utf-8")
    app = FastAPI()
    app.include_router(create_founder_execution_ledger_router(checklist, progress_path, registry_path))
    return TestClient(app)


def test_completion_program_returns_persisted_progress_and_registry(tmp_path):
    response = client(tmp_path).get("/v1/founder-execution-ledger/completion-program")
    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["blockers"] == []
    assert body["programme_progress"]["current_stage"] == "IMPLEMENT"
    assert body["capability_registry"]["workstream_count"] == 31
    assert body["read_only"] is True
    assert body["execution_authority"] == "none"


def test_completion_program_missing_artifact_fails_closed(tmp_path):
    response = client(tmp_path, registry=False).get("/v1/founder-execution-ledger/completion-program")
    body = response.json()
    assert body["available"] is False
    assert body["capability_registry"] is None
    assert "capability_registry_missing" in body["blockers"]
    assert body["execution_authority"] == "none"


def test_completion_program_corrupt_artifact_fails_closed(tmp_path):
    response = client(tmp_path, progress="invalid", registry="invalid").get("/v1/founder-execution-ledger/completion-program")
    body = response.json()
    assert body["available"] is False
    assert "completion_progress_invalid" in body["blockers"]
    assert "capability_registry_invalid" in body["blockers"]
    assert body["read_only"] is True


def _monitor_snapshot(*, generated_at=None, **overrides):
    from empire_os.completion_task_monitor import SCHEMA

    snapshot = {
        "schema_version": SCHEMA,
        "status": "AVAILABLE",
        "mode": "OBSERVE",
        "generated_at": generated_at or datetime.now(timezone.utc).isoformat(),
        "execution_authority": "none",
        "monitoring_not_dispatch": True,
        "external_execution_performed": False,
        "tracked_pending_count": 0,
        "items": [],
    }
    snapshot.update(overrides)
    return snapshot


def test_shared_monitor_snapshot_reader_returns_fresh_observe_snapshot(tmp_path):
    path = tmp_path / "monitor.json"
    expected = _monitor_snapshot()
    path.write_text(json.dumps(expected), encoding="utf-8")

    snapshot, blocker = read_completion_task_monitor_snapshot(path)

    assert blocker is None
    assert snapshot == expected


def test_shared_monitor_snapshot_reader_fails_closed_when_stale_or_mutating(tmp_path):
    path = tmp_path / "monitor.json"
    stale = _monitor_snapshot(
        generated_at=(datetime.now(timezone.utc) - timedelta(minutes=21)).isoformat()
    )
    path.write_text(json.dumps(stale), encoding="utf-8")
    snapshot, blocker = read_completion_task_monitor_snapshot(path)
    assert snapshot is None
    assert blocker == "task_monitor_snapshot_stale_or_untrusted"

    unsafe = _monitor_snapshot(external_execution_performed=True)
    path.write_text(json.dumps(unsafe), encoding="utf-8")
    snapshot, blocker = read_completion_task_monitor_snapshot(path)
    assert snapshot is None
    assert blocker == "task_monitor_snapshot_stale_or_untrusted"


def test_shared_monitor_snapshot_reader_rejects_item_count_mismatch(tmp_path):
    path = tmp_path / "monitor.json"
    snapshot = _monitor_snapshot(
        tracked_pending_count=1,
        items=[],
    )
    path.write_text(json.dumps(snapshot), encoding="utf-8")

    result, blocker = read_completion_task_monitor_snapshot(path)

    assert result is None
    assert blocker == "task_monitor_item_count_invalid"
