"""Cryptographically verified evidence receipts for ATHENA RSI.

The API runtime holds trusted public keys only. Private signing keys belong in
a separately controlled independent-evaluator environment.
"""
from __future__ import annotations

import base64
import json
import os
import re
import time
from collections.abc import Callable, Mapping
from typing import Any

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import (
    Ed25519PrivateKey,
    Ed25519PublicKey,
)
from empire_os.rsi_engine import ALLOWED_CANDIDATE_SCOPES


SCHEMA_VERSION = "athena.rsi_evidence_receipt.v1"
RECEIPT_AUDIENCE = "athena-rsi-cycle"
MAX_RECEIPT_BYTES = 65_536
MAX_RECEIPT_LIFETIME_SECONDS = 900
MAX_RECEIPT_AGE_SECONDS = 900
CLOCK_SKEW_SECONDS = 30
MAX_METRICS = 100

_MATCH_FIELDS = (
    "cycle_id",
    "objective",
    "baseline_ref",
    "candidate_ref",
    "experiment_ref",
    "outcome_ref",
    "evaluation_ref",
    "shadow_ref",
    "policy_review_ref",
    "evaluator_ref",
    "candidate_scope",
)
_ARTIFACT_REF_FIELDS = (
    "baseline_ref",
    "candidate_ref",
    "experiment_ref",
    "outcome_ref",
    "evaluation_ref",
    "shadow_ref",
    "policy_review_ref",
)
_CLAIM_FIELDS = (
    "verified_outcome",
    "evaluation_passed",
    "shadow_passed",
    "policy_review_passed",
    "synthetic_only",
    "independent_evaluator",
)
_RECEIPT_FIELDS = frozenset({
    "schema_version", "issuer", "subject", "key_id", "audience",
    "issued_at", "expires_at", "cycle_id", "objective",
    "baseline_ref", "candidate_ref", "experiment_ref", "outcome_ref",
    "evaluation_ref", "shadow_ref", "policy_review_ref", "evaluator_ref",
    "candidate_scope", "claims", "metrics", "artifact_digests", "signature",
})
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_KEY_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")
_B64URL_RE = re.compile(r"^[A-Za-z0-9_-]+$")


def _decode_b64url(value: Any, *, expected_bytes: int | None = None) -> bytes:
    if not isinstance(value, str) or not _B64URL_RE.fullmatch(value):
        raise ValueError("base64url_value_invalid")
    padded = value + ("=" * (-len(value) % 4))
    decoded = base64.b64decode(padded, altchars=b"-_", validate=True)
    if expected_bytes is not None and len(decoded) != expected_bytes:
        raise ValueError("base64url_length_invalid")
    return decoded


def _required_text(value: Any) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > 2048:
        raise ValueError("receipt_text_invalid")
    return value.strip()


def _finite_number(value: Any) -> float:
    if isinstance(value, bool):
        raise ValueError("receipt_metric_invalid")
    number = float(value)
    if not (number == number and abs(number) != float("inf")):
        raise ValueError("receipt_metric_invalid")
    return number


def _normalise_metrics(value: Any) -> dict[str, dict[str, Any]]:
    if not isinstance(value, Mapping) or not 1 <= len(value) <= MAX_METRICS:
        raise ValueError("receipt_metrics_invalid")
    result: dict[str, dict[str, Any]] = {}
    for name, row in sorted(value.items()):
        metric_name = _required_text(name)
        if not isinstance(row, Mapping) or set(row) != {"baseline", "candidate", "direction"}:
            raise ValueError("receipt_metric_definition_invalid")
        direction = row.get("direction")
        if direction not in {"higher", "lower"}:
            raise ValueError("receipt_metric_direction_invalid")
        result[metric_name] = {
            "baseline": _finite_number(row.get("baseline")),
            "candidate": _finite_number(row.get("candidate")),
            "direction": direction,
        }
    return result


def canonical_receipt_bytes(receipt: Mapping[str, Any]) -> bytes:
    """Return the deterministic Ed25519 signing payload (signature excluded)."""
    if not isinstance(receipt, Mapping):
        raise ValueError("receipt_must_be_object")
    payload = {key: value for key, value in receipt.items() if key != "signature"}
    encoded = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    if len(encoded) > MAX_RECEIPT_BYTES:
        raise ValueError("receipt_too_large")
    return encoded


def sign_rsi_evidence_receipt(
    payload: Mapping[str, Any],
    private_key: Ed25519PrivateKey,
) -> dict[str, Any]:
    """Sign a receipt in the isolated evaluator; never loads or stores a key."""
    if not isinstance(private_key, Ed25519PrivateKey):
        raise TypeError("ed25519_private_key_required")
    if not isinstance(payload, Mapping) or "signature" in payload:
        raise ValueError("unsigned_receipt_payload_required")
    unsigned = dict(payload)
    signature = private_key.sign(canonical_receipt_bytes(unsigned))
    return {
        **unsigned,
        "signature": base64.urlsafe_b64encode(signature).rstrip(b"=").decode("ascii"),
    }


