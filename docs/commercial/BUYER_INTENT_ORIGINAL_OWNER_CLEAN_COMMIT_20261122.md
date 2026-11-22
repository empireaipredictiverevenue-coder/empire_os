# Buyer intent research slot + signal quality — original-owner clean commit

**Date:** 22 November 2026. **Scope:** EmpireOS existing Buyer Scout, Signal Inbox bridge, LinkedIn Revenue Department. No new service, outbound route, third-party Sellbird code or scheduler.

## Source custody

Main production owner branch `agent/data-cloud-wave4` at `22906b3ac` holds extensive unrelated uncommitted work in `empire_os/buyer_acquisition_scout.py`. The reviewed integration was already applied to that working tree and is running as source on disk. To prevent that owner's 649-line delta being accidentally committed or reset, this source-control branch was created from a clean copy of main HEAD and contains **only**:
- A 13-line Buyer Scout call to the already existing Signal Inbox bridge for up to two rotating existing intent-probe slots;
- The pure helper `reserve_intent_scout_research_slots` in `intent_seed_bridge.py`;
- Existing LinkedIn Revenue Department filtering of stale, invalid-confidence or timezone-ambiguous observations;
- Targeted regression tests for both.

No unrelated owner modifications are included in this commit. The live owner working files have not been touched by the clean-commit preparation.

## Tests and genuine data

- Clean commit worktree original suite (Buyer Scout, intent bridge, LinkedIn, Sales Director, Outbound Governor, relationships): **220 passed**.
- Previously applied main production-owner *on-disk code* with its other changes: **226 passed**.
- In the active owner tree a read-only bounded run used 12 genuine stored intent seeds and 81 genuine public/official research seeds, disabled paid/live discovery, and performed 12 actual public site probes; two intent sites succeeded and yielded two research-only candidate packets. No mail/CRM/payment action.
- The clean commit worktree also exercised the same genuine stored seeds with site probes **mocked**, achieving 12 selected probes / 2 intent sites / 2 research-only candidate packets, no writes or send.
- No live scheduled-run readback after application has occurred; the last saved source snapshots at 19:53 UTC predate integration.
- The two candidates have **not** been verified as buyers, authorised outreach contacts, contracts, or realised revenue.

## Owner reconciliation

Use this branch's narrow commit as the source-control artifact when the canonical Buyer Scout owner reconciles its current uncommitted files. Do not overwrite, stash, reset or commit the owner's unrelated delta in order to integrate this one. Original source custody, founder release gates, data rights and outbound approval remain unchanged.

**Completion status:** clean isolated source-control candidate + real read-only proof. Original production source on disk is updated; scheduled canary, production-owner acceptance and canonical main commit remain separate.

## 22 November 20:22 UTC — community-link attribution correction

A read-only inspection of the original Signal Inbox showed that **22 of 225** Reddit/community-intent observations supplied a link-based Buyer Scout domain under the earlier score-only rule. Two sites in the first accelerated live Scout run were `gotemail.net` (a product-launch announcement) and `hackermrr.com` (an editorial website mentioning someone else's product), not source evidence that these companies were purchasing lead-generation services. Media, platform documentation and third-party links were also included in the 22.

The original `intent_seed_bridge.py` now requires the post to explicitly mention the candidate domain, contain a self-attributed business/product claim and express a first-person customer-acquisition/commercial need in the same clause. Platform infrastructure and media hosts are excluded. All source records remain preserved in the original Signal Inbox; only research-only Scout nomination is gated. Even a positive nomination is labelled `POSTER_SELF_CLAIM_NOT_VERIFIED`, with `outreach_authorized=false` and `execution_authority=none`.

This conservative rule reduced the current saved-source projection from **22 domains to 1**, `assetjay.com`, a self-claimed product with a first-person request about finding users. The one nomination is NOT a confirmed buyer or approved recipient. Promotional posts, third-party editorial links and ordinary site references cannot be silently promoted. New tests cover these cases, and 231 scoped regression tests passed in this clean worktree. The same two-file correction was applied to the original active owner source with recorded SHA256 backup and no service/timer restart; 251 combined tests then passed in the active tree after correcting the existing cadence assertions. The next ordinary scheduled run remains the final runtime readback gate.
