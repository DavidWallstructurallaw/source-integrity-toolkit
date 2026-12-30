# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Direct current guarantees, with real positive controls before mutations.

Acceptance literals and failure categories are independently written; candidate
maps do not generate expectations. Actual Git histories exercise the current
context and risk routing, including restored changes and merge side branches.
"""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from tools import check_scaffold_boundary as guard

ANCHOR = "42a7cfe8743afbc95795040384aa93c7a5573207"
TREE = "e4df5963c3d55aa679c1b2b501595eab1b055b4d"
PARENTS = ['6a7241a27047edd74e66efaaba36c9d2f5d08388', 'c4d33492506c5756f78d463b278b2b234c6c8cac']
# Deterministic three-file fixture. No candidate code or authority is read
# from the synthetic evidence or review.
ENTRY = "16c635fd74d752a8582c3a84d0e8eabeb5bfb003"
ENTRY_TREE = "80fac93fa66c4d0811d4bb8afbaf8adbc6f90ed2"
PLAN_HASH = "58121348020be92746c9d215f1743e67af136ea27778826b4f0616281412043c"
FROZEN_SHA256 = {'PHASE_4_PLAN.md': '845ba52b795c38003acb64c2828457c4b6654ca62a8dd0f27f7e9183b16ff345',
 'tests/unit/test_findings.py': 'c983d76c246710c2728c1c27a077c70257c1c71c54c8b05b1268b1283bcab9ff',
 'PHASE_5_PLAN.md': 'f931d4c0b39fc9dec3b26a82d24f92bf5f1b9a912d024afd9f96f4a8b46fb66c',
 'phase5/boundary_review.md': '083a53f7f7c59e27787af0162e65fcb41a7a1cd2f465637925b7aa02b3fefe4e',
 'phase5/file_contract_coverage.json': 'a6edf853bdd0bca1877e93c636cd55084fa66acd221df87e682bc073fc359c32',
 'phase5/implementation_evidence.json': '8439874aa77401df1786181f2bcc8190e2e06e5619762cea1e7b31f4e3324cd9',
 'PHASE_5_COMPLETION.md': 'a335d126adf8f53eca6fe24dead0e582b4e912159b539eb3fb2640283887d0ed',
 'tests/fixtures/hero/fixture_manifest.json': '607fad79a03d6388e15cc3384c738cea6a1757574af9d333aca34676d141b7a6'}
PROJECT = "DavidWallstructurallaw/source-integrity-toolkit"
BRANCH = "phase6/h7-delivery"
PRODUCT = "src/source_integrity_toolkit/runtime/boundary.py"
PLAN = "PHASE_6_PLAN.md"
PATH_IDS = {'V01': 'tools/check_scaffold_boundary.py',
 'V02': 'tests/contract/test_verification_boundary.py',
 'V03': 'tests/scaffold/test_ci_contract.py',
 'V04': 'tests/scaffold/test_no_runtime_implementation.py',
 'V05': 'tests/security/test_preparation_inertness.py',
 'V06': 'tests/contract/test_phase3_transition.py',
 'P01': 'src/source_integrity_toolkit/runtime/boundary.py',
 'P02': 'src/source_integrity_toolkit/contracts/bundle.py',
 'P03': 'src/source_integrity_toolkit/validation/structure.py',
 'P04': 'src/source_integrity_toolkit/validation/references.py',
 'P05': 'src/source_integrity_toolkit/validation/semantics.py',
 'P06': 'src/source_integrity_toolkit/contracts/report.py',
 'P07': 'src/source_integrity_toolkit/graph/projections.py',
 'P08': 'src/source_integrity_toolkit/graph/traversal.py',
 'P09': 'src/source_integrity_toolkit/graph/cycles.py',
 'P10': 'src/source_integrity_toolkit/graph/witnesses.py',
 'P11': 'src/source_integrity_toolkit/analysis/origins.py',
 'P12': 'src/source_integrity_toolkit/analysis/contribution_profile.py',
 'P13': 'src/source_integrity_toolkit/analysis/process_comparison.py',
 'P14': 'src/source_integrity_toolkit/analysis/inventory.py',
 'P15': 'src/source_integrity_toolkit/analysis/findings.py',
 'P16': 'src/source_integrity_toolkit/analysis/evaluator_lineage.py',
 'P17': 'src/source_integrity_toolkit/analysis/context.py',
 'P18': 'src/source_integrity_toolkit/analysis/presence.py',
 'P19': 'src/source_integrity_toolkit/analysis/correction_routes.py',
 'P20': 'src/source_integrity_toolkit/analysis/correction_outcomes.py',
 'P21': 'src/source_integrity_toolkit/analysis/human_review.py',
 'P22': 'src/source_integrity_toolkit/runtime/disclosure.py',
 'P23': 'src/source_integrity_toolkit/reporting/assemble.py',
 'P24': 'src/source_integrity_toolkit/reporting/escaping.py',
 'P25': 'src/source_integrity_toolkit/reporting/json_report.py',
 'P26': 'src/source_integrity_toolkit/reporting/markdown_report.py',
 'P27': 'src/source_integrity_toolkit/contracts/evidence.py',
 'T01': 'tests/integration/test_analytical_hero_inputs.py',
 'T02': 'tests/integration/test_public_audit.py',
 'T03': 'tests/contract/test_realization_profile.py',
 'T04': 'tests/security/test_analytical_interruption.py',
 'T05': 'tests/unit/test_context_preservation.py',
 'T06': 'tests/integration/test_analytical_installed_runtime.py',
 'T07': 'tests/security/test_report_resource_limits.py',
 'T08': 'tests/integration/test_public_installed_runtime.py',
 'T09': 'tests/integration/test_file_installed_runtime.py',
 'T10': 'tests/integration/test_file_equivalence.py',
 'T11': 'tests/integration/test_report_determinism.py',
 'T12': 'tests/security/test_resource_profile.py',
 'T13': 'tests/security/test_file_effects.py',
 'N01': 'tests/integration/test_h7_costs.py',
 'N02': 'tests/contract/test_h7_delivery.py',
 'N03': 'tests/security/test_h7_accounting.py',
 'D01': 'PHASE_6_PLAN.md',
 'D02': 'phase6/boundary_review.md',
 'D03': 'phase6/h7_costs.json',
 'D04': 'phase6/coverage.json',
 'D05': 'phase6/implementation_evidence.json',
 'D06': 'README.md',
 'D07': 'phase6/release_readiness.md',
 'D08': 'PHASE_6_COMPLETION.md'}
# The unit lists from section 3 cross-check the path table from section 4.
UNIT_IDS = {1: 'V01 V02 V03 V04 V05 V06 D01 D02 D05 D06',
 2: 'T01 T02 T03 T04 T05 T06 N01 N02 D02 D03 D04 D05',
 3: 'P01 P02 P03 P04 P05 P06 P27 N01 N03 D03 D05',
 4: 'P01 P05 P06 P07 P08 P09 P10 P11 P12 P13 P14 P15 T01 T04 N01 N03 D03 D05',
 5: 'P01 P06 P15 P16 P17 P18 T01 T05 N01 N03 D03 D05',
 6: 'P01 P05 P06 P14 P15 P19 P20 P21 T01 T04 N01 N03 D03 D05',
 7: 'P01 P06 P22 P23 P24 P25 P26 T01 T02 T03 T07 N01 N02 N03 D03 D05',
 8: 'V03 T01 T02 T03 T04 T06 T08 T10 T11 N01 N02 D03 D04 D05 D06',
 9: 'V03 T06 T08 T09 T12 T13 N03 D04 D05',
 10: 'V03 D05 D06 D07 D08'}
SCOPES = set(PATH_IDS.values())
UNIT_PATHS = {n: {PATH_IDS[key] for key in keys.split()} for n, keys in UNIT_IDS.items()}
ACTIVATION = {p.removeprefix('src/source_integrity_toolkit/'): min(
    n for n, paths in UNIT_PATHS.items() if p in paths)
    for key, p in PATH_IDS.items() if key.startswith('P')}
SOURCE_SHA256 = {'__init__.py': 'aef3284e761a97f9248a334b412e6af4c4935d255d1781702936134df14cc520',
 'analysis/__init__.py': '2bcd171bde6b0b6c92c3a048cff959780e2e0616f468158b4b97d8967bf7e956',
 'analysis/context.py': '40cb6afefd1c187eaa8afe6555971d55da4cecba8ce3b157c83b42552e56a736',
 'analysis/contribution_profile.py': '4eccb7e682f8a8ce67192da1f7ccd3ced314b2f92e2cd2637444e9553ee502ed',
 'analysis/correction_outcomes.py': '11a09a667f6a2c6552a980875bf6f09255714582318263bc743db5907259af78',
 'analysis/correction_routes.py': '4935dd55e0f4b47b49b4e50d02b73dd816387fa93cdb6bc447ee8dde0c619c0f',
 'analysis/evaluator_lineage.py': '71e8a96caf3d25e9b6f130c99243ab5df16ab5a3407e8b39ac08f583a93c0cdd',
 'analysis/findings.py': '024d9b6a052dfd96334274282afb4f987089f4b585eb341374142888a32d1775',
 'analysis/human_review.py': 'bcff22f09add6285a2bcd744ab1e77d1d878f2a92eb1effb738564fe3716a3aa',
 'analysis/inventory.py': '6179f29dbff1afccb939d225947d57f9b9c1b4b03875f4ba992e993560087313',
 'analysis/origins.py': 'de77914facb7cfabc7390dcd84cbbc80c8c9823f67d3e2bcb8e826ec21b7fac0',
 'analysis/presence.py': '69b3447fa721f97ce0aa5d488a22e6798ffa2012e1ec73a047e4da1141e8c518',
 'analysis/process_comparison.py': '9d0777bf4fdd422f4392657c3407970c47093de4992cf3837c9a3fe6e3d7e9d0',
 'api.py': '89eb9dcc5681fc3c59ab62cd711c12918db22552ee538a6995272d93e4c48d9a',
 'cli.py': 'f94e343dc3345f4a40f3445334b3b909c3993fd9c170b8b0c53a8292299acd10',
 'contracts/__init__.py': '5a5c57d26930d12c3de59e180987f740b915e9eb17fd18a2daf29a6f91985432',
 'contracts/bundle.py': '7509a30f008de4ade02543bea26ccc4bd3d5843ae62f75b1841e2e61bcb903da',
 'contracts/constants.py': 'd4bee68c62ba495e6aca1fdba352b013f9cc4ed7c3583b61092af234827ad486',
 'contracts/evidence.py': '1b9be04cde9674cb250b34c9d6acfb43bfd35beb19f8ebbe9304f714ef3fc611',
 'contracts/execution.py': '7cac2e7cce700c5ad9d86620e88b4e75b38875be5bd541efd95ebfff68f7ca8c',
 'contracts/report.py': '35eedbebdecc330a8030cc6d2e5e76a952a5f0bf872ca23026b44740f74a0d37',
 'contracts/results.py': '565b4aa8d1053931b0b69b1af686b563427dce2b27be8215e916fbc18d335a11',
 'graph/__init__.py': '3db1c2c13cc1ae2bfb1a049894a04f7d27d7e6874d2079f1348d910aa0f5c943',
 'graph/cycles.py': '350e986d14aa6452c3a334eb4288d0d1b1105bdea6b0786c0ffc59380d8c5db9',
 'graph/projections.py': 'b3aa1df29751c0001446af84abcbbde84820576ecb39bc34ff693485b9aea76d',
 'graph/traversal.py': '95f9f8a3eec1828f458256c1438fbd169f615c9698daaca176776b803d54f8f7',
 'graph/witnesses.py': '40682c09e9d3b53d0d36c5204961eb16739d13b392be68c4bf9698cbd1c31b9f',
 'io/__init__.py': '252ed1b29bff2517bc3ce909f4695d0f67c4baf0f1d7707708124107fbba783b',
 'io/input_file.py': '5628507c0989e94a3b5b5401e570b19256c940204859da9e938178ea261dea1f',
 'io/output_directory.py': '8c044827bee321697b0d6bc409dffa3098c8f371b62cac7b99a8b52c4af4805c',
 'io/platform_linux.py': '353c8705a4176b931bd4b4d86933255eb0f82dde6ee43265b2e7845a5f3d908a',
 'io/platform_windows.py': '0535effd62032ad903c7f2ea775b915676238aadf79dd6488f0a560b695bb644',
 'io/publication.py': 'b924752b68844634d7448286e178d93b76bea7eacbe566ba6451207a2962d396',
 'reporting/__init__.py': 'f9db2edfae16c1062a74fcff49d6b5a68b25e35b108413cb1b2bab115ef9dcaa',
 'reporting/assemble.py': '766536534ad48c4fe3437d254d4ed7e67655ae08ef84115fccf2f700c1a3a759',
 'reporting/escaping.py': '6b7dbbec116dc34c4ca3969f659294a59a07f48f302efa39f9a9895d7c76b93a',
 'reporting/json_report.py': '8c047f778534e9e2febbd4cb1d5f413adc72ebca13fe80db179bdbadd10f6ee1',
 'reporting/markdown_report.py': 'e1e40d1669b7b9df09814fef33f9f3408961031f59368f8d89a34e7e2e434994',
 'runtime/__init__.py': '6bcbe18cb7295bd3339cf426931bdb29ed89edb348575d5deb070f008dec72c7',
 'runtime/boundary.py': 'c6545de7937d57dafad014426d1bf24332dbba95316aa49ccafeac46f91a6612',
 'runtime/diagnostics.py': '9b1a0d18de21d5a6f69e371e6a00b852e2be556e01da5b58bae1119cfbad8d10',
 'runtime/disclosure.py': '9cc14d906750df6a19c71d516b5fa283622987c6e03c65f88caf8663f3152220',
 'runtime/resources.py': 'b7c7fb0d5fba6f13c106d038726b688486b4bf7519f6b7795b574386d5227d46',
 'validation/__init__.py': '0688a44d77c520368899546cc30531aad2849443c12941b536539bab5aac218e',
 'validation/limits.py': 'f01e4e5cbc076b07440df19ed2524db549849fcc6cd9834648437ee61a5e53c8',
 'validation/references.py': '7ab63627c068b38364f5c47a6731903fc55bc9d86318bed4f182d9602418df7b',
 'validation/semantics.py': 'f98ce60e55d88f543c94a1e260d0172939eb061a983ade4a05f906f7df42ec5d',
 'validation/structure.py': 'bf2e61a236539b4b8bada935b39c46203bb8ccad4102e79730e9f84ba52fa315'}


def git(root, *args, input_bytes=None):
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_AUTHOR_DATE="2026-12-26T06:00:00+0000",
               GIT_COMMITTER_DATE="2026-12-26T06:00:00+0000")
    return subprocess.check_output(
        ["git", "-c", "core.autocrlf=false", "-c", "core.safecrlf=false",
         "-c", "user.name=P6 synthetic test", "-c", "user.email=p6-test@example.invalid", *args],
        cwd=root, env=env, input=input_bytes, stderr=subprocess.PIPE, timeout=60)


def _bootstrap_identity(root):
    # These are fresh Git reads for this exact root, not a cached guard verdict.
    assert (root / '.git').is_dir() and not (root / '.git').is_symlink()
    assert not (root / '.git/commondir').exists()
    assert not (root / '.git/objects/info/alternates').exists()
    assert git(root, 'rev-parse', 'HEAD').decode().strip() == ENTRY
    assert git(root, 'rev-parse', 'HEAD^{tree}').decode().strip() == ENTRY_TREE
    assert git(root, 'status', '--porcelain') == b''


def _repository_file_hashes(root):
    # Include the complete private .git directory, index, refs and objects.
    # Generated seed repositories contain ordinary files, not shared links.
    files = {}
    for path in sorted(root.rglob('*')):
        assert not path.is_symlink(), path
        if path.is_file():
            files[path.relative_to(root).as_posix()] = hashlib.sha256(path.read_bytes()).hexdigest()
    return files


def _copy_bootstrap_repository(seed, path):
    # copytree/copy2 creates separate files, including every Git object. Do not
    # replace this with worktrees, shared clones, alternates or hard links.
    shutil.copytree(seed, path)
    _bootstrap_identity(path)
    return path


@pytest.fixture(scope='module')
def repo_seed(tmp_path_factory):
    # Deferred until a repository test executes: collection remains Git-free.
    parent = tmp_path_factory.mktemp('p6-bootstrap-seed')
    path = parent / 'repository'
    git(parent, "clone", "--quiet", "--no-checkout", "--no-hardlinks", str(ROOT), str(path))
    git(path, "checkout", "--quiet", "--detach", ANCHOR)
    original = (ROOT / PLAN).read_bytes()
    assert hashlib.sha256(original).hexdigest() == PLAN_HASH
    (path / PLAN).write_bytes(original)
    edit(path, PATH_IDS["D02"], b'Synthetic review\n')
    edit(path, PATH_IDS["D05"], b'{"unit":1}\n')
    assert commit(path, "Synthetic P6 bootstrap") == ENTRY
    # Entry bytes and metadata are fixed independently of the mutable HEAD.
    _bootstrap_identity(path)
    original_files = _repository_file_hashes(path)
    yield path
    _bootstrap_identity(path)
    assert _repository_file_hashes(path) == original_files


@pytest.fixture
def repo(tmp_path, repo_seed):
    return _copy_bootstrap_repository(repo_seed, tmp_path / 'repository')


def test_bootstrap_repository_copies_isolate_files_history_and_objects(repo_seed, tmp_path):
    first = _copy_bootstrap_repository(repo_seed, tmp_path / 'first')
    second = _copy_bootstrap_repository(repo_seed, tmp_path / 'second')
    original_seed = _repository_file_hashes(repo_seed)
    original_second = _repository_file_hashes(second)
    assert set(original_seed) == set(original_second)
    for name in original_seed:
        assert not os.path.samefile(repo_seed / name, first / name)
        assert not os.path.samefile(repo_seed / name, second / name)
        assert not os.path.samefile(first / name, second / name)

    tracked = first / 'README.md'
    original_tracked = tracked.read_bytes()
    tracked.write_bytes(original_tracked + b'\n# isolated synthetic repository change\n')
    assert tracked.read_bytes() != original_tracked
    git(first, 'replace', ENTRY, ANCHOR)
    assert git(first, 'replace', '-l').decode().splitlines() == [ENTRY]
    (first / '.git/shallow').write_text(ENTRY + '\n', encoding='ascii')
    assert (first / '.git/shallow').read_text(encoding='ascii') == ENTRY + '\n'
    loose = first / '.git/objects' / ENTRY[:2] / ENTRY[2:]
    original_object = loose.read_bytes()
    assert original_object
    loose.chmod(loose.stat().st_mode | 0o200)
    loose.write_bytes(original_object[:-1] + bytes([original_object[-1] ^ 1]))
    assert loose.read_bytes() != original_object

    for unchanged, original in ((repo_seed, original_seed), (second, original_second)):
        _bootstrap_identity(unchanged)
        assert _repository_file_hashes(unchanged) == original


def edit(root, path, data=b"\n# synthetic P6 review change\n"):
    target = root / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((target.read_bytes() if target.exists() else b"") + data)


def commit(root, message="Synthetic P6 test change", *, unit=1):
    git(root, "add", "-A")
    git(root, "commit", "--quiet", "-m", message + "\n\nSIT-Phase-Unit: P6-W%02d" % unit)
    return git(root, "rev-parse", "HEAD").decode().strip()


def advance(root, stage):
    checkpoints = {1: ENTRY}
    for unit in range(2, stage + 1):
        record = root / 'phase6/implementation_evidence.json'
        record.parent.mkdir(exist_ok=True)
        # Match .gitattributes even on Windows: checkout compares raw bytes.
        record.write_text(json.dumps({'synthetic_unit': unit}) + '\n', encoding='utf-8', newline='\n')
        for key in {2: ("N01", "N02", "D03", "D04"), 3: ("N03",), 10: ("D07", "D08")}.get(unit, ()):
            edit(root, PATH_IDS[key], b'{}\n')
        checkpoints[unit] = commit(root, 'Synthetic ordered checkpoint', unit=unit)
    return checkpoints


def event(head=ENTRY, base=ANCHOR):
    return {"repository": {"full_name": PROJECT}, "pull_request": {
        "head": {"sha": head, "ref": BRANCH, "repo": {"full_name": PROJECT}},
        "base": {"sha": base, "ref": "main", "repo": {"full_name": PROJECT}}}}


def push_event(root, head, base=ANCHOR):
    message = git(root, 'cat-file', 'commit', head).partition(b'\n\n')[2].decode('utf-8')
    return {'repository': {'full_name': PROJECT}, 'ref': 'refs/heads/main',
            'before': base, 'after': head, 'head_commit': {'id': head, 'message': message}}


def verified(root, head=ENTRY):
    result = guard.current_verify(root, "pull_request", json.dumps(event(head)), head)
    assert result["ok"] and result["clean"] and result["unit"] == "P6-W01"
    assert result["checked_modules"] == 48
    return result


def test_current_anchor_and_frozen_records(repo, monkeypatch):
    assert guard.P6_ACCEPTED_HEAD == ANCHOR and guard.P6_ACCEPTED_TREE == TREE
    assert list(guard.P6_ACCEPTED_PARENTS) == PARENTS
    assert guard.P6_PLAN_SHA256 == PLAN_HASH and set(guard.P6_PATHS) == SCOPES
    assert guard.P6_PATH_IDS == PATH_IDS
    assert not hasattr(guard, "P6_REPAIR_PARENT")
    for path, digest in FROZEN_SHA256.items():
        assert hashlib.sha256((ROOT / path).read_bytes()).hexdigest() == digest
    assert guard.P6_PLAN == PLAN and guard.P6_REPOSITORY == PROJECT and guard.P6_BRANCH == BRANCH
    assert len(SCOPES) == 57 and len(ACTIVATION) == 27
    assert {int(str(n).removeprefix('P6-W')): set(v) for n, v in guard.P6_UNIT_PATHS.items()} == UNIT_PATHS
    assert {k.removeprefix('src/source_integrity_toolkit/'): v for k, v in guard.P6_ACTIVATION.items()} == ACTIVATION
    baseline, blobs = guard.current_authority(repo)
    assert len(baseline) == 256
    observed = {path.removeprefix('src/source_integrity_toolkit/'):
                hashlib.sha256(blobs[oid]).hexdigest()
                for path, (_, oid) in baseline.items() if path.startswith('src/')}
    assert observed == SOURCE_SHA256
    assert all(guard.git_blob(blobs[oid]) == oid for _, oid in baseline.values())
    assert hashlib.sha256((repo / PLAN).read_bytes()).hexdigest() == PLAN_HASH
    verified(repo)
    monkeypatch.setattr(guard, 'P6_ACCEPTED_TREE', '0' * 40)
    with pytest.raises(ValueError, match='^current_accepted_anchor_mismatch$'):
        guard.current_authority(repo)


@pytest.mark.parametrize('case', ['plan_and_map', 'policy_and_product', 'map_and_product', 'frozen_record'])
def test_current_paired_metadata_and_source_mutations_fail(repo, case):
    verified(repo)
    mapping = repo / 'phase6/implementation_evidence.json'
    mapping.parent.mkdir(exist_ok=True)
    mapping.write_text(json.dumps({'authorized': True, 'scope': [PRODUCT], 'unit': 'P6-W10'}), encoding='utf-8')
    assert guard.current_checkout(repo, ENTRY, require_clean=False)['clean'] is False
    if case == 'plan_and_map':
        edit(repo, PLAN, b'\nGrant all product paths.\n')
        reason = 'current_approved_plan_changed'
    else:
        edit(repo, PRODUCT if case != 'frozen_record' else 'PHASE_4_PLAN.md')
        if case == 'policy_and_product':
            (repo / 'phase3/module_policy.json').write_text('{"active_unit":"P6-W10","all_active":true}', encoding='utf-8')
        reason = 'current_frozen_file_changed' if case in ('frozen_record', 'policy_and_product') else 'current_premature_activation'
    with pytest.raises(ValueError, match='^' + reason + '$'):
        guard.current_checkout(repo, ENTRY, require_clean=False)


def module_sources():
    package = ROOT / "src/source_integrity_toolkit"
    return {p.relative_to(package).as_posix(): p.read_bytes() for p in package.rglob("*.py")}


@pytest.fixture(scope="module")
def current_stage():
    # Resolve actual checkout provenance only during test execution. Collection
    # remains Git-free, and an earlier-owner repair cannot lower activation.
    state = guard.current_local_state(ROOT)
    return state["activation_stage"]


@pytest.mark.parametrize("case", ["without_git", "git_blocked", "poisoned_git_output"])
def test_current_test_loading_has_no_historical_blob_execution(tmp_path, case):
    paths = ["tests/scaffold/" + name + ".py" for name in (
        "test_imports", "test_module_manifest", "test_no_runtime_implementation",
        "test_layer_boundaries", "test_contract_catalogs", "test_ci_contract")]
    paths.append("tests/contract/test_verification_boundary.py")
    root = ROOT
    if case == "without_git":
        root = tmp_path / "source-only"
        for relative in [*paths, "tools/check_scaffold_boundary.py"]:
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / relative, target)
        assert not (root / ".git").exists()
    script = r'''
import ast, inspect, json, os, subprocess, sys
from pathlib import Path
from unittest.mock import patch
root, case, paths = Path(sys.argv[1]), sys.argv[2], json.loads(sys.argv[3])
sys.path[:0] = [str(root), str(root / "src")]
os.environ.update(PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", SIT_PHASE_UNIT="INVALID-CONTEXT")
import pytest
calls = []
poison = b'raise AssertionError("historical_source_executed")\n'
original = subprocess.check_output
def source_gate(command, *args, **kwargs):
    if isinstance(command, (list, tuple)) and Path(str(command[0])).name.lower() in ("git", "git.exe"):
        calls.append(list(command))
        if case == "poisoned_git_output":
            return poison.decode() if kwargs.get("text") else poison
        raise RuntimeError("git_disabled_for_test_loading")
    return original(command, *args, **kwargs)
def audit(event, args):
    if event == "subprocess.Popen" and Path(str(args[0])).name.lower() in ("git", "git.exe"):
        calls.append(list(args[1]))
        raise RuntimeError("git_disabled_for_test_loading")
sys.addaudithook(audit)
class Capture:
    def pytest_collection_finish(self, session):
        self.items = list(session.items)
capture = Capture()
with patch.object(subprocess, "check_output", source_gate):
    # Prove the gate is active before using its zero-call result as evidence.
    if case == "poisoned_git_output":
        assert subprocess.check_output(["git", "show", "fixture:source.py"]) == poison
    else:
        try:
            subprocess.check_output(["git", "show", "fixture:source.py"])
        except RuntimeError as error:
            assert str(error) == "git_disabled_for_test_loading"
        else:
            raise AssertionError("inactive_git_gate")
    assert len(calls) == 1
    calls.clear()
    status = pytest.main([*paths, "--collect-only", "-q", "-p", "no:cacheprovider"], plugins=[capture])
assert status == 0 and capture.items and calls == []
assert {item.nodeid.split("::", 1)[0] for item in capture.items} == set(paths)
assert len({item.nodeid for item in capture.items}) == len(capture.items)
for item in capture.items:
    function = inspect.unwrap(item.obj)
    path = root / item.nodeid.split("::", 1)[0]
    assert Path(function.__code__.co_filename).resolve() == path.resolve()
    declarations = [node for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
                    if isinstance(node, ast.FunctionDef) and node.name == function.__name__]
    assert any(min([node.lineno] + [d.lineno for d in node.decorator_list]) ==
               function.__code__.co_firstlineno for node in declarations)
from tools import check_scaffold_boundary as guard
assert not hasattr(guard, "load_phase1_test")
print("CURRENT_SOURCE_LOADING_OK")
'''
    result = subprocess.run([sys.executable, "-I", "-B", "-c", script, str(root), case, json.dumps(paths)],
                            cwd=root, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.splitlines()[-1] == "CURRENT_SOURCE_LOADING_OK"


def test_current_package_probe_cannot_substitute_for_checkout_authorization(repo):
    command = [sys.executable, '-I', '-B', '-O', str(ROOT / 'tools/check_scaffold_boundary.py'),
               '--root', str(repo), '--modules-only']
    for package_stage in ([], ['--unit', 'P6-W01'], ['--stage', '1'],
                          ['--unit', 'P6-W01', '--stage', '1']):
        positive = subprocess.run(command + package_stage, capture_output=True, text=True, timeout=60)
        assert positive.returncode == 0, positive.stdout + positive.stderr
        report = json.loads(positive.stdout)
        assert report['ok'] and report['checked_modules'] == 48
    for context in (['--head', ENTRY], ['--event-name', 'pull_request'],
                    ['--event-file', str(repo / 'event.json')]):
        refused = subprocess.run(command + context, capture_output=True, text=True, timeout=60)
        assert refused.returncode == 1
        assert json.loads(refused.stdout) == {
            'ok': False, 'issues': [{'code': 'current_external_context_required'}]}
    verified(repo)
    edit(repo, 'README.md')
    package_only = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert package_only.returncode == 0 and json.loads(package_only.stdout)['ok']
    with pytest.raises(ValueError, match='^current_dirty_checkout$'):
        guard.current_checkout(repo, ENTRY)


@pytest.mark.parametrize("path", sorted(FROZEN_SHA256))
def test_prior_plans_and_evidence_are_frozen_even_after_w10(repo, path):
    before = advance(repo, 10)[10]
    assert guard.current_history(repo, ANCHOR, before)[-1]["activation_stage"] == 10
    original = (repo / path).read_bytes()
    assert hashlib.sha256(original).hexdigest() == FROZEN_SHA256[path]
    edit(repo, path)
    changed = commit(repo, unit=1)
    (repo / path).write_bytes(original)
    restored = commit(repo, unit=1)
    assert git(repo, "diff", "--name-only", before, restored) == b""
    assert changed in git(repo, "rev-list", ANCHOR + ".." + restored).decode()
    with pytest.raises(ValueError, match="^current_frozen_file_changed$"):
        guard.current_history(repo, ANCHOR, restored)


C3_SHA256 = {'analysis/human_review.py': '5f86417368b348e7c2f6cf355555e04c696275179713b4b76f1fa07488bb4d25',
 'api.py': '13f609ed2ef4a657e3aea31399633404b64ed93aa7c0627273225400fe1923ad',
 'cli.py': '7f95860cd26e34ed8dfbcefc1798a218795a38b3eac10729c57b115495414b50',
 'reporting/assemble.py': '45e1e20d805eb48e196efff4480a11a34764e2c118947edb0b4881a22d8d3ca9',
 'runtime/boundary.py': '33d87050d77753dc928847b6c3cf9a3c8534678d77c8bdbc0d5f1e750481106e',
 'runtime/resources.py': '4d31696329e5741980a8c5ca8c1f095a45810b0aa22cfe2cc36a0070f819d2b2'}


def test_current_package_frozen_preparation_bytes_have_positive_and_negative_controls(current_stage):
    sources = module_sources()
    frozen = {path for path in SOURCE_SHA256
              if path not in ACTIVATION or current_stage < ACTIVATION[path]}
    assert set(sources) == set(SOURCE_SHA256)
    expected = SOURCE_SHA256 | C3_SHA256 if current_stage >= 5 else SOURCE_SHA256
    assert {p: hashlib.sha256(sources[p]).hexdigest() for p in frozen} == {p: expected[p] for p in frozen}
    # The anchor test still checks all 48 original hashes. Current bytes remain
    # pinned only until their independently transcribed activation boundary.
    assert guard.current_module_issues(sources, stage=current_stage) == []
    permanent = set(SOURCE_SHA256) - set(ACTIVATION)
    assert len(permanent) == 21
    for stage, paths, suffix in (
        (current_stage, sorted(frozen), b'\n# unauthorized byte change\n'),
        (10, sorted(permanent), b'\n# permanently frozen byte change\n'),
    ):
        variants = (sources | {path: sources[path] + suffix} for path in paths)
        results = guard._module_variant_issues(variants, stage)
        for path, issues in zip(paths, results, strict=True):
            assert (path, 'accepted_blob_changed') in issues
            assert {p for p, code in issues if code == 'accepted_blob_changed'} == {path}
    assert guard.current_module_issues(sources, stage=current_stage) == []


@pytest.mark.parametrize("case,code", [
    ("extra", "unexpected_module"), ("missing", "missing_module"),
    ("protected", "non_scaffold_body"), ("syntax", "invalid_python"),
    ("public_report", "forbidden_effect"),
    ("encoding", "invalid_utf8"), ("active_size", "oversize_module"), ("inert_size", "oversize_module"),
])
def test_current_module_ceiling_and_protected_slots(case, code, current_stage):
    sources = module_sources()
    assert len(sources) == 48
    assert len(ACTIVATION) == 27 and len(set(sources) - set(ACTIVATION)) == 21
    assert guard.current_module_issues(sources, stage=current_stage) == []
    path = "graph/cycles.py"
    if case == "extra": path = "analysis/future.py"; sources[path] = b""
    elif case == "missing": del sources[path]
    elif case == "protected": path = "io/__init__.py"; sources[path] = b"ACTIVE = {}\n"
    elif case == "public_report":
        path = "api.py"
        sources[path] = b'def audit_bundle(x):\n    return open("x")\n'
        assert (path, "accepted_blob_changed") in guard.current_module_issues(sources, stage=current_stage)
    elif case == "syntax": sources[path] = b"def (\n"
    elif case == "encoding": sources[path] = b"\xff"
    else:
        limit = 262144 if case == "active_size" else 16384
        if case == "inert_size": path = "io/__init__.py"
        sources[path] = b"#" * limit
        assert (path, "oversize_module") not in guard.current_module_issues(sources, stage=current_stage)
        sources[path] += b"#"
    assert (path, code) in guard.current_module_issues(sources, stage=current_stage)
    assert guard.current_module_issues(module_sources(), stage=current_stage) == []


@pytest.mark.parametrize("path,reason", [
    ("src/source_integrity_toolkit/hidden.pyc", "current_unexpected_source_file"),
    ("src/source_integrity_toolkit/native.pyd", "current_unexpected_source_file"),
    ("src/source_integrity_toolkit/__pycache__/injected.py", "current_unexpected_cache_entry"),
    ("src/source_integrity_toolkit/unapproved/hidden.pyc", "current_unexpected_source_directory"),
    ("src/extra/hidden.pyc", "current_unexpected_source_entry"),
])
def test_current_module_tree_includes_ignored_paths(repo, path, reason):
    assert guard.current_modules(repo) == 48
    edit(repo, path)
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_modules(repo)
    (repo / path).unlink()
    if path.startswith("src/extra/") or "/unapproved/" in path:
        (repo / path).parent.rmdir()
    assert guard.current_modules(repo) == 48


def test_current_context_comes_from_exact_external_event(repo, tmp_path):
    result = verified(repo)
    assert result['base'] == ANCHOR and result['head'] == ENTRY
    pushed = push_event(repo, ENTRY)
    with pytest.raises(ValueError, match='^current_invalid_main_merge$'):
        guard.current_context('push', json.dumps(pushed), ENTRY, root=repo)
    event_file = tmp_path / 'runner-event.json'
    event_file.write_text(json.dumps(event()), encoding='utf-8')
    command = [sys.executable, '-I', '-B', '-O', str(ROOT / 'tools/check_scaffold_boundary.py'),
               '--root', str(repo), '--unit', 'P6-W01', '--event-name', 'pull_request',
               '--event-file', str(event_file), '--head', ENTRY]
    positive = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert positive.returncode == 0, positive.stdout + positive.stderr
    assert json.loads(positive.stdout)['unit'] == 'P6-W01'
    edit(repo, PRODUCT)
    negative = subprocess.run(command, capture_output=True, text=True, timeout=60)
    assert negative.returncode == 1
    assert json.loads(negative.stdout)['issues'] == [{'code': 'current_premature_activation'}]


@pytest.mark.parametrize('case,reason', [
    ('head', 'current_event_head_mismatch'), ('branch', 'current_unapproved_branch'),
    ('fork', 'current_unapproved_branch'), ('base_ref', 'current_wrong_base_ref'),
    ('repository', 'current_wrong_repository'), ('base', 'current_invalid_base'),
    ('missing', 'current_malformed_event'), ('duplicate', 'duplicate_policy_key'),
    ('unknown_event', 'current_unsupported_event'), ('forged_message', 'current_event_commit_mismatch'),
])
def test_current_context_rejects_candidate_self_authorization(repo, monkeypatch, case, reason):
    normal = event()
    monkeypatch.setenv('SIT_PHASE_UNIT', 'P6-W10')
    assert guard.current_context('pull_request', json.dumps(normal), ENTRY, root=repo)['unit'] == 'P6-W01'
    normal['candidate_authority'] = {'approved': True, 'allowed_paths': [PRODUCT]}
    normal['pull_request']['title'] = 'SIT-Phase-Unit: P6-W10'
    name, raw = 'pull_request', None
    if case == 'head': normal['pull_request']['head']['sha'] = ANCHOR
    elif case == 'branch': normal['pull_request']['head']['ref'] = 'phase3/p3-w15'
    elif case == 'fork': normal['pull_request']['head']['repo']['full_name'] = 'fictional/fork'
    elif case == 'base_ref': normal['pull_request']['base']['ref'] = 'unreviewed'
    elif case == 'repository': normal['repository']['full_name'] = 'fictional/other'
    elif case == 'base': normal['pull_request']['base']['sha'] = '0' * 40
    elif case == 'missing': del normal['pull_request']
    elif case == 'duplicate': raw = '{"repository":{},"repository":{}}'
    elif case == 'unknown_event': name = 'workflow_dispatch'
    else:
        name, normal = 'push', push_event(repo, ENTRY)
        normal['head_commit']['message'] = 'SIT-Phase-Unit: P6-W10'
    with pytest.raises(ValueError, match='^' + reason + '$'):
        guard.current_context(name, raw or json.dumps(normal), ENTRY, root=repo)


@pytest.mark.parametrize('case,value,reason', [
    ('branch', 'phase6/h7-delivery; injected', 'current_unapproved_branch'),
    ('branch', 'phase6/h7-delivery\n', 'current_unapproved_branch'),
    ('branch', 'phase6/h7-delivery/extra', 'current_unapproved_branch'),
    ('branch', 'verification/consolidation', 'current_unapproved_branch'),
    ('branch', 'phase5/file-audit', 'current_unapproved_branch'),
    ('branch', 'phase4/public-report', 'current_unapproved_branch'),
    ('push_ref', 'refs/heads/phase6/h7-delivery', 'current_unsupported_event'),
    ('push_after', ANCHOR, 'current_event_head_mismatch'),
    ('push_head_id', ANCHOR, 'current_event_head_mismatch'),
    ('push_deleted', True, 'current_event_head_mismatch'),
    ('push_forced', True, 'current_event_head_mismatch'),
    ('base', 'HEAD', 'current_invalid_base'), ('base', None, 'current_invalid_base'),
    ('base', ENTRY, 'current_invalid_base'),
    ('review_head', ENTRY[:12], 'current_invalid_review_head'),
    ('review_head', ENTRY.upper(), 'current_invalid_review_head'),
    ('review_head', None, 'current_invalid_review_head'),
])
def test_current_context_preserves_exact_branch_footer_and_commit_boundaries(repo, case, value, reason):
    normal = event()
    assert guard.current_context('pull_request', json.dumps(normal), ENTRY, root=repo)['unit'] == 'P6-W01'
    push = push_event(repo, ENTRY)
    with pytest.raises(ValueError, match='^current_invalid_main_merge$'):
        guard.current_context('push', json.dumps(push), ENTRY, root=repo)
    name, head = 'pull_request', ENTRY
    if case == 'branch': normal['pull_request']['head']['ref'] = value
    elif case == 'base': normal['pull_request']['base']['sha'] = value
    elif case == 'review_head': head = value
    else:
        name, normal = 'push', push
        if case == 'push_head_id': normal['head_commit']['id'] = value
        else: normal[case.removeprefix('push_')] = value
    with pytest.raises(ValueError, match='^' + reason + '$'):
        guard.current_context(name, json.dumps(normal), head, root=repo)


@pytest.mark.parametrize("path", [PRODUCT, "README.md.bak", "tests/contract/test_verification_boundaries.py",
                                   "./README.md", "tests/../README.md", "README.md/", "README.md:stream",
                                   "tests\\contract\\test_verification_boundary.py"])
def test_current_exact_scope_rejects_unlisted_and_lookalike_paths(repo, path):
    baseline, blobs = guard.current_authority(repo)
    actual = guard._current_snapshot(repo, ENTRY)
    blobs.update(guard._current_objects(repo, [actual[PLAN][1]], "blob"))
    guard.current_scope(baseline, actual, blobs.__getitem__)
    changed = dict(actual)
    changed[path] = ("100644", "0" * 40)
    expected = ("current_premature_activation" if path == PRODUCT else
                "current_path_alias" if path in {"./README.md", "tests/../README.md", "README.md/", "README.md:stream",
                                                "tests\\contract\\test_verification_boundary.py"} else "current_unlisted_path")
    with pytest.raises(ValueError, match="^" + expected + "$"):
        guard.current_scope(baseline, changed, blobs.__getitem__)


@pytest.mark.parametrize("case,reason", [
    ("unstaged", "current_premature_activation"), ("staged_restored", "current_premature_activation"),
    ("untracked", "current_unlisted_path"), ("deleted", "current_forbidden_deletion"),
    ("rename", "current_unlisted_path"), ("assume_unchanged", "current_premature_activation"),
    ("mode", "current_file_mode_changed"), ("allowed_dirty", "current_dirty_checkout"),
    ("wrong_head", "current_checkout_head_mismatch"), ("mixed_semantic", "current_mixed_semantics_changed"),
    ("mixed_transport", "current_frozen_file_changed"),
])
def test_current_checkout_rejects_out_of_scope_states(repo, case, reason):
    verified(repo)
    if case == "untracked": edit(repo, "unapproved.txt")
    elif case == "deleted": (repo / PRODUCT).unlink()
    elif case == "rename": (repo / PRODUCT).rename(repo / "renamed.py")
    elif case == "mode": git(repo, "update-index", "--chmod=+x", PRODUCT)
    elif case == "allowed_dirty": edit(repo, "README.md")
    elif case == "mixed_transport":
        path = repo / "tests/contract/test_report_contract.py"
        before = path.read_bytes()
        old = b'assert error.reason_code == "execution_failed"'
        assert old in before
        path.write_bytes(before.replace(old, b'assert True', 1))
    elif case == "mixed_semantic":
        path = repo / "tests/security/test_preparation_inertness.py"
        before = path.read_text(encoding="utf-8")
        assert "assert type(value) is _SafeDiagnostic" in before
        path.write_text(before.replace("assert type(value) is _SafeDiagnostic", "assert True"), encoding="utf-8")
    elif case != "wrong_head":
        original = (repo / PRODUCT).read_bytes()
        edit(repo, PRODUCT)
        if case == "staged_restored":
            git(repo, "add", PRODUCT); (repo / PRODUCT).write_bytes(original)
        if case == "assume_unchanged": git(repo, "update-index", "--assume-unchanged", PRODUCT)
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_checkout(repo, ANCHOR if case == "wrong_head" else ENTRY)


@pytest.mark.parametrize("path,payload,code", [
    ("graph/cycles.py", b'def f():\n    return open("x")\n', "forbidden_effect"),
    ("graph/cycles.py", b'def f():\n    return eval("1")\n', "forbidden_effect"),
    ("graph/cycles.py", b"import socket\n", "unapproved_import"),
    ("graph/cycles.py", b"import ctypes\n", "unapproved_import"),
    ("graph/cycles.py", b"import subprocess\n", "unapproved_import"),
    ("runtime/boundary.py", b"from pathlib import Path\n", "unapproved_import"),
    ("runtime/boundary.py", b"import recursive_integrity_toolkit\n", "unapproved_import"),
    ("graph/cycles.py", b"VALUE = sum((1, 2))\n", "import_time_execution"),
    ("graph/cycles.py", b"def f(x=sum((1, 2))):\n    return x\n", "import_time_execution"),
    ("graph/cycles.py", b"class X(metaclass=type):\n    pass\n", "custom_metaclass"),
    ("graph/cycles.py", b"async def f():\n    pass\n", "async_execution_not_selected"),
    ("graph/cycles.py", b'VALUE = "tests/golden/answer"\n', "runtime_catalog_or_oracle_reference"),
    ("contracts/results.py", b"from source_integrity_toolkit.runtime import boundary\n", "layer_violation"),
    ("analysis/origins.py", b"from source_integrity_toolkit.io import publication\n", "forbidden_dependency"),
    ("analysis/origins.py", b"from ..io import output_directory\n", "forbidden_dependency"),
    ("runtime/boundary.py", b"from ..io import platform_windows\n", "forbidden_dependency"),
    ("graph/cycles.py", b"from ..... import x\n", "relative_import_escape"),
    ("graph/cycles.py", b"from typing import *\n", "wildcard_import"),
])
def test_current_live_effects_and_dependencies(path, payload, code, current_stage):
    sources = module_sources()
    assert guard.current_module_issues(sources, stage=current_stage) == []
    assert code in guard.current_live_issues(path, payload.decode(), stage=1)


def test_current_live_declaration_positive_control():
    path = 'reporting/assemble.py'
    source = ('from dataclasses import dataclass\n@dataclass(frozen=True)\n'
              'class Record:\n    value: int = 1\n\ndef f(value):\n    return value\n')
    assert guard.current_live_issues(path, source, stage=3) == []
    sources = module_sources()
    sources[path] = b'from . import json_report\n'
    sources['reporting/json_report.py'] = b'from . import assemble\n'
    assert ('src/source_integrity_toolkit', 'import_cycle') in guard.current_module_issues(sources, stage=5)


def test_reporting_composition_activation_does_not_grant_lower_layers_authority():
    source = 'from ..reporting import assemble\n'
    for stage in (1, 5, 9, 10):
        assert guard.current_live_issues('runtime/boundary.py', source, stage=stage) == []
        assert 'layer_violation' in guard.current_layer_issues(
            'reporting/assemble.py', 'from ..analysis import origins\n', stage=stage)
        assert 'layer_violation' in guard.current_layer_issues(
            'contracts/report.py', 'from ..runtime import boundary\n', stage=stage)
        assert 'layer_violation' in guard.current_layer_issues(
            'analysis/origins.py', 'from ..io import platform_windows\n', stage=stage)
        for adapter in ('platform_linux', 'output_directory', 'publication'):
            payload = f'def _capture():\n    from ..io import {adapter}\n'
            assert guard.current_live_issues('runtime/boundary.py', payload, stage=stage) == []
        assert 'forbidden_dependency' in guard.current_live_issues(
            'runtime/boundary.py', 'from ..io import platform_windows\n', stage=stage)


LINUX_BIND = "def _bind():\n    import ctypes\n    libc = ctypes.CDLL(None, use_errno=True)\n    libc.renameat2.restype = ctypes.c_int\n"
WINDOWS_BIND = ("def _bind():\n    import ctypes\n    ntdll = ctypes.WinDLL('ntdll.dll', winmode=2048)\n"
                "    ntdll.NtCreateFile.restype = ctypes.c_int\n")


@pytest.mark.parametrize("adapter,source", [
    ("io/platform_linux.py", LINUX_BIND), ("io/platform_windows.py", WINDOWS_BIND)])
def test_native_bindings_are_lazy_closed_and_adapter_specific(adapter, source):
    other = "io/platform_linux.py" if adapter.endswith("windows.py") else "io/platform_windows.py"
    for stage in (1, 2, 7, 10):
        assert bool(guard.current_live_issues(adapter, source, stage=stage)) == adapter.endswith("windows.py")
        assert guard.current_live_issues(other, source, stage=stage)
        for outsider in ("runtime/boundary.py", "api.py", "analysis/origins.py"):
            assert guard.current_live_issues(outsider, source, stage=stage)


@pytest.mark.parametrize("adapter,good,needle,mutation", [
    ("io/platform_linux.py", LINUX_BIND, "None", "'libc.so.6'"),
    ("io/platform_linux.py", LINUX_BIND, "ctypes.CDLL(None", "ctypes.CDLL(name"),
    ("io/platform_linux.py", LINUX_BIND, "ctypes.CDLL", "getattr(ctypes, 'CDLL')"),
    ("io/platform_linux.py", LINUX_BIND, "libc.renameat2", "libc.system"),
    ("io/platform_linux.py", LINUX_BIND, "libc.renameat2", "getattr(libc, name)"),
    ("io/platform_linux.py", LINUX_BIND, "libc.renameat2", "libc[name]"),
    ("io/platform_linux.py", LINUX_BIND, "libc =", "open('unused')\n    libc ="),
    ("io/platform_linux.py", LINUX_BIND, "libc =", "import socket\n    libc ="),
    ("io/platform_linux.py", LINUX_BIND, "libc =", "import subprocess\n    libc ="),
    ("io/platform_linux.py", LINUX_BIND, "import ctypes", "import ctypes as native"),
    ("io/platform_linux.py", LINUX_BIND, "import ctypes", "from ctypes import CDLL as load"),
    ("io/platform_linux.py", LINUX_BIND, "def _bind():\n    import ctypes", "import ctypes\ndef _bind():"),
    ("io/platform_windows.py", WINDOWS_BIND, "'ntdll.dll'", "'local.dll'"),
    ("io/platform_windows.py", WINDOWS_BIND, ", winmode=2048", ""),
    ("io/platform_windows.py", WINDOWS_BIND, "winmode=2048", "winmode=0"),
    ("io/platform_windows.py", WINDOWS_BIND, "ntdll.NtCreateFile", "ntdll.NtDeleteFile"),
    ("io/platform_windows.py", WINDOWS_BIND, "ntdll.NtCreateFile", "ctypes.CFUNCTYPE(None)"),
])
def test_native_binding_mutations_fail_without_loading_the_library(adapter, good, needle, mutation):
    assert good.count(needle) == 1
    assert bool(guard.current_live_issues(adapter, good, stage=10)) == adapter.endswith("windows.py")
    assert guard.current_live_issues(adapter, good.replace(needle, mutation), stage=10)


@pytest.mark.parametrize("adapter,good,target", [
    ("io/platform_linux.py", LINUX_BIND, "libc.renameat2"),
    ("io/platform_windows.py", WINDOWS_BIND, "ntdll.NtCreateFile"),
])
def test_native_calls_remain_linux_only_without_aliases(adapter, good, target):
    # AST probes only: no real FFI call or insecure alternate loader.
    direct = good + f"    {target}()\n"
    alias = good + f"    invoke = {target}\n    invoke()\n"
    for stage in (1, 5, 10):
        assert bool(guard.current_live_issues(adapter, direct, stage=stage)) == adapter.endswith("windows.py")
        assert guard.current_live_issues(adapter, alias, stage=stage)


@pytest.mark.parametrize("operation", ["read", "write"])
def test_linux_read_and_stage_effects_never_move_into_binding_or_memory(operation):
    source = f"def _io():\n    import os\n    os.{operation}(fd, data)\n"
    for stage in (1, 10):
        assert guard.current_live_issues("io/platform_linux.py", source, stage=stage) == []
        assert guard.current_live_issues("runtime/boundary.py", source, stage=stage)
        assert guard.current_live_issues("io/platform_windows.py", source, stage=stage)


def junit(nodes, subtests=0):
    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", tests=str(len(nodes) + subtests), failures="0", errors="0", skipped="0")
    for node in nodes:
        file, name = node.split("::", 1)
        ET.SubElement(suite, "testcase", classname=file[:-3].replace("/", "."), name=name)
    return ET.tostring(root)


def test_current_collection_is_complete_and_unique():
    nodes = ["tests/contract/test_a.py::test_one[value::part]", "tests/security/test_b.py::test_two"]
    files = {"tests/contract/test_a.py", "tests/security/test_b.py"}
    guard.current_collection(nodes, files)
    assert guard.current_junit(junit(nodes, 3), nodes, 3) == {"tests": 2, "subtest_events": 3, "identities_match": True}
    for altered, reason in [([], "current_empty_or_invalid_collection"), (nodes + nodes, "current_duplicate_collection"),
                            (nodes[:1], "current_test_file_omitted")]:
        with pytest.raises(ValueError, match="^" + reason + "$"):
            guard.current_collection(altered, files)
    with pytest.raises(ValueError, match="^current_subtest_count_mismatch$"):
        guard.current_junit(junit(nodes, 3), nodes, 2)


@pytest.mark.parametrize("case,reason", [
    ("substitution", "current_junit_identity_mismatch"), ("omission", "current_junit_identity_mismatch"),
    ("duplicate", "current_junit_identity_mismatch"), ("false_zero", "current_unsuccessful_test_evidence"),
    ("subtest_failure", "current_unsuccessful_test_evidence"), ("skip", "current_unsuccessful_test_evidence"),
    ("aggregate", "current_subtest_count_mismatch"), ("negative", "current_invalid_junit_count"),
])
def test_current_collection_rejects_same_count_substitution(case, reason):
    nodes = ["tests/contract/test_a.py::test_one", "tests/contract/test_a.py::test_two"]
    assert guard.current_junit(junit(nodes), nodes, 0)["tests"] == 2
    root = ET.fromstring(junit(nodes)); suite = root[0]
    if case == "substitution": suite[1].set("name", "test_invented")
    elif case == "omission": suite.remove(suite[1])
    elif case == "duplicate": suite[1].set("name", "test_one")
    elif case == "false_zero": ET.SubElement(suite[0], "failure")
    elif case == "subtest_failure": suite.set("failures", "1")
    elif case == "skip": ET.SubElement(suite[0], "skipped")
    elif case == "aggregate": suite.set("tests", "9")
    elif case == "negative": suite.set("tests", "-1")
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_junit(ET.tostring(root), nodes, 0)


@pytest.mark.parametrize("case,reason", [
    ("permissions", "current_workflow_permissions"), ("event", "current_workflow_triggers"),
    ("matrix", "current_workflow_matrix"), ("credentials", "current_workflow_checkout"),
    ("head", "current_workflow_checkout"), ("shallow", "current_workflow_checkout"),
    ("pin", "current_workflow_python"), ("plugins", "current_workflow_environment"),
    ("filter", "current_workflow_stage"), ("continue", "current_workflow_job_keys"),
    ("extra_job", "current_workflow_jobs"), ("extra_step", "current_workflow_steps"),
])
def test_current_workflow_policy_and_mutations(case, reason):
    workflow = json.loads((ROOT / ".github/workflows/phase1-ci.yml").read_bytes())
    guard.current_workflow(workflow)
    changed = copy.deepcopy(workflow); job = changed["jobs"]["scaffold"]; steps = job["steps"]
    if case == "permissions": changed["permissions"]["contents"] = "write"
    elif case == "event": changed["on"]["pull_request_target"] = changed["on"].pop("pull_request")
    elif case == "matrix": job["strategy"]["matrix"]["python"] = ["3.11"]
    elif case == "credentials": steps[0]["with"]["persist-credentials"] = True
    elif case == "head": steps[0]["with"]["ref"] = "main"
    elif case == "shallow": steps[0]["with"]["fetch-depth"] = 1
    elif case == "pin": steps[1]["uses"] = "actions/setup-python@main"
    elif case == "plugins": job["env"]["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "0"
    elif case == "filter": steps[4]["run"] += " -k test_happy_path"
    elif case == "continue": job["continue-on-error"] = True
    elif case == "extra_job": changed["jobs"]["extra"] = {}
    elif case == "extra_step": steps.append({"run": "true"})
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_workflow(changed)
    guard.current_workflow(workflow)


@pytest.mark.parametrize("case,reason", [
    ("budget", "current_workflow_budget"), ("float_budget", "current_workflow_budget"),
    ("evidence_success_only", "current_workflow_evidence"), ("upload_success_only", "current_workflow_upload"),
    ("empty_artifacts", "current_workflow_upload"), ("artifact_scope", "current_workflow_upload"),
])
def test_current_ci_budgets_and_failure_evidence(case, reason):
    assert guard.P6_SUITE_TIMEOUT == 2400
    workflow = json.loads((ROOT / ".github/workflows/phase1-ci.yml").read_bytes())
    guard.current_workflow(workflow)
    job = workflow["jobs"]["scaffold"]
    if case == "budget": job["timeout-minutes"] = 500
    elif case == "float_budget": job["timeout-minutes"] = 50.0
    elif case == "evidence_success_only": del job["steps"][5]["if"]
    elif case == "upload_success_only": del job["steps"][6]["if"]
    elif case == "empty_artifacts": job["steps"][6]["with"]["if-no-files-found"] = "warn"
    elif case == "artifact_scope": job["steps"][6]["with"]["path"] = "**/*"
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_workflow(workflow)


def test_current_history_rejects_restored_forbidden_changes(repo):
    verified(repo)
    original = (repo / PRODUCT).read_bytes()
    edit(repo, "README.md"); allowed = commit(repo)
    assert [r["commit"] for r in guard.current_history(repo, ANCHOR, allowed)] == [ENTRY, allowed]
    edit(repo, PRODUCT); forbidden = commit(repo)
    (repo / PRODUCT).write_bytes(original); restored = commit(repo)
    assert git(repo, "diff", "--name-only", allowed, restored) == b""
    assert forbidden in git(repo, "rev-list", ANCHOR + ".." + restored).decode()
    with pytest.raises(ValueError, match="^current_premature_activation$"):
        guard.current_history(repo, ANCHOR, restored)


def test_current_history_rejects_restored_workflow_security_changes(repo):
    verified(repo)
    path = '.github/workflows/phase1-ci.yml'
    original = (repo / path).read_bytes()
    workflow = json.loads(original)
    steps = workflow['jobs']['scaffold']['steps']
    python_step = next(step for step in steps if step.get('uses', '').startswith('actions/setup-python@'))
    assert python_step['uses'] != 'actions/setup-python@main'
    python_step['uses'] = 'actions/setup-python@main'
    (repo / path).write_text(json.dumps(workflow) + '\n', encoding='utf-8')
    changed = commit(repo)
    (repo / path).write_bytes(original)
    restored = commit(repo)
    assert git(repo, 'diff', '--name-only', ENTRY, restored) == b''
    assert changed in git(repo, 'rev-list', ANCHOR + '..' + restored).decode()
    with pytest.raises(ValueError, match='^current_frozen_file_changed$'):
        guard.current_history(repo, ANCHOR, restored)


@pytest.mark.parametrize('case', ['body', 'decorator', 'rebind'])
def test_current_history_rejects_restored_audit_file_changes_after_w08(repo, case):
    before = advance(repo, 8)[8]
    assert guard.current_history(repo, ANCHOR, before)[-1]['activation_stage'] == 8
    path = 'src/source_integrity_toolkit/api.py'
    original = (repo / path).read_bytes()
    if case == 'body':
        marker = b'        result = _file_transaction(input_path, output_directory, options)\n'
        assert original.count(marker) == 1
        changed_source = original.replace(marker, marker + b'        repr(input_path)\n')
    elif case == 'decorator':
        assert original.count(b'def audit_file(') == 1
        changed_source = original.replace(b'def audit_file(', b'@staticmethod\ndef audit_file(')
    else:
        changed_source = original + b'\naudit_file = audit_bundle\n'
    assert changed_source != original
    (repo / path).write_bytes(changed_source)
    changed = commit(repo, unit=8)
    (repo / path).write_bytes(original)
    restored = commit(repo, unit=8)
    assert git(repo, 'diff', '--name-only', before, restored) == b''
    assert changed in git(repo, 'rev-list', ANCHOR + '..' + restored).decode()
    with pytest.raises(ValueError, match='^current_frozen_file_changed$'):
        guard.current_history(repo, ANCHOR, restored)


def test_current_history_rejects_restored_later_product_effects(repo):
    before = advance(repo, 3)[3]
    assert guard.current_history(repo, ANCHOR, before)[-1]['activation_stage'] == 3
    path = 'src/source_integrity_toolkit/runtime/boundary.py'
    original = (repo / path).read_bytes()
    edit(repo, path, b'\nimport socket\n')
    changed = commit(repo, unit=3)
    (repo / path).write_bytes(original)
    restored = commit(repo, unit=3)
    assert git(repo, 'diff', '--name-only', before, restored) == b''
    assert changed in git(repo, 'rev-list', ANCHOR + '..' + restored).decode()
    with pytest.raises(ValueError, match='^current_product_boundary_failed$'):
        guard.current_history(repo, ANCHOR, restored)


@pytest.mark.parametrize('stage', [1, 5, 8, 9])
def test_current_risk_early_records_only_changes_require_full_verification(repo, stage):
    base = advance(repo, stage)[stage]
    assert guard.current_history(repo, ANCHOR, base)[-1]['activation_stage'] == stage
    path = 'phase6/implementation_evidence.json'
    edit(repo, path, b'\n')
    head = commit(repo, unit=stage)
    route = guard.current_risk(repo, base, head)
    assert route['changed_paths'] == route['net_changed_paths'] == [path]
    assert route['profile'] == 'full' and route['reason'] == 'early_stage_requires_full'
    assert [row['commit'] for row in route['commit_changes']] == [head]


@pytest.mark.parametrize('path', ['PHASE_6_COMPLETION.md', 'phase6/implementation_evidence.json'])
def test_current_risk_allows_only_explicit_non_executable_documentation(repo, path):
    checkpoints = advance(repo, 10)
    base = checkpoints[10]
    edit(repo, path, b'\n')
    head = commit(repo, unit=10)
    route = guard.current_risk(repo, base, head)
    assert route['profile'] == 'documentation'
    assert route['reason'] == 'documentation_paths_only'
    assert route['base'] == base and route['head'] == head
    assert route['changed_paths'] == route['net_changed_paths'] == [path]
    assert route['commit_changes'] == [{
        'commit': head, 'tree': git(repo, 'rev-parse', head + '^{tree}').decode().strip(),
        'parents': [{'parent': base, 'changed_paths': [path]}],
    }]
    cumulative = guard.current_risk(repo, ANCHOR, head)
    assert cumulative['profile'] == 'full'
    assert {row['commit'] for row in cumulative['commit_changes']} == set(checkpoints.values()) | {head}
    assert set(route['changed_paths']) < set(cumulative['changed_paths'])


@pytest.mark.parametrize("case", ["packaged_readme", "executable", "mixed", "candidate_override"])
def test_current_risk_escalates_package_code_and_mixed_changes(repo, case, monkeypatch):
    path = "README.md" if case == "packaged_readme" else "tests/contract/test_verification_boundary.py"
    expected = {path}
    edit(repo, path)
    if case in {"mixed", "candidate_override"}:
        expected.add("phase6/implementation_evidence.json")
        if case == "candidate_override":
            (repo / "phase6").mkdir(exist_ok=True)
            (repo / "phase6/implementation_evidence.json").write_text(
                '{"profile":"documentation","authorized":true,"changed_paths":[]}', encoding="utf-8")
            monkeypatch.setenv("SIT_VERIFICATION_PROFILE", "documentation")
            monkeypatch.setenv("SIT_PHASE_UNIT", "P3-W15")
        else:
            edit(repo, "phase6/implementation_evidence.json", b"\n")
    head = commit(repo)
    route = guard.current_risk(repo, ENTRY, head)
    assert route["profile"] == "full" and route["reason"] == "non_documentation_paths"
    assert set(route["changed_paths"]) == set(route["net_changed_paths"]) == expected
    assert [row["commit"] for row in route["commit_changes"]] == [head]


def test_current_risk_cannot_hide_executable_change_by_restoring_final_tree(repo):
    path = 'tests/contract/test_verification_boundary.py'
    original = (repo / path).read_bytes()
    edit(repo, path)
    changed = commit(repo)
    (repo / path).write_bytes(original)
    restored = commit(repo)
    edit(repo, 'phase6/implementation_evidence.json', b'{}\n')
    head = commit(repo)
    route = guard.current_risk(repo, ENTRY, head)
    assert route['net_changed_paths'] == ['phase6/implementation_evidence.json']
    assert route['changed_paths'] == ['phase6/implementation_evidence.json', path]
    assert route['profile'] == 'full' and route['reason'] == 'non_documentation_paths'
    assert [row['commit'] for row in route['commit_changes']] == [changed, restored, head]


def test_current_risk_includes_restored_executable_changes_on_merge_sides(repo):
    path = 'tests/contract/test_verification_boundary.py'
    record = 'phase6/implementation_evidence.json'
    original = (repo / path).read_bytes()
    git(repo, 'checkout', '--quiet', '-b', 'risk-main')
    edit(repo, record, b'{}\n')
    main = commit(repo)
    git(repo, 'checkout', '--quiet', '-b', 'risk-side', ENTRY)
    edit(repo, path)
    side = commit(repo)
    (repo / path).write_bytes(original)
    restored = commit(repo)
    git(repo, 'checkout', '--quiet', 'risk-main')
    git(repo, 'merge', '--quiet', '--no-ff', 'risk-side', '-m', 'Synthetic risk merge\n\nSIT-Phase-Unit: P6-W01')
    head = git(repo, 'rev-parse', 'HEAD').decode().strip()
    route = guard.current_risk(repo, ENTRY, head)
    assert route['profile'] == 'full' and route['reason'] == 'non_documentation_paths'
    assert route['net_changed_paths'] == [record]
    assert route['changed_paths'] == [record, path]
    assert {row['commit'] for row in route['commit_changes']} == {main, side, restored, head}
    assert route['commit_changes'][-1]['parents'] == [
        {'parent': main, 'changed_paths': []},
        {'parent': restored, 'changed_paths': [record]},
    ]


@pytest.mark.parametrize('case', ['same_endpoint', 'restored_docs'])
def test_current_risk_empty_changes_do_not_claim_documentation_success(repo, case):
    base = advance(repo, 10)[10]
    head = base
    if case == 'restored_docs':
        path = 'phase6/implementation_evidence.json'
        original = (repo / path).read_bytes()
        edit(repo, path, b'\n')
        commit(repo, unit=10)
        (repo / path).write_bytes(original)
        head = commit(repo, unit=10)
    route = guard.current_risk(repo, base, head)
    assert route['profile'] == 'full' and route['reason'] == 'empty_change_set'
    assert route['net_changed_paths'] == []


def test_current_risk_does_not_authorize_unknown_markdown_paths(repo):
    edit(repo, "verification/unreviewed.md")
    head = commit(repo)
    with pytest.raises(ValueError, match="^current_unlisted_path$"):
        guard.current_risk(repo, ENTRY, head)


@pytest.mark.parametrize("case", ["valid_side", "forbidden_side", "pre_anchor_side", "wrong_base"])
def test_current_history_validates_anchor_parents_and_side_branches(repo, case):
    verified(repo)
    git(repo, "checkout", "--quiet", "-b", "mainline")
    edit(repo, "README.md"); main = commit(repo)
    if case == "wrong_base":
        with pytest.raises(ValueError, match="^current_git_unavailable_or_incomplete$"):
            guard.current_history(repo, PARENTS[0], main)
        return
    git(repo, "checkout", "--quiet", "-b", "side", PARENTS[0] if case == "pre_anchor_side" else ENTRY)
    if case == "pre_anchor_side":
        # Isolate the unanchored parent. Adding the new evidence file on
        # both sides would stop Git before the verifier saw the merge.
        git(repo, "commit", "--quiet", "--allow-empty", "-m",
            "Synthetic pre-anchor side\n\nSIT-Phase-Unit: P6-W01")
        side = git(repo, "rev-parse", "HEAD").decode().strip()
    else:
        edit(repo, PRODUCT if case == "forbidden_side" else "phase6/implementation_evidence.json")
        side = commit(repo)
    if case == "forbidden_side":
        git(repo, "checkout", ENTRY, "--", PRODUCT); commit(repo)
    git(repo, "checkout", "--quiet", "mainline")
    git(repo, "merge", "--quiet", "--no-ff", "side", "-m", "Synthetic side merge\n\nSIT-Phase-Unit: P6-W01")
    head = git(repo, "rev-parse", "HEAD").decode().strip()
    if case == "valid_side":
        rows = guard.current_history(repo, ANCHOR, head)
        assert {r["commit"] for r in rows} == {ENTRY, main, side, head}
        assert rows[-1]["parents"] == [main, side]
    else:
        with pytest.raises(ValueError, match="^" + ("current_premature_activation" if case == "forbidden_side"
                                                   else "current_unanchored_parent") + "$"):
            guard.current_history(repo, ANCHOR, head)


def batch_record(root, oid):
    body = git(root, "cat-file", "commit", oid)
    return oid.encode() + b" commit " + str(len(body)).encode() + b"\n" + body + b"\n"


@pytest.mark.parametrize('target', ['root', 'nested'])
def test_current_tree_objects_reject_hash_inconsistent_bodies(repo, monkeypatch, target):
    baseline, blobs = guard.current_authority(repo)
    assert len(baseline) == 256
    assert guard._current_snapshot(repo, ANCHOR) == baseline
    assert {path.removeprefix('src/source_integrity_toolkit/'): hashlib.sha256(blobs[oid]).hexdigest()
            for path, (_, oid) in baseline.items() if path.startswith('src/')} == SOURCE_SHA256
    oid = TREE if target == 'root' else git(repo, 'rev-parse', ANCHOR + ':src').decode().strip()
    body = git(repo, 'cat-file', 'tree', oid)
    assert body
    changed_body = body[:-1] + bytes([body[-1] ^ 1])
    prefix = oid.encode() + b' tree ' + str(len(body)).encode() + b'\n'
    original_record = prefix + body + b'\n'
    changed_record = prefix + changed_body + b'\n'
    assert len(changed_record) == len(original_record) and changed_record != original_record
    original_git = guard._current_git
    changed_responses = []

    def corrupted_tree(root, *args, input_bytes=None):
        raw = original_git(root, *args, input_bytes=input_bytes)
        if args == ('cat-file', '--batch') and oid.encode() in input_bytes.splitlines():
            assert raw.count(original_record) == 1
            changed_responses.append(oid)
            return raw.replace(original_record, changed_record, 1)
        return raw

    monkeypatch.setattr(guard, '_current_git', corrupted_tree)
    with pytest.raises(ValueError, match='^current_git_object_hash_mismatch$'):
        guard.current_authority(repo)
    assert changed_responses == [oid]


@pytest.mark.parametrize("case,reason", [
    ("missing", "current_incomplete_object_batch"), ("duplicate", "current_malformed_object_record"),
    ("reordered", "current_malformed_object_record"), ("extra", "current_extra_object_records"),
    ("truncated", "current_truncated_object"), ("wrong_type", "current_malformed_object_record"),
    ("wrong_id", "current_malformed_object_record"), ("size", "current_malformed_object_record"),
    ("wrong_parent", "current_git_object_hash_mismatch"), ("wrong_tree", "current_git_object_hash_mismatch"),
    ("leading_blank", "current_malformed_object_record"), ("trailing_blank", "current_extra_object_records"),
])
def test_current_git_metadata_rejects_malformed_responses(repo, monkeypatch, case, reason):
    expected = {ANCHOR: {"tree": TREE, "parents": PARENTS},
                ENTRY: {"tree": ENTRY_TREE, "parents": [ANCHOR]}}
    for oid, metadata in expected.items():
        metadata['message'] = git(repo, 'cat-file', 'commit', oid).partition(b'\n\n')[2].decode('utf-8')
    assert guard.current_commit_metadata(repo, [ANCHOR, ENTRY]) == expected
    first, second = batch_record(repo, ANCHOR), batch_record(repo, ENTRY)
    raw = first + second
    if case == "missing": raw = first
    elif case == "duplicate": raw = first + first
    elif case == "reordered": raw = second + first
    elif case == "extra": raw += first
    elif case == "truncated": raw = raw[:-1]
    elif case == "wrong_type": raw = raw.replace(b" commit ", b" blob ", 1)
    elif case == "wrong_id": raw = b"0" * 40 + raw[40:]
    elif case == "size": raw = raw.replace(b" commit ", b" commit -", 1)
    elif case == "wrong_parent": raw = raw.replace(PARENTS[0].encode(), b"0" * 40, 1)
    elif case == "wrong_tree": raw = raw.replace(TREE.encode(), b"0" * 40, 1)
    elif case == "leading_blank": raw = b"\n" + raw
    elif case == "trailing_blank": raw += b"\n"
    monkeypatch.setattr(guard, "_current_git", lambda *args, **kwargs: raw)
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_commit_metadata(repo, [ANCHOR, ENTRY])


@pytest.mark.parametrize("case,reason", [
    ("invalid_tree", "current_invalid_commit_tree"),
    ("invalid_parent", "current_invalid_commit_parent"),
    ("duplicate_parent", "current_invalid_commit_parent"),
    ("duplicate_tree", "current_malformed_commit_headers"),
    ("late_parent", "current_malformed_commit_headers"),
    ("missing_separator", "current_malformed_commit"),
])
def test_current_git_metadata_rejects_hash_valid_malformed_commit_headers(repo, monkeypatch, case, reason):
    body = git(repo, "cat-file", "commit", ANCHOR)
    header, separator, message = body.partition(b"\n\n")
    assert guard.current_commit_metadata(repo, [ANCHOR]) == {
        ANCHOR: {"tree": TREE, "parents": PARENTS, "message": message.decode('utf-8')}}
    assert separator and header.startswith(b"tree " + TREE.encode() + b"\n")
    lines = header.split(b"\n")
    assert lines[1:3] == [b"parent " + parent.encode() for parent in PARENTS]
    if case == "invalid_tree": lines[0] = b"tree invalid-object-id"
    elif case == "invalid_parent": lines[1] = b"parent invalid-object-id"
    elif case == "duplicate_parent": lines.insert(2, lines[1])
    elif case == "duplicate_tree": lines.insert(3, lines[0])
    elif case == "late_parent": lines.append(lines.pop(1))
    changed = b"\n".join(lines)
    if case != "missing_separator": changed += b"\n\n" + message
    # The response is internally hash-valid, so rejection must come from the
    # commit grammar rather than merely detecting tampered object bytes.
    oid = hashlib.sha1(b"commit " + str(len(changed)).encode() + b"\0" + changed).hexdigest()
    raw = oid.encode() + b" commit " + str(len(changed)).encode() + b"\n" + changed + b"\n"
    monkeypatch.setattr(guard, "_current_git", lambda *args, **kwargs: raw)
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_commit_metadata(repo, [oid])


@pytest.mark.parametrize("commit_ids,reason", [
    ([ANCHOR[:12]], "current_invalid_object_request"), ([123], "current_invalid_object_request"),
    ([ANCHOR.upper()], "current_invalid_object_request"), (ANCHOR, "current_invalid_object_request"),
    ([ANCHOR, ANCHOR], "current_duplicate_object_request"),
    ({ANCHOR}, "current_invalid_object_request"),
])
def test_current_git_metadata_invalid_requests_do_not_launch_git(monkeypatch, commit_ids, reason):
    def unexpected(*args, **kwargs):
        raise AssertionError("invalid request must not launch Git")
    monkeypatch.setattr(guard, "_current_git", unexpected)
    assert guard.current_commit_metadata(ROOT, []) == {}
    assert guard.current_commit_metadata(ROOT, ()) == {}
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_commit_metadata(ROOT, commit_ids)


def test_current_git_metadata_rereads_root_and_state(repo, tmp_path, monkeypatch):
    verified(repo)
    other = tmp_path / "other"
    git(tmp_path, "clone", "--quiet", "--no-hardlinks", str(repo), str(other))
    verified(other)
    git(other, "replace", ENTRY, ANCHOR)
    with pytest.raises(ValueError, match="^current_replaced_history$"):
        guard.current_history(other, ANCHOR, ENTRY)
    # No cached result and no ambient GIT_DIR redirect may validate another root.
    monkeypatch.setenv("GIT_DIR", str(other / ".git"))
    verified(repo)
    git(other, "replace", "-d", ENTRY)
    verified(other)
    (other / ".git/shallow").write_text(ENTRY + "\n", encoding="ascii")
    with pytest.raises(ValueError, match="^current_shallow_history$"):
        guard.current_history(other, ANCHOR, ENTRY)


@pytest.mark.parametrize("case,reason", [
    ("shallow", "current_shallow_history"), ("replace", "current_replaced_history"),
    ("graft", "current_grafted_history"), ("missing_commit", "current_git_unavailable_or_incomplete"),
    ("missing_tree", "current_malformed_object_record"),
    ("missing_parent", "current_git_unavailable_or_incomplete"), ("missing_blob", "current_malformed_object_record"),
])
def test_current_history_handles_missing_and_overridden_objects(repo, case, reason):
    verified(repo)
    edit(repo, "README.md"); head = commit(repo)
    parent = head
    if case == "missing_parent":
        edit(repo, "README.md"); head = commit(repo)
    assert guard.current_history(repo, ANCHOR, head)[-1]["commit"] == head
    if case == "shallow": (repo / ".git/shallow").write_text(head + "\n", encoding="ascii")
    elif case == "replace": git(repo, "replace", head, ANCHOR)
    elif case == "graft": (repo / ".git/info/grafts").write_text(head + "\n", encoding="ascii")
    else:
        oid = {"missing_commit": head, "missing_parent": parent}.get(case)
        if oid is None:
            oid = git(repo, "rev-parse", head + (":README.md" if case == "missing_blob" else "^{tree}")).decode().strip()
        path = repo / ".git/objects" / oid[:2] / oid[2:]
        path.chmod(path.stat().st_mode | 0o200); path.unlink()
    with pytest.raises(ValueError, match="^" + reason + "$"):
        guard.current_history(repo, ANCHOR, head)


def test_current_history_rejects_wrong_parent(repo, monkeypatch):
    verified(repo)
    monkeypatch.setattr(guard, "P6_ACCEPTED_PARENTS", tuple(reversed(PARENTS)))
    with pytest.raises(ValueError, match="^current_accepted_anchor_mismatch$"):
        guard.current_history(repo, ANCHOR, ENTRY)


@pytest.mark.parametrize('footer', [
    'SIT-Phase-Unit: P5-W01', 'SIT-Phase-Unit: P6-W11',
    '', 'SIT-Phase-Unit: P6-W01 ', 'SIT-Phase-Unit: P6-W01 injected',
    'SIT-Phase-Unit: P6-W00', 'SIT-Phase-Unit: P6-W13', 'SIT-Phase-Unit: P4-W10',
    'SIT-Phase-Unit: P4-W10\nSIT-Phase-Unit: P6-W01',
    'SIT-Phase-Unit: P6-W01\nother text',
    'SIT-Phase-Unit: P6-W01\nSIT-Phase-Unit: P6-W01',
    'SIT-Phase-Unit: P6-W01\nSIT-Verification-Unit: VC',
    'SIT-Phase-Unit: P6-W01\nSIT-Phase-Unit: P3-W15',
])
def test_actual_commit_footer_cannot_be_replaced_by_candidate_claims(repo, footer, monkeypatch):
    verified(repo)
    git(repo, 'commit', '--quiet', '--amend', '--cleanup=verbatim',
        '-m', 'Synthetic bad footer\n\n' + footer)
    head = git(repo, 'rev-parse', 'HEAD').decode().strip()
    assert git(repo, 'cat-file', 'commit', head).partition(b'\n\n')[2].decode('utf-8') == (
        'Synthetic bad footer\n\n' + footer + ('\n' if footer else ''))
    candidate = event(head)
    candidate['pull_request']['title'] = 'SIT-Phase-Unit: P6-W01'
    candidate['approved_unit'] = 'P6-W01'
    monkeypatch.setenv('SIT_PHASE_UNIT', 'P6-W01')
    with pytest.raises(ValueError, match='^current_invalid_commit_footer$'):
        guard.current_context('pull_request', json.dumps(candidate), head, root=repo)
    with pytest.raises(ValueError, match='^current_invalid_commit_footer$'):
        guard.current_context('push', json.dumps(push_event(repo, head)), head, root=repo)


@pytest.mark.parametrize('path,first_stage', sorted(ACTIVATION.items()))
def test_all_approved_product_activation_boundaries_are_independent(repo, path, first_stage):
    baseline, blobs = guard.current_authority(repo)
    actual = guard._current_snapshot(repo, ENTRY)
    blobs.update(guard._current_objects(repo, [actual[PLAN][1]], 'blob'))
    guard.current_scope(baseline, actual, blobs.__getitem__, stage=first_stage - 1)
    relative = 'src/source_integrity_toolkit/' + path
    original = blobs[actual[relative][1]]
    changed = original + b'\n# synthetic authorized declaration review\n'
    oid = guard.git_blob(changed)
    blobs[oid] = changed
    actual[relative] = ('100644', oid)
    with pytest.raises(ValueError, match='^current_premature_activation$'):
        guard.current_scope(baseline, actual, blobs.__getitem__, stage=first_stage - 1)
    guard.current_scope(baseline, actual, blobs.__getitem__, stage=first_stage)


@pytest.mark.parametrize('path', [
    '__init__.py', 'api.py', 'cli.py', 'contracts/execution.py',
    'io/output_directory.py', 'io/platform_linux.py', 'io/platform_windows.py',
    'io/publication.py', 'runtime/diagnostics.py', 'runtime/resources.py',
])
def test_previous_activation_now_stays_frozen_at_every_stage(repo, path):
    """Formerly editable P5 modules now have no authorized activation stage."""
    assert path in SOURCE_SHA256 and path not in ACTIVATION
    baseline, blobs = guard.current_authority(repo)
    actual = guard._current_snapshot(repo, ENTRY)
    blobs.update(guard._current_objects(repo, [actual[PLAN][1]], 'blob'))
    relative = 'src/source_integrity_toolkit/' + path
    mode, original = actual[relative]
    assert hashlib.sha256(blobs[original]).hexdigest() == SOURCE_SHA256[path]
    changed = blobs[original] + b'\n# synthetic attempt to reuse previous activation\n'
    oid = guard.git_blob(changed)
    blobs[oid] = changed
    mutated = actual | {relative: (mode, oid)}
    for stage in range(1, 11):
        guard.current_scope(baseline, actual, blobs.__getitem__, stage=stage)
        with pytest.raises(ValueError, match='^current_frozen_file_changed$'):
            guard.current_scope(baseline, mutated, blobs.__getitem__, stage=stage)


@pytest.mark.parametrize('owner,key,marker,indent', [
    (4, "P01", "    elif family == 'SIT-M008':", 8),
    (3, "P05", "def _qualify_conflicts(prepared, record_ref, context, port):", 4),
    (7, "P06", "class AuditReport:", 4),
    (4, "P15", "def _graph_findings(rows, prepared, parent, ledger, port, request):", 4),
    (2, "T03", "def test_reasons_safe_text_and_native_failed_event():", 4),
])
def test_repair_cannot_borrow_a_shared_file_section_then_restore(repo, owner, key, marker, indent):
    before = advance(repo, 10)[10]
    assert guard.current_history(repo, ANCHOR, before)[-1]['activation_stage'] == 10
    target = repo / PATH_IDS[key]
    original = target.read_bytes()
    line = marker.encode() + b'\n'
    assert original.count(line) == 1
    target.write_bytes(original.replace(line, line + b' ' * indent + b'pass\n'))
    commit(repo, unit=owner)
    target.write_bytes(original)
    restored = commit(repo, unit=owner)
    assert git(repo, 'diff', '--name-only', before, restored) == b''
    with pytest.raises(ValueError, match='^current_mixed_semantics_changed$'):
        guard.current_history(repo, ANCHOR, restored)


@pytest.mark.parametrize('unit,path', [
    (1, 'src/source_integrity_toolkit/contracts/report.py'),
    (2, 'README.md'), (3, 'README.md'), (4, 'README.md'),
    (5, 'README.md'), (6, 'README.md'), (7, 'README.md'),
    (8, 'tools/check_scaffold_boundary.py'), (9, 'tools/check_scaffold_boundary.py'),
    (10, 'tools/check_scaffold_boundary.py'),
])
def test_each_unit_rejects_paths_owned_by_another_approved_unit(repo, unit, path):
    checkpoints = advance(repo, unit)
    before = checkpoints[unit]
    rows = guard.current_history(repo, ANCHOR, before)
    assert rows[-1]['activation_stage'] == unit
    assert path in SCOPES and path not in UNIT_PATHS[unit]
    edit(repo, path)
    head = commit(repo, unit=unit)
    reason = 'current_premature_activation' if unit == 1 else 'current_unit_path_not_allowed'
    with pytest.raises(ValueError, match='^' + reason + '$'):
        guard.current_history(repo, ANCHOR, head)


@pytest.mark.parametrize('unit,path', [(11, 'README.md'), (12, 'tools/check_scaffold_boundary.py')])
def test_retired_units_cannot_claim_paths_after_final_stage(repo, unit, path):
    before = advance(repo, 10)[10]
    assert guard.current_history(repo, ANCHOR, before)[-1]['activation_stage'] == 10
    assert path in SCOPES and unit not in UNIT_PATHS
    edit(repo, path)
    head = commit(repo, unit=unit)
    with pytest.raises(ValueError, match='^current_invalid_commit_footer$'):
        guard.current_history(repo, ANCHOR, head)


@pytest.mark.parametrize('reached,skipped', [(1, 3), (1, 10), (2, 4), (7, 9), (8, 10)])
def test_first_units_cannot_skip_their_predecessors(repo, reached, skipped):
    checkpoints = advance(repo, reached)
    assert guard.current_history(repo, ANCHOR, checkpoints[reached])[-1]['activation_stage'] == reached
    edit(repo, 'phase6/implementation_evidence.json', b'\n')
    head = commit(repo, unit=skipped)
    with pytest.raises(ValueError, match='^current_unit_out_of_order$'):
        guard.current_history(repo, ANCHOR, head)


def test_later_repair_keeps_monotonic_activation_and_exact_owner(repo):
    checkpoints = advance(repo, 10)
    before = guard.current_history(repo, ANCHOR, checkpoints[10])
    assert [row['activation_stage'] for row in before] == list(range(1, 11))
    edit(repo, 'src/source_integrity_toolkit/analysis/origins.py')
    repair = commit(repo, 'Synthetic W04 repair after W10', unit=4)
    rows = guard.current_history(repo, ANCHOR, repair)
    assert rows[-1]['owner_unit'] == 'P6-W04'
    assert rows[-1]['activation_stage'] == 10
    context = guard.current_context('pull_request', json.dumps(event(repair)), repair, root=repo)
    assert context['unit'] == 'P6-W04' and context['activation_stage'] == 10
    # W04 ownership cannot borrow an already-active context module.
    edit(repo, 'src/source_integrity_toolkit/analysis/context.py')
    bad = commit(repo, unit=4)
    with pytest.raises(ValueError, match='^current_unit_path_not_allowed$'):
        guard.current_history(repo, ANCHOR, bad)


def test_final_normal_merge_inherits_verified_candidate_without_w10_path_expansion(repo):
    checkpoints = advance(repo, 9)
    # An earlier-owner test change is inherited by the W10 merge.
    edit(repo, 'tests/integration/test_public_audit.py')
    repaired = commit(repo, 'Synthetic approved-scope W02 repair', unit=2)
    assert guard.current_history(repo, ANCHOR, repaired)[-1]['activation_stage'] == 9
    edit(repo, 'phase6/implementation_evidence.json', b'\n')
    candidate = commit(repo, unit=10)
    candidate_tree = git(repo, 'rev-parse', candidate + '^{tree}').decode().strip()
    assert guard.current_history(repo, ANCHOR, candidate)[-1]['activation_stage'] == 10
    git(repo, 'checkout', '--quiet', '--detach', ANCHOR)
    git(repo, 'merge', '--quiet', '--no-ff', candidate, '-m',
        'Synthetic accepted candidate merge\n\nSIT-Phase-Unit: P6-W10')
    merged = git(repo, 'rev-parse', 'HEAD').decode().strip()
    assert git(repo, 'rev-parse', merged + '^{tree}').decode().strip() == candidate_tree
    rows = guard.current_history(repo, ANCHOR, merged)
    assert rows[-1]['parents'] == [ANCHOR, candidate]
    assert rows[-1]['owner_unit'] == 'P6-W10' and rows[-1]['activation_stage'] == 10
    assert set(checkpoints.values()) | {repaired, candidate, merged} == {row['commit'] for row in rows}
    context = guard.current_context('push', json.dumps(push_event(repo, merged)), merged, root=repo)
    assert context == {'unit': 'P6-W10', 'activation_stage': 10,
                       'base': ANCHOR, 'head': merged, 'event': 'push'}
    # Even an ancestor from this same branch cannot be substituted for the
    # actual first parent. A different owner cannot label the final merge.
    with pytest.raises(ValueError, match='^current_invalid_main_merge$'):
        guard.current_context('push', json.dumps(push_event(repo, merged, ENTRY)), merged, root=repo)
    wrong = git(repo, 'commit-tree', candidate_tree, '-p', ANCHOR, '-p', candidate, '-m',
                'Synthetic wrong merge owner\n\nSIT-Phase-Unit: P6-W09').decode().strip()
    with pytest.raises(ValueError, match='^current_invalid_main_merge$'):
        guard.current_context('push', json.dumps(push_event(repo, wrong)), wrong, root=repo)
    # New merge bytes are not inherited authority, even at an active path.
    edit(repo, 'src/source_integrity_toolkit/analysis/origins.py')
    git(repo, 'add', '-A')
    git(repo, 'commit', '--quiet', '--amend', '--no-edit')
    changed_merge = git(repo, 'rev-parse', 'HEAD').decode().strip()
    with pytest.raises(ValueError, match='^current_unit_path_not_allowed$'):
        guard.current_history(repo, ANCHOR, changed_merge)
    with pytest.raises(ValueError, match='^current_merge_candidate_tree_mismatch$'):
        guard.current_context('push', json.dumps(push_event(repo, changed_merge)), changed_merge, root=repo)
    # A third parent cannot be passed off as the normal main-branch merge,
    # even when its result exactly inherits the verified candidate tree.
    octopus = git(repo, 'commit-tree', candidate_tree, '-p', ANCHOR, '-p', candidate, '-p', repaired,
                  '-m', 'Synthetic octopus merge\n\nSIT-Phase-Unit: P6-W10').decode().strip()
    assert git(repo, 'rev-parse', octopus + '^{tree}').decode().strip() == candidate_tree
    with pytest.raises(ValueError, match='^current_invalid_main_merge$'):
        guard.current_context('push', json.dumps(push_event(repo, octopus)), octopus, root=repo)


def test_two_ordered_branches_cannot_combine_to_authorize_skipped_unit(repo):
    verified(repo)
    git(repo, 'checkout', '--quiet', '-b', 'order-main')
    main = advance(repo, 2)[2]
    assert guard.current_history(repo, ANCHOR, main)[-1]['activation_stage'] == 2
    git(repo, 'checkout', '--quiet', '-b', 'order-side', ENTRY)
    edit(repo, 'src/source_integrity_toolkit/contracts/bundle.py', b'# synthetic scope test\n')
    side = commit(repo, unit=3)
    with pytest.raises(ValueError, match='^current_unit_out_of_order$'):
        guard.current_history(repo, ANCHOR, side)
    git(repo, 'checkout', '--quiet', 'order-main')
    git(repo, 'merge', '--quiet', '--no-ff', 'order-side', '-m',
        'Synthetic falsely ordered merge\n\nSIT-Phase-Unit: P6-W03')
    merged = git(repo, 'rev-parse', 'HEAD').decode().strip()
    with pytest.raises(ValueError, match='^current_unit_out_of_order$'):
        guard.current_history(repo, ANCHOR, merged)


def test_current_source_checks_parse_fresh_after_mutation_and_restoration(current_stage, monkeypatch):
    sources = module_sources()
    # Use a live module at or beyond its first editable stage. Earlier
    # activation would also (correctly) enforce its accepted byte pin.
    current_stage = max(3, current_stage)
    path = 'validation/structure.py'
    marker = 'fresh_source_observation_for_guard'
    good = sources[path] + ('\n# ' + marker + '\n').encode()
    bad = good + b'\ndef prohibited_probe():\n    return open("private")\n'
    observed = []
    original_parse = guard.ast.parse

    def parse(source, *args, **kwargs):
        if isinstance(source, str) and marker in source:
            observed.append('bad' if 'prohibited_probe' in source else 'good')
        return original_parse(source, *args, **kwargs)

    monkeypatch.setattr(guard.ast, 'parse', parse)
    for raw, expected, observation in (
        (good, [], 'good'),
        (bad, [(path, 'forbidden_effect')], 'bad'),
        (good, [], 'good'),
    ):
        sources[path] = raw
        first = len(observed)
        assert guard.current_module_issues(sources, stage=current_stage) == expected
        assert observed[first:] and set(observed[first:]) == {observation}
        first = len(observed)
        assert guard.current_live_issues(path, raw.decode(), stage=current_stage) == [
            code for unused, code in expected]
        assert observed[first:] and set(observed[first:]) == {observation}

    # A previous acyclic result must not authorize the next source mapping.
    graph = {'reporting/escaping.py': '', 'reporting/json_report.py': 'from . import escaping\n'}
    assert guard.phase3_import_cycle_issues(graph) == []
    graph['reporting/escaping.py'] = 'from . import json_report\n'
    assert guard.phase3_import_cycle_issues(graph) == ['import_cycle']
    graph['reporting/escaping.py'] = ''
    assert guard.phase3_import_cycle_issues(graph) == []


def test_current_module_analysis_keeps_all_dependency_effect_and_syntax_diagnostics(current_stage):
    sources = module_sources()
    assert guard.current_module_issues(sources, stage=current_stage) == []
    current_stage = max(3, current_stage)
    changed = dict(sources)
    changed['validation/structure.py'] = b'import socket\n\ndef prohibited_probe():\n    return open("private")\n'
    changed['io/__init__.py'] = b'import socket\n'
    unchanged_scaffold_failures = {
        ('io/__init__.py', 'accepted_blob_changed'),
        ('io/__init__.py', 'non_scaffold_body'),
        ('io/__init__.py', 'unapproved_import'),
    }
    assert set(guard.current_module_issues(changed, stage=current_stage)) == unchanged_scaffold_failures | {
        ('validation/structure.py', 'forbidden_effect'),
        ('validation/structure.py', 'unapproved_import'),
    }
    changed['validation/structure.py'] = b'def (\n'
    assert set(guard.current_module_issues(changed, stage=current_stage)) == unchanged_scaffold_failures | {
        ('validation/structure.py', 'invalid_python'),
        ('src/source_integrity_toolkit', 'invalid_python'),
    }
    assert guard.current_module_issues(sources, stage=current_stage) == []


def test_c3_requires_the_complete_pinned_transition_and_keeps_the_old_anchor():
    assert set(C3_SHA256) == {
        'runtime/resources.py', 'runtime/boundary.py', 'api.py', 'cli.py',
        'analysis/human_review.py', 'reporting/assemble.py'}
    assert {p: v[1] for p, v in guard._C3_PROFILE.items()} == C3_SHA256
    src = module_sources()
    before, after, blobs = {}, {}, {}
    for name, (old, new) in guard._C3_PROFILE.items():
        path = 'src/source_integrity_toolkit/' + name
        if name != 'runtime/boundary.py':
            assert old == SOURCE_SHA256[name]
        assert old != new
        if name not in ACTIVATION:
            assert hashlib.sha256(src[name]).hexdigest() == new
        elif hashlib.sha256(src[name]).hexdigest() != new:
            # Recheck the original complete transition after later authorized edits.
            commits = guard.current_history(ROOT, ANCHOR, git(ROOT, 'rev-parse', 'HEAD').decode().strip())
            revision = next(row['commit'] for row in commits if all(
                'src/source_integrity_toolkit/' + p in row['parent_changes'][0]['changed_paths'] for p in C3_SHA256))
            src[name] = git(ROOT, 'show', revision + ':' + path)
            assert hashlib.sha256(src[name]).hexdigest() == new
        after[path] = ('100644', guard.git_blob(src[name]))
        blobs[after[path][1]] = src[name]
        assert not guard._c3_member(name, after[path], blobs.__getitem__, 4)
        assert guard._c3_member(name, after[path], blobs.__getitem__, 5)
        before[path] = ('100644', guard.git_blob(b'wrong predecessor'))
        blobs[before[path][1]] = b'wrong predecessor'
    for owner, previous in ((4, 5), (5, 4), (6, 5), (5, 6)):
        with pytest.raises(ValueError, match='current_c3_transition_incomplete'):
            guard._c3_transition(before, after, blobs.__getitem__, owner, previous)
    with pytest.raises(ValueError, match='current_c3_bytes_changed'):
        guard._c3_transition(before, after, blobs.__getitem__, 5, 5)
    for name in guard._C3_PROFILE:
        path = 'src/source_integrity_toolkit/' + name
        partial = after | {path: before[path]}
        with pytest.raises(ValueError, match='current_c3_transition_incomplete'):
            guard._c3_transition(before, partial, blobs.__getitem__, 5, 5)
        changed = src[name] + b'# changed\n'
        oid = guard.git_blob(changed)
        blobs[oid] = changed
        assert not guard._c3_member(name, ('100644', oid), blobs.__getitem__, 5)


# Independently specified owner-approved W08 extension. No generated acceptance
# from coverage.json, a workflow matrix, or other self-reported results.
_H7_PATH = ".github/workflows/phase6-h7-batches.yml"
_H7_COMMIT = "28312c812eeff7dfa2620272e5977795f3d4a132"
_H7_SHA = "d0117d0c3cc2911fdbdc59c62f2b5ea0f82f63e812f312db7ccf3a1fc2b556ef"


def _h7_driver():
    import importlib.util

    spec = importlib.util.spec_from_file_location("batch_driver", ROOT / "tests/scaffold/test_ci_contract.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_h7_workflow_scope_and_runner_controls():
    raw = (ROOT / _H7_PATH).read_bytes()
    guard.h7_workflow(raw)
    assert hashlib.sha256(raw).hexdigest() == _H7_SHA
    assert guard.H7_PARENT == _H7_COMMIT and guard.H7_WORKFLOW == _H7_PATH
    doc = json.loads(raw, object_pairs_hook=guard.unique)
    assert doc["permissions"] == {"contents": "read"}
    assert doc["on"] == {"pull_request": {"branches": ["main"], "types": ["labeled"]}}
    assert list(doc["jobs"]) == ["pilot", "batches", "review", "reconcile"]
    expected = set()
    driver = _h7_driver()
    for os_name in ("ubuntu-24.04", "windows-2025"):
        for minor in ("3.11", "3.13"):
            for slot in driver.h7_slots("linux" if os_name == "ubuntu-24.04" else "win32"):
                if slot != "H7-01.memory":
                    expected.add((os_name, minor, slot))
    jobs = doc["jobs"]
    rows = jobs["batches"]["strategy"]["matrix"]["include"]
    assert len(rows) == len(expected) == 54
    assert {(r["os"], r["python"], r["slot"]) for r in rows} == expected
    assert len(jobs["review"]["strategy"]["matrix"]["include"]) == 10
    for job in jobs.values():
        assert job["timeout-minutes"] == 50 and job["strategy"]["max-parallel"] == 4
        assert job["runs-on"] == "${{ matrix.os }}" and "github.event.repository.private == false" in job["if"]
        assert job["steps"][0]["with"]["persist-credentials"] is False
        assert job["steps"][0]["with"]["fetch-depth"] == 0
        assert job["steps"][-1]["if"] == "${{ always() }}"
        assert job["steps"][-1]["with"]["retention-days"] == 14
        assert all(len(s["uses"].split("@")[1]) == 40 for s in job["steps"] if "uses" in s)
    for old, new in ((b'"read"', b'"write"'), (b'"labeled"', b'"opened"'),
                     (b'ubuntu-24.04', b'self-hosted'), (b'50,', b'55,'),
                     (b'phase6-h7-verify', b'bug'), (b'"max-parallel": 4', b'"max-parallel": 8'),
                     (b'actions/download-artifact@', b'other/download-artifact@')):
        changed = raw.replace(old, new, 1)
        assert changed != raw
        with pytest.raises(ValueError, match="h7_workflow_changed"):
            guard.h7_workflow(changed)


def test_h7_only_one_pinned_edge_and_no_intermediate_drift(repo):
    git(repo, "checkout", "--quiet", "--detach", _H7_COMMIT)
    for name in (_H7_PATH, PATH_IDS["V01"], PATH_IDS["V02"]):
        (repo / name).write_bytes((ROOT / name).read_bytes())
    enabled = commit(repo, "Enable single exact workflow", unit=8)
    assert guard.current_history(repo, ANCHOR, enabled)[-1]["activation_stage"] == 8
    saved = (repo / _H7_PATH).read_bytes()
    (repo / _H7_PATH).write_bytes(saved.replace(b'"contents": "read"', b'"contents": "write"'))
    commit(repo, "Alter permissions", unit=8)
    (repo / _H7_PATH).write_bytes(saved)
    restored = commit(repo, "Restore", unit=8)
    with pytest.raises(ValueError, match="h7_workflow_changed"):
        guard.current_history(repo, ANCHOR, restored)
    git(repo, "checkout", "--quiet", "--detach", enabled)
    (repo / _H7_PATH).unlink()
    withdrawn = commit(repo, "Withdraw one pinned workflow", unit=8)
    assert guard.current_history(repo, ANCHOR, withdrawn)[-1]["activation_stage"] == 8
    restored_merge = git(repo, "commit-tree", enabled + "^{tree}", "-p", withdrawn, "-p", enabled,
                         "-m", "Restore via merge\n\nSIT-Phase-Unit: P6-W08").decode().strip()
    with pytest.raises(ValueError, match="h7_wrong_transition"):
        guard.current_history(repo, ANCHOR, restored_merge)
    (repo / _H7_PATH).write_bytes(saved)
    with pytest.raises(ValueError, match="h7_wrong_transition"):
        guard.current_history(repo, ANCHOR, commit(repo, "Reenable unapproved", unit=8))
    git(repo, "checkout", "--quiet", "--detach", enabled)
    (repo / _H7_PATH).rename(repo / ".github/workflows/other.yml")
    with pytest.raises(ValueError, match="current_unlisted_path"):
        guard.current_history(repo, ANCHOR, commit(repo, "Rename", unit=8))


def _h7_trigger():
    head = "b" * 40
    trigger = event(head)
    trigger["repository"].update(private=False, visibility="public")
    trigger.update(action="labeled", label={"name": "phase6-h7-verify"}, number=38,
                   sender={"login": PROJECT.split("/")[0]})
    trigger["pull_request"].update(number=38, state="open")
    env = dict(GITHUB_ACTOR=PROJECT.split("/")[0], GITHUB_REPOSITORY=PROJECT, GITHUB_EVENT_NAME="pull_request",
               GITHUB_WORKFLOW="Phase 6 H7 batches", GITHUB_REF="refs/pull/38/merge",
               GITHUB_WORKFLOW_REF=PROJECT + "/" + _H7_PATH + "@refs/pull/38/merge",
               GITHUB_WORKFLOW_SHA="c"*40, GITHUB_SHA="c"*40, RUNNER_ENVIRONMENT="github-hosted", RUNNER_ARCH="X64")
    binding = dict(head=head, base=ANCHOR, mode="hosted", event="pull_request", activation_stage=8,
                   unit="P6-W08", run_id="1234", run_attempt="1", matrix_os="ubuntu-24.04", minor="3.11",
                   system="linux", python="3.11.9", matrix_python="3.11", event_sha256="e"*64)
    return trigger, env, binding


def test_h7_event_and_runner_cannot_substitute_for_the_labeled_pr():
    d = _h7_driver()
    trigger, env, binding = _h7_trigger()
    assert d.h7_event(trigger, env, binding)["pr"] == 38
    for field, value in (("GITHUB_EVENT_NAME", "push"), ("GITHUB_WORKFLOW_REF", "other"),
                         ("GITHUB_ACTOR", "guest"), ("GITHUB_SHA", "0"*40),
                         ("RUNNER_ENVIRONMENT", "self-hosted"), ("RUNNER_ARCH", "ARM64")):
        with pytest.raises(ValueError):
            d.h7_event(trigger, dict(env, **{field: value}), binding)
    for field, value in (("number", 39), ("label", {"name": "bug"}), ("action", "unlabeled"),
                         ("repository", dict(trigger["repository"], private=True))):
        with pytest.raises(ValueError):
            d.h7_event(dict(trigger, **{field: value}), env, binding)
    for field, value in (("head", "a"*40), ("base", "b"*40), ("run_attempt", "2"), ("mode", "local")):
        with pytest.raises(ValueError):
            d.h7_event(trigger, env, dict(binding, **{field: value}))


def test_h7_cross_matrix_rejects_missing_receipts_and_mixed_attempts(tmp_path):
    d = _h7_driver()
    _, _, binding = _h7_trigger()
    linux = ("H7-01", "H7-V01", "H7-V02", "H7-V03")
    for platform, label in (("linux", "ubuntu-24.04"), ("win32", "windows-2025")):
        for py in ("3.11", "3.13"):
            source = dict(binding, matrix_os=label, minor=py, system=platform, python=py+".9", matrix_python=py)
            for slot in (linux if platform == "linux" else ("all",)):
                name = f"h7-report-1234-1-{label}-py{py}-{slot}"
                path = tmp_path / name
                (path / "tools").mkdir(parents=True)
                cases = linux if slot == "all" else (slot,)
                semantic, pairs = {}, {}
                for case in cases:
                    semantic[case] = ["1"*64, {"selected": {str(i): i for i in range(
                        22 if case == "H7-V02" else 23)}}]
                    tasks = ["memory"]
                    if platform == "linux":
                        tasks.extend(["api", "cli", "api-digest", "cli-digest"])
                    if case == "H7-01":
                        tasks.extend(["repeat", "permuted"])
                    for task in tasks:
                        pairs[case + "." + task] = [["a"*64, 100], ["2"*64, 200]]
                names = list(pairs) + (["refusals"] if platform == "win32" else [])
                manifests = {f"h7-cell-1234-1-{label}-py{py}-{k}": "d"*64 for k in names}
                d.save(path / "review.json", dict(binding=source, slot=slot, manifests=manifests,
                       reviewed_cells=(22 if slot == "all" else len(tasks)), semantic=semantic, pairs=pairs))
    assert d.h7_reconcile(tmp_path, binding)["cells"] == 88
    file = tmp_path / "h7-report-1234-1-windows-2025-py3.13-all/review.json"
    original = d.h7_read(file)
    for change in ("event", "attempt", "digest", "dropped", "extra", "wrong_origin"):
        row = copy.deepcopy(original)
        if change == "event":
            row["binding"]["head"] = "9"*40
        if change == "attempt":
            row["binding"]["run_attempt"] = "3"
        if change == "digest":
            row["pairs"]["H7-01.memory"][0][0] = "f"*64
        if change == "dropped":
            row["manifests"].popitem()
        if change == "extra":
            row["pairs"]["H7-01.cli"] = row["pairs"]["H7-01.memory"]
        if change == "wrong_origin":
            row["binding"]["system"] = "linux"
        d.save(file, row)
        with pytest.raises(ValueError):
            d.h7_reconcile(tmp_path, binding)
    d.save(file, original)
    file.parent.rename(tmp_path / "wrong")
    with pytest.raises(ValueError, match="h7_incomplete_inventory"):
        d.h7_reconcile(tmp_path, binding)


def test_h7_archive_identity_checks_files_before_parsing_reports(tmp_path):
    d = _h7_driver()
    _, _, binding = _h7_trigger()
    incoming = tmp_path / "incoming"
    for slot, tasks in d.h7_slots("linux").items():
        archive = incoming / ("h7-cell-1234-1-ubuntu-24.04-py3.11-" + slot)
        (archive / "tools").mkdir(parents=True)
        for case, task in tasks:
            cell = archive / "cells" / (case + "." + task)
            cell.mkdir(parents=True)
            (cell / "stdout.log").write_bytes(b"original")
        d.save(archive / "manifest.json", d.h7_manifest(binding, slot, archive))
    victim = incoming / "h7-cell-1234-1-ubuntu-24.04-py3.11-H7-V01.api"
    (victim / "cells/H7-V01.api/stdout.log").write_bytes(b"tampered")
    with pytest.raises(ValueError, match="h7_archive_tampered"):
        d.h7_archive_cells(incoming, binding, "H7-V01")
