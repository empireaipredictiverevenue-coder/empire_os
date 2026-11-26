# Empire AI website replacement — founder-controlled activation

**State (22 November 2026):** EXACT_RELEASE_PREFLIGHT_PASS_NOT_LIVE. The old website remains served. No DNS, database, checkout or external publication was modified by staging.

**Founder authorization:** Replace the old corporate visual site with the reviewed DesignOS cinematic candidate. Keep legal, buyer-roofing, homeowner guides, data brokerage, revenue tools and indexation policies unchanged. This is NOT approval to enable payments, buyer routing or automatic outreach.

**Code owner:** original DesignOS/Stitch branch commit `91d65af136d7849553adb6b5a8d814e47f5ff76c`.

**Candidate:** `out.candidate`, 1,078 static files: 15 new/updated corporate HTML pages, 13 original protected HTML routes byte-identically retained, retained original Next/legacy assets. One existing public gateway with finite byte-pinned art/routes/sidecars; NO duplicate public service.

**Verification:** exact 1,078 candidate file SHA manifest; exact 932 current live file SHA manifest; 96 audited imagery/brand asset pins; 64 Next RSC pins; 28/28 real Chromium navigation/image/CSP/browser cases PASS, including desktop/mobile, 6/6 real click navigation PASS; 2 existing homeowner guide CSP hydration failures fixed with source-derived inline script hashes (no content/indexation changes); live checkout product catalog/tiers GET 200, payment_execution=false; no buyer POST; foreign hosts and unpinned art 404; rootless isolated gateway preview port 8127 and temporary GET-only browser proxy port 8128. Offline atomic rename-exchange plus inverse tested PASS. Read-only production preflight PASS.

**Only remaining authorised operator action:**

    sudo /srv/empire_os/.venv/bin/python -B /home/ubuntu/empire_releases/cinematic_website_release_20261122/activate_guarded_website_20261122.py --apply-founder-approved

The operator requires real root privileges to atomically exchange the original static directory and install the last-priority additive systemd drop-in for the SAME `empire-public-gateway.service`. The connected remote command facility blocks sudo. It is not permitted to bypass this control.

**Successful receipt:** `/var/backups/empire-website/cinematic-publication-20261122/live-publication-receipt.json`, `status=LIVE_LOOPBACK_ROUTES_AND_ART_VERIFIED`. The operator independently backs up all original live HTML/assets and keeps a byte-exact original static rollback at `out.candidate` after the exchange. It verifies site hashes, all 96 art routes, original payment-off checkout, first-party site pages and preserved roofing/legal content. Any failed verification reverses the swap, removes the additive drop-in and restarts the unchanged original service; it never changes DB, DNS or a payment gate. External Cloudflare/browser readback remains independent after operator success.

**Publication assertion:** Never report `LIVE` from a staged build, isolated port or preflight. Require exact root receipt + current public HTTPS evidence.

## Independent production verification: 22 Nov 2026
Founder supplied root operator success receipt: LIVE_LOOPBACK_ROUTES_AND_ART_VERIFIED; publication 1,078 candidate files, rollback 932 previous files preserved, payment execution=false, no buyer POST and no outbound mail.

External HTTPS independently verified after publication:
- All 15 newly published corporate HTML routes match exact reviewed release SHA-256 digests (including homepage, About, Buy, Commercial, Predictive Revenue, Industries, six industry hubs, Solutions, Lead Exchange and Buyer Readiness).
- 28/28 real Chromium desktop/mobile direct-visit browser cases PASS: zero runtime JavaScript errors, missing images, unexpected HTTP failures, or horizontal overflow. Evidence public_https_browser_qa/receipt.json.
- 6/6 actual user-click navigation journeys PASS: all destinations/anchors reached; zero non-prefetch HTTP failures, JS errors, payment/POST side effects. Four optional Cloudflare speculative prefetches intentionally returned 503 with cf-speculation-refused: prefetch refused: not eligible; these are expected and followed by successful GET 200 actual navigation, not customer-visible route failures. Evidence public_https_browser_qa/navigation_corrected_receipt.json.
- All 26 sitemap URLs return direct HTTP 200 without a redirect. Evidence public_https_sitemap_receipt.json.
- Read-only checkout/catalog and Exchange tiers HTTP 200; checkout process online with payment_execution=false and revenue_recognition=false.
- Two previously truncated image assets return their full 2,026,739- and 2,134,969-byte size over public HTTPS. Root backup receipt and unchanged original rollback inventory recorded by founder-supplied operator result.
- Public site and checkout services active, homepage and buyer routes work externally. No privileged post-release changes were performed in this read-only acceptance.

Separate follow-ups (not falsely included in this release signoff):
- https://www.empire-ai.co.uk/buy currently returns 200 identical apex HTML rather than 308; its canonical is apex. Restore canonical www-to-apex redirect through the original Cloudflare routing owner without changing website bytes.
- The preserved legal/privacy and terms pages have no canonical tags; exact legal HTML is protected, so coordinate a distinct legal/SEO-reviewed correction rather than edit this release or relax pins.
- Brand SSOT / Company Facts, roofing design alignment, authenticated buyer portal, end-to-end live buyer enquiry/CRM/payment execution, and real-user Core Web Vitals optimisation remain distinct workstreams. Buyer/member portal and finance controls were not activated by the website release.

Evidence files remain in this existing release directory. This verification is the source of truth, not a claim of founder final visual signoff or completed commercial pipelines.
