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


def witness(python, cwd, payload, script_dir=None):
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
            if script_dir is None:
                cmd = [str(python.parent / ("sit.exe" if sys.platform == "win32" else "sit"))]
            elif sys.platform == "win32":
                # --target launchers use the build interpreter. Run the installed
                # console entry point in the isolated interpreter instead.
                cmd = [str(python), "-I", "-B", "-c",
                       "from importlib.metadata import distribution; "
                       "e,=distribution('source-integrity-toolkit').entry_points.select(group='console_scripts',name='sit'); "
                       "raise SystemExit(e.load()())"]
            else:
                cmd = [str(python), "-I", "-B", str(Path(script_dir) / "bin" / "sit")]
            cli = dest.with_name("cli")
            command = [*cmd, "audit", str(src), "--output", str(cli), "--raw-file-digest"]
            def call(expected, out, err):
                run = subprocess.run(command, cwd=cwd, capture_output=True, text=True, timeout=120)
                assert (run.returncode, run.stdout, run.stderr) == (expected, out, err), run.stderr
            if held is not None:
                try:
                    call(0, "Audit completed.\n", "")
                    call(4, "", "Audit failed.\n")
                    for name in ("report.json", "report.md"):
                        assert (dest / name).read_bytes() == (cli / name).read_bytes()
                finally:
                    if cli.exists():
                        for name in ("report.json", "report.md"):
                            (cli / name).unlink(missing_ok=True)
                        cli.rmdir()
                row["cli"] = [0, 4]
            else:
                call(4, "", "Audit failed.\n")
                row["cli"] = [4]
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


def _p6_launcher(python, mode):
    if mode != "sdist":
        return [str(python.parent / ("sit.exe" if sys.platform == "win32" else "sit"))]
    if sys.platform == "win32":
        return [str(python), "-I", "-B", "-c",
                "from importlib.metadata import distribution; "
                "e,=distribution('source-integrity-toolkit').entry_points.select("
                "group='console_scripts',name='sit'); raise SystemExit(e.load()())"]
    purelib = subprocess.check_output([str(python), "-I", "-B", "-c",
        'import sysconfig; print(sysconfig.get_path("purelib"))'], timeout=30, text=True)
    script = Path(purelib.strip()) / "bin" / "sit"
    assert script.resolve().is_relative_to(python.parent.parent.resolve()) and script.is_file()
    return [str(python), "-I", "-B", str(script)]


def _p6_run_installed(python, mode, entry, raw, modules, script, observations, directory):
    """Run only a freshly constructed target. Retain independent output bytes and timings."""
    import gzip
    import os
    import time

    assert entry in ("memory", "api", "cli")
    directory.mkdir(mode=0o700)
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("PYTHON")}
    env.update(PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1")
    row = dict(mode=mode, entry=entry, input_sha256=hashlib.sha256(raw).hexdigest())

    def invoke(source, target):
        if entry == "cli":
            command = [*_p6_launcher(python, mode), "audit", str(source),
                       "--output", str(target), "--large-audit"]
            data = None
        else:
            command = [str(python), "-I", "-B", "-c", script, entry, str(source), str(target)]
            payload = {"modules": modules}
            if entry == "memory":
                payload["source"] = json.loads(raw)
            data = json.dumps(payload).encode()
        row["command"] = [arg if arg != script else "sha256:" + hashlib.sha256(
            script.encode()).hexdigest() for arg in command]
        start = time.perf_counter_ns()
        try:
            proc = subprocess.run(command, cwd=directory, env=env, input=data, capture_output=True,
                                  text=False, timeout=2800)
        except subprocess.TimeoutExpired as exc:
            row.update(process_ns=time.perf_counter_ns() - start, timed_out=True, exit_code=None)
            (directory / "stdout.log").write_bytes(exc.stdout or b"")
            (directory / "stderr.log").write_bytes(exc.stderr or b"")
            raise
        elapsed = time.perf_counter_ns() - start
        row.update(exit_code=proc.returncode, process_ns=elapsed)
        (directory / "stdout.log").write_bytes(proc.stdout)
        (directory / "stderr.log").write_bytes(proc.stderr)
        if entry == "cli":
            row["invocation_ns"] = elapsed
            if sys.platform == "win32":
                assert (proc.returncode, proc.stdout, proc.stderr.decode().splitlines()) == (
                    4, b"", ["Audit failed."])
                bad = subprocess.run([*command, "--invalid"], cwd=directory, env=env,
                                     capture_output=True, text=True, timeout=90)
                assert (bad.returncode, bad.stdout, bad.stderr) == (64, "", "Invalid audit invocation.\n")
                row["refusal"] = [4, 64]
            else:
                assert (proc.returncode, proc.stdout, proc.stderr) == (0, b"Audit completed.\n", b"")
        else:
            assert proc.returncode == 0 and proc.stderr == b"", proc.stderr
            child = json.loads(proc.stdout)
            assert child["modules"] == modules and child["entry"] == entry
            row["invocation_ns"] = child["invocation_ns"]
            if "refusal" in child:
                row["refusal"] = child["refusal"]
        assert 0 < row["invocation_ns"] <= elapsed
        if sys.platform == "win32" and entry != "memory":
            assert "refusal" in row
            return
        assert "refusal" not in row
        paths = (target / "report.json", target / "report.md")
        assert not target.is_symlink() and set(target.iterdir()) == set(paths)
        row["pair"] = []
        for path, limit in zip(paths, (67_108_864, 83_886_080), strict=True):
            assert path.is_file() and not path.is_symlink() and 0 < path.stat().st_size <= limit
            content = path.read_bytes()
            row["pair"].append([hashlib.sha256(content).hexdigest(), len(content)])
            with gzip.GzipFile(str(directory / (path.name + ".gz")), mode="xb",
                               compresslevel=2, mtime=0) as stream:
                stream.write(content)
        if entry != "cli":
            assert child["pair"] == row["pair"]

    try:
        if entry == "memory":
            import tempfile
            with tempfile.TemporaryDirectory(dir=directory) as scratch:
                invoke("", Path(scratch) / "reports")
        elif sys.platform == "win32":
            invoke(r"C:\synthetic\source", r"C:\synthetic\out")
        else:
            assert sys.platform == "linux"
            with observations.profiles._private_root({}) as held:
                assert held is not None
                with observations._paths(held[0], raw) as (source, api, cli):
                    target = api if entry == "api" else cli
                    assert not target.exists()
                    invoke(source, target)
                    assert set(held[0].iterdir()) == {source, target}
    except (Exception, KeyboardInterrupt) as exc:
        row["failure"] = type(exc).__name__
        (directory / "failure.json").write_text(json.dumps(row, indent=2) + "\n", encoding="utf-8")
        raise
    return row
