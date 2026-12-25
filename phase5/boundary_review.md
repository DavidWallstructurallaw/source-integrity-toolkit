# Phase 5 boundary review

## W01 authority and controls

The owner approved the delivered plan and opened P5-W01 on 2026-12-24
(Pacific). Its historical draft header and its then-running CI observations
are preserved verbatim. The approved file is 55,769 bytes, SHA-256
`f931d4c0b39fc9dec3b26a82d24f92bf5f1b9a912d024afd9f96f4a8b46fb66c`.
The GitHub merge, parents and current main tree agree with section 2.
The directly reviewed candidate, the later PR run and main push all passed
their four jobs (see the [evidence index](implementation_evidence.json)).
Those results belong to Phase 4.

| Prior guarantee | Current control | Negative control or independent evidence |
| --- | --- | --- |
| Accepted repository and plan | V01 verifies actual commit, ordered parents, trees and plan bytes. V02 independently checks the 53 paths, 12 ownership sets and 48 module hashes. | Wrong anchor, wrong plan, candidate-supplied approval, hidden mutation and unanchored history must fail. |
| Closed per-commit permission | W01 has only 13 exact paths, nine existing and four new. Activation is inherited, while each changed edge needs its owner. | Cross-unit edits, skipped stages, changes later undone, false footers, mixed merge inputs and dirty candidates are independently challenged. |
| Previous exceptional repair | Both findings paths are ordinary frozen baseline files again. No special commit or repair mode. | Editing either file, including in an intermediate commit, fails the ordinary guard. Both negative-route regressions stay in the suite. |
| Accepted active product | P5 starts with 36 active modules, 12 scaffold slots; all 48 are byte locked at W01. V04/V05 move the dormant-slot checks to io/__init__.py. | Live AST checks, dormant-body, file-size and optimized subprocess mutations, exact owners and import cycle controls remain separate. |
| In-memory semantics | T01 keeps the existing node and the real seven-name exports, structural rejection and both encodings. V07 derives context from the actual commit. | Source extensions cannot authorize a unit, certify a prerequisite or change the caller's data. Malicious options may not touch the dossier. |
| No extra authority | V06 retains preparation/effect checks. Approved adapter imports are local, limited by module, stage, loader and symbol. Product import and memory behavior stay under the original dynamic observers. | Aliases, lookup by name, eager loads, network calls and early publication are covered by negative tests. |
| Full evidence | V03 reconciles the original collection, ordered raw groups, exit records, logs, installed W08/W14 receipts and all six retained inventories under one deadline. | Same-count substitution, reordering, command and workflow changes, old identity, missing file refusal, invalid tool and installation records must fail. |

The historical W08 preparation archive is temporary. The W14 receipt links
actual retained builds. No upload of package archives or original event bytes
is implied. The two P5 record paths are eligible for the documentation route
only after W12, under the full parent-edge rule. The approved plan, README,
coverage map and tests require full verification.

## W02 host preflight: Windows 11 evidence outstanding

On 2026-12-24 (Pacific), the W01 checkout and [four hosted results](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51729214669)
matched the W01 evidence archive. This checkpoint covers the prerequisites in
[the approved plan](../PHASE_5_PLAN.md) sections 5, 6.3 and 8. No product
module, test, dependency or workflow changed. The adapter slots are still
inert. The W02 marker is a scope ceiling, not evidence of platform support.

### Linux host observation

A standalone, isolated CPython 3.13.5 test process ran on x86-64 Linux
6.18.64, glibc 2.41. A group/other-writable ancestor (0777) disqualified
the checkout volume for a positive test. No permissions were changed.
The test instead used a separate local tmpfs mount outside the checkout.
It opened the root and two successive directories one component at a time
with directory, no-follow and close-on-exec flags, retaining their descriptors.
Each was a directory owned by root or the caller with no group/other write;
the chosen parent belonged to the caller. The process exclusively created and
verified an empty private 0700 directory there. It accepted no paths or data.

