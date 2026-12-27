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

## P6-W02: restricted experiment (2026-12-26)

Continue only with a minimal W03 raw lookup experiment. The four original
audits remain undelivered. The necessary work established so far fits the
ceilings, but no measured whole-run path to completion is known. No entry
to W04 on this evidence. No change to product, limit, scheduling, inputs,
expected results, publication, workflows or Windows support in W02.

### Reproduce and interpret

From a clean Linux checkout on the pinned interpreter and protected local
volume, run `PYTHONPATH=src python -B tests/integration/test_h7_costs.py`.
The 13 JSON lines cover calibration, a small complete file/CLI pair, four
originals and seven isolated jobs. [The cost record](h7_costs.json) binds
the replay, stage totals, ordered key digests, multiplicities, first and
second refusals, time and quota margins. It is descriptive. Tests do not
consult these numbers. The external W02 bundle contains the raw stream,
the structural counter, the lookup probe, the cost calculation and
per-node suite timings. Recompute with `python -IB w02-floor.py CHECKOUT`
and, from the checkout, `PYTHONPATH=src:tests/integration python -B
../w02-heat.py` for the corresponding side-by-side layout.

The exclusive stage ledger counts each accepted charge once. Job ports
overlap those stages; a committed cell group need not finish a job. The
first rejected request costs zero. In all 16 in-process original runs
M001 committed the inventory; M002 used exactly 1,000,000 and failed
before committing. Its next requests in case order were 5, 1, 1 and 1.
The cause survived the second refusal during interrupted assembly. No
later job, final disclosure, report conversion, encoding or write ran.
The four independent file commands exited 3 with no destination. Their
internal counters are unknown. File path lengths can change exact tails.

| Case | Jobs / slots | Public used at first refusal | Public final request / left | File final request / left | Interrupt assembly, public |
| --- | ---: | ---: | ---: | ---: | ---: |
| H7-01 | 275 / 913 | 5,012,999 | 4 / 1 | 1 / 0 | 4,762,692 |
| H7-V01 | 275 / 913 | 4,993,665 | 1 / 0 | 5 / 2 | 4,783,715 |
| H7-V02 | 284 / 940 | 5,234,918 | 1 / 0 | 13 / 10 | 4,537,069 |
| H7-V03 | 284 / 940 | 5,190,170 | 2 / 0 | 22 / 18 | 4,584,059 |

The complete memory calibration bracketed two detailed runs with two
owner-only captures. All used 3,730,634, with identical witnesses and
identical JSON and Markdown (219,712 and 302,556 bytes). Wall times
3.221, 6.321, 5.286 and 4.608 seconds imply a noisy +1.889 s difference
in pair means, including host contention. No correction was subtracted.
The stopped original meters retained at least 47.94 s on the 60 s clock;
their zero job margin and 0 to 18 remaining global units explain the
failures. Completed H7 time and worst job demand remain unknown.
The small file API used 3,742,511 including 2,458 for writing; the real
command exited 0 and both on-disk digests matched. A controlled two-stop
test and an independent 16,777,217-byte CLI input protect failures even
if later optimizations change natural progress.

### Disjoint minimum and stress tests

For a complete audit, let J be job count, A the M014 count, G = A - 9
(full claim and no subjects), U the union of their seven documentary
contexts excluding the inquiry, H = 7G and L = H(U+1). Count only
R = 50 + 4(55) + 3A anchored results and K = 3(50) + 11(220) + 30A
prerequisite checks. Charge W = 2H + 110 witness occurrences and
M = L + 2H members, counting only six additional component copies after
the owner for each group of seven. The structural counter follows
analysis/context, evaluator_lineage and reporting/assemble, taking
required keys from the report schema. It counts the native subtrees at
actual depth, omits surrounding delimiters and charges each selected
output value just once (X). The public domains, capabilities, results,
checks, findings, selected members and native payload do not overlap.

Sum: 1,024 reserve + input values + indexed entities + 3J (spec, start,
finish) + private field links + 3 finalization/encoding entries + W + M
+ X + twice the separately rounded 256-byte blocks for each format
(encode and verify). No observed implementation total enters this sum.
For a separate pressure scenario substitute four visits for one. Neither
model accounts for most sorting, work on references or full report bodies.

