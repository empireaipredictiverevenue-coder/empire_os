# ATHENA RSI Trusted Evidence Receipt Contract v1

## Purpose

RSI must not accept caller-supplied booleans or evidence references as proof.
An independent evaluator issues an Ed25519-signed receipt after it has
independently checked the baseline, candidate, isolated experiment, measured
outcome, evaluation, shadow result and policy review.

The EmpireOS API runtime is a verifier only. It receives public keys; it never
loads, generates or stores evaluator private keys.

## Receipt contract

- Schema: `athena.rsi_evidence_receipt.v1`
- Signature: Ed25519 over canonical UTF-8 JSON (sorted keys, compact separators,
  signature field excluded).
- Audience: `athena-rsi-cycle`
- Subject: must equal the cycle's independent `evaluator_ref`.
- Issuer and key ID: exact allowlisted values.
- Validity: maximum 15-minute lifetime, 15-minute maximum age and 30-second
  clock skew.
- Candidate scope: existing RSI allowlist only.
- Claims: verified outcome, passed evaluation, passed shadow test, passed
  policy review and independent evaluator must all be true; synthetic-only
  must be false.
- Metrics and all seven evidence artifact references must match the runtime
  cycle exactly. Every artifact reference must have a SHA-256 digest in the
  receipt.

## Runtime configuration

Set both server-side variables only after a separate evaluator and its key
custody have been established:

- `EMPIRE_RSI_RECEIPT_ISSUER`: exact evaluator issuer identifier.
- `EMPIRE_RSI_RECEIPT_PUBLIC_KEYS`: JSON object mapping key IDs to
  base64url-encoded 32-byte Ed25519 public keys.

No private key belongs in EmpireOS, the API environment, Git, a notebook, or
the candidate-generation process. Rotate keys by adding the new public key
before changing the evaluator signer, then remove the retired key after the
overlap window.

## Current boundary

This increment supplies the receipt contract, cryptographic verifier and
runtime binding. It does **not** provision an evaluator identity, signing key,
independent evaluator service, experiment runner, or durable learning store.
With no trusted public key configured, the verifier factory returns
unconfigured and RSI must remain held. A valid signature proves which trusted
evaluator signed the receipt and binds the receipt to exact artifacts; it does
not independently prove that the evaluator's underlying measurements were
scientifically correct. Evaluator separation and experiment isolation remain
mandatory acceptance gates.
