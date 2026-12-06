# Predictive Cloud prompt-to-application scope approval — 2026-12-06

## Founder instruction

The founder clarified the product scope and authorized work on the missing
authenticated private invocation endpoint in the current task:

> "i auth and wewasnt building a dashboard we was build lovabel capabilities into preditive cloud"

This is a current-task instruction, not a recovered historic approval record.
No historic approval ID is known or asserted.

## Authorized boundary

Build Lovable-style prompt-to-application capability inside existing
Predictive Cloud. The roofing revenue intelligence brief is an acceptance
fixture only. Preserve the existing DesignOS files copied into this clone.
The intended path is natural-language request → validated AppSpec → existing
Execution Plane → Empire Coder → bespoke DesignOS design → isolated build/test
QA → iterative correction → private preview → separate founder-controlled
release approval.

This instruction authorizes private authenticated invocation/workflow
integration in this clone only. It does not authorize deployment, publication,
external sends, payment, migration, service restart, or production activation.

## Evidence and limits

The existing `empire_os/predictive_cloud_app_builder.py` adapter validates an
AppSpec, invokes the copied DesignOS profile, and constructs a scoped request
for the existing Execution Plane dispatcher. Its contract requires
`source_ref` values beginning `founder_approval:`. This evidence document's
path is therefore not a supported `source_ref`, and no fabricated approval
reference should be substituted.

The current Predictive Cloud HTTP surface is a read-only status router. The
Founder Console service is explicitly read-only and excludes write-capable
routers. No existing authenticated Predictive Cloud write router, tenant-bound
approval-record resolver, or invocation audit/idempotency integration was
identified in this clone. Wiring a write endpoint into either read-only
surface, or borrowing another department's authenticated writer, would change
ownership and service authority. Consequently, this document records scope
approval only; it does not claim endpoint implementation, callable workflow,
Execution Plane dispatch, coder execution, QA, iterative correction, or private
preview.
