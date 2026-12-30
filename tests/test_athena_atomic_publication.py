"""Atomic immutable publication tests for the local cognitive run store.

These tests exercise the real publication primitive on the current filesystem
(the Z: SMB share on Windows, a hard-link filesystem on Linux CI):

- exclusive publication never replaces an existing record and has one winner;
- full write, fsync and SHA-256 readback verification precede publication;
- interrupted writers leave only invisible temp files and recover cleanly;
- corrupted temp files never enter the store and stale temp files are swept;
- retrieval re-verifies record digests and keeps tenant isolation.

They do not use PostgreSQL and do not contact production systems.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import uuid

import pytest

from empire_os.cognitive_run_store import (
    ABANDONED_PUBLICATION_TEMP_AGE_SECONDS,
    PUBLICATION_TEMP_PREFIX,
    CognitiveRunNotFound,
    CognitiveRunStoreError,
    FileCognitiveRunStore,
    _publish_by_hard_link,
    _publish_exclusive,
    cleanup_abandoned_publication_temps,
    write_immutable_json,
)
from test_athena_persistent_lifecycle import EVAL
from test_athena_stage_recovery_integration import (
    MutableClock,
    _provisional_record,
)

REPO_ROOT = Path(__file__).resolve().parents[1]

WRITER_SCRIPT = """
import json
import os
import sys
import time

sys.path.insert(0, sys.argv[1])
from empire_os.cognitive_run_store import write_immutable_json

target, ready_path, start_path, payload_text = sys.argv[2:6]
payload = json.loads(payload_text)
with open(ready_path, "w", encoding="utf-8") as handle:
    handle.write("ready")
while not os.path.exists(start_path):
    time.sleep(0.002)
created = write_immutable_json(target, payload)
print(json.dumps({"created": created}))
"""

CRASH_BEFORE_PUBLISH_SCRIPT = """
import json
import os
import sys

sys.path.insert(0, sys.argv[1])
import empire_os.cognitive_run_store as store

def crash_before_publish(temp_path, target):
    os._exit(9)

store._publish_exclusive = crash_before_publish
store.write_immutable_json(sys.argv[2], json.loads(sys.argv[3]))
"""

CRASH_AFTER_PUBLISH_SCRIPT = """
import json
import os
import sys

sys.path.insert(0, sys.argv[1])
import empire_os.cognitive_run_store as store

real_publish = store._publish_exclusive

def crash_after_publish(temp_path, target):
    real_publish(temp_path, target)
    os._exit(8)

