# Empire AI Universal Harness & Agent Workflow Standard

**Status:** Proposed additive standard on a feature branch. **Engineering owner:** ATHENA. Founder retains reserved approvals.

## Purpose
Create a reusable intelligence and execution contract that improves existing agents without multiplying platforms. A harness is a versioned specialist environment/configuration, not an agent, daemon, container, orchestrator or separate product.

## Responsibility boundaries
- AgentOS: agent identity, workforce and capability inventory.
- EmpireOS: operating environment and execution.
- ATHENA: accountable engineering architecture.
- ORVEX: governed workflows, audit and recovery.
- WARDEN/Governor: security, policy, permissions and approvals.
- EmpireDB and approved owners: canonical data.
- JEVOS: browser/desktop control.
- Open Commander: connectivity and MCP routing.
- Skills Forge: reusable atomic capabilities.
- Vertical harness: specialist domain environment.
- Agent workflow: task-specific procedure and state transitions.

This standard grants no new permissions and does not replace existing systems.

## AgentOS binding verification

Agent mappings are not worker identity or execution proof. The legacy `config/agent_registry.json` is a container-discovery inventory; it does not authenticate an AgentOS principal. The `agent_execution_plane.default_worker_registry()` is a capability/routing catalogue, not proof that a worker process is live. Existing managed-process inspection establishes bounded process provenance, not by itself a dedicated signing identity. A DepartmentWorkQueue `DONE` record is work evidence, not proof of worker identity, WARDEN authorization, founder release or production promotion.

An agent-to-workflow assignment can be marked verified only after its canonical AgentOS identity and capability are independently established, the task and tenant scope are bound to authenticated evidence, the exact workflow version is owner-approved, and the required WARDEN decision is verified. No inference from container name, IP address, declared role, health endpoint or completed queue record may substitute for those proofs. Until then assignments remain provisional and the harness must not dispatch work to them. Current inventory: 67 legacy registry entries mapped provisionally; zero verified assignments.

## Architecture
1. Existing runtime and platforms.
2. Universal harness contract: metadata, evidence, tools, policy, evaluation and lifecycle.
3. Vertical harness: ontology, knowledge, methods, specialist tools, constraints and benchmarks.
4. Agent profile: existing identity, responsibility, capabilities, model route and permissions.
5. Workflow: trigger, inputs, steps, outputs, acceptance, recovery and approvals.
6. Skills: reusable atomic capabilities referenced rather than copied.
7. Evaluation and learning: independent quality measurement and governed improvement proposals.

Agents can use multiple harnesses; harnesses can serve multiple agents; workflows can compose multiple harnesses subject to their policies.

## Harness contract
Every harness declares stable ID/version, title, owner, lifecycle status, domain scope and exclusions; ontology; knowledge sources and provenance/freshness; methods; approved tools and least-privilege access; input/output schemas; workflow and skill references; evaluation metrics and thresholds; failure/retry/escalation/recovery rules; security, privacy and tenant boundaries; approval requirements; observability and cost/latency; learning policy; compatibility, deprecation and rollback.

## Workflow contract
Every workflow declares stable ID/version, objective, existing accountable agent owner(s), trigger, inputs and preconditions, harness/skill dependencies, ordered or conditional steps, explicit completion criteria, approved tool gateways, output/evidence schema, retry/time budget, failure and escalation rules, idempotency/recovery where state changes, human approval gates, evaluation metrics and cost/latency budget.

Lifecycle: draft → validated → approved → active → deprecated. A valid schema does not prove runtime deployment.

## Runtime activation gate

The deterministic workflow state machine permits state transitions only when the exact workflow version is explicitly marked `active`. Proposed, verified-but-not-active, and retired workflows cannot start or progress. This status gate is not a substitute for owner verification, canonical tenant/purpose authorization, policy approval, or durable EmpireDB persistence.

## Evidence and evaluation
Material outputs should retain source IDs, retrieval time, authority, supporting observation, fact-versus-inference labels, confidence, limitations, independent validation and agent/harness/workflow/model/tool versions.

Measure task acceptance, factual/domain accuracy, evidence completeness, safety, recovery, generalisation, latency, compute cost per accepted result, cost per verified outcome and user/customer/scientific outcome. Compare candidates against frozen baselines and prohibit critical safety regressions.

## Evidence record and governance lifecycle

The canonical workflow runtime accepts an evidence record only when it includes:
- `source_ref`: stable reference to the underlying source or governed evidence object; do not embed secrets or unnecessary personal data.
- `source_type`: source class (for example, publication, database record, measurement or experiment).
- `retrieved_at`: ISO-8601 source retrieval time.
- `authority`: source authority or provenance basis.
- `observation`: the specific observation supporting the workflow step.
- `epistemic_status`: `observed`, `inferred`, `hypothesis` or `contradicted`.
- `confidence`: finite numeric value from 0 to 1, not a substitute for source quality.
- `limitations`: explicit list of limitations; an empty list must be deliberate.

