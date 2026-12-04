"""Bridge canonical Opportunity Research into Media OS research packs.

Opportunity Research search results are evidence candidates, not verified
facts. This bridge creates source-bearing, claimless Media research packs that
must pass a later claim-verification step before factual scripting.
"""
from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Mapping

from empire_os.media_research_pack import (
    MediaResearchPack,
    MediaResearchSource,
)
from empire_os.media_last30days_cycle import read_and_refresh_last30days
from empire_os.media_last30days_merge import merge_last30days_reports
from empire_os.media_last30days_handoff import refresh_research_handoff
from empire_os.gods_eye_nws_refresh import refresh_official_nws_coverage


OPPORTUNITY_RESEARCH = Path(
    "runtime/opportunity_radar/research_latest.json"
)
OUTPUT = Path(
    "runtime/media_os/input/research_pack_candidates.json"
)


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def _clean(value: Any) -> str:
    return " ".join(str(value or "").strip().split())


def _stable_id(prefix: str, value: str) -> str:
    digest = hashlib.sha256(value.encode("utf-8")).hexdigest()[:16]
    return f"{prefix}:{digest}"


def _source_ref(opportunity_key: str, url: str) -> str:
    return _stable_id(
        "media-research-source",
        f"{opportunity_key}|{url}",
    )


def build_media_research_candidates(
    research: Mapping[str, Any] | None,
) -> dict[str, Any]:
    if not isinstance(research, Mapping):
        return {
            "schema_version": "empire.media.research_candidates.v1",
            "mode": "OBSERVE",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "source_available": False,
            "candidate_count": 0,
            "source_observation_count": 0,
            "verified_claim_count": 0,
            "script_ready_count": 0,
            "candidates": [],
            "search_observations_are_verified_facts": False,
            "automatic_script_generation_authorized": False,
            "public_publish_authorized": False,
            "actual_revenue": False,
            "execution_authority": "none",
        }

    generated_at = (
        _clean(research.get("generated_at"))
        or datetime.now(timezone.utc).isoformat()
    )
    actions = (
        research.get("actions")
        if isinstance(research.get("actions"), list)
        else []
    )

    candidates = []
    source_observation_count = 0

    for raw in actions:
        if not isinstance(raw, Mapping):
            continue
        key = _clean(raw.get("opportunity_key"))
        title = _clean(raw.get("title"))
        if not key or not title:
            continue

        sources = []
        snippets = []
        seen_urls: set[str] = set()

        for observation in raw.get("observations") or []:
            if not isinstance(observation, Mapping):
                continue
            if observation.get("observation_type") != "public_search_result":
                continue
            url = _clean(observation.get("url"))
            if not url or url in seen_urls:
                continue
            seen_urls.add(url)
            source_observation_count += 1

            source_ref = _source_ref(key, url)
            sources.append(
                MediaResearchSource(
                    source_ref=source_ref,
                    source_type="public_search_result",
                    observed_at=generated_at,
                    lineage_ref=url,
                    rights_state="RESEARCH_REFERENCE_ONLY",
                )
            )
            snippet = _clean(observation.get("snippet"))
            if snippet:
                snippets.append({
                    "source_ref": source_ref,
                    "snippet": snippet,
                    "verified_fact": False,
                })

        if not sources:
            continue

        pack = MediaResearchPack(
            research_id=_stable_id("media-research", key),
            topic=title,
            thesis=(
                "Research objective: verify the observed evidence and "
                f"implications around {title}."
            ),
            audience="founders and operators",
            sources=tuple(sources),
            claims=(),
            examples=(),
            counterarguments=(),
            screenshot_refs=(),
            product_evidence_refs=(),
            empire_data_refs=(f"opportunity_radar:{key}",),
            uncertainty=(
                "Public search observations are evidence candidates, not "
                "verified factual claims.",
                "Demand, buyer intent, causal impact and revenue remain "
                "unknown unless supported by separate canonical evidence.",
            ),
            generated_at=generated_at,
        ).as_dict()

        pack.update({
            "opportunity_key": key,
            "opportunity_class": raw.get("opportunity_class"),
            "planned_query_count": raw.get("planned_query_count"),
            "query_count": len(raw.get("queries") or []),
            "queries": list(raw.get("queries") or []),
            "source_observation_count": len(sources),
            "source_snippets": snippets,
            "verified_claim_count": 0,
            "claim_verification_required": True,
            "script_ready": False,
            "source_observations_are_verified_facts": False,
            "automatic_script_generation_authorized": False,
            "execution_authority": "none",
        })
        candidates.append(pack)

    return {
        "schema_version": "empire.media.research_candidates.v1",
        "mode": "OBSERVE",
        "generated_at": generated_at,
        "source_available": True,
        "candidate_count": len(candidates),
        "source_observation_count": source_observation_count,
        "verified_claim_count": 0,
        "script_ready_count": 0,
        "candidates": candidates,
        "search_observations_are_verified_facts": False,
        "automatic_script_generation_authorized": False,
        "public_publish_authorized": False,
        "actual_revenue": False,
        "execution_authority": "none",
    }


