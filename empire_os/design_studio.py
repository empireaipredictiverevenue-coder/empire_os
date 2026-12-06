"""Governed, brand-isolated design brief adapter for Empire Media Content OS.

Pure/read-only: no model, renderer, network, write, publish or permissions.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Mapping

PROFILE_SCHEMA = "empire.design.profile.v1"
# Exact reviewed source lockup. These are identity pins, not publication authority.
EMPIRE_MASTER_LOGO_REF = "/brand/empire-ai-official-brand-logo-lockup.png"
EMPIRE_MASTER_LOGO_SHA256 = "a89c4e6c179e6fdeb5ae1e5b140d1c6007a4f359d633f51390a9fc7a1f79a64c"
# Existing founder-original horizontal lockup already published on /commercial.
# Keep the original social master independently pinned; never infer that one
# responsive crop is the same byte asset or loosen an identity digest check.
EMPIRE_WEBSITE_HEADER_REF = "/brand/empire-ai-primary-orbital-a-founder-approved.png"
EMPIRE_WEBSITE_HEADER_SHA256 = "55e98ad2ae182991d95908738135779102beb81818cd7c3607a3a49e1f2aa596"
EMPIRE_BOARD_REF = "Empire AI Futuristic Brand Identity Board.png"
EMPIRE_STYLE_REF = "Empire AI Cyber-Tech Brand Kit.png"
EMPIRE_BOARD_TAGLINE = "PREDICTIVE REVENUE INFRASTRUCTURE"
EMPIRE_BOARD_PALETTE = {
    "deep_navy": "#050A1F", "cobalt": "#0066FF", "electric_blue": "#00D4FF",
    "ice": "#E6F1FF", "slate": "#94A3B8",
}
EMPIRE_SOCIAL_VISUAL_LOCK = {
    "lock_id": "empire-cinematic-blue-silver-20261101",
    "approval_status": "founder_approved_visual_direction",
    "reference_filename": "empire_ai_predictive_revenue_intelligence.png",
    "reference_sha256": "e858d88d439594259c78560781e9eeeda2ff95f0a5935d91d6736e3ec5923070",
    "palette": {
        "deep_navy": "#050A1F", "cobalt": "#0066FF",
        "electric_cyan": "#00D4FF", "ice": "#E6F1FF",
        "silver": "#94A3B8",
    },
    "look": "cinematic three-dimensional orbital Earth, architectural depth, metallic silver, cold blue/cyan reflections, crisp editorial layout",
    "avoid": ["gold", "amber", "orange", "warm sunset", "generic wave grids",
              "fabricated performance numbers", "generated substitute logo",
              "dense feature rows on cover"],
    "channels": ["linkedin", "instagram", "facebook", "media_os"],
    "source_logo_composite_required": True,
    "final_visual_review_required": True,
    "publish_authorized": False,
}
SURFACES = frozenset(("website", "landing_page", "crm", "roi_calculator",
                      "newsletter", "article", "social", "thumbnail", "storyboard"))
# Empire corporate brand has no warm decorative accent. Existing client
# contracts remain isolated and may retain their explicitly approved accent.
EMPIRE_BASE_PALETTE = {"navy": "#020817", "surface": "#081A30",
                       "electric_blue": "#168CFF", "silver": "#94A3B8", "text": "#F5F9FF"}
CLIENT_COLORS = ("navy", "surface", "electric_blue", "gold", "text")
EMPIRE_BRAND_AVOID = ("gold", "amber", "orange", "warm sunset", "golden metallic lighting")
QC_CHECKS = (
    "approved_logo_palette_type", "clear_information_hierarchy",
    "legible_mobile_copy_and_cta", "text_and_control_contrast",
    "keyboard_focus_and_semantics", "touch_target_size",
    "reduced_motion_and_static_fallback", "legible_captions_if_video",
    "narrative_and_audio_clarity_if_video", "responsive_image_sizes",
    "rights_and_attribution_provenance", "verified_factual_claims_only",
    "no_cross_tenant_brand_assets", "nonbinding_commercial_language",
    "founder_or_client_visual_approval",
    "exact_source_logo_digest_and_tagline", "no_generated_or_legacy_logo",
)


def _canonical_sha256(value: Mapping[str, Any]) -> str:
    return hashlib.sha256(json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
    ).encode("utf-8")).hexdigest()


def _required(value: Any, key: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("design_missing_" + key)
    return value.strip()


def validate_profile(profile: Mapping[str, Any]) -> dict[str, Any]:
    if not isinstance(profile, Mapping) or profile.get("schema_version") != PROFILE_SCHEMA:
        raise ValueError("design_profile_schema_invalid")
    brand = _required(profile.get("brand_id"), "brand_id")
    tenant = _required(profile.get("tenant_id"), "tenant_id")
    scope = profile.get("scope")
    if any(not re.fullmatch(r"[a-z][a-z0-9-]{1,63}", key) for key in (brand, tenant)):
        raise ValueError("design_identity_invalid")
    if scope == "empire":
        if (brand, tenant) != ("empire-ai", "empire-core"):
            raise ValueError("design_empire_identity_invalid")
        expected_approval = "founder_reference"
    elif scope == "client":
        if brand == "empire-ai" or tenant == "empire-core":
            raise ValueError("design_client_isolation_failed")
        expected_approval = "client_approved"
    else:
        raise ValueError("design_scope_invalid")
    if profile.get("approval_status") != expected_approval:
        raise ValueError("design_profile_not_approved")
    approval_ref = _required(profile.get("approval_ref"), "approval_ref")
    name = _required(profile.get("display_name"), "display_name")
    logo = _required(profile.get("logo_ref"), "logo_ref")
    if any(word in (brand + tenant + approval_ref).upper()
           for word in ("REPLACE", "TEMPLATE", "EXAMPLE", "PENDING")):
        raise ValueError("design_profile_placeholder")
    if ".." in logo or "?" in logo or "#" in logo or "\\" in logo:
        raise ValueError("design_logo_path_unsafe")
    if scope == "empire":
        if logo != EMPIRE_MASTER_LOGO_REF:
            raise ValueError("design_empire_logo_invalid")
        if profile.get("logo_sha256") != EMPIRE_MASTER_LOGO_SHA256:
            raise ValueError("design_empire_logo_digest_invalid")
        if profile.get("website_header_logo_ref") != EMPIRE_WEBSITE_HEADER_REF:
            raise ValueError("design_empire_website_header_logo_invalid")
        if profile.get("website_header_logo_sha256") != EMPIRE_WEBSITE_HEADER_SHA256:
            raise ValueError("design_empire_website_header_logo_digest_invalid")
        if profile.get("tagline") != EMPIRE_BOARD_TAGLINE:
            raise ValueError("design_empire_tagline_invalid")
        if profile.get("primary_visual_reference") != EMPIRE_BOARD_REF:
            raise ValueError("design_empire_reference_invalid")
        if profile.get("creative_style_reference") != EMPIRE_STYLE_REF:
            raise ValueError("design_empire_style_reference_invalid")
        if profile.get("board_palette") != EMPIRE_BOARD_PALETTE:
            raise ValueError("design_empire_board_palette_invalid")
        if profile.get("social_visual_lock") != EMPIRE_SOCIAL_VISUAL_LOCK:
            raise ValueError("design_empire_social_visual_lock_invalid")
    elif not logo.startswith("/tenant-assets/" + tenant + "/") or "empire" in name.lower():
        raise ValueError("design_client_brand_contamination")
    palette = profile.get("palette")
    if scope == "empire" and palette != EMPIRE_BASE_PALETTE:
        raise ValueError("design_empire_base_palette_invalid")
    colors = tuple(EMPIRE_BASE_PALETTE) if scope == "empire" or (isinstance(palette, Mapping) and "silver" in palette and "gold" not in palette) else CLIENT_COLORS
    if not isinstance(palette, Mapping) or any(
        not isinstance(palette.get(k), str) or
        re.fullmatch(r"#[0-9a-fA-F]{6}", palette[k]) is None for k in colors
    ):
        raise ValueError("design_palette_invalid")
    fonts = profile.get("typography")
    if not isinstance(fonts, Mapping):
        raise ValueError("design_typography_missing")
    typography = {k: _required(fonts.get(k), "typography_" + k) for k in ("heading", "body")}
    for key in ("voice", "forbidden", "asset_rights_refs", "permitted_surfaces"):
        vals = profile.get(key)
        if not isinstance(vals, list) or not vals or any(
            not isinstance(v, str) or not v.strip() for v in vals
        ):
            raise ValueError("design_list_invalid_" + key)
    allowed = tuple(profile["permitted_surfaces"])
    if not set(allowed) <= SURFACES:
        raise ValueError("design_surface_list_invalid")
    return {
        "brand_id": brand, "tenant_id": tenant, "scope": scope,
        "display_name": name, "logo_ref": logo, "approval_ref": approval_ref,
        "logo_sha256": profile.get("logo_sha256") if scope == "empire" else None,
        "website_header_logo_ref": profile.get("website_header_logo_ref") if scope == "empire" else None,
        "website_header_logo_sha256": profile.get("website_header_logo_sha256") if scope == "empire" else None,
        "tagline": profile.get("tagline") if scope == "empire" else None,
        "primary_visual_reference": profile.get("primary_visual_reference") if scope == "empire" else None,
        "creative_style_reference": profile.get("creative_style_reference") if scope == "empire" else None,
        "board_palette": dict(EMPIRE_BOARD_PALETTE) if scope == "empire" else None,
        "palette": {k: palette[k] for k in colors},
        "typography": typography, "voice": list(profile["voice"]),
        "forbidden": list(profile["forbidden"]),
        "asset_rights_refs": list(profile["asset_rights_refs"]),
        "permitted_surfaces": allowed,
        "social_visual_lock": dict(EMPIRE_SOCIAL_VISUAL_LOCK) if scope == "empire" else None,
    }


def load_profile(path: Path) -> dict[str, Any]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    validate_profile(raw)
    return raw


# Public Empire website guidance follows the November founder visual lock,
# not the legacy generic palette retained for compatibility with other surfaces.
EMPIRE_WEBSITE_CREATIVE_POLICY = {
    "revision": "20261124-website-cold-art-v1",
    "palette": dict(EMPIRE_SOCIAL_VISUAL_LOCK["palette"]),
    "avoid": ["gold", "amber", "orange", "warm sunset", "crowns", "lion mascots",
              "chess stock imagery", "repeated generic office artwork",
              "fabricated performance numbers", "generated substitute logo"],
    "artwork": "Page-specific visual metaphor; original text-free scene assets, not generated website screenshots. Distinct compositions; consistent cold lighting and material language. Verify asset provenance and render crops.",
    "layout": "One coherent editorial journey; avoid nested generic card grids. Preserve approved routes, products, prices and consent functionality.",
    "benchmark": "Compare actual desktop and mobile renders with the locked homepage; match quality, not identical artwork. Founder approval and independent visual review remain mandatory.",
}
PUBLIC_WEBSITE_SURFACES = frozenset(("website", "landing_page"))


def _website_policy(identity: Mapping[str, Any], surface: str):
    return EMPIRE_WEBSITE_CREATIVE_POLICY if identity["scope"] == "empire" and surface in PUBLIC_WEBSITE_SURFACES else None


def design_brief(content: Mapping[str, Any], profile: Mapping[str, Any],
                 *, surface: str = "thumbnail") -> dict[str, Any]:
    identity = validate_profile(profile)
    if surface not in identity["permitted_surfaces"]:
        raise ValueError("design_surface_not_permitted")
    if not isinstance(content, Mapping) or content.get("claim_verification_complete") is not True:
        raise ValueError("design_requires_verified_canonical_content")
    cid = _required(content.get("content_id"), "content_id")
    topic = _required(content.get("topic"), "topic")
    audience = _required(content.get("audience"), "audience")
    refs = content.get("evidence_refs")
    if not isinstance(refs, (list, tuple)) or not refs or any(
        not isinstance(v, str) or not v.strip() for v in refs
    ):
        raise ValueError("design_requires_content_provenance")
    # Bind approvals to the actual evidence, copy and approved identity.
    # The former (tenant, brand, content_id, surface) hash could be reused
    # after the content or palette changed, carrying a stale review forward.
    # The ENTIRE canonical content object must be pinned: changing only the
    # body, price, CTA or caption must still invalidate the earlier review.
    content_sha256 = _canonical_sha256(dict(content))
    website_policy = _website_policy(identity, surface)
    brand_sha256 = _canonical_sha256({"identity": identity, "website_policy": website_policy} if website_policy else identity)
    fingerprint = hashlib.sha256(
        f"{content_sha256}:{brand_sha256}:{surface}".encode("ascii")
    ).hexdigest()[:16]
    return {
        "schema_version": "empire.design.brief.v1",
        "brief_id": "design:" + fingerprint,
        "content_sha256": content_sha256,
        "brand_sha256": brand_sha256,
        "mode": "OBSERVE",
        "design_status": "INTERNAL_DESIGN_BRIEF",
        "brand_id": identity["brand_id"],
        "tenant_id": identity["tenant_id"],
        "scope": identity["scope"],
        "brand_approval_ref": identity["approval_ref"],
        "brand_asset_rights_refs": identity["asset_rights_refs"],
        "surface": surface,
        "content_ref": cid,
        "topic": topic,
        "audience": audience,
        "content_evidence_refs": list(dict.fromkeys(refs)),
        "visual_identity": {
            "display_name": identity["display_name"],
            "logo_ref": identity["logo_ref"],
            "logo_sha256": identity["logo_sha256"],
            "tagline": identity["tagline"],
            "primary_visual_reference": identity["primary_visual_reference"],
            "creative_style_reference": identity["creative_style_reference"],
            "board_palette": identity["board_palette"],
            "palette": (identity["social_visual_lock"]["palette"]
                        if surface in ("social", "thumbnail") and identity["scope"] == "empire"
                        else dict(website_policy["palette"]) if website_policy else identity["palette"]),
            "social_visual_lock": identity["social_visual_lock"] if surface in ("social", "thumbnail") else None,
            "typography": identity["typography"],
            "voice": identity["voice"],
        },
        "creative_direction": {
            "hierarchy": "Single clear message, proof hierarchy, decisive CTA.",
            "typography": "Legible native type hierarchy and restrained contrast.",
            "motion": "Purposeful easing only, reduced-motion and still-image parity.",
            "imagery": "Source-rights-checked, no invented live data or buyer metrics.",
            "thumbnail": "One visual focal subject, legible at phone size.",
            "video": "Strong narrative, readable captions, voice intelligibility, rights-checked B-roll.",
            "avoid": list(dict.fromkeys(identity["forbidden"] + (list(EMPIRE_BRAND_AVOID) if identity["scope"] == "empire" else []) + (website_policy["avoid"] if website_policy else []))),
            **({"website_artwork": website_policy["artwork"], "website_layout": website_policy["layout"], "website_benchmark": website_policy["benchmark"]} if website_policy else {}),
        },
        "quality_checks_required": list(QC_CHECKS),
        "independent_visual_review_required": True,
        "asset_rights_review_required": True,
        "render_generated": False,
        "client_asset_created": False,
        "commercial_release_ready": False,
        "public_publish_authorized": False,
        "execution_authority": "none",
    }


def media_design_briefs(pipeline_output: Mapping[str, Any],
                        profile: Mapping[str, Any],
                        *, surface: str = "thumbnail",
                        creative_registry_path: Path | None = None) -> dict[str, Any]:
    """Optional, read-only Media Content Pipeline adapter.

    A brand-verified Empire brief carries the one Design Studio writing
    standard so MediaOS can consume it without a second style engine.
    Nothing in this adapter renders, drafts, publishes or sends.
    """
    identity = validate_profile(profile)
    if pipeline_output.get("schema_version") != "empire.media.content_pipeline.v1":
        raise ValueError("design_pipeline_schema_invalid")
    rows = pipeline_output.get("canonical_content_candidates")
    if not isinstance(rows, list):
        raise ValueError("design_pipeline_rows_invalid")
    briefs = [design_brief(row, profile, surface=surface) for row in rows]
    quality_policy_id = None
    if identity["scope"] == "empire":
        # Read-only, opt-in configuration already owned by Design Studio.
        # A missing or invalid policy must fail closed, not silently skip QA.
        registry_path = (creative_registry_path
                         if creative_registry_path is not None
                         else (Path(__file__).resolve().parents[1] /
                               "config/design_studio/creative_presets_v1.json"))
        registry = load_creative_presets(registry_path, profile)
        policy = registry["writing_quality"]
        quality_policy_id = policy["policy_id"]
        for item in briefs:
            item["writing_quality_policy_id"] = quality_policy_id
            item["writing_quality_source_ref"] = policy["source_prompt_ref"]
            item["writing_quality_checks"] = list(policy["checks"])
            item["copy_review_required"] = True
    return {
        "schema_version": "empire.media.design_brief_candidates.v1",
        "mode": "OBSERVE",
        "brand_id": identity["brand_id"],
        "tenant_id": identity["tenant_id"],
        "candidate_count": len(briefs),
        "writing_quality_policy_id": quality_policy_id,
        "candidates": briefs,
        "public_publish_authorized": False,
        "execution_authority": "none",
    }


def media_runtime_design_briefs(repo_root: Path, canonical_rows: list[Mapping[str, Any]]) -> dict[str, Any]:
    """Expose advisory design briefs through the existing MediaOS observation loop.

    Validate the pinned corporate profile and preset registry even when the queue
    is empty. Invalid or unverified content stays held; no rendering or publishing.
    """
    config = repo_root / "config" / "design_studio"
    result = {"status": "CONFIGURATION_HOLD", "candidate_count": 0,
              "eligible_content_count": 0, "held_content_count": len(canonical_rows),
              "candidates": [], "mode": "OBSERVE", "execution_authority": "none",
              "public_publish_authorized": False, "render_authorized": False}
    try:
        profile = load_profile(config / "empire_ai.json")
        identity = validate_profile(profile)
        if identity["scope"] != "empire":
            return result
        registry = config / "creative_presets_v1.json"
        load_creative_presets(registry, profile)
        eligible = []
        for row in canonical_rows:
            try:
                if row.get("tenant_id", "empire-core") != "empire-core" or row.get("brand_id", "empire-ai") != "empire-ai":
                    continue
                design_brief(row, profile, surface="thumbnail")
            except (ValueError, TypeError, AttributeError):
                continue
            eligible.append(row)
        pipeline = {"schema_version": "empire.media.content_pipeline.v1",
                    "canonical_content_candidates": eligible}
        briefs = [brief for surface in ("thumbnail", "storyboard")
                  for brief in media_design_briefs(pipeline, profile, surface=surface,
                      creative_registry_path=registry)["candidates"]]
    except (OSError, ValueError, TypeError, KeyError):
        return result
    result.update(status="ADVISORY_READY" if briefs else "NO_ELIGIBLE_CONTENT",
                  candidate_count=len(briefs), eligible_content_count=len(eligible),
                  held_content_count=len(canonical_rows)-len(eligible), candidates=briefs)
    return result


PRESET_SCHEMA = "empire.design.creative_preset_registry.v1"
PRESET_LANES = frozenset(("portrait_edit", "visual_design", "marketing_content"))


def load_creative_presets(path: Path, profile: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the one source-controlled Empire creative registry.

    A registry is an advisory prompt library, never a new publisher or an
    approval credential. Client brands cannot silently reuse Empire presets.
    """
    identity = validate_profile(profile)
    if identity["scope"] != "empire":
        raise ValueError("creative_registry_empire_only")
    raw = json.loads(path.read_text(encoding="utf-8"))
    if (not isinstance(raw, dict) or raw.get("schema_version") != PRESET_SCHEMA
            or raw.get("brand_id") != identity["brand_id"]
            or raw.get("brand_profile_ref") != "config/design_studio/empire_ai.json"
            or raw.get("mode") != "INTERNAL_REFERENCE_ONLY"
            or raw.get("publish_authorized") is not False
            or raw.get("outbound_authorized") is not False
            or raw.get("execution_authority") != "none"):
        raise ValueError("creative_registry_invalid_authority")
    quality = raw.get("writing_quality")
    if (not isinstance(quality, dict)
            or quality.get("policy_id") != "empire-founder-natural-credible-writing-v1"
            or quality.get("source_prompt_ref") != "empire_os/data/prompts/humanizer.txt"
            or quality.get("applies_to") != ["marketing_content", "visual_design"]
            or quality.get("outbound_authorized") is not False
            or not isinstance(quality.get("scope"), list)
            or "founder_replies" not in quality["scope"]
            or not isinstance(quality.get("checks"), list)
            or len(quality["checks"]) < 5
            or any(not isinstance(item, str) or not 20 <= len(item) <= 320
                   for item in quality["checks"])):
        raise ValueError("creative_writing_quality_invalid")
    rows = raw.get("presets")
    if not isinstance(rows, list) or len(rows) < 1 or len(rows) > 75:
        raise ValueError("creative_registry_invalid_rows")
    seen: set[str] = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("creative_preset_invalid")
        ident = _required(row.get("id"), "creative_preset_id")
        if not re.fullmatch(r"[a-z][a-z0-9_]{4,72}", ident) or ident in seen:
            raise ValueError("creative_preset_duplicate_or_invalid_id")
        seen.add(ident)
        if (row.get("lane") not in PRESET_LANES
                or row.get("surface") not in identity["permitted_surfaces"]
                or row.get("status") != "internal_reference"
                or type(row.get("claim_proof_required")) is not bool
                or type(row.get("image_source_required")) is not bool):
            raise ValueError("creative_preset_invalid_scope")
        if (row["claim_proof_required"] is (row["lane"] == "portrait_edit")
                or (row["lane"] == "portrait_edit" and not row["image_source_required"])
                or (row["lane"] == "marketing_content" and row["image_source_required"])):
            raise ValueError("creative_preset_invalid_evidence_policy")
        _required(row.get("title"), "creative_preset_title")
        instruction = _required(row.get("instruction"), "creative_preset_instruction")
        if len(instruction) < 100:
            raise ValueError("creative_preset_short_instruction")
        if "output_format" in row and (
            not isinstance(row["output_format"], str)
            or not 3 <= len(row["output_format"].strip()) <= 80
        ):
            raise ValueError("creative_preset_invalid_output_format")
        required_refs = row.get("required_context_refs", [])
        if (not isinstance(required_refs, list) or len(required_refs) > 8
                or ("required_context_refs" in row and not required_refs)
                or any(not isinstance(value, str) or not
                       re.fullmatch(r"[a-z][a-z0-9_]{2,64}", value)
                       for value in required_refs)
                or len(set(required_refs)) != len(required_refs)):
            raise ValueError("creative_preset_invalid_required_context")
        if ident in {"design_product_photo_ad_v1", "design_editorial_magazine_cover_v1"}:
            if (row["lane"] != "visual_design" or not row["image_source_required"]
                    or not required_refs):
                raise ValueError("creative_image_based_design_requires_source_and_rights")
        if "concept_only" in row:
            # New logo directions are strictly internal exploration for a
            # separately specified target brand. They are NEVER alternate
            # versions of the approved Empire AI master mark.
            if (row["concept_only"] is not True
                    or not ident.startswith("design_logo_")
                    or row["lane"] != "visual_design"
                    or not {"brand_brief_ref", "brand_rights_ref"}.issubset(required_refs)):
                raise ValueError("creative_logo_concept_evidence_policy_invalid")
        for key in ("channels", "guardrails"):
            values = row.get(key)
            if (not isinstance(values, list) or not values
                    or any(not isinstance(value, str) or not value.strip() for value in values)):
                raise ValueError("creative_preset_invalid_" + key)
    return raw


