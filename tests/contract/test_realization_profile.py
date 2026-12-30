# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""SIT-D031 realization at the actual file and process boundary."""
import json

import pytest

from source_integrity_toolkit import AuditAbort, audit_file
from source_integrity_toolkit.runtime import boundary
import test_file_report_obligations as files


@pytest.mark.parametrize("name", ["H7-01", "H7-V01", "H7-V02", "H7-V03"])
def test_original_octets(name, record_testsuite_property, monkeypatch):
    import sys
    import time

    raw = (files.ROOT / "tests/fixtures/hero" / (name + ".bundle.json")).read_bytes()
    with files.profiles._private_root({}) as held:
        if held is None:
            assert sys.platform != "linux", "a native Linux volume is required for H7"
            files._denied()
            record_testsuite_property("P6-hero-file-" + name, json.dumps({"platform": "unsupported"}))
            return
        budgets = []
        factory = boundary._new_analysis_budget
        stops = []
        jobs, finished = files.public._p6_trace_original_jobs(monkeypatch, budgets, stops)

        def track():
            budget = factory()
            budgets.append(budget)
            return budget

        monkeypatch.setattr(boundary, "_new_analysis_budget", track)
        with files._paths(held[0], raw) as (src, api, cmd):
            start = time.perf_counter_ns()
            with pytest.raises(AuditAbort) as stopped:
                audit_file(str(src), str(api))
            api_ns = time.perf_counter_ns() - start
            error = stopped.value
            assert error.reason_code == "resource_limit_reached"
            assert error.publication_state == "not_published" and not api.exists()
            assert error.input_validation_state == "accepted"
            assert error.processing_state == "interrupted" and src.read_bytes() == raw
            start = time.perf_counter_ns()
            proc = files._cli(src, cmd)
            cli_ns = time.perf_counter_ns() - start
            assert (proc.returncode, proc.stdout, proc.stderr) == (3, b"", b"Audit interrupted.\n")
            assert not cmd.exists()
            owner, = budgets
            prefix = files.public._p6_check_original_prefix(name, jobs, finished, file=True)
            refusals = files.public._p6_check_original_stop(owner, stops, jobs)
            record_testsuite_property("P6-hero-file-" + name, json.dumps({
                "api": {**prefix, "refusals": refusals, "limit": owner._cause.limit_id,
                        "first_kind": owner._stop_kind,
                        "published": api.exists(), "wall_ns": api_ns},
                "cli": {"exit": proc.returncode, "stdout": proc.stdout.decode("ascii"),
                        "stderr": proc.stderr.decode("ascii"), "published": cmd.exists(),
                        "wall_ns": cli_ns, "internal_counts": None}}))
            record_testsuite_property("P5-hero-" + name, json.dumps({
                "used": owner.used, "limit": owner._cause.limit_id,
                "input_state": error.input_validation_state, "pair": False, "cli": 3}))


def test_p6_oversized_file_cli_stops_before_delivery(record_testsuite_property):
    """The real CLI must still abort on input one byte over L01 after H7 improves."""
    import sys

    with files.profiles._private_root({}) as held:
        if held is None:
            assert sys.platform != "linux", "a native Linux volume is required for the file limit"
            files._denied()
            record_testsuite_property("P6-oversized-file", json.dumps({"platform": "unsupported"}))
            return
        # Keep a complete valid dossier under legal JSON whitespace. Its length
        # alone must interrupt capture before structural admission or delivery.
        source = json.dumps(files.public._minimal_value()).encode()
        raw = source.ljust(16_777_217, b" ")
        with files._paths(held[0], raw) as (src, api, cmd):
            assert src.stat().st_size == 16_777_217
            with pytest.raises(AuditAbort) as stopped:
                audit_file(str(src), str(api))
            error = stopped.value
            assert (error.input_validation_state, error.processing_state, error.reason_code,
                    error.publication_state) == ("not_completed", "interrupted",
                                                "resource_limit_reached", "not_published")
            assert not api.exists() and src.read_bytes() == raw
            proc = files._cli(src, cmd)
            assert (proc.returncode, proc.stdout, proc.stderr) == (3, b"", b"Audit interrupted.\n")
            assert not cmd.exists() and list(held[0].iterdir()) == [src]
            record_testsuite_property("P6-oversized-file", json.dumps({
                "bytes": len(raw), "cli": proc.returncode, "api_input": error.input_validation_state,
                "published": False}))


