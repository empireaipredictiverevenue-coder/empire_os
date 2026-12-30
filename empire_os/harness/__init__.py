"""Composable, governed harness contracts and workflow persistence adapters.

Persistence adapters are injected by the owning data platform; this package
never creates a database connection or provisions schema implicitly.
"""
from .contracts import ContractError, validate_harness, validate_workflow
from .runtime import WorkflowRun, WorkflowStateError
from .persistence import PostgresWorkflowRunStore, WorkflowRunPersistenceError
from .empiredb_store import (EmpireDbWorkflowRunStore, EmpireDbWorkflowRunStoreError, EmpireDbWorkflowRunStoreUnavailable, EmpireDbWorkflowRunStoreConflict)
from .platform import validate_platform_architecture

__all__ = [
    "ContractError",
    "EmpireDbWorkflowRunStore",
    "EmpireDbWorkflowRunStoreError",
    "EmpireDbWorkflowRunStoreUnavailable",
    "EmpireDbWorkflowRunStoreConflict",
    "PostgresWorkflowRunStore",
    "WorkflowRun",
    "WorkflowRunPersistenceError",
    "WorkflowStateError",
    "validate_harness",
    "validate_workflow",
    "validate_platform_architecture",
]
