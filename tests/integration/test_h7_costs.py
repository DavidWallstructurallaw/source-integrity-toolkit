# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Test-only cost observations. Run directly with PYTHONPATH=src for JSON.

Use --preparation for an admission-only comparison including plan construction.
Use --loop CASE {value,utf8} for a complete internal schedule on the offline ledger.
Use --memory CASE for full opt-in public object delivery and independent verification.
Use --large-audit CASE to observe one complete protected Linux file invocation.
Use --scope-review CASE for the isolated temporal comparison, never for acceptance.

Normal pytest runs exercise the meter on a separate complete case. The existing
hero tests still exercise each real invocation. Direct execution additionally
attributes costs and samples specific unreachable jobs in isolation.
"""
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

from source_integrity_toolkit import AuditAbort, audit_bundle, audit_file
from source_integrity_toolkit.io import publication
from source_integrity_toolkit.reporting import assemble
from source_integrity_toolkit.runtime import boundary, disclosure, resources
import test_public_audit as public

ROOT = Path(__file__).resolve().parents[2]
CASES = ("H7-01", "H7-V01", "H7-V02", "H7-V03")
STAGES = {
    boundary: {
        "_capture_file": "capture", "_admit": "admission", "_plan_analysis": "plan",
        "_complete_analysis": "dispatch", "_execute_job": "job",
        "_planned_nonresults": "nonresults", "_assemble_analysis": "analysis_assembly",
        "_encode_json_report": "json", "_encode_markdown_report": "markdown",
        "_verify_json_report": "verify_json", "_verify_markdown_report": "verify_markdown",
        "_complete_report": "delivery", "_stopped_report": "stopped_report",
        "_assemble_diagnostic": "diagnostic",
    },
    resources._AnalysisBudget: {
        "begin_finalization": "finalization", "begin_report_encoding": "start_encoding",
        "begin_diagnostic_finalization": "diagnostic_finalization",
    },
    disclosure: {"_select_report_disclosure": "disclosure"},
    assemble: {"_assemble_report": "assembly"},
    publication: {"_publish": "write"},
}


def _digest(data):
    return hashlib.sha256(data).hexdigest()


def _key(value):
    return _digest(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())


def _plan(plan):
    rows = [(j.inquiry_ref, j.family, j.operation_key, j.field_keys) for j in plan.jobs]
    return {
        "sha256": _key(rows), "jobs": len(rows), "slots": sum(len(r[3]) for r in rows),
        "families": dict(Counter(r[1] for r in rows)),
        "context": dict(Counter(r[2][0] for r in rows if r[1] == "SIT-M014")),
        "ordered_keys": [_key(r[:3]) for r in rows],
    }


class _Meter:
    """Partition the actual ledger by innermost call, including failed returns."""

    def __init__(self):
        self.owner = self.plan = None
        self.stage = "entry"
        self.previous = 0
        self.costs = Counter()
        self.events = []
        self.finished = []
        self.stops = []

    def switch(self, stage):
        used = self.owner.used if self.owner else 0
        self.costs[self.stage] += used - self.previous
        old, self.stage, self.previous = self.stage, stage, used
        return old

    def wrap(self, fn, stage):
        def observe(*args, **kwargs):
            previous = self.switch(stage)
            try:
                result = fn(*args, **kwargs)
                if stage == "plan":
                    self.plan = result
                return result
            finally:
                if stage == "job":
                    spec, job = args[1], args[-1]
                    self.events.append((spec, job))
                self.switch(previous)
        return observe

    def charge(self, fn):
        def observe(owner, *args):
            try:
                return fn(owner, *args)
            except boundary._AnalysisAborted as exc:
                job = owner._job
                self.stops.append({
                    "stage": self.stage, "phase": owner._phase, "limit": exc.limit_id,
                    "request": args[-1], "used": owner.used, "remaining": owner.remaining,
                    "job_left": None if job is None else job._ceiling - job.used,
                    "original_cause": exc is owner._cause, "elapsed_ns": owner._last - owner._start,
                })
                raise
        return observe

    def install(self, stack, detailed=True, *, staged=False):
        make = boundary._new_analysis_budget
        finish = resources._AnalysisBudget.finish_job

        def record_finish(owner, job):
            finish(owner, job)
            self.finished.append(job)

        def create():
            assert self.owner is None
            self.owner = make()
            return self.owner

        stack.enter_context(patch.object(boundary, "_new_analysis_budget", create))
        if detailed or staged:
            stack.enter_context(patch.object(resources._AnalysisBudget, "finish_job", record_finish))
        if detailed:
            for name in ("charge", "_finalization_charge"):
                cls = resources._AnalysisBudget
                stack.enter_context(patch.object(cls, name, self.charge(getattr(cls, name))))
        if detailed or staged:
            for module, stages in STAGES.items():
                for name, stage in stages.items():
                    stack.enter_context(patch.object(module, name, self.wrap(getattr(module, name), stage)))

    def receipt(self):
        self.switch("done")
        owner = self.owner
        assert owner is not None and sum(self.costs.values()) == owner.used
        ledger = owner._witness_ledger
        receipt = {
            "used": owner.used, "remaining": owner.remaining, "elapsed_ns": owner._last - owner._start,
            "accepted": owner.input_state == "accepted", "first_cause": owner._stop_kind,
            "stops": self.stops, "exclusive": dict(self.costs),
            "not_run": sorted({s for m in STAGES.values() for s in m.values()} - self.costs.keys()),
            "witness": {k: getattr(ledger, "_" + k) if ledger else 0 for k in (
                "reserved_members", "reserved_witnesses", "retained_members", "retained_witnesses")},
            "bytes": {"json": owner._json_output_bytes, "markdown": owner._markdown_output_bytes},
        }
        if self.plan:
            receipt["plan"] = _plan(self.plan)
            # Job port values include witness acquisition and finish; they are
            # charged to the shared ledger already. Never add them a second time.
            receipt["jobs"] = [
                {"ordinal": i, "family": spec.family, "operation": spec.operation_key[0],
                 "units": job.used, "committed": job._committed is not None,
                 "finished": any(done is job for done in self.finished),
                 "cells": [len(group) for group in (job._committed or ())]}
                for spec, job in self.events
                for i, scheduled in enumerate(self.plan.jobs, 1) if spec is scheduled]
            assert len(receipt["jobs"]) == len(self.events)
        return receipt


def _measure(call, *, detailed=True):
    probe = _Meter()
    with ExitStack() as stack:
        probe.install(stack, detailed)
        start = time.monotonic_ns()
        try:
            result = call()
        except AuditAbort as exc:
            duration = time.monotonic_ns() - start
            outcome = {"state": exc.processing_state, "publication": exc.publication_state,
                       "reason": exc.reason_code}
        else:
            duration = time.monotonic_ns() - start
            doc = getattr(result, "document", result)
            if hasattr(doc, "to_json_bytes"):
                outcome = {"state": doc.run["processing_state"], "json": _digest(doc.to_json_bytes()),
                           "markdown": _digest(doc.to_markdown_bytes())}
            else:
                outcome = {"state": result.execution_state, "diagnostic": type(result).__name__}
    return dict(probe.receipt(), outcome=outcome, wall_ns=duration)


def _calibrate():
    runs = []
    for detailed in (False, True, True, False):
        value = public._minimal_value()
        row = _measure(lambda: audit_bundle(value), detailed=detailed)
        assert row["outcome"]["state"] == "completed" and row["first_cause"] is None
        if runs:
            for key in ("outcome", "bytes", "used", "witness", "remaining"):
                assert row[key] == runs[0][key]
        if detailed:
            assert all(row["exclusive"][key] > 0 for key in (
                "disclosure", "assembly", "json", "markdown", "verify_json", "verify_markdown"))
        runs.append(row)
    return runs


def test_probe_preserves_both_outputs_and_ledger(record_testsuite_property):
    runs = _calibrate()
    record_testsuite_property("P6-calibration", json.dumps({
        "used": runs[0]["used"], "bytes": runs[0]["bytes"], "wall_ns": [r["wall_ns"] for r in runs]}))


def _source(case):
    folder = ROOT / "tests/fixtures/hero"
    registry = json.loads((folder / "fixture_manifest.json").read_bytes())
    entry, = (r for r in registry["files"] if r["case_id"] == case and r["role"] == "input")
    path = folder / (case + ".bundle.json")
    raw = path.read_bytes()
    assert entry["path"] == path.relative_to(ROOT).as_posix()
    assert len(raw) == entry["bytes"] and _digest(raw) == entry["sha256"]
    return raw


def _file_pair(raw, *, complete=False):
    # Reuse the product-independent private-root guard and real CLI launcher.
    with patch.object(sys, "path", [str(ROOT / "tests/contract"), *sys.path]):
        import test_file_report_obligations as files
    with files.profiles._private_root({}) as held:
        assert held is not None, "Linux local protected volume required"
        with files._paths(held[0], raw) as (source, api, cmd):
            row = _measure(lambda: audit_file(str(source), str(api)))
            start = time.monotonic_ns()
            proc = files._cli(source, cmd)
            elapsed = time.monotonic_ns() - start
            assert (proc.returncode, proc.stdout, proc.stderr) == (
                (0, b"Audit completed.\n", b"") if complete else (3, b"", b"Audit interrupted.\n"))
            assert api.exists() == cmd.exists() == complete
            cli = {"exit": proc.returncode, "wall_ns": elapsed, "directory": cmd.exists(),
                   "stdout": proc.stdout.decode(), "stderr": proc.stderr.decode(), "internal_counts": None}
            if complete:
                for field, name in (("json", "report.json"), ("markdown", "report.md")):
                    cli[field] = _digest((cmd / name).read_bytes())
                    assert row["outcome"][field] == _digest((api / name).read_bytes()) == cli[field]
                assert row["exclusive"]["write"] > 0
            else:
                assert "write" in row["not_run"] and row["outcome"]["publication"] == "not_published"
            return row, cli


def _baseline(case):
    raw = _source(case)
    value = json.loads(raw)
    rows = {"value": _measure(lambda: boundary._analyze_value(value)),
            "utf8": _measure(lambda: boundary._analyze_utf8(raw)),
            "public": _measure(lambda: audit_bundle(value))}
    assert value == json.loads(raw)
    file_row, cli = _file_pair(raw)
    rows["file"] = file_row
    plan = rows["value"]["plan"]
    stop = {"H7-01": (18, 17), "H7-V01": (19, 18), "H7-V02": (15, 14),
            "H7-V03": (16, 15)}[case]
    prefix = (["SIT-M001"] + ["SIT-M002"] * 5 + ["SIT-M003"] * 5 +
              ["SIT-M004"] * 5 + ["SIT-M005"] * 5)
    for entry, row in rows.items():
        assert row.pop("plan") == plan
        assert row["accepted"] and row["elapsed_ns"] <= 60_000_000_000
        assert row["outcome"]["state"] == "interrupted" and not any(row["bytes"].values())
        end = stop[entry in ("utf8", "file")]
        jobs = row["jobs"]
        assert [j["family"] for j in jobs] == prefix[:end]
        assert [j["ordinal"] for j in jobs] == list(range(1, end + 1))
        assert all(0 < j["units"] <= 1_000_000 for j in jobs)
        assert all(j["finished"] and j["committed"] for j in jobs[:-1])
        assert all(j["cells"][0] == 3 for j in jobs[1:6])
        assert not jobs[-1]["finished"]
        partial = case == "H7-V01" and entry in ("value", "public")
        assert jobs[-1]["committed"] is partial
        assert jobs[-1]["cells"] == ([1, 0, 1] if partial else [])
        assert all(j["cells"][0] == 4 for j in jobs[11:min(end - 1, 16)])
        first, = row["stops"]
        assert first["stage"] == "job" and first["phase"] == "analysis"
        assert first["job_left"] == 1_000_000 - jobs[-1]["units"]
        assert all(s["original_cause"] and s["limit"] == "WU9-L11" for s in row["stops"])
        assert row["first_cause"] == "global" and "finalization" in row["not_run"]
        assert row["remaining"] == first["remaining"] < first["request"] <= first["job_left"]
        assert {"assembly", "disclosure", "json", "markdown", "write"} <= set(row["not_run"])
        if entry in ("value", "utf8"):
            assert row["outcome"]["diagnostic"] == "_AnalyticalDiagnostic"
    return {"sha256": _digest(raw), "plan": plan, "modes": dict(rows, cli=cli)}


def _preparation(case, *, utf8=False):
    """Compare paid admission and planning on identical inputs; no job execution.

    The counters below are inclusive subsets. Never sum them with their parent
    stage. Keep references locally until the paid work ends; only then compute
    fingerprints of source trees, occurrences, bindings and scheduled cells.
    """
    from dataclasses import asdict
    from source_integrity_toolkit.validation import structure

    raw = _source(case)
    value = raw if utf8 else json.loads(raw)
    owner = boundary._new_analysis_budget()
    entry = owner.used
    costs = Counter()
    bindings = []
    fields = []
    walk = structure._shape_walk
    lookup = structure._lookup_pair
    bind = boundary._observe_inquiry_bindings
    compare = boundary._plan_compare

    def observe_walk(*args, **kwargs):
        start = owner.used
        out = walk(*args, **kwargs)
        costs["source_walk" if kwargs.get("count", True) else "normalized_walk"] += owner.used - start
        fields.append(out)
        return out

    def observe_lookup(*args):
        start = owner.used
        out = lookup(*args)
        if sys._getframe(1).f_code.co_name == "visit":
            costs["declaration_lookups"] += 1
            costs["declaration_units"] += owner.used - start
        return out

    def observe_binding(*args):
        start = owner.used
        out = bind(*args)
        costs["binding_units"] += owner.used - start
        bindings.append(out)
        return out

    def observe_compare(left, right, budget):
        # Only outer calls from the merge and the plan's final self-check.
        direct = sys._getframe(1).f_code is boundary._plan_analysis.__code__
        start = owner.used
        result = compare(left, right, budget)
        if direct and len(left) == 3 and type(left[2]) is tuple:
            name = "merge" if result else "self"
            costs[name + "_comparisons"] += 1
            costs[name + "_units"] += owner.used - start
        return result

    with ExitStack() as stack:
        for module in (structure, boundary):
            stack.enter_context(patch.object(module, "_shape_walk", observe_walk))
        stack.enter_context(patch.object(structure, "_lookup_pair", observe_lookup))
        stack.enter_context(patch.object(boundary, "_observe_inquiry_bindings", observe_binding))
        stack.enter_context(patch.object(boundary, "_plan_compare", observe_compare))
        prepared = boundary._admit(value, supplied_utf8=utf8, budget=owner)
        admitted = owner.used
        plan = boundary._plan_analysis(prepared, owner)
        planned = owner.used
    assert len(fields) == 2 and len(bindings) == len(prepared.plan)
    assert costs["self_comparisons"] == len(plan.jobs)
    # Full sweeps in _plan_analysis (2,1) and _observe_inquiry_bindings
    # (1,3) per binding. These visit counts exclude probes inside searches.
    return {
        "entry": entry, "admission": admitted - entry, "planning": planned - admitted,
        "parts": dict(costs, declaration_lookups=costs["declaration_lookups"],
                      declaration_units=costs["declaration_units"]),
        "entity_visits": len(bindings) * 3 * len(prepared.entities),
        "link_visits": len(bindings) * 4 * len(prepared.links),
        "slots": sum(len(j.field_keys) for j in plan.jobs),
        "jobs": len(plan.jobs), "plan": _plan(plan)["sha256"],
        "snapshot": _key(asdict(prepared)), "job_contexts": _key(asdict(plan)),
        "binding_members": _key([([asdict(row) for row in rows], ids) for rows, ids in bindings]),
        "shape_occurrences": [len(group) for group in fields],
    }


def _isolated(case, family, kind):
    """First matching job only. Different schedule, no predecessor or delivery claim."""
    value = json.loads(_source(case))
    probe = _Meter()
    sites = Counter()
    with ExitStack() as stack:
        probe.install(stack)
        owner = boundary._new_analysis_budget()
        prepared = boundary._admit(value, supplied_utf8=False, budget=owner)
        plan = boundary._plan_analysis(prepared, owner)
        owner.record_input_acceptance()
        spec = next(j for j in plan.jobs if j.family == family and
                    (kind is None or j.operation_key[0] == kind))
        job = owner.start_job()
        charge = resources._AnalysisBudget.charge

        def attribute(budget, units):
            charge(budget, units)
            frame = sys._getframe(1)
            while frame.f_code.co_filename == resources.__file__:
                frame = frame.f_back
            sites[(frame.f_code.co_filename, frame.f_code.co_name)] += units

        with patch.object(resources._AnalysisBudget, "charge", attribute):
            try:
                boundary._execute_job(prepared, spec, owner.witnesses, job)
                owner.finish_job(job)
            except boundary._AnalysisAborted:
                assert owner._stop_kind == "job"
    row = probe.receipt()
    assert sum(sites.values()) == job.used
    return {**row["jobs"][0], "first_cause": owner._stop_kind, "stops": row["stops"],
            "plan_sha256": row["plan"]["sha256"],
            "sites": {Path(p).name + ":" + f: n for (p, f), n in sites.most_common()}}


def test_missing_comparison_keeps_all_examined_addresses_without_qualifying_members():
    owner = resources._new_analysis_budget()
    prepared = boundary._admit(_source("H7-01"), supplied_utf8=True, budget=owner)
    plan = boundary._plan_analysis(prepared, owner)
    owner.record_input_acceptance()
    spec = next(j for j in plan.jobs if j.family == "SIT-M003" and j.parameters == (None,))
    job = owner.start_job()
    boundary._execute_job(prepared, spec, owner.witnesses, job)
    owner.finish_job(job)
    results, unused, witnesses = job._committed
    assert witnesses and len(results) == 4
    for result in results:
        check, = [c for c in result.check_refs if c.check_id == "PC03"]
        assert check.state == "unknown"
        assert {("H7-IND12", None), ("H7-IND12", "data.details.dimension")} <= {
            (ref.identifier, ref.selector) for ref in check.input_refs}
        if result.ref.field_key.endswith("_count"):
            assert result.result_state == "unavailable" and result.value is None


def _w05_results(outcome, case):
    """Read actual, detached results after the schedule. Never supply or modify a job."""
    from source_integrity_toolkit.contracts.report import _semantic_key

    class Probe:
        def check(self):
            return None

        def charge(self, units):
            assert type(units) is int and units >= 0

    # This is test-side equality of already returned records, outside the ledger.
    def key(ref):
        return _semantic_key(ref, Probe())

    def data(row):
        return dict(dict(row.fields.items)["data"].items)

    def native(row):
        return dict(dict(dict(row.fields.items)["native_record"].items)["data"].items)

    rows = {key(row.ref): row for row in outcome.results}
    assert len(rows) == len(outcome.results)
    scheduled = Counter()
    helpers = []
    links = 0
    for job, spec in zip(outcome.jobs, outcome.plan.jobs, strict=True):
        assert job.job is spec and job.execution_state == "completed"
        if spec.family not in ("SIT-M008", "SIT-M009", "SIT-M010", "SIT-M014"):
            continue
        scheduled[spec.family] += 1
        group = [rows[key(ref)] for ref in job.result_refs]
        assert all(row.execution_state == "completed" for row in group)
        direct = [r for r in group if r.ref.diagnostic_id == spec.family]
        assert Counter(r.ref.field_key for r in direct) == Counter(spec.field_keys)
        nested = [r for r in group if r.ref.diagnostic_id != spec.family]
        if spec.family != "SIT-M014":
            assert not nested
            continue
        tail, = [r for r in direct if r.ref.field_key == "tail_stage_result_links"]
        if spec.operation_key[0] != "tail_stage":
            assert not nested and not tail.value.records
            continue
        assert len(nested) == 7 and tail.value.records
        expected = {key(r.ref) for r in nested}
        helpers.extend(expected)
        for link in tail.value.records:
            assert link.source.diagnostic_id == "SIT-M010" and key(link.source) in expected
            target = rows[key(link.source)]
            assert target.ref.scope.operation_anchor[:3] == spec.operation_key[-3:]
            assert dict(link.fields.items) == {"source_result_state": target.result_state,
                                               "source_value_kind": target.value_kind}
            links += 1
    counts = (55, 2, 8, 164 if case in CASES[:2] else 173)
    assert scheduled == dict(zip(("SIT-M008", "SIT-M009", "SIT-M010", "SIT-M014"), counts))
    assert len(helpers) == len(set(helpers)) == 56
    main = {key(ref) for j in outcome.jobs if j.job.family == "SIT-M010" for ref in j.result_refs}
    assert set(helpers) == main

    def disclosures(field):
        for r in outcome.results:
            if r.ref.field_key == field and r.value is not None:
                yield from r.value.records

    # Compare original states, without promoting an observation at another
    # instant to a classified answer under the requested-time scope.
    def observation(row):
        return {k: v for k, v in data(row).items() if k in (
            "subject_ref", "run_key", "stage_key", "stage", "state", "linkage_kind")}

    stages = {}
    for row in disclosures("pipeline_stage_disclosures"):
        observed = observation(row)
        assert stages.setdefault(row.source.identifier, observed) == observed
    external = list(disclosures("externality_stage_links"))
    assert len(stages) == 24 and len(external) == 8
    for row in external:
        assert observation(row) == stages[row.source.identifier]
    influence = {v["subject_ref"]: v["state"] for v in stages.values() if v["stage"] == "influence"}
    assert Counter(influence.values()) == {"occurred": 3, "did_not_occur": 2, "unknown": 1}
    assert influence["H7-EE"] == "unknown" and influence["H7-EF"] == "did_not_occur"
    assert len(influence) == 6
    assert stages["H7-PS-F"]["state"] == "did_not_occur"
    assert any(native(d)["classification_state"] == "unclassified" and native(d)["claim_ref"] is None
               for d in disclosures("anomaly_context_disclosures") if d.source.identifier == "H7-AN1")
    assert any(native(d)["from_ref"] == "H7-EF" and native(d)["predicate"] == "contradicts"
               for d in disclosures("contestation_disclosures") if d.source.identifier == "H7-ST-F")

    paths = set()
    for record in outcome.witnesses:
        ref = record.refs[0]
        if (ref.scope.operation_anchor == ("generator", "judge")
                and ref.scope.dependency_dimension == "model_ancestry"
                and ref.anchor[0] in ("strict_common_ancestor_left", "strict_common_ancestor_right")):
            for payload in record.payload:
                assert payload[:2] == ("graph_witness", "path")
                graph = dict(payload[-2])
                paths.add((tuple(n[1].identifier for n in graph["nodes"]),
                           tuple(e[4].identifier for e in graph["edges"])))
    assert {(("H7-MGEN", "H7-MBASE"), ("H7-ML01",)),
            (("H7-MJUDGE", "H7-MBASE"), ("H7-ML02",)),
            (("H7-MGEN", "H7-TRAINING"), ("H7-ML03",)),
            (("H7-MJUDGE", "H7-TRAINING"), ("H7-ML04",))} <= paths
    assert any(dict(native(row)["details"].items)["state"] == "partial"
               for row in disclosures("evaluator_overlap_disclosures")
               if row.source.identifier == "H7-COV-MODEL")
    return {"checked_jobs": sum(scheduled.values()), "linked_stage_results": links,
            "shared_paths": len(paths), "stage_records": len(stages)}


def test_explicit_large_audit_invocation_keeps_small_reports_and_exact_options(monkeypatch, capsys):
    import pytest
    from source_integrity_toolkit import AuditUsageError, cli

    original = public._minimal_value()
    normal = audit_bundle(original)
    for mode in (True, False):
        offline = audit_bundle(original, options={"large_audit": mode, "raw_file_digest": False})
        assert offline.to_json_bytes() == normal.to_json_bytes()
        assert offline.to_markdown_bytes() == normal.to_markdown_bytes()

    class Trap:
        def __bool__(self):
            raise AssertionError("coerced an option")

        def __hash__(self):
            return hash("large_audit")

        def __eq__(self, value):
            raise AssertionError("looked up a foreign key")

    for invalid in ({"large_audit": 1}, {"large_audit": Trap()}, {Trap(): True},
                    {"large_audit": True, "budget": 100_000_000},
                    {"large_audit": True, "raw_file_digest": True}):
        with pytest.raises(AuditUsageError):
            audit_bundle(Trap(), options=invalid)
        if "raw_file_digest" not in [k for k in invalid if type(k) is str]:
            with pytest.raises(AuditUsageError):
                boundary._begin_file("/input", "/output", invalid)

    calls = []

    def audited(source, target, *, options):
        calls.append(options)
        return type("Success", (), {"exit_code": 0})()

    monkeypatch.setattr(cli, "audit_file", audited)
    entry = ["audit", "/input", "--output", "/result"]
    assert cli.main(entry + ["--large-audit", "--raw-file-digest"]) == 0
    assert cli.main(entry + ["--large-audit", "--large-audit"]) == 64
    assert cli.main(entry + ["--large-audit=1"]) == 64
    assert calls == [{"large_audit": True, "raw_file_digest": True}]
    assert capsys.readouterr().out == "Audit completed.\n"


def test_large_file_profile_keeps_atomic_output_and_digest():
    import os
    import pytest
    import subprocess

    with patch.object(sys, "path", [str(ROOT / "tests/contract"), *sys.path]):
        import test_file_report_obligations as files
    raw = json.dumps(public._minimal_value(), separators=(",", ":")).encode()
    with files.profiles._private_root({}) as held:
        if held is None:
            assert sys.platform != "linux", "a private Linux file root is required"
            with pytest.raises(AuditAbort) as caught:
                audit_file(r"C:\synthetic\source", r"C:\synthetic\output",
                           options={"large_audit": True, "raw_file_digest": True})
            assert (caught.value.reason_code, caught.value.publication_state) == (
                "execution_failed", "not_published")
            return
        with files._paths(held[0], raw) as (source, first, second):
            normal = audit_file(str(source), str(first), options={"raw_file_digest": True})
            probe = _Meter()
            with ExitStack() as stack:
                probe.install(stack, detailed=False)
                large = audit_file(str(source), str(second),
                                   options={"raw_file_digest": True, "large_audit": True})
            assert probe.owner._large and probe.owner._held_cells > 0
            assert normal.exit_code == large.exit_code == 0
            assert normal.publication_state == large.publication_state == "published"
            assert sorted(p.name for p in second.iterdir()) == ["report.json", "report.md"]
            expected = {name: (first / name).read_bytes() for name in ("report.json", "report.md")}
            assert {p.name: p.read_bytes() for p in second.iterdir()} == expected
        with files._paths(held[0], raw) as (source, _, dest):
            proc = subprocess.run(
                [sys.executable, "-B", "-S", "-m", "source_integrity_toolkit.cli", "audit",
                 str(source), "--output", str(dest), "--large-audit", "--raw-file-digest"],
                cwd=source.parent, capture_output=True, timeout=90,
                env={**os.environ, "PYTHONPATH": str(ROOT / "src")})
            assert (proc.returncode, proc.stdout, proc.stderr) == (0, b"Audit completed.\n", b"")
            assert {p.name: p.read_bytes() for p in dest.iterdir()} == expected


def _w06_plan(case, plan):
    """Reconcile the entire frozen plan after removing exactly one approved key."""
    import base64
    reference = json.loads((ROOT / "phase6/h7_costs.json").read_bytes())
    previous = reference["cases"][case]["observed"]["plan"]
    change = reference["W06_C2_decision"]["isolated_only"][case]
    new = change["new_key"]
    ordered = plan["ordered_keys"].copy()
    assert len(ordered) == len(set(ordered)) == plan["jobs"] == previous["jobs"] + 1
    assert new == _key(("H7-I1", "SIT-M011", ("route", "H7-CHANNEL", "H7-R1-V1", "amend")))
    ordered.remove(new)
    assert b"".join(map(bytes.fromhex, ordered)) == base64.b64decode(previous["keys_b64"])
    assert plan["slots"] == previous["slots"] + 3
    assert plan["families"] == {**previous["families"], "SIT-M011": 4}
    assert plan["context"] == previous["context"]
    assert set(plan["families"]) == set(public.FAMILIES)
    assert plan["sha256"] == {
        "H7-01": "8b0336c8fa24bd5f17c31d80a2cd72b4f8b134c3ad67aae6a47d7520f6ef61c9",
        "H7-V01": "8b0336c8fa24bd5f17c31d80a2cd72b4f8b134c3ad67aae6a47d7520f6ef61c9",
        "H7-V02": "692c5fcd0a8f2d2939c2c465a6546f81ff50b4e761256ef9401980d4ef7008d4",
        "H7-V03": "b69ca5c1fa83031fc3e1073e61d632710380ae5a8795b8d2354e303119e74634",
    }[case]


def _w06_loop(case, mode):
    """Observe one complete internal loop. Large limits apply only after admission."""
    assert mode in ("value", "utf8")
    raw = _source(case)
    value = json.loads(raw) if mode == "value" else raw
    owner = boundary._new_analysis_budget()
    owner.request_large_audit()
    prepared = boundary._admit(value, supplied_utf8=mode == "utf8", budget=owner)
    plan = boundary._plan_analysis(prepared, owner)
    assert not owner._large
    admission = owner.used
    owner.record_input_acceptance()
    observed = []
    entry = []
    execute = boundary._execute_job
    finalize = resources._AnalysisBudget.begin_finalization

    def trace(bundle, spec, ledger, port):
        result = execute(bundle, spec, ledger, port)
        observed.append((spec, port))
        return result

    def mark(budget):
        entry.append(budget.used)
        return finalize(budget)

    with patch.object(boundary, "_execute_job", trace), patch.object(
            resources._AnalysisBudget, "begin_finalization", mark):
        outcome, port = boundary._complete_analysis(prepared, plan, owner)
    assert owner._cause is None and owner._finalizer is port and owner._large
    assert outcome.input_state == "accepted" and outcome.execution_state == "completed"
    assert value == (json.loads(raw) if mode == "value" else _source(case))
    assert outcome.plan is plan and outcome.prepared is prepared
    assert all(c.execution_state == "completed" for c in outcome.capabilities)
    assert Counter(c.family for c in outcome.capabilities) == Counter(public.FAMILIES)
    loop_end, = entry
    assert admission < loop_end <= resources._LARGE_ANALYSIS_LIMIT
    receipt = _plan(plan)
    _w06_plan(case, receipt)
    records = []
    helpers = Counter()
    for spec, job, (called, current) in zip(plan.jobs, outcome.jobs, observed, strict=True):
        assert spec is job.job is called and job.execution_state == "completed"
        assert current._owner is owner and 0 < current.used <= current._ceiling
        results, findings, witnesses = current._committed
        assert tuple(row.ref for row in results) == job.result_refs
        assert all(r.execution_state == "completed" for r in results)
        assert Counter(r.ref.field_key for r in results if r.ref.diagnostic_id == spec.family) == Counter(spec.field_keys)
        nested = [r for r in results if r.ref.diagnostic_id != spec.family]
        if nested:
            assert spec.family == "SIT-M014" and spec.operation_key[0] == "tail_stage"
            helpers.update(r.ref.diagnostic_id for r in nested)
        records.append({"key": _key((spec.inquiry_ref, spec.family, spec.operation_key)),
                        "units": current.used, "counts": [len(results), len(findings), len(witnesses)],
                        "states": [[r.ref.diagnostic_id, r.ref.field_key, r.execution_state,
                                    r.result_state] for r in results]})
    assert [r["key"] for r in records] == receipt["ordered_keys"]
    assert helpers == {"SIT-M010": 56}
    assert sum(sum(r["counts"]) for r in records) == owner._held_cells
    assert sum(r["counts"][0] for r in records) == receipt["slots"] + 56
    assert len(outcome.results) == receipt["slots"]
    return {"case": case, "mode": mode, "input_sha": _digest(raw), "plan": receipt,
            "admission": admission, "through_loop": loop_end, "work": owner.used,
            "remaining": owner.remaining, "elapsed_ns": owner._last - owner._start,
            "helpers": helpers, "executions": records, "results": len(outcome.results),
            "W05": _w05_results(outcome, case), "W06": _w06_results(outcome, case)}


def _w06_results(outcome, case):
    """Check the supplied event, per-target effect, human role and named evidence subsets."""
    oracle = json.loads((ROOT / "tests/golden" / (case + ".logical.json")).read_bytes())
    source = json.loads(_source(case))
    native = {r["id"]: r["data"] for r in source["records"]}
    correction = oracle["correction"]
    channel = correction["channel_ref"]
    request, = correction["case_refs"]
    changes = {native[r]["details"]["before_ref"]: r for r in correction["linked_change_refs"]}

    def matching(name):
        return [row for row in outcome.results if row.ref.field_key == name]

    def one(name):
        row, = matching(name)
        return row

    def disclosures(row):
        assert row.result_state == "available"
        records = row.value.records
        result = {r.source.identifier: dict(r.fields.items) for r in records}
        assert len(result) == len(records)
        return result

    times = {}
    for row in matching("correction_route_disclosures"):
        scope = row.ref.scope
        ch, target = (t.identifier for t in scope.target_refs)
        assert ch == channel and target not in times
        event = changes.get(target, request)
        assert scope.temporal_basis == "time_specific"
        assert scope.operation_anchor == (correction["action_type"], event)
        assert dict(scope.requested_time.fields.items) == native[event]["occurred_at"]
        times[target] = [event, native[event]["occurred_at"]["value"]]
        fields = disclosures(row)
        grant = fields[correction["authority_ref"]]
        assert grant["grant_matches_tuple"] and grant["grant_qualification_state"] == "met"
        assert fields[ch]["authorized_route_recorded"] and fields[ch]["declared_route_recorded"]
        for name in ("declared_correction_route_witnesses", "applicable_authorized_route_witnesses"):
            route, = (r for r in matching(name) if r.ref.scope is scope)
            assert route.result_state == "available" and len(route.value.witness_refs) == 1
            assert (event, "data.occurred_at") in {(b.source.identifier, b.source.selector)
                                                   for b in route.basis_refs}
    assert len(times) == 4 and set(times) == set(correction["declared_target_refs"])
    assert set(times) == set(correction["authorized_target_refs"])
    for key, expected in oracle["selected_field_expectations"].items():
        if key.startswith("SIT-M012."):
            assert one(key.split(".")[1]).value.value == expected["value"]
    cases = disclosures(one("correction_case_disclosures"))
    handling, = correction["handling_refs"]
    data = dict(dict(cases[handling]["native_record"].items)["data"].items)
    assert data["case_ref"] == request
    assert dict(data["details"].items)["outcome"] == correction["native_handling_outcome"]
    assert all(cases[x]["documentary_state"] == "met" for x in changes.values())
    targets = disclosures(one("correction_target_change_disclosures"))
    assert set(targets) == set(times)
    for target, fields in targets.items():
        entry, = fields["case_rows"].items
        item = dict(entry.items)
        assert item["case_ref"] == request and item["declared"]
        expected = (changes[target],) if target in changes else ()
        assert item["qualified_change_event_refs"].items == item["change_event_refs"].items == expected
        if expected:
            assert item["documentary_state"] == "met" and item["requested_effect_state"] == "available"
        else:
            gap = correction["undocumented_target_effect"]
            assert target == gap["target_ref"] and item["requested_effect_state"] == "unavailable"
            assert set(gap["expectation"]["required_reason_codes"]) <= set(item["reason_codes"].items)
    assert not disclosures(one("reported_capacity_disclosures"))
    review = oracle["human_review"]
    evaluator = review["evaluation_ref"]
    reviewed = {}
    for name in ("human_contribution_disclosures", "corrective_independence_disclosures"):
        rows = [r for r in matching(name) if [t.identifier for t in r.ref.scope.target_refs] == [evaluator]]
        dimensions = [r.ref.scope.dependency_dimension for r in rows]
        assert Counter(dimensions) == Counter(source["inquiries"][0]["dependency_dimensions"])
        for row in rows:
            records = disclosures(row)
            assert {evaluator, review["reviewer_ref"], review["support_ref"]} <= set(records)
            if name == "human_contribution_disclosures":
                assert records[evaluator]["contribution_status"] == "recorded_human_contribution"
                assert records[evaluator]["documentary_state"] == "met"
            else:
                missing = review["corrective_independence"]["required_reason_codes"]
                assert set(missing) <= {reason.code for reason in row.reason_refs}
        reviewed[name] = len(rows)
    evidence = oracle["basis_inventory_scope"]
    for name, label, key in (("declared_basis_inventory", "documented_record", "relation_refs"),
                             ("reference_availability_inventory", "supplied", "reference_refs")):
        category, = (c for c in one(name).value.categories if c.label == label)
        assert set(evidence[key]) <= {m.identifier for m in category.member_refs}
    return {"routes": times, "changes": changes, "handling": handling, "review": reviewed,
            "relations": len(evidence["relation_refs"]), "supplied": len(evidence["reference_refs"])}


def _w05_schedule(case):
    # Observation only; the product owns all charges and ceilings. Inspect only after the real entry point has returned.
    with patch.object(sys, "path", [str(ROOT / "tests/contract"), *sys.path]):
        import test_file_report_obligations as files
    outcomes = []
    dispatch = boundary._complete_analysis

    def retain(*args):
        result = dispatch(*args)
        outcomes.append(result[0])
        return result

    raw = _source(case)
    with files.profiles._private_root({}) as held:
        assert held is not None
        with files._paths(held[0], raw) as (source, dest, unused):
            with patch.object(boundary, "_complete_analysis", retain):
                invocation = {"large_audit": True}
                receipt = _measure(lambda: audit_file(str(source), str(dest), options=invocation))
            assert len(outcomes) == 1 and outcomes[0].execution_state == "completed"
            plan = receipt["plan"]
            _w06_plan(case, plan)
            assert [j["ordinal"] for j in receipt["jobs"]] == list(range(1, plan["jobs"] + 1))
            assert all(j["committed"] and j["finished"] for j in receipt["jobs"])
            assert receipt["outcome"]["state"] == "completed"
            for kind, name in (("json", "report.json"), ("markdown", "report.md")):
                assert _digest((dest / name).read_bytes()) == receipt["outcome"][kind]
            receipt["W05"] = _w05_results(outcomes[0], case)
            receipt["W06"] = _w06_results(outcomes[0], case)
            return receipt


def _scope_review(case):
    """Compare the C2 plan with the old exact-instant question for three jobs.

    No preceding jobs, coalescing, delivery or historical reconstruction. Return
    observations only: a changed recommendation requires separate review.
    """
    from dataclasses import replace

    raw = _source(case)
    for mode in ("planned", "instant"):
        owner = boundary._new_analysis_budget()
        owner.request_large_audit()
        prepared = boundary._admit(raw, supplied_utf8=True, budget=owner)
        plan = boundary._plan_analysis(prepared, owner)
        owner.record_input_acceptance()
        seen = []
        for n, spec in enumerate(plan.jobs, 1):
            op = spec.operation_key
            if not (op == ("role_pair", "H7-EVAL", "generator", "judge",
                           "model_ancestry", "model_evaluation") or
                    op[0] in ("cohort", "tail_stage") and op[1] == "H7-COV-USE"):
                continue
            seen.append(op[0])
            assert spec.context.temporal_basis == "snapshot_structural"
            assert dict(spec.context.requested_time.fields.items) == json.loads(raw)["inquiries"][0]["as_of"]
            if mode == "instant":
                ctx = replace(spec.context, temporal_basis="time_specific")
                spec = replace(spec, context=ctx)
            port = owner.start_job(spec.family)
            boundary._execute_job(prepared, spec, owner.witnesses, port)
            owner.finish_job(port)
            rows = {r.ref.field_key: r for r in port._committed[0]}
            row = dict(case=case, mode=mode, n=n, kind=op[0], units=port.used,
                       basis=spec.context.temporal_basis)
            if op[0] == "role_pair":
                counts = [rows[k] for k in ("shared_recorded_ancestor_count", "matching_family_label_count")]
                row.update(counts=[r.value.value if r.value is not None else None for r in counts],
                           reasons=[r.code for r in counts[0].reason_refs],
                           ancestors=[r.identifier for r in counts[0].population_refs[0].member_refs])
            else:
                interval = rows["stage_occurrence_completion_interval"].value
                row.update(interval=[[f.numerator, f.denominator] for f in (interval.lower, interval.upper)],
                           members={t.label: [r.identifier for r in t.member_refs]
                                    for t in interval.partition.categories})
            yield row
        assert seen == ["role_pair", "cohort", "tail_stage"]


def test_snapshot_role_and_stage_scopes_do_not_assert_exact_time():
    reviews = {"planned": {}, "instant": {}}
    for row in _scope_review("H7-01"):
        reviews[row["mode"]][row["kind"]] = row
    planned, instant = reviews["planned"], reviews["instant"]
    assert planned["role_pair"]["counts"] == [2, 1]
    assert planned["role_pair"]["ancestors"] == ["H7-MBASE", "H7-TRAINING"]
    assert "upstream_coverage_incomplete" in planned["role_pair"]["reasons"]
    assert instant["role_pair"]["counts"] == [None, None]
    for kind in ("cohort", "tail_stage"):
        assert planned[kind]["interval"] == [[3, 6], [4, 6]]
        assert planned[kind]["members"] == {
            "Y": ["H7-EA", "H7-EB", "H7-ED"], "F": ["H7-EC", "H7-EF"], "U": ["H7-EE"]}
        assert instant[kind]["interval"] == [[0, 6], [6, 6]]
        assert instant[kind]["members"]["U"] == ["H7-E" + c for c in "ABCDEF"]


def test_cutoff_limits_native_eligibility_without_erasing_records_or_authority_time():
    source = json.loads(_source("H7-01"))
    cutoff = source["inquiries"][0]["as_of"]
    records = {r["id"]: r["data"] for r in source["records"]}
    assertions = {r["id"]: r for r in source["assertions"]}
    # Same instant at a different offset is eligible. The next fractional
    # second, a day without an instant and missing time do not establish it.
    same = dict(cutoff, value="2026-01-10T06:00:00-08:00")
    later = dict(cutoff, value="2026-01-10T06:00:00.001-08:00")
    records["H7-PU-A"]["observed_at"] = same
    records["H7-PU-B"]["observed_at"] = later
    records["H7-PU-C"]["observed_at"] = dict(cutoff, precision="date", value="2026-01-10")
    records["H7-PU-D"]["observed_at"] = dict(state="unknown", precision=None, value=None, reason="Gap.")
    records["H7-EVAL"]["occurred_at"] = later
    assertions["H7-EXT-F"]["data"]["details"]["relevant_time"] = later
    assertions["H7-INT-A"]["asserted_at"] = later
    assertions["H7-COV-SEL"]["scope"]["effective_window"].update(start=later, end=same)
    owner = boundary._new_analysis_budget()
    owner.request_large_audit()
    prepared = boundary._admit(source, supplied_utf8=False, budget=owner)
    plan = boundary._plan_analysis(prepared, owner)
    owner.record_input_acceptance()
    seen = Counter()
    for spec in plan.jobs:
        kind, *args = spec.operation_key
        if kind == "route":
            event = {"H7-A": "H7-CHANGE-A", "H7-D": "H7-CHANGE-D",
                     "H7-E": "H7-CASE1", "H7-R1-V1": "H7-CHANGE-R1"}[args[1]]
            assert spec.context.operation_anchor == ("amend", event)
            assert dict(spec.context.requested_time.fields.items) == records[event]["occurred_at"]
        else:
            assert dict(spec.context.requested_time.fields.items) == cutoff
        if kind == "graph_witness":
            expected = "snapshot_structural" if spec.parameters[1] == "claim_origin" else "time_specific"
            assert spec.context.temporal_basis == expected
            seen[expected] += 1
        if kind in ("route", "case", "canonical_assurance", "assessment"):
            assert spec.context.temporal_basis == "time_specific"
            seen["strict"] += 1
        if not (kind in ("cohort", "tail_stage") and args[0] in ("H7-COV-SEL", "H7-COV-USE")
                or kind == "externality" or kind == "role_pair" and
                args[1:4] == ["generator", "judge", "model_ancestry"]):
            continue
        seen[kind] += 1
        assert spec.context.temporal_basis == "snapshot_structural"
        port = owner.start_job(spec.family)
        boundary._execute_job(prepared, spec, owner.witnesses, port)
        owner.finish_job(port)
        rows = {r.ref.field_key: r for r in port._committed[0]}
        if kind == "role_pair":
            for name in ("shared_recorded_ancestor_count", "matching_family_label_count"):
                assert rows[name].result_state == "unavailable" and rows[name].value is None
        elif kind == "externality":
            disclosure, = rows["externality_assessment_disclosures"].value.records
            assert disclosure.source.identifier == args[0]
            fields = dict(disclosure.fields.items)
            assert fields["qualified_externality"] == "unavailable"
            assert "time_applicability_unknown" in fields["reason_codes"].items
        elif args[0] == "H7-COV-USE":
            parts = rows["stage_member_partition"].value.categories
            assert {c.label: [m.identifier for m in c.member_refs] for c in parts} == {
                "Y": ["H7-EA"], "F": ["H7-EF"], "U": ["H7-EB", "H7-EC", "H7-ED", "H7-EE"]}
            assert len(rows["pipeline_stage_disclosures"].value.records) == 6
        else:
            assert rows["stage_occurrence_fraction"].value is None
    assert seen.pop("strict") > 0
    assert seen.pop("snapshot_structural") == 7 and seen.pop("time_specific") == 18
    assert seen == {"role_pair": 1, "externality": 2, "cohort": 2, "tail_stage": 2}


def _w07_memory(source):
    """One opt-in call; observe stage boundaries without wrapping per-unit charges."""
    from source_integrity_toolkit.contracts import report as contract

    meter = _Meter()
    with ExitStack() as stack:
        meter.install(stack, detailed=False, staged=True)
        for module, names in (
            (contract, {"_freeze_report_document": "freeze", "_validate_report_references": "references"}),
            (assemble, {"_assemble_witnesses": "witnesses", "_reserve_report_witnesses": "reserve"}),
            (assemble._Assembly, {"identities_for_rows": "identities"}),
        ):
            for name, stage in names.items():
                stack.enter_context(patch.object(module, name, meter.wrap(getattr(module, name), stage)))
        start = time.monotonic_ns()
        report = audit_bundle(source, options={"large_audit": True})
        wall = time.monotonic_ns() - start
    receipt = meter.receipt()
    owner = meter.owner
    assert owner._large and not owner._emergency_taken and owner._cause is None
    assert receipt["accepted"] and receipt["first_cause"] is None
    assert report.run["processing_state"] == "completed"
    assert 0 < receipt["elapsed_ns"] <= wall <= 2700 * 10**9
    assert owner.remaining + owner.used == 2_400_000_000
    assert all(receipt["exclusive"][stage] > 0 for stage in (
        "assembly", "identities", "freeze", "references", "json", "markdown", "verify_json", "verify_markdown"))
    assert [j["ordinal"] for j in receipt["jobs"]] == list(range(1, receipt["plan"]["jobs"] + 1))
    assert all(j["finished"] and j["committed"] for j in receipt["jobs"])
    end = owner.used, owner._last
    raw, md = report.to_json_bytes(), report.to_markdown_bytes()
    assert receipt["bytes"] == {"json": len(raw), "markdown": len(md)}
    assert raw is report.to_json_bytes() and md is report.to_markdown_bytes()
    assert end == (owner.used, owner._last)
    assert raw == public._compact({k: public._plain(getattr(report, k)) for k in public.ROOT_MEMBERS})
    return raw, md, dict(receipt, wall_ns=wall, json_sha256=_digest(raw), markdown_sha256=_digest(md))


def _w07_delivery(case):
    with patch.object(sys, "path", [str(ROOT / "tests/contract"), *sys.path]):
        import test_h7_delivery as delivery

        original = _source(case)
        source = json.loads(original)
        raw, md, receipt = _w07_memory(source)
        assert public._compact(source) == public._compact(json.loads(original))
        _w06_plan(case, receipt["plan"])
        pair = delivery._w07_pair(case, raw, md)
        assert pair["counts"]["results"] == receipt["plan"]["slots"]
        return dict(receipt, checked=pair)


def _public_cell(case, task, directory):
    """One process, one real operation. Save both complete encodings before checking."""
    import gzip
    import os
    import test_file_equivalence as equivalence
    import test_h7_delivery as delivery
    import test_realization_profile as profile
    import test_report_determinism as determinism

    assert case in CASES and sys.platform in ("win32", "linux")
    assert task in ("memory", "api", "cli", "api-digest", "cli-digest", "repeat", "permuted")
    variant = task if task in ("repeat", "permuted") else "original"
    entry = task.split("-")[0] if variant == "original" else "memory"
    digest = task.endswith("-digest")
    original = _source(case)
    source, oracle = delivery._originals(case)
    delivery._check(case, source, oracle)
    assert json.loads(original) == source
    info = dict(case=case, task=task, seed=os.environ["PYTHONHASHSEED"], python=sys.version,
                system=sys.platform, input_sha256=_digest(original))
    # On Windows 3.11 a file refusal can fit entirely inside one monotonic tick.
    # Measure the operation at high resolution; keep the product deadline separate.
    start = time.perf_counter_ns()
    if entry == "memory":
        value = determinism._p6_w08_dossier(original, variant)
        pair = public._p6_w08_public_memory(value)
    else:
        pair = profile._p6_w08_file_pair(original, entry, digest)
    info["invocation_ns"] = time.perf_counter_ns() - start
    if pair is None:
        assert sys.platform == "win32" and entry != "memory"
        return dict(info, state="unsupported", publication="not_published",
                    refusal=["execution_failed", "failed", "not_completed", "AuditUsageError"]
                    if entry == "api" else [4, 64])
    raw, markdown = pair
    for name, data in zip(("report.json", "report.md"), pair, strict=True):
        with gzip.GzipFile(filename=str(directory / (name + ".gz")), mode="xb",
                           compresslevel=2, mtime=0) as f:
            f.write(data)
    doc = delivery._formats(raw, markdown, source)
    projected = equivalence._p6_w08_projection(doc, original, entry, digest)
    reviewed = delivery._w08_review(doc, source, oracle, markdown)
    return dict(info, state="completed", publication="memory" if entry == "memory" else "published",
                pair=[[_digest(b), len(b)] for b in pair], semantic=projected, reviewed=reviewed)


def test_p6_w08_fast_refusal_records_sub_tick_elapsed_time(monkeypatch, tmp_path):
    """Exercise the sampler with a coarse clock that never ticks during a refusal."""
    from types import SimpleNamespace

    monkeypatch.syspath_prepend(str(ROOT / "tests/contract"))
    import test_realization_profile as profile

    monkeypatch.setenv("PYTHONHASHSEED", "801")
    # Keep these synthetic inputs local to the probe; never patch a product clock.
    probe = sys.modules[__name__]
    monkeypatch.setattr(probe, "sys", SimpleNamespace(platform="win32", version=sys.version))
    elapsed = [1_000_000_000]
    clock = SimpleNamespace(monotonic_ns=lambda: 1_000_000_000, perf_counter_ns=lambda: elapsed[0])
    monkeypatch.setattr(probe, "time", clock)

    def refuse(raw, entry, digest):
        assert entry == "api" and raw == _source("H7-01")
        elapsed[0] += 221_100 if digest else 212_800
        return None

    monkeypatch.setattr(profile, "_p6_w08_file_pair", refuse)
    for task, expected in (("api", 212_800), ("api-digest", 221_100)):
        row = _public_cell("H7-01", task, tmp_path)
        assert row["invocation_ns"] == expected
        assert (row["state"], row["publication"]) == ("unsupported", "not_published")
    assert not list(tmp_path.iterdir())


def _run():
    assert sys.platform == "linux" and __debug__
    yield "calibration", _calibrate()
    raw = json.dumps(public._minimal_value(), separators=(",", ":")).encode()
    file_row, cli = _file_pair(raw, complete=True)
    yield "finite_file", {"file": file_row, "cli": cli}
    for case in CASES:
        yield case, _baseline(case)
    for family, kinds in (("SIT-M002", (None,)), ("SIT-M008", (None,)),
                          ("SIT-M014", ("canonical_assurance", "graph_witness", "tail_stage",
                                        "native_context", "inquiry_context"))):
        for kind in kinds:
            yield "isolated/" + family + "/" + (kind or "first"), _isolated(CASES[0], family, kind)


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Assertion checks are required")
    if len(sys.argv) == 5 and sys.argv[1] == "--public-cell":
        print(json.dumps(_public_cell(sys.argv[2], sys.argv[3], Path(sys.argv[4]))), flush=True)
        raise SystemExit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--memory" and sys.argv[2] in CASES:
        print(json.dumps(_w07_delivery(sys.argv[2])), flush=True)
        raise SystemExit(0)
    if (len(sys.argv) == 4 and sys.argv[1] == "--loop" and sys.argv[2] in CASES
            and sys.argv[3] in ("value", "utf8")):
        print(json.dumps(_w06_loop(*sys.argv[2:])), flush=True)
        raise SystemExit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--scope-review" and sys.argv[2] in CASES:
        for row in _scope_review(sys.argv[2]):
            print(json.dumps(row), flush=True)
        raise SystemExit(0)
    if len(sys.argv) == 3 and sys.argv[1] == "--large-audit" and sys.argv[2] in CASES:
        print(json.dumps(_w05_schedule(sys.argv[2])), flush=True)
        raise SystemExit(0)
    if sys.argv[1:] == ["--preparation"]:
        for case in CASES:
            for mode in ("value", "utf8"):
                print(json.dumps([case, mode, _preparation(case, utf8=mode == "utf8")]), flush=True)
        raise SystemExit(0)
    for label, data in _run():
        print(json.dumps({"sample": label, "data": data}, sort_keys=True), flush=True)
