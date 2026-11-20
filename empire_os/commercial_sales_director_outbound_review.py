"""Verify canonical, exact-copy Sales Director approval for existing Outbound Governor.

Advisory casebook output and caller-supplied flags are never send authority.
Only the governor worker's separately scoped EmpireDB read is passed here.
The DB claim transaction independently repeats the check before a real send.
"""
from __future__ import annotations

from datetime import datetime, timezone
from hashlib import sha256
from typing import Any, Mapping


def sales_director_copy_digest(*, intent_id: str, recipient: str, subject: str, body: str) -> str:
    parts = (intent_id, recipient.strip().lower(), subject, body)
    if any(not isinstance(value, str) or not value for value in parts):
        raise ValueError("exact outbound identity and copy required")
    encoded = "".join(f"{len(value)}:{value}" for value in parts).encode("utf-8")
    return sha256(encoded).hexdigest()


def _clock(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        stamp = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return stamp.astimezone(timezone.utc) if stamp.utcoffset() is not None else None


def director_review_verified(
    review: Mapping[str, Any],
    proof: Mapping[str, Any] | None,
    *,
    now: datetime,
) -> bool:
    if not isinstance(proof, Mapping) or not isinstance(now, datetime) or now.utcoffset() is None:
        return False
    if (
        proof.get("source") != "empiredb_sales_director_review_v1"
        or proof.get("verdict") != "approved"
        or proof.get("reviewer_role") != "empire_sales_director_reviewer"
        or proof.get("copy_current") is not True
        or str(proof.get("intent_id") or "") != str(review.get("intent_id") or "")
    ):
        return False
    reviewed_at = _clock(proof.get("reviewed_at"))
    expires_at = _clock(proof.get("expires_at"))
    if not reviewed_at or not expires_at or reviewed_at > now or expires_at <= now:
        return False
    # Founder confirmation follows the Director's specific copy review.
    if str(review.get("status") or "") == "approved":
        approved_at = _clock(review.get("approved_at"))
        if (not approved_at or approved_at < reviewed_at
                or not str(review.get("approved_by") or "").strip()):
            return False
    try:
        expected = sales_director_copy_digest(
            intent_id=str(review.get("intent_id") or ""),
            recipient=str(review.get("recipient") or ""),
            subject=str(review.get("subject") or ""),
            body=str(review.get("body_text") or ""),
        )
    except ValueError:
        return False
    return proof.get("copy_digest") == expected
