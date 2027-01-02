# ATHENA Capability-Owner Crosswalk V1

**Status:** Repository evidence map; not a runtime health attestation.  
**Branch:** `founder/athena-frontier-foundation-v1-20261227`  
**Parent:** Qwen Blueprint V7 and `docs/agi/ATHENA_FRONTIER_INTELLIGENCE_ARCHITECTURE_V1.md`.

## Purpose

Map ATHENA's cognitive and sensory requirements to existing EmpireOS code owners before implementing integrations. Reuse canonical systems; do not create duplicate runtimes, registries, memory stores, schedulers or event buses.

Statuses distinguish repository implementation from runtime operation:
- **CODE PRESENT — RUNTIME UNVERIFIED:** implementation exists in this branch; no current host/model/service health evidence has been collected.
- **PARTIAL CONTRACT:** a schema, policy or bounded component exists, but not the full capability.
- **NOT LOCATED:** no suitable implementation was found in this branch tree during this inspection. This is not proof that no external or separately hosted implementation exists.
- **BOUNDED OWNER:** an existing subsystem owns a narrower function and must not be expanded by assumption.

## Capability map

| ATHENA requirement | Existing owner / evidence | Repository status | Gap / integration rule |
|---|---|---|---|
| Speech recognition (STT) | `empire_os/voice_lab.py`: Sherpa-ONNX Whisper and streaming Zipformer verifier | CODE PRESENT — RUNTIME UNVERIFIED | Existing voice path is configured for telephony PCM; verify model files, dependencies, latency, language/accent coverage and live microphone route before claiming availability. |
| Speech generation (TTS) | `empire_os/voice_lab.py`: Sherpa-ONNX Kokoro streaming; `empire_os/cosyvoice3_sidecar_service.py`: authenticated CosyVoice3 sidecar | CODE PRESENT — RUNTIME UNVERIFIED | Distinguish local Kokoro from separately hosted GPU sidecar. No host/model health evidence in this review. |
| Voice transport / conversation | `empire_os/voice_gateway_api.py`, `empire_os/voice_routing_policy.py` | BOUNDED OWNER | Vonage/WebSocket telephony flow, webhook and websocket tokens, health gate, turn recording and opt-out flow. This is not yet a general ATHENA microphone/desktop conversation interface. |
| Turn-taking / endpointing | `VoiceTurnDetector` in `voice_lab.py` | CODE PRESENT — RUNTIME UNVERIFIED | RMS threshold and silence endpointing detect speech activity; this is not robust noise classification, speaker diarisation or speech separation. |
| Barge-in / interruption | Voice gateway streaming playback cancellation and tests | CODE PRESENT — RUNTIME UNVERIFIED | Existing telephony playback interruption is a useful component; test provider buffering, cancellation races and real acoustic echo. |
| Speaker diarisation | No diarisation implementation identified in the inspected tree | NOT LOCATED | Implement only after selecting a compatible diarisation model/service and evaluating overlap, accents, noise and speaker continuity. |
| Speaker identity recognition | CosyVoice3 sidecar registers a synthetic voice using consent evidence; it is voice generation, not speaker identification | NOT LOCATED | Do not mistake voice cloning/voice profiles for identity recognition. Anonymous diarisation by default; any identity matching needs explicit opt-in enrolment and strong privacy controls. |
| Background noise / acoustic events | RMS endpointing exists; no environmental sound-event classifier identified | PARTIAL CONTRACT | Need noise taxonomy, event detection, temporal segmentation, signal-quality assessment and confidence-calibrated output. Preserve relevant background context. |
| Emotion / vocal affect | Emotion-aware prompt files exist, but no acoustic affect model or validated inference pipeline identified | NOT LOCATED | Prompt text is not emotion-recognition capability. Estimate vocal cues probabilistically; never claim mind-reading, diagnosis, deception or intent inference. |
| Danger / hazard perception | Existing safety policies and decision controls exist in other domains; no audio/visual hazard perception model identified | NOT LOCATED | Add sound/visual event detection and risk triage; distinguish cue, suspected hazard and confirmed event. Emergency or third-party escalation must be separately authorised. |
| Eyes: image/video/screen perception | Modality declarations in `agi_control_plane.py`; no unified sensory perception adapter identified in inspected tree | PARTIAL CONTRACT | Find/reuse approved vision, document, browser and screen capture owners. No live camera/screen perception claim. |
| Hands: browser/desktop/application/device action | Computer-use operator prompts exist; JEVOS implementation/adapter not located in this branch tree | NOT LOCATED | JEVOS remains the intended canonical action owner from the approved architecture. Retrieve its actual repository/service before wiring; no substitute executor. |
| Cognitive task intake | `empire_os/agi_control_plane.py`: universal task packet, modality contracts and fusion bridge | IMPLEMENTED — LOCAL TESTS PASSED | The fusion bridge consumes structured provider observations; no full perceive-plan-delegate-act-observe-learn loop or live provider is claimed. |\n| Multimodal evidence fusion | `empire_os/cognitive_fusion.py`, bridged from `agi_control_plane.py` | IMPLEMENTED — 40 FOCUSED TESTS PASSED | Temporal decay, source reliability, quality weighting, correlation-group deduplication, conflict preservation, provenance, risk-cue corroboration and consent provenance. It fuses provider outputs; it is not a perception model and has no action authority. |\n| Audio model output adapter/client | `empire_os/audio_provider_adapters.py` | IMPLEMENTED — 44 FOCUSED TESTS PASSED | Normalises MOSS/FunASR speaker-attributed segments and includes a consent-gated, bounded-memory streaming client for OpenAI-compatible inference endpoints. Remote endpoints require HTTPS. Client protocol is mock-tested only; no model weights or real inference endpoint are connected. |
| Executive/company coordination | `empire_os/astra_executive.py`, `astra_dispatcher.py`, `astra_department_dispatch.py` | BOUNDED OWNER | Existing ASTRA company/department operations and bounded internal jobs. ATHENA is the founder-designated cognitive/engineering lead; preserve ASTRA as an existing component, not a competing ATHENA authority. |
| Quantitative intelligence | `empire_os/quant_brain.py`, `quant_brain_api.py` | BOUNDED OWNER | Quantitative/economic analysis and predictive decision support; not a general causal world model or scientific simulator. |
| Memory query contracts | `empire_os/agi_memory.py` | PARTIAL CONTRACT | Typed/scoped memory retrieval request and review contracts; module explicitly does not persist memory. |
| Durable task/engineering memory | `empire_os/coder/memory.py`, `completion_task_memory.py`, `commercial_adaptive_event_journal.py` | BOUNDED OWNER | Existing task-attempt, coder-context and commercial-event memories have separate scopes. Do not merge or label them as universal personal/episodic memory. |
| Honcho / MEMOS / EmpireDB memory integration | No direct Honcho/MEMOS adapter identified in inspected tree; canonical database and memory ownership require retrieval from their own repositories/services | NOT LOCATED HERE | Resolve actual API, schema, tenant boundaries and retention policy before connecting. Do not create a competing store. |
| Specialist skills | `empire_os/skillforge.py` plus evaluation, sandbox, trust and promotion modules | BOUNDED OWNER | Catalogue/review/promotion path exists. Skill inventory is not a live authenticated agent workforce; approvals are digest-pinned and fail-closed. |
| AgentOS workforce | `docs/architecture/AGENTOS_CODER_ROOT_IDENTITY_HANDSHAKE_20261022.md`; `empire_os/agentos_evidence_adapter.py` | PARTIAL EVIDENCE | A read-only ATHENA adapter now reads the canonical `DepartmentWorkQueue.read_completed_work()` record and binds tenant, proposal branch, allowed paths and required tests. It does not authenticate the worker, verify receipt authenticity, connect WARDEN, or grant promotion. Public cognitive-run wiring remains held until trusted tenant identity is supplied by the existing auth owner. |
| Verification | `empire_os/execution_plane_verification.py`, `candidate_verification.py`, `swarm_v6.py` | BOUNDED OWNER | Swarm V6 is deterministic repository verification across bounded lanes, not a general research council or sensory verifier. |
| Event / nervous-system feedback | Telephony provider events, commercial adaptive event journal, analytics event contracts and execution-plane telemetry | PARTIAL / DISTRIBUTED | Multiple domain-specific event owners exist. No unified real-time cognitive nervous system was identified; integrate via canonical event contracts, not a new parallel bus. |

## Key architectural conclusions

1. **Voice foundation exists.** Reuse Voice Lab, its gateway, routing policy, decision judge, TTS and existing tests. Its current design is primarily an outbound B2B telephony system, not a universal ambient voice intelligence system.
2. **The largest voice gap is acoustic understanding.** STT, TTS and RMS endpointing do not provide diarisation, speaker identity, source separation, background sound classification, emotion estimation or hazard recognition.
3. **Speaker recognition and voice generation are separate.** CosyVoice voice registration with consent evidence supports voice synthesis. It does not establish who is speaking.
4. **Emotion and danger remain unimplemented.** Existing emotion-aware prompt assets and general safety policies cannot be represented as acoustic affect or hazard detection.
5. **ATHENA must not duplicate ASTRA.** ATHENA owns the new cognitive architecture and integration direction. Existing ASTRA executive and dispatch components retain their bounded company-operating responsibilities unless an approved migration explicitly changes ownership.
6. **Memory is distributed and typed.** Existing task, commercial, economic and AGI memory contracts have distinct semantics. Resolve canonical Honcho/MEMOS/EmpireDB owners before integration.
7. **JEVOS must be retrieved, not replaced.** No JEVOS adapter was found in this branch tree, no dedicated JEVOS repository was present among the 38 repositories accessible to the connected GitHub account, and exact JEVOS source references were not found in the Library search. The archived NOD evaluation identifies EmpireOS `typesafe/jev-1.13` as a decision adapter and explicitly distinguishes it from NOD's `jev-1.14` trust check; neither establishes the JEVOS browser/desktop action owner. NOD was evaluated only as an isolated candidate and was not installed or approved. Do not conflate or substitute these systems.
8. **ORVEX must be retrieved, not recreated.** No canonical ORVEX repository or source document was recovered from the accessible repositories or Library search. Existing Control Fabric, ASTRA queues, execution leases and domain-specific Governor controls remain bounded owners; do not create a duplicate workflow engine, audit store or recovery platform to fill this retrieval gap.
9. **No operational claims from source presence.** Runtime host, models, credentials, workers, live input devices and deployment health have not been checked.

## Next implementation sequence

- **A — Voice integration:** map Voice Lab and its gateway into ATHENA's modality adapter contract; keep telephony-specific routing separate from personal/live conversation.
- **B — Acoustic intelligence:** choose/evaluate components for diarisation, overlap/source separation, background event detection and noise robustness. Add emotion/hazard inference only with calibration and subgroup evaluations.
- **C — Retrieve sensory/action owners:** recover the canonical JEVOS, vision/screen and live microphone interfaces from their actual repositories/services.
- **D — Cognitive integration:** map ASTRA, AgentOS, SkillForge, memory and event owners into a single ATHENA capability resolver without introducing a second registry or scheduler.
- **E — Verification:** add unit, integration, noisy multi-speaker, privacy, false-alarm and fail-closed tests; execute in a suitable environment and report exact results.

All new sensory and affective/safety capabilities remain `not_resolved` until actual providers, permissions, data handling and runtime health are independently verified.


## Cognitive fusion implementation update

The new `empire_os/cognitive_fusion.py` is a deterministic evidence-fusion kernel connected to the existing ATHENA control plane. It accepts typed observations from governed perception providers and returns provenance-bearing hypotheses, unresolved conflicts, risk-cue triage and requests for additional evidence. It explicitly avoids correlated double counting, discounts stale/low-quality evidence, rejects sensitive internal-state judgements, and requires consent evidence for speaker identity claims.

The 32 focused tests for the fusion kernel and control-plane bridge passed on the connected Windows development machine. No live perception provider, diarisation, acoustic event model, emotion model, hazard detector, camera or microphone integration is thereby verified. The next gap is genuine provider inference and benchmark/evaluation, not another speech wrapper.


## Frontier audio model research and adapter status

The first benchmark candidate is OpenMOSS MOSS-Transcribe-Diarize 0.9B (Apache-2.0), for multilingual long-form ASR, anonymous diarisation, timestamps and acoustic-event annotations. The adapter in `empire_os/audio_provider_adapters.py` normalises documented FunASR `sentence_info` and compatible segment payloads. It does not load or call the model; model scores remain uncalibrated until an explicit calibration mapping is supplied.

Later comparison lanes: MiDashengLM-Spatial 8B for binaural spatial understanding; LAION Timestamped Audio Captioning 9.05B for dense polyphonic soundscape timelines; LFM3-Omni-2B for integrated audio/video/text interaction subject to license review. The connected laptop's measured 4 GB RAM and Celeron N4120 make it unsuitable for model inference. Use an already-available free GPU session for the first benchmark; no paid infrastructure is approved.

The adapter, mock-tested streaming client, fusion kernel and control-plane tests currently pass 44 focused tests locally. This is code verification only, not model inference or live voice capability.



## OpenUI generative interface owner

**Architecture:** `docs/agi/ATHENA_OPENUI_GENERATIVE_INTERFACE_ARCHITECTURE_V1.md`  
**Selected project:** Thesys OpenUI / OpenUI Lang (`thesysdev/openui`).

- **Owner boundary:** OpenUI is the generative presentation and interaction layer in the Experience and Control strategic layer. It does not own cognition, model routing, memory, agent execution, workflow state, databases or authorization.
- **ATHENA surfaces:** founder/executive cockpit and AGI research/cognitive workbench. GHOST may reuse the same approved components without being conflated with ATHENA.
- **Existing owners retained:** EmpireOS frontend/API and audit; ATHENA cognition; AgentOS workforce; JEVOS governed computer use; Open Commander / IFOS / EIF model routing; MEMOS / G-Brain / EmpireDB / OLATH DB memory and data; WARDEN / Governor / Control Fabric permissions and approvals; existing Voice Lab and sensory providers.
- **Security:** model-generated OpenUI Lang is untrusted declarative data. Only allowlisted, schema-validated components render. Generated UI cannot execute arbitrary code or invoke privileged APIs. State changes route through existing backend owners and WARDEN/Governor.
- **Implementation status:** architecture specification committed to this branch. Canonical frontend/framework has not yet been retrieved; no package installed, app scaffolded, UI deployed or live integration verified.
- **Next:** retrieve the existing frontend owner and stack, then run a minimal read-only compatibility spike. Do not create a second frontend platform or require OpenUI Cloud/Gateway.