def test_reasons_safe_text_and_native_failed_event():
    with files.profiles._private_root({}) as held:
        if held is None:
            files._denied()
            return
        source = files.oracle._CASES["tail-history"]()
        failed, = [r for r in source["records"] if r["id"] == "failed"]
        assert failed["data"]["details"]["outcome"] == "failed"
        label = "```` ![示例](https://invalid.example/x) <script> é"
        failed["data"]["details"]["reason"] = label
        raw = json.dumps(source, ensure_ascii=False).encode()
        data, markdown = files._observe(held[0], raw, source)
        assert label.encode() in data and b"`````json" in markdown
        doc = files.parity._decode(data)
        reasons = {r["id"]: r for r in doc["reasons"]}
        assert len(reasons) > 1
        links = {r["id"]: r["reason_refs"] for r in doc["results"]}
        assert all(rid in links[target] for rid, row in reasons.items()
                   for target in row["affected_result_refs"])


def _p6_w08_file_pair(raw, entry, digest):
    """A distinct protected root per operation. Never retry a failed invocation."""
    import os
    import subprocess
    import sys

    from source_integrity_toolkit import AuditReportSummary, AuditUsageError

    assert entry in ("api", "cli") and type(digest) is bool
    options = {"large_audit": True}
    flags = ["--large-audit"]
    if digest:
        options["raw_file_digest"] = True
        flags.append("--raw-file-digest")

    def invoke(source, dest, extra=()):
        return subprocess.run(
            [sys.executable, "-B", "-S", "-m", "source_integrity_toolkit.cli", "audit",
             str(source), "--output", str(dest), *flags, *extra],
            env={**os.environ, "PYTHONPATH": str(files.ROOT / "src")}, capture_output=True,
            cwd=files.ROOT, text=sys.platform == "win32", timeout=2800)

    if sys.platform == "win32":
        source, dest = r"C:\synthetic\source", r"C:\synthetic\new"
        if entry == "api":
            with pytest.raises(AuditAbort) as error:
                audit_file(source, dest, options=options)
            exc = error.value
            assert (exc.reason_code, exc.processing_state, exc.input_validation_state,
                    exc.publication_state) == ("execution_failed", "failed", "not_completed", "not_published")
            with pytest.raises(AuditUsageError):
                audit_file(source, dest, options={**options, "large_audit": 1})
        else:
            proc = invoke(source, dest)
            assert (proc.returncode, proc.stdout, proc.stderr) == (4, "", "Audit failed.\n")
            bad = invoke(source, dest, ("--invalid",))
            assert (bad.returncode, bad.stdout, bad.stderr) == (64, "", "Invalid audit invocation.\n")
        return None

    assert sys.platform == "linux"
    with files.profiles._private_root({}) as held:
        assert held is not None, "a local protected volume is mandatory"
        with files._paths(held[0], raw) as (source, api, cli):
            dest = api if entry == "api" else cli
            assert not dest.exists() and source.read_bytes() == raw
            if entry == "api":
                summary = audit_file(str(source), str(dest), options=options)
                assert type(summary) is AuditReportSummary
                assert (summary.exit_code, summary.publication_state) == (0, "published")
            else:
                proc = invoke(source, dest)
                assert (proc.returncode, proc.stdout, proc.stderr) == (0, b"Audit completed.\n", b"")
            paths = (dest / "report.json", dest / "report.md")
            assert set(held[0].iterdir()) == {source, dest}
            assert not dest.is_symlink() and set(dest.iterdir()) == set(paths)
            assert all(p.is_file() and not p.is_symlink() for p in paths)
            pair = tuple(p.read_bytes() for p in paths)
            if entry == "api":
                assert pair == (summary.document.to_json_bytes(), summary.document.to_markdown_bytes())
            return pair


def test_p6_w08_digest_is_over_source_octets_and_cli_matches_api(monkeypatch):
    import sys

    monkeypatch.syspath_prepend(str(files.ROOT / "tests/integration"))
    import test_file_equivalence as equivalence
    raw = json.dumps(files.public._minimal_value(), separators=(",", ":")).encode() + b"  \r\n"
    fingerprints = set()
    for digest in (False, True):
        api, cli = (_p6_w08_file_pair(raw, entry, digest) for entry in ("api", "cli"))
        if sys.platform == "win32":
            assert api is cli is None
            continue
        assert api == cli
        doc = files.parity._decode(api[0])
        files.parity._strict_equal(files.parity._parse_markdown(api[1], doc), doc)
        fingerprints.add(equivalence._p6_w08_projection(doc, raw, "api", digest))
        if digest:
            with pytest.raises(AssertionError):
                equivalence._p6_w08_projection(doc, raw.rstrip(), "cli", True)
    if sys.platform == "linux":
        assert len(fingerprints) == 1
