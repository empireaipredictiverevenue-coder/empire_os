# Original NYC DOB NOW source-owner integration — verified recovery

Date: 22 November 2026. Owner: original EmpireOS Construction Intelligence / Data Brokerage source module. Scope: narrow source-quality correction and a single read-only official job verification. No new agent, scheduler, product, source entitlement, contact access, paid request, or deployment.

## Completed in original source owner

- Integrated the previously isolated and tested 40-row page boundary guard into `/srv/empire_os/empire_os/lead_sources/nyc_dobnow.py`, preserving pre-existing retry, date-partition and cursor changes that were already present in the original owner's active source file. The original pre-guard source bytes were preserved privately at `/home/ubuntu/empire_research/nyc_dobnow_pre_guard_owner_preserved_20261122.py` with SHA256 `725285191a1a34493d5927fd197866fcbaabf7089a7d84fd1afc7a3004cc1e0a`.
- Default page reads now check official work-permit count for first/last boundary jobs and hold partial classifications. Day-partitioned `:id` keyset reads check every visible job against a grouped official count and keep the raw cursor even when all jobs are held. These remain observe-only, bounded, official-source reads.
- Added `current_event_sample(issued_day=..., exact_job_ref=...)`, an explicitly scoped **single public job** completeness review. The public ref must match the existing DOB NOW identifier format and the issuance date must lie inside the existing lookback window. It cannot be combined with an existing cursor or offset. It retrieves only the existing permit fields; independently confirms the full official row count is between 1 and 40, checks every returned permit refers to the specified job, then reuses the original filings, date, geography/BIN/BBL and issued-status cross-checks. Any missing or inconsistent row fails closed; this path does not grant output, contact or sale authority.
- No original job/site/CRM/tenant/customer snapshot was overwritten. Existing private 32-case source-cohort discrepancy evidence remains as an immutable historical readback, not silently edited to claim previous correctness.

## Live official verification

Original read-only source owner, dated **22 November 2026**, checked the original NYC DOB NOW Permits and Filings datasets for public job `B01324244-S2` (19 November 2026 first permit issuance day). The read found **3/3** official initial-permit rows, matched the original filing, and returned the full source classification: **Earth Work, Foundation, General Construction**. The previously incomplete one-work-type classification is no longer emitted by this explicit verified source review. No identity, buyer interest, actual construction progress, licence grant, delivery, recognised revenue or sale is inferred.

Machine evidence: `docs/commercial/EMPIRE_DOBNOW_ORIGINAL_OWNER_LIVE_RECOVERY_RECEIPT_20261122.json`, with source SHA256 and original official response digests. Integrated source SHA256 at receipt creation: `55f029fad321e8cdd3e90fa866295271de630bd49e92cbc79587685d28d82c2c`.

## Acceptance evidence and remaining commercial gates

- Original three source owner test modules plus exact-job recovery regression module: **63 passed and 7 subtests passed**.
- Isolated existing four-workspace Commercial Intelligence product suite after source integration: **166 passed**.
- Separate live standard-page and date-partitioned original source reads succeeded. Live date-partitioned pagination correctly withheld partial work-type sets; an explicit job-scoped review returned the complete three-class set.
- No additional source schedule, website route, email, CRM write, database migration, payment, production service restart, source redistribution, or paid model execution was made.
- The read-only correction is applied to the original source module on EmpireOS. **It is not evidence of an approved commercial source dataset, customer-facing release or paid sale.** Customer display or fulfilment requires original source-rights review, tenant identity and buyer permission, verified delivery, and founder's existing publication/finance gates. Historical original source snapshots are not rewritten.

This ends the known **source-classification engineering defect** for the verified single-job case while preserving incomplete-case suppression in normal scans. It does not claim every NYC filing was verified, nor that the remaining broader buyer/customer conversion problem is resolved.