## OpenUI implementation verification — 27 December 2026

- **Canonical frontend owner:** `apps/search-command-centre` — existing Empire Founder Console. No parallel frontend app created.
- **Implementation:** `/athena` route, Founder Console navigation, Thesys OpenUI Lang renderer (`@openuidev/react-lang@1.4.2`), Zod 4.6.7 component schemas and local allowlisted components.
- **Read-only integration:** server-side reads from `/v1/agi-control/health`, `/capabilities` and `/intelligence/architecture`.
- **Preview integration:** same-origin POST route to `/v1/agi-control/intelligence/route/preview`; routing preview only, no model inference, task creation or execution.
- **Security boundary:** generated UI is declarative and schema-validated; no arbitrary code or privileged action dispatch. Same-origin validation is not authentication; existing frontend/edge access control must be verified before external exposure.
- **Verification:** Next.js production build passed; targeted ESLint passed. Full-app ESLint reports three unrelated existing findings in `department/observed-trend.tsx` and `department/quora/page.tsx`. GATED fallback and mock API contract runtime tests passed.
- **Not verified:** live EmpireOS API connectivity, live model routing, live ATHENA generation/streaming, frontend access-control assurance or deployment.
- **Owner status:** OpenUI presentation layer implemented locally; ATHENA model-authored generation remains unconnected because no dedicated generation/stream endpoint was located. WARDEN/Governor remain the authority owners.


## Existing LLM gateway — generation integration boundary

- **Existing owner:** `empire_os/llm_gateway.py` — `LLMGateway.chat()`, using the canonical `ModelRouter` and model registry.
- **API exposure:** no authenticated ATHENA model-generation/OpenUI streaming endpoint was located in the inspected Hub. The AGI control-plane route preview selects a route but does not invoke the model. Conversation OS is event normalization/readback, not chat generation.
- **Integration rule:** reuse LLMGateway; do not create a second gateway or call provider APIs directly from the frontend.
- **Gate:** a protected backend adapter needs tenant/session authentication, WARDEN/Governor checks, provider allowlists, token/cost budgets, rate limits, audit receipts and prompt-injection controls. Model calls may incur provider cost.
- **Status:** no live model generation enabled or invoked by the OpenUI workbench.


## 27 December 2026 — generation-control owner recovery audit

A second source-level pass checked adjacent canonical identity, tenant, governance and budget modules before considering any adapter. The following components exist, but none is a valid substitute for the missing ATHENA generation control owners:

| Existing module | Verified responsibility | Why it is not the ATHENA generation adapter |
|---|---|---|
| `empire_os/revenue_crm_signed_auth.py` | Pinned Ed25519 bearer verification, subject + tenant membership lookup | Hard-scoped to audience `empire-revenue-crm` and scope `crm:read`. Do not widen its audience/scope or treat a CRM token as ATHENA authority. |
| `empire_os/saas_scale.py` and `tenant_isolation.py` | Tenant membership value object and tenant-resource permission comparison | Membership data and a deterministic comparison are not request authentication, a trusted membership loader or an ATHENA-scoped principal. |
| `empire_os/agent_runtime_identity_evidence.py`, `agent_identity_root_adapter.py`, `agent_peer_identity.py` | Read-only OS provenance for two explicitly inventoried managed worker processes | Explicitly reports no tenant identity, no activated authenticated collaboration and no execution authority. It is process evidence, not end-user/session authentication. |
| `empire_os/department_budget_ledger.py` | Locked company/department resource accounting for model tokens and external-cost cents | Reservations are keyed to department work items, not tenant/request USD spend. It is not an atomic tenant-generation budget ledger and must not be relabelled as one. |
| `empire_os/outbound_governor.py` | Evidence-gated outbound email review and send eligibility | Its policy domain is commercial outbound email. It is not a general WARDEN/Governor decision service for model generation. |
| `empire_os/control_fabric.py` | Side-effect-free component/event contracts and routing | Component authority labels and event routing do not authenticate principals or issue signed policy decisions. |
| `empire_os/a2a_identity_api.py` | Discovery-only signed agent identity verification | Its declared scopes are discovery/commerce intent and execution authority remains none; it is not a human ATHENA session verifier or generation policy. |

### Recovery conclusion

- **Authenticated ATHENA principal:** NOT FOUND. The CRM verifier is a separate audience/scope and remains unchanged.
- **WARDEN/Governor generation decision:** NOT FOUND. The outbound email Governor and control-fabric metadata are not substitutes.
- **Atomic tenant USD generation budget:** NOT FOUND. The department resource ledger is not tenant-scoped accounting.
- **Production rate-limit receipt and durable generation audit sink:** NOT FOUND as compatible, wired generation owners.
- **Hub injection:** intentionally absent. `create_agi_control_router()` is mounted without `generation_service`; `POST /v1/agi-control/generation` therefore remains HTTP 503.

No adapter was fabricated around an unrelated owner, no authentication scope was widened, no new competing governance or accounting system was created, and no provider call was made. The correct next implementation is a narrowly scoped integration against the actual canonical ATHENA identity/issuer, WARDEN/Governor, tenant-budget, rate-limit and audit owners once their callable contracts and trust boundaries are identified. Until then, model execution remains disabled.


### Cross-repository recovery — Hermes and G-Brain (27 December 2026)

The connected account's other repositories were inspected for candidate identity and governance owners. These are useful adjacent capabilities, but the source evidence does not establish them as the canonical ATHENA/WARDEN owners:

| Repository / component | Evidence found | Integration decision |
|---|---|---|
| `EmpireHermes/hermes_cli/dashboard_auth` | Generic session and bearer-token provider interfaces; exact-path token-auth middleware; provider registry; token principals carry principal/provider/scopes; auth audit log redacts token-like fields. | Candidate reusable authentication pattern only. It belongs to Hermes' own dashboard/runtime and provider registry. No verified EmpireOS tenant-membership binding, ATHENA audience/scope issuer, or cross-runtime trust contract was found. Do not mount it directly or treat a Hermes principal as an EmpireOS principal. |
| `EmpireHermes/gateway/relay/auth.py` | HMAC-signed relay upgrade tokens and per-tenant inbound delivery signatures with replay-window checks. | Relay transport authentication, not ATHENA user identity or WARDEN policy. Keep within the relay boundary. |
| `EmpireHermes/agent/iteration_budget.py` | Thread-safe per-agent iteration counter. | Iteration cap only; not monetary USD budget, tenant accounting or provider-cost reservation. |
| `g-brain/system/product_governance.md` | Product-line-specific operator-review rules: read-only/report-only behavior, no automatic outbound contact for selected agents, and event logging. | Operational product guardrails, not a general signed model-generation policy decision point. |
| `IFOS/README.md` | Repository currently exposes a single high-level README in its default-branch tree. | No callable identity/governance/budget adapter evidenced by this repository snapshot. |

**Cross-repository conclusion:** a potentially reusable machine-token authentication seam exists in Hermes, but no verified trust bridge connects it to EmpireOS tenant identity and ATHENA request authority. Reuse would require an explicit, reviewed issuer/audience/scope contract and tenant-membership resolution at the EmpireOS boundary. The Hermes relay HMAC and agent iteration budget are not substitutes.

No cross-repository code was imported, no credentials or secrets were read, no unrelated repo was modified, and no provider execution was attempted.


### Canonical identity and authority owner recovery — deeper branch-tree audit (27 December 2026)

A recursive inventory of the complete ATHENA implementation branch exposed additional identity and authority modules that were not found by the earlier narrow filename pass. Their contracts were read directly. They improve the owner map but do not close the generation gate:

| Existing owner | Verified contract | ATHENA integration boundary |
|---|---|---|
| `empire_os/human_principal_identity.py` | Verifies short-lived Ed25519 assertions from a pinned first-party identity authority, with fixed issuer `empire-first-party-identity` and audience `empire-human-principal-binding`; tenant-scoped evidence writer is designed around a narrow database function. | This is human-principal evidence/persistence, not an ATHENA session authenticator. Production persistence is explicitly unavailable until a separately approved migration and dedicated database LOGIN/EXECUTE grant exist. Do not assume it issues ATHENA bearer tokens or silently add a new audience. |
| `empire_os/agent_peer_identity.py` and `agent_runtime_identity_evidence.py` | Root-broker provenance for explicitly allowlisted existing systemd workers; checks process/unit provenance and returns zero-authority evidence. | The contract explicitly says no signing key issued, no queue-write authority, no execution authority and no tenant identity binding. It cannot authenticate a web user or grant ATHENA generation authority. |
| `empire_os/agent_root_signing_custody.py` | Root-only signing-custody proposal for observe-only process-origin receipts. | Source states it is not installed into the live privileged helper; tenant scope is unbound; queue and execution authority are false/none. Not a deployed agent identity issuer. |
| `empire_os/runtime_control_adjudication.py` | Read-only adjudication of fresh structured runtime artifacts against named control evidence keys. | It assesses evidence presence/effectiveness; it is not an online policy enforcement point, signed WARDEN decision, principal authorizer or request-scoped capability grant. |
| `empire_os/agi_control_plane.py` | Builds cognitive packets and represents policy/verifier/authority state; execution readiness is a derived preview field and `execution_performed=false`. | Cognitive planning/preview contract only. Caller-supplied policy fields are not an independently authenticated policy decision. |
| `empire_os/department_budget_ledger.py` | Atomic/idempotent company and department reservations for model tokens and external-cost cents, keyed to department work attempts. | Explicitly has no cash-spend or external-execution authority. It is not a tenant/request USD ledger and its units/keying do not satisfy the generation service's reservation contract. |

The historical root-helper documents also constrain the live identity claim: the existing protected helper milestone is read-only identity preflight for the inventoried Coder and Strategy/Executive roles. Separate root-held signing custody, public-key enrollment, replay protection and real message/task authority were still gated. A service UID or process attestation is not a tenant principal.

**Revised recovery conclusion:** the branch has credible first-party human-principal evidence and managed-worker provenance building blocks, but no verified ATHENA audience/scope issuer and session authenticator; no callable WARDEN/Governor decision endpoint for `athena.openui.generate`; no atomic tenant/request USD reservation owner; and no verified production rate-limit/audit adapter pair. The earlier HTTP 503 fail-closed mount is therefore correct and must remain unchanged. No source code, migration, key, service, permission or runtime was changed by this audit.


### Historical correction — September 2026 authority and identity work (27 December 2026)

The previous recovery conclusion was incomplete because it did not reconcile the September 2026 `feature/revenue-intelligence-v2` branch and its still-open PR #1. That branch contains substantive earlier identity, policy and governance work:

- `empire_os/outbound_governor.py`: a fail-closed policy engine for Phase 3E outbound automation, with OBSERVE / ASSIST / GUARDED_EXECUTE modes, evidence holds, approval/send gates and explicit mutation-authority output.
- `empire_os/a2a_identity.py` and `a2a_identity_api.py`: signed agent-identity verification, trusted key IDs, timestamp freshness, nonce replay protection and narrowly limited `discovery` / `commerce.intent` scopes. The implementation explicitly grants no execution authority. Its process-local nonce registry is test/local-only; the September migrations add a persistent nonce registry path.
- `supabase/migrations/20260920164909_bounded_gtm_standing_authority.sql` and `20260920165446_harden_standing_authority_first_touch.sql`: database-enforced, bounded GTM standing authority with evidence, expiry, suppression, first-touch and daily-cap controls. This is real, domain-specific approval automation, not merely a proposal.
- `empire_os/enterprise_controls.py`: tenant-keyed evidence contracts for access control, data isolation, auditability, security monitoring, backup/DR, reliability and compliance.
- `docs/AUTHENTIK_IDENTITY_INTAKE_2026-09-21.md`: an explicit identity-edge decision for Authentik as a planned identity provider, with staging and founder/security gates; it expressly does not authorize production identity cutover.

**Provenance and status matter:** PR #1 was created 14 September 2026 and remains open/unmerged. The above source therefore proves that this work existed in the September development branch; it does not, by itself, prove that all of it reached the deployed production runtime. The September Authentik document is a planned identity-edge decision, not evidence that Authentik was deployed. The outbound Governor is specifically a commercial outbound policy engine, and the A2A identity verifier is specifically agent discovery/commerce-intent authentication. Neither should be misrepresented as a general WARDEN model-generation decision API.

**Correction to the December audit:** the right conclusion is not that Empire had no identity or governance work. It had meaningful September implementations and database authority controls, some on an unmerged branch and with sharply bounded scopes. The remaining task is to recover the canonical approved/merged/deployed state, then map the existing owners and policy semantics into ATHENA generation without replacing or broadening them. The previous blanket “WARDEN/Governor generation decision NOT FOUND” remains true only for a callable, general ATHENA generation policy interface; it must not erase the September Governor, A2A identity and standing-authority work.


## September-to-ATHENA branch ancestry reconciliation — 27 December 2026

A deeper repository comparison establishes that the September architecture is not merely a disconnected historical snapshot:

- September PR #1 (feature/revenue-intelligence-v2, created 14 September 2026) is an ancestor of the current ATHENA foundation branch. GitHub compare reports the ATHENA branch as 2,553 commits ahead and zero commits behind the September branch. This is branch ancestry evidence, not proof that PR #1 itself was merged or that its code was deployed.
- The current ATHENA branch still contains the September empire_os/a2a_identity.py, a2a_identity_api.py, enterprise_controls.py, control_fabric.py, gtm_standing_bridge.py, outbound_governor.py, docs/AGI_INTELLIGENCE_ARCHITECTURE.md, and the September authority/identity migrations. Several have evolved since September; others retain the same blob SHA. Reuse and compare these owners rather than recreating them.
- The September AGI architecture (20 September) already defines the full cognitive cycle — perceive, understand, remember, model, reason, plan, simulate, delegate, verify, govern, execute, observe outcomes and learn — and explicitly separates intelligence from authority. Its policy/constitutional control plane, execution bus and agent identity/trust layers are architectural predecessors to ATHENA's current cognitive and generation boundary.
- control_fabric.py is a shared, side-effect-free component/event registry with explicit authority levels (observe, internal_write, governed_external, founder_gate) and component ownership. It is not itself an authentication service or policy decision point.
- The A2A identity implementation supports signed agent claims, key allowlisting, freshness and replay checks, but only discovery and commerce.intent scopes; the API explicitly reports no execution, payment or allocation authority. Its September persistent nonce migration is explicitly staged and says no production apply/no execution authority.
- The standing-authority SQL is a genuine bounded, database-enforced managed-service buyer/outbound approval path: evidence gates, verified decision-maker contact, suppression, expiry, first-touch and a daily cap. The gtm_standing_bridge.py only asks the RPC to review candidates and proposes outbound intents; the separate Outbound Governor remains the only owner allowed to approve/send under its own gates. This is not a general-purpose ATHENA model-generation policy.
- The Outbound Governor has evolved on the ATHENA branch (current file blob differs from September) and remains a commercial outbound-specific policy engine. Do not rename it or reinterpret it as the WARDEN generation decision service.
- September Authentik intake remains a planned identity-edge design with staging and founder/security gates, not proof of a deployed identity provider or production cutover.
- September PR #10/#11 recovery records concern Lead Smart buyer-supply/pilot assets and governed agent intelligence/personas. Their closed issue state and changed-file lists are not, by themselves, proof of merge or deployment; they do not replace the branch-ancestry check above.

### Reconciliation consequence

The December generation work must integrate through existing EmpireOS owners and their established trust boundaries. The current missing pieces are the ATHENA-specific composition/adapters: authenticated human/tenant/session principal, a request-scoped WARDEN decision receipt for model generation, tenant-scoped atomic USD reservation, production rate-limit receipt and durable audit sink. These are not permission to build parallel identity, control-fabric, outbound-governor or budget systems. Keep the generation route disabled until each existing owner and its adapter contract is proven end-to-end.


## Acoustic scene event perception implementation — 27 December 2026

The existing MOSS audio adapter has been extended in place; no second audio platform or runtime was introduced.

- `MossTranscribeDiarizeAdapter.parse_acoustic_events` normalises optional time-aligned acoustic event annotations, retaining source model, event time bounds, audio evidence reference, provider score and stable event identity.
- `acoustic_events_to_observations` promotes event hypotheses into the existing `CognitiveFusionKernel` only when an explicit calibration mapping and calibration reference are supplied. A raw provider score is never treated as calibrated confidence.
- A small allowlist maps explicit acoustic labels such as smoke/fire alarms, sirens, glass breaking, crashes, collisions, impacts, cries for help and distress calls to `hazard_cue`; all remain hypotheses, not confirmed events. Other sounds remain `acoustic_event` observations.
- `MossTranscribeDiarizeClient.analyze` returns transcript segments and optional acoustic events from one consent-gated, bounded multipart request. The existing `transcribe` API remains backward-compatible and transcript-only. Custom prompt length is bounded to 4,000 characters; remote inference still requires HTTPS and explicit per-call consent.
- Focused local verification on the connected Windows development machine: **29 passed** across `test_cognitive_fusion.py` and `test_audio_provider_adapters.py`. This validates parser, adapter, mock HTTP transport, calibrated evidence promotion and fusion. It does not validate MOSS model weights, live acoustic event output, calibration quality or a live inference service.
- The private Kaggle MOSS benchmark `philliplivesley/athena-moss-audio-benchmark` was checked on 27 December 2026 and returned `KernelWorkerStatus.QUEUED`. No inference has run and no GPU result is claimed.

**Remaining:** obtain actual MOSS output, verify whether its custom acoustic-event prompt returns structured event annotations, evaluate false positives/missed events and calibration on consented/public benchmark audio, then register the provider as available only if it passes the gates. Emotion inference remains a separate capability and must not be inferred from transcript text or uncalibrated acoustic labels.


## Vocal affect and sound-event tag adapter — 27 December 2026

Added `empire_os/sensevoice_provider_adapters.py` as a second, independent audio specialist adapter. It normalises SenseVoiceSmall raw categorical tags into typed, provenance-bearing observations and reuses the existing cognitive fusion kernel.

- Supports the released checkpoint's emotion labels (`happy`, `sad`, `angry`, `neutral`, `fearful`, `disgusted`, `surprised`), event tags (`bgm`, `speech`, `applause`, `laughter`, `cry`, `sneeze`, `breath`, `cough`) and language tags (`zh`, `en`, `yue`, `ja`, `ko`).
- Parses timestamped `sentence_info` rows in milliseconds and retains the original audio reference and capture time. The model does not supply speaker identity/diarisation; MOSS remains the selected anonymous speaker-turn specialist.
- Emits `vocal_affect_cue`, `acoustic_event` and `spoken_language` observations only when an explicit per-tag calibrated-confidence mapping and calibration reference are provided. No raw tag is converted into a probability. `cry` is not automatically classified as a hazard.
- Affective observations explicitly prohibit treating the label as an internal fact, clinical diagnosis, intent, credibility or consent signal. The model's event tags remain hypotheses, not confirmed incidents.
- Focused local verification: **35 passed** across cognitive fusion, MOSS audio adapter and SenseVoice adapter tests. This is parser/contract evidence only; no SenseVoice weights were downloaded and no model inference was run.
- Adoption gate: SenseVoice repository code is MIT, but SenseVoiceSmall weights are governed by the separate FunASR Model Open Source License Agreement v1.1. The upstream project states commercial use is permitted subject to attribution and model-name retention; legal review of the weight terms is still required before model download or commercial activation.

This adapter is ready for benchmark integration but the provider remains **NOT AVAILABLE** until the license gate, model runtime, language coverage, affect calibration and event benchmark pass. SenseVoiceSmall's released language support is Mandarin, Cantonese, English, Japanese and Korean; do not infer broader language coverage from the wider research scope.


## Recursive self-improvement (RSI) — first executable increment

**Implementation:** `empire_os/rsi_engine.py`; API: `POST /v1/agi-control/rsi/cycle/preview`; tests: `tests/test_rsi_engine.py`.

- Reuses the existing AGI learning-candidate gate rather than creating a second learning policy.
- Compares candidate and baseline metrics with explicit directionality; holds regressions and candidates with no measured improvement.
- Chains each evaluated candidate into the next iteration's baseline; limits one run to ten iterations and stops on the first held candidate.
- Requires evidence references for verified outcome, baseline, candidate, held-out evaluation, shadow comparison, policy review and independent evaluator.
- Explicitly blocks protected scopes: model weights, policy, permissions, identity, security controls, budget controls, runtime and infrastructure.
- The engine does not write memory, mutate code or weights, promote models, expand permissions or execute external actions.
- **Trust boundary:** the API has no trusted evidence-receipt resolver yet. Client-supplied booleans and references are not trusted receipts. API calls therefore remain held with `trusted_evidence_receipts_unverified`; only an internal verifier supplied by the owning evidence system can unlock a human-review proposal.
- Local Windows verification: 63 tests passed across RSI, cognitive fusion, MOSS audio, SenseVoice and world-state projection. Direct API route smoke test passed and confirmed unverified evidence remains held.
- API TestClient suite could not be exercised in this local Python environment because installed Starlette and httpx versions are incompatible (`Client.__init__() got an unexpected keyword argument 'app'`). The RSI endpoint was instead invoked directly through the registered FastAPI route; this does not replace a full HTTP integration test.

**Next integration:** connect the internal verifier to the existing verified-outcome/evaluation evidence owners (OLATH DB / EmpireDB and the independent evaluator), then connect successful learning records to MEMOS / G-Brain without creating another memory store. ATHENA's observe → reason → predict → strategise → delegate → authorised execution → independent verification → measured learning loop remains the parent cycle. Heartbeats, schedules and event triggers should invoke bounded RSI work through the existing AgentOS / EmpireOS coordination surfaces, not a new runtime.


## Capability gap map — 28 December 2026

Source-backed baseline on this branch. Status distinguishes code and focused test evidence from live operation; it is not a runtime health attestation.

| ATHENA capability | Owner / evidence | Status in this increment | Real remaining gap / next step |
|---|---|---|---|
| Universal task intake | `agi_control_plane.build_frontier_task_packet` | IMPLEMENTED; focused tests pass | No live dispatch; intake is a contract only. |
| Multimodal evidence fusion | `cognitive_fusion.py` + control-plane bridge | IMPLEMENTED; focused tests pass | Consumes provider observations; no calibrated live providers or model inference verified. |
| Temporal world state | `cognitive_world_state.py` | IMPLEMENTED; focused tests pass | Read-only hypothesis projection; no predictive simulation, counterfactual or JEPA connection. |
| Deliberative planning | `cognitive_planner.build_deliberative_plan`, optional step `verification_target`, `POST /v1/agi-control/plan/preview` | IMPLEMENTED; planner/API tests pass locally | Candidate options and economics are caller-supplied; no model-generated options. |
| Headless cognitive cycle preview | `cognitive_planner.run_cognitive_cycle_preview`, `POST /v1/agi-control/cognitive-cycle/preview` | IMPLEMENTED; integration tested in-process with decision stage trace | No execution stage, persistence or live owner adapters; stage trace is a preview only. |
| Metacognitive review | `review_cognitive_result`, task-verification evidence routes, `cognitive_decision.review_deliberative_plan` | IMPLEMENTED; composed with planner output; focused tests pass | Reviewer never verifies claims; clean plans remain `REVIEW_REQUIRED` because plan/evidence authenticity and assumptions stay explicit unknowns. |
| Cognitive decision lifecycle | `cognitive_decision.evaluate_plan_decision`, `collect_owner_verification_evidence`, `POST /v1/agi-control/decision/preview` | IMPLEMENTED; focused tests pass locally | Accepts existing verification-owner schemas bound to plan targets. `verification_evidence_source=owners` collects completion-task evidence server-side from the canonical monitor snapshot through `review_task_verification_evidence`, behind the existing task-evidence authorizer. Evidence is still not an authenticated receipt; repository-candidate collection, WARDEN/Governor authority and the approval gate remain unconnected. |
| Integrated cognitive lifecycle | `cognitive_engine.run_cognitive_engine`, `POST /v1/agi-control/cognitive-run/preview`; optional `run_store` + `tenant_id` checkpoint integration | IMPLEMENTED and locally tested; default preview remains non-persistent | Composes task intake, perception fusion, world projection, planner, memory retrieval, owner specialist resolution, dependency-wave allocation, decision, owner evidence collection and approval gate into one explicit-state run with continuation lineage and attention items. Optional `FileCognitiveRunStore` durably checkpoints runs with optimistic concurrency, idempotent replay, tenant isolation and explicit interruption/reconciliation states. No authenticated worker dispatch, WARDEN/Governor grant, external run-persistence owner, canonical external memory owner, live inference or execution authority is connected. |
| Durable cognitive-run checkpoints | `cognitive_run_store.FileCognitiveRunStore` (`runtime/athena/cognitive_runs`), engine `run_store`/`tenant_id` integration | IMPLEMENTED local runtime checkpoint adapter; tests pass locally | Immutable digest-chained version files, expected-version concurrency, idempotent replay, tenant hash namespace + stored tenant validation, stage/lifecycle history, `RECOVERY_REQUIRED`/reconciliation and `RETIRED` lifecycle. Local runtime file adapter only, not an external durable owner or distributed database; unauthenticated caller tenant context remains a boundary. |
| Governed verified experience | `experience_memory.record_experience_candidate`, `record_run_experience`, `load_verified_experiences`, `acceptance_binding_digest`; `memory_retrieval` owner `athena_verified_experience`; planner outcome-conditioned retrieval | IMPLEMENTED local ledger adapter + memory-owner read path; tests pass locally | Owner-collected independent evidence recorded by `evaluate_plan_decision` advances a durable-checkpoint-bound record only to `VERIFIED_PENDING_ACCEPTANCE` (`trusted_for_retrieval=false`) until a configured acceptance verifier validates a tenant/binding-bound authoritative receipt; production default has no acceptance owner and fails closed to pending. Caller-supplied/unverified evidence, synthetic candidates and fabricated decision mappings are rejected; contradictions place the scope on hold, supersession is explicit and rejected records cannot be revived. Tests inject a deterministic `test_fixture` acceptance verifier to prove the promotion contract. Local runtime ledger adapter, not MEMOS/G-Brain/EmpireDB/OLATH; no authenticated receipts or live acceptance owner. |
| Attention and feedback loop | `build_cognitive_attention_plan`, `compose_cognitive_feedback_loop` | IMPLEMENTED; focused tests pass | Advisory queue only; no scheduling or AgentOS lifecycle wiring. |
| Memory retrieval | `agi_memory.build_memory_query`, `review_memory_item`; `memory_retrieval.retrieve_memory` over Economic Memory snapshot, completion task-attempt memory and the tenant-scoped `athena_verified_experience` ledger adapter; `POST /v1/agi-control/memory/retrieve/preview`; planner `memory_source=owners` | IMPLEMENTED read-only owner adapter; focused tests pass locally | Retrieves only accepted, contradiction-free owner-verified experience plus existing owner records with per-item review, provenance digest and tenant scoping; conflicts are exposed rather than auto-resolved. Live MEMOS / G-Brain / EmpireDB / OLATH DB retrieval owners and authenticated evidence receipts remain unconnected. |
| Specialist resolution | `specialist_resolution.resolve_specialist_disciplines` over SkillForge trust registry and `agent_execution_plane.default_worker_registry`; planner `specialist_source=owners`; `POST /v1/agi-control/specialists/resolve/preview` | IMPLEMENTED owner adapter; focused tests pass locally | Resolves exact SkillForge digest-pinned advisory skills and execution-plane declared workers with `owner_record_verified=true`, but `agent_identity_authenticated=false` and `specialist_availability_authenticated=false`; metacognitive review still holds. Authenticated AgentOS runtime worker identity and WARDEN/Governor grants remain unbound. |
| Capability/authority review | `agi_capabilities.review_capability_request` | IMPLEMENTED as advisory policy contract | Caller-supplied grants are unauthenticated; separate WARDEN/Governor generation decision owner is not connected. |
| Model generation gate | `agi_generation.py`, `authentik_oidc.py`, LLM gateway | PARTIAL; HTTP 503 fail-closed mount | Needs canonical ATHENA principal verification over the live route plus WARDEN/Governor decision, tenant USD reservation, rate limit and durable audit owners. |
| Audio perception | `audio_provider_adapters.py`, `sensevoice_provider_adapters.py` | IMPLEMENTED adapters; mock/parser tests pass | Real MOSS/SenseVoice inference, calibration, licence review and benchmark compute remain gated. |
| Vision/video/screen perception | No provider adapter located in this tree | NOT LOCATED | Retrieve approved vision/screen owner; do not fabricate an inference adapter. |
| Hands / governed action | JEVOS/Open Commander not located in this tree | NOT LOCATED | Retrieve actual canonical action owners; no substitute executor. |
| Executive intelligence (ASTRA) | `astra_executive.py`, dispatch modules | BOUNDED OWNER; existing tests | Planner is not yet fed by ASTRA goals/world state; integration must preserve ASTRA scope under ATHENA. |
| RSI | `rsi_engine.py`, `rsi_evidence_receipts.py`, runtime | IMPLEMENTED bounded engine; focused tests pass | Trusted receipt authority unconfigured; no autonomous candidate generation or promotion. Subordinate to ATHENA completion. |
| OpenUI workbench | `apps/search-command-centre/athena` | IMPLEMENTED route; prior local build evidence | Not yet wired to plan/cycle endpoints; no live backend deployment verified. |
| Independent evaluation | Focused local tests and ATHENA CI workflow | PARTIAL | No independent benchmark suite, calibration evaluation or live end-to-end acceptance. |

