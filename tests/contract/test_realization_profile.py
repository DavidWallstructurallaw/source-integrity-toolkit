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
    raw = (files.ROOT / "tests/fixtures/hero" / (name + ".bundle.json")).read_bytes()
    with files.profiles._private_root({}) as held:
        if held is None:
            files._denied()
            return
        budgets = []
        factory = boundary._new_analysis_budget

        def track():
            budget = factory()
            budgets.append(budget)
            return budget

        monkeypatch.setattr(boundary, "_new_analysis_budget", track)
        with files._paths(held[0], raw) as (src, api, cmd):
            with pytest.raises(AuditAbort) as stopped:
                audit_file(str(src), str(api))
            error = stopped.value
            assert error.reason_code == "resource_limit_reached"
            assert error.publication_state == "not_published" and not api.exists()
            assert error.input_validation_state == "accepted"
            proc = files._cli(src, cmd)
            assert (proc.returncode, proc.stdout, proc.stderr) == (3, b"", b"Audit interrupted.\n")
            assert not cmd.exists()
            owner, = budgets
            assert owner._cause.limit_id in ("WU9-L11", "WU9-L12", "WU9-L13", "WU9-L14")
            record_testsuite_property("P5-hero-" + name, json.dumps({
                "used": owner.used, "limit": owner._cause.limit_id,
                "input_state": error.input_validation_state, "pair": False, "cli": 3}))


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
