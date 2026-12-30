# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Independent file octets, ledger identity and memory parity."""
import hashlib
import json
from contextlib import contextmanager

import pytest

from source_integrity_toolkit import AuditAbort, audit_bundle
from source_integrity_toolkit.runtime import boundary
import test_public_audit as case

profiles = case._load("sit_native_profiles", "tests/security/test_filesystem_profiles.py")


@contextmanager
def _root(record, name):
    with profiles._capture_root(record, name) as root:
        if root is None:
            with pytest.raises(AuditAbort) as failure:
                boundary._render_file("/in", "/out")
            assert failure.value.reason_code == "execution_failed"
        yield root


def _project(document):
    identity = document["input_identity"]
    for field in ("source_mode", "raw_file_digest"):
        del identity[field]
    identity["qualifications"].pop(0)
    return document


def test_file_identity_and_single_invocation(monkeypatch, record_testsuite_property):
    with _root(record_testsuite_property, "file-identity") as root:
        if root is None:
            return
        source, output = root / "private.json", root / "result"
        value = case._minimal_value()
        reference = _project(case._assert_complete_formats(audit_bundle(value)))
        owners = []
        factory = boundary._new_analysis_budget

        def track():
            owners.append(factory())
            return owners[-1]

        monkeypatch.setattr(boundary, "_new_analysis_budget", track)
        prior = None
        try:
            for suffix, option in ((b"", None), (b"", False), (b"", True), (b" \r\n", True)):
                raw = json.dumps(value).encode() + suffix
                source.write_bytes(raw)
                count = len(owners)
                options = None if option is None else {"raw_file_digest": option}
                _, report, budget = boundary._render_file(str(source), str(output), options)
                assert len(owners) == count + 1 and budget is owners[-1]
                assert budget.input_state == "accepted"
                document = case._assert_complete_formats(report)
                identity = document["input_identity"]
                assert identity["source_mode"] == "local_file"
                assert identity["qualifications"]
                if option:
                    digest = identity["raw_file_digest"]
                    assert digest["algorithm"] == "sha256" and digest["covered_material"]
                    assert digest["value"] == hashlib.sha256(raw).hexdigest()
                else:
                    assert identity["raw_file_digest"] is None
                    pair = report.to_json_bytes(), report.to_markdown_bytes()
                    if prior:
                        assert pair == prior
                    prior = pair
                assert _project(document) == reference
                assert not output.exists() and source.read_bytes() == raw
        finally:
            source.unlink(missing_ok=True)


@pytest.mark.parametrize("raw", [b'{"x":1,"x":2}', b'\xff', b'{}', b'[' * 35 + b']' * 35])
def test_full_read_diagnostics(raw, record_testsuite_property):
    with _root(record_testsuite_property, "file-diagnostics") as root:
        if root is None:
            return
        path = root / "rejected"
        path.write_bytes(raw)
        try:
            _, report, budget = boundary._render_file(str(path), str(root / "new"), {"raw_file_digest": True})
            identity = report.input_identity
            assert identity["source_mode"] == "local_file"
            assert identity["raw_file_digest"]["value"] == hashlib.sha256(raw).hexdigest()
            assert identity["bundle_id"] is identity["snapshot_id"] is None
            assert budget.input_state == ("not_completed" if raw.startswith(b"[") else "rejected")
            assert report.input_validation["state"] == budget.input_state
            assert report.run["processing_state"] == ("interrupted" if raw.startswith(b"[") else "rejected")
            assert b"rejected/" not in report.to_json_bytes()
        finally:
            path.unlink()


def test_public_file_delivery(record_testsuite_property):
    from dataclasses import replace
    from source_integrity_toolkit import AuditReportSummary, audit_file
    with _root(record_testsuite_property, "public") as root:
        if root is None:
            with pytest.raises(AuditAbort):
                audit_file("/input", "/result")
            return
        path = root / "in"
        dest = root / "résultat"
        path.write_bytes(json.dumps(case._minimal_value()).encode())
        try:
            result = audit_file(str(path), str(dest))
            assert type(result) is AuditReportSummary
            assert (result.exit_code, result.publication_state) == (0, "published")
            assert result.document.input_identity["raw_file_digest"] is None
            with pytest.raises(AttributeError):
                result.exit_code = 4
            with pytest.raises(TypeError):
                replace(result, publication_state="unknown")
            with pytest.raises(AuditAbort) as failure:
                audit_file(str(path), str(dest))
            assert failure.value.input_validation_state == "accepted"
            assert failure.value.publication_state == "not_published"
            assert (dest / "report.json").read_bytes() == result.document.to_json_bytes()
            assert (dest / "report.md").read_bytes() == result.document.to_markdown_bytes()
        finally:
            path.unlink()
            if dest.exists():
                (dest / "report.json").unlink()
                (dest / "report.md").unlink()
                dest.rmdir()


def _p6_w08_projection(doc, original, entry, digest):
    """Exact source identity first. Compare every other value including run metadata."""
    assert entry in ("memory", "api", "cli") and type(digest) is bool
    assert entry != "memory" or not digest
    source = json.loads(original)
    identity = doc["input_identity"]
    expected = None
    if entry == "memory":
        label = "In-process input has no raw file digest; no canonical object fingerprint is invented."
    elif digest:
        label = "The digest identifies the captured bytes, not their authenticity."
        expected = {"algorithm": "sha256", "value": hashlib.sha256(original).hexdigest(),
                    "covered_material": "Complete original input file bytes, including whitespace."}
    else:
        label = "No raw file digest was requested."
    for key in ("bundle_id", "snapshot_id"):
        assert identity[key] == source[key]
    assert identity["source_mode"] == ("in_process" if entry == "memory" else "local_file")
    assert identity["raw_file_digest"] == expected and identity["qualifications"] == [label]
    semantic = {k: v for k, v in identity.items()
                if k not in ("source_mode", "raw_file_digest", "qualifications")}
    return hashlib.sha256(case._compact(dict(doc, input_identity=semantic))).hexdigest()