The only explicit foreign symbol in the probe was
[`renameat2`](https://man7.org/linux/man-pages/man2/rename.2.html) on the
already loaded C runtime, via `ctypes.CDLL(None, use_errno=True)`.
The signature was `int (int, const char *, int, const char *, unsigned int)`.
Measured byte size/alignment: int and unsigned int 4/4; char pointer and
void pointer 8/8. Both descriptor arguments borrowed the same retained parent.
The test owned the fixed, single-component byte names (3, 5 and 5 bytes,
excluding the trailing NUL); no pointer or allocation changed ownership.
Flag 1 was RENAME_NOREPLACE. The success call returned 0, preserved the
source directory identity at the new name and removed the old name. Against
that existing empty target, the second call returned -1 with errno 17
(EEXIST). Both distinct identities and their empty contents survived. Only
identity-checked empty test directories were removed. All eight directory
descriptors were closed and independently checked for EBADF.

This is a host observation only. No repository adapter participated. The
approved test suite must still exercise the candidate on the target systems.

### Windows and resumption

The available hosted Windows label is `windows-2025` (Server). No attached
64-bit Windows 11 workstation, private local NTFS test root or same-candidate
evidence channel could be confirmed. No Windows ABI or transaction was tested
here. The W01 loader allowlist is unchanged. Keep both targets in scope.

Resume W02 with a confirmed workstation and a reviewed x64 CPython 3.11 or
3.13 environment. Use only test-created, private synthetic directories
outside the checkout. Record each bound symbol, prototype, length and layout
checks, return status and ownership. On the same candidate verify relative
opens, volume and protection checks, no-replace success and collision, and
release on both platforms. On Windows also check process identity, effective
private DACL and child-handle closure. Retain machine and result metadata
without personal identifiers, SID values or private paths. No W03 transition
until the remaining W02 checks pass.

## W01 bounded toolchain review

Reviewed 2026-12-24, 20:57 to 20:58 Pacific (2026-12-25, 04:57 to 04:58 UTC).
Scope: the accepted main commit `6a7241a27047edd74e66efaaba36c9d2f5d08388`,
its developer and build pins, packaging witnesses, current CI driver and three
Action definitions. No runtime dependency, pin change, workflow edit or
release clearance follows from this review.

**Disposition.** Keep the approved pins for this use. Setuptools 84.0.0 falls
inside a newly published affected range. The affected legacy installer was
not found on the reviewed verification path. Reopen the dependency decision
before introducing that path, untrusted external archive extraction, automatic
lexer selection or any newly applicable advisory. Do not suppress a failed
installation or security check.

### Availability and identities

The exact PyPI release pages below list platform-independent wheels and
declare Python ranges admitting 3.11 and 3.13. The two published direct
wheel SHA-256 values match `DIRECT_HASHES` in the accepted CI driver.

| Build or development pin | Declared Python requirement |
| --- | --- |
| [setuptools 84.0.0](https://pypi.org/project/setuptools/84.0.0/) | >=3.10; also the sole build requirement |
| [pytest 9.1.1](https://pypi.org/project/pytest/9.1.1/) | >=3.10 |
| [iniconfig 2.3.0](https://pypi.org/project/iniconfig/2.3.0/) | >=3.10 |
| [packaging 25.0](https://pypi.org/project/packaging/25.0/) | >=3.8 |
| [pluggy 1.6.0](https://pypi.org/project/pluggy/1.6.0/) | >=3.9 |
| [Pygments 2.20.0](https://pypi.org/project/Pygments/2.20.0/) | >=3.9 |
| [colorama 0.4.6](https://pypi.org/project/colorama/0.4.6/) | >=2.7 excluding 3.0 through 3.6; selected on Windows only |

The [Python maintenance table](https://devguide.python.org/versions/) places
both hosted minors in security maintenance. A minor label alone cannot
establish the installed patch version. Each full hosted profile must still
supply its own Python and image versions, binary-wheel download and PyPI
non-yanked/hash checks, offline install report, exact package inventory and
`pip check` result. Page availability and local metadata cannot replace them.

### Advisory applicability

- [GHSA-xmj3-9gf7-h52w](https://github.com/advisories/GHSA-xmj3-9gf7-h52w)
  covers setuptools >=38.2.2 and <84.1.0, including this pin. The
  [84.1.0 release notes](https://setuptools.pypa.io/en/latest/history.html#v84-1-0)
  of 2026-10-19 limit this Windows wheel issue to legacy
  `Wheel.install_as_egg` via deprecated `setup_requires` outside a PEP 517
  frontend. The reviewed builds use `setuptools.build_meta` and installation
  uses isolated pip. No legacy egg installation was identified.
- The same release notes now record the `setuptools.archive_util` extraction
  fix, GHSA-grgh-hr87-3jpw, as released. The direct advisory body was
  inaccessible in this review, so its exact affected range remains unknown.
  Do not credit 84.0.0 with this fix. Developer packages use binary wheels;
  the packaging probes inspect their own regular archive members with
  `tarfile.extractfile`. No use of that extraction utility was identified.
- The fixed boundaries for setuptools
  [GHSA-h35f-9h28-mq5c](https://github.com/advisories/GHSA-h35f-9h28-mq5c)
  and [GHSA-5rjg-fvgr-3xxf](https://github.com/advisories/GHSA-5rjg-fvgr-3xxf)
  are 83.0.0 and 78.1.1 respectively, both below 84.0.0. Local metadata for
  setuptools 84.0.0 reports vendored jaraco.context 6.1.0, the fixed boundary
  for [GHSA-58pv-8j8x-9vj2](https://github.com/advisories/GHSA-58pv-8j8x-9vj2).
  Check the actual hosted vendor records separately.
- pytest 9.1.1 is above the fixed 9.0.3 boundary for
  [GHSA-6w46-j5rx-g56g](https://github.com/advisories/GHSA-6w46-j5rx-g56g).
  Pygments 2.20.0 is the fixed release for
  [GHSA-5239-wwwm-4pmq](https://github.com/advisories/GHSA-5239-wwwm-4pmq).
  Its later [2.21.0 XML detection fix](https://pygments.org/docs/changelog/#version-2-21-0)
  is absent from the pin. The pinned
  [pytest terminal writer](https://github.com/pytest-dev/pytest/blob/9.1.1/src/_pytest/_io/terminalwriter.py)
  explicitly selects [Python](https://github.com/pygments/pygments/blob/2.20.0/pygments/lexers/python.py)
  or [diff](https://github.com/pygments/pygments/blob/2.20.0/pygments/lexers/diff.py)
  lexers. No call to `looks_like_xml` or `guess_lexer` was found in these
  sources. This finding is limited to the inspected path.

### Actions and remaining limits

Each exact upstream `action.yml` resolved and declared Node 24. The linked
repository security overviews showed no published repository advisories.

| Exact upstream source | Overview |
| --- | --- |
| [actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1](https://github.com/actions/checkout/blob/3d3c42e5aac5ba805825da76410c181273ba90b1/action.yml) | [Security](https://github.com/actions/checkout/security) |
| [actions/setup-python@5fda3b95a4ea91299a34e894583c3862153e4b97](https://github.com/actions/setup-python/blob/5fda3b95a4ea91299a34e894583c3862153e4b97/action.yml) | [Security](https://github.com/actions/setup-python/security) |
| [actions/upload-artifact@043fb46d1a93c77aae656e7c1c64a875d1fc6a0a](https://github.com/actions/upload-artifact/blob/043fb46d1a93c77aae656e7c1c64a875d1fc6a0a/action.yml) | [Security](https://github.com/actions/upload-artifact/security) |

Retain full commit pins, contents-read token, no persisted checkout credentials,
no supplied deployment secrets, and only the existing evidence uploads. See
[GitHub secure use](https://docs.github.com/en/actions/reference/security/secure-use).
Targeted advisory searches and repository pages have incomplete coverage;
packaging, iniconfig and colorama repository security overviews were unavailable.
The GitHub global advisory API could not be queried through the connector;
individual database records and upstream notes were checked separately.
This review does not certify absence of vulnerabilities, inspect every bundled
JavaScript or vendored component, or assess an entire runner image.

## W02 split decision (2026-12-25 Pacific)

The owner approved separating the Linux and Windows evidence, exploring
hosted automation first and proceeding with Linux development. This replaces
the preflight hold above **only** for W02 Linux, W03 and W04. Keep the
original W02 marker for both parts. Before W05, complete P09 and obtain
both W02 target receipts on the same candidate. No change to the frozen plan,
dual-platform acceptance, W12 rerun or release criteria.

### Cloud feasibility

* The existing contents-read workflow runs ubuntu-24.04 and windows-2025
  on Python 3.11 and 3.13. Keep it for automatic per-commit checks. A local
  in-memory addition of windows-11-arm failed current_workflow_matrix.
  There is no approved additional label or manual dispatch.
* [Standard GitHub hosts](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
  offer Windows 11 on arm64. This does not establish the x64 workstation
  profile. [Larger runners](https://docs.github.com/en/actions/concepts/runners/larger-runners)
  require an eligible organization; this is a personal repository. An
  image name alone would not prove local NTFS, identity or protection.
* For a qualifying existing Windows 11 x64 host, verify the reviewed SHA
  and clean tree, run the same verification entry with reviewed CPython,
  then return redacted host metadata, native receipts and JUnit plus the
  commit and tree for independent matching. No such host was identified.
  Server tests remain useful for real refusal and portable controls.
  No new workflow, credential, service, runner registration or spend.

### Linux capability and receipt

P08 loads only the current image via ctypes.CDLL(None, use_errno=True).
One symbol: [renameat2](https://man7.org/linux/man-pages/man2/rename.2.html),
C ABI int (int, const char *, int, const char *, unsigned int). Signed
result and descriptor arguments, unsigned flags: 4 bytes and alignment 4;
pointers: 8 bytes and alignment 8. No packed structure, callback, returned
allocation or retained pointer. Binding success establishes only ABI and
symbol availability. The controlled deployment must separately qualify
glibc and local storage. N04 checks libc, the mount device, permissions and
actual kernel behavior. Hidden mounts remain outside the trust model.

Only the test performs the transaction. It keeps the same parent open across
both calls, uses fixed ASCII basenames (5 or 6 bytes plus a terminating NUL
owned by the caller for the call), passes flag 1 (RENAME_NOREPLACE), and
reads the saved errno immediately on -1. Expect 0 and preserved source
identity, then -1/EEXIST and both identities unchanged. Other statuses fail.
Directory FDs belong to the test and are closed once in reverse acquisition
order, with EBADF checks. Cleanup removes only synthetic empty directories.
No transaction, user path or library object is exposed by the product.

## W02 Windows bindings, 2026-12-25 Pacific

The Windows follow-up retains W02 ownership and W04 activation. P09 checks
availability only. It does not perform a transaction or hand out pointers.
The production gate requires Windows NT 10.0, build >= 22000, workstation
product type 1 and a 64-bit interpreter. This predicate alone proves neither
the CPU architecture nor volume type. Qualification requires a native AMD64
receipt for the machine and interpreter plus independent NTFS evidence.
Windows Server can exercise the binding component and must fail the target
gate, irrespective of matching build numbers. W05 remains closed.

### ABI and ownership

Three literal WinDLL loads use the system32 search flag (0x800) and private
last-error capture. No caller names, callbacks or user buffers. LLP64:
P = opaque pointer or handle (8 bytes, alignment 8), * = pointer of the same
width, U = unsigned 32-bit, I = signed 32-bit, B = 32-bit BOOL, W = 16-bit
UTF-16 code unit; scalar alignments equal widths. All lengths in bytes
except the two kernel32 wide output buffer capacities and path result in
code units. No variable caller-supplied length is used. The W01 table is a
ceiling; no read/write/flush symbols are needed for W02.

| System library and symbol | Result (arguments) | Status, storage and lifetime |
| --- | --- | --- |
| ntdll NtCreateFile | I(P*,U,OBJECT_ATTRIBUTES*,IO_STATUS_BLOCK*,I64*,U,U,U,U,P,U) | Require synchronous success 0 and expected action. Close returned real handle. No EA or allocation size. |
| kernel32 GetCurrentProcess | P() | Borrowed pseudo-handle, never close. |
| kernel32 GetCurrentThread | P() | Borrowed pseudo-handle, never close. |
| kernel32 GetFileType | U(P) | Accept disk (1) only. |
| kernel32 GetFileInformationByHandle | B(P,FILE_INFO*) | Require nonzero; caller holds struct. |
| kernel32 GetVolumeInformationByHandleW | B(P,W*,U,U*,U*,U*,W*,U) | Require nonzero, NTFS and persistent ACLs. |
| kernel32 GetFinalPathNameByHandleW | U(P,W*,U,U) | Caller buffer; require positive bounded length and local volume GUID. |
| kernel32 SetFileInformationByHandle | B(P,I,P,U) | Test only: FileRenameInfo, zero flags; nonzero means committed, collision must be separately identified. |
| kernel32 CloseHandle | B(P) | Once per real handle; nonzero required. |
| kernel32 LocalFree | P(P) | NULL means released; once per returned allocation. |
| advapi32 OpenProcessToken | B(P,U,P*) | Require success with TOKEN_QUERY; close. |
| advapi32 OpenThreadToken | B(P,U,B,P*) | Only ERROR_NO_TOKEN (1008) accepted; close any token returned and reject impersonation. |
| advapi32 GetTokenInformation | B(P,I,P,U,U*) | TokenUser sizing with ERROR_INSUFFICIENT_BUFFER (122); caller retains buffer and bounds-checks SID. |
| advapi32 GetSecurityInfo | U(P,I,U,P*,P*,P*,P*,P*) | Zero means success. Owner and DACL borrow from returned descriptor until LocalFree. |
| advapi32 GetSecurityDescriptorControl | B(P,W*,U*) | Require nonzero, revision 1, protected DACL present. |
| advapi32 ConvertStringSecurityDescriptorToSecurityDescriptorW | B(W*,U,P*,U*) | Require nonzero, revision 1. LocalFree descriptor after use. |
| advapi32 ConvertSidToStringSidW | B(P,P*) | Require nonzero. LocalFree string after private descriptor conversion. |
| advapi32 EqualSid | B(P,P) | Nonzero equality of two validated, still-live SIDs. |
| advapi32 IsValidSid | B(P) | Nonzero required. |
| advapi32 GetLengthSid | U(P) | Validate against live container before use. |
| advapi32 GetAclInformation | B(P,P,U,I) | Caller ACL_SIZE_INFORMATION; require success and exactly one ACE. |
| advapi32 GetAce | B(P,U,P*) | Nonzero; borrowed pointer, contained in live ACL. |
| advapi32 IsValidAcl | B(P) | Nonzero required. |
| advapi32 IsValidSecurityDescriptor | B(P) | Nonzero required. |

Checked structure size/alignment and offsets: UNICODE_STRING 16/8 (0,2,8);
OBJECT_ATTRIBUTES 48/8 (0,8,16,24,32,40); IO_STATUS_BLOCK 16/8 (0,8);
FILE_RENAME_INFO 24/8 (0,8,16,20; inline name); BY_HANDLE_FILE_INFORMATION
52/4 (volume 28, index 44/48); TOKEN_USER 16/8 (0,8); ACL_SIZE_INFORMATION
12/4 (0,4,8); ACCESS_ALLOWED_ACE 12/4 (mask 4, SID 8). COUNTED_STRING
length excludes its terminator; its maximum includes it. Rename length
excludes the extra zero word. No pointer or host identity enters evidence.

References: [NtCreateFile](https://learn.microsoft.com/en-us/windows/win32/api/winternl/nf-winternl-ntcreatefile),
[FILE_RENAME_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_rename_info),
[GetSecurityInfo](https://learn.microsoft.com/en-us/windows/win32/api/aclapi/nf-aclapi-getsecurityinfo)
and architecture §22. Declarations require real runtime evidence.

### W02 Windows receipt

N04 exercises the actual typed P09 declarations in a test process; it
takes no locator. It opens only the drive and components leading to the
test user's home, checks local GUID paths and NTFS on each handle, and
creates a random private root with an explicit protected descriptor.
Every created directory must have the process owner and a single matching
full access ACE. Close a synthetic child before a same-parent rename;
reopen the new entry relative to that parent, then demand an explicit
80/183 collision and both original file identities. FileDispositionInfo is
used only on handles owned by this empty-directory probe. Disposals, closes
and LocalFree calls are checked. No SID or home name belongs in receipts.
Server AMD64 runs this component with product eligibility false. Only
workstation-native evidence on Windows 11 x64 can satisfy the Windows gate.

### Empty-directory cleanup review

[FILE_DISPOSITION_INFO](https://learn.microsoft.com/en-us/windows/win32/api/winbase/ns-winbase-file_disposition_info)
contains one BOOLEAN, a single byte per the
[Windows type definitions](https://learn.microsoft.com/en-us/windows/win32/winprog/windows-data-types).
N04 passes exactly that length and consumes an ownership record before the
attempt. The record is added only for successful FILE_CREATE with confirmed
FILE_CREATED. Ordinary ancestor, token and verification handles are ineligible.
A failed close or disposition fails the observation; no path-based retry.

### Win32 relative rename diagnostic (2026-12-25 Pacific)

Run 51843298306, candidate e6966ee: both Windows Server 2025 interpreters
failed the first relative FileRenameInfo with error 87. No collision claim.
The Microsoft Win32 contract permits an explicit parent handle. Error 87
alone does not identify which parameter was rejected. The main test remains
strict. Two independent diagnostic transactions on fresh empty directories
vary only the supplied buffer extent (34 rather than 36 including a zero
word), or the handle used as the retained target parent (a second handle
to the identical directory without DELETE or add-subdirectory access).
Neither transaction can qualify, rescue or retry the primary operation.
Record statuses and cleanup on failure without paths or SID values.

No NULL parent, current-directory interpretation, absolute rename target,
alternate system API or product fallback is authorized. If every form
fails, preserve the failure and review the frozen native policy under §8.

## Active scope amendment: Linux file auditing only (2026-12-25 Pacific)

Owner decision under the frozen plan §8, following 6432b73. This supersedes
the two-target hold and all Windows file delivery requirements below the
original design ceiling. The approved historical plan bytes, first attempts
and original unit numbering remain intact. There is no scheduled Windows
follow-up or Windows file support claim. No change to the memory API.

* W02 qualification now requires the Linux x64 glibc transaction on a
  controlled local volume. W05 is the negative platform boundary: reject
  Windows, including workstations, before any file I/O or loader. Keep drive
  syntax checks for invalid calls. Well-formed unsupported calls must fail
  with execution_failed, not_completed, not_published (CLI 4); invalid
  syntax or options are usage errors (CLI 64). No path fallback.
* Retire the executable NTFS probe and binding from N01/N04/P09. W05
  N03/N07 verify both input and output gates. W06 through W10 implement
  capture-to-report, private staging, no-replace publication, Python and CLI
  only on Linux. No changes to budgets, semantics, disclosure or dependencies.
* N02, N04, N06 through N11, installation and fault checks distinguish native
  Linux from explicit refusal. W11 keeps all 228 obligations and the negative
  controls. For G03/G05/G06/G09/G10 and W12 require native Linux 3.11 and
  3.13 on the same final candidate, full local verification and all four
  hosted jobs. Windows Server still checks memory behavior, packaging and
  denial, never a native success. G11, README and PR must state these limits.
  Release, merge and owner acceptance remain separate decisions.
* Original architecture §20.3 and the Windows symbol ceiling describe a
  dormant design. The 48-module inventory, immutable history, file scopes,
  stage guards and workflow do not change. Restoring native Windows would
  require a new scope decision and real target evidence.

### Last Windows attempt (historical, failed)

[51846834700](https://github.com/DavidWallstructurallaw/source-integrity-toolkit/actions/runs/51846834700),
6432b73929ddd031fffd959584fee63ad6329f63, attempt 1. On both Server 2025
x64 interpreters the first rename and both isolated controls (34-byte
buffer, second parent handle) returned 87. All three closed every tracked
handle and freed every tracked allocation. Collision was not reached.
No root cause or Windows 11 behavior inferred. The reproducer and bindings
are preserved at this exact commit. Both Ubuntu jobs proved protected ext4
relative open, successful rename and EEXIST with both identities preserved.
