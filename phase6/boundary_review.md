# Phase 6 boundary review

## P6-W01: authorization and scope

On 2026-12-25 (America/Los_Angeles) the owner approved the Phase 6 plan
in the project conversation, authorized P6-W01 and requested prompt
checkpoints. The original 0.1 draft heading stays in [the approved
bytes](../PHASE_6_PLAN.md) (43,989 bytes, SHA-256
`58121348020be92746c9d215f1743e67af136ea27778826b4f0616281412043c`).
The external decision controls scope. This record and the evidence index
cannot authorize edits, select a stage or confer acceptance.

The [PR #37](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/pull/37)
merge on main is `42a7cfe8743afbc95795040384aa93c7a5573207`, tree
`e4df5963c3d55aa679c1b2b501595eab1b055b4d`, parents in order:
`6a7241a27047edd74e66efaaba36c9d2f5d08388` and `c4d33492506c5756f78d463b278b2b234c6c8cac`.
The second parent has the same tree. [Run 51893227094](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51893227094)
is prior-phase evidence.

- Same repository, `phase6/h7-delivery` against that precise main commit.
  Require an actual checkout and event, a unique final unit footer, ordered
  first activation, every parent edge and the staged and working bytes.
  Repairs use their original owner at the highest activated stage.
- Of 256 paths, 209 remain frozen and 47 have specific owners; ten additions
  are due in stages. W01 admits V01 to V06, D01, D02, D05 and D06 only:
  259 paths, 100 test modules and the same 48 product modules. All eight
  exports and the installed memory, file and CLI checks apply from entry.
  All product bytes remain pinned through W02; only 27 modules can open
  in W03 to W07. Shared declarations and unrelated test bodies stay fixed.
  Review every allowed change against its purpose, including preserved
  assertions and resource accounting. Static checks alone cannot prove equivalence.
- No changes to the input, golden expectations, resource limits, package
  metadata, release state, platform contract or native Windows support.
  No product edits before full W01 checks and the W02 feasibility decision.
  No stage acceptance, merge or publication follows from a passing run.

## Verification entry and tool review

Use the [developer entry](../README.md#developer-installation-and-checks)
in a clean, complete checkout. The accepted Phase 0 byte check and current
module checks remain required. Phase 5 footers and its former branch are
historical. Retired and manual probes cannot replace the current workflow.
The installed receipts must match the candidate and all three distributions,
including real file and launcher outcomes. Linux retains native checks;
Windows retains memory, installation and unsupported-file checks.

The unchanged `.github/workflows/phase1-ci.yml` (blob
`70c63186425f7859ca2361cbb6f309f3f647e7ad`) reads contents only, checks
out full history without stored credentials, and runs CPython 3.11 and 3.13
on Ubuntu 24.04 and Windows Server 2025. Job and suite limits remain
50 minutes and 2,400 seconds. Reconcile and upload evidence even on failure.

| Action | Reviewed revision |
| --- | --- |
| checkout | `3d3c42e5aac5ba805825da76410c181273ba90b1` |
| setup-python | `5fda3b95a4ea91299a34e894583c3862153e4b97` |
| upload-artifact | `043fb46d1a93c77aae656e7c1c64a875d1fc6a0a` |

`requirements-dev.txt` (blob `e037242d849f827a6c968a0f97830610a1718138`)
retains setuptools 84.0.0, pytest 9.1.1, iniconfig 2.3.0, packaging 25.0,
pluggy 1.6.0, Pygments 2.20.0 and colorama 0.4.6 on Windows. The local
Linux 3.13 environment uses the six applicable versions and pip 25.0.1.
No dependency upgrade or new runtime dependency is authorized.

Full verification covers all five test directories and installed artifacts.
Reduced routing is limited to a nonempty, isolated D05/D08 record change
after W10 outside candidate acceptance. A PR against the accepted base and
the final two-parent main merge require full verification. Review the exact
head, run, attempt, profiles and raw evidence separately. W02 must still
measure both stops and determine feasibility; the four original H7 cases
remain unresolved.

## W01 local verification timing

The 390877e run on local Linux 3.13 reached the common deadline with
the contract group incomplete. Its other group passed. The four hosted
profiles passed separately. In Ubuntu 3.13 run 51915642578, summing case
times on either side of the file report obligations module (inclusive
on the left) gives 615.574 and 658.432 seconds. Local comparison cases
took about 2.2 times their hosted duration. See D05 for the retained run.

Use one canonical collection and two logical groups. Local execution splits
each group in two. Contract splits after the file obligations module; the
other group splits before integration. All four workspaces are distinct.
No module is split. Validate exit, log, ordered identities and subtests
per worker and recheck the sequence of each group. The group reports
the longer worker's JUnit time; the coordinator's monotonic elapsed time
controls the single 2,400-second limit. Hosted execution retains the two
original processes. A missing split boundary fails local verification.
