# ATHENA — OpenUI Generative Interface Architecture V1

**Date:** 27 December 2026  
**Status:** Founder-directed architecture addition; integration specification, not an implementation or deployment claim.  
**Canonical repository:** `empireaipredictiverevenue-coder/empire_os`  
**Branch:** `founder/athena-frontier-foundation-v1-20261227`  
**Parent:** Qwen Blueprint V7 and `docs/agi/ATHENA_FRONTIER_INTELLIGENCE_ARCHITECTURE_V1.md`  
**UI framework selected:** Thesys OpenUI — https://www.openui.com/ and https://github.com/thesysdev/openui  
**Authority:** ATHENA owns cognitive coordination; EmpireOS and WARDEN/Governor retain execution and governance authority.

## 1. Decision

Use **Thesys OpenUI and OpenUI Lang** as the generative-interface layer for ATHENA and its AGI research/workbench surfaces.

OpenUI is an interface protocol, component contract and rendering capability. It is not an intelligence engine, agent runtime, model router, memory system, workflow engine, database, policy engine or execution authority.

The integration must extend the existing EmpireOS architecture. It must not create a competing frontend platform, backend, agent framework, state store, event bus or permissions system.

This decision refers specifically to Thesys OpenUI (`thesysdev/openui`), not the W3C Open UI standards community project and not the older Weights & Biases `wandb/openui` prototype.

## 2. Architectural placement

OpenUI belongs in the existing **Experience and Control** strategic layer and renders approved projections of capabilities owned by the other nine layers.

```text
ATHENA cognitive architecture / AGI capabilities
        |
        | typed, scoped, provenance-bearing interface data
        v
EmpireOS interface adapter
        |
        +--> existing component contracts and design system
        |
        +--> OpenUI Lang generation / validation
        |
        +--> OpenUI renderer on the existing frontend
        |
        v
ATHENA founder cockpit / AGI workbench / approved operator surfaces

User interaction
        |
        v
typed intent or action request
        |
        v
existing EmpireOS API and workflow owners
        |
        v
WARDEN / Governor / Control Fabric authorization
        |
        v
existing AgentOS, JEVOS, Open Commander and domain owners
        |
        v
audited result and evidence returned to the interface
```

The UI can display a proposed action and collect explicit user intent. It cannot authorise itself, bypass policy, or execute arbitrary model-generated code.

## 3. Two primary ATHENA interface environments

### 3.1 ATHENA Founder and Executive Cockpit

A unified, persistent control environment for the founder and explicitly authorised operators:

- Conversation with streaming text and generated interactive components.
- Voice interaction using the existing Voice Lab and voice gateway owners when available.
- Current objective, task state, blockers, evidence and next action.
- Cognitive activity and specialist task coordination, with clear owner and status.
- World-state, research, business and scenario intelligence views.
- Memory and knowledge retrieval with source, date, rights and provenance.
- Review queues, approval requests, permissions and policy decisions.
- Execution history, audit events, verification results and recovery status.
- Model/provider and capability availability, including explicit unavailable or unverified states.

### 3.2 ATHENA AGI Research and Cognitive Workbench

A richer environment for inspecting and conducting general intelligence work:

- Multimodal perception workspace: image, video, screen, audio and environmental observations.
- Time-aligned audio scene, transcript, anonymous speaker turns and acoustic-event timeline.
- Visual scene and spatial evidence inspection.
- World-model and knowledge-graph exploration.
- Hypothesis comparison, causal graphs and counterfactual/simulation results.
- Scientific research, literature evidence, experiments and reproducibility records.
- Mathematical derivations, code, formal proofs and verification artifacts.
- Specialist council proposals, independent critiques, disagreements and synthesis.
- Evaluation dashboards for benchmark results, calibration, robustness and regression.
- Learning and capability-change proposals with before/after evidence and approval state.

These are interface capabilities. Their underlying inference, memory, simulation, research and execution services remain owned by the existing canonical systems. A screen must never imply a capability is live merely because its component can render.

## 4. Shared surfaces and reuse

GHOST may reuse approved interface components and the same OpenUI integration. It remains the user-facing operator product and does not become ATHENA's cognitive authority.

Other Empire AI products and BTMI customer work may reuse the component library only through tenant-scoped data and permissions. Client-specific data, tools, branding and generated artifacts must remain isolated.

