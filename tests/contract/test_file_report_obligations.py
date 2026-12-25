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


@pytest.mark.parametrize("code", sorted(oracle._PC_BRANCHES))
def test_file_prerequisite(code, observed):
    if observed is None:
        _denied()
        return
    oracle.test_public_prerequisite_scope(code, observed)


@pytest.mark.parametrize("code", (*oracle._REASON_BRANCHES, *oracle._DORMANT_REASONS))
def test_file_reason(code, observed, monkeypatch):
    if observed is None:
        _denied()
        return
    oracle.test_public_reason_branch(code, observed, monkeypatch)


@pytest.mark.parametrize("code", tuple(oracle._FINDING_BRANCHES))
def test_file_finding(code, observed):
    if observed is None:
        _denied()
        return
    oracle.test_public_finding_condition(code, observed)


@pytest.mark.parametrize("kind", tuple(oracle._OBSERVATION_BRANCHES))
def test_file_observation(kind, observed):
    if observed is None:
        _denied()
        return
    oracle.test_public_observation_kind(kind, observed)


@pytest.mark.parametrize("code", oracle._STOP_REASONS)
def test_file_stop(code, monkeypatch):
    from source_integrity_toolkit.runtime import boundary

    with profiles._private_root({}) as held:
        if held is None:
            _denied()
            return
        source = oracle._minimal()
        raw = b"{}" if code == "input_not_accepted" else json.dumps(source).encode()
        with _paths(held[0], raw) as (src, api, cmd):
            if code == "input_not_accepted":
                result = audit_file(str(src), str(api))
                assert (result.exit_code, result.publication_state) == (2, "published")
                assert {x["code"] for x in result.document.reasons} == {code}
                proc = _cli(src, cmd)
                assert (proc.returncode, proc.stdout, proc.stderr) == (2, b"", b"Input rejected.\n")
                assert (cmd / "report.json").read_bytes() == (api / "report.json").read_bytes()
                return

            def stop(prepared, plan, budget):
                if code == "resource_limit_reached":
                    budget.charge(budget.remaining + 1)
                raise OSError("private")

            monkeypatch.setattr(boundary, "_complete_analysis", stop)
            if code == "resource_limit_reached":
                with pytest.raises(AuditAbort) as caught:
                    audit_file(str(src), str(api))
                assert caught.value.reason_code == code
                assert caught.value.input_validation_state == "accepted"
                expected = 3, b"", b"Audit interrupted.\n"
            else:
                result = audit_file(str(src), str(api))
                assert (result.exit_code, result.publication_state) == (4, "not_published")
                assert result.document.input_validation["state"] == "accepted"
                assert {x["code"] for x in result.document.reasons} == {code}
                expected = 4, b"", b"Audit failed.\n"
            program = """from source_integrity_toolkit import cli
from source_integrity_toolkit.runtime import boundary
def stop(prepared,plan,budget):
    %s
boundary._complete_analysis = stop
raise SystemExit(cli.main())
""" % ("budget.charge(budget.remaining+1)" if code == "resource_limit_reached" else "raise OSError('private')")
            proc = _cli(src, cmd, program=program)
            assert (proc.returncode, proc.stdout, proc.stderr) == expected
            assert not api.exists() and not cmd.exists()


@pytest.mark.parametrize("coverage, leg_id, absence", [
    ("partial", "no", "no_witness_in_examined_view"),
    ("complete_for_scope", "denied-leg", "bounded_absence_under_declared_coverage"),
])
def test_file_denied_route(coverage, leg_id, absence):
    route = oracle._module("tests/unit/test_correction_routes.py")
    source = oracle._tail_compact(route.small(direct=False, authority=False, coverage=coverage), "channel")
    leg = route.edge(source, leg_id, "channel", "claim")
    leg["data"]["polarity"] = "denied"
    if coverage == "partial":
        oracle._tail_log(source)
    assert leg["provenance"]["evidence_ref_ids"] == ["support"]
    assert source["evidence_references"][0]["availability"] == "supplied"
    with profiles._private_root({}) as held:
        if held is None:
            _denied()
            return
        raw = json.dumps(source).encode()
        data, _ = _observe(held[0], raw, source)
        doc = parity._decode(data)
        disclosure = oracle._one(doc, "correction_route_disclosures")
        fields = oracle._tail_fields(disclosure)
        assert fields["coverage"]["native_record"]["data"]["details"]["state"] == coverage
        assert fields[leg_id]["native_record"] == leg
        assert fields["channel"]["absence_description"] == absence
        assert fields["channel"]["authorized_route_recorded"] is False
        assert fields["channel"]["declared_route_recorded"] is False
        for name in ("declared_correction_route_witnesses", "applicable_authorized_route_witnesses"):
            row = oracle._one(doc, name)
            assert row["scope_ref"] == disclosure["scope_ref"]
            assert row["result_state"] == "available"
            assert row["value"] == {"witness_refs": []} and not row["witness_refs"]
            assert "route_not_recorded" in oracle._codes(doc, row)
            assert ("upstream_coverage_incomplete" in oracle._codes(doc, row)) == (coverage == "partial")
        assert not any(f["observation_kind"] == "positive_witness" for f in doc["findings"])
        finding, = [f for f in doc["findings"] if f["condition_code"] == "scoped_no_witness"
                    and f["scope_ref"] == disclosure["scope_ref"]]
        assert finding["observation_kind"] == absence and not finding["threat_family_refs"]
        assert set(oracle._ids(finding["witness"]["input_refs"])) == {"channel", "claim", "coverage"}
        for item in doc["findings"]:
            scope = oracle._scope(doc, item)
            if scope["graph_view"] == "assertion_assurance" and leg_id in oracle._ids(scope["target_refs"]):
                assert item["condition_code"] != "scoped_no_witness"