| Necessary operations, conservative | Current observations | Optimization estimate or stress case | Still unknown |
| --- | --- | --- | --- |
| Admission: one input traversal, entity entries, one spec per job | Public through plan 3,598,206 to 3,801,530 including reserve | 51,141 to 53,935 fewer units if candidate literal scans cost 8 each | Actual paid dispatch, setup, storage and hit rate |
| M002: start, finish, all required field links | First isolated job spent 1,000,000 | 702,912 on that prefix if two hot sites halve | Unreached tail, late conflicts, other scopes |
| M008: 55 pairs, 220 results, 110 traces | First pair spent 1,000,000 | 710,240 under same sensitivity | All other pairs and remaining work on first |
| M014: three fields per anchor and repeated documented members | Four sampled operations stopped at 999,976 to 1,000,000; inquiry finished at 177,276 | 749,045 to 769,204 for stopped prefixes; 121,441 for inquiry | Full distribution, late work, findings, other witnesses |
| Completed report: selected values plus two block passes per format | Small public finalization through verification 3,400,226; file through write 3,403,694 | Four visits per selected value as an alternative stress case | All full H7 render, verification and write costs |
| Interrupted report: close the plan, account for missing slots, retain first cause | Public nonresults 218,034 to 223,283 plus failed assembly above | Even halving public assembly leaves over 2.26M on that prefix | Later assembly, diagnostic and publication behavior after more progress |

Each isolated estimate halves only the combined accepted charges attributed
to `_string_lengths` and `_byte_work` on that H7-01 sample. These are
sensitivities, never proposed price cuts or predictions of completion.
Do not add samples together. The detailed ledger gives the individual
sites and unused capacities, including the additional failed requests.

| Case | Global floor | W / M minimum | JSON / Markdown minimum bytes | Public / file average available* | Public after lookup estimate* |
| --- | ---: | ---: | ---: | ---: | ---: |
| H7-01 | 1,374,291 | 2,280 / 52,080 | 18,978,697 / 32,678,062 | 6,906 / 4,977 | 7,093 |
| H7-V01 | 1,374,289 | 2,280 / 52,080 | 18,978,697 / 32,678,062 | 6,976 / 5,047 | 7,163 |
| H7-V02 | 1,453,605 | 2,406 / 55,104 | 20,160,724 / 34,655,536 | 5,080 / 3,114 | 5,270 |
| H7-V03 | 1,525,187 | 2,406 / 57,400 | 21,382,196 / 36,599,264 | 4,512 / 2,565 | 4,700 |

\* Keep observed spending through M002 entry, reserve W + M, four visits
per selected value and the two byte passes. Divide what remains by J - 1,
including subsequent dispatch but excluding the reserved charges. Assume
zero other delivery work. The small-case reserve in the ledger is an
alternative scenario. The largest minima still leave differences of
17,594 witnesses, 42,600 members, 45,726,668 JSON bytes and 30,509,600
Markdown bytes below the caps. Those are upper bounds on possible slack.

### Entry and rollback

The historical local and four hosted W01 suites had 749.569 to 1,216.576
seconds left out of 2,400. The local W08/W14 installation nodes consumed
78.004/340.976 seconds. W14 includes its own H7 calls. D03 splits the
20 selected nodes per environment; parallel durations cannot be added
as wall time. New controls and changed execution paths require fresh
candidate receipts. Windows Server evidence covers memory, installation
and file refusal only.

For W03 first try one internal immutable field lookup with a known key.
The lookup probe identified string objects identical to literals in the
immediate callers. Identity is only a sampling heuristic. Never infer
trust from identity or skip validation on user data. The eight-unit
hypothesis is a sensitivity parameter; pay every actual operation.
Measure net cost on identical work, including construction and consumption,
and retain ordered keys, multiplicities, members, fields and refusal
order. Reject regressions or roll back the prototype. Even the estimated
preparation savings fall far short of the high-frequency job gap. If
there is still no defensible route after the restricted test, stop and
present the results for a separate decision. Keep the existing safe stop
and all four unmet delivery obligations. Any resource or semantic change
requires separate review under the approved plan.

## C3 resource decision and W05 diagnostic scope

On 2026-12-26 (America/Los_Angeles) the owner separately approved option C
in the project conversation: measure complete audits first, adjust limits
proportionately, keep the safeguards and continue W05. The approved P6
plan bytes, W02 schedules and original guards remain the reference for
the standard profile. This record supplies no authority to a checkout.
No approval of Phase 6, merge, packaging or release is implied.

### Measurement, security and rollback

* The first two bounded development measurements used private source copies,
  a real monotonic clock, real local protected files, an unchanged single
  serial ledger per invocation, 4,000,000,000 total units, 12,000,000 per
  job, 2,400 seconds, 40,000/400,000 witness/member caps and 192 MiB per
  format. Each process also had 2,304 MiB address space and a CPU limit.
  These diagnostic allowances are not production or acceptance settings.
  The isolated finalization reproducer is not an end-to-end measurement.
