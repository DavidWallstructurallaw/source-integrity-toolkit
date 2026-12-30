# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""File capture shares the invocation reserve, deadline and global work."""

import pytest

from source_integrity_toolkit import AuditAbort, AuditCancelled
from source_integrity_toolkit.contracts.execution import _AnalysisAborted
from source_integrity_toolkit.runtime import boundary, diagnostics, resources


def test_global_charges_and_emergency_are_not_renewed():
    budget = resources._new_analysis_budget()
    assert (budget.used, budget.remaining) == (1024, 9_998_976)
    port = resources._CapturePort(budget)
    budget.charge(9_998_973)
    port.before(acquire=True)
    assert budget.remaining == 1
    port.before()
    assert budget.remaining == 0
    with pytest.raises(_AnalysisAborted) as stopped:
        port.before()
    assert stopped.value.limit_id == "WU9-L11"
    assert budget.take_emergency() is stopped.value
    with pytest.raises(RuntimeError):
        budget.take_emergency()
    with pytest.raises(_AnalysisAborted) as same:
        port.charge(0)
    assert same.value is stopped.value
    assert budget.used == 10_000_000


def test_size_counts_accumulated_bytes_not_size_observations():
    budget = resources._new_analysis_budget()
    port = resources._CapturePort(budget)
    port.expect(16_777_216)
    port.received(16_777_215)
    port.received(1)
    port.received(0)
    with pytest.raises(_AnalysisAborted) as stopped:
        port.received(1)
    assert stopped.value.limit_id == "WU9-L01"
    error = diagnostics._file_abort(stopped.value, "not_published")
    assert (error.processing_state, error.reason_code) == ("interrupted", "resource_limit_reached")
    assert error.input_validation_state == "not_completed"
    assert port._captured == 16_777_216


def test_time_limit_before_and_after_native_operations(monkeypatch):
    now = 17
    monkeypatch.setattr(resources, "monotonic_ns", lambda: now)
    budget = resources._new_analysis_budget()
    now += 59_999_999_999
    port = resources._CapturePort(budget)
    port.before()
    now += 1
    port.check()
    now += 1
    with pytest.raises(_AnalysisAborted) as stopped:
        port.check()
    assert stopped.value.limit_id == "WU9-L12"
    with pytest.raises(_AnalysisAborted) as same:
        port.fail()
    assert same.value is stopped.value


@pytest.mark.parametrize("fault,expected", [(KeyboardInterrupt, AuditCancelled), (OSError, AuditAbort)])
def test_entry_stop_has_no_native_payload(monkeypatch, fault, expected):
    def clock():
        raise fault("private path")

    monkeypatch.setattr(resources, "monotonic_ns", clock)
    with pytest.raises(expected) as stopped:
        boundary._begin_file("/input", "/output")
    error = stopped.value
    assert error.input_validation_state == "not_completed"
    assert error.publication_state == "not_published"
    assert error.__context__ is error.__cause__ is None
    assert "private" not in str(error) + repr(error)


@pytest.mark.parametrize("first", ["cancel", "time", "global"])
def test_p6_large_delivery_first_stop_survives_other_limits(monkeypatch, first):
    from source_integrity_toolkit.contracts.execution import _AuditCancelled

    now = 123
    monkeypatch.setattr(resources, "monotonic_ns", lambda: now)
    owner = resources._new_analysis_budget()
    owner.request_large_audit()
    owner.record_input_acceptance()
    port = owner.begin_report_encoding(owner.begin_finalization())
    port.charge(owner.remaining - 1)
    now += 2_700_000_000_000
    port.charge(1)
    assert owner.used == 2_400_000_000 and owner.remaining == 0
    if first == "time":
        now += 1
    exception = _AuditCancelled if first == "cancel" else _AnalysisAborted
    with pytest.raises(exception) as stop:
        if first == "cancel":
            owner.cancel()
        else:
            port.charge(1)
    if first != "cancel":
        assert stop.value.limit_id == {"time": "WU9-L12", "global": "WU9-L11"}[first]
    now += 1
    for retry in (owner.cancel, port.check, lambda: port.charge(1)):
        with pytest.raises(exception) as again:
            retry()
        assert again.value is stop.value and owner._stop_kind == first
        assert owner.used == 2_400_000_000 and owner.remaining == 0