Reuse existing owners:
- EmpireOS for application integration, API contracts, control and audit.
- ATHENA for cognitive orchestration and task interpretation.
- ASTRA for its bounded existing executive/company workflows.
- AgentOS for authenticated agent identities and task lifecycle.
- IFOR / IFOS / EIF for their existing intelligence and inference responsibilities.
- G-Brain, MEMOS, EmpireDB and OLATH DB for their existing knowledge, memory and data ownership.
- Search Fabric and JEVOS for research and governed browser/desktop actions.
- Open Commander for model/tool connectivity and routing.
- WARDEN / Governor / Control Fabric for permissions, approval and audit.
- Voice Lab and existing voice gateway for voice capabilities.
- Quant Brain and Predictive Cloud for quantitative analysis and forecasting.

OpenUI must consume versioned contracts from these owners; it must not reimplement their functions.

## 5. Component registry and generation contract

Create an **ATHENA OpenUI component catalogue within the existing frontend/application repository**, not a new registry service.

The catalogue should expose typed, versioned components for:
- Executive status, objective and task lifecycle.
- Evidence cards, source citations, provenance and confidence.
- Specialist/task status and collaboration.
- Charts, tables, timelines, graphs and scenario comparisons.
- Audio/video/image/screen evidence viewers.
- World-model, entity-relationship and spatial views.
- Research papers, experiment records, code and verification output.
- Approval requests, policy decisions and audit records.
- Voice controls and accessible conversation components.

Each component contract must define:
- Component identifier and version.
- Typed properties and validation schema.
- Permitted data classifications and tenant scope.
- Read-only versus interactive behaviour.
- Accessibility and keyboard semantics.
- Loading, unavailable, stale, error and uncertainty states.
- Provenance and evidence requirements.
- Whether an interaction creates a request for approval.

OpenUI Lang is the model-to-interface description format. The model may select and compose only components exposed to it for that session. The server derives the available component instructions from the allowlisted catalogue and the caller's actual permissions.

## 6. Security and action boundary — mandatory

1. Treat all model-generated OpenUI output as untrusted data.
2. Parse and validate OpenUI Lang against the permitted grammar, component catalogue, schema versions, size limits and resource limits.
3. Do not execute arbitrary JavaScript, HTML, CSS, dynamic imports, scripts or generated source from a model response.
4. Do not allow generated UI to call privileged APIs directly or smuggle action arguments through component properties.
5. All state-changing interactions must become typed intent/action requests handled by existing backend owners.
6. WARDEN / Governor / Control Fabric must independently authenticate the principal, check tenant, role, scope, policy, approval and action limits.
7. Founder-reserved actions remain founder-reserved. The model and UI cannot approve on the founder's behalf.
8. Show the actual target, action, consequence and requested authority before approval.
9. Record action identity, user intent, policy decision, approval evidence, execution result and verification in existing audit systems.
10. Apply least privilege, CSRF protections, output encoding, rate limits, content-security policy and dependency/supply-chain review in the existing frontend.
11. Keep tenant data and session state separated. Never expose one customer's component data, tools, memory or artifacts to another tenant.
12. Do not place secrets, credentials, private chain-of-thought or unrestricted internal context in generated UI payloads.

OpenUI is a presentation and interaction format, not a security boundary.

## 7. Streaming, state and multimodal interaction

- Stream generated interface descriptions progressively where the existing transport supports it.
- Preserve stable component identity and state across incremental updates.
- Separate transient UI state from canonical application state.
- Fetch authoritative task, memory, evidence and execution state from their existing owners; do not treat browser state as the source of truth.
- Display timestamp, freshness, provenance, confidence and epistemic status for material observations.
- Preserve disagreements and unknowns; never visually collapse uncertain evidence into a definitive fact.
- Support text-first operation and graceful degradation when voice, vision, GPU inference or external providers are unavailable.
- Voice input/output must use existing voice ownership and explicit capture/transmission controls.
- Raw audio/video retention remains off by default unless a separately authorised, disclosed workflow requires it.

## 8. Technology and cost constraints