* PC03 and PC11 must account for the complete, actual absence search,
  including the reviewed assertions, without selecting them as qualified
  comparison members. The PC03 repair is P13, W04. The first attempted
  PC11 correction added an unwanted target selector to the no-subject,
  no-candidate case: 3 failed, 211 passed across comparison, review,
  assembly and the original public interruption. Requiring an actual
  subject or assessment scan restored the independent Phase 4 expectation
  (6 focused tests passed, including the 3 failures). Do not refresh
  expected bytes. Keep the assessment state, selector and native source
  distinct from a grant, evidence of independence or a qualified basis.
* A completed correction route can have no gap Finding. Keep an eligible
  supplied channel path as an attributed observation at its own exact
  scope using only associated M011 basis, never a citation, derivation,
  threat assignment or proof of authority. Only the original, separately
  linked authorization Result can establish that stronger claim. Preserve
  denial/absence controls. Narrow finding matches by scope anchor first;
  always compare full bodies, preserve order and check all payloads.
* Preserve the existing profile on every default call. Large offline work
  is opt-in only from the trusted invocation. No numeric settings, input
  extensions, callbacks, environment variables, automatic retries or
  per-job restarts. Admission and planning retain the original clock and
  ceilings; only accepted inputs are eligible. Extra execution time
  increases denial-of-service exposure if a host grants it indiscriminately.
  Never forward a dossier's options into the invocation. Use one local
  invocation per available resource allocation, in a private directory.
  RAM measurements are observations, not an OS memory guarantee.
* Keep L01 through L10, witness counts, exact 256-byte accounting, one
  1,024-unit reserve, first cause, cooperative cancellation, refusal to
  overwrite, atomic pair, postcommit truth and no network access. Stop
  before extending a retained collection beyond its limit. Existing tools
  can continue to use the default invocation, without any data migration.
  A reviewed revert of the whole C3 change restores the earlier safe interruption.
  No field, schema, denominator, task count, platform, package or build
  configuration is added. The known time-specific qualification and
  target-scope issues in D03 still need independent acceptance evidence.

### Limited implementation inventory

For W05 the C3 delta is confined to exact predecessors and successors in
`src/source_integrity_toolkit/`: `runtime/resources.py` (bounded ledger),
`runtime/boundary.py` (trusted job binding, retained volume and profile
selection), `api.py` and `cli.py` (exact bool flag and command switch).
Measurement also identified two prerequisites in the existing P21
`analysis/human_review.py` and P23 `reporting/assemble.py`. Only the scan,
route and matching changes above are in scope early. No general early
activation of W06 or W07. V01 and V02 must check the entire pinned
transition against its actual parent, reject partial/transplanted and
edited variants, and still run dependency and source-effect checks.
D06 documents invocation and boundaries. N01/N03 and D03/D05 cover
measurements, small controls, failures, regressions and lineage.

The observed pre-encoding maxima are 284 jobs, 996 pre-coalescing Results,
2,519 Findings and 848 detached witness records, 212,830,772 units
entering finalization, 1,353,995 units for a context task and 6,282,206
for a provenance task including finish. A 352-job, 5,376-cell guard
bounds the retained inventory; 260 million units through the job loop
and 1,650,000/7,600,000 per M014/M015 leave roughly 20 to 24 percent
over the corresponding peaks. Every other job keeps 1,000,000. Witness
retention peaked at 6,844 and 80,941 members including assembly; keep
20,000 and 100,000. These are prefix observations only. End-to-end
limits require measurement through both verifiers and real publication.

### Measured ceilings

All four Linux file audits completed in the diagnostic profile, in 1,835
to 1,984 seconds with 1,779,444,031 to 1,963,236,008 total units. Peak RSS
was 810,368 KiB. The largest JSON was 38,491,207 bytes. At 67,422,242
bytes the largest Markdown exceeded L14 by 313,378. All eight files were
compared byte-for-byte with the delivered immutable reports. See
`C3_full_measurement` in D03. While recording the summary the observer's
V03 raw log was overwritten after digesting it. The original V03 output
pair and verified figures remain; do not claim access to the lost trace
or substitute a rerun for that original. A new four-case run uses fresh
logs and the reviewed profile.

For explicitly requested accepted audits, a common 2,400,000,000-unit
ceiling (22% margin), 2,700-second deadline (36% for host speed
variation) and 80 MiB Markdown limit (24%) replace only those defaults.
The job loop and family sublimits above constrain accepted work before
finalization. Do not relax JSON or L13. The single clock starts at entry.
The deadline remains cooperative, not a service guarantee. A smaller
machine may interrupt or exhaust OS memory earlier. Release and H7
compliance are distinct gates; time-specific classification and route
scope remain to be evaluated against the acceptance matrix.
