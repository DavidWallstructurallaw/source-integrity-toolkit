# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""File invocation and transport contracts."""

import json
import sys
from pathlib import Path

import pytest

from source_integrity_toolkit import (
    AuditAbort, AuditCancelled, AuditReport, AuditUsageError, audit_bundle, audit_file,
)
from source_integrity_toolkit.runtime import boundary, diagnostics, resources


def test_checked_calls():
    path = Path(__file__).parents[1] / "fixtures/micro/phase5_file_cases.json"
    for case in json.loads(path.read_text(encoding="utf-8"))["valid"]:
        src, dst = case["source"], case["destination"]
        host = "linux" if src.startswith("/") else "win32"
        options = {"raw_file_digest": case["digest"]}
        if host == sys.platform:
            request, budget = boundary._begin_file(src, dst, options)
            options.clear()
            assert request.digest is case["digest"]
            assert budget.input_state == "not_completed"
            for checked, original in ((request.source, src), (request.destination, dst)):
                assert checked.anchor + checked.anchor[-1].join(checked.components) == original
        else:
            with pytest.raises(AuditAbort) as caught:
                boundary._begin_file(src, dst, options)
            assert caught.value.reason_code == "execution_failed"
            assert caught.value.publication_state == "not_published"
        with pytest.raises(AuditUsageError):
            audit_file(src, dst, options={"force": True})
    with pytest.raises(AuditUsageError):
        audit_bundle({}, options={"raw_file_digest": True})


def test_options_and_memory_contract():
    budget = resources._new_analysis_budget()
    for options in (None, {}, {"raw_file_digest": False}):
        assert boundary._file_options(options, budget) is False
    assert boundary._file_options({"raw_file_digest": True}, budget) is True
    for options in ([], 1, True, "raw_file_digest", {"raw_file_digest": 0},
                    {"raw_file_digest": None}, {"clock": 0}, {"force": True},
                    {"raw_file_digest": True, "callback": None}):
        with pytest.raises(AuditUsageError):
            boundary._begin_file("/in", "/out", options)


def test_transport_separation():
    for publication in ("not_published", "published", "unknown"):
        for state in ("not_completed", "rejected", "accepted"):
            cancelled = diagnostics._file_cancelled(state, publication)
            assert type(cancelled) is AuditCancelled and not hasattr(cancelled, "reason_code")
            assert cancelled.input_validation_state == state
            assert cancelled.publication_state == publication
            failed = diagnostics._file_failure(state, publication)
            assert type(failed) is AuditAbort
            assert (failed.processing_state, failed.reason_code) == ("failed", "execution_failed")
            assert failed.publication_state == publication
            assert failed.input_validation_state == state
            with pytest.raises(AttributeError):
                failed.publication_state = "not_published"
        for cause in (OSError("private path"), {}, "interrupted", object()):
            with pytest.raises(TypeError):
                diagnostics._file_abort(cause, publication)
    with pytest.raises(TypeError):
        AuditReport({"publication_state": "published"})
    with pytest.raises(TypeError):
        AuditCancelled("rejected")


def test_file_transport_is_sealed():
    from source_integrity_toolkit import AuditReportSummary
    with pytest.raises(TypeError):
        AuditReportSummary(audit_bundle({}), "published", 0)
    with pytest.raises(TypeError):
        class Fake(AuditReportSummary):
            pass
    for src, dst in (("in", "/out"), (None, "/out"), ("/in", object())):
        with pytest.raises(AuditUsageError):
            audit_file(src, dst)
    with pytest.raises(AuditAbort) as denied:
        audit_file(r"C:\private\in", r"C:\private\out")
    assert denied.value.publication_state == "not_published"
    assert denied.value.__context__ is denied.value.__cause__ is None
