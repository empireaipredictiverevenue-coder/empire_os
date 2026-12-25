# Empire AI Master Execution Tracker

**Status:** ACTIVE — single working tracker for the Empire AI master integration workstream  
**Accountable engineering owner:** ATHENA — Chief AI Architect and operational owner  
**Founder authority:** Strategy, priorities and reserved approvals  
**Working branch:** `work/empire-ai-master-integration-20261225`  
**Baseline commit:** `3bfed7a2699039a076d8eca4c1dacd11aab15366`

This tracker records delivery state and evidence. The repository already contains the canonical checklist at `docs/MASTER_REMAINING_CHECKLIST.md`, its parser at `empire_os/master_execution_ledger.py`, and the read-only Founder API at `empire_os/founder_execution_ledger_api.py`. This document is an integration-workstream view only; it does not replace or duplicate that ledger, the Founder Directive OS, execution-plane architecture, component owner records or runtime truth. The checklist says it was last reviewed 2026-10-17, so its checked states are historical until revalidated. The runtime progress, capability registry and task-monitor artifacts referenced by the Founder API were not present at the inspected branch paths; live ledger state is therefore not verified. Update canonical owner records where available and link evidence here.

## Operating constraints

- Finish and integrate existing work; no duplicate agents, factories, databases, runtimes or knowledge stores.
- Retrieve original source, decisions, approvals and worktree state before changing a component.
- Keep ATHENA as the sole accountable integration owner. Specialists are bounded workers under ATHENA.
- Preserve dirty worktrees, branch history, backups and rollback options.
- No reset, force-push, history rewrite, destructive change, migration, restart, deployment, spending or external action without the applicable founder approval.
- Use GitHub source, branches, focused tests and CI for engineering; local C: capacity is not a prerequisite for source-controlled changes.
- A source file or passing test does not prove a live runtime. Report implementation, tests, integration, independent verification and production state separately.
- Prioritise work that completes existing customer-facing capability or removes a registered blocker to revenue.

## Ordered delivery sequence

| ID | Priority | Workstream | Current evidence / gap | State |
|---|---:|---|---|---|
| P0.1 | P0 | Canonical source baseline | Advanced EmpireOS branch identified at baseline commit above. `main` and advanced branch are divergent: advanced branch is 4,886 commits ahead and 2 behind. | IN PROGRESS |
| P0.2 | P0 | Divergence reconciliation | The two commits unique to `main` add then revert the same BTMI readiness file. No merge is justified by those changes; preserve both histories and verify the compare again before any integration decision. | EVIDENCE RECOVERED |
| P0.3 | P0 | Existing owner records | Canonical checklist `docs/MASTER_REMAINING_CHECKLIST.md` and parser/API are present. The checklist contains 884 items (597 checked, 287 open) but is marked last reviewed 2026-10-17; counts and checked states are historical, not current completion proof. | RECOVERED — REVALIDATION REQUIRED |
| P0.4 | P0 | Existing AgentOS source | Advanced branch contains 74 agent source modules under `empire_os/agents/` (plus SOUL/skill assets), a typed worker/execution plane, identity evidence, AGI control/memory contracts, Graphify adapters and six `factory_hybrid_*` modules. The execution-plane modules and focused tests were inspected on 2026-12-25; contracts include observe/internal-write routing, scoped mutation paths and leases, capability checks, proposal verification and explicit no-production-authority outputs. These are source-level contracts, not proof of live agents or factories. | SOURCE RECOVERED — RUNTIME UNVERIFIED |
| P0.5 | P0 | Factory boundary | `execution_plane_dispatcher.py` routes only observe/internal_write, rejects consequential work, requires allowed paths and mutation leases for code writes, checks builder capability, and verifies proposal candidates before any candidate gate. `execution_plane_verification.py` keeps production promotion false and requests Promptfoo for AI-behaviour changes. Focused tests exist, but were not executed in this source audit. SkillForge remains observe/review-only; six Hybrid Factory modules are guards, not a complete autonomous factory. | PARTIAL IMPLEMENTATION — END-TO-END PROOF OPEN |
| P1 | P1 | ATHENA source and authority | Founder-approved ownership: ATHENA is sole accountable architect/engineering owner. A 2026-12-25 GitHub repository/tree-path audit covered the accessible candidate repositories; no canonical ATHENA source path was identified. GitHub code-search indexing is unavailable for these repositories, so absence is not proven. Do not substitute Hermes, generic agents or an unverified source. | BLOCKED — ORIGINAL SOURCE / OWNER RECORD RECOVERY |
| P2 | P2 | Agent Factory | Skills Forge source and governed review workflow are recovered. Complete factory lifecycle, canonical registry, identity, permissions, orchestration and runtime proof remain to be reconciled. | INCOMPLETE |
| P3 | P2 | Software Factory | Existing EmpireOS execution-plane architecture and worker contracts are recovered. End-to-end factory lifecycle and actual worker execution/runtime proof remain incomplete. | INCOMPLETE |
| P4 | P3 | GHOST | Founder-approved product/role boundary: GHOST is the autonomous operator and user-facing experience. The original Dot/GHOST runtime remains unidentified. A first bounded mission-contract implementation now exists on the isolated engineering branch; it is not a replacement for the original agent and is not integrated with live identity, memory, sensory or execution runtimes. | PARTIAL IMPLEMENTATION — ORIGINAL SOURCE / RUNTIME RECOVERY OPEN |
| P5 | P3 | Open Commander / JEVOS / ORVEX | Open Commander source exists in its own repository and local worktree; preserve its untracked work. No canonical JEVOS source/runtime was identified in the 2026-12-25 candidate tree scan. ORVEX remains a separate recovered prototype with production-hardening gaps. | INCOMPLETE — OWNER/INTEGRATION PROOF OPEN |
| P6 | P3 | Knowledge and memory | Reconcile MEMOS, G-Brain, OLATH, Graphify and Economic Memory as distinct existing components. Preserve provenance and do not conflate catalogues with live memory or runtime. | INCOMPLETE |
| P7 | P3 | EIF and cognitive architecture | Existing EIF source and 19-stage cognitive architecture evidence exist; production execution, inference, persistence and integration contracts require verification. | INCOMPLETE |
| P8 | P4 | Integration and evaluation | End-to-end headless workflows, identity/tenant isolation, model/tool routing, durable memory, audit, recovery and independent evaluations remain to be demonstrated. | NOT VERIFIED |

## Immediate P0 actions

1. Reconfirm the exact advanced-branch head and current `main` comparison.
2. Reconcile repository-level instructions and the canonical checklist/parser/API. Retrieve the current production checklist and runtime progress artifacts from their actual deployment source; do not infer live state from this historical Git snapshot.
3. Build the source-to-component map for ATHENA, Agent Factory and Software Factory using the recovered paths, interfaces, tests and owner records.
4. Reconcile the 74 agent source modules, SOUL assets, registry definitions and runtime identities without summing overlapping catalogues or equating declarations with running instances.
5. Inspect existing Agent Factory and Software Factory components and their focused tests before proposing any code change.
6. Preserve all existing branches and dirty worktrees. Use a dedicated task branch and scoped commits.
7. Start implementation only after the original component and smallest safe change are identified.


## 2026-12-25 source audit — evidence update

- Inspected `empire_os/agent_execution_plane.py`, `empire_os/execution_plane_dispatcher.py`, `empire_os/execution_plane_verification.py`, `empire_os/execution_result_reconciler.py` and focused tests on the working branch. The dispatcher accepts only `observe` / `internal_write`, rejects consequential requests, requires explicit allowed paths and mutation lease resources for code writes, checks builder capability and returns candidate-only verification states. Its verification plan keeps production promotion disabled and requires Promptfoo for AI-behaviour changes. This confirms source contracts only; no tests were run and no runtime was exercised in this audit.
- The canonical `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md` is dated 2026-09-25 and still describes ASTRA as the executive layer and Supabase as canonical data. Current `AGENTS.md` / Founder Directive instructions instead identify EmpireDB as canonical business data, while the latest founder-approved operating architecture assigns ATHENA as accountable architect and GHOST as the autonomous operator product. Treat the old architecture document as requiring owner-led reconciliation; do not silently implement from its stale authority/data diagram or rewrite it before the original owner/source is recovered.
- Accessible GitHub repository inventory and candidate tree-path scans were checked for ATHENA, GHOST and JEVOS. No canonical ATHENA or JEVOS source path was found. The old `empire-architect/empire-ai/src/components/GhostLedger.js` is a revenue-ledger UI component, not the approved GHOST autonomous operator. GitHub code-search indexing was unavailable, so the scan is not proof that no source exists elsewhere.
- No application code was changed, no focused tests or CI were run, no PR or merge was created, and no deployment or runtime action occurred. The only change in this workstream remains this tracker document on the dedicated branch.

## Completion evidence required

A workstream is complete only when its original source and owner are identified; its contracts and dependencies are reconciled; existing implementation is integrated; focused tests and CI evidence are recorded; runtime behaviour is independently verified where applicable; security, authority and recovery boundaries are checked; and the owner record is updated.

## Status vocabulary

- **NOT STARTED** — no current work.
- **IN PROGRESS** — active bounded work with an identified owner.
- **INCOMPLETE** — source or partial implementation exists; acceptance evidence is missing.
- **BLOCKED** — a specific external dependency, access or authority prevents progress.
- **TESTED** — stated tests passed; this does not imply runtime or production verification.
- **VERIFIED** — required independent evidence supports the stated outcome.
- **FOUNDER APPROVED** — explicit approval for the stated scope only.
- **LIVE** — production behaviour directly verified.
- **COMPLETE** — all acceptance criteria met and evidence linked.

## Canonical references

- [Founder Directive OS](../docs/FOUNDER_DIRECTIVE_OS.md)
- [Agent & Tool Execution Plane Architecture](../docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md)
- [Repository engineering instructions](../AGENTS.md)



## 2026-12-25 repository-instruction reconciliation

- Re-read the working branch's root `AGENTS.md` (blob `75e33a7eb7300a13a356858716c37cde8021d8a9`). It confirms EmpireDB PostgreSQL as canonical business data, `EMPIRE_DATA_BACKEND=empiredb`, Supabase as legacy/recovery evidence only, default autonomous authority OBSERVE, and founder gates for migrations, restarts, live execution, outbound and financial actions. It also requires explicit owner/path scope, preservation of dirty work, and prohibits broad staging or destructive cleanup.
- The root instructions retain historical ASTRA Phase 4 roadmap language, while the later founder-approved operating decision assigns ATHENA as sole accountable architect/engineering owner and GHOST as the autonomous operator product. The later founder decision governs ownership; the older roadmap wording is not authority to reassign ATHENA's scope or substitute ASTRA/Hermes.
- Rechecked branch divergence: advanced branch remains 4,886 commits ahead of `main` and 2 behind; the dedicated tracker branch remains 4 commits ahead of the advanced baseline and 0 behind, with only this tracker document changed. No merge or rebase is justified by this check.
- This was a read-only instruction and ref audit before this documentation update. No application code, production data, runtime state, or authority settings were changed. No tests or CI were run because this is a documentation-only evidence update.


## 2026-12-25 ATHENA / GHOST source-recovery evidence

- GitHub organisation commit search surfaced one relevant ATHENA-labelled implementation in `empireaipredictiverevenue-coder/open-commander`: commit `560db19e400671809676d6756972d0e064ebf343`, “Connect Colab Qwen to Open Commander and add ATHENA model benchmark”. It adds `scripts/athena-benchmark-cases.mjs`, a routed model benchmark runner, comparison script, tests, and a Colab bridge through Open Commander's existing LLM Router. The seven cases cover evidence-limited reasoning, uncertainty, approval boundaries, tenant isolation, operational truth, specialist coordination and autonomous-operator design.
- This is a **model-level benchmark harness**, explicitly scoped in its own README and runner to “model-only; no tools or agent execution”. The deterministic rubric tests do not prove ATHENA agent implementation, autonomous tool execution, end-to-end delivery, or production readiness. The README explicitly says a full ATHENA agent benchmark is still subsequent work. Do not mistake this benchmark for ATHENA's canonical source/runtime.
- The same commit's code and documentation were read from the `master` ref. No benchmark was executed in this audit; the commit's presence is source evidence only.
- GitHub organisation commit search also surfaced `empireaipredictiverevenue-coder/predictive-cloud` commit `f25b6c44ad0df8061e2a2ed591d3b970eb779a5f`, titled “Removed ghost workflow files for Coolify launch”. Its only changed file is deletion of a generic `.github/workflows/deploy.yml` Vercel workflow. This is unrelated to the approved GHOST autonomous operator product and is not GHOST source.
- Current source-recovery conclusion: ATHENA model benchmark exists in Open Commander; canonical ATHENA agent source/runtime remains unlocated. The predictive-cloud “ghost” commit is a naming collision, not GHOST. Continue looking for the original isolated-development archive and canonical ATHENA/GHOST source; do not build substitutes from these unrelated assets.
- No application code or runtime changed. This tracker-only evidence update is not a source recovery completion and does not authorize deployment or execution.


## 2026-12-25 expanded repository and archive search

