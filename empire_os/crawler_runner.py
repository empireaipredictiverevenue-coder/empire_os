"""Empire OS v3 — canonical lead-source crawler.

Runs registered REAL lead sources and materializes each LeadCandidate into
the canonical prospect inventory.

Canonical path:
    LeadCandidate
      -> prepare_candidate
      -> lookup_existing_prospect
      -> materialize_prospect
      -> ingest_prospect_atomic RPC

NO FALLBACK:
  - /v1/leads/direct is not used for canonical identity;
  - lane_leads is not written by this crawler;
  - if canonical ingest is unavailable, the candidate fails closed.

Designed for autonomous execution or one-off CLI runs.
"""

import argparse
import json
import os
import signal
import sys
import time
import traceback
import uuid
from pathlib import Path

from empire_os.candidate_quality import (
    assess_candidate,
    enforce_candidate_quality,
)
from empire_os.crawler_data_repository import CrawlerProspectRepository
from empire_os.lead_sources import list_sources, _import_sources
from empire_os.prospect_ingest import (
    lookup_existing_prospect,
    materialize_prospect,
    prepare_candidate,
)
from empire_os.signal_inbox import enqueue_signal, enqueue_signals_batch
from empire_os.runtime_env import load_runtime_env
from empire_os.geo_registry import acquisition_markets

REPO_ROOT = Path(
    os.environ.get(
        "EMPIRE_REPO_ROOT",
        str(Path(__file__).resolve().parents[1]),
    )
).resolve()

LOG_PATH = Path(
    os.environ.get(
        "CRAWLER_LOG_PATH",
        str(REPO_ROOT / "runtime/feedback/crawler_runs.jsonl"),
    )
)

MAX_RUN_SEC = int(os.environ.get("CRAWLER_TIMEOUT", "1800"))
CURRENT_RUN_ID: str | None = None


def _die_on_hang(signum, frame):
    log("FATAL", f"crawler exceeded {MAX_RUN_SEC}s global timeout")
    sys.exit(124)


def _canonical_backend_for_run() -> str:
    runtime_env = load_runtime_env("/etc/empire_os.env")
    return str(runtime_env.get("EMPIRE_DATA_BACKEND") or "empiredb").strip().casefold()


def log(level, msg, **fields):
    event = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "level": level,
        "msg": msg,
        **fields,
    }
    if CURRENT_RUN_ID:
        event["run_id"] = CURRENT_RUN_ID
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a") as fh:
        fh.write(json.dumps(event, default=str) + "\n")
    print(json.dumps(event, default=str))


def ingest_candidate(
    candidate,
    *,
    reader=None,
    writer=None,
    repository=None,
) -> dict:
    """Run one candidate through conservative canonical acquisition."""
    quality = enforce_candidate_quality(candidate)
    prepared = prepare_candidate(candidate)
    prepared.setdefault("evidence", {})["quality"] = quality.to_evidence()

    if reader is not None or writer is not None:
        if reader is None or writer is None:
            raise ValueError("reader and writer must be provided together")
        lookup = lookup_existing_prospect(prepared, reader)
        return materialize_prospect(prepared, lookup, writer)

    store = repository or CrawlerProspectRepository.from_environment()
    lookup = store.lookup_existing(prepared)
    return materialize_prospect(prepared, lookup, store.ingest_atomic)


def _required_env_available(src) -> bool:
    if not src.requires:
        return True

    # Prefer already-exported environment variables.
    missing = [name for name in src.requires if not os.environ.get(name)]
    if not missing:
        return True

    # Live host/service configuration.
    env_path = Path(os.environ.get("EMPIRE_ENV_PATH", "/etc/empire_os.env"))
    try:
        content = env_path.read_text()
    except (OSError, PermissionError):
        return False

    for name in missing:
        found = False
        for line in content.splitlines():
            if line.startswith(name + "=") and line.split("=", 1)[1].strip():
                found = True
                break
        if not found:
            return False
    return True


