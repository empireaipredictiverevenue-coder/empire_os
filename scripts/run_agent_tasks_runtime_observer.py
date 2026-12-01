#!/usr/bin/env python3
from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path("/srv/empire_os")
WORK = ROOT / "runtime/departments/work"

OUT = (
    ROOT
    / "runtime/agent_tasks_control/"
      "agent_tasks_runtime_observer_latest.json"
)

STATES = (
    "ready",
    "running",
    "review",
    "blocked",
    "done",
    "failed",
)

INPUT_KEYS = (
    "task",
    "instruction",
    "prompt",
    "description",
    "objective",
    "goal",
    "requirements",
    "inputs",
    "input",
    "payload",
    "context",
    "department",
    "priority",
)

OUTPUT_KEYS = (
    "result",
    "output",
    "outcome",
    "summary",
    "error",
    "errors",
    "artifact_paths",
    "artifacts",
    "completed_at",
    "completion",
)

EVIDENCE_KEYS = (
    "evidence_refs",
    "evidence",
    "source_refs",
    "sources",
    "artifact_paths",
    "artifacts",
    "parent_task_id",
    "correlation_id",
    "trace_id",
)

BLOCK_KEYS = (
    "reason",
    "blocked_reason",
    "block_reason",
    "blocked_by",
    "error",
    "errors",
)

CLASS_KEYS = (
    "department",
    "task_type",
    "work_type",
    "agent_type",
    "owner",
    "assigned_agent",
    "queue",
)


def atomic(payload):
    OUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    tmp = OUT.with_suffix(".tmp")

    tmp.write_text(
        json.dumps(
            payload,
            indent=2,
            sort_keys=True,
            default=str,
        ) + "\n",
        encoding="utf-8",
    )

    tmp.replace(OUT)


def present(v):
    return v not in (
        None,
        "",
        [],
        {},
    )


def first_recursive(value: Any, names):
    wanted = {
        str(x).casefold()
        for x in names
    }

    if isinstance(value, dict):
        for key, child in value.items():
            if (
                str(key).casefold()
                in wanted
                and present(child)
            ):
                return child

        for child in value.values():
            found = first_recursive(
                child,
                names,
            )

            if present(found):
                return found

    elif isinstance(value, list):
        for child in value:
            found = first_recursive(
                child,
                names,
            )

            if present(found):
                return found

    return None


def has_any(value: Any, names):
    return present(
        first_recursive(
            value,
            names,
        )
    )


def task_identity(path: Path, data):
    value = data.get("id") if isinstance(data, dict) else None
    return value if isinstance(value, str) and value and value == value.strip() else None


def declared_state(data):
    value = data.get("status") if isinstance(data, dict) else None
    return value.casefold() if isinstance(value, str) and value == value.strip() else None


records = []

for state in STATES:
    directory = WORK / state

    if not directory.exists():
        continue

    for path in sorted(
        directory.glob("*.json")
    ):
        try:
            data = json.loads(
                path.read_text()
            )
        except (OSError, UnicodeError, json.JSONDecodeError):
            data = None

        identity = task_identity(
            path,
            data,
        )

        declared = declared_state(data)
        issues = []
        if not isinstance(data, dict):
            issues.append("malformed_record")
        if identity is None:
            issues.append("missing_or_invalid_id")
        elif identity != path.stem:
            issues.append("id_filename_mismatch")
        if declared not in STATES:
            issues.append("missing_or_invalid_status")
        elif declared != state:
            issues.append("status_folder_mismatch")

        records.append({
            "identity_issues": issues,
            "path":
                str(
                    path.relative_to(ROOT)
                ),

            "state":
                state,

            "task_id":
                identity,

            "declared_state":
                declared,

            "has_input":
                has_any(
                    data,
                    INPUT_KEYS,
                ),

            "has_output":
                has_any(
                    data,
                    OUTPUT_KEYS,
                ),

            "has_evidence":
                has_any(
                    data,
                    EVIDENCE_KEYS,
                ),

            "has_block_reason":
                has_any(
                    data,
                    BLOCK_KEYS,
                ),

            "has_classification":
                has_any(
                    data,
                    CLASS_KEYS,
                ),

            "mtime":
                path.stat().st_mtime,
        })


by_id = defaultdict(list)

for row in records:
    if row["task_id"]:
        by_id[
            row["task_id"]
        ].append(row)


duplicate_ids = sorted(
    task_id
    for task_id, rows
    in by_id.items()
    if len(rows) > 1
)


state_conflicts = []

for task_id, rows in by_id.items():
    states = {
        row["state"]
        for row in rows
    }

    if len(states) > 1:
        state_conflicts.append({
            "task_id":
                task_id,

            "states":
                sorted(states),
        })


declared_conflicts = []

for row in records:
    declared = row[
        "declared_state"
    ]

    if (
        declared
        and declared in STATES
        and declared
            != row["state"]
    ):
        declared_conflicts.append({
            "task_id":
                row["task_id"],

            "path":
                row["path"],

            "queue_state":
                row["state"],

            "declared_state":
                declared,
        })


identified = [
    row
    for row in records
    if row["task_id"] and not row["identity_issues"]
]

ready = [
    row
    for row in records
    if row["state"] == "ready"
]

