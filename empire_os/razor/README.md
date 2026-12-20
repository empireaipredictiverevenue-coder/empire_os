# RAZOR — Browser Operator

RAZOR is EmpireOS's browser-operation control layer. It is not Jev and it is not a browser engine.

## Ownership
- **Jev** chooses goals and proposes browser actions.
- **RAZOR** owns operation sequencing, tenant-bound browser sessions, policy enforcement calls, adapter selection, lifecycle and evidence summaries.
- **Camofox / Playwright** are execution backends only.
- **EmpireOS** remains authoritative for identity, permissions, approvals and audit retention.

## Current foundation
- Stable typed action/session/result contracts.
- Tenant- and actor-bound in-memory sessions with per-session backend identity.
- Mandatory governance check before every browser action.
- Explicit approval reference required for submit, download, upload, purchase, account change, permission change and external send action classes.
- Audit summaries exclude page contents, typed text, URLs and raw adapter data.
- Camofox adapter implements navigate, observe, click, type, scroll, press, back and session close against the existing Camofox REST routes.
- Unsupported Camofox operations fail explicitly; there is no silent backend fallback.

## Important integration boundary
The GovernancePort is an interface, not yet a production EmpireOS adapter. A production implementation must inspect the complete ActionRequest, bind the actor to the authenticated tenant, enforce target URL/domain policy, check role/capability permissions, validate approval references and return deny-by-default. The caller must not be able to self-assert an approval.

Until that adapter is connected and independently tested, this foundation must not be exposed as a production browser endpoint or used for customer sessions.

## Session and persistence policy
Sessions are ephemeral and held in process memory. Each session gets a separate Camofox userId and session key; profile-global or cross-tenant cookie reuse is not supported. Durable sessions require a tenant-aware, encrypted persistence design and explicit lifecycle controls.

## Not yet implemented / verified
- Production EmpireOS governance adapter and authenticated actor binding.
- URL/SSRF policy enforcement backed by EmpireOS policy.
- Playwright adapter.
- Persistent session store, expiry sweeper and restart recovery.
- Runtime API / Jev dispatch integration.
- Live Camofox health check, browser workflow tests and tenant-isolation canary.
- Independent security review and production release.

## Local tests
Run the focused contract suite:

```bash
python -m pytest -q tests/test_razor_core.py tests/test_razor_camofox.py
```
