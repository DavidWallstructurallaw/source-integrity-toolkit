# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Actual module invocations, byte equivalence and fixed terminal streams."""
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from source_integrity_toolkit import audit_file, cli
from test_file_equivalence import _root

ROOT = Path(__file__).resolve().parents[2]


def _run(args, cwd, program=None):
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    target = ["-c", program] if program else ["-m", "source_integrity_toolkit.cli"]
    proc = subprocess.run([sys.executable, "-B", "-S", *target, *args], cwd=cwd, env=env,
                          capture_output=True, text=True, timeout=90)
    return proc.returncode, proc.stdout, proc.stderr


@pytest.mark.parametrize("digest", [False, True])
def test_cli_real_outcomes(record_testsuite_property, digest):
    with _root(record_testsuite_property, "cli-" + str(digest)) as root:
        if root is None:
            args = ["audit", r"C:\private\input", "--output", r"C:\private\result"]
            assert _run(args, ROOT) == (4, "", "Audit failed.\n")
            return
        path = root / "marker"
        sample = json.loads((ROOT / "tests/fixtures/micro/phase5_file_cases.json").read_bytes())["example"]
        for raw, expected in ((json.dumps(sample).encode(), (0, "Audit completed.\n", "")),
                              (b"{}", (2, "", "Input rejected.\n")),
                              (b"[" * 40 + b"]" * 40, (3, "", "Audit interrupted.\n"))):
            path.write_bytes(raw)
            target, reference = root / "cli", root / "api"
            args = ["audit", str(path), "--output", str(target)]
            if digest:
                args.append("--raw-file-digest")
            try:
                assert _run(args, root) == expected
                assert _run(args, root) == (4, "", "Audit failed.\n")
                result = audit_file(str(path), str(reference), options={"raw_file_digest": digest})
                assert result.exit_code == expected[0] and result.publication_state == "published"
                for name in ("report.json", "report.md"):
                    assert (target / name).read_bytes() == (reference / name).read_bytes()
                assert path.read_bytes() == raw
            finally:
                path.unlink()
                for folder in (reference, target):
                    if folder.exists():
                        for name in ("report.json", "report.md"):
                            (folder / name).unlink(missing_ok=True)
                        folder.rmdir()


def test_cancelled_process_and_invalid_calls(tmp_path):
    program = """from source_integrity_toolkit import cli
def stop(*args, **kwargs):
    raise KeyboardInterrupt('private')
cli.audit_file = stop
raise SystemExit(cli.main())
"""
    args = ["audit", "/private", "--output", "/new"]
    assert _run(args, tmp_path, program) == (130, "", "Audit cancelled.\n")
    for bad in (args + ["--force"], args + ["--raw-file-digest"] * 2,
                ["audit", "@file", "--output", "/new"], ["audit", "/in", "--out", "/new"]):
        assert _run(bad, tmp_path) == (64, "", "Invalid audit invocation.\n")
    assert not list(tmp_path.iterdir())


def test_terminal_error_does_not_retry(monkeypatch):
    calls = []

    class Closed:
        def write(self, value):
            raise BrokenPipeError()

    def once(*args, **kwargs):
        calls.append(True)
        raise cli.AuditUsageError()

    monkeypatch.setattr(cli, "audit_file", once)
    monkeypatch.setattr(sys, "stderr", Closed())
    assert cli.main(["audit", "/case", "--output", "/out"]) == 4
    assert calls == [True]
