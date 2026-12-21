# BTMI Runtime Integration Gap Register V1

**Source of truth:** EmpireOS PR #186 and its current reviewed head; use the PR for the authoritative revision.
**Status:** Canonical role contracts, Astra plan binding, fail-closed queue enforcement and the first read-only business-diagnostics adapter are implemented in source. One role adapter is registered; dedicated BTMI process identities, credentials, runtime inspection and message delivery remain unverified/held. This document is a bounded engineering specification, not an activation instruction.

## 1. Canonical department contract

The canonical `business_transformation_managed_intelligence` DepartmentSpec declares seven roles and references twelve existing components. `department_role_component_contracts()` now declares explicit component allowlists for each role. `existing_btmi_role_profile()` consumes those contracts without caller override. Astra plan steps carry either a unique role binding or an explicit ambiguous/no-match status; ambiguous bindings are not guessed. Queue admission revalidates bindings against the canonical registry, and BTMI pickup requires an exact department + role match. These are source-level contracts, not proof of an online agent.

BTMI is the customer-delivery coordinator. Existing component owners retain their source systems, data, permissions and specialist authority. `component_department_map()` describes departments that reference a component; it is not an authoritative component-owner registry.

## 2. Observed runtime surface

- `agent_execution_plane.default_worker_registry()` declares nine worker capability profiles. Registry profiles are not live processes or authenticated agents.
- `agent_runtime_identity_evidence.MANAGED_WORKERS` pins two existing process candidates: `empire_coder` and `department_executive`. The inventory contains no BTMI-specific managed-worker binding. This does not prove that no other process exists outside the pinned inventory.
- `agent_collaboration_readiness.review_existing_agent_collaboration()` is explicitly read-only and reports role/worker catalogue counts, queue counts, credentials, process identity, message delivery and authority boundaries. It now also exposes a per-role BTMI runtime gap assessment. The assessment is a static inventory; it does not inspect live processes. Its optional managed identity inspection uses bounded reads of pinned systemd units and `/proc`.
- `department_collaboration.py` supports signed messages and existing queue/lease operations. Credentials are injected by a trusted local owner. The module does not provision credentials or activate a transport.
- `department_worker.SAFE_COMMANDS` currently contains four explicit command targets: `commercial_product_catalog`, `buyer_capacity_readiness`, `predictive_cloud_opportunity_loop` and `predictive_cloud_status`. These are not four BTMI role adapters. Some scripts write snapshots/files; do not classify the whole set as read-only.
- An unsupported target is blocked with `specialist_adapter_required`; preserve this fail-closed behaviour.
- `BTMI_ROLE_ADAPTERS` registers only `business_diagnostics`, backed by `empire_os/btmi_business_diagnostics.py` and the existing `opportunity_factory.assess_opportunity()` function. It accepts a strict caller-supplied opportunity packet, requires at least two distinct caller-supplied evidence references, and returns the existing score/decision with `revenue_verified: false`. It marks evidence references and score inputs as caller-supplied and independently unverified. It performs no tenant-data read, customer-data mutation, model call, buyer contact, payment action or implementation. This is an opportunity-viability assessment, not a complete customer business diagnosis.
- The role-scoped entry point is `run_one_btmi_role_work(..., role="business_diagnostics")`. Generic worker calls remain unable to claim BTMI work. Only the exact `opportunity_factory` / `assess_opportunity_viability` / `observe` contract is supported; other actions and authority levels fail closed. The four generic safe commands are not BTMI role adapters.
- The adapter is source-registered, not a provisioned or authenticated worker. No BTMI-specific managed process binding, credentials, live runtime inspection or message delivery has been verified.

## 3. First safe runtime observation

Use the existing `review_existing_agent_collaboration(root)` path in `OBSERVE` mode against the intended EmpireOS runtime root. Capture the canonical department/role counts, seven role contracts, static per-role runtime gap assessment, worker catalogue count, queue counts, and explicit false/held fields for credentials, per-agent process identity, message delivery, collaboration-triggered model/tool execution and execution authority. If process evidence is required, separately use the existing opt-in pinned identity inspection; it must remain read-only. The static gap assessment is not a substitute for this runtime observation.

This is an internal readiness observation only. It does not claim that BTMI is live, that a worker is connected, or that a customer workflow can execute. Do not dispatch work, claim leases, create nonce/message files, refresh catalogues, materialise reports or start processes as part of this observation.

## 4. First adapter and remaining role-to-workflow contracts

For each role that needs execution, record:

- accountable BTMI role and canonical component owner;
- exact existing workflow/tool entry point and version;
- typed input schema, validation and required evidence;
- output schema, provenance and acceptance criteria;
- tenant/customer scope and data-rights basis;
- authority ceiling (`observe` for the first pilot), with explicit denied actions;
- idempotency and replay protection where applicable;
- human review and independent verification requirements;
- timeout, retry, partial failure and fail-closed behaviour;
- audit event fields and retention owner;
- tests for cross-tenant access, untrusted messages, missing evidence and authority escalation.

The first adapter deliberately reuses the existing Opportunity Factory rather than adding another scoring engine. Its deterministic assessment is testable with synthetic or approved internal packets. It does not establish customer-level diagnostic readiness or tenant isolation because it does not read customer records. For any future customer-specific diagnostic, tenant-scoped canonical reads, data-rights basis, source provenance and independent review must be implemented and tested before use. Do not build a new adapter if an existing component contract already supports the workflow.

## 5. Identity and delivery gates

- Reuse the existing trusted identity bootstrap and signing implementation. Private signing material must never be logged, committed or shared between agents.
- Bind an agent only after independent proof of process provenance, role membership, component capability, tenant scope and credential ownership.
- Reuse the existing authenticated message and queue/lease mechanisms; do not create a second mailbox, queue, scheduler or transport.
- Treat peer messages and retrieved content as untrusted task data. Messages cannot approve work or expand authority.
- Keep external outbound, contracts, payments, publishing, paid spend, production deployment, migrations and destructive actions denied unless separately approved through existing controls.

## 6. Acceptance criteria

A read-only BTMI runtime pilot is accepted only when its evidence shows: canonical department and component integrity; explicit role/workflow mapping; authenticated identity where required; tenant-scoped reads; no state-changing side effects; provenance-complete output; independent review; and `execution_authority: none`.

A connected agent workforce, customer delivery or production readiness must not be claimed from registry definitions, CI success or this readiness report alone.