### Recommended execution order from the gap map

1. PARTIAL (see Integrated cognitive lifecycle, Durable cognitive-run checkpoints and Governed verified experience below): planner output is orchestrated with existing fusion, world state, memory retrieval, owner specialist resolution, metacognitive review and verification-owner collection in one run; local runtime checkpoints now provide durable resume/recovery/idempotency, and owner-verified outcomes can be recorded for tenant-scoped retrieval through the memory owner. Still required: authenticated worker identity, WARDEN/Governor grant, repository-candidate execution runs, authenticated evidence receipts, external persistence owner and canonical MEMOS/G-Brain/EmpireDB/OLATH experience adapters.
2. PARTIAL (see Owner-backed specialist resolution below): specialist resolution now reads existing SkillForge trust records and execution-plane worker records instead of pure caller claims, but runtime agent identity stays unauthenticated. Still required: connect authenticated AgentOS worker identity and WARDEN/Governor capability grants.
3. PARTIAL (see Read-only memory retrieval below): local Economic Memory, completion task-attempt memory and accepted owner-verified experience are now queried read-only through `review_memory_item`. Still required: connect live MEMOS/G-Brain/EmpireDB/OLATH DB owners and authenticated outcome receipts.
4. Connect ASTRA goals and world state into the frontier planning path.
5. Expose plan/cycle state through the existing `/athena` OpenUI route after authenticated access is available.
6. Close multimodal model inference gates when approved compute and calibration data exist.


## Deliberative planner and headless cognitive cycle — 28 December 2026

**Implementation:** `empire_os/cognitive_planner.py`; API: `POST /v1/agi-control/plan/preview`, `POST /v1/agi-control/cognitive-cycle/preview`; tests: `tests/test_cognitive_planner.py`; CI workflow includes the new test file.

- Reuses `empire_frontier_task.v1`, `fuse_multimodal_perception_evidence`, `build_cognitive_world_state`, `review_capability_request` and `build_memory_query`; no second runtime, registry, memory store or scheduler.
- Validates candidate plan options against grounded evidence scope, acyclic step dependencies (deterministic topological order), assumptions, stop conditions, acceptance criteria, requested artifacts, specialist resolution, world-state hypotheses and capability/authority constraints.
- Ranks only eligible options with a transparent deterministic policy: reversible first, then known risk before unknown risk, then gross value, cost and option ID. `selection_policy` and `missing_value_policy` are returned with the plan.
- World conditions are checked against existing world-state `SUPPORTED_HYPOTHESIS` beliefs. Supported, insufficient, unsupported and disputed conditions stay distinct; supported is never recorded as verified truth.
- Specialist availability and capability grants are caller-supplied and marked unauthenticated; unresolved specialists, ungrounded evidence and insufficient authority hold the option.
- Plan and cycle outputs always keep `execution_authority=none`, `execution_ready=false`, `execution_performed=false`, `tasks_scheduled=false`, `persistence_performed=false`, `external_actions_performed=false` and `private_chain_of_thought_persisted=false`.
- **Local verification:** 14 new focused tests passed, including two API route tests. The focused nine-file ATHENA regression passed 142 tests using a temporary local-only httpx shim for the pre-existing Starlette 0.27 / httpx 0.28 `TestClient` incompatibility (the shim is not committed). Without the shim, 30 existing API tests fail in this local environment for that same pre-existing reason. Hosted CI has not run this commit yet.
- **Not verified:** live owner adapters, authenticated specialist/capability records, independent verification of selected plans, production API deployment, and model inference.


## Cognitive decision lifecycle — 28 December 2026

**Implementation:** `empire_os/cognitive_decision.py`; planner extension: optional validated step `verification_target`; API: `POST /v1/agi-control/decision/preview`; cycle output includes `decision`; tests: `tests/test_cognitive_decision.py`; CI workflow includes the new test file.

- Reuses the existing metacognitive owner `agi_control_plane.review_cognitive_result` and validates evidence packets only from existing verification-owner contracts: `empire.candidate-verification.v1`, `empire.execution-plane-candidate-gate.v1` and `athena.task-verification-evidence.v1`. No second verifier, runtime, registry, memory store or scheduler is created.
- `review_deliberative_plan` checks evidence grounding, uncertainty/contradictions, missing information, assumptions, alternatives, dependencies, cost/value/risk feasibility, safety stop conditions, specialist authenticity, capability/authority bounds and measurable acceptance criteria. Missing hard criteria give `HOLD`; explicit unknowns give `REVIEW_REQUIRED`. A structurally valid plan is never verified or approved.
- `evaluate_plan_decision` binds verification evidence to `repository_candidate` (proposal branch, validated allowed paths and required tests, AI-behaviour-change flag) or `completion_task` (`task_<24hex>`) targets declared on selected plan steps. For repository targets it requests the existing `plan_candidate_verification` owner's plan when importable and never queues jobs; for completion tasks it names the existing `review_task_verification_evidence` handoff.
- Decision states: `RETURN_FOR_CORRECTION`, `AWAITING_INDEPENDENT_VERIFICATION`, `INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL`. Even the final state keeps `approval_gate.state=REQUIRED_NOT_GRANTED`, `execution_ready=false`, `execution_authority=none`, `claims_verified=false`, `verification_evidence_authenticity_verified=false` and `production_promotion_allowed=false`. Outcome learning is `NOT_PERFORMED`.
- Unbound, duplicate, over-authorised, production-mutating, contract-violating or tampered plan/evidence inputs fail closed with `ValueError` (HTTP 422). Stale/failed task verification evidence and failed/insufficient candidate verification produce `RETURN_FOR_CORRECTION`; pending promptfoo produces `AWAITING_INDEPENDENT_VERIFICATION`.
- **Local verification:** 15 new tests passed; 29 passed with the existing planner tests; 114 passed across the six-file focused regression (control plane, control API, planner, decision, fusion, world state) using the temporary local-only httpx shim (not committed) for the pre-existing Starlette 0.27 / httpx 0.28 mismatch. Hosted CI has not run this commit at the time of writing.
- **Not verified:** live execution/collection of verification-owner artefacts, authenticated evidence receipts, authenticated specialist/capability grants, WARDEN/Governor approval connection, live memory retrieval, model-generated options and outcome learning.


## Owner-backed specialist resolution — 28 December 2026

**Implementation:** `empire_os/specialist_resolution.py`; planner/cycle `specialist_source` support; API `POST /v1/agi-control/specialists/resolve/preview`; tests `tests/test_specialist_resolution.py`; CI workflow includes the new test file.

- Composes two existing owners without adding a registry: Empire SkillForge (`config/skill_trust_registry.json`, `skills_library/skills`, `skill_review.review_local_skill`, `skill_trust.load_pinned_skill`) and the Agent & Tool Execution Plane (`default_worker_registry`).
- Exact identifiers only: `skillforge:<skill-name>`, an exact approved skill name, `worker:<worker-key>` or an exact execution-plane worker key. Unknown values and unsupported prefixes fail closed with `NOT_RESOLVED`; no fuzzy mapping, download, skill script or external action occurs.
- SkillForge resolution requires an `approved` record with `trust_scope=advisory_instruction_only`, `external_execution_authority=none`, a non-blocked static review, vetted external-skill status where applicable and a matching SHA-256 file digest. The result exposes only digest/record metadata, never the skill body.
- Every resolved record sets `owner_record_verified=true` but keeps `agent_identity_authenticated=false`, `available_as_runtime_agent=false` and `execution_authority=none`. Execution-plane records are declared policy workers, not live or authenticated agents; SkillForge records are advisory instructions, not operational agents.
- Planner `specialist_source=owners` resolves requested and step disciplines server-side, rejects non-empty `available_specialists` (`ambiguous_specialist_sources`), and re-validates the resolver contract. Owner-declared records satisfy specialist resolution (not authentication): the metacognitive review keeps specialist plans at `HOLD` for `specialist_availability_authenticated` and records `specialist_resolution_owner_records_verified_but_agent_identity_unauthenticated`. Caller-supplied mode is unchanged.
- **Local verification:** 8 new tests passed in `test_specialist_resolution.py`; 25 passed with planner (14) and capability (3) tests; 15 decision tests passed separately. A transient `MemoryError` occurred once when collecting the decision test file in a combined local run; it passed when run alone. Hosted Linux CI is required to verify the repository's pinned SkillForge LF digests, because this Windows checkout converts those files to CRLF and the local resolver correctly fails closed on the digest mismatch.
- **Not verified:** authenticated AgentOS worker identity and signing, WARDEN/Governor capability grants, live worker availability, live memory retrieval, verification-owner execution and approval-gate connection.


## Read-only memory retrieval over existing owners — 28 December 2026

**Implementation:** `empire_os/memory_retrieval.py`; planner/cycle `memory_source` support; API `POST /v1/agi-control/memory/retrieve/preview`; tests `tests/test_memory_retrieval.py`; CI workflow includes the new test file.

- Composes existing local memory owners without adding a store: Economic Memory (`runtime/economic_memory/latest.json`, `empire.economic_memory.v1`) and completion task-attempt memory (`completion_task_memory.load_attempt_memory`).
- Every returned item is re-validated through `agi_memory.review_memory_item`; unverified or synthetic outcome-conditioned memory is excluded and query submission cannot enable it. Rejections are counted with blockers.
- Source provenance includes the snapshot SHA-256 digest for Economic Memory. Reads are bounded, symlink-rejected and schema-checked; corrupt completion memory holds that owner and excludes it.
- Query matching is deterministic and exact over owner-derived entity/topic sets; optional `tenant_id` scoping excludes unbound and other-tenant items.
- Planner/cycle `memory_source=owners` attaches the read-only retrieval result; the default `query_only` mode is unchanged. Every output keeps `execution_authority=none`, `memory_write_performed=false`, `persistence_performed=false` and `evidence_authenticity_verified=false`.
- **Not verified:** live MEMOS, G-Brain, EmpireDB or OLATH DB retrieval; semantic retrieval, contradiction detection and cross-session consolidation; runtime production deployment.


## Owner-collected verification evidence in the decision lifecycle — 28 December 2026

**Implementation:** `cognitive_decision.collect_owner_verification_evidence`; `evaluate_plan_decision` `verification_evidence_source=owners`; `POST /v1/agi-control/decision/preview`; tests `tests/test_owner_verification_evidence.py`; CI workflow includes the new test file.

- Completion-task evidence is collected server-side from the existing completion monitor snapshot through `agi_control_plane.review_task_verification_evidence`; the collection is bound to the plan digest and marked with its source owner and fail-closed reason codes.
- Caller-supplied packets and owner collection cannot be mixed (`ambiguous_verification_evidence_sources`). Tampered collections and collections from another plan fail closed.
- The API owner path reuses the existing task-evidence authorizer (503 unconfigured, 403 denied) and configured monitor provider (503 unavailable). The hub default stays fail-closed.
- Collected evidence keeps `owner_record_authenticated=false`, `verification_evidence_authenticity_verified=false`, `execution_ready=false` and `approval_gate.state=REQUIRED_NOT_GRANTED`.
- **Not verified:** cryptographically authenticated receipts, repository-candidate execution runs, WARDEN/Governor authority ownership and production operation.


## Integrated cognitive engine — 28 December 2026

**Implementation:** `cognitive_engine.run_cognitive_engine`; planner/cycle `memory_tenant_id`; `POST /v1/agi-control/cognitive-run/preview`; tests `tests/test_cognitive_engine.py`; CI workflow includes the new test file.

