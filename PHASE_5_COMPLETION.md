# Phase 5 Linux file audit candidate

**Development handoff, December 25, 2026 (Pacific).** Full verification,
owner acceptance, merge and release are separate decisions. Check
[PR 37](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/pull/37)
for the actual candidate SHA, run links and the subsequent review. A
checkpoint or a package built here does not approve the candidate.

## What to try

Use the [Linux example](README.md#command-line) or call
[`audit_file`](README.md#file-audit-on-linux). One caller-selected JSON
dossier enters the existing analysis engine. A successful publication
creates a new private directory containing `report.json` and `report.md`.
Check the exit code and the document states before interpreting a result.
A diagnostic pair can be complete even when the input was rejected.
An existing directory is never replaced. Inspect the destination after
an uncertain outcome. Private staging residue is possible; automatic
recovery and crash durability are outside this claim.

The [active scope decision](phase5/boundary_review.md#active-scope-amendment-linux-file-auditing-only-2026-12-25-pacific)
limits file audits to a controlled local 64-bit Linux/glibc environment
supporting no-replace directory rename. Windows file auditing is out of
scope. Portable in-memory auditing remains available. Correctly formed
Windows file requests stop before file work with exit 4; malformed calls
produce usage errors. The old Server 2025 investigations, error 87, and
lack of Windows 11 qualification remain recorded. There is no pending
Windows implementation milestone.

## Evidence available before candidate verification

* [Implementation checkpoints](phase5/implementation_evidence.json) give
  the actual parent of each change, including failures and repairs. The
  accepted base is `6a7241a27047edd74e66efaaba36c9d2f5d08388`. The
  [original plan](PHASE_5_PLAN.md) and frozen semantic oracles are preserved.
* [Coverage index](phase5/file_contract_coverage.json): five Linux
  development batches (20, 60, 16, 52, 80) exercised all 228 IDs. The 49
  single-property changes and eight distinct input changes are included in
  those rows. The 67 field inputs took 71 real file calls and 71 subprocess
  calls across the five processes. Registry checks bring the distinct
  constructor/input count to 74. There are 92 registry dispositions, including
  three prohibitions, and two separate denied-route regressions. No count
  includes reuse of observations between processes. The mapping tables
  identify inherited component controls and their limits.
* The four original H7 files each passed input validation, then reached
  WU9-L11. No report pair was published; CLI exit 3. R14 did not trigger.
  A complete H7-01 fraction, membership and rendering remain unverified.
  The fixed 60-second guard and work ceilings still apply.
* The [first integrated CLI run](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51852880192)
  exposed the missing owner marker and a direct-construction message
  incompatible with a frozen resource test. The Windows refusal module
  regains its literal owner. The sealed constructor retains the Phase 4
  wording mentioning only `audit_bundle`; the supported file API provides
  the same report through `AuditReportSummary.document`. No new report
  constructor or alternate analytical path was added.

## Pending on the final SHA

1. Verify all parent edges, source scope, frozen bytes, actual head and tree.
   Use the [full local entry](README.md#developer-installation-and-checks)
   with an empty evidence directory. Both pytest groups share 2,400 seconds.
   No earlier development run is credit for this gate.
2. Reconcile the four hosted jobs, their logs, original XML, collection,
   module checks, tests and subtests, elapsed time, exit records and package
   inventories. Retain failed and superseded runs. Linux 3.11 and 3.13 each
   need genuine protected-root, contention, failure, field, API and CLI
   evidence. Windows Server 2025 on the same minors needs the portable
   checks and file refusal only.
3. Check all 48 installed modules and all three isolated installations
   (wheel, source distribution, rebuilt wheel), six inventories, launchers,
   memory reports, conflict preservation and both encodings. Uploaded
   receipts are not the original build archives or GitHub event bytes.
   A matching SHA alone does not prove the receipts.
4. Record outstanding gaps in the PR. G01 through G11 require actual
   corroboration. G12, merge and any release are future owner decisions.

## Excluded or deferred

Native Windows file transactions, automatic remote retrieval, automatic
anonymization, publication and dependency changes are outside this work.
No whole-archive reproducibility, Windows 11 validation, full original H7
result or general availability is claimed. Reopen the owning contract for
any change to the measurement oracles, supported hosts or resource ceilings.