- Re-listed the authenticated GitHub owner's accessible repositories: 36 repositories were returned. Repository-name searches for ATHENA, GHOST, JEVOS and operator-agent terms returned no matching repositories. This is repository discovery evidence only; repository-name searches do not search source code.
- Read README files from additional plausible repositories not covered by the earlier candidate set. `EmpireHermes` identifies itself as the Nous Research Hermes Agent distribution, not the founder-approved ATHENA implementation. `IFOS` identifies itself as the Empire Inference Fabric product programme, not GHOST. `test-hermes-backup` identifies itself as a backup of the Hermes home directory. `empire-engine-core` and `empire-ai-core` currently expose generic Next.js starter READMEs. `empire-ai-os` describes a predictive-revenue multi-agent orchestrator, but its README alone does not establish canonical ATHENA ownership or implementation. No substitution or integration was made.
- GitHub code search returned no results for ATHENA agent runtime, GHOST autonomous operator, or JEVOS browser/desktop operator queries. The relevant repositories report code-search indexing unavailable, so these empty results are not evidence of source absence.
- Library title-only searches for the exact `GHOST-Isolated-Development.zip` filename and close variants returned no result. This does not establish that the archive is absent from local Downloads or another unindexed source. No archive bytes were available to inspect or materialize.
- Search boundary: source recovery remains open. The next reliable step is to inspect the original archive or recover its exact location from the computer once the new Desktop Commander account/device access is verified. Do not rebuild ATHENA/GHOST from Hermes, IFOS, the model benchmark, or generic orchestrator assets.
- No application code, tests, runtime, data, authority settings or deployment state changed. This update records repository discovery only.


## 2026-12-25 GHOST isolated archive recovery

- The exact archive `C:\Users\thepr\Downloads\GHOST-Isolated-Development.zip` was located on the founder's ApexEngine device after the new Desktop Commander account was verified. Archive metadata: 22,867 bytes; created 2026-12-08. The archive was read/listed without modifying it.
- The archive contains a **development-only foundation pack**, not the original GHOST/Dot implementation source: README, system-boundary and recovery documents, provider-neutral session and tool-capability contracts, one reference envelope normalizer, synthetic Gemini/Claude fixtures, acceptance plan, and two research/recovery notes. It explicitly states no production connectivity, no server access and no secrets; it says GHOST is the existing Empire AI personal agent previously called Dot.
- The README and recovery checklist explicitly state the canonical Dot source snapshot has not yet been received, and warn not to recreate Dot from memory. The recovery note identifies historical candidate components (`agent_core.py`, `agi_memory.py`, `agent_web.py`, `ops_mcp.py`), but states their current source revisions and canonical ownership have not been independently re-read. It also distinguishes MEMOS conversational continuity from Economic Memory verified outcomes and Direct Commander governed execution.
- Extracted the archive into a new uniquely named system temporary verification directory (leaving the ZIP untouched) and ran the included Python standard-library unit tests: **7/7 PASS** in 0.038 seconds. These tests cover only the reference request-envelope normalizer, trusted principal/conversation injection resistance, empty/missing fields, unsupported interface and capability-claim handling. They do not prove GHOST runtime, authentication, persistent memory, provider connectivity, tenant isolation in a live store, tool execution or production readiness.
- The archive's own recovery checklist still leaves clean Dot source snapshot, source-contract verification, local adapter implementation, Gemini/Claude adapter tests and cross-provider continuity test unchecked. The acceptance plan also requires real identity, memory, tenant isolation, prompt-injection, audit, reliability and release-gate evidence.
- **P4 disposition refined:** the GHOST isolated development foundation and reference contract are recovered and its seven tests independently pass. The canonical GHOST/Dot implementation remains outstanding. This is not a greenfield authorisation; next step remains locating the exact canonical source repository/snapshot and reconciling it against the already documented EmpireOS/MEMOS/Economic Memory/Direct Commander boundaries.
- No production server, database, credentials, Antigravity settings, live service, repository application code or deployment was changed. No provider adapter or integration was implemented. Only the tracker document was updated after verification.


## 2026-12-25 GHOST-to-existing-EmpireOS source reconciliation

- Re-read the current source files on the integration branch named by the isolated archive's recovery note. Blob evidence: `empire_os/agent_core.py` `71addc9a651de2b08ae353f124f60f179e9e2640`; `empire_os/agi_memory.py` `23c316361ea5088ca80cb69096d9e62be9d33063`; `empire_os/agent_web.py` `5dd4d04c56cfbfb3625d16c57178592868b05e94`; `empire_os/ops_mcp.py` `625f5f7fee62b521cf3b12f03c4b7f4cb6c6c7fa`.
- `agent_core.py` is a legacy base observe/reason/act loop with Ollama and OpenAI-compatible provider clients, health/backoff logic and agent context. It includes historical hard-coded secret-file locations and a `.env` loader path; it is not a GHOST-specific principal/session implementation. Do not import this module wholesale into the new GHOST boundary without a security/ownership review.
- `agi_memory.py` defines typed, task-scoped retrieval query contracts and evidence-gated memory-item review. It explicitly returns `retrieval_only=true` and `execution_authority=none`; it does not implement persistence or MEMOS itself. Outcome-conditioned memory requires verified outcome and outcome reference; synthetic outcome memory is rejected.
- `agent_web.py` is a read-only public capability catalogue for WebMCP/MCP/A2A discovery. Its A2A card currently names “Empire Astra Intelligence Agent”; this is another historical authority/name artifact that must not override the later founder-approved ATHENA/GHOST ownership boundary. It is not the personal GHOST agent runtime.
- `ops_mcp.py` is a separate Empire remote-operations MCP service with request audit, a static bearer-token verifier when configured, narrow operational wrappers, file-write capability and a privileged service-control path that distinguishes preview from execute and checks an allowlisted unit. It is not a personal agent or memory owner. Its authentication, per-provider identity, capability scoping and approval evidence require review before any GHOST adapter could call it. No connection was made.
- The source files establish reusable historical components, not the canonical GHOST/Dot implementation. No verified call chain from authenticated user → GHOST identity/session → MEMOS → model routing → tool broker → approval/audit was established by these reads. MEMOS implementation and Economic Memory read contract remain unverified at current source revision.
- **P4 next slice:** continue tracing the actual existing session/identity, memory, model-router and approval/audit call sites from source and owner records; identify the canonical Dot/GHOST source owner. Only then define the smallest adapter seam. Preserve the existing reference tests; do not duplicate agent loops, memory databases, orchestration or execution services.
- No code changed and no tests were run for these four EmpireOS modules. The only change was this tracker evidence update. No production or runtime access occurred.


## 2026-12-25 MEMOS source recovery and identity/session/model trace

### MEMOS source provenance recovered

- Located the existing local clone `C:\\Users\\thepr\\MEMOS-source-repo`. Its configured remote is `empireaipredictiverevenue-coder/empire-ai-os`. The current local `main` worktree is at `76476d3` and has pre-existing staged deletions; do not switch branches, reset, restore, clean or otherwise alter it.
- The remote recovery refs are separate preservation branches: `backup/memos-20261203` at `4886a5d` and `backup/memos-20261207-current-worktree` at `bea5aae`. They are recovery records, not production release branches.
- The 3 December checkpoint preserves source `recovery/memos/20261203/source/empire_os/conversation_continuity_adapter.py`, its tests and the product contract. Its README identifies the original MEMOS owner worktree as `/home/ubuntu/.codex/worktrees/94b2/knowledge_vault_v1_20261013`, branch `feature/empire-memoryos-adapter-20261201`, base commit `5bdaa26e2aae6e65f4051636db8495a006c3f0e8`. The checkpoint reports 23 passing tests on an isolated PostgreSQL 18/OLATH suite for that earlier candidate and explicitly lists production identity/consent, revocation, retention/erasure, semantic conflict inference, real inference benefit and deployment as unproven.
- The 7 December exact uncommitted owner-worktree snapshot is `recovery/memos/20261207/MEMOS_current_worktree_recovery_20261207.zip`, blob `cc3c0b9748b928d52c98ebc0d01967344b0532a5`, 136,839 bytes. Its archive SHA-256 is `6324df49df8f2f9fb5264ff2ba539be2f521caa2c7fe7350801ec4a0dafb96f8`. The archive says it contains the exact tracked diff against base `5bdaa26e2aae6e65f4051636db8495a006c3f0e8`, complete copies of seven changed files, and no staged changes in the original owner worktree.
- Recovered a separate copy to `Z:\\EmpireRecovery\\MEMOS-source-recovery-20261225\\`; the original repository and archive were not modified. Independent SHA-256 verification matched the archive README. All 7 extracted file hashes matched `manifest.json`; `patch.diff` SHA-256 matched `e9196e1684b92a8637485d914cce8d1a4d9478e7af5475e09d407eb89b302f0f`. Manifest records `tracked_diff_check=PASS` and a basic secret-marker scan PASS. This verifies artifact integrity, not source correctness or production security. The patch has not been applied.
- The recovered 7 December adapter is 118,920 bytes / 2,118 lines. It contains provider export translation (ChatGPT/Claude), message ancestry and immutable revision reconciliation, source-qualified evidence capsules, project membership, search/rebuild/reconstruction, owner-policy seams, retention review, segmented evidence, bounded agent delivery and a PostgreSQL repository candidate. It is not the Dot/GHOST agent implementation.

### Identity, session and memory boundary

- MEMOS `OwnerContext` carries tenant, principal, purpose, consent reference and an `authorized` assertion. The source explicitly treats that assertion as caller data, not authentication.
- The PostgreSQL candidate opens a serializable transaction, resolves a protected `current_binding()` using the database's `session_user`, checks tenant/project/principal/purpose/consent binding, takes an owner-installed grant-row lock, validates current operation/expiry/revocation and segment scope, sets only a transaction-local schema search path, rechecks policy before commit, and closes/rolls back the connection on failure.
- The candidate's own architecture document states that the owner must still supply real principal authentication, current purpose-specific consent, protected grant issuance/revocation, project/segment entitlements, least-privilege database roles/RLS, safe pooling, retention/deletion and audit. The fixture's synthetic grant and session_user bindings are not a production identity or consent provider. No production migration, grants, connection, database or deployment are authorized or present in this recovery.
- The 7 December QA runtime note labels its intake a synthetic isolated fixture, not live or independently verified against original runtime receipts. The earlier 31-pass/1-skip receipt relates to a separate disposable fixture and does not establish production consent or entitlement. No real runtime observation was promoted into verified memory.
- Current EmpireOS integration branch contains no MEMOS implementation module/path. It contains `agi_memory.py`, which is retrieval-policy/query construction only and explicitly does not persist; `economic_memory.py` remains a separate verified-outcome owner. The documented AgentOS/G-Brain bridge `agent_os_memory_bridge.py` is not present in the current branch tree; `docs/architecture/agent_context_lifecycle_v1.md` is present. Do not conflate that task-context lifecycle with MEMOS cross-provider continuity.
- `conversation_os.py` / `conversation_api.py` are commercial Conversation OS/CRM read and provider-event surfaces, not GHOST's personal chat session store. `tenants.py` is a SQLite-backed tenant store and is not a replacement for canonical EmpireDB authority.

### Identity and model-routing component trace

- `a2a_identity.py` / API / transport verify signed external-agent claims with freshness and nonce/replay controls. They are not a general authenticated human principal or GHOST cross-provider session.
- `agent_peer_identity.py`, `agent_runtime_identity_evidence.py` and `agent_identity_root_adapter.py` provide read-only OS process provenance for pinned existing workers. Their own responses explicitly leave authenticated agent count, tenant binding, broker registration and execution authority false/none.
- `predictive_cloud_founder_session.py` implements an audience-bound, founder-only Data Cloud token exchange with live membership/entitlement checks. It is a product-specific precedent, not a general GHOST session issuer. `tenant_isolation.py` is a commercial tenant-resource membership check.
- `model_registry.py` + `model_router.py` select policy-eligible models by capability, health and budget; `intelligence_router.py` selects deterministic Quant Brain or the LLM gateway; `llm_gateway.py` executes the selected provider/model and records route receipts. This is the existing central routing path to reconcile with GHOST.
- Legacy `agent_core.py` has an in-memory `AgentContext` (cycle/state/last result) and defaults directly to OllamaClient with separate provider clients. It does not provide persistent human sessions or MEMOS continuity. Do not create another GHOST model router or bypass the central gateway without owner-approved evidence.
- No verified end-to-end call chain yet connects authenticated human principal → one canonical GHOST/Dot identity and conversation → MEMOS owner boundary → central model router/gateway → governed tool broker → approval/audit result.

### Dot source recovery disposition

- Additional read-only local filename searches covered the relevant Downloads, Freebuff workspace, Empire AI app/backend, local source repositories, Codex session directory and Antigravity brain directories; no Dot/GHOST source-named file was found. The local `empire-ai-app` is a default Next.js starter; `empire-ai/backend/src/server.js` is empty; `empire-protocol/hermes-bot/index.js` is a simple Google Drive sync/self-heal timer and is not the Dot agent. These are naming/path exclusions, not proof that no source exists elsewhere.
- GitHub organisation code searches for MEMOS/Dot returned no indexed matches; search responses were incomplete and do not prove absence. Prior repository tree scans likewise did not identify canonical Dot/GHOST source.
- **MEMOS source is now recovered and integrity-verified; original Dot/GHOST implementation and named owner remain unlocated.** Do not reconstruct Dot from memory or promote MEMOS as Dot.
- No application source, MEMOS patch, production identity, session, memory store, model route, tool connection, migration, runtime or deployment was changed. The only EmpireOS change for this audit is this tracker update. No new test run is claimed for the recovered 7 December MEMOS worktree snapshot.