def run_source_safe(src, metro, dry_run, max_candidates=None, niche=None):
    """Run one real source with candidate-level failure isolation."""
    if src.tier != "real":
        log("SKIP", "source_not_real", source=src.name, tier=src.tier)
        return 0, 0, 0

    if not _required_env_available(src):
        log(
            "SKIP",
            "missing_required_env",
            source=src.name,
            requires=src.requires,
        )
        return 0, 0, 0

    if src.name == "permits_dobnow":
        # The separate NYC DOB NOW filing namespace is always signals-only.
        # Bounded durable keyset data is committed ONLY after a complete,
        # count-reconciled official issuance-day partition.  A live flag
        # controls the *existing* crawler; no new scheduler is installed.
        if os.getenv("EMPIRE_DOBNOW_PERMIT_SOURCE_ENABLED") != "1":
            log("SKIP", "dobnow_explicit_enable_flag_off", source=src.name)
            return 0, 0, 0
        if (metro not in (None, "NYC") or
                (niche and niche != "general_contractor") or
                max_candidates is not None):
            log("SKIP", "dobnow_bounded_keyset_cannot_meet_requested_filter",
                source=src.name)
            return 0, 0, 0
        try:
            from empire_os.dobnow_incremental import (
                next_unfinished_day, observe_one_day,
            )
            root=Path("/srv/empire_os")
            day=next_unfinished_day(root=root)
            if day is None:
                log("INFO", "dobnow_date_partitions_fresh", source=src.name)
                return 0, 0, 0
            review=observe_one_day(day,root=root,commit=not dry_run)
            accepted=(int(review.get("verified_events_staged") or 0)
                      if review.get("source_completed_and_committed") is True
                      else 0)
            candidates=int(review.get("source_rows_this_run") or 0)
            log("INFO", "dobnow_daily_coverage_review",
                day=day, source=src.name,
                status=review["status"],
                source_rows=candidates,
                data_only_events_committed=accepted,
                execution_authority="none",
                inbound_only=True,
                outbound=False)
            return candidates, accepted, 0
        except Exception as exc:
            log("ERROR", "dobnow_daily_cursor_fail_closed",
                source=src.name,error_type=type(exc).__name__)
            return 0, 0, 1

    log("INFO", "source_run_start", source=src.name)
    candidates = accepted = errors = 0
    pending_dobnow_signals = []

    try:
        iterator = src.run_fn(metro=metro)
        for cand in iterator:
            if niche and str(cand.niche or "").strip().casefold() != niche.casefold():
                continue
            if max_candidates is not None and candidates >= max_candidates:
                break
            candidates += 1

            quality = assess_candidate(cand)
            if not quality.accepted:
                if quality.source_role == "signal":
                    if dry_run:
                        log(
                            "DRYRUN", "signal_candidate", source=cand.source,
                            source_role=quality.source_role,
                            entity_kind=quality.entity_kind,
                        )
                        continue
                    if (src.name == "permits_dobnow"
                            and cand.source == "permits_nyc_dobnow"):
                        # Defer only this bounded official data source until one
                        # locked commit, not one full-inbox rewrite per event.
                        pending_dobnow_signals.append((cand, quality))
                        continue
                    signal = enqueue_signal(cand, quality=quality)
                    accepted += 1
                    log(
                        "SIGNAL",
                        "signal_queued",
                        source=cand.source,
                        niche=cand.niche,
                        metro=cand.metro,
                        name=cand.name[:40],
                        signal_id=signal.get("signal_id"),
                        decision=signal.get("decision"),
                        quality_confidence=quality.confidence,
                        entity_kind=quality.entity_kind,
                        source_role=quality.source_role,
                        country_code=((signal.get("locale") or {}).get("country_code")),
                        language_code=((signal.get("locale") or {}).get("language_code")),
                        timezone=((signal.get("locale") or {}).get("timezone")),
                    )
                    continue
                log(
                    "SKIP",
                    "candidate_quality_rejected",
                    source=cand.source,
                    niche=cand.niche,
                    metro=cand.metro,
                    name=cand.name[:40],
                    reason_codes=list(quality.reason_codes),
                    quality_confidence=quality.confidence,
                    entity_kind=quality.entity_kind,
                    source_role=quality.source_role,
                )
                continue

            if dry_run:
                log(
                    "DRYRUN",
                    "candidate",
                    source=cand.source,
                    niche=cand.niche,
                    metro=cand.metro,
                    name=cand.name[:40],
                    quality_confidence=quality.confidence,
                    entity_kind=quality.entity_kind,
                )
                continue

            try:
                result = ingest_candidate(cand)
            except Exception as exc:
                # Fail closed: never fall back to legacy /v1/leads/direct.
                errors += 1
                log(
                    "ERROR",
                    "canonical_ingest_failed",
                    source=cand.source,
                    name=cand.name[:40],
                    error=str(exc)[:500],
                )
                continue

            decision = str(result.get("decision") or "unknown")

            if decision == "ambiguous":
                log(
                    "SKIP",
                    "canonical_identity_ambiguous",
                    source=cand.source,
                    name=cand.name[:40],
                    reason=result.get("reason"),
                )
                continue

            accepted += 1
            prospect = result.get("prospect")
            prospect_id = (
                prospect.get("id")
                if isinstance(prospect, dict)
                else result.get("prospect_id")
            )
            locale = (
                (prepare_candidate(cand).get("evidence") or {}).get("locale")
                or {}
            )
            event = (
                "prospect_acquired"
                if decision == "created"
                else "prospect_matched"
            )
            log(
                "CANONICAL",
                event,
                source=cand.source,
                name=cand.name[:40],
                decision=decision,
                prospect_id=prospect_id,
                country_code=locale.get("country_code"),
                language_code=locale.get("language_code"),
                timezone=locale.get("timezone"),
            )

    except Exception as exc:
        errors += 1
        log(
            "ERROR",
            "source_crashed",
            source=src.name,
            error=str(exc),
            tb=traceback.format_exc()[-200:],
        )

    if pending_dobnow_signals and errors == 0:
        try:
            results = enqueue_signals_batch(
                [c for c, _ in pending_dobnow_signals],
                qualities=[q for _, q in pending_dobnow_signals],
            )
            accepted += len(results)
            from collections import Counter
            decisions = Counter(r["decision"] for r in results)
            log("SIGNAL", "dobnow_bounded_batch_queued",
                source="permits_nyc_dobnow",
                queued=len(results),
                created=decisions["created"],
                matched=decisions["matched"],
                updated_source_event=decisions["updated_source_event"],
                consumer_contacts_exported=False,
                authority="none")
        except Exception as exc:
            errors += 1
            log("ERROR", "dobnow_batch_atomic_commit_failed",
                source="permits_nyc_dobnow",
                error_type=type(exc).__name__)

    log(
        "INFO",
        "source_run_done",
        source=src.name,
        candidates=candidates,
        accepted=accepted,
        errors=errors,
    )
    return candidates, accepted, errors


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--metro", default=None, help="Filter sources to one metro")
    parser.add_argument(
        "--country",
        default=None,
        help="Run across all enabled acquisition markets for one ISO country code",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Observe candidates without writing prospects or queuing signals",
    )
    parser.add_argument("--source", default=None, help="Run one source by name")
    parser.add_argument(
        "--niche",
        default=None,
        help="Keep only candidates matching this canonical niche",
    )
    parser.add_argument(
        "--max-candidates",
        type=int,
        default=None,
        help="Stop after discovering at most N candidates across the run",
    )
    args = parser.parse_args()

    if args.max_candidates is not None and args.max_candidates < 1:
        parser.error("--max-candidates must be >= 1")
    if args.metro and args.country:
        parser.error("--metro and --country are mutually exclusive")

    global CURRENT_RUN_ID
    CURRENT_RUN_ID = uuid.uuid4().hex
    signal.signal(signal.SIGALRM, _die_on_hang)
    signal.alarm(MAX_RUN_SEC)
    canonical_backend = _canonical_backend_for_run()

    log(
        "INFO",
        "crawler_run_start",
        metro=args.metro,
        dry_run=args.dry_run,
        source=args.source,
        max_candidates=args.max_candidates,
        canonical_store="canonical_data_gateway",
        canonical_backend=canonical_backend,
        timeout_s=MAX_RUN_SEC,
    )

    candidates_total = accepted_total = errored_total = 0
    sources_ok = sources_err = 0

    _import_sources()

    if args.source:
        from empire_os.lead_sources import _REGISTRY
        sources = [_REGISTRY[args.source]] if args.source in _REGISTRY else []
    else:
        sources = list_sources()

    remaining = args.max_candidates

    if args.country:
        target_metros = [
            market.metro
            for market in acquisition_markets(countries=[args.country])
        ]
        if not target_metros:
            parser.error(f"no enabled acquisition markets for country {args.country}")
    else:
        target_metros = [args.metro]

    for src in sources:
        if remaining is not None and remaining <= 0:
            break

        for target_metro in target_metros:
            if remaining is not None and remaining <= 0:
                break

            c, accepted, errors = run_source_safe(
                src,
                target_metro,
                args.dry_run,
                max_candidates=remaining,
                niche=args.niche,
            )
            candidates_total += c

            if remaining is not None:
                remaining -= c
            accepted_total += accepted
            errored_total += errors
            if errors:
                sources_err += 1
            else:
                sources_ok += 1

    signal.alarm(0)

    log(
        "INFO",
        "crawler_run_done",
        candidates=candidates_total,
        accepted=accepted_total,
        errors=errored_total,
        sources_ok=sources_ok,
        sources_err=sources_err,
    )
    if errored_total > 0 and accepted_total == 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
