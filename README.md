# Source Integrity Toolkit

A local, supplied-evidence toolkit for examining source lineage, evidence independence, external presence and corrective capacity in AI-native information systems.

**Development preview: in-memory auditing and Linux file auditing.** The
version is `0.1.0.dev0`. Only a controlled local 64-bit Linux/glibc host
with no-replace directory rename is targeted for file operations. Windows
file auditing is unsupported. In-memory `audit_bundle` works independently.
See the [approved scope amendment](phase5/boundary_review.md#active-scope-amendment-linux-file-auditing-only-2026-12-25-pacific).


## In-memory use

Prepare `dossier` as an exact built-in `dict` following the [bundle contract](schemas/bundle/sit-bundle-0.1.schema.json). Input capture and validation occur inside the audit call; callers must not mutate their containers concurrently.

```python
from source_integrity_toolkit import (
    audit_bundle, AuditAbort, AuditCancelled, AuditUsageError,
)

try:
    report = audit_bundle(dossier)
except AuditUsageError:
    # Correct the invocation options before trying again.
    raise
except AuditCancelled:
    # Cancellation has no partial report to consume.
    raise
except AuditAbort as error:
    # Only fixed safe state and reason fields are exposed.
    print(error.input_validation_state, error.reason_code)
else:
    print(report.report_kind, report.run["processing_state"])
    print(report.input_validation["state"])
    json_bytes = report.to_json_bytes()
    markdown_bytes = report.to_markdown_bytes()
```

Check the report states before interpreting results. A delivered report may describe rejected input, an interrupted audit or a processing failure. Completed analysis may legitimately contain unavailable results. A safe `AuditAbort` means a complete conforming report could not be delivered. `AuditCancelled` preserves cancellation separately.

The 16 report roots are read-only named attributes, nested objects are immutable mappings, and arrays are tuples. Both byte methods return the encodings completed during that same call; reading them performs no new analysis, encoding or I/O. The in-memory call does not write those bytes. Report fields can remain identifying, so successful delivery provides no anonymization or permission-to-publish guarantee.

`options=None`, `options={}` and `options={"raw_file_digest": False}` are equivalent. In memory, `raw_file_digest=True`, unknown keys, custom mappings, non-boolean values and callbacks raise `AuditUsageError` before input access.

## Large offline audits

For a controlled, longer run use `audit_bundle(dossier, options={"large_audit": True})`
or the same flag in `audit_file` options. On supported Linux hosts:

```sh
sit audit /absolute/dossier.json --output /private/new-report --large-audit
```

The optional `--raw-file-digest` also works with this mode. Use a private
output parent with space for both files. Allow at least 2 GiB of free
memory for one run. The four original H7 sizing trials took about 31 to
33 minutes each, with up to 792 MiB observed process RSS on this host.
Time and memory depend on the input and host.

Default calls keep the 60-second and 10-million-unit limits. Even in
large mode those limits apply through admission and planning. After
acceptance the same clock and ledger allow 45 minutes and 2.4 billion
units in total, including a 260-million-unit analysis ceiling. JSON stays
at 64 MiB; Markdown can reach 80 MiB. The dossier cannot select this
profile. See the [limits and evidence](phase6/boundary_review.md#measured-ceilings).

### Reading a full H7 example

From a clean source checkout, with the development environment active and `src` on `PYTHONPATH`:

```python
import json
from pathlib import Path
from source_integrity_toolkit import audit_bundle

raw = Path("tests/fixtures/hero/H7-01.bundle.json").read_bytes()
report = audit_bundle(json.loads(raw), options={"large_audit": True})
data = json.loads(report.to_json_bytes())
markdown = report.to_markdown_bytes().decode("utf-8")
scopes = {s["id"]: s for s in data["scopes"]}
reasons = {r["id"]: r["code"] for r in data["reasons"]}
for row in data["results"]:
    if (row["diagnostic_id"] == "SIT-M005"
            and scopes[row["scope_ref"]]["dependency_dimension"] == "acquisition"):
        print(row["result_state"], row["value"], [reasons[k] for k in row["reason_refs"]])
```

For H7-01, five of six contributions lead to one recorded origin and one
to the other. The concentration is (5² + 1²) / 6² = 26/36. JSON preserves
both integers; search Markdown for `Decimal display: 26/36 = 0.722222`.
H7-V01 has 25/25. In H7-V02 the upstream record is incomplete
(`unknown_endpoint`, `upstream_coverage_incomplete`); in H7-V03 a
contribution reaches two origins without an allocation
(`multi_origin_unallocated`). Both give `unavailable` with a null value
for this metric even when the audit completed. Never substitute zero.

On supported Linux, use a fresh destination for each call. See the private
directory requirements below. After exit 0, read `report.json` and
`report.md` in that destination. With `--raw-file-digest`, the value at
`input_identity.raw_file_digest.value` covers every original byte,
including trailing whitespace. This identifies bytes without verifying
authenticity.

## File audit on Linux

Use absolute string paths. Put the input in a trusted directory and keep it
unchanged during the audit. The output parent must already exist, belong to
your user, and be on a local filesystem supporting `RENAME_NOREPLACE`.
All ancestors must belong to you or root without group or other write
permission. Avoid shared temporary directories, symlinks and remote mounts.
The final directory must be new. Existing destinations are never replaced.

```python
from pathlib import Path
from source_integrity_toolkit import audit_file, AuditAbort, AuditCancelled

parent = Path.home() / "audits"
try:
    result = audit_file(str(parent / "input.json"), str(parent / "run-001"),
                        options={"raw_file_digest": True})
except (AuditAbort, AuditCancelled) as error:
    print(error.input_validation_state, error.publication_state)
else:
    print(result.exit_code, result.publication_state, result.document.report_kind)
```

`AuditReportSummary` carries the immutable report and delivery facts. The
optional SHA-256 covers exactly the original bytes, including whitespace.
A published directory contains `report.json` and `report.md` together. Invalid
input can produce a pair of diagnostics. Check the status before using them.
An unknown publication outcome requires inspection; never assume rollback.
A failure can leave a private staging directory if ownership is uncertain.
No crash durability or automatic cleanup of earlier runs is promised.

## Command line

Install the package from a checkout with `python -m pip install .` in a fresh
virtual environment, or install a locally built wheel with
`python -m pip install --no-index --no-deps path/to/package.whl`.
Prepare a private input directory and place a
UTF-8 dossier conforming to the [bundle schema](schemas/bundle/sit-bundle-0.1.schema.json)
in it. For a first run from a checkout, use the bundled synthetic example:

```sh
mkdir -m 700 "$HOME/audits"
python -c 'import json; print(json.dumps(json.load(open("tests/fixtures/micro/phase5_file_cases.json"))["example"]))' > "$HOME/audits/input.json"
sit audit "$HOME/audits/input.json" --output "$HOME/audits/run-001"
```

Use a fresh output name on each run. Add `--raw-file-digest` to opt in to
a SHA-256 fingerprint.

| Exit | Meaning |
| --- | --- |
| 0 | Completed (some individual findings may be unavailable) |
| 2 | Input rejected; inspect the diagnostic pair |
| 3 | Interrupted at a resource limit; a pair may be unavailable |
| 4 | Execution, platform, output or terminal failure |
| 64 | Invalid invocation |
| 130 | Cancelled |

The command prints one fixed status line. A failure after a successful
directory commit does not remove the reports. Check the destination before
deciding what to do next.

## Intended purpose

The v0.1 development auditor consumes a caller-prepared local JSON dossier containing claims, evidence, origin and transformation records, evaluator relationships and correction history. It distinguishes supplied assertions, supported structural deductions and unresolved information. Different material counts and evidence roles remain distinct. Missing ancestry cannot become an independent source, and a structurally consistent dossier cannot certify its own authenticity.

The adopted scope provides a multidimensional evidence profile. It excludes a universal truth or integrity score, live crawling, hidden-lineage discovery, an LLM judge, automatic source sanctions and automatic correction. Source locators and extensions remain inert. Source Integrity Toolkit is independent of Recursive Integrity Toolkit, with no shared internals or runtime dependency.

## Accepted baseline and current work

The eighteen Phase 0 specifications remain approved at `7d2e5fcaff591641b5cefce00e71e88941dd1f95`; [PHASE_0_APPROVAL.md](PHASE_0_APPROVAL.md) revision 1.1 preserves the authorized digest correction. [PHASE_1_COMPLETION.md](PHASE_1_COMPLETION.md) revision 1.0 was accepted with PR #8, merged at `d7d73a790a2a627d19307c9dd48281eff3017023`. Its historical pending header is read with that later acceptance event.

[PHASE_2_PLAN.md](PHASE_2_PLAN.md) and [PHASE_2_COMPLETION.md](PHASE_2_COMPLETION.md) were accepted through PR #18 at `3a9b75ab6ca4ed9d7c97207043a5c8f54c2e2547`. The accepted preparation supports supplied values and UTF-8 bytes, bounded validation, references, time syntax and evidence navigation. The preparation entry points retain their original PC01 admission behavior.

The owner approved [PHASE_3_PLAN.md](PHASE_3_PLAN.md) revision 0.1 with `批准，启动 P3-W01`; PR #19 merged at `80aa943f577f4a7deaeb8a0f3253c62d1263ca62`. [PHASE_3_PROGRESS.md](PHASE_3_PROGRESS.md) records subsequent authority and evidence while prior reviewed documents remain byte-identical. W13 was accepted through [PR #32](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/pull/32), merged at `332e94a007ceb2a955b8e047f45284b431300995`. W14 was accepted through [PR #33](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/pull/33), merged at `6dbca96f3314d537beed4ccb6202147bd9248dd9`. W15 audits the completed component work and records its approved reason-code repair, history-verification optimization, finite CI budgets and remaining acceptance gates in [PHASE_3_COMPLETION.md](PHASE_3_COMPLETION.md).

The private analysis accepts exact built-in values or supplied UTF-8 bytes and executes actual scoped owners, prerequisites, graph witnesses and immutable result delivery. It preserves supplied assertions, unresolved ancestry, qualified populations, correction history and missing evidence as separate facts. It has a fixed invocation budget and cooperative deadline. A complete supplied dossier can legitimately end with a safe resource interruption; the four original H7 examples currently stop under the unchanged work limits. Partial or interrupted execution cannot certify unperformed fields. These private entry points are implementation seams, with no stable public API or public report format promised.

All 228 field obligations have accepted owner-local core evidence. W14 added source-clause and counterexample checks. W15 identified and repaired the missing `dimension_not_selected` distinction for empty dimension selection, with exact paired value/UTF-8 tests and separate absent-subject/incomplete-role controls. The 228 historical rows remain unchanged and do not close public-envelope, rendering or release clauses. See [phase3/obligation_coverage.json](phase3/obligation_coverage.json) for the per-obligation evidence and remaining duties.

The accepted Phase 4 entry is `fdad8c3449d2d223420c5d52bb9b4c1e863a9e3c`, tree `f6fbb8965520f33a09ca38cf413e11ca561110dd`. It is the normal merge of PR #35 and preserves the directly tested VC candidate's exact tree. The owner approved the [Phase 4 plan](PHASE_4_PLAN.md) and the single correction in §11. A supplied denial may retain its evidence without establishing an affirmative propagation route. The plan's authoring-time draft header is historical; later approvals and current execution are recorded separately in [phase4/implementation_evidence.json](phase4/implementation_evidence.json).

W01 established the ten work units' closed path and activation policy. W02 through W07 added the report contract, explicit projection and disclosure, exact JSON/Markdown encodings and same-invocation budget integration. W08 activated the public memory API and migrated the former refusal checks to actual public behavior. W09 verified the public report and both encodings for 228 finite field cases plus 92 registry checks. The [coverage map](phase4/report_contract_coverage.json) distinguishes these cases from the four original H7 inputs, which stopped at resource limits without partial reports. W10 checked installed behavior and the complete platform matrix. Phase 4 did not include file or command-line audits.

Phase 4 was accepted at `30647e1942fed19841347b24ad695dd1e328c09c` ([four-profile run](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51677057657)). The [merge](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/commit/6a7241a27047edd74e66efaaba36c9d2f5d08388) retained the exact tested tree and [main verification](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51682705566) passed all four profiles. The pending status in the historical completion record predates acceptance.

The accepted [Phase 5 implementation](PHASE_5_COMPLETION.md) implements the Linux file
API and command line. See the [plan](PHASE_5_PLAN.md), [scope amendment](phase5/boundary_review.md#active-scope-amendment-linux-file-auditing-only-2026-12-25-pacific),
[file obligations](phase5/file_contract_coverage.json) and [checkpoint evidence](phase5/implementation_evidence.json).
All four large original H7 dossiers reached the work ceiling after acceptance
in development file tests. Those runs returned exit 3 without a pair. The
smaller examples and coverage cases do not establish H7 completion.

[PR #37](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/pull/37) merged the accepted Phase 5 tree at `42a7cfe8743afbc95795040384aa93c7a5573207`. All four [main checks](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51893227094) passed. The [Phase 6 plan](PHASE_6_PLAN.md) and [approval record](phase6/boundary_review.md) define the next steps for the four H7 originals.

## Developer installation and checks

Use a complete Git checkout and a clean CPython 3.11 or 3.13 development environment. Install the existing pinned development requirements, then use the single current verification entry:

```sh
python -m pip install -r requirements-dev.txt
python -B tests/scaffold/test_ci_contract.py --local --evidence-dir ../sit-p6-local-001
```

Choose a new evidence directory for each attempt. The entry verifies the actual tool versions, current module/workflow boundaries and frozen Phase 0 baseline, explicitly collects all five directories (scaffold, security, contract, unit and integration), runs the complete suite with third-party pytest plugin autoload disabled, and reconciles exact collected identities with JUnit. Successful subtest events are counted separately. It checks tracked bytes before/after and retains raw logs, failure records, distribution inventories and available installed-runtime evidence. Missing directories, an empty collection, failure/error/skip outcomes or incomplete evidence fail the command. The contract group and the other four directories share a single 2,400-second deadline. Locally the contract group runs as two concurrent, contiguous file lists, split after `test_file_report_obligations.py`. Integration tests also run separately from scaffold, security and unit tests. Allow four local pytest workspaces. Each worker retains its own logs, exit status and JUnit; each pair must reproduce its group's original order.

This local command requires no `SIT_PHASE_UNIT` or fabricated GitHub event. It requires a clean committed working tree and records its source hashes. It cannot attest hosted context, authorize a checkout or replace the four required hosted profiles. Installed-runtime receipts record the actual tested distribution, module hashes, inputs, independent expectations and execution scope. Use the resulting `summary.json` and raw logs to inspect the attempt, including a failed or timed-out attempt.

Dependency installation is a developer operation and may access the package index. The installed product has zero third-party runtime dependencies. Package construction, clean offline installation, all 48 installed module hashes, private preparation and analytical witnesses, actual public memory reports, Linux file delivery and unsupported-platform refusals are tested. The product never imports developer guards, catalogs or tests. Six former historical wrappers now contain their current assertions directly; normal test collection does not fetch or execute historical Git blobs. Some developer boundary tests intentionally use real temporary Git repositories. Building and using the installed package does not require that history.

Bare `pytest` retains its older scaffold-only configuration. Use the current entry above for complete local verification. Existing targeted pytest invocations are useful diagnostics and must be reported with their actual selected scope.

### Separate H7 verification batches

Use the same clean commit and interpreter for all cells in one external
directory. Each command below creates a new subdirectory exclusively:

```sh
python -B tests/scaffold/test_ci_contract.py --h7-cell H7-01 memory --evidence-dir ../h7-local
python -B tests/scaffold/test_ci_contract.py --h7-cell H7-01 api-digest --evidence-dir ../h7-local
```

Run each of `memory`, `api`, `cli`, `api-digest`, `cli-digest` once per
H7-01, H7-V01, H7-V02 and H7-V03. Add `repeat` and `permuted` for
H7-01 to exercise fresh processes, distinct hash seeds and entity order.
Then run `python -B tests/scaffold/test_ci_contract.py --h7-review --evidence-dir ../h7-local`.
The review requires all 22 cells, independently parses both saved encodings
and checks same-mode byte stability. Windows Server must refuse file calls.
Keep failed attempts outside the next fresh set. These developer-only checks
use the fixed offline profile; they do not replace current verification.
A local receipt cannot establish either hosted operating system or Python
version. The existing CI workflow runs the regular suite only.

## CI and evidence

[Current verification](.github/workflows/phase1-ci.yml) keeps Ubuntu 24.04 and Windows Server 2025, each with Python 3.11 and 3.13, immutable Action pins, read-only permissions, no stored checkout credentials, a 50-minute job budget and the 2,400-second suite budget. The seven existing workflow stages remain visible. Evidence reconciliation and artifact upload run with `always()`; the existing fourteen-day retention and `sit-p3/evidence` receipt destination remain intact.

CI resolves the actual GitHub event, base and checked-out head. Phase 6 uses the same-repository `phase6/h7-delivery` branch targeting `main`, with one exact `SIT-Phase-Unit: P6-Wnn` footer identifying a real approved work unit. The accepted PR #37 merge, exact approved plan, every post-anchor commit and parent edge, stage activation and actual index/worktree must independently pass. Footer text, dossier extensions and candidate records cannot grant authority. Missing or inconsistent external context fails closed; prior phase and VC labels cannot authorize Phase 6 work.

Risk routing uses every parent edge in the actual event change interval, including intermediate edits restored before the final head and merge sides. After verified activation reaches W10, only isolated non-candidate changes confined to the two exact non-executable Phase 6 records, `PHASE_6_COMPLETION.md` and `phase6/implementation_evidence.json`, can use the explicit documentation scope. That scope still checks current authority, complete history, checkout, frozen bytes, module boundaries and workflow policy, and reports that no full suite was run. It does not acquire test tools or claim package/installed-runtime execution. Empty, unknown or mixed changes require the full scope. README changes also require the full scope because README is package metadata. File suffixes and candidate declarations cannot select the reduced route.

Full scope requires all five test directories, exact collection/JUnit identity reconciliation, separately observed subtests, unchanged tracked bytes, pinned installed tools, package inventories and both current-head installed receipts. Each attempt binds evidence to its actual head, event, run/attempt and matrix profile. Raw partial output and failure records remain evidence of failure. A successful documentation check or local check is never reported as full-matrix acceptance.

The accepted Phase 3 anchor was `2413a29b839b7e1de8f76a449762f031de19d52b`, with the same tree as directly tested head `90684996eac568af6129973764fe40f3b666a15f`. [Run 36736103966, attempt 1](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/36736103966) passed all four original profiles with 3,963 tests and 428 separate subtest events each. The later VC candidate `ce05c5dda9368182dbee074253d3a7c829af7719` passed [run 38128491330, attempt 1](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/38128491330), with 3,724 tests and 431 separate successful subtest events per profile; raw evidence was reviewed and the owner accepted VC-06. [Main-push run 38164028893, attempt 1](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/38164028893) also passed all four profiles after PR #35 merged. These are accepted baseline results, not Phase 4 implementation evidence or a test-count floor.

Phase 6 records each current candidate's actual collection and result. Its final executable candidate requires all four hosted profiles, native Linux evidence on both Python versions, Windows file refusal checks and raw-evidence review. Local checks and documentation-only checks retain their limited meaning. CI success does not automatically authorize owner acceptance, merge, another work unit or release.

Historical Phase 4 checkpoints are in [phase4/implementation_evidence.json](phase4/implementation_evidence.json); the scoped verification and toolchain review is in [phase4/ci_review.md](phase4/ci_review.md). [VERIFICATION_CONSOLIDATION_COMPLETION.md](VERIFICATION_CONSOLIDATION_COMPLETION.md) and the one-time [consolidation map](verification/consolidation_map.json) preserve their original checkpoint wording; later PR acceptance and merge records establish VC completion. These maps are review artifacts, never product input or an approval switch for current verification. Historical stage evidence remains in [PHASE_3_COMPLETION.md](PHASE_3_COMPLETION.md), [phase3/implementation_evidence.json](phase3/implementation_evidence.json) and their immutable Git history. The complete pre-retirement test implementation is available at `3ac5128e4744e2d3708400e3cb1875a9cd4ed0e1`; inspect any historical replay in an isolated checkout with its original tooling and label it as historical investigation. Earlier failed attempts and missing W01-W07 raw ZIPs and some W08 profile artifacts remain disclosed. Existing CI artifacts contain JSON/XML/log records, not the wheel/sdist archive bytes or original GitHub event payloads. W08 temporary-archive member corroboration and W14 exact archive records have different evidence scope; no whole-archive reproducibility claim is made. The different VC event digests between runner groups have no established byte-level explanation.

Windows Server checks unsupported file calls and the portable API. Final acceptance and release are separate. The default 60-second cooperative deadline and work quotas are unchanged; a safe resource interruption is not certification of unperformed analysis.

## Specifications, security and rights

Start with [V0.1_PRODUCT_SPEC.md](V0.1_PRODUCT_SPEC.md), [DEFINITIONS_AND_UNITS.md](DEFINITIONS_AND_UNITS.md), [CLAIMS_EVIDENCE_AND_LINEAGE_SPEC.md](CLAIMS_EVIDENCE_AND_LINEAGE_SPEC.md) and [OBSERVABILITY_AND_REPORTING.md](OBSERVABILITY_AND_REPORTING.md). [THEORY_SOURCE_MAP.md](THEORY_SOURCE_MAP.md), [THEORY_TO_CODE_TRACEABILITY.md](THEORY_TO_CODE_TRACEABILITY.md) and [VALIDATION_PLAN.md](VALIDATION_PLAN.md) preserve source interpretation, responsibilities and future behavior tests. Historical catalogs and the approved plans remain unchanged; implementation evidence is tracked separately.

See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Do not post private evidence, credentials or protected-source identities in this public repository. Use fictional development examples. Private vulnerability reporting remains subject to the existing unverified-channel limitation. Build/test tools and their original reviews remain in [scaffold/toolchain_review.md](scaffold/toolchain_review.md) and [scaffold/ci_toolchain_review.md](scaffold/ci_toolchain_review.md); the historical Phase 3 transition remains in [phase3/ci_review.md](phase3/ci_review.md), and current Phase 4 findings are recorded separately.

## License

Copyright 2026 Xiangyu Guo.

Original engineering repository materials are licensed under the **Apache License, Version 2.0**, in [LICENSE](LICENSE), with attribution in [NOTICE](NOTICE). This covers original engineering specifications, documentation, fictional examples, code, schemas and tests that the project has authority to license.

The grant does not automatically cover theory papers or their extracts, page images, translations or adaptations; third-party material; user-supplied evidence; confidential identity maps; or input-derived report content. Theory papers retain their own **CC BY-NC-ND 4.0** notices. Excluded materials retain their own terms and permissions. Successful processing does not transfer rights.

[LICENSING_NOTES.md](LICENSING_NOTES.md) controls these boundaries. Its historical root-license statement refers to Phase 0; accepted P1-W01 applied the license without changing that frozen specification. Upstream contribution/governance rules add no downstream conditions to Apache-2.0. No package-index release has been published by this work.