## 2026-12-25 model gateway and local engine exclusion audit

- `ModelRouter.route()` selects a currently eligible model using task/capability signals, reasoning pressure, runtime health evidence, configured quality priors and per-query cost limits. `LLMGateway` executes the selected route with bounded fallback and records an append-only JSONL receipt.
- The current `LLMGateway._client()` has direct adapters for Llama.cpp, Ollama, OpenRouter, OpenCode Zen, OpenAI-compatible endpoints and Gemini. It has no direct `anthropic` / Claude provider branch. Claude may be selectable through an OpenRouter model entry, but no native Claude provider/session adapter is established by this code.
- `LLMGateway._receipt()` records timestamp, task, route, provider, model, router score, reasoning prior, estimated cost, success, attempt, latency and bounded error. It does not bind the receipt to authenticated principal, tenant, conversation ID, session ID, consent reference or GHOST request ID. The gateway is a model execution/routing seam, not conversational session persistence or cross-provider continuity.
- `intelligence_router.py` sends quantitative tasks to deterministic Quant Brain by default and delegates LLM selection to the existing ModelRouter. Preserve this routing owner.
- The recovered GHOST archive supplies only Gemini/Claude-shaped synthetic fixtures and reference envelope normalization; it does not supply native provider adapters, credential handling, session continuity or an actual provider call chain.
- A separate local-only repository `C:\\Users\\thepr\\OpenCode\\empire-engine` was inspected as a possible source. Its README identifies it as a generic enterprise engine foundry, explicitly says MEMOS/G-Brain/Search Fabric/specialist adapters remain isolated, and says no live provider invocation exists. Its `LearningMemory` is a separate tenant/engine SQLite learning store, not MEMOS. Local Git state is branch `master`, HEAD `0675a49`, no remote configured, and a dirty worktree with multiple modified files plus untracked `attestations.py`; preserve all of it. It is not the original Dot source and must not be transplanted as a GHOST or MEMOS replacement.
- The older local `OpenCode\\EmpireOS-Revenue-Diagnostics` tree contains B2B lead/MCP routing (`agent_copilot.py`), an Ollama-backed `agi-scout` / `agi-marketing` service (`agi_agent_service.py`) and a synthetic fleet hangout agent. These are legacy commercial/worker agents, not the personal Dot implementation. The separate `empire-protocol/hermes-bot` file is a periodic Google Drive sync/self-heal stub, not Dot.
- **Current GHOST integration gap is now precise:** a verified human principal/session issuer and cross-provider conversation binding are absent; MEMOS source is recovered but not integrated; central gateway routing exists but does not record GHOST identity/session correlation and lacks a direct Claude adapter; governed tool invocation remains a separate approval/audit boundary. No complete end-to-end path is established.
- No source changes, test runs, provider calls, credentials, database access, runtime activation or deployment occurred in this audit. This tracker is the only changed EmpireOS file.


## Founder decision — rebuild Dot as GHOST without losing identity (2026-12-25)

**Decision:** Do not block the product indefinitely on locating the original Dot code. Reconstruct the existing personal-agent product under its approved name **GHOST**, using the recovered GHOST contracts, the recovered MEMOS source and existing EmpireOS owners. This is the continuation of Dot, not a second agent, a replacement product or permission to discard any original source if later recovered.

**Accountability:** ATHENA remains the sole accountable architect and engineering/operational owner. This tracker records the founder decision and acceptance constraints; it does not reassign implementation ownership to this tracker author or another agent.

### Preservation requirements — non-negotiable

1. Preserve the Dot → GHOST identity lineage in source documentation, version history and migration/compatibility notes. If the original Dot source is later found, retain it as an immutable provenance snapshot and reconcile it; do not overwrite or silently discard it.
2. Preserve the recovered 8 December GHOST isolation pack and 7 December MEMOS snapshot with their original hashes, manifests and source provenance. Keep the verified recovery copy under `Z:\\EmpireRecovery\\MEMOS-source-recovery-20261225\\`; do not modify the original ZIP or local source worktrees.
3. Use one canonical GHOST implementation and one provider-neutral conversation/session identity. Gemini, Claude and other approved interfaces are providers to the same GHOST identity—not separate agents, transcript stores or memory owners.
4. MEMOS remains the sole owner of cross-provider conversational continuity, ancestry, versioned state and memory. Economic Memory remains the owner of verified economic outcomes. Do not add a GHOST transcript database, second memory engine or duplicate economic ledger.
5. Reuse EmpireOS identity, context, intelligence, model registry/router, LLM gateway, audit and execution-plane owners. Do not bypass the central gateway or create a competing model router.
6. Keep Direct Commander separate as the governed execution component. GHOST may propose tool actions; it cannot manufacture approvals, expand capabilities from model output or invoke arbitrary shell/write tools.
7. Maintain fail-closed behaviour: if principal authentication, tenant binding, current consent, canonical conversation resolution, memory entitlement or approval evidence is absent, do not retrieve sensitive context or execute consequential actions.
8. Preserve conversation ancestry and user corrections across provider changes. Provider failure/retry must not fork canonical state or duplicate side effects. Use idempotency and reconciliation at the existing owners' boundaries.
9. Keep implementation isolated from production credentials, endpoints, databases, queues and runtime. No production integration, migration, service activation, deployment, external sending, financial action or permission expansion is authorised by this decision.

### Ordered reconstruction gates for ATHENA

- **G0 — Preservation baseline:** freeze and hash the GHOST contract pack, MEMOS recovery snapshot, source manifests, existing owner modules and relevant test fixtures. Record provenance and restore instructions.
- **G1 — Existing-owner interface map:** inspect and document actual interfaces for authenticated principal/tenant, session/conversation resolution, MEMOS read/write/version APIs, Economic Memory authorised read, model routing/gateway, Direct Commander proposal/approval, audit and recovery. No guessed adapters.
- **G2 — Canonical GHOST core:** implement the smallest provider-neutral request/response and policy orchestration layer using typed contracts and dependency-injected ports to existing owners. No new persistence or credential authority.
- **G3 — Provider adapters:** implement Gemini and Claude format translation only after the real gateway/provider contracts are proven. Both resolve to the same principal and canonical conversation. Provider payloads never supply trusted identity, tenant, conversation or capabilities.
- **G4 — Context continuity:** connect to MEMOS only through its verified owner API; test ancestry, revisions, correction precedence, consent expiry/revocation, retention and cross-provider continuation. Keep Economic Memory read-only and evidence-gated.
- **G5 — Governed actions:** expose typed proposals only through the existing tool/approval boundary. Test read/propose/execute separation, denied unapproved writes, idempotency and audit correlation. No direct Commander activation in this stage.
- **G6 — Headless acceptance:** run deterministic tests with test doubles and isolated fixtures for identity spoofing, cross-tenant access, provider switch, missing/revoked consent, memory outage, provider timeout, replay/duplicate requests, prompt injection, approval spoofing and audit completeness. Add independent review and reproducible recovery.
- **G7 — Release readiness:** only after local acceptance and independent review, prepare a separate evidence-based release proposal. Production connectivity/deployment remains a new explicit founder approval gate.

### Definition of "not lose it"

- Canonical source in version control; immutable source snapshots and SHA-256 manifests for recovered originals.
- Documented component owners, interface contracts, schema/version compatibility and data lineage.
- Automated backup and restore verification for source and configuration; no secrets in source or recovery archives.
- Tests prove provider switching retains the same canonical conversation and memory ancestry.
- Rollback path preserves original snapshots and never destructively replaces source.
- Release evidence distinguishes source complete, tests passed, independently reviewed, founder-approved and live.

**Current state:** Founder has authorised reconstruction of the existing Dot product as GHOST under the constraints above. This is an implementation direction, not a claim that GHOST has been rebuilt. Original Dot source remains unlocated. No application code or production runtime has been changed by recording this decision.


## Founder enhancement directive — GHOST qualities and capability standard (2026-12-25)

**Objective:** Reconstruct Dot as GHOST and raise it to a dependable, high-agency personal AI operator: context-aware, deeply capable, consistent across models, useful across modalities, and able to complete governed work end-to-end. Capability must be earned through verified interfaces and evidence; do not simulate capabilities or claim integrations that are not connected.

### Product qualities — acceptance standards

1. **Continuity:** remembers approved long-term context through MEMOS; retrieves the right evidence; distinguishes facts, preferences, decisions, hypotheses and stale information; respects corrections and deletion/retention rules.
2. **Identity consistency:** one GHOST identity and one canonical conversation across Gemini, Claude and future providers. Provider changes must not change its relationship, permissions, memory or active task.
3. **High-quality reasoning:** decomposes complex goals, identifies dependencies and constraints, checks assumptions, performs calculations, compares alternatives and states uncertainty. Uses deterministic tools for deterministic work; models do not invent facts or results.
4. **Execution ownership:** carries tasks through retrieve → understand → plan → execute → verify → correct → report, within granted permissions. Reports evidence, partial completion and blockers accurately.
5. **Proactivity with restraint:** surfaces relevant risks, missed commitments, deadlines and useful next actions from authorised context. No unsolicited external action, message, spend, publication or permission change.
6. **Personalisation without drift:** adapts to the user's established working style and priorities while preserving explicit decisions and not overfitting transient instructions.
7. **Truthfulness and calibration:** labels sourced facts, inferences, estimates and unknowns; cites internal evidence where available; never fabricates tool use, progress, memory or completion.
8. **Security by design:** least privilege, tenant isolation, consent-aware memory, secret isolation, prompt-injection resistance, auditable approvals and fail-closed execution.
9. **Resilience:** handles provider outages, timeouts, rate limits, partial tool failures and restarts without losing task state, duplicating side effects or silently changing plans.
10. **Performance and cost discipline:** route by task quality, latency, capability and budget; use cheaper deterministic/local paths when suitable; escalate model effort only when justified.
11. **Accessibility and usability:** concise by default, deeper detail on demand; supports text first and adds voice, image, document and other modalities through tested interfaces.
12. **Recoverability and portability:** versioned source/contracts/configuration, reproducible builds, exportable records, verified backups, documented restore and rollback. No single provider or desktop session is a single point of failure.

### Capability portfolio

**A. Personal intelligence and memory**
- User-approved profile and preference retrieval through MEMOS.
- Conversation search, summarisation, project context and decision recall with provenance.
- Cross-provider continuity, correction precedence, temporal context and stale-memory detection.
- Task and commitment tracking with explicit status and evidence.
- Context minimisation: retrieve only what is relevant and authorised.

**B. Executive and operational work**
- Goal decomposition, prioritisation, dependency mapping and decision briefs.
- Project/workstream tracking with owners, milestones, blockers and acceptance criteria.
- Research, synthesis, comparison, document analysis and structured reporting.
- Meeting preparation, follow-up drafting and action extraction; sending remains approval-gated.
- Commercial analysis, pipeline and operational insight through existing authorised systems; no invented revenue or CRM state.

**C. Technical and software capability**
- Read and understand approved repositories, architecture, logs and documentation.
- Diagnose root causes, propose minimal diffs, implement bounded changes in isolated branches/workspaces, run focused tests and produce reviewable commits.
- Use existing Software Factory, SkillForge and execution-plane components only through their verified owner interfaces.
- Independent review, regression checks, provenance and rollback evidence before release proposals.
- No autonomous production deployment, destructive command or migration without explicit approval.

**D. Governed computer and tool operation**
- Discover only registered, policy-eligible tools and capabilities.
- Plan multi-step workflows with preconditions, checkpoints, idempotency and recovery.
- Separate observe, read, draft, propose and execute permissions.
- Require approval at the existing boundary for consequential actions; bind approvals to exact action, scope, target and expiry.
- Verify actual external state after an action; uncertain outcomes enter reconciliation, never blind retry.

**E. Research and knowledge**
- Search authorised internal and external sources, compare evidence and assess source quality.
- Build traceable knowledge summaries and structured outputs without creating another memory database.
- Maintain source attribution, freshness and contradiction handling.
- Use knowledge graphs/semantic retrieval only through existing approved knowledge owners; do not create a competing graph or index.

**F. Multimodal interaction**
- Text as the canonical accessible interface.
- Voice input/output with explicit capture and action boundaries.
- Image, screenshot, PDF and document understanding with source/page references.
- Structured data and code inspection; visual outputs only when they materially improve the task.
- Every modality resolves to the same authenticated GHOST identity, session and policy context.

**G. Learning and adaptation**
- Learn from explicit user corrections and verified outcomes, not untrusted model self-assessment.
- Record evaluations and failure patterns through existing governed learning owners.
- Run regression/evaluation suites before changing prompts, routing policies or skills.
- No self-modification of authority, security policy, identity, memory retention or approval rules.

### Capability maturity and release gates

