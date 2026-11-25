"""Evidence-first commercial usage/value metering.

Recovered concepts:
- evaluation per-score / outcome billing
- hourly intelligence retainers
- PPL / PPS / PPC
- hybrid upfront / backend

This module creates billable observations only. It does not charge, settle,
recognize revenue, or mutate production state.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from enum import Enum
from typing import Any, Callable, Mapping
from datetime import datetime, timezone


class UsageMode(str, Enum):
    EVALUATION_SCORE = "evaluation_score"
    EVALUATION_OUTCOME = "evaluation_outcome"
    HOURLY_INTELLIGENCE = "hourly_intelligence"
    PAY_PER_LEAD = "pay_per_lead"
    PAY_PER_APPOINTMENT = "pay_per_appointment"
    PAY_PER_CALL = "pay_per_call"
    HYBRID_UPFRONT = "hybrid_upfront"
    HYBRID_BACKEND = "hybrid_backend"
    API_REQUEST = "api_request"
    DATASET_QUERY = "dataset_query"
    MCP_TOOL_CALL = "mcp_tool_call"


UNIT_BY_MODE = {
    UsageMode.EVALUATION_SCORE: "evaluation",
    UsageMode.EVALUATION_OUTCOME: "verified_outcome",
    UsageMode.HOURLY_INTELLIGENCE: "hour",
    UsageMode.PAY_PER_LEAD: "verified_lead",
    UsageMode.PAY_PER_APPOINTMENT: "verified_appointment",
    UsageMode.PAY_PER_CALL: "verified_call",
    UsageMode.HYBRID_UPFRONT: "upfront_entitlement",
    UsageMode.HYBRID_BACKEND: "verified_backend_outcome",
    UsageMode.API_REQUEST: "completed_api_request",
    UsageMode.DATASET_QUERY: "completed_dataset_query",
    UsageMode.MCP_TOOL_CALL: "completed_mcp_tool_call",
}


MACHINE_USAGE_MODES = frozenset({UsageMode.API_REQUEST, UsageMode.DATASET_QUERY, UsageMode.MCP_TOOL_CALL})

@dataclass(frozen=True)
class CommercialTermsEvidence:
    verified: bool
    source: str | None
    reference: str | None
    verified_at: str | None
    unit_price_cents: int | None = None
    currency: str = "USD"
    settlement_asset: str = "USDT"
    settlement_chain: str = "BSC"

    def blockers(self) -> tuple[str, ...]:
        blockers: list[str] = []
        if not self.verified:
            blockers.append("commercial_terms_unverified")
        if not str(self.source or "").strip():
            blockers.append("commercial_terms_source_missing")
        if not str(self.reference or "").strip():
            blockers.append("commercial_terms_reference_missing")
        if not str(self.verified_at or "").strip():
            blockers.append("commercial_terms_verified_at_missing")
        if self.unit_price_cents is None:
            blockers.append("unit_price_unknown")
        elif self.unit_price_cents < 0:
            blockers.append("unit_price_invalid")
        return tuple(blockers)


@dataclass(frozen=True)
class BillableObservation:
    mode: UsageMode
    unit: str
    quantity: str
    observed_at: str
    evidence_refs: tuple[str, ...]
    terms_verified: bool
    billing_ready: bool
    commercial_terms_source: str | None
    commercial_terms_reference: str | None
    commercial_terms_verified_at: str | None
    unit_price_cents: int | None
    calculated_amount_cents: int | None
    currency: str
    settlement_asset: str
    settlement_chain: str
    blockers: tuple[str, ...]
    event_type: str = "billable_usage_observed"
    actual_revenue: bool = False
    charge_executed: bool = False
    payment_execution: bool = False
    settlement_execution: bool = False
    revenue_recognition: bool = False
    execution_authority: str = "none"
    mode_state: str = "OBSERVE"

    def as_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["mode"] = self.mode.value
        return data

    def to_commercial_event(self, **ids: Any) -> dict[str, Any]:
        allowed_ids = {
            "opportunity_id",
            "job_id",
            "fulfilment_order_id",
            "prospect_id",
            "entity_id",
            "buyer_id",
            "product_id",
        }
        unknown = set(ids) - allowed_ids
        if unknown:
            raise ValueError(
                "unsupported commercial event id(s): "
                + ", ".join(sorted(unknown))
            )
        return {
            "event_type": self.event_type,
            **{key: value for key, value in ids.items() if value},
            "channel": "usage_metering",
            "actor": "empire_commercial_meter",
            "amount_cents": self.calculated_amount_cents,
            "cost_cents": None,
            "margin_cents": None,
            "payload": self.as_dict(),
            "occurred_at": self.observed_at,
        }


def _quantity(value: int | float | str | Decimal) -> Decimal:
    try:
        quantity = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError("quantity must be numeric") from exc
    if not quantity.is_finite() or quantity <= 0:
        raise ValueError("quantity must be positive")
    return quantity


def build_billable_observation(
    *,
    mode: UsageMode | str,
    quantity: int | float | str | Decimal,
    observed_at: str,
    evidence_refs: tuple[str, ...] | list[str],
    terms: CommercialTermsEvidence,
) -> BillableObservation:
    usage_mode = UsageMode(mode)
    qty = _quantity(quantity)
    if usage_mode in MACHINE_USAGE_MODES and (isinstance(quantity, bool) or qty != qty.to_integral_value()):
        raise ValueError("machine usage quantity must be a whole count")
    observed = str(observed_at or "").strip()
    if not observed:
        raise ValueError("observed_at required")

    refs = tuple(
        dict.fromkeys(
            str(ref).strip()
            for ref in evidence_refs
            if str(ref).strip()
        )
    )
    if not refs:
        raise ValueError("billable observation requires evidence refs")

    blockers = list(terms.blockers())
    # Discovery responses, caller claims and arbitrary evidence references are
    # not verified consumption receipts. Keep machine units non-binding until
    # the existing authenticated receipt/entitlement owner is integrated.
    if usage_mode in MACHINE_USAGE_MODES:
        blockers.append("canonical_machine_completion_receipt_not_integrated")
    amount_cents: int | None = None
    billing_ready = not blockers

    if billing_ready and terms.unit_price_cents is not None:
        raw = qty * Decimal(terms.unit_price_cents)
        rounded = raw.quantize(Decimal("1"), rounding=ROUND_HALF_UP)
        amount_cents = int(rounded)

    return BillableObservation(
        mode=usage_mode,
        unit=UNIT_BY_MODE[usage_mode],
        quantity=format(qty.normalize(), "f"),
        observed_at=observed,
        evidence_refs=refs,
        terms_verified=terms.verified,
        billing_ready=billing_ready,
        commercial_terms_source=terms.source,
        commercial_terms_reference=terms.reference,
        commercial_terms_verified_at=terms.verified_at,
        unit_price_cents=terms.unit_price_cents,
        calculated_amount_cents=amount_cents,
        currency=str(terms.currency or "USD").upper(),
        settlement_asset=str(terms.settlement_asset or "USDT").upper(),
        settlement_chain=str(terms.settlement_chain or "BSC").upper(),
        blockers=tuple(blockers),
    )

@dataclass(frozen=True)
class MachineCompletionReview:
    tenant_id: str
    agent_id: str
    product_id: str
    mode: UsageMode
    verified_count: int | None
    receipt_refs: tuple[str, ...]
    blockers: tuple[str, ...]
    execution_authority: str = "none"
    billing_ready: bool = False
    charge_executed: bool = False
    actual_revenue: bool = False


def review_machine_completion_receipts(
    *, tenant_id: str, agent_id: str, product_id: str, mode: UsageMode | str,
    receipt_ids: tuple[str, ...],
    read_receipt: Callable[[str, str], Mapping[str, Any] | None] | None,
    now: datetime,
) -> MachineCompletionReview:
    """Internal owner-side review only. Never accept caller-supplied receipt bodies.

    The injected reader must be bound to the canonical tenant-scoped completion
    authority by the service owner. No production reader or billing is enabled.
    """
    usage_mode = UsageMode(mode)
    if usage_mode not in MACHINE_USAGE_MODES:
        raise ValueError("machine usage mode required")
    if not all(isinstance(x, str) and x.strip() for x in (tenant_id, agent_id, product_id)):
        raise ValueError("tenant, agent and product required")
    if now.tzinfo is None:
        raise ValueError("timezone-aware clock required")
    blockers = []
    refs = []
    if not receipt_ids or len(receipt_ids) > 100 or any(not isinstance(x, str) or not x.strip() or len(x) > 200 for x in receipt_ids):
        blockers.append("invalid_receipt_batch")
    elif len(set(receipt_ids)) != len(receipt_ids):
        blockers.append("duplicate_receipt_ids")
    elif read_receipt is None:
        blockers.append("canonical_completion_reader_unavailable")
    else:
        for rid in receipt_ids:
            try:
                row = read_receipt(tenant_id, rid)
                if not isinstance(row, Mapping):
                    raise ValueError("receipt unavailable")
                if (row.get("receipt_id") != rid or row.get("tenant_id") != tenant_id
                        or row.get("agent_id") != agent_id or row.get("product_id") != product_id
                        or row.get("mode") != usage_mode.value):
                    raise ValueError("receipt binding mismatch")
                if (row.get("identity_verified") is not True
                        or row.get("entitlement_verified") is not True
                        or row.get("tenant_isolation_verified") is not True
                        or row.get("completed") is not True
                        or row.get("synthetic") is not False
                        or row.get("discovery_only") is not False
                        or row.get("execution_authority") != "none"
                        or row.get("units") != 1 or type(row.get("units")) is not int):
                    raise ValueError("receipt not admissible")
                at = datetime.fromisoformat(row["completed_at"].replace("Z", "+00:00"))
                if at.tzinfo is None or not 0 <= (now - at).total_seconds() <= 86400:
                    raise ValueError("receipt timestamp not fresh")
                ref = row.get("completion_evidence_ref")
                if not isinstance(ref, str) or not ref.strip() or ref in refs:
                    raise ValueError("completion evidence missing or repeated")
                refs.append(ref)
            except Exception:
                blockers.append("completion_receipt_not_verified")
                break
    return MachineCompletionReview(
        tenant_id, agent_id, product_id, usage_mode,
        None if blockers else len(refs), () if blockers else tuple(refs),
        tuple(blockers),
    )
