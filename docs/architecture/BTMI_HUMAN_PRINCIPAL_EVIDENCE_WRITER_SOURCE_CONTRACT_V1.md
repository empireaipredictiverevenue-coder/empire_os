# BTMI Human-Principal Evidence Writer — Source Contract V1

**Status:** Source-only writer and verifier implemented. Database write function, migration, login, grant, HMAC key, credential file and service unit are not implemented or provisioned. Not deployable or active.

## Purpose

Populate the canonical human-principal evidence fields introduced by the held membership-reader contract, without granting application code direct membership-table DML.

The writer is for the first-party identity authority to bind an existing tenant membership subject to a verified human principal. It is not a user authentication system, membership provisioner, reviewer approver, legal-entity evidence collector or customer-data reader.

## Implemented source

- `empire_os/human_principal_identity.py`
  - `SignedHumanPrincipalEvidenceVerifier` accepts only a short-lived Ed25519 assertion from an explicitly pinned first-party identity authority.
  - The assertion binds exact `sub`, `tenant_id`, opaque canonical `principal_id`, immutable `evidence_ref`, `verified_at`, expiry and unique `jti`.
  - Issuer, audience, exact claim set, signature, tenant, canonical UUID, verifier identity, timestamp age, token lifetime and replay identifier format are checked.
  - A verifier cannot attest itself as the subject.
  - `load_human_principal_hmac_key` accepts only the named future systemd credential context in production. It does not search environment variables, filesystems or other credentials.
  - The production writer constructor does not accept a caller-supplied key-loader callback; it uses the module-owned loader.
  - Credential files and directories reject all group/world permissions, including group-readable files and directories. The key file must also be non-writable by any principal.
  - `EmpireDbHumanPrincipalWriter` checks the exact dedicated database `session_user`, derives tenant-scoped HMAC-SHA256 from the opaque principal UUID, and invokes one narrow stored-function contract.
  - No direct SQL `INSERT`, `UPDATE` or table grants are used by the writer.
  - Database and credential errors are sanitised; key material is not returned or logged.
- `tests/test_human_principal_identity.py` covers signed assertion validation, tenant and signer mismatch, self-attestation, invalid/stale claims, HMAC key file permissions, dedicated database session enforcement, narrow function invocation, receipt validation and fail-closed missing-function behaviour.
- EmpireOS Fast Gate now includes this test module.

## Required database contract — not implemented

The Python writer expects one future, separately approved function:

```sql
public.empire_crm_write_human_principal(
  p_subject text,
  p_tenant uuid,
  p_principal_hmac text,
  p_evidence_ref text,
  p_verified_at timestamptz,
  p_verified_by text,
  p_jti text,
  p_assertion_sha256 text
)
```

It must return exactly one row with:

```text
subject, tenant_id, principal_id_hmac_sha256, evidence_ref,
verified_at, verified_by, active, receipt_id
```

The writer casts `receipt_id` to text and validates it as a canonical UUID.

Before any future implementation or grant, the database function must:

1. Be `SECURITY DEFINER`, `SET search_path = ''`, owned by the approved non-login migrator, and contain no dynamic SQL.
2. Require `session_user = 'empire_human_principal_writer_login'`; reject all other sessions.
3. Derive authority from the exact existing membership row, not caller claims: `(tenant_id, subject)` must exist, be active, not revoked and not expired.
4. Require a canonical 64-character lowercase HMAC, bounded evidence reference, past/valid verification timestamp, verifier distinct from subject, canonical JTI and assertion digest.
5. Atomically persist an immutable attestation receipt with a unique `(tenant_id, jti)` constraint, preventing replay across retries and concurrent writers.
6. Update only the five human-principal columns on that exact membership row. Never create a membership or change its role/status/validity.
7. Refuse a different HMAC when a principal is already bound. Rebinding requires a separately designed revocation/recovery authority; no silent replacement.
8. Enforce the existing unique active `(tenant_id, human_principal_hmac_sha256)` index from held migration 079.
9. Return the exact persisted values and immutable receipt ID from the same transaction.
10. Revoke PUBLIC execution and grant EXECUTE only to the separately approved dedicated writer LOGIN. No direct table DML grant is permitted.

The writer LOGIN, function, attestation table, EXECUTE grant and any deployment path require a separate reviewed database change. They are intentionally absent from this PR's source-only writer implementation.

## Key custody and operation

- HMAC input is an opaque canonical principal UUID, never a name, email, phone number or other low-entropy personal identifier.
- HMAC is domain-separated and includes the canonical tenant UUID; identical people in different tenants produce different pseudonyms.
- The HMAC key must be generated and retained by a trusted first-party identity authority / protected secret manager. It must never be stored in EmpireDB, source control, logs, request payloads or the evidence assertion.
- The existing systemd `LoadCredential` pattern is the intended delivery mechanism to the future dedicated writer unit. This PR creates no key, credential file, unit or service.
- Python cannot guarantee zeroisation of immutable key bytes. The writer minimises lifetime and never logs or retains them; production key custody and process isolation remain explicit security gates.
- The identity authority must independently verify that the human principal controls the asserted identity evidence. A valid signature proves which authority made the assertion, not that the authority's underlying verification process is correct.

## Explicit non-authorities

This source writer does not:
- create or activate tenant memberships;
- grant legal-reviewer, CRM, admin or operational permissions;
- approve buyer/entity evidence packets;
- establish a customer mandate or lawful processing scope;
- read customer records, publish, contact customers, spend money or make payments;
- apply migrations, provision a LOGIN, install a systemd unit or activate a runtime.

## Verification and release gates

Source-level tests are not proof of a live identity authority, key custody, database function, database permissions, production tenant isolation or successful writes. Before any live use, independently review the first-party identity verification process, signing-key custody/rotation, HMAC-key custody/rotation, SQL function and replay ledger, dedicated LOGIN/grant, tenant isolation, audit retention, revocation and recovery.

Migrations 041, 078 and 079 remain held. No migration 080 or database write function is included in this change. PR #186 remains draft and unmerged.