def creative_preset_brief(
    registry: Mapping[str, Any],
    profile: Mapping[str, Any],
    preset_id: str,
    *,
    content: Mapping[str, Any] | None = None,
    image_ref: str | None = None,
) -> dict[str, Any]:
    """Bind a preset to actual approved brand identity and explicit evidence.

    No image generation, upload, outbound, database mutation or publish.
    """
    identity = validate_profile(profile)
    if (registry.get("schema_version") != PRESET_SCHEMA
            or registry.get("mode") != "INTERNAL_REFERENCE_ONLY"
            or registry.get("brand_id") != identity["brand_id"]
            or identity["scope"] != "empire"
            or registry.get("publish_authorized") is not False
            or registry.get("outbound_authorized") is not False
            or registry.get("execution_authority") != "none"):
        raise ValueError("creative_registry_not_admitted")
    rows = registry.get("presets")
    if not isinstance(rows, list):
        raise ValueError("creative_preset_rows_invalid")
    found = [r for r in rows if isinstance(r, dict) and r.get("id") == preset_id]
    if len(found) != 1 or found[0].get("status") != "internal_reference":
        raise ValueError("creative_preset_not_found")
    preset = found[0]
    if preset.get("surface") not in identity["permitted_surfaces"]:
        raise ValueError("creative_preset_surface_denied")
    evidence: list[str] = []
    content_ref = None
    image_source = None
    target_brand_name = None
    if preset.get("image_source_required") is True:
        image_source = _required(image_ref, "source_image_ref")
        if not (image_source.startswith("user-upload:")
                or image_source.startswith("rights-cleared:")):
            raise ValueError("creative_source_image_not_user_supplied")
    if preset.get("lane") == "portrait_edit":
        if content is not None:
            raise ValueError("creative_portrait_cannot_infer_claims")
    elif preset.get("lane") in ("visual_design", "marketing_content"):
        if content is None:
            raise ValueError("creative_evidence_required")
        verified = design_brief(content, profile, surface=preset["surface"])
        evidence = verified["content_evidence_refs"]
        content_ref = verified["content_ref"]
        if preset_id == "content_founder_reply_v1":
            _required(content.get("source_message_ref"), "source_message_ref")
        for field in preset.get("required_context_refs", []):
            reference = content.get(field)
            values = reference if isinstance(reference, list) else [reference]
            if (not values or any(
                    not isinstance(v, str)
                    or not 5 <= len(v.strip()) <= 200
                    or not re.fullmatch(r"[a-z][a-z0-9_-]{1,35}:[^\s]{3,160}", v.strip())
                    for v in values
            )):
                raise ValueError("creative_missing_context_ref:" + field)
        if preset.get("concept_only") is True:
            target_brand_name = _required(
                content.get("target_brand_name"), "target_brand_name"
            )
            if re.sub(r"[\s_-]", "", target_brand_name.casefold()) in {
                "empireai", "empire"
            }:
                raise ValueError("creative_logo_concept_cannot_replace_empire_brand")
    else:
        raise ValueError("creative_lane_invalid")
    website_policy = _website_policy(identity, preset["surface"]) if target_brand_name is None else None
    return {
        "schema_version": "empire.design.creative_preset_brief.v1",
        "mode": "INTERNAL_REVIEW_ONLY",
        "preset_id": preset_id,
        "preset_lane": preset["lane"],
        "instruction": preset["instruction"],
        "guardrails": list(preset["guardrails"]) + (["Empire corporate artwork only: avoid gold, amber, orange and warm sunset brand accents; explicit personal/client photo treatment remains isolated."] if target_brand_name is None and preset["lane"] != "portrait_edit" else []) + ([website_policy["artwork"], website_policy["layout"], website_policy["benchmark"], "Avoid: " + ", ".join(website_policy["avoid"])] if website_policy else []),
        "surface": preset["surface"],
        "channels": list(preset["channels"]),
        "output_format": preset.get("output_format"),
        "required_context_refs": list(preset.get("required_context_refs", [])),
        "context_evidence_refs": {
            field: content[field] for field in preset.get("required_context_refs", [])
        } if content is not None else {},
        "brand_id": identity["brand_id"],
        "tenant_id": identity["tenant_id"],
        "brand_approval_ref": identity["approval_ref"],
        "logo_ref": (None if target_brand_name else identity["logo_ref"]),
        "logo_sha256": (None if target_brand_name else identity["logo_sha256"]),
        "tagline": (None if target_brand_name else identity["tagline"]),
        "concept_only": target_brand_name is not None,
        "concept_target_brand": target_brand_name,
        "logo_replacement_authorized": False,
        "primary_visual_reference": identity["primary_visual_reference"],
        "creative_style_reference": identity["creative_style_reference"],
        "board_palette": identity["board_palette"],
        "palette": (identity["social_visual_lock"]["palette"]
                    if preset["surface"] in ("social", "thumbnail")
                    else dict(website_policy["palette"]) if website_policy else identity["palette"]),
        "social_visual_lock": identity["social_visual_lock"] if preset["surface"] in ("social", "thumbnail") else None,
        "typography": identity["typography"],
        "content_ref": content_ref,
        "content_evidence_refs": evidence,
        "reply_source_message_ref": (content.get("source_message_ref") if
                                     preset_id == "content_founder_reply_v1" else None),
        "writing_quality_source_ref": (registry["writing_quality"]["source_prompt_ref"]
                                       if preset["lane"] != "portrait_edit" else None),
        "writing_quality_checks": (list(registry["writing_quality"]["checks"])
                                   if preset["lane"] != "portrait_edit" else []),
        "image_source_ref": image_source,
        "render_generated": False,
        "source_photo_saved": False,
        "public_publish_authorized": False,
        "outbound_authorized": False,
        "execution_authority": "none",
        "founder_visual_review_required": True,
    }


