from __future__ import annotations

import base64

import pytest
import time
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

from empire_os.rsi_evidence_receipts import (
    RECEIPT_AUDIENCE,
    SCHEMA_VERSION,
    build_rsi_receipt_verifier_from_env,
    sign_rsi_evidence_receipt,
    verify_rsi_evidence_receipt,
)


ISSUER = "empire.rsi.independent-evaluator"
KEY_ID = "rsi-evaluator-2026-01"


def _cycle():
    return {
        "cycle_id": "cycle-001",
        "objective": "Improve audio scene understanding",
        "baseline_ref": "artifact:baseline",
        "candidate_ref": "artifact:candidate",
        "experiment_ref": "experiment:001",
        "outcome_ref": "outcome:001",
        "evaluation_ref": "evaluation:001",
        "shadow_ref": "shadow:001",
        "policy_review_ref": "policy:001",
        "evaluator_ref": "evaluator:independent",
        "candidate_scope": "adapter_candidate",
        "verified_outcome": True,
        "evaluation_passed": True,
        "shadow_passed": True,
        "policy_review_passed": True,
        "synthetic_only": False,
        "independent_evaluator": True,
        "metrics": {
            "quality": {
                "baseline": 0.6,
                "candidate": 0.7,
                "direction": "higher",
            }
        },
    }


def _signed_cycle(now=1000):
    cycle = _cycle()
    private_key = Ed25519PrivateKey.generate()
    public_bytes = private_key.public_key().public_bytes(
        Encoding.Raw,
        PublicFormat.Raw,
    )
    payload = {
        "schema_version": SCHEMA_VERSION,
        "issuer": ISSUER,
        "subject": cycle["evaluator_ref"],
        "key_id": KEY_ID,
        "audience": RECEIPT_AUDIENCE,
        "issued_at": now,
        "expires_at": now + 600,
        **{key: cycle[key] for key in (
            "cycle_id", "objective", "baseline_ref", "candidate_ref",
            "experiment_ref", "outcome_ref", "evaluation_ref", "shadow_ref",
            "policy_review_ref", "evaluator_ref", "candidate_scope",
        )},
        "claims": {key: cycle[key] for key in (
            "verified_outcome", "evaluation_passed", "shadow_passed",
            "policy_review_passed", "synthetic_only", "independent_evaluator",
        )},
        "metrics": cycle["metrics"],
        "artifact_digests": {
            cycle[key]: "a" * 64 for key in (
                "baseline_ref", "candidate_ref", "experiment_ref",
                "outcome_ref", "evaluation_ref", "shadow_ref",
                "policy_review_ref",
            )
        },
    }
    cycle["evidence_receipt"] = sign_rsi_evidence_receipt(payload, private_key)
    return cycle, public_bytes, private_key


def test_verifies_signed_receipt_bound_to_exact_cycle():
    cycle, public_key, _ = _signed_cycle()
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is True


def test_rejects_missing_receipt():
    assert verify_rsi_evidence_receipt(
        _cycle(),
        trusted_issuer=ISSUER,
        trusted_public_keys={},
        now_epoch=1100,
    ) is False


def test_rejects_tampered_signature():
    cycle, public_key, _ = _signed_cycle()
    cycle["evidence_receipt"]["signature"] = "A" * 86
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is False


def test_rejects_cycle_reference_mismatch_even_with_valid_signature():
    cycle, public_key, _ = _signed_cycle()
    cycle["candidate_ref"] = "artifact:substituted"
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is False


def test_rejects_metric_mismatch_even_with_valid_signature():
    cycle, public_key, _ = _signed_cycle()
    cycle["metrics"]["quality"]["candidate"] = 0.65
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is False


def test_rejects_receipt_signed_by_untrusted_key():
    cycle, _, _ = _signed_cycle()
    other = Ed25519PrivateKey.generate().public_key().public_bytes(
        Encoding.Raw,
        PublicFormat.Raw,
    )
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: other},
        now_epoch=1100,
    ) is False


@pytest.mark.parametrize("now", [1999, 3000])
def test_rejects_future_or_expired_receipt(now):
    cycle, public_key, _ = _signed_cycle(now=1000)
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=now,
    ) is False


def test_rejects_synthetic_only_or_non_independent_claims():
    cycle, public_key, private_key = _signed_cycle()
    payload = dict(cycle["evidence_receipt"])
    payload.pop("signature")
    payload["claims"] = dict(payload["claims"], synthetic_only=True)
    cycle["evidence_receipt"] = sign_rsi_evidence_receipt(payload, private_key)
    cycle["synthetic_only"] = True
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is False


def test_rejects_missing_artifact_digest():
    cycle, public_key, private_key = _signed_cycle()
    payload = dict(cycle["evidence_receipt"])
    payload.pop("signature")
    payload["artifact_digests"] = {"artifact:baseline": "a" * 64}
    cycle["evidence_receipt"] = sign_rsi_evidence_receipt(payload, private_key)
    assert verify_rsi_evidence_receipt(
        cycle,
        trusted_issuer=ISSUER,
        trusted_public_keys={KEY_ID: public_key},
        now_epoch=1100,
    ) is False


def test_env_factory_is_disabled_without_trust_configuration(monkeypatch):
    monkeypatch.delenv("EMPIRE_RSI_RECEIPT_ISSUER", raising=False)
    monkeypatch.delenv("EMPIRE_RSI_RECEIPT_PUBLIC_KEYS", raising=False)
    assert build_rsi_receipt_verifier_from_env() is None


def test_env_factory_rejects_partial_trust_configuration(monkeypatch):
    monkeypatch.setenv("EMPIRE_RSI_RECEIPT_ISSUER", ISSUER)
    monkeypatch.delenv("EMPIRE_RSI_RECEIPT_PUBLIC_KEYS", raising=False)
    with pytest.raises(ValueError, match="incomplete"):
        build_rsi_receipt_verifier_from_env()


def test_env_factory_loads_public_key_and_verifies_receipt(monkeypatch):
    cycle, public_key, _ = _signed_cycle(now=int(time.time()))
    encoded = base64.urlsafe_b64encode(public_key).rstrip(b"=").decode("ascii")
    monkeypatch.setenv("EMPIRE_RSI_RECEIPT_ISSUER", ISSUER)
    monkeypatch.setenv(
        "EMPIRE_RSI_RECEIPT_PUBLIC_KEYS",
        __import__("json").dumps({KEY_ID: encoded}),
    )
    verifier = build_rsi_receipt_verifier_from_env()
    assert callable(verifier)
    assert verifier(cycle) is True


def test_env_factory_rejects_invalid_public_key(monkeypatch):
    monkeypatch.setenv("EMPIRE_RSI_RECEIPT_ISSUER", ISSUER)
    monkeypatch.setenv("EMPIRE_RSI_RECEIPT_PUBLIC_KEYS", '{"bad":"not-a-key"}')
    with pytest.raises(ValueError):
        build_rsi_receipt_verifier_from_env()
