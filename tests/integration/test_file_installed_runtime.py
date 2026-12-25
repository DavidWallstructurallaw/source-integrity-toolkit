# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Offline file witnesses, shared by the three isolated installations."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys



CHILD = r"""
import hashlib, json, sys
from pathlib import Path
import source_integrity_toolkit as sit
assert Path(sit.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())
src, dest = sys.argv[1:]
try:
    sit.audit_file(src, dest, options={"force": True})
except sit.AuditUsageError:
    pass
else:
    raise AssertionError("invalid option accepted")
if sys.platform != "linux":
    try:
        sit.audit_file(src, dest)
    except sit.AuditAbort as error:
        assert (error.reason_code, error.publication_state) == ("execution_failed", "not_published")
        print(json.dumps({"result": "unsupported", "invalid": True}))
    else:
        raise AssertionError("unsupported call accepted")
else:
    result = sit.audit_file(src, dest, options={"raw_file_digest": True})
    assert type(result) is sit.AuditReportSummary
    assert (result.exit_code, result.publication_state) == (0, "published")
    assert result.document.input_validation["state"] == "accepted"
    try:
        sit.audit_file(src, dest)
    except sit.AuditAbort as error:
        assert error.reason_code == "execution_failed" and error.publication_state == "not_published"
    else:
        raise AssertionError("target replaced")
    print(json.dumps({"result": "published", "invalid": True, "collision": True,
        "json": hashlib.sha256(result.document.to_json_bytes()).hexdigest(),
        "markdown": hashlib.sha256(result.document.to_markdown_bytes()).hexdigest()}))
"""


def witness(python, cwd, payload):
    spec = importlib.util.spec_from_file_location("native_profile",
        Path(__file__).parents[1] / "security/test_filesystem_profiles.py")
    profile = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(profile)
    with profile._private_root({}) as held:
        if held is None:
            assert sys.platform != "linux", "Linux native installation needs an eligible root"
            src, dest = Path("C:/synthetic/input"), Path("C:/synthetic/result")
        else:
            root, _, _ = held
            src, dest = root / "input", root / "api"
            raw = json.dumps(payload["source"], sort_keys=True, separators=(",", ":")).encode()
            src.write_bytes(raw)
        try:
            args = [str(python), "-I", "-B", "-c", CHILD, str(src), str(dest)]
            proc = subprocess.run(args, cwd=cwd, capture_output=True, timeout=120)
            assert proc.returncode == 0 and proc.stderr == b"", proc.stderr
            row = json.loads(proc.stdout)
            if held is not None:
                assert src.read_bytes() == raw
                assert {p.name for p in dest.iterdir()} == {"report.json", "report.md"}
                doc = json.loads((dest / "report.json").read_bytes())
                assert doc["input_identity"]["bundle_id"] == payload["expected"]["bundle_id"]
                assert doc["input_identity"]["raw_file_digest"]["value"] == hashlib.sha256(raw).hexdigest()
                for name, key in (("report.json", "json"), ("report.md", "markdown")):
                    data = (dest / name).read_bytes()
                    assert hashlib.sha256(data).hexdigest() == row[key]
                    assert payload["expected"]["excluded_canary"].encode() not in data
            return row
        finally:
            if held is not None:
                src.unlink()
                if dest.exists():
                    for name in ("report.json", "report.md"):
                        (dest / name).unlink(missing_ok=True)
                    dest.rmdir()


def test_installation_receipt_rejects_false_success():
    import pytest

    spec = importlib.util.spec_from_file_location("file_ci",
        Path(__file__).parents[1] / "scaffold/test_ci_contract.py")
    ci = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ci)
    for bad in (None, {}, {"result": "published", "invalid": True},
                {"result": "unsupported", "invalid": True, "json": "ab"}):
        with pytest.raises(ValueError):
            ci.validate_file_witness(bad)