- One explicit-state run links intake, fusion, world-state projection, planning, memory retrieval, specialist resolution, dependency-wave allocation, metacognitive review, verification evidence, decision and approval gate.
- Continuation is caller-visible state with validated revision, lineage and history; no hidden persistence or memory writes.
- Owner specialist records feed allocation previews without authentication or dispatch; unauthenticated specialist availability keeps decisions in correction.
- Attention items rank missing inputs, unresolved world conflicts, held plans, unauthenticated specialists, unavailable memory owners, failed verification and the ungranted approval gate.
- **Not verified:** durable run storage, authenticated worker identity, WARDEN/Governor grant, external memory owners, execution dispatch, model inference and verified experience recording.


## Model-inference and cognitive-deliberation foundation — 28 December 2026

**Implementation:** `model_inference.ModelInferenceService` and `GatewayModelInferenceBackend`; `intelligence_context.build_intelligence_context`; `cognitive_deliberation.generate_strategies` / `evaluate_options` / `critique_and_revise`; `model_registry`/`model_router`/`llm_gateway` context-window and traced-provenance extensions; `cognitive_engine.run_cognitive_engine(inference_service=...)`; tests `tests/test_model_inference.py`, `tests/test_cognitive_deliberation.py`, `tests/test_cognitive_engine_inference.py`; CI workflow includes the new test files.
- **Owner reuse:** model selection, provider adapters, retries, fallback, receipts and provider circuit state stay with `ModelRegistry`, `ModelRouter`, `LLMGateway` and `model_health`. No duplicate inference runtime, provider registry or memory store was created.
- **Structured and reliable inference:** JSON-schema validation with one bounded repair retry, context-budget preflight, bounded concurrency, failure classification, explicit `UNAVAILABLE`/`INVALID_OUTPUT` envelopes, provenance, trace ids, metrics and health. Streaming/cancellation are reported unsupported.
- **Cognitive lifecycle:** the engine builds a trust-labelled context, generates unverified hypotheses and competing options, runs an advisory comparative evaluation and adversarial critique, and allows one planner-validated revision round. The deterministic planner, verification lifecycle and approval gate keep final control; model failures degrade explicitly without corrupting the run.
- **Security and authority:** every output keeps `execution_authority=none`, `execution_ready=false`, no dispatch, no memory write and no approval. Deterministic test backends are marked `source=test_fixture`; API preview does not invoke live inference. World hypotheses and memory items are never treated as verified facts.
- **Not verified:** live-provider inference, production routing/fallback with real provider credentials, token-exact context accounting, streaming/cancellation, durable inference telemetry, calibrated model quality, canonical external memory owners, authenticated worker identity, WARDEN/Governor grants and production operation.


## Inference reliability loop and reasoning-quality evaluation — 28 December 2026

**Implementation:** `model_health.py` (shared failure taxonomy, enriched receipt health, `routing_comparison`); `llm_gateway.py` (receipt `failure_class`/`trace_id`, bounded circuit cooldown and half-open recovery, `circuit_state`, `reset_provider_circuit`, request deadline pass-through); `model_inference.py` (validated `timeout_seconds`, deadline provenance, failure-class metrics/health); `cognitive_deliberation.py` (per-stage deadlines); `reasoning_quality.py` and `cognitive_engine.py` (advisory quality record and attention); tests `tests/test_inference_reliability.py`, `tests/test_reasoning_quality.py` and extended `tests/test_cognitive_engine_inference.py`; CI workflow includes the new test files.
- **Owner reuse:** receipt persistence and health analytics stay with the existing `LLMGateway` and `model_health` owners; no second inference runtime, registry, telemetry store or verifier was added. Gateway retries, fallback, routing and receipts remain one path.
- **Reliability lifecycle:** provider failures use one canonical taxonomy; persistent receipts carry failure class and shared trace id; circuit state moves open → half-open single probe → closed on success or re-opened with fresh cooldown on failure; aborted probes release their in-flight claim and only one concurrent probe is admitted; state is inspectable and resettable. `routing_comparison` ranks receipt reliability only with a minimum sample threshold, isolates task-filtered failure classes, and explicitly avoids quality claims.
- **Deadlines:** gateway requests enforce one monotonic end-to-end deadline capped by `EMPIRE_LLM_TIMEOUT`; each attempt gets remaining time, and retries/fallback stop at expiry (`deadline_exceeded=true`). Structured inference results expose requested vs `effective_timeout_seconds`, and provenance carries `requested_timeout_seconds`, `effective_timeout_seconds`, `deadline_exceeded` and `circuit_recovered`. Cooperative cancellation and streaming remain unsupported and reported as such.
- **Reasoning quality:** deterministic six-dimension rubric using real owner review/verification states and plan bindings; rejects contradictory authority flags in provenance/integrity. Advisory only: never changes plan/decision/verification/approval, never scores uncalibrated model confidence as truth, and marks semantic correctness unproven.
- **Local verification:** 16 new tests passed; 134 focused tests passed across the cognitive, inference, API, router and gateway regression using the temporary local-only httpx shim (not committed) for the pre-existing Starlette/httpx mismatch. No live-provider inference was possible: provider credentials and local model endpoints remain unavailable.
- **Not verified:** live provider recovery, shared/distributed circuit state, cooperative cancellation, streaming, semantic correctness/calibration measurement, durable cognitive-run storage, authenticated workers, WARDEN/Governor authority and production operation.


## Persistent cognitive-run lifecycle and governed verified experience — 28 December 2026

**Implementation:** `empire_os/cognitive_run_store.py` (`FileCognitiveRunStore`, `write_immutable_json`); `empire_os/experience_memory.py` (`record_experience_candidate`, `record_run_experience`, `load_verified_experiences`, `review_experience_candidate`); `empire_os/cognitive_engine.py` optional `run_store`/`tenant_id` checkpoint integration; `empire_os/cognitive_planner.py` outcome-conditioned retrieval for `memory_source=owners` with deterministic `memory_retrieved_at`; `empire_os/memory_retrieval.py` `athena_verified_experience` owner and conflict exposure; tests `tests/test_athena_persistent_lifecycle.py`; CI workflow includes the new test file.

- **Durable run lifecycle:** `FileCognitiveRunStore` publishes immutable, SHA-256 digest-chained checkpoint files under tenant-hash-scoped `runtime/athena/cognitive_runs` with exclusive atomic publication: a same-directory temp file is written, `fsync`ed, read back and SHA-256 verified, then published without replacing an existing target using the platform-exclusive primitive (Windows same-directory `os.rename` refusing existing targets, verified on the Z: SMB share; POSIX hard link; unsupported primitives fail closed with `atomic_publication_not_supported`, no direct-write fallback). Each checkpoint carries run identity, task, tenant, lifecycle state, engine revision/status, lineage, stage history, lifecycle audit history and engine record; engine records are validated fail-closed for schema, authority flags and bounded size. This is a local runtime checkpoint adapter, not a database, event platform or external persistence owner.
- **Concurrency, idempotency and recovery:** `append_checkpoint` requires an expected checkpoint version. Identical submissions return the existing checkpoint as an idempotent replay without adding versions or duplicating stage history; stale or gap versions and conflicting lineage fail with `CognitiveRunConflict`. Concurrent racing writers are resolved atomically by exclusive version-file publication so a stale writer cannot overwrite the winner. `mark_interrupted` moves the run to `RECOVERY_REQUIRED` with `stage_completion_known=false`; normal continuation is refused with `CognitiveRunRecoveryRequired` until `reconcile_interrupted` records explicit resolution evidence (`CONFIRMED_COMPLETED` or `CONFIRMED_NOT_COMPLETED`). Retired runs reject continuation; corrupt digests or foreign-tenant records fail closed. Checkpoint retention is bounded.
- **Engine integration:** `run_cognitive_engine(..., run_store=..., tenant_id=...)` persists each run/continuation after building the record and returns a `durable_checkpoint` reference (`cognitive_run_id`, version, digest, lifecycle, replay flags). When supplied, the returned record sets `persistence_performed=true` and `capability_boundaries.durable_run_store_connected=true` while preserving `execution_authority=none`, `execution_ready=false`, no dispatch, no approval and no memory writes. Default engine behavior without a store is unchanged (no persistence). The existing preview API route remains read-only; it does not accept a store or expose an unauthenticated durable write endpoint.
- **Governed experience lifecycle:** `record_experience_candidate` deterministically evaluates every candidate and records `PROPOSED_HYPOTHESIS` → optional uncalibrated `MODEL_ASSESSED` → `OWNER_REVIEWED_EVIDENCE` → `INDEPENDENTLY_VERIFIED` → (`VERIFIED_PENDING_ACCEPTANCE` or `ACCEPTED` / `REJECTED` / `CONTRADICTED` / `INCOMPLETE`). Owner verification accepts only an `evaluate_plan_decision` decision with `verification_evidence_source=owners`, `decision_state=INDEPENDENT_EVIDENCE_RECORDED_PENDING_APPROVAL`, owner-collected evidence bound to the plan digest and all authority flags false. Caller-supplied/missing evidence, synthetic candidates, decision authority contradictions and unsupported authenticity claims are rejected. `ACCEPTED` additionally requires a verified durable-run checkpoint binding plus a configured acceptance verifier that validates a tenant/binding-bound `athena.authoritative_acceptance_receipt.v1`; with no configured acceptance owner the record stays `VERIFIED_PENDING_ACCEPTANCE` (`trusted_for_retrieval=false`, `authoritative_acceptance_owner_not_configured`). A hand-written decision mapping cannot promote: `record_experience_candidate` without the verified run binding is rejected (`verified_run_checkpoint_binding_required`). Tests inject a deterministic `test_fixture` acceptance verifier; production default has no verifier and fails closed. Acceptance remains learning-only (`execution_approval_granted=false`, `execution_authority=none`, `owner_record_authenticated=false`, `verification_evidence_authenticity_verified=false`); model confidence is uncalibrated metadata and never truth.
- **Run provenance binding:** `record_run_experience` requires a durable checkpoint from `run_store` scoped to the supplied tenant, loads that checkpoint version, validates its digest and compares stored core run/plan/decision/owner-evidence fields with the supplied engine record. Missing, stale, tampered or cross-tenant checkpoint provenance raises `experience_checkpoint_provenance_invalid`/`durable_checkpoint_provenance_required`; tenant A's run cannot be recorded into tenant B's ledger. Accepted/pending experience retains the verified checkpoint version and digest in provenance.
- **Contradiction, supersession and rejected protection:** immutable records are stored per tenant under `runtime/athena/verified_experience`. Conflicting owner-verified outcomes in the same task/plan scope are placed on `CONTRADICTION_HOLD` and excluded from trusted retrieval; both records and a conflict row are exposed through `load_verified_experiences` and `memory_retrieval` rather than selecting a convenient outcome. Exact resubmission of an already accepted or contradicted candidate replays the existing record idempotently without writing a new conflict record. Explicit supersession by a later accepted record marks the prior superseded (audit retained, excluded); rejected, incomplete or contradicted records cannot be superseded or revived.
- **Memory continuity:** `memory_retrieval` adds the read-only `athena_verified_experience` owner; it returns only accepted, conflict-free, tenant-matched records, re-validated through `agi_memory.review_memory_item`, with provenance, acceptance and quality metadata. Without tenant scope the experience owner is withheld; tenant-hash directories plus stored-tenant validation isolate tenants; a foreign tenant record poisons the ledger with `INVALID_HOLD`. Experience entity refs inherit verified source-world entity refs so entity-scoped prior experience can match later runs. The planner includes `outcome_conditioned` in owner-backed planning queries (unverified outcome filters still disabled). Retrieval remains `evidence_authenticity_verified=false` and grants no execution authority.
- **Additional audit hardening:** pending-approval runs persist as lifecycle `PENDING_APPROVAL`, not `COMPLETED`; checkpoint publication never falls back to a non-atomic direct write; same `request_idempotency_key` replay tolerates wall-clock-only differences in records when `evaluated_at` is omitted, with substantive differences still rejected; `mark_interrupted` validates the named stage exists and is not already completed; cross-process checkpoints are proven by a subprocess reader in the lifecycle test.
- **Local verification:** 12 mandatory lifecycle scenarios in `tests/test_athena_persistent_lifecycle.py` cover cross-process restart recovery, idempotent continuation (including omitted `evaluated_at` with idempotency key), concurrent/stale conflict, interrupted-stage reconciliation, unverified-evidence rejection, owner outcome promotion through the checkpoint and acceptance-verifier contract (plus pending default, forged decision rejection and rejected-experience protection), contradictory evidence hold, replay idempotency and explicit supersession, cross-tenant run/evidence/experience isolation including cross-tenant write provenance rejection, accepted-experience retrieval in a separate run with an entity query, explicit inference degradation, protected-action fail-closed governance and regression/tamper checks. Tests use a deterministic `test_fixture` acceptance verifier only to exercise the adapter contract; no production acceptance owner is claimed. Together with the existing focused cognitive, memory, inference, API, router and gateway suites, focused tests passed locally using the temporary Starlette/httpx shim (shim not committed).
- **Not verified / blockers:** no live provider credentials/endpoints; no authenticated evidence receipts; no external acceptance owner or signed acceptance receipt authority configured; no automatic mid-stage crash detection/heartbeat (interruption is recorded explicitly by a service/watchdog transition and reconciled with explicit evidence; no stage skip after `CONFIRMED_COMPLETED`); no external memory/outcome owners (MEMOS, G-Brain, EmpireDB runtime, OLATH); the file checkpoint and experience ledger are explicit local development adapters, while the canonical EmpireDB adapter and HELD migration 080 below are not configured or applied; no distributed coordination; preview API remains read-only; no WARDEN/Governor authority, authenticated worker identity, execution dispatch, deployment or production operation.

### Mandate 06 canonical persistence, stage leases and bound acceptance — 28 December 2026