- Use the open-source OpenUI core and self-hosted rendering path.
- Do not make OpenUI Cloud/Gateway a required runtime dependency. No paid gateway, model subscription or new infrastructure is authorised by this architecture decision.
- Use the existing model/provider route through Open Commander / IFOS / EIF as appropriate; OpenUI must remain model-agnostic.
- Do not scaffold a second standalone app until the canonical frontend repository, framework, design system, authentication and routing are retrieved and assessed.
- Select the framework-specific renderer only after verifying the existing frontend stack. OpenUI supports multiple frontend runtimes; React must not be assumed without repository evidence.
- Pin package versions, inspect transitive dependencies and license terms, run security and bundle-size review, and keep a rollback path.
- Preserve Empire AI's existing brand system and accessibility requirements through the component library.

## 9. Implementation sequence and acceptance gates

**P0 — Retrieve frontend owner**
- Locate the canonical ATHENA/EmpireOS frontend, framework, build pipeline, authentication, design system and existing component library.
- Confirm whether an existing interface already serves as the shell.
- No duplicate app or frontend repository.

**P1 — Compatibility spike**
- Add OpenUI core packages only in an isolated branch/worktree after dependency and license review.
- Build one non-privileged, read-only generated component using a mock response.
- Validate streaming parse/render, schema rejection, accessibility and existing design-system integration.

**P2 — Safe data integration**
- Render real, read-only ATHENA task/evidence state through versioned EmpireOS API contracts.
- Verify tenant isolation, provenance, stale-state handling and graceful provider failure.
- No action execution in this phase.

**P3 — Governed interaction**
- Wire one low-risk typed interaction through existing backend and WARDEN/Governor controls.
- Test unauthorised, cross-tenant, malformed, replayed and forged requests.
- Verify approval, audit and rollback behaviour.

**P4 — AGI workbench**
- Add multimodal evidence, world-model, research, experiment and verification components as their real providers become available.
- Mark unavailable capabilities honestly; do not create mock data that looks live.

**P5 — Independent verification**
- Compare actual rendered screens with approved Empire AI design references.
- Test keyboard/screen-reader accessibility, responsive layouts, performance, streaming interruption, malformed output, security boundaries, tenancy and regression.
- Record frontend commit, package lock, test results, screenshots and reviewer sign-off before promotion.

### Acceptance criteria

OpenUI integration is accepted only when:
- The canonical frontend owner and framework are confirmed.
- The OpenUI renderer is integrated without a parallel application platform.
- Only allowlisted, schema-valid components can render.
- Generated output cannot execute code or bypass backend authorization.
- Read-only ATHENA data is tenant-safe and provenance-preserving.
- Interactive requests pass through existing policy and approval gates.
- Streaming and failure states are tested.
- Actual visual output passes design and accessibility review.
- Security, regression and dependency checks pass.
- Runtime/deployment status is independently verified.

## 10. Current status and explicit non-claims

At the time of this specification:
- ATHENA PR #192 is open, draft and unmerged.
- No OpenUI implementation was found by searching the canonical repository's default branch.
- No canonical frontend stack or current ATHENA UI owner has yet been established from the inspected PR branch.
- No OpenUI package has been installed, no app scaffolded, no UI deployed and no live AGI workbench verified.
- This document establishes the architecture direction only. The next engineering action is frontend-owner retrieval, not a speculative rebuild.

## References

- OpenUI overview and architecture: https://www.openui.com/docs
- OpenUI source repository and package/runtime overview: https://github.com/thesysdev/openui
- OpenUI Lang and React runtime packages are documented by the upstream project; package selection and versions must be pinned after compatibility review.
- W3C Open UI community project (different project): https://github.com/openui/open-ui


## 11. Implementation update — 27 December 2026

The canonical frontend owner has now been recovered: `apps/search-command-centre`, specifically its existing Empire Founder Console. The public marketing website was not used and no second frontend application was created.

### Implemented in the existing frontend

- Added the `/athena` route and navigation from the Founder Console.
- Integrated **Thesys OpenUI Lang** using `@openuidev/react-lang@1.4.2` and `zod@4.6.7`.
- Added a local, allowlisted component library with `AthenaOverview` and `RoutePreview`; both have typed Zod property contracts.
- The overview reads the existing EmpireOS `/v1/agi-control/health`, `/capabilities` and `/intelligence/architecture` endpoints server-side.
- The route-preview endpoint calls only `POST /v1/agi-control/intelligence/route/preview`. It selects a route; it does not invoke the model, create a task, execute tools or mutate state.
- The browser does not receive the EmpireOS API base URL. Missing or invalid backend data is rendered as GATED/UNKNOWN, never replaced with fabricated values.
- The interface exposes OBSERVE mode, execution authority, registered capabilities, approval boundaries, current engines, future compatibility slots and the API's AGI/ASI claim flags.