def verify_empire_source_logo(profile: Mapping[str, Any], site_public_dir: Path,
                              *, variant: str = "master") -> dict[str, Any]:
    """Verify exact existing founder assets; no rendering or publication grant.

    The website header is a horizontal original-board derivative, not the
    square master used for social creative. Both remain SHA pinned.
    """
    identity = validate_profile(profile)
    if identity["scope"] != "empire":
        raise ValueError("design_source_logo_empire_only")
    if variant not in ("master", "website_header"):
        raise ValueError("design_logo_variant_invalid")
    ref_key = "logo_ref" if variant == "master" else "website_header_logo_ref"
    sha_key = "logo_sha256" if variant == "master" else "website_header_logo_sha256"
    asset = site_public_dir / identity[ref_key].lstrip("/")
    if not asset.is_file() or asset.is_symlink():
        raise ValueError("design_source_logo_missing_or_symlink")
    actual = hashlib.sha256(asset.read_bytes()).hexdigest()
    if actual != identity[sha_key]:
        raise ValueError("design_source_logo_bytes_mismatch")
    return {
        "source_asset_verified": True, "logo_ref": identity[ref_key],
        "sha256": actual, "variant": variant,
        "pixel_comparison_required": True,
        "public_publish_authorized": False,
    }


def validate_channel_creative_identity(creative: Mapping[str, Any],
                                       profile: Mapping[str, Any]) -> dict[str, Any]:
    """Admit declared identity metadata only; a composited image still needs visual QA."""
    identity = validate_profile(profile)
    if identity["scope"] != "empire":
        raise ValueError("design_channel_empire_only")
    if not isinstance(creative, Mapping) or creative.get("channel") not in (
            "linkedin", "instagram", "facebook", "website", "media_os"):
        raise ValueError("design_channel_invalid")
    for key in ("logo_ref", "logo_sha256", "tagline"):
        if creative.get(key) != identity[key]:
            raise ValueError("design_channel_" + key + "_mismatch")
    # All Empire corporate palettes are cold. Social retains its exact lock.
    # Website metadata may omit an optional declared palette for legacy callers;
    # if provided it must match an approved cold palette.
    social = creative["channel"] != "website"
    if social:
        lock = identity["social_visual_lock"]
        if (creative.get("social_visual_lock_id") != lock["lock_id"]
                or creative.get("render_palette") != lock["palette"]):
            raise ValueError("design_social_palette_or_visual_lock_mismatch")
    elif "render_palette" in creative and creative["render_palette"] not in (identity["palette"], identity["social_visual_lock"]["palette"]):
        raise ValueError("design_website_palette_mismatch")
    return {
        "channel": creative["channel"], "identity_metadata_valid": True,
        "social_visual_lock_verified": social,
        "visual_pixel_verification_complete": False,
        "founder_review_required": True, "public_publish_authorized": False,
    }