On step completion the runtime stamps `provenance` with run ID, workflow ID/version, step ID, declared owner agent and recording time. Restoration validates that the stamp matches the run and workflow context. Caller-supplied provenance is overwritten. Evidence is retained only for completed steps, and completed steps must have their required evidence and output records.

This is an attribution and integrity contract, **not** an authorization or privacy engine. The current runtime does not determine whether a caller may access a source, whether consent is valid, whether a legal basis exists, or whether an evidence object has been revoked or reached its retention limit. Those checks must be enforced by the canonical EmpireDB / approved data-access gateway before retrieval and again before evidence is used. The gateway must derive tenant identity from authenticated context, apply purpose and scope restrictions, record consent/authority and expiry, and fail closed on revocation or unavailable policy state. A restored workflow must not bypass those checks by trusting a previously stored evidence reference.

Until the canonical policy interface and tenant/RLS contract are supplied by their owners, workflows remain non-activated templates and evidence references must not be treated as permission to access source data.

## AutoResearch and post-training
Separate knowledge/retrieval improvement, workflow/skill improvement, model adaptation (fine-tuning, preference optimisation, distillation) and research advancement. Operational logs are not automatically training data. Training requires lawful and contractual authority, consent where applicable, minimisation, secret/PII filtering, tenant isolation, quality review, lineage and an authorised gate. Preserve holdout evaluations.

AutoResearch may propose and run bounded isolated experiments. It cannot promote changes, spend money, alter production, publish or change model weights without approval.

## Cross-vertical composition
Keep specialist evidence and assumptions distinct; expose contradictions; do not average incompatible estimates; apply the strictest applicable privacy and permission constraints; produce explicit confidence, risks and decision dependencies; escalate regulated or consequential decisions for qualified review.

## Initial vertical catalogue
AI/AGI research; scientific discovery; software engineering and security; data and knowledge intelligence; human behaviour and psychology; marketing and pain-point engineering; GTM engineering and revenue operations; finance and predictive intelligence; business operations and transformation; commerce and product intelligence; property and geographic intelligence; robotics and industrial systems.

These are design targets, not claims of active implementations.

## Delivery rules
Inventory existing agents, workflows, harness-like assets and skills before creating replacements. Map existing work to this contract and mark gaps. Start with read-only workflows and evaluation. Keep changes additive and backwards compatible. Use feature branches, tests, code review and approval gates. No deployment, migration, production restart, external publication or paid compute is implied.

## Definition of done
A vertical is complete only when its contract, owned workflows, evidence policy, permissions, tests, benchmark results, recovery behaviour and runtime owner are verified.


## Canonical Empire OS implementation
The canonical implementation lives in the existing `empire_os/harness` package. Its deterministic workflow state machine now has an injectable, tenant-scoped PostgreSQL persistence adapter with optimistic concurrency and real PostgreSQL CI coverage. The adapter is not yet connected to the canonical EmpireDB client or live database; EmpireDB owns the connection factory, schema migration and row-level security contract. The runtime still does not dispatch agent tools. The authoritative draft catalogues are `config/harness_catalog.json`, `config/workflow_catalog.json` and `config/agent_workflow_map.json`. Agent assignments remain provisional until owners verify responsibilities, harness fit, tool scopes and compatibility.


## Shared SMB and Enterprise platform contract

The founder-approved product composition contract is captured in
`config/platform_architecture.json`. It extends the existing canonical stack:
EmpireOS remains the kernel, Predictive Cloud Fabric remains the multi-tenant
intelligence/execution substrate, and Predictive Revenue Fabric remains the
economic decision layer. This is not a new platform. It defines the SMB
Autonomous Business product profile, the Enterprise Intelligence and Operating
Platform profile, and vertical portfolios such as Solar. SMB and Enterprise inherit the same 12 approved frontier systems and
the same world-model, digital-twin, knowledge-graph, memory, evidence,
prediction, simulation, AutoResearch, execution and evaluation substrates.
Enterprise adds federated multi-entity operation, delegated authority,
RBAC/ABAC, policy enforcement, data residency, private/hybrid deployment and
enterprise resilience; it is not a separate intelligence engine.

The contract inventories existing assets—including Account/Buyer Digital Twin,
market-scenario Digital Twin, Predictive Intelligence, Economic Memory, Cortex,
tenant-security components and the legacy Business Agent—and records their
known limitations so they are reused rather than duplicated. **These assets
were retrieved from the Solar owner-review branch at
`aef456f77eaa350177164d74e8be8b3e75d9a99b`; they are not present on the
harness PR branch.** The contract preserves that distinction. The branches are
diverged, so no blind merge or claim of integrated source availability is
permitted. It explicitly
identifies the remaining organisation-wide SMB world-model, universal
knowledge-graph and federated Enterprise integration gaps.

