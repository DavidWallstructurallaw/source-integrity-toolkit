# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""File and real CLI observations, with independent field and parity controls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
from contextlib import contextmanager

import pytest

from source_integrity_toolkit import AuditAbort, audit_file
import test_public_report_obligations as oracle
import test_report_parity as parity

ROOT = Path(__file__).resolve().parents[2]
profiles = oracle._module("tests/security/test_filesystem_profiles.py")
public = oracle._module("tests/integration/test_public_audit.py")


def _cli(path, dest, *, program=None):
    target = ["-m", "source_integrity_toolkit.cli"] if program is None else ["-c", program]
    return subprocess.run([sys.executable, "-B", "-S", *target, "audit", str(path),
                           "--output", str(dest)], cwd=path.parent, capture_output=True,
                          timeout=90, env={**os.environ, "PYTHONPATH": str(ROOT / "src")})


@contextmanager
def _paths(root, raw):
    path, api, cmd = root / "source", root / "api", root / "cli"
    path.write_bytes(raw)
    try:
        yield path, api, cmd
        assert path.read_bytes() == raw
    finally:
        for dest in (api, cmd):
            if dest.is_dir():
                for name in ("report.json", "report.md"):
                    (dest / name).unlink(missing_ok=True)
                dest.rmdir()
        path.unlink()
    assert not list(root.iterdir())


def _observe(root, raw, source):
    with _paths(root, raw) as (path, api, cmd):
        result = audit_file(str(path), str(api))
        assert result.exit_code == 0 and result.publication_state == "published"
        proc = _cli(path, cmd)
        assert (proc.returncode, proc.stdout, proc.stderr) == (0, b"Audit completed.\n", b"")
        expected = result.document.to_json_bytes(), result.document.to_markdown_bytes()
        for directory in (api, cmd):
            assert {p.name for p in directory.iterdir()} == {"report.json", "report.md"}
            assert tuple((directory / name).read_bytes() for name in ("report.json", "report.md")) == expected
        # Identical files on each entry permit a single independent parse.
        doc = parity._decode(expected[0])
        assert public._compact(doc) == expected[0]
        parity._parse_markdown(expected[1], doc)
        assert doc["input_identity"]["source_mode"] == "local_file"
        assert doc["input_identity"]["raw_file_digest"] is None
        assert doc["input_identity"]["bundle_id"] == source["bundle_id"]
        oracle._check_links(doc, source)
        return expected


def _denied():
    with pytest.raises(AuditAbort) as caught:
        audit_file(r"C:\synthetic\source", r"C:\synthetic\output")
    assert (caught.value.reason_code, caught.value.publication_state) == (
        "execution_failed", "not_published")


@pytest.fixture(scope="module")
def observed(record_testsuite_property):
    profile, cache, cases = {}, {}, {}
    with profiles._private_root(profile) as held:
        if held is None:
            assert sys.platform != "linux", "a native Linux volume is required for the field gate"
            _denied()
            yield None
        else:
            root, _, _ = held

            def get(case):
                if case not in cases:
                    source = oracle._CASES[case]()
                    raw = json.dumps(source, ensure_ascii=False, separators=(",", ":"),
                                     allow_nan=False).encode("utf-8")
                    if raw not in cache:
                        cache[raw] = _observe(root, raw, source)
                    cases[case] = raw
                # Decode a fresh document so no mutable oracle state is shared.
                return parity._decode(cache[cases[case]][0])
            yield get
    hashes = lambda raw: hashlib.sha256(raw).hexdigest()
    profile.update(cases={case: hashes(raw) for case, raw in cases.items()},
                   pairs={hashes(raw): list(map(hashes, values)) for raw, values in cache.items()},
                   api_calls=len(cache), cli_calls=len(cache), digest=False)
    record_testsuite_property("P5-W11-files", json.dumps(profile, sort_keys=True))


def _verify(code, observed):
    if observed is None:
        _denied()
        assert oracle._ROWS[code][0] in oracle._CASES and code in oracle._HANDLERS
        return
    oracle.test_public_field_obligation(code, observed)


@pytest.mark.parametrize("code", tuple(oracle.INV_ROWS), ids=lambda code: "SIT-VF" + code)
def test_b1_field(code, observed):
    _verify(code, observed)


@pytest.mark.parametrize("code", tuple(oracle.ORIGIN_ROWS), ids=lambda code: "SIT-VF" + code)
def test_b2_field(code, observed):
    _verify(code, observed)


@pytest.mark.parametrize("code", tuple(oracle.COMP_ROWS), ids=lambda code: "SIT-VF" + code)
def test_b3_field(code, observed):
    _verify(code, observed)


@pytest.mark.parametrize("code", tuple(oracle.MID_ROWS), ids=lambda code: "SIT-VF" + code)
def test_b4_field(code, observed):
    _verify(code, observed)


@pytest.mark.parametrize("code", tuple(oracle.TAIL_ROWS), ids=lambda code: "SIT-VF" + code)
def test_b5_field(code, observed):
    _verify(code, observed)
