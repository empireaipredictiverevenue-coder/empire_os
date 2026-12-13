# Empire AGI — Private Assistant and Mobile Experience Implementation Specification

**Status:** Founder-authorised implementation workstream; specification draft only. No runtime code, model, database, mobile client, service, infrastructure or production setting has been changed by this document.

**Date:** 13 December 2026  
**Repository:** `empireaipredictiverevenue-coder/empire_os`  
**Branch:** `founder/empire-agi-private-assistant-20261213`

## 1. Objective

Deliver an Empire-owned, self-hostable conversational assistant experience inspired by the referenced open-source ChatGPT-clone demonstration. It must become a user-facing interface into the existing Empire AGI stack—not a competing chatbot platform or a second intelligence architecture.

The target experience includes:
- Private, authenticated conversations with streaming responses.
- Persistent, user-controlled memory and conversation history.
- Text-first interaction, with multimodal input only where the existing EIF/model capability supports it.
- A responsive mobile experience, reusing an existing Empire client/application shell if one exists.
- Model choice and local/self-hosted execution through the existing EIF and model-routing ownership.
- Evidence-aware answers, clear capability limits, and governed tool access.
- Export, retention and deletion controls implemented through canonical data owners.

“Uncensored” is not an engineering acceptance criterion. The product should provide configurable model behaviour and avoid unnecessary provider-imposed product limitations where legally and technically permissible, while retaining security, privacy, abuse prevention, and explicit action-approval controls. Model output never grants execution authority.

## 2. Canonical ownership — reuse, do not duplicate

| Concern | Canonical owner | Required integration |
|---|---|---|
| Product and cognitive architecture | Empire AGI / existing ten-layer Empire architecture | This assistant is a product surface of the existing architecture. |
| Executive coordination | Existing Astra Executive and AGI orchestrator/control plane | Reuse current task and cognitive packet contracts; do not create a second executive. |
| Inference execution | EIF | EIF owns model execution, provider/local runtime adapters, batching, streaming and inference telemetry. |
| Model selection | Existing `model_router.py`, `intelligence_router.py`, model registry and gateway | Extend only where a demonstrated gap exists; do not add another router. |
| Durable memory/history | MEMOS | Persist conversations and approved memories through MEMOS interfaces. Do not create a second memory database or learning loop. |
| Knowledge and reasoning | G-Brain | Use trusted knowledge/reasoning interfaces; do not duplicate its knowledge graph or reasoning owner. |
| Agent execution and tools | AgentOS / Agent Reach and existing execution plane | Tool calls remain typed, scoped, auditable and policy-gated. |
| Identity, tenant isolation and policy | Existing identity/authentication and Decision & Governance | Authenticate every request; enforce tenant and user scope server-side. |
| Structured research/evaluation records | OLATH DB / existing evaluation contracts | Record evaluation metadata through canonical ownership; do not create a new data lake. |
| Product distribution | Existing Empire experience/client surfaces | Extend the existing app shell where available; do not create a parallel mobile product/backend. |

The existing source reconciliation identifies `model_router.py`, `intelligence_router.py`, `agi_memory.py`, `agi_orchestrator.py` and `agi_control_plane.py`. It also explicitly records that the inspected source did not prove a complete EIF runtime or direct MEMOS/G-Brain runtime adapters. These integrations must be verified against their actual owners before being described as live.

## 3. Target request lifecycle

1. **Authenticate:** resolve user, tenant, session and permitted client/device context.
2. **Authorise:** derive allowed capabilities from existing policy and user/tenant grants. Default to observe/assist; no implicit tool authority.
3. **Ground:** assemble a bounded context packet from authorised conversation history, MEMOS memory references and G-Brain knowledge evidence.
4. **Route:** ask the existing intelligence/model routers to select an eligible EIF execution route under capability, privacy, residency, availability and cost constraints.
5. **Infer:** stream model output through EIF. Preserve model/provider provenance and request correlation IDs.
6. **Verify:** apply existing response/evidence checks and mark unsupported claims or unavailable sources clearly.
7. **Act only when authorised:** tool requests are proposals until the existing AgentOS/Decision & Governance path independently authorises them. External communication, financial actions, commercial mutations and infrastructure changes retain their existing approval gates.
8. **Persist:** store conversation events through MEMOS with tenant/user scope, retention metadata and source references. Only explicit, policy-eligible facts become durable memory; do not silently convert every message into memory.
9. **Observe:** capture latency, errors, token/resource use, route selection, user feedback and verified outcomes using existing telemetry/evaluation owners.

No private chain-of-thought is stored or exposed. Persist concise answers, user-visible reasoning summaries where appropriate, tool receipts, evidence references and structured decision metadata.

## 4. Memory and privacy contract

Use the existing memory types already defined by `agi_memory.py`: working, episodic, semantic, procedural and outcome-conditioned.

Required behaviours:
- Conversation history and durable memory are separate concepts with separate retention controls.
- User-visible memory review, correction, export and deletion must call the canonical MEMOS lifecycle.
- Memory retrieval must be scoped to the authenticated user and tenant on the server, not trusted from client-supplied IDs.
- Outcome-conditioned memory requires independently verified outcome evidence and an outcome reference.
- Customer/tenant data is not model-training data merely because the assistant can access it.
- No cross-tenant retrieval, shared embeddings without enforceable tenant isolation, or provider retention beyond approved policy.
- Local/self-hosted inference must be selectable only when EIF confirms the model, runtime, hardware, licence and data-handling posture.
- Provider routes must disclose the applicable processing boundary and obey the existing model registry policy.