# DesignOS enterprise delivery verifier. This is part of the existing Design
# Studio contract: it delegates routing to the canonical Agent Execution Plane
# and QA to the existing MediaOS quality gate. No new agent or runtime.
DESIGN_WEBSITE_WIDTHS = (1440, 820, 390, 320)
DESIGN_DELIVERY_CHECKS = {
    "reference_fidelity": "thumbnail",
    "logo_pixel_composition": "brand",
    "typography": "text",
    "responsive_layout": "content",
    "contrast_and_accessibility": "content",
    "links_forms_and_keyboard": "content",
    "verified_claims_and_rights": "rights",
    "premium_visual_polish": "thumbnail",
}


def verify_design_brief_integrity(
    brief: Mapping[str, Any], profile: Mapping[str, Any],
    canonical_content: Mapping[str, Any],
) -> dict[str, Any]:
    """Recompute from actual canonical content, not inferred brief metadata."""
    if not isinstance(brief, Mapping) or brief.get("schema_version") != "empire.design.brief.v1":
        raise ValueError("design_delivery_brief_schema_invalid")
    original = design_brief(canonical_content, profile, surface=brief.get("surface"))
    for key in (
        "brief_id", "content_sha256", "brand_sha256", "brand_id", "tenant_id",
        "scope", "surface", "content_ref", "topic", "audience",
        "brand_approval_ref", "brand_asset_rights_refs",
        "visual_identity", "content_evidence_refs", "quality_checks_required",
        "creative_direction",
    ):
        if brief.get(key) != original[key]:
            raise ValueError("design_delivery_brief_integrity_mismatch:" + key)
    if (brief.get("render_generated") is not False
            or brief.get("public_publish_authorized") is not False
            or brief.get("execution_authority") != "none"):
        raise ValueError("design_delivery_authority_invalid")
    return original


