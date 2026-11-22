# Existing Buyer Scout and LinkedIn timer cadence — 22 November 2026

Authorised request: shorten the interval between existing runs; no new platform, service or independent search budget.

Original timers: `/etc/systemd/system/empire-buyer-acquisition-scout.timer` and `/etc/systemd/system/empire-linkedin-revenue-department.timer`. Both originally used `OnUnitInactiveSec=30min`.

Implemented: Both timer descriptions and `OnUnitInactiveSec` changed to `15min` in `/srv/empire_os/deploy/systemd/` source and matching root-owned `/etc/systemd/system/` installed timer files. The existing `OnBootSec`, `AccuracySec=2min`, persistence, dependencies and service execution definitions were preserved.

Validation: Source and installed checksums matched before changing. `systemd-analyze verify` accepted the new timer settings (with an unrelated pre-existing unit warning). `systemctl daemon-reload`, timer-only restart and effective `OnUnitInactiveUSec=15min` readbacks succeeded for both timer units. Timers are active with no duplicate units. Timer activation triggered a Buyer Scout cycle at 20:10:12 UTC; service-cycle success requires a separate post-run receipt.

Cadence semantics: `OnUnitInactiveSec=15min` schedules the next run about 15 minutes after the service exits, plus the pre-existing two-minute accuracy coalescing allowance. It is not an exact 15-minute start-to-start clock schedule. systemd does not start a second instance of an already active oneshot unit.

Provider permissions: Scout Brave credential remains unset, with separately enforced 30-minute free-provider reservation ledgers. LinkedIn source-health requests retain the original budget controls. Faster refresh never confers contact rights, buyer acceptance, permission to send or paid-spend authority.

Rollback: Original installed and source timer files are backed up under `/home/ubuntu/empire_research/buyer_scout_timer_cadence_release_20261122/` as `*.original.timer`. Restore only the two original timer files, then run `systemctl daemon-reload` and restart only the two timer units to return to the previous 30-minute cadence. Do not restart the Scout and LinkedIn services merely to revert timer settings.

Source control: `review/buyer-scout-15min-cadence-20261122` contains the timer-only change. The unrelated canonical owner working-tree code remains untouched.

## First post-activation scheduled-service receipt

At 20:10:12 UTC on 22 November 2026, restarting the two timer units triggered the existing Scout and LinkedIn service sequence. Both completed with `Result=success` and `ExecMainStatus=0` at 20:13:01 UTC. Scout wall time was 2 minutes 48.517 seconds, within the original ten-minute limit.

The persisted `scout_latest.json` was regenerated at 20:12:24 UTC with 12 research candidates; 12 input intent-seed domains, two final candidates with `intent_signal_id`, `outbound_sent=false`, `database_write_performed=false` for the Scout snapshot and `execution_authority=none`. The LinkedIn snapshot was regenerated at 20:13:01 UTC with 12 review candidates and `outbound_sent=false`, `execution_authority=none`. Its separate scheduled service also finished successfully.

The ordinary downstream review-readiness stage logged `database_write_performed=true` for existing review evidence, `canonical_promotion_performed=false` and `outbound_sent=false`. Do not generalise the Scout snapshot's no-write flag to the full scheduled service, which already includes reconciliation and persistence stages. These research observations do not prove an accepted buyer, permission to contact, a transaction or revenue.

The read-back next timer firing was 20:28:01 UTC, consistent with 15 minutes after completion (plus the original time coalescing tolerance). No additional timers, services or budget changes were made.

## 20:22 UTC — regression assertions reconciled

The 15-minute release was correctly activated in both original systemd timer files, but three pre-existing tests still asserted the old `OnUnitInactiveSec=30min`: `test_linkedin_revenue_department_systemd.py`, `test_buyer_acquisition_scout_systemd.py`, and `test_buyer_scout_research_hook.py`. The unrelated `empire-buyer-scout.timer` remains on its separate original 30-minute cadence, so its tests were not changed. The three affected assertions were updated to `15min` in this cadence owner branch and the original owner source, without further timer or service changes. Original timer source and installed copies remain byte-identical. Active-tree combined suite including tests for original Buyer Scout, both timers, outbound governor and source attribution: **251 passed**. No broad repository reset, no unwanted owner edits and no outbound authority.
