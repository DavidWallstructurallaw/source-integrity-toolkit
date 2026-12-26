# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""W03: raw field reuse must preserve admission order and ledger boundaries."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

from source_integrity_toolkit.contracts.evidence import _PreparedBundle
from source_integrity_toolkit.contracts.execution import _PreparationAborted
from source_integrity_toolkit.runtime import boundary
from source_integrity_toolkit.runtime.diagnostics import _SafeDiagnostic
from source_integrity_toolkit.runtime.resources import _new_budget
from source_integrity_toolkit.validation.limits import _InputLedger
from source_integrity_toolkit.validation.structure import _shape_walk


# Reuse the independently authored W07 input and frozen-value reader.
_spec = importlib.util.spec_from_file_location(
    "w03_cases", Path(__file__).resolve().parents[1] / "integration/test_preparation_pipeline.py")
cases = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cases)


def _rejected(out, code):
    assert type(out) is _SafeDiagnostic
    assert (out.input_state, out.execution_state, out.code) == ("rejected", "rejected", code)


@pytest.mark.parametrize("mode", ("admit-value", "admit-bytes"))
def test_unselected_tail_checks_keys_then_declared_fields_before_references(mode):
    source = cases.dossier()
    tail = source["records"][-1]
    assert tail["id"] == "U-z"
    # An unselected record still needs an actor, even when the ID exists.
    tail["provenance"]["attributed_to_ref"] = "C-z"
    _rejected(cases.execute(source, mode), "endpoint_or_claim_mismatch")
    data = tail["data"]
    data["reason"] = None
    _rejected(cases.execute(source, mode), "type_or_enum_violation")
    del data["reason"]
    _rejected(cases.execute(source, mode), "missing_required_field")
    data["zz_unknown"] = True
    _rejected(cases.execute(source, mode), "type_or_enum_violation")


def test_escaped_duplicate_tail_key_is_rejected_before_shape_checks():
    source = cases.dossier()
    source["records"][-1]["data"]["zz_unknown"] = True
    raw = json.dumps(source).encode()
    marker = b'"zz_unknown": true'
    assert raw.count(marker) == 1
    duplicate = raw.replace(marker, br'"\u0072eason": "withheld", ' + marker)
    _rejected(boundary._prepare_utf8(duplicate), "duplicate_key")


def test_prefix_ids_bind_exactly_and_only_set_order_is_normalized():
    source = cases.dossier()
    cases.find(source, "C-z")["id"] = "C-a0"
    cases.find(source, "E-z")["data"]["claim_ref"] = "C-a0"
    cases.find(source, "I-z")["target_claim_refs"] = ["C-a0"]
    inquiry = cases.find(source, "I-a")
    inquiry["target_claim_refs"] = ["C-a0", "C-a"]
    inquiry["provenance"]["qualifications"] = ["z", "a", "z"]
    source["records"].reverse()
    before = copy.deepcopy(source)
    value = boundary._prepare_value(source)
    assert type(value) is _PreparedBundle and source == before
    assert cases.plain(value.captured_tree) == before
    other = copy.deepcopy(source)
    other["records"].reverse()
    cases.find(other, "I-a")["target_claim_refs"].reverse()
    raw = boundary._prepare_utf8(json.dumps(other).encode())
    assert type(raw) is _PreparedBundle
    normalized = cases.plain(value.tree)
    assert normalized == cases.plain(raw.tree)
    assert cases.find(normalized, "I-a")["provenance"]["qualifications"] == ["z", "a", "z"]
    for prepared in (value, raw):
        assert [(link.selector, link.target.identifier) for link in prepared.links
                if link.owner.identifier == "I-a" and link.selector.startswith("target_claim_refs[")] == [
                    ("target_claim_refs[0]", "C-a"), ("target_claim_refs[1]", "C-a0")]


def test_lookalike_tail_mapping_is_never_consulted():
    calls = []

    class Trap(dict):
        def touched(self, *args):
            calls.append(True)
            raise AssertionError("consulted caller-owned mapping")

        __getattribute__ = __getitem__ = __iter__ = __len__ = items = keys = touched

    source = cases.dossier()
    tail = source["records"][-1]
    tail["data"] = Trap(tail["data"])
    _rejected(boundary._prepare_value(source), "type_or_enum_violation")
    assert calls == []


def test_reusing_frozen_input_pays_each_walk_and_cannot_resume_on_shortfall():
    # Meter a real second-pass traversal. Reuse the same immutable input
    # at the exact remaining quota and one unit below it on fresh ledgers.
    prepared = boundary._prepare_value(cases.dossier())
    assert type(prepared) is _PreparedBundle
    for shortfall in (0, 1):
        budget = _new_budget()
        ledger = _InputLedger(budget, "constructed_value")
        start = budget.used
        rows = _shape_walk(prepared.tree, ledger, count=False)
        cost = budget.used - start
        assert cost >= sum(len(obj.items) for _, obj, *_ in rows) > 0
        budget.charge(budget.remaining - cost + shortfall)
        if not shortfall:
            assert _shape_walk(prepared.tree, ledger, count=False) == rows
            assert budget.remaining == 0
        with pytest.raises(_PreparationAborted) as stopped:
            _shape_walk(prepared.tree, ledger, count=False)
        assert stopped.value.limit_id == "WU9-L11" and budget.input_state == "not_completed"
        spent = budget.used
        with pytest.raises(_PreparationAborted) as retry:
            _shape_walk(prepared.tree, ledger, count=False)
        assert retry.value is stopped.value and budget.used == spent