store._publish_exclusive = crash_after_publish
store.write_immutable_json(sys.argv[2], json.loads(sys.argv[3]))
"""


def _temp_names(directory: Path) -> list[str]:
    return sorted(
        name
        for name in os.listdir(directory)
        if name.startswith(PUBLICATION_TEMP_PREFIX)
    )


def _spawn_child(tmp_path: Path, script_text: str, *args: str) -> subprocess.Popen:
    script = tmp_path / f"child_{uuid.uuid4().hex[:8]}.py"
    script.write_text(script_text, encoding="utf-8")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return subprocess.Popen(
        [sys.executable, str(script), str(REPO_ROOT), *args],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def test_publication_roundtrip_idempotent_and_never_overwrites(tmp_path):
    target = tmp_path / "nested" / "record.json"
    payload = {"b": 2, "a": [1, "caf\u00e9"], "nested": {"ok": True}}

    assert write_immutable_json(target, payload) is True
    raw = target.read_bytes()
    assert raw == json.dumps(
        payload, sort_keys=True, indent=2, ensure_ascii=False
    ).encode("utf-8")
    assert json.loads(raw.decode("utf-8")) == payload

    assert write_immutable_json(target, payload) is False
    assert write_immutable_json(target, {"different": True}) is False
    assert target.read_bytes() == raw
    assert _temp_names(target.parent) == []


def test_exclusive_publish_refuses_existing_destination(tmp_path):
    target = tmp_path / "existing.json"
    target.write_bytes(b'{"original": true}')
    temp = tmp_path / f"{PUBLICATION_TEMP_PREFIX}candidate"
    temp.write_bytes(b'{"replacement": true}')

    assert _publish_exclusive(temp, target) is False
    assert target.read_bytes() == b'{"original": true}'
    assert temp.exists()

    missing = tmp_path / "missing.json"
    assert _publish_exclusive(temp, missing) is True
    assert missing.read_bytes() == b'{"replacement": true}'


def test_concurrent_thread_writers_publish_exactly_one_complete_record(tmp_path):
    target = tmp_path / "thread-race.json"
    writers = 12
    barrier = threading.Barrier(writers)
    payloads = [{"writer": index, "data": "x" * 2048} for index in range(writers)]

    def publish(payload):
        barrier.wait(timeout=30)
        return write_immutable_json(target, payload)

    with ThreadPoolExecutor(max_workers=writers) as pool:
        results = list(pool.map(publish, payloads))

    assert results.count(True) == 1
    winner = payloads[results.index(True)]
    assert json.loads(target.read_text(encoding="utf-8")) == winner
    assert _temp_names(tmp_path) == []


def test_concurrent_process_writers_publish_exactly_one_complete_record(tmp_path):
    target = tmp_path / "process-race.json"
    start = tmp_path / "start-race"
    writers = 4
    procs = []
    for index in range(writers):
        ready = tmp_path / f"ready-{index}"
        payload = {"writer": index, "data": "y" * 4096}
        procs.append(
            (
                _spawn_child(
                    tmp_path,
                    WRITER_SCRIPT,
                    str(target),
                    str(ready),
                    str(start),
                    json.dumps(payload),
                ),
                ready,
                payload,
            )
        )
    deadline = time.time() + 60
    while time.time() < deadline and not all(
        ready.exists() for _, ready, _ in procs
    ):
        time.sleep(0.02)
    assert all(ready.exists() for _, ready, _ in procs), "writers did not start"
    start.write_text("go", encoding="utf-8")

    results = []
    for proc, _, payload in procs:
        stdout, stderr = proc.communicate(timeout=90)
        assert proc.returncode == 0, stderr
        created = json.loads(stdout.strip().splitlines()[-1])["created"]
        results.append((created, payload))

    assert sum(1 for created, _ in results if created) == 1
    winner = next(payload for created, payload in results if created)
    assert json.loads(target.read_text(encoding="utf-8")) == winner
    assert _temp_names(tmp_path) == []


def test_interrupted_before_publish_leaves_no_record_and_recovers(tmp_path):
    target = tmp_path / "interrupted-before.json"
    payload = {"state": "complete", "value": "z" * 1024}
    proc = _spawn_child(
        tmp_path,
        CRASH_BEFORE_PUBLISH_SCRIPT,
        str(target),
        json.dumps(payload),
    )
    _, stderr = proc.communicate(timeout=60)
    assert proc.returncode == 9, stderr
    assert not target.exists()
    leftovers = _temp_names(tmp_path)
    assert len(leftovers) == 1
    orphan = tmp_path / leftovers[0]
    assert json.loads(orphan.read_text(encoding="utf-8")) == payload
    old = time.time() - ABANDONED_PUBLICATION_TEMP_AGE_SECONDS - 60
    os.utime(orphan, (old, old))

    assert write_immutable_json(target, payload) is True
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    assert not orphan.exists()
    assert _temp_names(tmp_path) == []
    assert write_immutable_json(target, payload) is False


def test_interrupted_after_publish_leaves_complete_record(tmp_path):
    target = tmp_path / "interrupted-after.json"
    payload = {"state": "complete", "value": "w" * 1024}
    proc = _spawn_child(
        tmp_path,
        CRASH_AFTER_PUBLISH_SCRIPT,
        str(target),
        json.dumps(payload),
    )
    _, stderr = proc.communicate(timeout=60)
    assert proc.returncode == 8, stderr
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    leftovers = _temp_names(tmp_path)
    for name in leftovers:
        orphan = tmp_path / name
        old = time.time() - ABANDONED_PUBLICATION_TEMP_AGE_SECONDS - 60
        os.utime(orphan, (old, old))
    removed = cleanup_abandoned_publication_temps(tmp_path)
    assert removed == len(leftovers)
    assert json.loads(target.read_text(encoding="utf-8")) == payload
    assert write_immutable_json(target, payload) is False


def test_corrupted_temp_fails_verification_and_never_publishes(
    tmp_path, monkeypatch
):
    target = tmp_path / "verified.json"
    real_read_bytes = Path.read_bytes

    def corrupted_read_bytes(self: Path) -> bytes:
        data = real_read_bytes(self)
        if self.name.startswith(PUBLICATION_TEMP_PREFIX):
            return data[:-1]
        return data

    monkeypatch.setattr(Path, "read_bytes", corrupted_read_bytes)
    with pytest.raises(
        CognitiveRunStoreError, match="atomic_publication_verification_failed"
    ):
        write_immutable_json(target, {"value": "x" * 1024})
    assert not target.exists()
    assert _temp_names(tmp_path) == []


def test_abandoned_temp_cleanup_only_removes_stale_publication_temps(tmp_path):
    now = time.time()
    stale = tmp_path / f"{PUBLICATION_TEMP_PREFIX}stale"
    fresh = tmp_path / f"{PUBLICATION_TEMP_PREFIX}fresh"
    other = tmp_path / ".tmp-other"
    stale.write_bytes(b'{"partial": ')
    fresh.write_bytes(b'{"partial": ')
    other.write_bytes(b"keep")
    os.utime(stale, (now - 120, now - 120))
    os.utime(other, (now - 120, now - 120))

    removed = cleanup_abandoned_publication_temps(
        tmp_path, max_age_seconds=60, now=now
    )
    assert removed == 1
    assert not stale.exists()
    assert fresh.exists()
    assert other.exists()


def test_unsupported_hard_link_publication_fails_closed(tmp_path):
    source = tmp_path / "src.bin"
    source.write_bytes(b"probe")
    probe = tmp_path / "probe-target.bin"
    try:
        os.link(source, probe)
    except OSError:
        pass
    else:
        probe.unlink()
        pytest.skip("filesystem supports hard links; hard-link path is exercised")
    temp = tmp_path / f"{PUBLICATION_TEMP_PREFIX}temp"
    temp.write_bytes(b"content")
    target = tmp_path / "final.json"
    with pytest.raises(
        CognitiveRunStoreError, match="atomic_publication_not_supported"
    ):
        _publish_by_hard_link(temp, target)
    assert not target.exists()


def test_store_publication_idempotency_chain_and_tenant_isolation(tmp_path):
    clock = MutableClock()
    store = FileCognitiveRunStore(repo_root=tmp_path / "store", clock=clock)
    record = _provisional_record(stages=("planning",))
    run_id = store.make_run_id("tenant-a", "lease-test", "atomic-publication")
    first = store.append_checkpoint(
        run_id,
        "tenant-a",
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key="atomic-publication",
        recorded_at=EVAL,
    )
    assert first["created"] is True
    second = store.append_checkpoint(
        run_id,
        "tenant-a",
        0,
        record,
        lifecycle_state="ACTIVE",
        idempotency_key="atomic-publication",
        recorded_at=EVAL,
    )
    assert second["created"] is False
    assert second["idempotent_replay"] is True

    run_dir = store._run_dir("tenant-a", run_id)
    version_files = sorted(
        path.name for path in run_dir.iterdir() if path.name.startswith("v")
    )
    assert version_files == ["v000001.json"]
    assert _temp_names(run_dir) == []

    corrupt = run_dir / f"{PUBLICATION_TEMP_PREFIX}abandoned"
    corrupt.write_bytes(b'{"truncated": ')
    old = time.time() - ABANDONED_PUBLICATION_TEMP_AGE_SECONDS - 60
    os.utime(corrupt, (old, old))
    assert store.load_latest(run_id, "tenant-a")["checkpoint_version"] == 1
    probe = run_dir / "extra.json"
    assert write_immutable_json(probe, {"probe": True}) is True
    assert not corrupt.exists()
    probe.unlink()

    checkpoint_path = run_dir / "v000001.json"
    tampered = json.loads(checkpoint_path.read_text(encoding="utf-8"))
    tampered["recorded_at"] = "2026-12-28T12:00:01Z"
    checkpoint_path.write_text(
        json.dumps(tampered, sort_keys=True, indent=2), encoding="utf-8"
    )
    with pytest.raises(CognitiveRunStoreError, match="checkpoint_digest_mismatch"):
        store.load_latest(run_id, "tenant-a")
    with pytest.raises(CognitiveRunNotFound):
        store.load_latest(run_id, "tenant-b")