- **Canonical EmpireDB contract (C1):** `migrations/empiredb/080_athena_cognitive_run_persistence_held.sql` (PREPARED ONLY, HELD) defines append-only tenant-scoped run checkpoints, run summaries and stage-lease events with append-only triggers, RLS and bounded RPCs granted only to the dedicated `empire_athena_runtime` role (no `empiredb_app` grants). `EmpireDbCognitiveRunStore` (`empire_os/empire_cognitive_run_store.py`) uses `AthenaEmpireDbTransport` (`empire_os/athena_empiredb_transport.py`, `ATHENA_EMPIREDB_DSN`, fixed role, allow-listed RPCs) and fails closed with `CognitiveRunStorageUnavailable` when unconfigured; no local-file fallback. `FileCognitiveRunStore` is explicitly `local_file_development_adapter`, `production_persistence=false`. Adapter tests use an in-memory transport mirroring the RPC contract; migration is not applied and live DB connectivity is not configured. Identified owners: EmpireDB/PostgreSQL canonical runtime database owner and existing WARDEN/Governor gates; no second database or runtime is introduced.
- **Stage-intent and lease recovery (C2):** `begin_stage`, `heartbeat_stage`, `complete_stage`, `reclaim_expired_stage`, `list_stage_leases` persist immutable digest-chained lease events in both adapters (TTL 30–3600s; worker/tenant/run/stage/checkpoint binding; expired leases cannot be renewed or completed; recovery owner recorded on reclamation; reconciliation evidence `CONFIRMED_NOT_COMPLETED` required before retry; `CONFIRMED_COMPLETED` prevents reopening). `reclaim_expired_stage` records the lease event and blocks continuation until evidence-bound reconciliation. Order 09 below replaces the separate lease-event and checkpoint writes with one atomic recovery RPC in the HELD migration (serialized, explicitly non-transactional equivalent in the file adapter), and `list_stage_leases` still excludes reconciled leases from `abandoned_count`. Lease API is now invoked by the synchronous engine persistent path for every planned stage (Order 08 below); recovery is an explicit bounded callable operation with no production watchdog or scheduler.
- **Bound authoritative acceptance (C3):** acceptance receipts now bind exact tenant, task, plan, run ID, checkpoint version/digest, outcome and decision; require verifier ID, authority owner, receipt ID, acceptance ref, issue/expiry timestamps and matching verifier identity/authority plus `receipt_authenticity_verified=true`; replay of an accepted receipt against different content is rejected while exact replay is idempotent. The trusted verifier/environment/clock context resolves only through `athena_acceptance_authority.resolve_acceptance_context`; public recording functions reject caller-supplied verifier/environment/clock/checkpoint-binding arguments, `record_run_experience` requires a real store instance and re-checks checkpoint digest. `test_only`/`test_fixture` verifiers are rejected in production evaluation (`test_acceptance_verifier_not_production`); accepted test-only records are marked `test_only=true` and excluded from default retrieval/trusted count (`allow_test_acceptance=False`; labeled tests must request it explicitly). Legacy accepted records without new fields fail closed. No real signed receipt authority or external acceptance owner is connected; production default stays fail-closed `VERIFIED_PENDING_ACCEPTANCE`.
- **Local verification:** 3 new tests in `tests/test_athena_canonical_persistence.py` cover canonical adapter contract/fail-closed configuration/migration guard/error classification/adapter conflict, stage lease lifecycle with automatic run recovery transition and confirmed-completed block, and receipt binding/identity/expiry/replay/public-argument bypass/forged-store/test-only retrieval exclusion; test 9 explicitly requests the labeled test-only retrieval switch. Existing 12 lifecycle scenarios and focused regression were re-run locally. Hosted CI result is reported in the delivery record.
- **Current blockers:** migration 080 is HELD/unapplied; no live `ATHENA_EMPIREDB_DSN`, dedicated role membership/session, or database connectivity; experience ledger remains local-file; no production reclamation supervisor (recovery is explicit bounded manual invocation only); the atomic reclamation-plus-run-transition RPC is prepared in Order 09 below and validated there against an isolated PostgreSQL 18.1 scratch database (not applied to production); no authenticated acceptance owner/signing custody; no MEMOS/G-Brain/OLATH runtime owners; no authenticated AgentOS worker identity or WARDEN/Governor grant; no deployment or production operation.

### Order 08 cognitive stage lease integration and bounded recovery — 28 December 2026

- **Implementation:** `empire_os/cognitive_stage_leases.py` (`STAGE_PLAN`, `CognitiveStageLeaseSession`, `recover_expired_stage_leases`); `empire_os/cognitive_engine.py` persistent stage lease/checkpoint/finalization integration; `empire_os/cognitive_run_store.py` and `empire_os/empire_cognitive_run_store.py` provisional run, stage checkpoint, attempt/epoch and fencing support; `empire_os/athena_empiredb_transport.py` safe `stage_lease_conflict` reason; HELD migration `migrations/empiredb/080_athena_cognitive_run_persistence_held.sql` run-row locked active-stage guard; tests `tests/test_athena_stage_recovery_integration.py`; updated lifecycle/canonical tests; CI workflow includes the new test file.
- **Engine path:** each persistent invocation creates a provisional `IN_PROGRESS` checkpoint, acquires a bound lease before each of the 19 real stages, renews at the heartbeat interval, records a fenced stage checkpoint with result digest, completes the lease with checkpoint evidence, and only then appends the final checkpoint replacing the provisional record in the same revision. Replay returns the existing final record without new leases; continuations use new epochs. Non-persistent preview behavior is unchanged and read-only.
- **Recovery:** `recover_expired_stage_leases` is a bounded, explicit, callable manual operation (max 100 leases) reusing existing reclaim/reconciliation APIs. It fences stale workers, marks affected runs `RECOVERY_REQUIRED` including the lease-reclaim-to-run-transition crash window and abandoned provisional runs, is safe under duplicate/concurrent/repeated invocation, and never reconciles, replays or claims automatic supervision. Reconciled provisional runs with `CONFIRMED_NOT_COMPLETED` can restart a new lease epoch; `CONFIRMED_COMPLETED` requires a new run.
- **Verification:** 15 new integration tests plus updated 12 lifecycle and 3 canonical persistence tests pass locally; the canonical adapter contract is tested via controlled in-memory transport (not live EmpireDB). Migration 080 remains HELD/unapplied.
- **Not verified / blockers:** no live `ATHENA_EMPIREDB_DSN` or database role session; no production scheduler/watchdog; lease reclamation and run transition were separate persistence writes in Order 08; Order 09 replaces that path with one atomic recovery RPC (validated on an isolated PostgreSQL 18.1 scratch database); no external acceptance/memory/auth owners, WARDEN/Governor execution grant, deployment or production operation.

### Order 09 atomic stage-lease recovery — 29 December 2026

- **Implementation:** HELD migration `migrations/empiredb/080_athena_cognitive_run_persistence_held.sql` (`athena_recover_expired_cognitive_stage_lease` single-RPC transaction; run-row `FOR UPDATE`; no `FOR UPDATE` on append-only lease events; grants only to `empire_athena_runtime`); `empire_os/cognitive_run_store.py` (`recover_expired_stage`, `_build_stage_recovery`; `reclaim_expired_stage` wrapper; per-run file serialization); `empire_os/empire_cognitive_run_store.py` (single-RPC adapter and result validation); `empire_os/cognitive_stage_leases.py` (`recover_expired_stage_leases` uses the atomic operation); `empire_os/athena_empiredb_transport.py` (allow-listed recovery RPC and safe fenced reasons); tests `tests/test_athena_atomic_stage_recovery.py`, `tests/test_athena_postgresql_atomic_stage_recovery.py` and `scripts/verify_athena_atomic_stage_recovery_postgres_18.py`; updated canonical transport and CI workflow (including the `postgresql-18-validation` job).
- **Atomic guarantees:** in one database transaction the RPC locks and validates the tenant-scoped run, validates lease identity, expiry, engine revision, restart epoch and fencing fields, reclaims the expired lease (`RECOVERY_REQUIRED`), writes the `RECOVERY_REQUIRED` checkpoint with `STAGE_INTERRUPTED` lifecycle and recovery evidence, and updates the run summary. Duplicate/concurrent requests are idempotent; a crash/legacy partial state is healed; a second lease on an already-recovering run appends only its lease event; a delayed duplicate after reconciliation or one superseded by a newer lease for the same stage is rejected (`stage_lease_reconciled`/`stage_lease_superseded`); stale workers, tenant mismatches, stale epochs/revisions, unexpired leases and retired runs fail closed. Result evidence separates recorded `recovery_owner` from `requested_recovery_owner`. Recovery never reconciles or replays work and remains manually invoked.
- **File adapter honesty:** the local file store serializes recovery per run within one process (cross-process safety relies on optimistic conflict checks) and validates both records before writing, but publishes two immutable files. It reports `database_transaction=false` and `storage_atomicity=serialized_file_publication_with_crash_recovery_window`; a failure between publications leaves a retryable partial state that the next call heals without duplicate lease events or checkpoints.
- **Verification:** 14 new tests in `tests/test_athena_atomic_stage_recovery.py` (including delayed duplicate recovery after reconciliation, recovery of a second-attempt lease after `CONFIRMED_NOT_COMPLETED` reconciliation, and stale-worker-vs-recovery races in both adapters) and 13 live PostgreSQL 18.1 integration tests in `tests/test_athena_postgresql_atomic_stage_recovery.py` (catalog/migration integrity, grants/append-only/tenant isolation, single-transaction evidence, concurrent idempotency, row-lock blocking, failure-injection rollback, expiry/fencing/epoch/version rejections, stale-worker fencing, retired runs, stale epoch after restart, newer-attempt recovery and superseded rejection, recovery checkpoint task/engine binding rejections, checkpoint-1 replay, concurrent first-append idempotency and task-mismatch rejection, partial-state healing, and parity with the file adapter and in-memory mirror) pass against an isolated scratch cluster. `scripts/verify_athena_atomic_stage_recovery_postgres_18.py` provisions and removes the scratch cluster; the CI workflow adds a `postgresql-18-validation` job. Migration 080 is HELD and unapplied outside the isolated test database.
- **Live SQL defect corrected:** `athena_append_cognitive_checkpoint` rejected the first checkpoint of a new run with `stale_checkpoint_version` because it treated its own newly inserted run row (`latest_checkpoint_version=1`) as pre-existing before checkpoint 1 existed. The RPC now uses `GET DIAGNOSTICS v_inserted = ROW_COUNT` to distinguish a fresh run insert from an existing run, returns an existing checkpoint 1 as replay, and fails closed only when a pre-existing run has no checkpoint 1.
- **Not verified / blockers:** no production `ATHENA_EMPIREDB_DSN` or dedicated role session (validation used an isolated loopback-only PostgreSQL 18.1 scratch database only); no production scheduler/watchdog; no external acceptance/memory/auth owners, authenticated worker identity, WARDEN/Governor execution grant, deployment or production operation.


## AgentOS candidate-evidence readback — 29 December 2026

- **Implementation:** `empire_os/agentos_evidence_adapter.py` reads the existing `DepartmentWorkQueue.read_completed_work()` owner. It creates no queue or evidence store and performs no task execution.
- **Binding checks:** exact DONE work ID and tenant; exact declared proposal branch and base branch; original allowed-path and required-test contract; candidate-gate branch/commit; all changed paths remain within the allowed scope; required pytest target and successful return code; no external send, payment, revenue recognition, production merge or deployment claims.
- **Output classification:** `UNAUTHENTICATED_CANDIDATE_READBACK`. The adapter records a reported candidate-gate pass but explicitly sets worker identity, candidate-gate authenticity, WARDEN authorization, founder release, learning acceptance and production promotion to unverified/false. Execution authority remains `none`.
- **Cognitive integration:** `collect_owner_verification_evidence` can read back a candidate only when the selected plan binds an exact `agentos_work_id` and `base_branch`, and the internal caller supplies a tenant context. `cognitive_engine.py` forwards its validated internal `tenant_id`; the readback is exposed separately as `candidate_readbacks` with `READ_BACK_UNAUTHENTICATED`, never inserted into accepted verification packets. The decision therefore remains `AWAITING_INDEPENDENT_VERIFICATION`; the readback cannot satisfy the independent-verifier gate.
- **Verification:** `tests/test_agentos_evidence_adapter.py` — 11 focused tests; `tests/test_cognitive_decision.py` — 2 readback/tenant-gate integration tests. GitHub Actions ATHENA Python regression and OpenUI production-build jobs both passed in run 157 for commit `eb1e401393d1d208423ddd487406c8836016d82e`.
- **Public activation boundary:** the public cognitive-run API does not expose a trusted tenant-identity provider. Do not substitute caller-supplied tenant IDs or the untrusted `memory_tenant_id`. The adapter remains inaccessible through that public route until the existing authentication owner supplies trusted tenant context.
- **Still blocked:** authenticated AgentOS worker binding, public trusted tenant context, cryptographic receipt authenticity, WARDEN/Governor decision and founder release. This increment does not implement JEVOS, ORVEX, a computer-use executor or a new workforce runtime.

## Protected generation accounting and authorization receipt hardening — 29 December 2026