def _design_png_fingerprint(path: Path, *, root: Path) -> dict[str, Any]:
    """Read actual PNG bytes, chunks and dimensions; do not trust a filename."""
    import struct
    import zlib

    candidate = Path(path)
    if candidate.is_symlink() or candidate.suffix.lower() != ".png":
        raise ValueError("design_capture_must_be_real_png")
    allowed = Path(root).resolve(strict=True)
    actual = candidate.resolve(strict=True)
    if not actual.is_relative_to(allowed) or not actual.is_file():
        raise ValueError("design_capture_outside_approved_root")
    size = actual.stat().st_size
    if size < 45 or size > 25 * 1024 * 1024:
        raise ValueError("design_capture_size_invalid")
    data = actual.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("design_capture_signature_invalid")
    offset, width, height, saw_iend, saw_idat = 8, None, None, False, False
    first_chunk = True
    while offset + 12 <= len(data):
        chunk_len = struct.unpack(">I", data[offset:offset + 4])[0]
        chunk_type = data[offset + 4:offset + 8]
        end = offset + 12 + chunk_len
        if end > len(data):
            raise ValueError("design_capture_truncated")
        payload = data[offset + 8:offset + 8 + chunk_len]
        expected_crc = struct.unpack(">I", data[offset + 8 + chunk_len:end])[0]
        if zlib.crc32(chunk_type + payload) & 0xffffffff != expected_crc:
            raise ValueError("design_capture_crc_invalid")
        if first_chunk:
            if chunk_type != b"IHDR" or chunk_len != 13:
                raise ValueError("design_capture_ihdr_invalid")
            width, height = struct.unpack(">II", payload[:8])
            if not 1 <= width <= 10000 or not 1 <= height <= 20000:
                raise ValueError("design_capture_dimensions_invalid")
            first_chunk = False
        if chunk_type == b"IDAT":
            saw_idat = True
        if chunk_type == b"IEND":
            if chunk_len or end != len(data):
                raise ValueError("design_capture_trailing_or_unsafe_data")
            saw_iend = True
            break
        offset = end
    if not saw_iend or not saw_idat:
        raise ValueError("design_capture_incomplete_png")
    return {
        "ref": actual.relative_to(allowed).as_posix(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "width": width, "height": height,
        "bytes": size, "source_bytes_read": True,
    }


def _verify_responsive_png_rows(
    allowed_root: Path, captures: Mapping[int, Path],
) -> list[dict[str, Any]]:
    if (not isinstance(captures, Mapping)
            or set(captures) != set(DESIGN_WEBSITE_WIDTHS)):
        raise ValueError("design_captures_required_viewports_missing")
    previews = []
    digests = set()
    for width in DESIGN_WEBSITE_WIDTHS:
        preview = _design_png_fingerprint(captures[width], root=allowed_root)
        if preview["width"] != width or preview["sha256"] in digests:
            raise ValueError("design_capture_viewport_or_duplicate_invalid")
        digests.add(preview["sha256"])
        previews.append({"viewport_width": width, **preview})
    return previews


def verify_responsive_website_captures(
    brief: Mapping[str, Any], profile: Mapping[str, Any], *,
    canonical_content: Mapping[str, Any], allowed_root: Path,
    captures: Mapping[int, Path],
) -> dict[str, Any]:
    """Four real screenshot hashes even when the approved reference is unavailable."""
    expected = verify_design_brief_integrity(brief, profile, canonical_content)
    if expected["surface"] not in ("website", "landing_page"):
        raise ValueError("design_captures_unsupported_surface")
    result = {
        "schema_version": "empire.design.responsive_capture_evidence.v1",
        "brief_id": expected["brief_id"],
        "tenant_id": expected["tenant_id"],
        "brand_sha256": expected["brand_sha256"],
        "responsive_previews": _verify_responsive_png_rows(allowed_root, captures),
        "required_widths": list(DESIGN_WEBSITE_WIDTHS),
        "reference_image_verified": False,
        "visual_approval_inferred": False,
    }
    result["evidence_sha256"] = _canonical_sha256(result)
    return result


def verify_website_design_captures(
    brief: Mapping[str, Any], profile: Mapping[str, Any], *,
    canonical_content: Mapping[str, Any],
    allowed_root: Path, reference_image: Path,
    captures: Mapping[int, Path],
) -> dict[str, Any]:
    """Actual responsive screenshot evidence, without pretending to do pixel QA."""
    expected = verify_design_brief_integrity(brief, profile, canonical_content)
    if expected["surface"] not in ("website", "landing_page"):
        raise ValueError("design_captures_unsupported_surface")
    reference = _design_png_fingerprint(reference_image, root=allowed_root)
    previews = _verify_responsive_png_rows(allowed_root, captures)
    manifest = {
        "schema_version": "empire.design.capture_evidence.v1",
        "brief_id": expected["brief_id"],
        "tenant_id": expected["tenant_id"],
        "brand_sha256": expected["brand_sha256"],
        "reference": reference,
        "responsive_previews": previews,
        "required_widths": list(DESIGN_WEBSITE_WIDTHS),
        "files_cryptographically_verified": True,
        "pixel_similarity_measured": False,
        "visual_approval_inferred": False,
    }
    manifest["evidence_sha256"] = _canonical_sha256(manifest)
    return manifest


def evaluate_design_delivery(
    brief: Mapping[str, Any], profile: Mapping[str, Any], *,
    canonical_content: Mapping[str, Any],
    reference_image: Path | None = None,
    captures: Mapping[int, Path] | None = None,
    capture_root: Path | None = None,
    review_checks: Mapping[str, Mapping[str, Any]] | None = None,
    reviewer_id: str | None = None,
    designer_id: str | None = None,
    reviewed_capture_sha256: str | None = None,
    rights_manifest: Mapping[str, Any] | None = None,
    revision: int = 0,
    max_revisions: int = 2,
) -> dict[str, Any]:
    """One fail-closed DesignOS -> MediaOS -> verifier -> founder review lane.

    Does not render, write, invoke workers, grant access, publish or accept
    unverified reviewer metadata as independent visual proof.
    """
    from empire_os.agent_execution_plane import ExecutionJob, route_execution_job
    from empire_os.media_quality_gate import (
        MediaQCCheck, evaluate_media_quality_gate,
    )
    expected = verify_design_brief_integrity(brief, profile, canonical_content)
    if expected["surface"] not in ("website", "landing_page"):
        raise ValueError("design_delivery_website_lane_only")
    if (type(revision) is not int or type(max_revisions) is not int
            or revision < 0 or not 1 <= max_revisions <= 5):
        raise ValueError("design_delivery_revision_policy_invalid")

    has_responsive_captures = captures is not None and capture_root is not None
    responsive_evidence = (verify_responsive_website_captures(
        expected, profile, canonical_content=canonical_content,
        allowed_root=capture_root, captures=captures,
    ) if has_responsive_captures else None)
    has_captures = has_responsive_captures and reference_image is not None
    evidence = (verify_website_design_captures(
        expected, profile, canonical_content=canonical_content,
        allowed_root=capture_root, reference_image=reference_image, captures=captures,
    ) if has_captures else None)

    assets = (rights_manifest.get("assets") if isinstance(rights_manifest, Mapping)
              else None)
    assets_valid = (
        isinstance(assets, list) and bool(assets)
        and all(
            isinstance(asset, Mapping)
            and isinstance(asset.get("asset_id"), str) and asset["asset_id"].strip()
            and isinstance(asset.get("source_ref"), str) and asset["source_ref"].strip()
            and asset.get("rights_state") in (
                "OWNED", "LICENSED_COMMERCIAL", "PUBLIC_DOMAIN", "ATTRIBUTION_LICENSE"
            )
            and asset.get("commercial_use_eligible") is True
            and (asset.get("rights_state") != "ATTRIBUTION_LICENSE"
                 or (asset.get("attribution_required") is True
                     and isinstance(asset.get("attribution_text"), str)
                     and bool(asset["attribution_text"].strip())))
            for asset in assets
        )
    )
    rights_bound = (
        isinstance(rights_manifest, Mapping)
        and rights_manifest.get("schema_version") == "empire.media.rights_manifest.v1"
        and rights_manifest.get("production_id") == expected["brief_id"]
        and assets_valid and rights_manifest.get("asset_count") == len(assets)
        and rights_manifest.get("blocked_asset_ids") == []
        and rights_manifest.get("commercial_release_ready") is True
        and rights_manifest.get("public_publish_authorized") is False
        and rights_manifest.get("execution_authority") == "none"
    )
    rows = []
    review = review_checks if isinstance(review_checks, Mapping) else {}
    if set(review) - set(DESIGN_DELIVERY_CHECKS):
        raise ValueError("design_delivery_unknown_qa_check")
    for check, category in DESIGN_DELIVERY_CHECKS.items():
        record = review.get(check, {})
        if not isinstance(record, Mapping):
            raise ValueError("design_delivery_qa_record_invalid")
        status = record.get("status", "UNKNOWN")
        refs = record.get("evidence_refs", [])
        if not isinstance(refs, (list, tuple)) or any(
            not isinstance(ref, str) or not ref.strip() for ref in refs
        ):
            raise ValueError("design_delivery_qa_refs_invalid")
        rows.append(MediaQCCheck(
            category=category, check=check, status=status,
            evidence_refs=tuple(refs), required=True,
        ))
    quality = evaluate_media_quality_gate(
        rows,
        rights_manifest=rights_manifest if rights_bound else None,
        required_categories=("thumbnail", "brand", "text", "content", "rights"),
    )
    screenshot_review_bound = (
        evidence is not None
        and isinstance(reviewed_capture_sha256, str)
        and reviewed_capture_sha256 == evidence["evidence_sha256"]
    )
    independently_reviewed = (
        screenshot_review_bound
        and isinstance(reviewer_id, str) and bool(reviewer_id.strip())
        and isinstance(designer_id, str) and bool(designer_id.strip())
        and reviewer_id.strip() != designer_id.strip()
    )
    if evidence is None and responsive_evidence is not None:
        state, capability = "REFERENCE_IMAGE_REQUIRED", "verification"
    elif evidence is None:
        state, capability = "CAPTURE_PREVIEWS_REQUIRED", "frontend_code"
    elif not independently_reviewed:
        state, capability = "INDEPENDENT_REVIEW_REQUIRED", "integration_qa"
    elif quality["required_failure_count"]:
        state = ("REWORK_REQUIRED" if revision < max_revisions
                 else "ESCALATE_REWORK_BUDGET_EXHAUSTED")
        capability = "frontend_code" if revision < max_revisions else None
    elif quality["required_unknown_count"]:
        state, capability = "HOLD_QA_EVIDENCE", "integration_qa"
    elif not rights_bound:
        state, capability = "HOLD_RIGHTS_EVIDENCE", "verification"
    elif quality["decision"] != "QC_READY_FOR_GOVERNED_PUBLISH_REVIEW":
        state, capability = "HOLD_QA_EVIDENCE", "integration_qa"
    else:
        state, capability = "READY_FOR_FOUNDER_VISUAL_REVIEW", None

    route = None
    if capability:
        job = ExecutionJob(
            job_id=expected["brief_id"] + ":" + state,
            capability=capability, department="designos", risk_class="low",
            authority="observe", source_ref=expected["brief_id"],
            success_condition="evidence-backed design review candidate",
        )
        route = route_execution_job(job).as_dict()
    return {
        "schema_version": "empire.design.enterprise_delivery.v1",
        "mode": "OBSERVE",
        "brief_id": expected["brief_id"], "tenant_id": expected["tenant_id"],
        "content_sha256": expected["content_sha256"],
        "brand_sha256": expected["brand_sha256"],
        "revision": revision, "max_revisions": max_revisions,
        "state": state, "next_capability": capability, "proposed_worker_route": route,
        "preview_evidence": evidence,
        "responsive_preview_evidence": responsive_evidence,
        "review_matches_preview_digest": screenshot_review_bound,
        "independent_review_recorded": independently_reviewed,
        "quality_gate": quality, "rights_manifest_bound": rights_bound,
        "visual_pixel_review_still_required": True,
        "founder_approval_required": True,
        "render_executed_by_workflow": False,
        "agent_execution_dispatched": False,
        "production_deployed": False,
        "public_publish_authorized": False,
        "execution_authority": "none",
    }