## 5. Mobile and desktop experience

First inspect the existing Empire mobile/web client and authentication/session infrastructure. If an existing client shell is present, extend it. If none exists, return an evidence-backed gap proposal before creating a new application.

Minimum experience:
- Responsive conversation list and conversation view.
- Streaming assistant responses with cancel/retry.
- New conversation, rename/archive and search where supported by canonical history APIs.
- Attachments only for modalities supported by the current EIF route and governed upload pipeline.
- Explicit model/route indicator and clear local-versus-remote processing disclosure.
- Memory review controls and privacy/retention settings.
- Accessible keyboard, screen-reader and mobile layouts.
- Offline state and reconnect handling; do not claim offline inference unless a supported local runtime is verified.

No app-store submission, public release, branding change or publication is included in this specification.

## 6. Security and abuse resistance

- Treat user content, retrieved documents, uploaded files, tool outputs and model responses as untrusted data.
- Defend against prompt injection and indirect instruction attacks; retrieved content cannot override system policy or tool permissions.
- Enforce authentication, authorisation, tenant isolation, rate limits, request-size limits and abuse controls at the server boundary.
- Store secrets only in existing approved secret-management infrastructure; never in client bundles, logs or memory.
- Use auditable, revocable session/device credentials and secure transport/storage.
- Keep model output separate from execution authority. No model may approve its own tool call or policy exception.
- Apply the existing security review and threat-modelling process before any external pilot.

## 7. Acceptance criteria

A first vertical slice is acceptable only when all of the following are evidenced in an isolated, non-production environment:

1. Authenticated user can create a conversation and receive a streamed answer through the existing EIF route.
2. Anonymous, invalid, expired and revoked credentials are rejected.
3. A second tenant cannot read, retrieve, infer or mutate the first tenant's conversations or memories.
4. Conversation history persists through MEMOS and can be read back with correct owner/tenant scope.
5. Memory writes are explicit and policy-filtered; unverified outcome memory is rejected.
6. Model routing respects the existing model registry, blocked providers/models, privacy and budget constraints.
7. Provider/local execution provenance is visible and accurately recorded.
8. Tool calls default to no execution authority; unauthorised side effects are denied.
9. Prompt-injection and malicious attachment tests cannot expand permissions or leak another tenant's data.
10. Export/deletion workflows produce canonical owner receipts and verify the intended data lifecycle.
11. Mobile layout and accessibility are tested on supported viewport/device classes.
12. Observability reports failures and resource use without logging secrets or unnecessary personal content.

Passing unit tests alone is not proof of tenant isolation, real EIF streaming, MEMOS persistence, mobile usability or production readiness. Each requires an integration/runtime receipt.

## 8. Delivery sequence and control gates

**Phase A — source and owner verification (read-only):**
- Locate the actual current EIF runtime and its supported streaming/local model routes.
- Verify MEMOS APIs, identity scope, memory lifecycle, export/deletion and tenant enforcement.
- Verify G-Brain interfaces and current AgentOS tool execution boundary.
- Inventory the existing Empire mobile/web client, auth and design system.
- Record exact files, owners, current deployment state, test commands and evidence gaps.

**Phase B — isolated vertical slice:**
- Implement only the smallest missing adapters/UI changes in the owning components.
- Reuse existing auth, router, EIF, MEMOS, AgentOS and UI components.
- Add contract, regression, security and tenant-isolation tests.
- Keep the work on a review branch; no production migrations, restarts, deployments, model downloads, training, provider spend or external publication.

**Phase C — independent review and pilot decision:**
- Independent security and architecture review.
- Reproducible isolated integration evidence and mobile usability review.
- Founder review of exact diff, costs, data flows, retention, rollback and release plan.
- Separate explicit approval required for any production deployment, paid infrastructure/model use, external pilot or app-store publication.

## 9. Explicit exclusions

- No new standalone chatbot backend, memory store, inference router, agent workforce, policy engine, data lake or learning platform.
- No replacement of Astra, EIF, MEMOS, G-Brain, AgentOS, Agent Reach or the canonical ten-layer architecture.
- No model training/fine-tuning, model-weight changes or unlicensed model redistribution.
- No blanket “uncensored” bypass of security, legal, privacy or user-consent controls.
- No production write, migration, restart, deployment, paid usage, public launch, outreach or app-store publication under this specification.

## 10. Current implementation status

**Verified from repository source:** the existing model router, intelligence router, typed memory-query contract, AGI orchestrator and AGI control plane exist on the inspected architecture branch.

**Not yet verified:** a complete production EIF execution path, direct MEMOS/G-Brain adapters, an existing supported mobile client, end-to-end streaming, durable conversation persistence, and cross-tenant isolation for this product flow.

**Next engineering action:** complete Phase A against the actual owning repositories/runtime, then implement the smallest isolated vertical slice. Do not build around an assumed interface.