### Verification evidence

- `npm run build`: passed on the connected Windows development machine using Next.js 16.3.5 and React 19.
- Targeted ESLint over every changed TypeScript/TSX file: passed.
- Full-app ESLint: reports three pre-existing findings outside this change — one unused variable warning in `src/app/department/observed-trend.tsx` and two unescaped apostrophe errors in `src/app/department/quora/page.tsx`. No findings were reported in the changed files.
- Runtime smoke test with no API configured: `/athena` returned HTTP 200 and rendered GATED/UNKNOWN without mock data; same-origin route preview failed closed with 503; cross-origin POST was rejected with 403.
- Mock-contract integration test: the page rendered CONNECTED state, capability data and explicit “not claimed” AGI/ASI flags; route-preview returned the expected non-executing response. This validates the frontend/API contract only, not a live EmpireOS service.

### Outstanding boundaries

- No live EmpireOS backend was configured during the test; real runtime connectivity remains unverified.
- At the initial frontend integration audit, no ATHENA-specific model-generation endpoint was present. The protected `/v1/agi-control/generation` contract has since been added; it remains disabled until canonical identity, WARDEN/Governor, rate-limit, budget and audit adapters are connected.
- The OpenUI renderer is integrated, but model-authored dynamic interface generation is not yet connected.
- Existing frontend authentication / edge access protection must be independently verified before any external exposure. Same-origin validation is not authentication.
- No deployment, publication, model inference, task execution or production state change was performed.

**Current status:** frontend integration implemented and locally tested; live backend, access-control assurance and ATHENA generation remain outstanding. Keep PR #192 draft and unmerged pending the remaining gates.


### Model-generation ownership and cost gate

The existing `empire_os/llm_gateway.py` contains the internal `LLMGateway.chat()` execution facade and reuses the canonical `ModelRouter` and model registry. It must be reused; ATHENA must not create another model gateway.

The inspected Hub mounts the AGI control-plane router with `generation_service=None`. The conversation API is event normalization/readback, not a model-chat endpoint. The typed generation route now exists but remains disabled; it returns HTTP 503 until trusted adapters are injected.

Connecting model-authored OpenUI generation therefore requires a protected adapter over the existing LLMGateway, with tenant/session authentication, WARDEN/Governor policy checks, per-request token/cost ceilings, rate limits, audit receipts, prompt-injection handling and explicit model/provider allowlists. The gateway may select a provider that incurs cost. No live generation endpoint is enabled and no model call was made as part of this integration.


## 12. Protected generation endpoint — implementation increment

Added `POST /v1/agi-control/generation` as a typed, tenant-scoped endpoint contract. It accepts a bounded prompt and output-token ceiling; callers cannot select a model, provider, system prompt, tools or execution capability. Unknown request fields are rejected.

The route is **disabled by default** and returns HTTP 503 unless the Hub injects all trusted adapters. The service requires:
- Verified principal resolution with subject and tenant identity.
- An explicit WARDEN/Governor allow decision for `athena.openui.generate`, including a decision receipt and policy-owner identity.
- A read-only gateway preflight that verifies the selected model, provider credentials, pinned route receipt and worst-case cost against server allowlists and the £/$ cost ceiling before budget reservation.
- Atomic, idempotent tenant budget reservation for the preflight maximum.
- A bounded, pinned-model execution adapter over the existing `LLMGateway` (one call, no retries/fallback, same route receipt, 4,096 UTF-8 input-byte / 512 output-token ceilings).
- Budget settlement on success and reservation release on failure.

The service requires a rate-limit decision and durable pre-execution authorization audit receipt. It rejects unverified policy decisions, missing credential preflight, unapproved route receipts, invalid reservations, provider/model mismatches, missing usage receipts and costs exceeding the reserved preflight ceiling. It returns OpenUI Lang content as untrusted data for the existing allowlisted frontend renderer; it does not authorise or execute UI actions.

**Current activation state:** the bounded one-shot LLMGateway execution method is implemented and covered by tests. No verified ATHENA request-identity adapter, WARDEN/Governor decision adapter, atomic tenant generation budget ledger, production rate-limit service or durable generation audit sink was found wired into the Hub. The Hub therefore does not inject a generation runtime. Model execution remains disabled and the endpoint returns 503. No live credentials were read, no provider was called, and no cost was incurred.