The contract also locks the four distinct reality states
(`observed`, `predicted`, `simulated`, `target`) and the universal node
lifecycle (`conception` through `retirement`). Solar composes existing
harnesses and workflows across both product profiles; it does not create a
parallel Solar runtime or intelligence foundation.

**Important status distinction:** founder approval applies to the architecture
direction. Product profiles and Solar portfolio remain proposed/not integrated
until their real runtime, canonical data/policy gateways, agent handlers,
tenant controls, benchmarks and recovery behaviour are implemented and
verified. This contract grants no production authority.


## Operator and cognitive ownership boundaries

- **ATHENA** is the central intelligence and architecture authority; it does not self-approve protected actions.
- **GHOST** is the existing universal autonomous operator, configured by product context. The SMB profile is one-business scope; Enterprise is federated organisational scope. GHOST's original runtime/source and integration remain unverified until recovered and tested.
- The legacy `business-agent` is not the approved SMB operator; its current implementation is a limited KPI/decision surface and remains a legacy reference only.
- **ASTRA Executive** retains its bounded executive/department dispatch role; it is not a competing ATHENA authority.
- **AgentOS** owns agent identity, task lifecycle and workforce coordination. **WARDEN / Governor / Control Fabric** retain external execution authority and policy gates.
- The universal harness is a reusable workflow/state/evidence contract. It is not a replacement cognitive engine, operator, agent workforce, scheduler, memory store or authority plane.
- Preserve the founder-approved ten strategic layers and 19-stage cognitive/agentic decomposition in `docs/agi/ATHENA_FRONTIER_INTELLIGENCE_ARCHITECTURE_V1.md`; do not invent a competing layer taxonomy.
- Institutional is a reserved future product tier; the current product profiles in this contract cover SMB and Enterprise.


## Canonical EmpireDB workflow persistence (prepared, not active)

The generic `PostgresWorkflowRunStore` remains a generic PostgreSQL test/integration adapter. Canonical runtime persistence is defined by `EmpireDbWorkflowRunStore` and the allow-listed `EmpireHarnessEmpireDbTransport`. It requires a separate `EMPIRE_HARNESS_DSN` authenticated as a tenant-bound login mapped in `empire_tenant_role_bindings` by migration 018. The database independently compares the supplied tenant UUID with `empire_current_tenant_id()`, resolved from PostgreSQL `session_user`; caller GUCs and `SET ROLE` cannot change that identity.

Migration `081_universal_workflow_run_persistence_held.sql` is prepared only. It defines a dedicated NOLOGIN/NOBYPASSRLS runtime role, tenant RLS, current-state records, append-only snapshot history and three bounded RPCs. It grants no login and no membership to tenant logins; it grants the isolated owner role only to `empiredb_migrator` for controlled DDL/RPC ownership. A DBA must separately provision each tenant-bound login and grant its membership in the runtime role. The runtime role receives RPC execution only, not direct table privileges. The migration is not applied to the canonical/live EmpireDB; CI applies it only to a disposable PostgreSQL fixture to verify SQL, role boundaries and tenant RLS. The production DSN is not configured and the canonical store is not live. Activation requires separate migration approval, role provisioning, database-level RLS integration tests and read-back verification.


## Solar market-intelligence workflow composition

Solar uses the existing `market-intelligence` workflow and existing Data & Knowledge Intelligence / Research harnesses; no dedicated Solar harness or duplicate runtime is introduced. `SolarMarketIntelligenceWorkflow` composes the existing read-only Founder Source Intelligence snapshot (source plan, geo registry and latest crawler-run log) into the universal workflow state machine. It records source provenance with a unique crawler run ID so interleaved executions cannot be cross-attributed; legacy uncorrelated logs are downgraded to unverified. It distinguishes run-reported candidate totals from the smaller set of logged prospect events, and separates created prospects from matched prospects. A canonical write is reported only for a completed zero-error run with an explicit EmpireDB backend marker and a `prospect_acquired/created` event reconciled against accepted counts; a match is reported separately. State persists through the session-derived EmpireDB tenant store.

The catalogue workflow remains `proposed`. The adapter checks that status before constructing the store or reading Solar evidence, so the current implementation deliberately refuses execution. The adapter is not yet mounted or invoked by an application route. The existing read-only source-intelligence router now requires an injected Founder authenticator: absent configuration returns 503, a denied principal returns 401, and an unavailable verifier returns 503. No authenticator or route mount is configured in this PR. The active-fixture CI test exercises the full deterministic workflow and optimistic persistence contract without activating the catalogue entry. It does not dispatch an agent, crawl public websites, mutate prospects, send outreach, approve buyers, request payment or recognise revenue. Production invocation still requires explicit workflow activation, a tenant-bound `EMPIRE_HARNESS_DSN`, a real WARDEN policy authorizer bound to the database-derived tenant and purpose, and a verified founder-only route/authentication boundary.