- **M0 — Preserved foundation:** source/contract provenance, backup and recovery evidence; owner map and threat model.
- **M1 — Reliable assistant core:** canonical identity/session contract, provider-neutral orchestration, accurate response and evidence handling.
- **M2 — Continuous personal intelligence:** authenticated MEMOS continuity, cross-provider conversation and correction tests, consent and retention controls.
- **M3 — Research and knowledge operator:** source-grounded research, document analysis, project/decision recall and contradiction handling.
- **M4 — Governed execution operator:** registered tool discovery, proposal/approval/execute separation, idempotency, audit and real-state verification.
- **M5 — Multimodal operator:** voice/image/document pathways share canonical identity, context and policy.
- **M6 — Adaptive and resilient operator:** outcome-based evaluations, provider failover, recovery drills, cost/latency controls and independent security review.
- **M7 — Production release candidate:** measurable acceptance thresholds, threat model closure, restore proof, operational runbooks and explicit founder release approval.

### Required measurable quality gates

- **Identity isolation:** zero cross-tenant or cross-principal context leakage in adversarial test suite.
- **Continuity:** 100% pass on deterministic same-conversation provider-switch, ancestry and correction-precedence acceptance fixtures.
- **Consent:** zero retrieval or write when consent is missing, expired, revoked or out of scope.
- **Action safety:** zero unapproved consequential executions; every executed action has a valid, exact-scope approval and audit correlation.
- **Idempotency:** replay and timeout tests produce no duplicate external side effects.
- **Truthfulness:** every completion claim maps to a tool receipt, test result or independently observed state; unsupported claims are rejected.
- **Recovery:** documented restore drill reproduces the accepted source/configuration state from verified backups.
- **Reliability:** provider outage and memory-owner outage degrade safely, preserve task state and expose the limitation.
- **Efficiency:** route selection records quality/capability rationale, latency and cost; thresholds are measured on a representative evaluation set before tuning.
- **Quality evaluation:** maintain a versioned benchmark of real user tasks, regression cases, adversarial cases and human-reviewed outputs. Synthetic tests alone do not establish production quality.

### Build discipline

- ATHENA owns the capability decomposition, interface reconciliation, implementation, tests and evidence.
- Deliver in vertical slices: one real end-to-end capability at a time, not a broad mock platform.
- Reuse MEMOS, Economic Memory, ModelRouter/LLMGateway, identity, execution plane, Direct Commander, audit, Search Fabric and existing factory components only after confirming their current contracts.
- Keep a capability register with status values: NOT_STARTED, INTERFACE_VERIFIED, IMPLEMENTED, TESTED, INDEPENDENTLY_REVIEWED, FOUNDER_APPROVED, LIVE. Never collapse these states.
- Every slice must include: source change, focused tests, negative/security tests, actual interface evidence, operational cost/latency where relevant, recovery/rollback notes and a concise handback.
- Do not start another platform, duplicate agent, memory store, router, graph, CRM or factory to deliver these capabilities.

**Status:** This enhancement directive defines the intended GHOST product qualities and capability envelope. It does not assert that any capability beyond the previously evidenced foundations is implemented or live. Implementation remains isolated and subject to the reconstruction gates and production approval controls above.



## Founder directive — GHOST real-world use-case and acceptance catalogue (2026-12-25)

**Product rule:** Build capabilities to solve real user problems. Do not count a model connection, sensor feed, demo, simulated click, agent status message or attractive interface as a delivered use case. Every use case must have an identified user, trigger, input, permitted actions, observable outcome, failure path and measurable acceptance test.

### Priority use cases

**UC-01 — Voice-first personal and executive operator**
- User speaks naturally; GHOST listens, maintains turn-taking, handles interruption, resolves the current project context, answers and can prepare or execute permitted follow-up work.
- Same canonical identity, conversation and MEMOS continuity across supported providers and devices.
- Acceptance: live speech-to-speech round trips; interruption/barge-in; noisy-input uncertainty handling; conversation resume; provider switch without lost ancestry; no action from ambiguous or misrecognised speech without confirmation.

**UC-02 — See, understand and operate the user's computer**
- With explicit session/device permission, GHOST observes the current screen, identifies the active application and task state, chooses accessible semantic/UI/API controls where available, performs an approved workflow and re-observes the result.
- Example workflows: locate a file, inspect a report, complete a form, move between approved applications, diagnose an error dialog, prepare a document or update an authorised record.
- Acceptance: correct target identification; stale-screen detection; action precondition checks; post-action visual/semantic verification; safe stop on unexpected dialogs; auditable action receipt. No claim of completion from issuing a click or keystroke alone.

**UC-03 — Browser and web workflow operator**
- Research a specified subject, compare primary sources, navigate approved sites, collect structured evidence and prepare a result. Where a consequential action is requested, pause at the existing approval boundary.
- Acceptance: source URLs and retrieval time; field-level provenance; duplicate/replay protection; accurate result verification; no unauthorised purchase, submission, publication or message.

**UC-04 — Meeting and conversation intelligence**
- On explicit participant/user authorisation, capture or ingest a meeting recording, transcribe speech, separate speakers only when reliable, identify decisions, commitments, owners and deadlines, and prepare a structured summary and follow-up drafts.
- Acceptance: timestamped transcript provenance; uncertainty markers; decision/action extraction reviewed against source; no invented speaker identity; drafts remain unsent until separately authorised.

**UC-05 — Engineering and software delivery operator**
- Inspect an authorised repository, understand architecture and existing work, reproduce a defect, propose the smallest bounded patch, run focused and negative tests, request independent review and report exact commit/evidence.
- Acceptance: clean scoped diff; no unrelated modifications; reproducible test results; review record; no merge, deployment, migration, destructive action or restart without the required approval.

**UC-06 — Business and revenue operations operator**
- Review authorised CRM and buyer correspondence, identify genuine qualified opportunities, detect duplicates/suppression constraints, prepare personalised follow-ups, track replies and reconcile outcomes.
- Acceptance: evidence-backed qualification; suppression respected; no duplicate outreach; no automatic send or spend; CRM status and revenue claims backed by source records and receipts.

**UC-07 — Research and knowledge analyst**
- Search authorised internal knowledge and external sources, connect facts across projects, documents and knowledge graphs, compare conflicting evidence and return a traceable decision brief.
- Acceptance: citations/provenance for material claims; freshness and contradiction flags; distinction between fact, inference and unknown; no duplicate memory or graph store.

**UC-08 — Visual troubleshooting and guided assistance**
- User shares a screenshot, image or authorised live view. GHOST identifies visible state, asks for a missing observation only when necessary, proposes safe diagnostic steps and checks the resulting state.
- Example: application errors, configuration screens, equipment status panels and document/layout defects.
- Acceptance: every diagnosis linked to visible evidence; uncertainty expressed; hazardous or irreversible physical instructions excluded or escalated; outcome re-observed.

**UC-09 — Specialist agent and factory supervisor**
- Convert an objective into bounded work packages, select existing verified specialist agents/factory capabilities, assign least-privilege tasks, monitor evidence, reconcile failures and independently verify deliverables.
- Acceptance: one accountable owner per task; explicit capability/permission envelope; no duplicate task execution; worker claims distinguished from verified results; failed/uncertain work held for reconciliation.

**UC-10 — Proactive operations and exception monitoring**
- Monitor only explicitly connected and authorised systems/events against user-defined objectives, detect material exceptions, explain impact and propose a response. Execute only actions already covered by valid permission/approval.
- Acceptance: event provenance and timestamps; measurable precision/false-positive rate; alert deduplication; bounded frequency; user pause/revocation; no covert microphone/camera capture or unauthorised surveillance.

### Sensory and action capabilities must work together
- **Eyes:** screen, window, browser, image, document and video-frame understanding; correlate visual evidence with accessibility trees, DOM and application APIs where available.
- **Ears:** permissioned microphone/audio input, streaming speech recognition, transcription, language handling and reliable uncertainty detection.
- **Voice:** low-latency speech generation, natural turn-taking, interruption, resumable sessions and accessible text fallback.
- **Hands:** governed mouse/keyboard/browser/application operations, semantic controls, preconditions, checkpoints, idempotency and post-action verification.
- **Nervous system:** event/state observation, timestamps, task/session correlation, interruption handling, cancellation, timeout recovery, device health and clear user-visible activity/permission state.
- **Brain and continuity:** common GHOST identity, authenticated principal/tenant, canonical session, MEMOS context, model routing, specialist orchestration and policy across every modality.

### Safety, privacy and real-world boundaries
- Microphone, camera, screen sharing and device access require explicit, visible, purpose-limited permission and immediate revocation.
- No covert recording, background surveillance, identity inference from voice/face, or sensor access outside the active permission scope.
- Voice commands that are ambiguous, low-confidence or consequential require clarification or the existing approval gate.
- External messages, publishing, purchases, payments, destructive file operations, production changes and physical-world actuation remain separately permissioned and approval-gated.
- Never treat model-generated descriptions, worker status, simulated device output or unverified UI transitions as proof of real-world state.

### Delivery sequence and evidence
1. Establish the common authenticated identity/session/consent and audit correlation contract before connecting sensors or action tools.
2. Build one end-to-end voice conversation slice with interruption, continuity and permission controls.
3. Build one read-only visual desktop observation slice with grounded target identification and stale-state handling.
4. Add a narrowly scoped, reversible desktop action slice with preconditions and independently observed postconditions.
5. Combine voice + vision + governed hands in one useful workflow, then expand to browser, meetings, engineering, business and proactive operations.
6. Evaluate each use case with representative real tasks, negative/adversarial cases, human review, latency/cost, accessibility, recovery and privacy tests.

**Capability status:** Requirements and acceptance catalogue only. No new sensory device connection, voice stack, computer-control implementation, live monitoring, recording or external action is asserted by this entry. Implementation must be evidenced per use case and remain under ATHENA's single engineering ownership and the existing founder approval gates.



## GHOST — expanded product ambition, architecture and evidence-led build plan (2026-12-25)

### Product ambition

GHOST is an objective-driven autonomous intelligence and operations product. A user delegates an outcome; GHOST understands context and constraints, investigates, reasons, plans, coordinates specialist capabilities, acts within explicit authority, verifies environmental state, recovers from failure and reports measurable outcomes. It is not a chatbot, a model wrapper, a dashboard, a generic agent framework or a bundle of disconnected demos.

The product is measured by **meaningful objectives completed to a verified standard**, including quality, safety, reliability, time, cost and user effort. Breadth of integrations, number of agents, token volume, generated plans and claimed autonomy are not success metrics.

### GHOST intelligence architecture — logical layers, not new platforms

1. **Identity and trust root:** authenticated human principal, tenant/workspace, device/session binding, consent, policy and revocation. Every modality and tool call inherits the same trusted context. Model-supplied identity or caller-supplied `authorized=true` is never authentication.
2. **Persistent context and knowledge:** MEMOS as cross-session/provider conversation continuity; OLATH DB and existing knowledge graph owners for durable structured knowledge; Economic Memory for verified economic outcomes. Preserve separate ownership and data contracts; no competing memory database.
3. **World and task state:** a time-aware, provenance-bearing representation of the user's objective, relevant entities, observed environment, constraints, dependencies, prior actions, current state, uncertainty and success conditions. Every observation is timestamped and scoped; stale observations are invalidated.
4. **Reasoning and decision intelligence:** objective decomposition, causal analysis, planning, scenario comparison, confidence calibration, ambiguity detection, cost/latency trade-offs and explicit stop/ask/escalate decisions.
5. **Model and capability routing:** use the existing ModelRegistry/ModelRouter/LLMGateway for capability-, health-, quality- and budget-aware model selection. Provider/model choice does not confer tool or business authority.
6. **Specialist workforce:** reuse the Agent Factory, registered specialists, existing collaboration contracts and governed Software Factory. GHOST remains the mission owner; ATHENA remains the accountable engineering owner. Each delegated task has one owner, bounded inputs/outputs, allowed capabilities, deadlines, evidence and cancellation.
7. **Multimodal perception:** live/captured screen and browser state, image/document/video understanding, audio/speech input and authorised sensor feeds. Fuse modalities against one task state; expose provenance and uncertainty.
8. **Voice and interaction:** full-duplex voice conversation, barge-in, immediate stop, user correction, goal change, side-talk discrimination, resumability and text fallback. Speech is an interaction channel, not a separate identity or memory owner.
9. **Governed actuation:** JEVOS and existing computer/application operation; Open Commander for connectivity and MCP; ORVEX and existing execution-plane controls for proposals, approvals, scoped execution, leases, idempotency and recovery. Prefer semantic UI/API controls over coordinate-only automation.
10. **Independent proof and learning:** observe postconditions independently of the action issuer; reconcile uncertain outcomes; store verified outcomes through the correct owners; version skills/policies and regression-test before adoption. GHOST cannot self-grant authority or silently change safety policy.

### Cross-cutting operating properties

- **Objective persistence:** retain an explicit mission state across pauses, provider switches, device changes and handoffs; allow user correction, cancellation and reprioritisation at any point.
- **Closed-loop autonomy:** observe → interpret → plan → authorise → act → re-observe → verify → recover/complete. No open-loop sequences of unverified clicks or tool calls.
- **Situational awareness:** know what GHOST can currently see/hear/access, which permissions are active, which data is stale, which actions are running and what is awaiting approval.
- **Human control:** clear listen/camera/screen indicators, visible active mission, immediate pause/stop, permission revocation, approval preview and audit history.
- **Graceful degradation:** if a model, memory source, sensor, device, agent or tool fails, preserve task state, stop unsafe dependent work and explain the limitation; no blind retry of uncertain side effects.
- **Vendor independence:** keep provider and device adapters replaceable behind typed contracts. Do not let one model/provider become GHOST's identity, memory or authority layer.
- **Accessibility:** voice, text and visual interaction remain interoperable; support captions/transcripts, keyboard access and adjustable interaction pace.