This is an endpoint/service contract implementation, not a live generation capability or production security certification. The next implementation gate is to connect the canonical identity, WARDEN/Governor, tenant budget, rate-limit and durable audit owners; independently verify their live receipts and tenant isolation; then perform a controlled no-spend readiness test before any explicit activation decision.


### Focused generation-gate tests

Added service-level and gateway tests for disabled-by-default readiness, verified tenant identity, rate limiting, WARDEN policy ownership and decision receipts, policy denial before budget reservation, credential and model/cost preflight before reservation, authorization audit before provider invocation, bounded input/output tokens, pinned one-shot route receipts, model/provider allowlists, budget settlement and release on over-limit results. These use injected test doubles only; they do not call a model or provider.


### Bounded gateway implementation details

The existing `LLMGateway` now owns `preflight_bounded()` and `chat_bounded()`; no second gateway was introduced. Preflight:
- Routes only through the canonical `ModelRouter` with `untrusted_input=True`.
- Excludes models/providers outside the server-side allowlists.
- Requires verified input/output pricing and checks the maximum 4,096 UTF-8 input-byte / 512 output-token cost against the USD 0.02 request ceiling.
- Checks the selected provider credential is present without making a provider request.
- Issues a one-use, 60-second route receipt bound to tenant, subject, request ID, policy decision ID and prompt/system fingerprint.

Execution consumes that receipt once, rechecks the binding, sends one request to the pinned model/provider and disables provider retry/fallback. Success and failure receipts are written through the existing LLM receipt mechanism. Because current provider clients do not expose consistent token usage, the budget settlement is the calculated worst-case reservation, not a claim of actual provider cost.

**Runtime remains inactive:** the Hub continues to mount the router without an `AgiGenerationService`; `POST /v1/agi-control/generation` therefore returns 503. The new rate-limit, identity, WARDEN/Governor, budget-ledger and authorization-audit callbacks are contracts only until their canonical owners are connected and independently verified.


### Canonical-owner recovery crosswalk

The existing repository components were inspected rather than replaced:

| Existing component | Verified responsibility | ATHENA generation suitability |
|---|---|---|
| `SignedCrmTenantVerifier` + `EmpireDbCrmMembershipReader` | Ed25519 bearer verification, CRM-specific issuer/audience/scope, fresh tenant membership lookup | **Do not reuse as-is.** Its token audience and permission are CRM-read only; widening it would cross an existing security boundary. |
| `SignedHumanPrincipalEvidenceVerifier` + `EmpireDbHumanPrincipalReader` | Verifies first-party identity evidence and reads one tenant's already-bound human-principal evidence | **Not a request authenticator.** The reader is tenant-pinned; the writer requires separately provisioned DB authority and replay control. |
| `TenantMembership` + `authorize_tenant_resource` | Role/permission evaluation after trusted membership is obtained | Useful policy primitive, but does not authenticate a request or issue a WARDEN decision receipt. |
| `DepartmentBudgetLedger` | File-backed monthly model-token/external-cost accounting by department/work attempt | **Not the generation ledger.** It has no tenant dimension, USD reservation contract, or release/settlement lifecycle; it must not be adapted by pretending those semantics exist. |
| `outbound_governor.py` | Email/outbound-intent policy and contact safeguards | **Not WARDEN.** It governs external communications, not internal model-generation permission. |
| `saas_api_access.py` / `saas_api.py` | Caller-supplied API-access readiness previews and read-only SaaS reporting | **Not authentication or authorization.** Preview evidence cannot grant execution rights. |
| `coder.audit.AuditTrail` | Append-only local engineering task audit file | Not yet proven as a durable, tenant-scoped generation audit sink. |

No production WARDEN/Governor adapter, ATHENA-scoped identity issuer/verifier, atomic tenant generation budget ledger, or durable generation audit service was found wired into the Hub. The repository's current Hub mounts `create_agi_control_router()` with its default `generation_service=None`; the endpoint therefore remains HTTP 503.

**Correct next integration boundary:** the owners of first-party identity, WARDEN/Governor policy, tenant resource accounting and durable audit must expose narrowly scoped adapters with their own canonical receipts. Do not widen CRM scopes, repurpose outbound policy, or claim the department ledger provides tenant-level dollar accounting.