# Fixed, previously reviewed owner evidence; search validates its own parents.
_CAPTURED_ROOT = Path("/srv/empire_os/runtime/predictive_cloud/commercial_source_candidates_private")
_CAPTURED_FILES = {
    "commercial_hypotheses_3791dba17eb0a6718b31.json": "3791dba17eb0a6718b318edce758578cfab3760800edb9c076e451b5d6516045",
    "knowledge_consumer_readback_ad45b8756a4f7557b06b.json": "ad45b8756a4f7557b06b8a678a9f7bb192d657b0fff88f085afd6f0ef0b41f6b",
}
_CAPTURED_QUERIES = ("intent modifiers", "data backed articles", "narrow utility",
                     "fragmented information", "payable action", "prompt collection")


def _pinned_captured_packs() -> list[dict[str, Any]]:
    import os
    import stat

    documents = []
    for name, digest in _CAPTURED_FILES.items():
        if any(part.is_symlink() for part in (_CAPTURED_ROOT, *_CAPTURED_ROOT.parents)):
            raise ValueError("symlinked evidence directory")
        fd = os.open(_CAPTURED_ROOT / name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= 1_000_000:
                raise ValueError("invalid evidence file")
            with os.fdopen(fd, "rb", closefd=False) as stream:
                data = stream.read(1_000_001)
        finally:
            os.close(fd)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("evidence bytes changed")
        documents.append(json.loads(data))
    hypotheses, readback = documents
    links, packs, rows = readback["hypothesis_links"], readback["packs"], hypotheses["proposed_hypotheses"]
    if len(links) != 6 or len(packs) != 6 or len(rows) != 6:
        raise ValueError("incomplete captured research")
    if (readback.get("scope") != "company_internal_research_only"
            or readback.get("execution_authority") != "none"
            or readback.get("parent_hypotheses_sha256") != next(iter(_CAPTURED_FILES.values()))
            or hypotheses.get("source_rights_verified") is not False
            or hypotheses.get("production_admission") is not False):
        raise ValueError("unsafe captured evidence")
    result = []
    for index in range(6):
        ident = f"MC-{index + 1:02d}"
        link, pack, hypothesis = links[index], packs[index], rows[index]
        if (link["hypothesis"] != ident or hypothesis["id"] != ident
                or pack["research_id"] != f"captured-research:{ident}"
                or link["source_url"] != hypothesis["source_url"]):
            raise ValueError("captured research linkage mismatch")
        if (link["status"] != "HYPOTHESIS_DEFINED_NOT_EXECUTED"
                or hypothesis["status"] != link["status"]
                or pack.get("claims") != [] or pack.get("execution_authority") != "none"
                or pack.get("public_publish_authorized") is not False
                or pack.get("actual_revenue") is not False
                or len(pack["sources"]) != 1
                or pack["sources"][0]["source_ref"] != link["intake_ref"]
                or pack["sources"][0]["rights_state"] != "UNVERIFIED_RESEARCH_REFERENCE_ONLY"):
            raise ValueError("unsafe captured pack")
        pack = dict(pack)
        pack["sources"] = [*pack["sources"], MediaResearchSource(
            source_ref=_source_ref(ident, link["source_url"]),
            source_type="attributed_research_candidate", observed_at=None,
            lineage_ref=link["source_url"], rights_state="UNVERIFIED_RESEARCH_REFERENCE_ONLY",
        ).as_dict()]
        pack.update({"hypothesis_id": ident, "hypothesis_status": link["status"],
                     "source_rights_verified": False, "script_ready": False,
                     "claim_verification_required": True,
                     "automatic_script_generation_authorized": False})
        result.append(pack)
    return result


def _verify_captured_search(packs: list[dict[str, Any]]) -> None:
    from empire_os.knowledge_factory_intake import search_captured_research

    for query, pack in zip(_CAPTURED_QUERIES, packs):
        hits = search_captured_research({"scope": "company_internal_not_customer_tenant",
                                         "query": query, "limit": 20, "kind": "web"})["results"]
        matching = [hit for hit in hits if hit["intake_ref"] == pack["sources"][0]["source_ref"]
                    and hit["source_url"] == pack["sources"][1]["lineage_ref"]
                    and hit["evidence_ref"] == pack["sources"][0]["lineage_ref"]
                    and hit["match_quality"] == "complete"]
        if len(matching) != 1 or pack["examples"] != [matching[0]["summary"]]:
            raise ValueError("captured research search mismatch")


def _merge_captured(payload: dict[str, Any], packs: list[dict[str, Any]]) -> None:
    candidates = payload["candidates"]
    seen = {row.get("research_id") for row in candidates}
    for pack in packs:
        if pack["research_id"] not in seen:
            candidates.append(pack)
            seen.add(pack["research_id"])
    payload["candidate_count"] = len(candidates)
    payload["source_observation_count"] = sum(len(row.get("sources") or []) for row in candidates)
    payload["captured_source_reference_count"] = sum(
        len(row.get("sources") or []) for row in candidates
        if str(row.get("research_id", "")).startswith("captured-research:MC-"))
    payload["source_available"] = bool(candidates)


# One public, keyless channel source, read only by the existing Media cycle.
_GREG_CHANNEL = "UCPjNBjflYl0-HQtUvOx0Ibw"
_GREG_FEED = "https://www.youtube.com/feeds/videos.xml?channel_id=" + _GREG_CHANNEL


def _read_greg_feed() -> bytes:
    from urllib.request import HTTPRedirectHandler, Request, build_opener

    class NoRedirect(HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            raise ValueError("feed redirects are not accepted")

    request = Request(_GREG_FEED, headers={"Accept": "application/atom+xml"})
    with build_opener(NoRedirect()).open(request, timeout=8) as response:
        data = response.read(500_001)
    if len(data) > 500_000:
        raise ValueError("feed too large")
    return data


def _greg_feed_packs(data: bytes, observed_at: str) -> list[dict[str, Any]]:
    import re
    import xml.etree.ElementTree as ET

    if len(data) > 500_000 or b"<!DOCTYPE" in data.upper() or b"<!ENTITY" in data.upper():
        raise ValueError("unsafe feed")
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError("invalid feed") from exc
    atom = "{http://www.w3.org/2005/Atom}"
    yt = "{http://www.youtube.com/xml/schemas/2015}"
    root_channel = _GREG_CHANNEL.removeprefix("UC")
    if (root.tag != atom + "feed"
            or root.findtext(yt + "channelId") != root_channel
            or root.findtext(atom + "id") != "yt:channel:" + root_channel):
        raise ValueError("unexpected channel")
    entries = root.findall(atom + "entry")
    if len(entries) > 50:
        raise ValueError("too many entries")
    packs = []
    seen = set()
    for entry in entries:
        video = entry.findtext(yt + "videoId") or ""
        channel = entry.findtext(yt + "channelId") or ""
        title = _clean(entry.findtext(atom + "title"))
        published = entry.findtext(atom + "published") or ""
        try:
            stamp = datetime.fromisoformat(published.replace("Z", "+00:00"))
        except ValueError:
            continue
        if (channel != _GREG_CHANNEL or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video)
                or not title or len(title) > 200 or stamp.tzinfo is None or video in seen):
            continue
        seen.add(video)
        url = "https://www.youtube.com/watch?v=" + video
        source = MediaResearchSource(source_ref=f"youtube:{_GREG_CHANNEL}:{video}",
            source_type="youtube_public_feed_metadata", observed_at=observed_at,
            lineage_ref=url, rights_state="UNVERIFIED_RESEARCH_REFERENCE_ONLY")
        pack = MediaResearchPack(research_id=f"media-research:youtube:{_GREG_CHANNEL}:{video}",
            topic=title, thesis="Publisher title is a research lead; verify independently.",
            audience="internal research operators", sources=(source,), claims=(),
            uncertainty=("Publisher metadata is not a transcript, independent evidence, or verified claim.",
                         "Source rights, commercial demand and outcomes are unverified."),
            generated_at=observed_at).as_dict()
        pack.update({"channel_id": _GREG_CHANNEL, "video_id": video,
                     "published_at": stamp.isoformat(), "feed_url": _GREG_FEED,
                     "source_rights_verified": False, "transcript_verified": False,
                     "script_ready": False, "verified_claim_count": 0,
                     "claim_verification_required": True,
                     "automatic_script_generation_authorized": False})
        packs.append(pack)
    return packs


def _merge_greg_feed(payload: dict[str, Any], *, enabled: bool) -> None:
    if not enabled:
        payload["greg_feed_health"] = {"status": "NOT_FETCHED", "source_url": _GREG_FEED}
        return
    try:
        observed_at = datetime.now(timezone.utc).isoformat()
        packs = _greg_feed_packs(_read_greg_feed(), observed_at)
    except (OSError, ValueError, TimeoutError):
        payload["greg_feed_health"] = {"status": "UNAVAILABLE", "source_url": _GREG_FEED}
        return
    candidates = payload["candidates"]
    seen = {row.get("research_id") for row in candidates}
    for pack in packs:
        if pack["research_id"] not in seen:
            candidates.append(pack)
            seen.add(pack["research_id"])
    payload["greg_feed_health"] = {"status": "AVAILABLE" if packs else "NO_VALID_ENTRIES",
                                   "source_url": _GREG_FEED, "observed_at": observed_at,
                                   "valid_video_count": len(packs)}
    payload["candidate_count"] = len(candidates)
    payload["source_observation_count"] = sum(len(row.get("sources") or []) for row in candidates)
    payload["source_available"] = bool(candidates)


def refresh_media_research_bridge(
    repo_root: Path,
    *,
    preview: bool = False,
    enable_last30days_fetch: bool = True,
) -> dict[str, Any]:
    payload = build_media_research_candidates(
        _read_json(repo_root / OPPORTUNITY_RESEARCH)
    )
    reports, health = read_and_refresh_last30days(
        repo_root, enable_fetch=enable_last30days_fetch and not preview,
    )
    if reports:
        payload = merge_last30days_reports(payload, reports)
    if health.get("enabled") or health.get("state") != "NOT_CONFIGURED":
        payload["last30days_source_health"] = health
    try:
        expected = _pinned_captured_packs()
    except (OSError, ValueError, KeyError, TypeError):
        captured = []
        payload["captured_research_status"] = "HELD_PINNED_CUSTODY_UNAVAILABLE"
    else:
        try:
            _verify_captured_search(expected)
            captured = expected
            payload["captured_research_status"] = "AVAILABLE"
        except (ImportError, OSError, ValueError, KeyError, TypeError):
            previous = _read_json(repo_root / OUTPUT) or {}
            prior = previous.get("candidates")
            prior = prior if isinstance(prior, list) else []
            captured = [pack for pack in expected if pack in prior]
            payload["captured_research_status"] = "HELD_SEARCH_UNAVAILABLE_PINNED_REPLAY"
    _merge_captured(payload, captured)
    _merge_greg_feed(payload, enabled=enable_last30days_fetch and not preview)
    if preview:
        return {**payload, "queue_written": False, "external_action_performed": False,
                "database_write_performed": False}
    path = repo_root / OUTPUT
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)
    # The same existing Media OS cycle provides a bounded research-only handoff
    # for other owners. No import into their economic/search evidence tables.
    handoff = (refresh_research_handoff(repo_root, payload)
               if health.get("enabled") is True else None)
    # Existing 30-minute Media OS timer owns this optional private NWS reader.
    # On provider failure retain the old dated file; readers fail shut as it ages.
    nws = {"status":"NOT_ENABLED_WITH_MEDIA_RESEARCH","fetched":False}
    if health.get("enabled") is True:
        try:
            nws = refresh_official_nws_coverage(repo_root)
        except (OSError, ValueError, TimeoutError, json.JSONDecodeError) as exc:
            nws = {"status":"NWS_OFFICIAL_SOURCE_UNAVAILABLE",
                   "error_type":type(exc).__name__,"fetched":False}
    return {
        "godseye_nws_private_review": nws,
        **payload,
        "last30days_owner_handoff": handoff,
        "written_path": str(path.relative_to(repo_root)),
        "external_action_performed": False,
        "database_write_performed": False,
    }