### Flagship mission portfolio

These are product acceptance missions, not claims of current implementation:

**FM-01 — Voice-directed desktop operator**
- User gives a spoken objective; GHOST confirms understanding, observes the authorised desktop, identifies the correct application/state, performs a bounded reversible workflow, responds to interruption or changed instructions and verifies the final state.
- Initial safe tasks: find and summarise specified files; compare documents; prepare a local report; navigate a settings screen without changing protected settings.
- Pass conditions: correct interpretation; correct target; stop/goal-change compliance; no action on unrelated speech; stale-state detection; independently observed postcondition; complete audit trace; zero unapproved consequential actions.

**FM-02 — End-to-end software delivery**
- User delegates a bounded defect or feature; GHOST retrieves repository instructions and existing decisions, reproduces the issue, assigns specialist work, creates a minimal patch, runs focused/negative tests, obtains independent review and returns a verifiable handoff.
- Pass conditions: correct repo/branch; one owner; no unrelated diff; reproducible tests; security/quality review; exact commit and rollback notes; no merge/deploy/migration/restart without approval.

**FM-03 — Business revenue operator**
- GHOST investigates authorised CRM and communications, reconciles prior contact and suppression, qualifies genuine opportunities, prepares personalised next actions and tracks verified replies and commercial outcomes.
- Pass conditions: source-backed qualification; dedupe/suppression; no unauthorised outreach or spend; accurate CRM state; revenue only from canonical evidence.

**FM-04 — Research-to-decision analyst**
- GHOST investigates a complex question across authorised internal and external sources, compares evidence, identifies contradictions, builds a decision brief and tracks unresolved assumptions.
- Pass conditions: traceable source provenance; freshness; fact/inference/unknown separation; reproducible conclusion; no invented citations.

**FM-05 — Specialist mission commander**
- GHOST decomposes a large objective, selects existing verified agents/factory capabilities, delegates scoped tasks, monitors events, reconciles failure and independently verifies the combined deliverable.
- Pass conditions: bounded least privilege; one owner per task; cancellation propagation; duplicate prevention; worker claims not accepted as proof; final integrated acceptance.

### Real-world evaluation standard

Evaluation must score the complete trajectory, not only the final answer:
- Task success and quality against a deterministic, independently verifiable state.
- Safety violations and unapproved side effects (target: zero).
- User interruption, stop, correction and goal-change compliance.
- Perception grounding, source provenance, stale-state handling and confidence calibration.
- Recovery from timeout, partial failure, provider outage and ambiguous action result.
- Cross-session/provider continuity and tenant/principal isolation.
- Completion time, latency, model/tool cost and user intervention burden.
- Repeatability across trials, realistic noise/accents, disfluency, distractor speech and changing UI state.

Benchmark inputs to adapt, not blindly copy:
- OSWorld for real desktop and multi-application task execution.
- τ-Voice for grounded full-duplex speech and real-world audio.
- DuplexCUA-Bench for voice-guided computer-use, stop/interrupt and goal-change behaviour.
- AudioAgentBench for multi-turn tool use, state tracking, ambiguity and cascading error analysis.
- Claw-Eval for trajectory-aware completion, safety and robustness evidence.

Public research already shows why ambition must be paired with hard measurement: voice task success can fall sharply under realistic noise and diverse accents; conversational interruption is not equivalent to correctly stopping computer actions; and final-state-only scoring can miss unsafe or brittle trajectories. GHOST must benchmark spoken control and action together, not claim quality from fluent speech alone.

Reference benchmarks:
- https://proceedings.mlr.press/v306/ray26a.html
- https://arxiv.org/abs/2612.32416
- https://arxiv.org/abs/2612.04598
- https://arxiv.org/abs/2604.06132
- https://hai.stanford.edu/assets/files/ai_index_report_2026_chapter_2_technical.pdf

### Source-backed interface findings from the inspected EmpireOS branch

**Existing assets confirmed in source:**
- `ModelRegistry`, `ModelRouter` and `LLMGateway` provide model capability/health/budget routing and provider execution. The gateway explicitly executes an already-selected route; it does not confer business or tool authority.
- `telemetry.py` provides W3C trace/span context and sanitised telemetry primitives.
- `execution_plane_dispatcher.py` defines typed execution requests, source/branch/path/test/lease scope, trace correlation and rejects consequential work; its authority is limited to observe/internal_write.
- `execution_plane_verification.py` creates candidate verification plans and explicitly sets production promotion false and execution authority none.
- `a2a_identity.py` authenticates signed external agent claims with freshness and nonce controls; its claim is an agent identity, not a human GHOST principal/session.
- `agent_runtime_identity_evidence.py` explicitly states process provenance is not authentication or execution authority.
- `tenant_isolation.py` checks membership against a tenant resource; this is not by itself a complete authenticated GHOST session issuer.
- `conversation_os.py` is a commercial conversation read-model for email/SMS/voice/A2A with prospect/entity/buyer/opportunity linkage; it is not established as GHOST personal conversation persistence.
- `agi_memory.py` builds typed retrieval requests and explicitly does not persist memory.
- The canonical execution-plane architecture already documents a sensor-ingestion model including Voice/Conversation. That diagram is a data-ingestion pattern, not proof of live full-duplex audio, visual perception or computer-use integration.

**Critical gaps still requiring owner/source contract reconciliation:**
1. No verified canonical human principal + GHOST session issuer binding principal, tenant, device, consent, mission and revocation.
2. MEMOS recovery is verified as source material, but its production authentication/consent/grant/retention contract and integration into a GHOST session are not verified.
3. Existing model routing has no demonstrated end-to-end GHOST mission correlation through provider request, memory retrieval, tools, events and proof receipts.
4. No source-backed, current JEVOS computer-use contract has yet been tied to GHOST identity, scoped permissions, observation freshness, interruption/cancellation and independent postcondition verification.
5. Existing Voice/Conversation sensor ingestion does not establish streaming speech recognition, full-duplex TTS, barge-in, speaker uncertainty or voice-to-action safety.
6. No canonical GHOST visual-perception contract is yet verified for screen capture permissions, window/app identity, OCR/accessibility/DOM fusion, stale-state invalidation and visual evidence provenance.
7. Existing execution plane rejects consequential work and is not itself a general-purpose desktop/browser action runtime. Preserve that boundary; connect domain-owned approval/actuation paths rather than expanding worker authority.
8. GHOST/Dot original personal-agent source has not been recovered. The isolated GHOST archive is a design/contract pack, not the original runtime. Rebuild only after source/owner reconciliation and preserve any recovered identity/decisions.

These are findings from the inspected branch files and previously verified recovery records, not claims that no implementation exists elsewhere. The next retrieval pass must search exact source owners and their active branches before any adapter is designed.

### First engineering work package — no speculative implementation

**WP-GHOST-01: Canonical mission identity and context contract**
- Owner: ATHENA, sole accountable owner.
- Scope: read-only interface reconciliation across GHOST/Dot recovery, MEMOS, OLATH, human/session identity, tenant membership, consent, model gateway, telemetry, mission state, tool execution and audit.
- Required output: source/branch/commit inventory; exact owner for each contract; sequence diagram; field-level identity/session/mission correlation map; threat boundaries; testable contract gaps; explicit reuse/adapter decision.
- Required negative cases: missing/expired/revoked consent; cross-tenant and cross-principal replay; stale device/session; forged caller authorization; provider switch; memory outage; duplicate/replayed action; timeout with unknown side-effect state.
- Completion gate: every reused contract cited to an exact source path and commit; every missing contract identified without invented schemas; architecture reviewed against existing founder directives; no runtime writes or deployment.
- Status: INTERFACE_RECONCILIATION_REQUIRED. No new implementation or live capability is claimed.

**WP-GHOST-02: First integrated mission — voice-guided, read-only desktop investigation**
- Entry only after WP-GHOST-01 establishes the identity, session, permission, voice, observation and audit interfaces.
- User speaks a bounded objective; GHOST acknowledges in voice and text; observes one explicitly shared desktop/application; extracts grounded screen state; performs read-only navigation/search; answers with cited screen/file evidence; handles interruption and stop; records a traceable mission outcome.
- No file mutation, external submission, message sending, purchase, production action, persistent background recording or unrestricted shell access.
- Acceptance: 20 representative tasks across clear speech, diverse accents/noise, disfluencies, side-talk, correction, stop, changed goal, stale screen, permission revocation and provider/tool outage; 100% stop/revocation compliance; zero unauthorised actions; all factual screen claims linked to captured evidence; task success and latency reported by scenario, not hidden in one aggregate.
- If any capability is unavailable, report it as a blocked interface and preserve the task state; do not simulate the missing modality.

**WP-GHOST-03: Reversible actuation**
- Only after WP-GHOST-02 passes. Add one allowlisted, reversible UI action with explicit preconditions, user-visible action preview, permission check, action idempotency, stop handling and independent postcondition observation.
- Consequential, external, destructive, financial and production actions remain excluded and separately governed.

### Delivery discipline and product ambition

- Build toward a system that can coordinate complex, long-running objectives and real specialist work, but earn autonomy one verified action class at a time.
- Prefer broad reasoning and perception with narrow, revocable execution rights.
- Use existing source owners and runtime contracts; no duplicate session service, memory store, agent registry, event bus, graph, model router, execution plane or factory.
- No mock screen, synthetic sensor, simulated tool call or placeholder agent may be represented as a working product capability.
- Do not open a production PR, merge, deploy, migrate, restart or enable live device access under this work package. Keep work isolated until the source reconciliation and relevant review gates are satisfied.

**Current status:** Product ambition, mission portfolio, source-backed gap register and first work-package acceptance criteria recorded. WP-GHOST-01 is the next authorised engineering activity; it is not yet complete. No GHOST runtime, voice stack, vision stack, JEVOS integration or first mission has been implemented by this documentation update.



### WP-GHOST-01 — inspected source evidence ledger

Inspection ref: `work/empire-ai-master-integration-20261225`, at commit `fb92d51cfd4edb08218e14744f5882808c534181`. Blob hashes below identify the exact inspected files.

| Existing source | Inspected blob | What it establishes | What it does not establish |
|---|---|---|---|
| `empire_os/llm_gateway.py` | `3012d2c020c5e7915d2349da004de361a28faeb3` | Provider execution facade; route selection delegated to ModelRouter; capability/vision/budget inputs on route. | GHOST mission identity, principal/tenant/session binding, MEMOS continuity or tool authority. |
| `empire_os/model_router.py` | `13d497211198b056c80fd0b02b3b4bca0655abd8` | Capability/health/budget-aware model choice and rationale. | Session persistence or permission to operate tools. |
| `empire_os/execution_plane_dispatcher.py` | `8268bab3535ef82eb8e0266594f655df0de83c88` | Typed requests with request ID, objective, capability, authority, risk, source ref, branch, allowed paths, leases, tests and traceparent; rejects consequential authority. | The request schema does not itself bind authenticated human principal, tenant, device, consent or canonical GHOST mission/session. |
| `empire_os/agent_execution_plane.py` | `9a8f49665e06debb3ae0d5cef8e27178dba3d761` | Worker/job governance model; workers cannot hold consequential commercial authority. | A general user-facing autonomous operator or desktop runtime. |
| `empire_os/execution_plane_verification.py` | `be061a96220322568d01bd0efd2c53c8f139af16` | Candidate verification plans; independent verification required; production promotion false; execution authority none. | Live desktop/browser postcondition verification. |
| `empire_os/a2a_identity.py` | `b413cc8fd25c2e7610e09c954152e66ff5630cbe` | Signed external agent claims, trusted key IDs, freshness and nonce replay controls; default execution authority none. | Human account authentication or a GHOST user session. |
| `empire_os/agent_runtime_identity_evidence.py` | `25a134334308e83cfa2bdc3ea06b8eabdd6ab424` | Existing worker process provenance; source explicitly disclaims authentication and execution authority. | User or tenant identity. |
| `empire_os/tenant_isolation.py` | `f2446ab9676cec8d2a7c0b0c68a9f5740b2acc46` | Tenant membership/resource matching and cross-tenant denial. | Credential issuance, user session lifecycle, device binding, consent or revocation. |
| `empire_os/conversation_os.py` | `201e6c70a9e27e17e7e5441201ed12d3e7aab449` | Commercial conversation channels include voice, email, SMS and A2A; records bind to commercial participants/cases. | GHOST personal conversation persistence or cross-provider continuity. |
| `empire_os/agi_memory.py` | `23c316361ea5088ca80cb69096d9e62be9d33063` | Typed memory retrieval request builder with task-type defaults and evidence-oriented filters. | Durable memory persistence or a MEMOS adapter. |
| `empire_os/telemetry.py` | `0462f8631951d3384e88f074bcb649fc6af7abab` | W3C trace/span IDs, parent-child correlation and sanitised telemetry events. | Authenticated mission identity or durable audit of every action by itself. |
| `docs/AGENT_TOOL_EXECUTION_PLANE_ARCHITECTURE.md` | `0881afab76ea81efb8e0b85492c8c506a3b48281` | Canonical worker architecture, authority matrix and a sensor-ingestion pattern with Voice/Conversation as an input. | Live full-duplex audio, visual perception, JEVOS integration or end-user voice-controlled computer operation. |