- **Implementation:** `empire_os/agi_generation.py`; tests `tests/test_agi_generation.py`.
- **Pre-execution audit:** the authorization audit adapter must return an explicit durable receipt ID. A callback exception, false/non-mapping response or missing durable receipt releases the pre-call budget reservation and prevents gateway invocation. The audit record states that the prompt is not persisted; the receipt ID is bound into the bounded generation call and returned with the result.
- **Budget settlement:** settlement is attempted at most once per reservation. The attempt flag is set before invoking the ledger because a timeout may occur after the database commit. An ambiguous or non-durable settlement is held as uncertain; ATHENA does not retry the settlement and does not release the reservation. Successful responses expose the durable settlement receipt ID. Provider attempts continue to settle the conservative worst-case reservation.
- **Adversarial tests:** added coverage for an audit callback that returns no durable receipt, ambiguous settlement timeout with exactly one ledger call, and settlement responses without a durable receipt. Existing success and provider-failure settlement cases now require durable receipt responses.
- **Hosted verification:** GitHub Actions ATHENA CI run [#166](https://github.com/empireaipredictiverevenue-coder/empire_os/actions/runs/52525814185) completed successfully on code/test commit `316107e9913b61dcf3cfa787596e01690813c89b`; Python ATHENA regression and OpenUI production build both passed.
- **Identity and data-governance boundary remains unresolved:** the existing Authentik adapter is Founder-only and scoped to `athena:task-evidence:read`; it is not a tenant-scoped generation principal. The human-principal assertion writer is a separate held evidence-persistence path, not request authentication. The canonical CRM membership adapter inspected is NVIDIA-specific. The department budget ledger is not an atomic tenant USD generation ledger; the outbound Governor is not a universal WARDEN decision owner. No compatible ATHENA identity/membership, WARDEN decision, distributed rate-limit, tenant USD budget or durable audit sink is injected by the Hub. Generation therefore remains disabled (HTTP 503).
- **Privacy activation gate:** prompt non-persistence in the authorization audit is not a complete data-processing policy. Before enabling provider transmission, the system still needs a real data classification/purpose/consent or lawful-basis decision, provider-specific processing/retention constraints, and a revocation/retention lifecycle owned by the canonical data-governance authority. No such owner is inferred from prospect marketing consent or outbound suppression.
- **Authority:** no migration, merge, deployment, model call, provider spend or external action occurred. PR #192 remains draft and unmerged.

## ATHENA generation identity adapter — 29 December 2026

- **New bounded adapter:** `empire_os/athena_generation_identity.py`, tested by `tests/test_athena_generation_identity.py`.
- **Authentication:** verifies a short-lived RS256 Authentik access token against one explicitly configured HTTPS issuer, same-origin JWKS endpoint and dedicated exact audience. Requires the separate `athena:generation:request` scope. It rejects forwarded identity, absent/duplicate headers, malformed or noncanonical tenant selectors, multi-audience tokens, invalid subject/lifetime, and JWKS outages.
- **Tenant selection:** `X-Empire-Tenant-ID` is only a selector. It is not copied from a caller claim or trusted as authority. The adapter requires a fresh membership lookup for the exact Authentik `sub` and selected tenant, and accepts only an active `TenantMembership` with read membership. It returns minimal verified principal metadata for ATHENA; WARDEN must still authorize the generation action.
- **Reuse:** the membership callback is deliberately injected. The existing `EmpireDbCrmMembershipReader` in `empire_os/revenue_crm_signed_auth.py` is the intended canonical read owner, backed by the exact-subject/tenant-only `public.empire_crm_read_member(text,uuid)` function from migration 041. No new membership table, reader, identity store, or role was introduced.
- **Not activated:** migration 041 explicitly says PREPARED ONLY; it creates no LOGIN or grants. The dedicated `empire_crm_membership_login`, credential, active membership records, and verified mapping between Authentik `sub` and canonical membership `subject` have not been evidenced as provisioned. The Authentik generation audience/scope and signing configuration are not configured in this branch. The adapter is therefore not injected into the live Hub or generation route.
- **Trust boundary:** this adapter proves identity plus active tenant membership only. It does not grant generation permission, bypass WARDEN, establish lawful basis/consent for prompt processing, authorize provider transmission, or enable budget/rate-limit/audit callbacks. Generation remains disabled.
- **Failure semantics:** JWKS or canonical membership-reader outages raise the shared ATHENA identity-unavailable contract and map to HTTP 503; invalid tokens, tenant selectors or inactive/mismatched membership are rejected before rate limiting, budget reservation or model invocation. A focused service-level regression test covers the 503 distinction.
- **Existing gateway reuse:** ATHENA's `preflight_gateway` and `bounded_generate` callbacks now match the existing `LLMGateway.preflight_bounded` and `LLMGateway.chat_bounded` methods directly. No second gateway or provider router was added. The bounded execution method requires the durable authorization-audit receipt ID, writes it into the LLM execution receipt, returns it, and ATHENA rejects a missing or mismatched execution receipt. A failure writing the gateway receipt is surfaced as a failed generation result; the service still settles the reserved worst-case amount and rejects the result.
- **Integration verification:** an offline integration test composes the real `AgiGenerationService` with the existing `LLMGateway` methods and a fake provider client, verifying one provider call and matching authorization-audit correlation without network access.
- **Hosted verification:** GitHub Actions run [#52565798588](https://github.com/empireaipredictiverevenue-coder/empire_os/actions/runs/52565798588) passed on code/test commit `f4c9ff844c2137b531a1184d0cfab40c5378eaa9`: 584 Python tests passed; frontend lint and production build passed. The identity adapter and gateway integration tests are included in `.github/workflows/athena-ci.yml`.
- **Authority:** no migration, credential provisioning, role grant, merge, deployment or external action was performed.

## ATHENA generation control-owner recovery — 29 December 2026

A second, targeted recovery pass inspected the current branch implementations and their stated ownership. The following components are real but deliberately narrower than ATHENA's required generation controls:

| Existing component | Verified scope | Why it is not the ATHENA generation owner |
|---|---|---|
| `empire_os/department_budget_ledger.py` | Durable, file-locked, idempotent reservations for ASTRA department work, measured in model tokens and external-cost cents; policy is read from department/company configuration. | Reservation identity is work ID + attempt; policy and accounting are department/company scoped, not tenant + subject + generation request. It uses a local JSONL ledger and does not provide the required canonical EmpireDB tenant USD ledger or settlement receipt contract. Preserve it for ASTRA. |
| `empire_os/saas_freshness.py` and `saas_usage_billing.py` | Tenant-keyed freshness/quota review and evidence-only billing preview. | Inputs are already-observed usage, subscription and isolation evidence. No atomic pre-execution reservation, concurrency control, or generation settlement lifecycle exists here. |
| `empire_os/commercial_usage_metering.py` | Evidence-first commercial usage observations; machine usage explicitly blocks without a canonical completion receipt. | It is billable-observation logic, not an inference resource budget or authorisation ledger. |
| `empire_os/enterprise_controls.py` | Typed tenant-keyed evidence for access, isolation, auditability, monitoring, backup/DR, reliability and compliance. | It records pass/fail/unknown evidence; it does not evaluate a generation action or issue a signed/ durable WARDEN decision. |
| `empire_os/control_fabric.py` | Side-effect-free event/component registry and orchestration metadata. | It is explicitly orchestration glue, not authentication, policy evaluation or a policy decision point. |
| `empire_os/commercial_adaptive_event_journal.py` | Crash-resilient, privacy-minimal, change-only journal for one existing commercial operations cycle. | Its schema is intentionally fixed to commercial gate changes and forbids execution authority. It is not a general generation authorization audit sink. |
| `empire_os/outbound_governor.py` and executor | Domain-specific outbound contact, suppression, evidence and Sales Director approval controls. | It governs outbound communication. Reusing it for model generation would conflate distinct policy domains and grant no universal WARDEN semantics. |

The branch tree contains no dedicated generation rate-limiter or distributed quota owner. Process-local bounded gateway route receipts are replay/call controls, not per-tenant request-rate enforcement. The current ATHENA service correctly requires a distinct rate-limit callback and fails readiness when it is absent.

### Integration decision

- Do not adapt the ASTRA department ledger, SaaS quota preview, commercial journal, outbound Governor or control fabric into a universal ATHENA control plane.
- Keep the Authentik + exact tenant-membership adapter as identity proof only; it is not permission to invoke generation or transmit prompt data.
- Keep the existing `LLMGateway` as the sole bounded model execution owner.
- Keep generation disabled and the Hub uninjected until the canonical owners provide: (1) a tenant-scoped WARDEN generation decision and durable decision receipt; (2) distributed per-tenant rate limiting; (3) atomic tenant USD reservation plus idempotent settlement/release receipts; (4) a durable, privacy-minimal authorization audit sink; and (5) a data-processing policy decision covering purpose, classification, lawful basis/consent where applicable, provider-specific processing/retention, and revocation.
- These are integration contracts and ownership gaps, not approval to create parallel platforms or activate migrations. Any missing canonical owner must be escalated as an explicit architecture dependency rather than silently substituted.

No runtime wiring, database migration, policy grant, provider call, spend, merge or deployment was performed in this recovery increment.


## Additional candidate-owner verification — 29 December 2026

A further read-back checked adjacent ATHENA, Founder, persistence, RSI and commercial modules to avoid overlooking a narrower existing owner:

| Candidate | Verified implementation boundary | Generation-control conclusion |
|---|---|---|
| `empire_os/athena_acceptance_authority.py` | Production resolver returns no verifier, no trusted acceptance context and the explicit reason `authoritative_acceptance_owner_not_configured`. | Fail-closed acceptance placeholder; it is not a generation policy decision point or durable authorization receipt owner. |
| `empire_os/founder_execution_ledger_api.py` | Read-only Founder API over the master execution ledger and existing completion snapshots; returned contracts explicitly set `execution_authority=none`. | Operational visibility only; not an authorization audit sink, budget ledger or mutation authority. |
| `empire_os/empire_cognitive_run_store.py` and `athena_empiredb_transport.py` | Dedicated, allowlisted EmpireDB RPC transport for tenant-keyed cognitive-run checkpoints and stage-lease events; migration 080 remains held. | Cognitive lifecycle persistence only. It explicitly has no commercial authority and must not be repurposed as a financial reservation or policy-decision store. |
| `empire_os/rsi_evidence_receipts.py` / `rsi_runtime.py` | Verifies signed, time-bounded, evaluator-bound evidence for a constrained recursive-self-improvement cycle and candidate scope. | RSI promotion evidence only; it does not authorize user generation, provider data processing or tenant spend. |
| `empire_os/commercial_usage_metering.py` | Creates evidence-first billable observations; machine usage remains blocked until a canonical completion-receipt reader is injected. | Usage observation and billing readiness only; no pre-execution inference reservation, atomic settlement or generation authorization. |
| `empire_os/saas_usage_billing.py` | Computes an evidence-only usage billing preview from observed usage and commercial terms. | Post-observation commercial preview, not an inference quota or budget reservation lifecycle. |

These checks do not establish that no suitable owner exists in every external service or uninspected repository. They establish that the inspected branch components above do not satisfy ATHENA generation's required contracts. The previous integration decision remains unchanged: preserve these owners, keep generation disabled, and retrieve the actual canonical WARDEN, distributed rate-limit, tenant USD ledger, durable authorization-audit and AI data-processing-policy owners before wiring.

No runtime, schema, migration, permission, credential, provider, deployment or execution changes were made in this increment.



## Cross-repository candidate-owner verification — 29 December 2026

A targeted inspection of the accessible legacy `empire-architect` repository checked tenant, authentication, usage, action-validation and campaign-governance candidates. This is a candidate rejection record, not a claim that every repository or separately hosted service has been exhaustively inspected.

| Candidate source | Read-back evidence | Why it is not a canonical ATHENA generation-control owner |
|---|---|---|
| `empire-architect/lib/auth.ts` | Describes its cookie gate as suitable only for MVP/internal tooling, not production security. Its legacy token helper falls back to a default signing secret when `AUTH_SECRET` is absent. | Not a production-grade ATHENA identity provider; do not reuse or widen it. |
| `empire-architect/lib/tenantContext.ts` and `tenantMiddleware.ts` | Decode the locally verified token and take `tenantId` directly from its payload. | Does not establish the required Authentik subject-to-canonical-membership binding or independently loaded active tenant membership. |
| `empire-architect/lib/tenantDb.ts` | Best-effort Prisma logging; catches persistence errors and returns null. | Not a durable, fail-closed authorization audit sink or atomic budget ledger. |
| `empire-architect/lib/sniperUsage.ts` | Optional tenant ID is accepted by the caller; logging is optional and database failures are swallowed. | Not a trusted tenant principal, pre-execution reservation, settlement or authorization audit lifecycle. |
| `empire-architect/services/actionValidator.js` | Static action allowlist and a single lead-volume bound. | Input validation only; no tenant-scoped policy decision, durable decision receipt or execution authorization. |
| `empire-architect/engine/campaignGuard.js` | Evaluates campaign metrics against supplied limits; `pauseCampaign()` is explicitly a placeholder for a real pause mechanism. | Campaign-specific guard, not universal WARDEN; it has no trusted policy source or generation authority. |
| `empire-architect/engine/strategyPromoter.js` | Promotes the top strategy through direct Supabase updates. | Separate strategy lifecycle; not an ATHENA permission, budget, audit or data-processing owner. |

The repository also contains a separate tenant-aware dashboard/application scaffold and commercial/marketing engines. The inspected files do not provide a compatible, production-grade generation identity, WARDEN decision, distributed rate limiter, atomic tenant USD reservation/settlement, durable generation authorization audit, or AI data-processing policy. The presence of tenant-named helpers is not evidence of those guarantees.

**Decision:** do not import these legacy helpers into ATHENA and do not treat `empire-architect` as the canonical authority owner. Preserve its existing application boundary. The current ATHENA integration decision remains unchanged: reuse the bounded LLMGateway, keep generation disabled, and retrieve the canonical governance, rate-limit, financial-ledger, audit and data-policy owners before wiring.

No source in `empire-architect` was modified. No runtime, schema, migration, credential, permission, provider, deployment or execution changes were made in this inspection.



## Further canonical-owner recovery — data fabric, knowledge store and agent runtime

Additional candidate repositories were inspected on 29 December 2026. This extends the recovery search; it does not certify an exhaustive audit of every repository, branch, deployed service or external system.

### Empire Native Data Fabric — real data-plane primitives, not generation governance

Repository: `empireaipredictiverevenue-coder/Empire-Native-Data-Fabric`.

Read-back confirmed:
- `docs/SECURITY_AND_DATA_GOVERNANCE.md` is a mandatory design baseline, not a deployed policy decision service. It explicitly leaves the concrete secret provider open and states that full threat modelling/runtime controls remain in progress.
- `docs/ARCHITECTURE.md` assigns the engine tenant-aware authorization enforcement at its own integration boundaries, but assigns EmpireDB/PostgreSQL administration and canonical storage policy externally. It says the engine-to-EmpireOS integration is a later phase.
- `README.md` states P0 implementation in progress; no source connector or production data path exists.
- `src/empire_data_fabric/postgres.py` implements tenant-context establishment for ingestion events and checkpoints, append/idempotency handling, and optimistic checkpoint compare-and-swap. It requires caller-owned non-autocommit transactions and trusted tenant context.
- Migrations `001_create_ingestion_events.sql` and `002_create_sync_checkpoints.sql` are explicitly prepared and unapplied.

**Disposition:** preserve this repository as the native integration/data-plane owner for its defined scope. Its RLS, provenance and checkpoint primitives are useful for future approved data integration, but they do not implement ATHENA generation policy, Authentik membership resolution, distributed inference rate limiting, atomic USD reservation/settlement, or durable generation authorization audit. Do not activate its migrations or repurpose its event table as an authorization ledger.

### G-Brain — governance documents are not an authority service

Repository: `empireaipredictiverevenue-coder/g-brain`.

- `system/product_governance.md` describes product-specific operator-review guardrails, no-auto-outbound rules, and review queues. It is a product operating document, not a universal authenticated policy decision point.
- `system/TRUTH_AUDIT_2026-07-20.md` itself documents material historical data/reporting inaccuracies and calls for DB-backed evidence. The saved documents are not evidence of current service health or deployed enforcement.

**Disposition:** useful knowledge/evidence material only. No canonical WARDEN decision adapter, generation authorization service or financial reservation contract was identified in the inspected files.

### EmpireHermes — agent-local controls and dashboard security, not EmpireOS tenant governance

Repository: `empireaipredictiverevenue-coder/EmpireHermes` (master).

- `agent/iteration_budget.py` is a thread-safe in-process per-agent iteration counter; it is not a distributed tenant budget.
- `agent/rate_limit_tracker.py` parses provider response headers for display. It observes provider limits after responses and does not enforce a pre-execution tenant rate limit.
- `gateway/authz_mixin.py` governs inbound user/chat authorization for messaging adapters; it is not an ATHENA generation policy decision.
- `hermes_cli/dashboard_auth/audit.py` writes dashboard-auth events to a local JSONL file and explicitly logs write failures without raising. It is not a durable fail-closed authorization audit sink.
- `hermes_cli/dashboard_auth/middleware.py` gates the Hermes dashboard session; it is not tenant membership authorization for EmpireOS generation.

**Disposition:** do not conflate agent-local resource controls or dashboard security with canonical EmpireOS controls. No integration or source changes were made in this repository.

### Current owner-recovery result

| Required ATHENA contract | Result after this pass |
|---|---|
| Authentik subject → canonical active tenant membership | Not verified; existing ATHENA adapter still requires the injected canonical membership reader. |
| Universal WARDEN/Governor generation decision | No compatible canonical service/adapter recovered. Domain-specific product guards and data-fabric design requirements are not substitutes. |
| Distributed tenant rate limiting | No compatible pre-execution tenant enforcement owner recovered. Hermes provider-header tracking is observational only. |
| Atomic tenant USD budget reservation/settlement | No compatible canonical financial ledger recovered. In-process iteration counters and post-usage billing observations are not substitutes. |
| Durable generation authorization audit | No compatible fail-closed durable sink recovered. Local best-effort dashboard logs and ingestion event tables are not substitutes. |
| AI data-processing policy authority | A data-governance baseline exists in Native Data Fabric, but no operational policy owner/decision service, approved retention schedule, or lifecycle enforcement integration was recovered. |

**Architecture decision:** keep the existing bounded LLMGateway as the only model execution owner. Keep the generation route disabled in Hub. Preserve all missing contracts as explicit fail-closed activation gates. Do not create parallel control services, reuse semantically mismatched stores, apply prepared migrations, or claim that design documents constitute runtime enforcement.

No code outside this documentation file was modified. No credentials, permissions, provider calls, model inference, database migrations, deployment or external action occurred.

## Authentik membership and EmpireDB financial-owner recovery — 29 December 2026

A focused follow-up inspected the existing Authentik relying-party implementation, ATHENA generation identity adapter, canonical CRM membership SQL, and EmpireDB finance/analytics source contracts.

### Authentik identity edge and canonical membership

- `empire_os/authentik_oidc.py` is an existing strict RS256 Authentik relying-party verifier for two Founder-only, read-only ATHENA task-evidence preview routes. Its documented runtime configuration and live Authentik provider are not deployed/verified.
- `empire_os/athena_generation_identity.py` is the separate generation-scoped adapter. It verifies the exact Authentik issuer/audience/JWKS and `athena:generation:request` scope, then requires a fresh callback for exact Authentik `sub` + canonical tenant UUID membership. The tenant header is only a selector. The adapter does not itself implement a database reader or grant WARDEN permission.
- Existing intended membership owner is `EmpireDbCrmMembershipReader` in `empire_os/revenue_crm_signed_auth.py`, backed by `public.empire_crm_read_member(text,uuid)` from `migrations/empiredb/041_crm_membership_authority.sql`.
- Migration 041 is explicitly PREPARED ONLY. Its SQL creates the membership table and a narrowly scoped SECURITY DEFINER reader restricted to `session_user = 'empire_crm_membership_login'`, but does not create that LOGIN, grant EXECUTE, provision credentials or populate active membership records. Active rows require evidence and default to pending.
- Migration 079 is also explicitly held and depends on 041 and 078. It concerns a separate pseudonymous human-principal evidence reader; it does not provision the generation membership mapping.
- The Authentik intake and OIDC integration documents describe design/configuration requirements, not proof of a deployed issuer, provider, group/scope configuration, production environment, subject mapping or end-to-end token exchange.

**Disposition:** reuse the existing generation adapter and CRM membership reader. The exact Authentik `sub` → canonical CRM membership `subject` mapping, live DB reader role/credential/grant, active tenant membership evidence, and real Authentik issuer configuration remain unverified. Do not apply 041/078/079, create roles/users, grant permissions or activate Authentik. Identity remains an explicit fail-closed gate.

### EmpireDB financial ledger ownership

- The repository inventory exposes the canonical EmpireDB PostgreSQL migration tree and several domain-specific finance/payment/billing owners, but no separately accessible EmpireDB repository or compatible canonical inference-budget ledger was identified in the repositories available to this GitHub connection.
- `empire_os/tenants.py` describes and implements a legacy SQLite tenant/subscription/invoice/metering store. It is not the canonical EmpireDB PostgreSQL financial authority and does not satisfy an atomic tenant-scoped inference USD reservation/settlement contract.
- `empire_os/department_budget_ledger.py` remains the bounded ASTRA department-work token/cost reservation owner; its work/attempt identity and local JSONL storage are not the required tenant + generation-request financial ledger.
- `empire_os/finance_event_reader_source_contract.py` is explicitly repository-only and read-only. It checks source declarations for an existing recognized-revenue event reader; it performs no DB query and does not provide reservation/settlement.
- `migrations/empiredb/054_first_party_analytics_ledger_held.sql` is a staged consent/session/website-event observation schema. Its own specification states it is not deployed, has no runtime grants or writer, and contains no inference budget/financial reservation lifecycle. It must not be repurposed as one.
- Existing payment, revenue, commercial usage and SaaS billing modules are domain-specific payment evidence, observed-usage or post-observation billing paths. No inspected contract supplies atomic pre-execution reservation, concurrent tenant-limit enforcement, idempotent settlement/release, and durable receipts as one canonical financial lifecycle.

**Disposition:** no compatible EmpireDB inference financial-ledger owner was recovered from the inspected branch and accessible repository inventory. This is a bounded negative finding, not proof about uninspected external services or live databases. Preserve the gap; do not create a new ledger, repurpose analytics/payment tables, activate held migrations or treat department budgets as tenant financial authority.

### Updated activation gates

| Contract | Current evidence | Status |
|---|---|---|
| Authentik subject → active EmpireDB tenant membership | Adapter and intended CRM reader exist; 041 held, DB role/grant/records and subject mapping unverified | **NOT ACTIVATED** |
| Atomic tenant USD reservation + settlement/release | No compatible canonical EmpireDB owner recovered; legacy SQLite, ASTRA department budget and post-usage billing are semantically insufficient | **NOT LOCATED** |
| Distributed tenant request-rate enforcement | No compatible pre-execution owner recovered | **NOT LOCATED** |
| WARDEN generation decision + durable decision receipt | No compatible universal generation policy owner recovered | **NOT LOCATED** |
| Durable authorization audit sink | No compatible fail-closed generation audit owner recovered | **NOT LOCATED** |
| AI data-processing policy decision and lifecycle enforcement | Design baselines exist; operational authority and lifecycle integration unverified | **NOT ACTIVATED** |

**Decision unchanged:** keep the existing LLMGateway as the sole model execution owner; keep the generation route disabled in Hub; preserve every missing control as a fail-closed activation gate. No migrations, credentials, grants, live database queries, provider calls, deployment, merge or external actions were performed in this recovery increment.

### Atomic immutable publication on the Z: SMB share — 30 December 2026

- **Scope:** targeted correction to the existing `empire_os/cognitive_run_store.py` publication helper (`write_immutable_json`) used by cognitive checkpoints, stage-lease events, stage claims and `empire_os/experience_memory.py` records. No new database, memory store or filesystem abstraction was created; the canonical EmpireDB architecture and the file adapter role are unchanged.
- **Protocol:** serialize and bound the payload; write a same-directory temp file (`.tmp-checkpoint-*`), flush and `fsync`; read it back and verify length and SHA-256 against the in-memory payload; then publish without replacing an existing target. On Windows the publish step is `os.rename` to the final name, which refuses an existing destination (`FileExistsError`, WinError 183); on POSIX it remains an exclusive hard link. A failed or unsupported publish raises `atomic_publication_not_supported`; there is no non-atomic direct-write fallback. Checkpoint and experience record digests are re-validated before publication and on every retrieval.
- **Verified Z: SMB semantics (isolated disposable probe):** `os.link` fails with WinError 87; `O_CREAT|O_EXCL` works; `os.rename` to an absent target succeeds and to an existing target raises `FileExistsError` and leaves the target intact; `os.replace` overwrites but is not used; 8-process rename and exclusive-create races each produced exactly one winner; directory `fsync` is unavailable on Windows (`EBADF`); a reader holding a target open blocks replacement (`PermissionError`), and readers during `os.replace` can see transient access errors. The design never replaces published records, so that path is not used.
- **Interrupted publication and cleanup:** a crash before publish leaves only an invisible temp file; the next writer publishes normally and sweeps its own temp prefix older than 24 hours. A crash after publish leaves a complete record; a crash mid-write only leaves a temp file, never a target. Existing destination conflicts return `False` and callers retain their idempotent-replay/conflict checks. Readers ignore temp files.
- **Limits:** no claim of SMB server power-loss durability for directory entries (client directory `fsync` is unavailable); rename atomicity/exclusivity is established by the concurrent-writer tests on Z: SMB and by Python's documented Windows `os.rename` semantics, not by a server crash test. No live PostgreSQL, migration application, deployment or production operation was performed.
- **Verification:** new `tests/test_athena_atomic_publication.py` (10 tests on Z: SMB: roundtrip/no-overwrite, exclusive destination refusal, 12-thread and 4-process writer races, crash before/after publish with recovery, corrupted temp verification failure, stale temp cleanup, hard-link fail-closed, store idempotency/hash-chain/tenant isolation) plus the existing ATHENA persistence, lifecycle and atomic-recovery suites on Z: SMB; hosted ATHENA CI runs the new test file on Linux.


## ASTRA goal and world-state planning context — 2 January 2027

- **Implementation:** `empire_os/astra_goal_context.py`; planner/cycle integration in `empire_os/cognitive_planner.py`; engine integration in `empire_os/cognitive_engine.py`; API pass-through and read-only preview in `empire_os/agi_control_api.py`; tests `tests/test_astra_goal_context.py`; CI workflow includes the new test file.
- **Owner reuse:** reads the existing ASTRA Executive owner output contract (`build_executive_snapshot` / `runtime/astra/executive_latest.json`, `empire.astra.executive.v2`) and `empire.astra.world_state.v1`. No second executive, goal store, world model, memory store, scheduler or authority plane is created.
- **Goal/world binding:** ASTRA goals and world state now enter the frontier planning path. `astra_goal_source=owners` validates the canonical snapshot read-only, adds ASTRA world/goal evidence refs to the grounding scope, attaches the primary goal and world-state summary to the plan, binds the plan digest to the snapshot digest, and requires options that use goal alignment to support the declared ASTRA primary goal and only real ASTRA goal keys. Unavailable, corrupt or authority-invalid snapshots hold options with explicit blockers instead of fabricating goals or world state.
- **Authority and truth boundaries:** ASTRA observations remain owner-projected runtime facts, not authenticated evidence (`evidence_authenticity_verified=false`). `authority_transferred=false`; `execution_authority=none`; no dispatch, memory write, model call, approval or production operation is added.
- **Verification:** **10 focused tests passed locally on 2 January 2027** (`pytest -q tests/test_astra_goal_context.py`, 60 warnings, 150.37s on Z: SMB) covering the real ASTRA snapshot builder contract, unknown revenue truth, read-only file loading/digest provenance, fail-closed missing/corrupt/tampered snapshots, schema/goal/world-state rejection, planner goal alignment and grounding, unavailable/invalid hold, default behavior preservation, cycle/engine propagation, API route and request pass-through. Existing planner/engine regression passes 16 tests; the pre-existing local Starlette 0.27 / httpx 0.28 `TestClient` incompatibility still affects three existing API tests.
- **Not verified / blockers:** no real `runtime/astra/executive_latest.json` exists in this workspace (owner-file loading tested with temporary files from the real ASTRA builder, not a live ASTRA refresh); no authenticated evidence receipts, WARDEN/Governor grant, execution dispatch, deployment or production operation; model-generated options do not yet declare goal support. Recommended execution-order item 4 (connect ASTRA goals and world state into the frontier planning path) is implemented at this bounded code/test level; live integration and downstream authority remain open.
