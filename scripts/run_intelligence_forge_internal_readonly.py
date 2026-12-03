"""Bounded internal observer: python -B -m scripts.run_intelligence_forge_internal_readonly.

stdout is one complete capsule; stderr contains safe codes only. Exit 0 means
source-bound research compiled, never predictive validation or release approval.
Exit 3 means source/Cloud HOLD or degradation; 2 means invalid input/read failure.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

# Also support direct script execution without requiring PYTHONPATH.
sys.dont_write_bytecode = True
if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from empire_os.data_brokerage_enterprise_packaging import VIEWS
from empire_os.intelligence_forge_capsule import (
    compile_fabric_research_readback, compile_foundry_capsule,
    compile_verified_group_counts, verify_capsule_receipt,
)
from empire_os.intelligence_forge_predictive_adapter import _safe_path, VIEW
from empire_os.predictive_cloud_fabric import (
    ExecutionAuthority, PredictiveCloudFabricContext, TenantContextSource,
)
from scripts.verify_intelligence_forge_original_readonly_20261122 import (
    ORIGINAL_ROOT, ORIGINAL_DATA_ROOT,
)


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        raise ValueError("INVALID_ARGUMENTS")


def _read(relative: str):
    path = _safe_path(ORIGINAL_ROOT, Path(relative))
    if path.stat().st_size > 5_000_000:
        raise ValueError("RECEIPT_OVERSIZE")
    return json.loads(path.read_text())


def main(argv=None) -> int:
    parser = _Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--view", required=True, choices=sorted(VIEWS))
    parser.add_argument("--question", required=True)
    parser.add_argument("--group-counts", action="store_true")
    parser.add_argument("--fabric-readback", action="store_true")
    try:
        args = parser.parse_args(argv)
        question = args.question.strip()
        if not 10 <= len(question) <= 500 or not all(c.isprintable() for c in question):
            raise ValueError("INVALID_QUESTION")
        context = PredictiveCloudFabricContext(
            trace_id="intelligence-forge-internal-cli", tenant_id="empire_internal",
            tenant_source=TenantContextSource.SYSTEM, authority=ExecutionAuthority.OBSERVE,
        )
        now = datetime.now(timezone.utc)
        capsule = compile_foundry_capsule(
            context=context,
            question=question, view_name=args.view,
            views_state=_read("runtime/data_brokerage/enterprise_product_views_latest.json"),
            dataset_root=ORIGINAL_DATA_ROOT,
            predictive_cloud_status=_read("runtime/predictive_cloud/status_latest.json"),
            now=now, predictive_root=ORIGINAL_ROOT,
        )
        if not verify_capsule_receipt(capsule):
            raise ValueError("INVALID_CAPSULE")
        if args.group_counts or args.fabric_readback:
            capsule = compile_verified_group_counts(capsule, dataset_root=ORIGINAL_DATA_ROOT)
        if args.fabric_readback:
            capsule = compile_fabric_research_readback(
                capsule, context=context, dataset_root=ORIGINAL_DATA_ROOT, now=now)
        expected_proof_holds = {
            "NO_ORIGINAL_FORECAST_ROUTE_FOR_CAPSULE_SOURCE", "NO_ORIGINAL_OUTCOME_RECEIPT",
            "ORIGINAL_MODEL_INVOCATION_NOT_ATTESTED",
            "INDEPENDENT_PROSPECTIVE_CUSTODY_NOT_ATTESTED",
            "RESEARCH_SCORES_NOT_VALIDATED_PRODUCTION_FORECASTS",
        }
        held = (
            bool(set(capsule["predictive_evidence"]["hold_reasons"]) - expected_proof_holds)
            or
            capsule["ground_truth"]["status"] != "SOURCE_BYTES_VERIFIED_RESEARCH_ONLY"
            or capsule["predictive_cloud"]["runtime_status"] != "STATUS_READABLE_NO_MODEL_VALIDATION"
            or (args.view == VIEW and
                capsule["predictive_evidence"]["states"]["SOURCE_VERIFIED"] != "VERIFIED")
        )
        output = json.dumps(capsule, sort_keys=True, allow_nan=False)
    except Exception:
        # Never echo malformed arguments, private receipt contents, or exception text.
        print("FORGE_INPUT_OR_EVIDENCE_ERROR", file=sys.stderr)
        return 2
    print(output)
    if held:
        print("FORGE_SOURCE_OR_CLOUD_HOLD", file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