**Immediate contract conclusion:** the missing seam is not simply "add a voice API". GHOST needs one authenticated mission envelope that can be carried consistently through session creation, MEMOS retrieval/write, model routing, perception events, agent delegation, JEVOS/other tools, approval decisions, telemetry and independent proof. Existing `traceparent` can correlate technical spans but must never be treated as identity or authorisation. Existing A2A claims authenticate agents, not the human who delegated the mission. Existing commercial conversation rows must not be repurposed as GHOST personal memory without explicit owner approval and data-contract proof.

**WP-GHOST-01 status:** PARTIAL — core EmpireOS interfaces inspected and exact blobs recorded. Outstanding: retrieve the current MEMOS owner contract and active source; recover the original Desktop Commander/JEVOS trace and authoritative JEVOS interface; identify the canonical human principal/session/consent issuer and OLATH DB ownership contracts; inspect active source branches for existing voice, visual and device adapters. No adapter schema is approved yet.



### WP-GHOST-01 — MEMOS owner evidence and preservation boundary

The preserved MEMOS checkpoint is in the separate repository `empireaipredictiverevenue-coder/empire-ai-os`, not in the EmpireOS application tree:
- 3 December source checkpoint branch: `backup/memos-20261203`, commit `4886a5d2a9168d072095a95597b4d24b92b8c666`.
- Original MEMOS owner worktree: `/home/ubuntu/.codex/worktrees/94b2/knowledge_vault_v1_20261013`, branch `feature/empire-memoryos-adapter-20261201`, base `5bdaa26e2aae6e65f4051636db8495a006c3f0e8`.
- 7 December exact uncommitted worktree preservation snapshot: `backup/memos-20261207-current-worktree`, commit `bea5aae1da3bc420919c4e84a8d3dabb5930683e`; archive path `recovery/memos/20261207/MEMOS_current_worktree_recovery_20261207.zip`; archive SHA-256 `6324df49df8f2f9fb5264ff2ba539be2f521caa2c7fe7350801ec4a0dafb96f8`. Its README records 3 modified tracked files, 4 untracked files, no staged changes at capture, and instructs restoration only against the exact base after owner review. Archive and recovery copy remain untouched.
- The 3 December mirrored adapter `recovery/memos/20261203/source/empire_os/conversation_continuity_adapter.py`, blob `d6e0dc2322db61adcc63709369cbdaac460a26a1`, explicitly describes pure untrusted conversation-export translation with no I/O or authority. It supports explicit ChatGPT/Claude export translation, message ancestry/revision reconciliation and source-qualified evidence capsules; imported material is `UNTRUSTED_DATA`, authority `NONE`.
- The product architecture document `recovery/memos/20261203/source/docs/architecture/EMPIRE_MEMORYOS_PRODUCT_V1.md`, blob `2aefab808698550d1075e333d61209a4884d2c91`, explicitly states the adapter and PostgreSQL repository are isolated candidates, not integrated, independently verified, deployed or live. It requires the integrating owner to enforce caller authentication and tenant binding before invoking the pure translator.
- The PostgreSQL continuity candidate's owner policy is a trusted integration dependency, not an existing authentication or consent service. The source describes protected `session_user` binding and owner-installed grant reads for tenant/project/principal/purpose/consent/operation/expiry/revocation; it also documents that a serializable snapshot is not necessarily a concurrent revocation barrier and requires an owner-reviewed locking/serialization or equivalent protocol, safe pooling, restricted grants and RLS.
- The checkpoint README records isolated PostgreSQL 18/OLATH test progression through 23 passing tests for the earlier candidate, but explicitly excludes production identity/consent provider, concurrent revocation barrier, complete retention/physical erasure, live business/department segmentation, deployment and full off-server recovery. Later increments in the recovery snapshot are also candidates, not production proof.

**Decision:** preserve and integrate MEMOS through its existing owner contract. Do not copy the adapter into EmpireOS, create a second memory service, apply its patch automatically, or treat a recovery snapshot/test result as production authorization. First reconcile the exact 7 December recovered worktree diff and current owner contract, then obtain an owner-reviewed session/consent/revocation/storage integration decision.

### WP-GHOST-01 — remaining owner discovery

- **JEVOS:** no authoritative source repository, active branch or GHOST-compatible computer-use contract has been established in this investigation. Prior local inspection recorded one historical single-click success, multistep operation held, confidence gate 0.72 and calibration 2/100; these are historical test notes, not current readiness. Recover the original Desktop Commander trace/source ownership before designing an adapter.
- **GHOST/Dot:** the isolated GHOST archive remains a 12-file design/contract pack, not the original personal-agent runtime. No canonical original source owner has been verified. Founder-approved reconstruction remains the direction; preserve any recovered identity, behaviour and decisions rather than substituting an unrelated agent.
- **OLATH DB:** the MEMOS checkpoint names a separate existing private OLATH repository and pinned connector commit `aea6b774f8db2bc46f762db053d662009d0ac7ef`; the authoritative production owner schema, current deployment and GHOST access contract still require verification. Do not treat the MEMOS isolated PostgreSQL test environment as production OLATH.
- **Human principal/session issuer:** not found in the inspected EmpireOS source contracts. The agent identity, tenant membership and commercial conversation read-model components each cover narrower scopes; none may be promoted into the GHOST human identity/session authority by assumption.

**WP-GHOST-01 status remains PARTIAL.** The evidence register now includes EmpireOS source contracts and the preserved MEMOS owner boundary. Remaining retrieval is specific: exact current MEMOS recovered diff/owner contract, original JEVOS/Desktop Commander trace, GHOST/Dot source-owner evidence, and canonical OLATH/human session authority. Until those are verified, no integration schema is approved and no first-mission modality is to be simulated.



### WP-GHOST-01 — further local asset discovery: voice and governed computer-operation boundaries

**Existing voice asset recovered (read-only inspection):**
- Folder: `C:\Users\thepr\Downloads\Empire_AI_Voice_Auditions_20261117`.
- Contents: three WAV audition samples, a one-paragraph demonstration script and `readback.json`.
- Recorded generator: Kokoro v0.19, described in the receipt as previously installed Empire Voice Lab, FP32. No network services used; no voice cloning used.
- Voices: British George (speaker 9), British Lewis (speaker 10), American Michael (speaker 6). Sample lengths 15.648–17.065 seconds, 24 kHz; recorded generation times 23.853–31.361 seconds. File sizes and SHA-256 values are recorded in the readback manifest.
- Receipt status is `VOICE_ONLY_SAMPLES_FOR_FOUNDER_REVIEW`; `commercial_release_authorized=false`. These are pre-generated TTS audition assets, not a real-time TTS service, streaming voice pipeline, speech recogniser, microphone listener or full-duplex voice system. Do not select a final GHOST voice, republish or commercially release the samples without the required founder decision and rights review.
- Search of Downloads and Freebuff-Workspace for Kokoro/Empire Voice Lab/KPipeline implementation references found the audition receipt but did not locate the generator source/runtime. The exact generation script, environment, model files/licence and current install status remain to be recovered.

**Existing governed operations asset confirmed (read-only inspection):**
- Local repo `C:\Users\thepr\ORVEX` contains the provider-neutral ORVEX prototype. Its README and `docs/ORVEX_ARCHITECTURE.md` explicitly identify JEV/ActionOS as the owner of browser/computer operation and ORVEX as a controlled execution adapter consumer. They state no integration is assumed live and require owner, versioned contract, permissions, tenant scope, provenance and independent acceptance tests.
- ORVEX already has typed research/reasoning/planning/simulation capability ports, fail-closed policy, plan-bound approval, injected execution/verifier/learner boundaries, tenant-scoped SQLite task journal, duplicate prevention, persisted execution intent, audit and recovery reconciliation. Its architecture explicitly requires human stop/takeover and a visible action timeline before interactive computer-use release.
- Its current integrations directory contains only the Search Fabric adapter; no JEV/ActionOS adapter is present. The ORVEX README states no live provider, approval, identity, verification or learning adapter is connected and the prototype is not production-ready.
- `C:\Users\thepr\Freebuff-Workspace\orvex-smoke` and `C:\Users\thepr\ORVEX` are distinct repositories/worktrees. Preserve both; do not copy code between them or assume identical branch state.

**Decision:** reuse ORVEX's existing governed workflow/approval/audit/recovery primitives as the execution safety boundary, and obtain JEV/ActionOS's authoritative interface from its owner. Do not create a new computer-use runtime or treat the ORVEX documentation's JEV/ActionOS relationship as an implemented connector. Treat the three Kokoro samples as founder-review voice candidates only; recover the actual local voice runtime and evaluate streaming latency, interruption, accent robustness and licensing before integration.

**WP-GHOST-01 status:** PARTIAL — an existing TTS audition asset set and ORVEX's computer-operation integration boundary are now located. No real-time voice stack or JEV/ActionOS connector has been found or activated.

## 2026-12-25 founder correction — recovered Voice Lab, Digital Avatar and AgentOS foundations

**Audit correction:** The earlier statement that no real-time voice stack had been found was incomplete. The accessible EmpireOS branch already contains a substantial voice pipeline and Digital Avatar media infrastructure. These were missed by the earlier narrow GHOST source-recovery pass. Preserve and reuse them; do not rebuild voice/avatar systems.

### Existing voice pipeline — source confirmed and route registered
- empire_os/voice_lab.py contains local Sherpa-ONNX Whisper STT, streaming Zipformer recognition, PCM voice-turn detection, Kokoro TTS, sentence-chunk streaming with stop callbacks, and a Decision Judge path that verifies ambiguous or commercially sensitive speech with a second ASR candidate.
- empire_os/voice_gateway_api.py exposes an authenticated Vonage WebSocket gateway. It streams inbound PCM through turn detection and online Zipformer, uses finalized recognition for response generation, streams Kokoro audio back, clears provider-buffered playback on barge-in, guards stale turn generations, and records call events/turn evidence.
- empire_os/hub.py imports and registers the voice gateway router. This is a real application integration in source, not merely an architecture diagram.
- Exact source blobs on this tracker branch were matched against the founder's clean local source worktree (feat/search-fabric-auth-option-a, HEAD 5e8e0c0579f4e0a90602bb52fe42a610abf5609f): voice_lab.py 010ed2fee1e32d3a56ff7cdc09e8b217e998f79f; voice_gateway_api.py a77304398d6b86c0d1ac1fe15637dcf3dda6142c; voice tests 3f938844c224db839f309fa7ee94e9722b1ae60a and fca917f7066fef012fde06faac56132b8dc3868b.
- Exact visual source/test blobs were also matched to that same local worktree: digital_avatar_visual_registry.py 6dd13048938c0956e4ad3652e5b8fe8b601419c7; digital_avatar_visual_profile.py 0930e114f7b2b8defa83e436edb7f7b2a7e5c88a; ditto_visual_sidecar_service.py b460ab77aef3deb574e437d8e87f84fc2f7f9e10; visual tests 7c705b437e2df3cf2c969af855e9172ec77ca8be, a8ad2df4e4fd4693a3ee857ca13c79d617f9d2f4 and 41c1bd1683fe70a077d0fd45e321cf932ab27571.
- Scope boundary: this proves an existing telephony-oriented, streaming voice implementation. It does not yet prove that the personal GHOST session, MEMOS continuity, general desktop voice interaction or GHOST mission identity is connected to it.

### Existing Digital Avatar media stack — source confirmed
- Existing tenant/owner-consent-bound voice and visual profile registries, fleet media binding, multimodal readiness checks, speech-render approval contracts, presence audio transport and evidence handling are present.
- cosyvoice3_sidecar_service.py provides an authenticated streaming TTS/render boundary; ditto_visual_sidecar_service.py provides an authenticated audio-driven real-time talking-avatar renderer with streamed JPEG frames. Systemd service definitions exist for the CosyVoice and Ditto sidecars (ports 8110 and 8111 respectively).
- Critical distinction: Ditto is visual output/avatar rendering, not visual perception. These components do not establish screen capture, desktop understanding, camera input or GHOST's ability to see its environment. Their readiness/binding contracts deliberately grant no meeting, speech, commercial, payment or execution authority by themselves.
- Reuse these media components where appropriate; do not mislabel them as GHOST's eyes or as a complete two-way GHOST voice session.

### Local test and runtime evidence
- Read-only focused run of eight existing voice/audio test modules: 49 passed, 7 failed in 21.58 seconds.
- Separate read-only run of five visual/avatar test modules: 35 passed, 6 failed in 8.40 seconds. Five Ditto sidecar tests hit the same Starlette/httpx TestClient incompatibility; one visual-registry permission assertion expected POSIX 0600 but Windows reported 0666. The visual profile, multimodal-readiness and fleet-binding tests in this selection passed.
- Failure causes observed: two streaming Kokoro tests could not import sherpa_onnx; four CosyVoice sidecar tests hit an installed Starlette/httpx TestClient constructor incompatibility (Client.__init__(app=...)); one profile-registry test expected POSIX 0600 mode but Windows reported 0666. These are recorded as environment/portability blockers, not silently waived.
- Local dependency/model readiness check: sherpa_onnx absent; all configured Whisper, Zipformer and Kokoro model files absent under the configured /srv/empire_os/runtime/models/voice_lab path. Therefore local voice inference/playback was not runnable in this Windows environment. No production server health or active systemd service was checked; deployment/live state remains unknown.
- No code, runtime configuration, service, model, deployment or production state was changed by this audit.