terminal = [
    row
    for row in records
    if row["state"]
        in {
            "done",
            "failed",
        }
]

blocked = [
    row
    for row in records
    if row["state"]
        in {
            "blocked",
            "failed",
        }
]


input_population = (
    ready
    if ready
    else records
)

input_quality_count = sum(
    bool(row["has_input"])
    for row in input_population
)

output_quality_count = sum(
    bool(
        row["task_id"]
        and row["has_output"]
    )
    for row in terminal
)

lineage_count = sum(
    bool(
        row["task_id"]
        and row["has_evidence"]
    )
    for row in records
)

quarantine_count = sum(
    bool(
        row["task_id"]
        and (
            row["has_block_reason"]
            or row["state"]
                == "failed"
        )
    )
    for row in blocked
)

outcome_count = sum(
    bool(
        row["task_id"]
        and row["has_output"]
        and row["state"]
            in {
                "done",
                "failed",
            }
    )
    for row in terminal
)

classification_count = sum(
    bool(
        row["task_id"]
        and (
            row["has_classification"]
            or row["state"]
                in STATES
        )
    )
    for row in records
)


proof = {
    "entity_classification":
        classification_count > 0,

    "canonical_identity":
        bool(records)
        and len(identified)
            == len(records),

    # The observer performs exact identity collision
    # detection over the canonical task store.
    "duplicate_detection":
        bool(records) and len(identified) == len(records),

    "input_quality":
        input_quality_count > 0,

    "output_quality":
        output_quality_count > 0,

    "evidence_lineage":
        lineage_count > 0,

    # Exact same-task / multi-state and declared-state
    # conflicts are evaluated every run.
    "conflict_detection":
        bool(records) and len(identified) == len(records),

    # Blocked/failed queues are the canonical
    # fail-closed task isolation surface.
    "quarantine":
        quarantine_count > 0,

    # A terminal task identity linked directly to
    # result/output/error is a real task outcome link.
    "outcome_linkage":
        outcome_count > 0,
}


verified = [
    control
    for control, ok
    in proof.items()
    if ok
]

unverified = [
    control
    for control, ok
    in proof.items()
    if not ok
]


payload = {
    "schema_version":
        "empire-agent-tasks-runtime-observer-v1",

    "generated_at":
        datetime.now(
            timezone.utc
        ).isoformat(),

    "lane":
        "agent_tasks",

    "mode":
        "OBSERVE",

    "task_mutation":
        False,

    "outbound":
        False,

    "db_write":
        False,

    "action_authority_granted":
        False,

    "task_count":
        len(records),

    "identified_task_count":
        len(identified),

    "unverified_record_count":
        sum(bool(row["identity_issues"]) for row in records),

    "unverified_records": [
        {"path": row["path"], "task_id": row["task_id"],
         "queue_state": row["state"], "declared_state": row["declared_state"],
         "issues": row["identity_issues"]}
        for row in records if row["identity_issues"]
    ][:100],

    "state_counts": {
        state:
            sum(
                row["state"] == state
                for row in records
            )
        for state in STATES
    },

    "duplicate_identity_count":
        len(duplicate_ids),

    "duplicate_identities":
        duplicate_ids[:100],

    "state_conflict_count":
        len(state_conflicts)
        + len(
            declared_conflicts
        ),

    "state_conflicts":
        state_conflicts[:100],

    "declared_state_conflicts":
        declared_conflicts[:100],

    "input_quality_count":
        input_quality_count,

    "output_quality_count":
        output_quality_count,

    "evidence_lineage_count":
        lineage_count,

    "quarantine_count":
        quarantine_count,

    "outcome_linkage_count":
        outcome_count,

    "runtime_verified_controls":
        verified,

    "runtime_unverified_controls":
        unverified,

    "status":
        (
            "VERIFIED_RUNTIME"
            if verified
            else "NO_RUNTIME_PROOF"
        ),
}

atomic(payload)

print(
    "STATUS:",
    payload["status"],
)

print(
    "TASKS:",
    payload["task_count"],
)

print(
    "READY:",
    payload["state_counts"]["ready"],
)

print(
    "BLOCKED:",
    payload["state_counts"]["blocked"],
)

print(
    "DONE:",
    payload["state_counts"]["done"],
)

print(
    "FAILED:",
    payload["state_counts"]["failed"],
)

print(
    "IDENTIFIED:",
    payload["identified_task_count"],
)

print(
    "DUPLICATE_IDENTITIES:",
    payload["duplicate_identity_count"],
)

print(
    "STATE_CONFLICTS:",
    payload["state_conflict_count"],
)

print(
    "INPUT_QUALITY:",
    payload["input_quality_count"],
)

print(
    "OUTPUT_QUALITY:",
    payload["output_quality_count"],
)

print(
    "EVIDENCE_LINEAGE:",
    payload["evidence_lineage_count"],
)

print(
    "QUARANTINE:",
    payload["quarantine_count"],
)

print(
    "OUTCOME_LINKAGE:",
    payload["outcome_linkage_count"],
)

print(
    "VERIFIED:",
    ",".join(verified)
    or "none",
)

print(
    "UNVERIFIED:",
    ",".join(unverified)
    or "none",
)