def verify_rsi_evidence_receipt(
    cycle: Mapping[str, Any],
    *,
    trusted_issuer: str,
    trusted_public_keys: Mapping[str, bytes | Ed25519PublicKey],
    now_epoch: int | None = None,
) -> bool:
    """Verify receipt signature, trust identity, time bounds and cycle binding.

    Returns False for every malformed, expired, mismatched or untrusted receipt.
    """
    try:
        if not isinstance(cycle, Mapping):
            return False
        receipt = cycle.get("evidence_receipt")
        if not isinstance(receipt, Mapping) or set(receipt) != _RECEIPT_FIELDS:
            return False
        if receipt.get("schema_version") != SCHEMA_VERSION:
            return False
        if receipt.get("issuer") != _required_text(trusted_issuer):
            return False
        if receipt.get("audience") != RECEIPT_AUDIENCE:
            return False
        if receipt.get("candidate_scope") not in ALLOWED_CANDIDATE_SCOPES:
            return False

        key_id = receipt.get("key_id")
        if not isinstance(key_id, str) or not _KEY_ID_RE.fullmatch(key_id):
            return False
        key_value = trusted_public_keys.get(key_id)
        if key_value is None:
            return False
        if isinstance(key_value, Ed25519PublicKey):
            public_key = key_value
        elif isinstance(key_value, bytes) and len(key_value) == 32:
            public_key = Ed25519PublicKey.from_public_bytes(key_value)
        else:
            return False

        for field in _MATCH_FIELDS:
            if _required_text(receipt.get(field)) != _required_text(cycle.get(field)):
                return False
        if _required_text(receipt.get("subject")) != _required_text(cycle.get("evaluator_ref")):
            return False

        claims = receipt.get("claims")
        if not isinstance(claims, Mapping) or set(claims) != set(_CLAIM_FIELDS):
            return False
        for claim in _CLAIM_FIELDS:
            value = claims.get(claim)
            if type(value) is not bool or value is not cycle.get(claim):
                return False
        if (
            claims.get("verified_outcome") is not True
            or claims.get("evaluation_passed") is not True
            or claims.get("shadow_passed") is not True
            or claims.get("policy_review_passed") is not True
            or claims.get("synthetic_only") is not False
            or claims.get("independent_evaluator") is not True
        ):
            return False

        if _normalise_metrics(receipt.get("metrics")) != _normalise_metrics(cycle.get("metrics")):
            return False

        digests = receipt.get("artifact_digests")
        required_refs = {_required_text(cycle.get(field)) for field in _ARTIFACT_REF_FIELDS}
        if not isinstance(digests, Mapping) or set(digests) != required_refs:
            return False
        if any(
            not isinstance(digest, str) or not _SHA256_RE.fullmatch(digest)
            for digest in digests.values()
        ):
            return False

        issued_at = receipt.get("issued_at")
        expires_at = receipt.get("expires_at")
        if (
            isinstance(issued_at, bool) or not isinstance(issued_at, int)
            or isinstance(expires_at, bool) or not isinstance(expires_at, int)
        ):
            return False
        if expires_at <= issued_at or expires_at - issued_at > MAX_RECEIPT_LIFETIME_SECONDS:
            return False
        now = int(time.time()) if now_epoch is None else now_epoch
        if isinstance(now, bool) or not isinstance(now, int):
            return False
        if issued_at > now + CLOCK_SKEW_SECONDS:
            return False
        if now - issued_at > MAX_RECEIPT_AGE_SECONDS + CLOCK_SKEW_SECONDS:
            return False
        if now > expires_at + CLOCK_SKEW_SECONDS:
            return False

        signature = _decode_b64url(receipt.get("signature"), expected_bytes=64)
        public_key.verify(signature, canonical_receipt_bytes(receipt))
        return True
    except (InvalidSignature, KeyError, TypeError, ValueError, OverflowError):
        return False


def build_rsi_receipt_verifier_from_env() -> Callable[[Mapping[str, Any]], bool] | None:
    """Load public trust anchors; never accepts or loads a private signing key."""
    issuer = os.environ.get("EMPIRE_RSI_RECEIPT_ISSUER", "").strip()
    raw_keys = os.environ.get("EMPIRE_RSI_RECEIPT_PUBLIC_KEYS", "").strip()
    if not issuer and not raw_keys:
        return None
    if not issuer or not raw_keys or len(issuer) > 256:
        raise ValueError("rsi_receipt_trust_configuration_incomplete")
    try:
        parsed = json.loads(raw_keys)
    except json.JSONDecodeError as exc:
        raise ValueError("rsi_receipt_public_keys_invalid_json") from exc
    if not isinstance(parsed, dict) or not parsed or len(parsed) > 32:
        raise ValueError("rsi_receipt_public_keys_invalid")
    keys: dict[str, bytes] = {}
    for key_id, encoded in parsed.items():
        if not isinstance(key_id, str) or not _KEY_ID_RE.fullmatch(key_id):
            raise ValueError("rsi_receipt_key_id_invalid")
        keys[key_id] = _decode_b64url(encoded, expected_bytes=32)

    def verify(cycle: Mapping[str, Any]) -> bool:
        return verify_rsi_evidence_receipt(
            cycle,
            trusted_issuer=issuer,
            trusted_public_keys=keys,
        )

    return verify