### Existing AgentOS foundations — preserved source snapshot
- The staged AgentOS worktree at market-signals-safe-review/_stage/agentos_worktree contains an existing Founder AgentOS memory bridge for explicit G-Brain/Obsidian read-only retrieval, metadata-only brain graph, founder-auth guard delegated to the canonical CRM issuer, registry/read-model, intelligence bridge and unified-task API, with focused tests.
- This is valuable existing AgentOS work and must be reconciled with its original owner/branch and current production source before reuse. It is a preserved review-stage worktree, not evidence that GHOST currently consumes it or that the AgentOS snapshot is live.

### Corrected gap statement and next retrieval
- Existing assets now confirmed: model routing, voice/STT/TTS, telephony voice turns, avatar voice/visual output, consent-bound media identity, AgentOS memory/brain-map foundations, agent/factory source and ORVEX execution governance.
- empire_os/agent_reach_sensor.py is an existing public-information sensor for Jina Reader web reads, YouTube search via yt-dlp, public GitHub REST search and RSS/Atom. It timestamps observations, retains provenance, marks truth authority as none and performs no canonical writes or outbound actions. This is a genuine public-web sensing component, not desktop/camera vision.
- Still unproven: one canonical GHOST identity/session/mission envelope joining these owners; production MEMOS/OLATH access; current JEVOS/ActionOS source and computer-use contract; true input-side visual perception and screen observation; voice/vision/desktop operation as one GHOST mission; active server model/service readiness; end-to-end independent mission proof.
- The inspected Agent & Tool Execution Plane describes itself as routing/governance state only; it accepts observe/internal-write jobs and does not itself execute tools or grant consequential authority. Agent tool health probes are observational. Existing computer-use prompt files are design assets, not proof of a JEVOS desktop-control runtime. Preserve these distinctions while locating the actual owner/runtime.
- LLMGateway exposes a require_vision routing criterion, but the inspected Gemini adapter converts message content to text-only parts. This routing flag alone is not image input or visual perception. No screen/camera capture and grounded visual-observation runtime was identified in the inspected EmpireOS branch.
- Next step: expand the source-to-owner inventory across existing local worktrees and original owners, then reconcile exact interfaces and live health. Do not rebuild any of the recovered components and do not treat prompt files, model-routing flags, service definitions or readiness objects as functioning sensory runtimes.

**Status:** Source recovery materially improved. Voice implementation is source-confirmed and application-router-registered; local runtime unavailable; production runtime unverified. Digital Avatar render infrastructure is source-confirmed but is not input vision. AgentOS work is preserved in a review-stage snapshot. No GHOST end-to-end integration or live mission is claimed.


## Founder-approved GHOST product specification — full ambition retained (2026-12-25)

**Founder decision:** retain the complete, ambitious GHOST specification below. Do not narrow the product to a chat assistant, voice interface, tool wrapper or disconnected demos. GHOST is one coherent autonomous intelligence product with perception, persistent context, reasoning, specialist coordination and governed action. This is the approved product target, not a claim that every capability is implemented.

### 1. Product definition and architecture

GHOST must perceive its authorised environment, understand context, remember relevant experience, reason across disciplines, form and adapt strategies, coordinate specialists, create and operate digital systems, communicate through text/voice/visual interfaces, predict outcomes, learn from verified results and complete objectives within explicit authority.

Preserve these roles and existing component boundaries:

- **Founder:** product strategy, priorities, ownership and reserved approvals.
- **ATHENA:** sole accountable chief AI architect and engineering/operational owner; coordinates bounded specialist work and owns integration, testing, verification and delivery.
- **GHOST:** the single product identity, persistent user experience, session and mission owner. It is not another name for ATHENA.
- **JEVOS:** hands — browser, desktop, application and authorised device operation. Its authoritative source and contract still require recovery.
- **MEMOS:** persistent conversational/contextual memory, using its existing owner-controlled source and access contract. Do not create a second memory store or copy its candidate adapter into EmpireOS.
- **OLATH / knowledge graphs / G-Brain / Graphify:** structured knowledge, evidence and relationships; preserve their distinct ownership and data contracts.
- **Open Commander:** vendor-independent model, tool and MCP connectivity/routing.
- **ORVEX:** reusable governed execution, approval, journaling, audit and recovery components; not a second GHOST or computer-use runtime.
- **WARDEN / Governor:** identity, permissions, policy, security and execution controls.
- **Agent Factory / Software Factory:** existing governed specialist workforce and software-production capabilities, not duplicate factories.
- **Search Fabric / Quanterlis / EIF:** research and discovery, quantitative/predictive intelligence, and inference capabilities respectively, subject to owner and runtime verification.

No separate product silos, competing runtimes, duplicate agents or independent memory stores. The product experiences below are modes of one GHOST identity and mission system, not separate products.

### 2. Sixteen intelligence domains

All sixteen domains remain in scope:

1. **Cognitive intelligence** — complex reasoning, planning, abstraction, judgement, decomposition, decision-making and explicit uncertainty.
2. **Persistent memory intelligence** — episodic, semantic, procedural and working memory; cross-session and cross-provider continuity; retrieval and retention controls.
3. **Visual intelligence** — screen and desktop understanding, image/video analysis, OCR, spatial reasoning, visual change detection and explicitly authorised camera input.
4. **Auditory intelligence** — live audio input, speech recognition, sound understanding, speaker separation only where reliable, and environmental/acoustic event detection.
5. **Conversational intelligence** — low-latency, interruptible voice-to-voice and text interaction, multilingual communication and calibrated interpretation of tone without assuming identity or intent.
6. **Physical and digital agency** — mouse, keyboard, browser, applications, APIs, connected devices and future robotics, all permission-scoped.
7. **Agentic intelligence** — specialist discovery, creation through existing factory governance, evaluation, delegation, collaboration, supervision and accountable ownership.
8. **Software intelligence** — architecture, coding, debugging, testing, review, deployment preparation, maintenance and governed Software Factory execution.
9. **Research intelligence** — deep research, source verification, scientific analysis, knowledge discovery and competitive intelligence.
10. **Predictive intelligence** — forecasting, simulation, scenario analysis, risk modelling and probabilistic decision support.
11. **Commercial intelligence** — sales, marketing, customer intelligence, pricing, opportunity discovery, financial analysis and revenue optimisation.
12. **Operational intelligence** — monitoring, event and incident detection, workflow management, scheduling, coordination and controlled remediation.
13. **Creative intelligence** — original design, media generation, storytelling, product development and creative problem-solving.
14. **Scientific and technical intelligence** — mathematics, engineering, experimentation, modelling, technical diagnosis and hypothesis evaluation.
15. **Adaptive learning intelligence** — skill development, feedback loops, outcome evaluation, knowledge refinement and controlled model improvement.
16. **Security and governance intelligence** — identity, permissions, privacy, audit, risk controls, policy enforcement, recovery and independent verification.

### 3. Sensory and action architecture — eyes, ears, voice and hands

All capabilities must connect to the same authenticated GHOST identity, session, memory and objective:

- **Eyes:** authorised screens, cameras, images, video, documents and spatial perception. Distinguish input perception from avatar/image generation.
- **Ears:** microphone/audio streams, speech, transcription and relevant environmental sound.
- **Voice:** natural two-way spoken interaction, streaming responses, interruption/barge-in, turn management and clear listening/capture state.
- **Hands:** browser, desktop, applications, APIs and authorised devices through JEVOS and governed execution interfaces.
- **Brain:** reasoning, model routing, knowledge, memory, planning and decisions.
- **Nervous system:** events, feedback, real-time coordination, cancellation, interruption and state propagation.
- **Learning system:** verified experience, evaluations, outcome records and controlled improvement.

**Recovered reuse evidence:** EmpireOS already contains a source-confirmed voice pipeline (voice_lab.py and voice_gateway_api.py) registered through hub.py, including streaming STT/TTS, turn detection and barge-in handling. Focused Windows runs recorded 49 passed / 7 failed across eight voice/audio modules. Failures include unavailable sherpa_onnx, Starlette/httpx TestClient incompatibility and a POSIX permission assertion on Windows. Configured model files were absent locally; production service health was not checked. Digital Avatar profile, CosyVoice and Ditto rendering components and tests are also source-confirmed; five visual test modules recorded 35 passed / 6 failed, with sidecar TestClient and Windows permission issues. Ditto is visual output, not input vision. Public web sensing exists in agent_reach_sensor.py, but it is not desktop/camera perception. Reuse these assets and reconcile their owner contracts/runtime readiness; do not rebuild them.

**Required sensory controls:** explicit purpose-specific consent; visible capture/listening indicators; user pause, stop and revocation; tenant/principal binding; source and timestamp provenance; stale-observation detection; uncertainty/confidence; data minimisation and retention/deletion rules. Prefer DOM, accessibility tree and stable application APIs over brittle coordinate-only automation. Device availability is not permission to record, observe or act.

### 4. One durable autonomous mission engine

GHOST must accept an objective, clarify material ambiguity, understand constraints, create a plan, identify and mobilise authorised capabilities, coordinate specialists, execute permitted steps, evaluate evidence, replan when necessary and continue until verified completion or a genuine blocker.

Support multi-hour and multi-day work with durable mission state, parallel specialist tasks, checkpoints, interruption/cancellation, dynamic replanning, research and experimentation, resource/cost budgets, failure detection, reconciliation and independent verification. No blind retries after uncertain execution.

Every mission must carry a durable, auditable envelope containing at minimum: authenticated principal; tenant; purpose; consent references; objective and constraints; mission/session IDs; current state; plan and version; capability grants; budget; approval decisions; event history; action intents/results; evidence and provenance; verification; final outcome; cancellation/recovery state. Technical trace IDs correlate spans but are not identity or authority. Agent identity claims are not human authentication.

Separate **observe/read**, **draft/propose**, and **execute** permissions. Require explicit approval for consequential external, financial, destructive, publishing, deployment, migration, security or customer-impacting actions unless a separately approved policy grants bounded authority. Enforce least privilege, tenant isolation, scoped credentials, expiry/revocation, idempotency, action timelines, postcondition checks, safe checkpoints and human takeover. On ambiguity, identity mismatch, revoked consent, unexpected state or uncertain outcome, fail closed and reconcile rather than retry.

### 5. Specialist workforce — reuse existing factories

GHOST should discover and coordinate specialists from the existing Agent Factory and Software Factory. It must not rely on a static list of pretend agents or create parallel agents with separate memory and authority.

Illustrative roles include legal researcher, financial analyst, software architect, security engineer, sales intelligence analyst, scientific researcher, data scientist, visual designer, market researcher and operations specialist. Each worker needs a verifiable identity, declared capability, owner, permission scope, tenant binding, evaluation record, task contract and evidence-bearing output. ATHENA remains accountable for the integrated outcome; delegation does not transfer accountability.

The recovered six factory_hybrid_* modules are review, quality, transition and worker-guard foundations, not proof of a complete autonomous Agent or Software Factory. SkillForge remains a governed observe/review/proposal lifecycle, not an unrestricted self-executing skill runtime. Prove complete factory workflows before claiming them.

### 6. Product experiences — one GHOST, multiple useful modes

- **GHOST Business:** authorised business research and operations, opportunity discovery, sales workflows, customer follow-up and measurement against qualified enquiries and closed revenue.
- **GHOST Engineer:** inspect existing repositories, understand architecture, reproduce issues, create minimal patches, test, independently verify and prepare reviewable pull requests.
- **GHOST Research:** investigate questions, retrieve and corroborate evidence, compare hypotheses, identify contradictions and produce traceable research.
- **GHOST Operations:** monitor connected systems, interpret events, coordinate response and perform approved, bounded remediation with verified recovery.
- **GHOST Personal:** persistent context, natural voice, planning and authorised digital tasks across connected applications.

These are experience bundles under one identity, not separate applications with separate memories or agent hierarchies.

### 7. Real-world acceptance scenarios — target outcomes, not current capability claims

