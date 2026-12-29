# Empire AI — Universal Harness & Agent Workflow Standard

Status: Proposed engineering standard; validation and workflow-state primitives are implemented.  
Accountable engineering architect: ATHENA. Founder retains strategic and reserved approvals.  
Canonical home: Empire OS repository.

## 1. Architecture and ownership

| Layer | Responsibility | Existing owner/system |
|---|---|---|
| Strategy and reserved approvals | Strategy, risk appetite and reserved decisions | Founder |
| Architecture and engineering | Canonical design, integration and technical acceptance | ATHENA |
| Agent identity and workforce | Agent identity, roles, capabilities and assignments | AgentOS / existing registry |
| Operating environment | Runtime, state and execution environment | EmpireOS |
| Governed execution | Workflow controls, checkpoints, audit and recovery | ORVEX |
| Security and policy | Permissions, tenant isolation and approval gates | WARDEN / Governor |
| Connectivity | MCP, APIs and tool routing | Open Commander |
| Knowledge and data | Canonical records, retrieval, provenance and graphs | Existing EmpireDB / G-Brain / knowledge systems |
| Specialist capabilities | Reusable skills and methods | Skills Forge |
| Research and learning | Experiments, evaluations and approved adaptations | Existing AutoResearch / research pipeline |

This is a responsibility map, not proof that every integration is currently wired in this repository. Runtime adapters must be verified against their owning implementations.

## 2. Universal harness contract

A harness is a versioned, reusable execution context. It is not an agent and does not own a competing runtime.

Every harness declares:
- Stable ID, semantic version, lifecycle status, owner and domain scope.
- Explicit non-goals and exclusions.
- Domain ontology, terminology and relationships.
- Knowledge sources, provenance, licence/permission, freshness and trust level.
- Methods, protocols and decision procedures.
- Tool capabilities, schemas, access scopes, rate/cost limits and side-effect classes.
- Workflow references and compatible agent roles.
- Input/output contracts and required evidence.
- Evaluation metrics, baselines, thresholds and test datasets.
- Governance: tenant isolation, privacy, approvals and prohibited actions.
- Observability: run IDs, traces, model/tool versions, latency, cost and errors.
- Failure handling: retries, timeouts, escalation, checkpoints and recovery.
- Version compatibility, change history, deprecation and rollback.

Lifecycle: proposed → implemented → independently verified → active → retired. Implementation is not verification.

## 3. Agent contract

Every assignment resolves to an existing registry identity and specifies:
- Role, accountable owner and responsibility boundaries.
- Primary workflow and permitted secondary workflows.
- Compatible harnesses and required skills.
- Model/task routing and fallback behaviour.
- Allowed tools and data scopes.
- Read, compute, write, external and destructive permissions.
- Required evidence and acceptance criteria.
- Escalation owner and handoff contract.
- Evaluation profile and verification status.

A harness can serve multiple agents. An agent can compose multiple harnesses. Assignments remain provisional until their owners confirm role, tools, permissions and workflow compatibility.

## 4. Workflow contract

A workflow is a versioned state machine, not an unstructured prompt. It defines objective, owner, risk tier, inputs, ordered/dependent steps, tool contracts, side-effect classes, evidence, acceptance criteria, approval gates, retry and recovery behaviour, output schema, metrics and learning-candidate capture.

External publication, messaging, spending, production changes, destructive operations and permission changes require explicit policy approval. A workflow cannot grant itself authority.

## 5. Vertical harness portfolio

Initial portfolio:
1. Business AI adoption and transformation.
2. Marketing, customer and behavioural intelligence.
3. Research and scientific discovery.
4. Software and systems engineering.
5. Predictive and financial intelligence.
6. Sales and commercial operations.
7. Data and knowledge intelligence.
8. Security, privacy and compliance.
9. Property, geography and market intelligence.
10. Scientific, industrial and robotic systems.

Build one shared kernel with composable domain packs. Do not create one service or platform per vertical.

## 6. Business AI adoption engine

This capability belongs inside Business Transformation & Managed Intelligence; it is not a new company or duplicate platform.

Customer journey:
1. Educate leaders and employees on AI capabilities, limitations, safe use and practical applications.
2. Discover processes, customer journeys, pain points, costs, bottlenecks and revenue leakage.
3. Quantify opportunities using baselines, assumptions, implementation costs and risk.
4. Prioritise by value, feasibility, risk and time-to-value.
5. Pilot one bounded, reversible workflow with human oversight.
6. Implement approved agents, integrations and workflows.
7. Enable staff and hand over operating procedures.
8. Manage reliability, adoption, costs and outcomes.
9. Continually identify new opportunities as technology advances.

Measure demonstrated competence, not training attendance. Measure realised savings and incremental gross profit, not projected benefit or gross revenue. Every engagement needs customer-approved baselines, scope, success metrics, permissions, acceptance tests and case-study permission.

## 7. AutoResearch and post-training

Improvement loop: observe → classify → hypothesise → experiment → independently evaluate → approve → version → monitor.

Keep distinct:
- Context and retrieval improvements.
- Workflow, skill and tool improvements.
- Model adaptation and post-training.
- New research methods, algorithms and architectures.

Experiments preserve baseline, dataset/model/code/config versions, budget, metrics, seeds where applicable, results and decision. Training data requires lawful permission, privacy filtering, quality review, deduplication and contamination controls. Agent interactions do not automatically become training data. Model-weight changes never auto-promote.

## 8. Evaluation

Evaluate by task family:
- Correctness, factuality and evidence coverage.
- Task completion and acceptance.
- Generalisation to unfamiliar inputs.
- Safety and policy compliance.
- Recovery and interruption handling.
- Tool reliability.
- Latency and compute cost.
- Human review burden.
- Customer or scientific outcomes.

Use held-out, adversarial, regression and real-world outcome tests. Report confidence and sample size. More output is not an improvement if accuracy, cost or risk worsens.

## 9. Security and tenant boundaries

Enforce tenant isolation across data, retrieval, memory, logs and tools. Treat retrieved content as untrusted. Apply least privilege and explicit tool allowlists. Separate read, compute, write, external and destructive actions. Require approvals for high-impact side effects. Scrub secrets, minimise personal data and record actor, authority, policy decision, evidence references and timestamps. Client-confidential data cannot be reused across tenants or for training without lawful permission and explicit authorisation.

## 10. Implementation sequence

- P0: retrieve current architecture, live registry, runtime owners, data contracts and AutoResearch implementation.
- P1: establish schemas, validation and state-machine primitives.
- P2: refresh the registry and review every agent assignment.
- P3: pilot Business AI Adoption and Marketing Intelligence, followed by Research and Software Engineering.
- P4: baseline quality, safety, cost and completion.
- P5: connect validated learning to AutoResearch under reproducibility and approval controls.
- P6: enable cross-vertical composition with provenance and disagreement handling.

## 11. Definition of done

A harness/workflow is complete only when its contract validates, owner and permissions are confirmed, runtime adapter and persistence are integrated, failure and approval tests pass, held-out evaluation meets acceptance criteria, logs/evidence/cost are inspectable, security and tenant controls are verified, and owner sign-off/versioning are recorded.

The code in empire_os/harness currently provides contract validation and deterministic in-memory workflow transitions only. It does not execute tools, persist runs, call AutoResearch or deploy agents.