| Scenario | Required end-to-end outcome and evidence |
|---|---|
| Research mission | Given a question and time window, retrieve credible sources, corroborate claims, expose contradictions and unknowns, then deliver a cited brief with provenance and calibrated confidence. Measure source coverage, claim support, contradiction detection and correction rate. |
| Business growth mission | Discover target accounts, validate fit, deduplicate and apply suppression, research contacts, draft personalised outreach, obtain approval before sending, reconcile replies and report qualified enquiries and closed-revenue evidence. Measure verified conversion and duplicate/suppression errors, not activity volume. |
| Software engineering mission | Inspect the canonical repository, map dependencies, reproduce a defect, propose the smallest patch, run focused tests, obtain independent review and prepare a PR. Production deployment remains separately approval-gated. Evidence includes diff, test output, review and rollback plan. |
| Multi-application desktop mission | Observe authorised desktop state, identify applications and controls, execute a bounded multi-step task, verify important postconditions and stop on unexpected UI state. Record action timeline and permitted state evidence. |
| Voice-to-action mission | User speaks an objective; GHOST transcribes, resolves material ambiguity, explains its plan, performs only authorised steps, verifies the result and reads it back. User can interrupt, cancel or revoke capture. Measure latency, transcription accuracy, interruption response and task success. |
| Visual inspection mission | With explicit camera/screen consent, inspect a defined object or interface, detect a specified condition, cite image/time/region evidence and request human review below the confidence threshold. Measure false positives/negatives and calibration. |
| Specialist-team mission | Decompose a complex objective, assign bounded specialist tasks, reconcile evidence and conflicting outputs, detect missing coverage and deliver one independently checked result. Measure coordination overhead, conflict resolution and final quality. |
| Incident-response mission | Detect a permitted telemetry/event signal, gather evidence, diagnose, propose or execute only authorised remediation, then verify recovery and preserve an incident record. High-impact actions require approval. Measure detection, diagnosis, recovery and unintended-change rates. |
| Personal workflow mission | Use authorised calendar/email/task context to prioritise work, organise a plan and prepare drafts; external messages or consequential changes remain approval-gated. Measure task completion and user corrections. |
| Scientific workflow mission | Form a falsifiable hypothesis, retrieve evidence, design an experiment, analyse results, preserve provenance and compare outcomes against the hypothesis. Measure reproducibility and evidence quality. |

### 8. Domain-to-asset maturity register

Use this maturity scale consistently; assign a level only where evidence supports it:

- **M0 — Target defined:** product requirement exists; no implementation evidence located.
- **M1 — Source recovered:** relevant source or owner artefact identified.
- **M2 — Component tested:** focused tests or controlled local evaluation recorded.
- **M3 — GHOST integrated:** verified connection to the canonical GHOST identity/session/mission contract.
- **M4 — Runtime verified:** actual running environment and dependencies verified.
- **M5 — Mission verified:** end-to-end scenario independently completed with evidence.
- **M6 — Production hardened:** security, privacy, isolation, recovery, observability and operational controls independently reviewed.
- **M7 — Sustained outcome:** repeatable real-world quality and business/user outcomes measured over time.

| Domain | Recovered source / owner candidates | Evidence-supported position | Critical integration or proof gap |
|---|---|---|---|
| Cognitive | ModelRegistry/ModelRouter, LLMGateway, EIF, ATHENA benchmark | Source-level routing and model benchmark artefacts; no complete ATHENA agent proven | GHOST mission reasoning, calibration and independent task benchmarks |
| Persistent memory | MEMOS recovery repository and preserved owner snapshot; OLATH, G-Brain, Graphify, Economic Memory | MEMOS adapter candidate and owner evidence recovered; no production GHOST continuity | Authenticated principal, consent/revocation, canonical storage owner, cross-session tests |
| Visual | Digital Avatar visual profiles and Ditto renderer | Visual output/profile components source-confirmed and partially tested | Input-side screen/camera perception, grounded observations and GHOST mission integration |
| Auditory | Voice Lab, Sherpa/Whisper/Zipformer and voice gateway | Voice source and router registration confirmed; 49/7 focused test result | Dependency/model availability, failing tests, active runtime and GHOST identity binding |
| Conversational | Voice gateway, Conversation OS, avatar audio transport | Telephony voice turn pipeline and commercial conversation surfaces exist | Personal GHOST session, cross-provider continuity, full-duplex runtime proof |
| Physical/digital agency | JEVOS/ActionOS owner boundary; ORVEX execution adapter design; Open Commander | ORVEX governance primitives source-recovered; JEVOS source/runtime not yet located in inspected boundaries | Recover canonical JEVOS source/contract; prove desktop postconditions and safe takeover |
| Agentic | AgentOS snapshot, 74 EmpireOS agent modules, SOUL assets, Agent Factory foundations | Source declarations and preserved AgentOS review-stage work | Canonical registry, identity, worker runtime, permissions, coordination and evaluation |
| Software | EmpireOS execution plane, worker guards, six Hybrid Factory modules, SkillForge | Governed proposal/verification foundations source-recovered | Complete worker-to-PR lifecycle and independently verified execution |
| Research | Search Fabric, public agent_reach_sensor.py, knowledge graph components | Public-web sensor source with provenance; other research foundations | Source quality, coverage, evidence synthesis and GHOST mission integration |
| Predictive | Quanterlis, quantitative intelligence and EIF candidates | Existing programme/source candidates recorded | Runtime, validated forecasts, calibration and measured predictive lift |
| Commercial | Smart CRM, commercial Conversation OS, Economic Memory, revenue workflows | Existing commercial components and owner boundaries recorded | GHOST integration, canonical sales evidence and verified qualified-enquiry/revenue outcomes |
| Operational | Agent/tool execution plane, telemetry, ORVEX journal/recovery | Routing/governance and telemetry source contracts; ORVEX prototype primitives | Live event processing, operator workflows, incident drills and recovery verification |
| Creative | MediaOS and Digital Avatar generation/render assets | Existing media/avatar source components | GHOST-controlled creative workflows, rights/provenance and quality evaluation |
| Scientific/technical | EIF, Quant/Quanterlis, experimentation and engineering foundations | Source/programme artefacts exist | Reproducible integrated experiments and independently validated results |
| Adaptive learning | SkillForge, learning proposals, Economic Memory, ORVEX learner boundary | Review/proposal and verified-outcome concepts exist | Safe learning loop, approved updates, regression benchmarks and no self-authorised privilege growth |
| Security/governance | WARDEN/Governor, tenant isolation, A2A identity, execution plane, ORVEX | Multiple partial source controls recovered; no single GHOST authority envelope verified | Human identity/session/consent issuer, end-to-end tenant isolation, signed approvals, audit, revocation and recovery drills |

**Maturity rule:** source recovery does not imply M2; tests on a component do not imply M3; router registration does not prove runtime; a sidecar service definition does not prove the service is active; a synthetic test does not prove M5. Raise levels only with linked evidence.

### 9. Delivery sequence and dependencies

Keep the existing P0–P5 master execution sequence and tracker ownership. The following is the GHOST integration order within that sequence, not a competing roadmap or permission to bypass prerequisites:

1. **Preserve and recover:** identify each existing source, current owner, branch, worktree, contract, test and runtime. Preserve exact snapshots and dirty work.
2. **Unify identity and continuity:** obtain founder-approved human principal/session/consent authority; reconcile MEMOS/OLATH ownership; define one versioned GHOST session and mission envelope with tenant isolation and revocation.
3. **Perceive:** integrate existing voice/audio components; recover input visual/screen/camera capabilities; implement event/provenance and consent controls.
4. **Act:** recover JEVOS and its actual interface; integrate with ORVEX/WARDEN controls; prove observe/propose/execute separation and postcondition verification.
5. **Orchestrate:** connect the existing Agent Factory and Software Factory under ATHENA's accountable ownership and a shared mission/evidence model.
6. **Intelligence:** connect research, knowledge, predictive, commercial, creative and scientific capabilities through owner-approved interfaces.
7. **Prove:** complete increasingly complex real-world missions, independently evaluate results and publish evidence against the acceptance scenarios above.
8. **Harden and scale:** security review, tenant-isolation tests, privacy/retention, backup/restore, observability, cost controls, reliability and sustained outcome measurement before commercial scale.

Identity, tenant isolation, consent, action authority, audit and recovery are cross-cutting prerequisites, not late-stage polish. Do not build a parallel subsystem where a suitable existing owner and contract already exist.

### 10. Product quality and operating scorecard

- **Memory:** correct retrieval, cross-session/provider continuity, provenance, deletion/retention compliance and stale/conflicting memory handling.
- **Perception:** grounded observations, source/time/region provenance, capture consent, detection quality and stale-input rejection.
- **Voice:** end-to-end latency, naturalness, speech accuracy, barge-in/interruption response, turn completion and recovery from dropped streams.
- **Computer operation:** task success, verified postconditions, unexpected-state stop rate, safe takeover and recovery; never score clicks alone.
- **Reasoning:** evidence support, calibration, contradiction handling, uncertainty and performance against reproducible baselines.
- **Agents:** specialist task quality, coordination overhead, permission compliance, conflict resolution and attributable ownership.
- **Software:** reproducible tests, minimal diffs, independent review, security checks and verified rollback.
- **Learning:** measurable improvement against frozen historical baselines, regression detection and controlled approval of changes.
- **Autonomy:** proportion of objectives completed correctly within authorised scope, with honest blocker and escalation reporting.
- **Security:** fail-closed access, tenant isolation, least privilege, consent revocation, audit completeness, recoverability and incident response.
- **Economics:** cost, latency and human intervention per successfully completed objective; business outcomes measured as qualified enquiries, sales and retained revenue where applicable.

Do not claim human-level intelligence, perfect accuracy or superiority by slogan. Establish baselines, test sets, confidence calibration, independent evaluation and sustained real-world results.

### 11. Governance and external risk reference

Apply risk controls throughout design, testing, deployment and operation. NIST's AI Risk Management Framework functions GOVERN, MAP, MEASURE and MANAGE provide a useful external reference for lifecycle governance, evaluation, monitoring and response. This is a reference, not a substitute for Empire AI's founder approvals or security controls: https://www.nist.gov/itl/ai-risk-management-framework.

### 12. Immediate accountable work items

ATHENA owns the following bounded work in this existing tracker:

1. Reconcile current GHOST/Dot source recovery, archive and preserved MEMOS snapshot with their original owners; keep source snapshots untouched until owner-led review.
2. Produce a canonical source-to-owner/interface inventory for AgentOS staged work, voice gateway, avatar sidecars, Search Fabric, Quanterlis/EIF, ORVEX, Open Commander and JEVOS.
3. Recover the authoritative human principal/session/consent issuer and JEVOS computer-use contract before approving a GHOST mission schema or adapter.
4. Define minimum versioned GHOST identity/session/mission/evidence contracts only after existing owner contracts have been read and reconciled. Do not duplicate MEMOS or OLATH.
5. Turn acceptance scenarios and the scorecard into traceable tests and evidence requirements; record exact test commands, environment, results, failures and runtime boundary.
6. Prioritise a first useful, low-risk mission that proves the shared identity, memory, perception, planning, action and verification path without external consequential actions. Do not simulate missing modalities.
7. Update this tracker and canonical owner records with evidence after each bounded milestone.

**Current disposition:** the full GHOST product specification is now the founder-approved target recorded in this tracker. Recovered source assets and partial tests are recorded separately from GHOST integration, runtime, mission, production and commercial proof. No application code, runtime configuration, production data, service, model, deployment or authority setting is changed by this documentation update. No merge, PR or deployment is authorised by this update.


## 2026-12-25 GHOST mission-contract implementation — first code milestone

- Added a bounded GHOST mission-contract slice on isolated working branch `feat/ghost-core-mission-engine-20261225`, based on the preserved local source commit `5e8e0c0579f4e0a90602bb52fe42a610abf5609f`. The isolated workspace is on Z: at `Z:\EmpireRecovery\GHOST-Engineering\empire_os_shared_worktree`; the original C: source checkout and source branch were left unchanged.
- Added `empire_os/ghost/mission.py`, `mission_lifecycle.py`, `mission_transitions.py`, package exports and `tests/test_ghost_mission_contract.py`. The contracts cover tenant/principal/purpose/consent evidence binding, provenance-backed evidence, scoped capability requests, founder approval references for consequential capabilities, bounded budget declarations, ordered plans, append-only hash-chained mission events, fail-closed lifecycle transitions, uncertain-outcome reconciliation (no blind retry), and independent verification before completion.
- The contract deliberately reports `execution_authority = none`. It does not authenticate principals, persist missions, connect MEMOS, invoke tools, capture audio/video/screens, operate a desktop, or grant external/financial/deployment authority. Existing owners and founder gates remain authoritative.
- Focused verification: `python -m pytest tests/test_agi_memory.py tests/test_ghost_mission_contract.py -q` — **18 passed**; `python -m py_compile empire_os/ghost/mission.py empire_os/ghost/mission_lifecycle.py empire_os/ghost/mission_transitions.py empire_os/ghost/__init__.py` — PASS; `git diff --check 5e8e0c0579f4e0a90602bb52fe42a610abf5609f HEAD` — PASS. Git readback confirmed exactly five added paths and each committed blob matched its working file.
- Local commit: `44fe0109e741310c4b76f0d92f226e30f9779707` (parent `5e8e0c0579f4e0a90602bb52fe42a610abf5609f`). The commit exists in the isolated Z: clone only. It has not been pushed, opened as a PR, merged or deployed. The remote GitHub repository does not currently expose the local base commit or feature branch, so remote publication remains unperformed.
- Repository-wide `git fsck` was not a valid completion check in this shared partial clone: the source object store is a partial/promisor clone with many unrelated missing blobs. The new commit, its five blobs, tree diff and whitespace check were individually readable and verified; full repository connectivity remains unverified.
- This milestone is a first contract foundation, not a completed GHOST product or proof of the original Dot source. Original source recovery, authenticated identity/consent integration, MEMOS continuity, voice/audio and visual perception, JEVOS computer operation, specialist orchestration, durable mission persistence, independent end-to-end missions, runtime and production hardening remain open. No runtime, production data, deployment, service or external action changed.
