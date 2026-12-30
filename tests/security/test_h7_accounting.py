# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Admission order, local conflict qualification and ledger boundaries."""
import copy
import importlib.util
import json
from pathlib import Path

import pytest

from source_integrity_toolkit.contracts.bundle import _Object
from source_integrity_toolkit.contracts.evidence import _Node, _PreparedBundle
from source_integrity_toolkit.contracts.execution import _AnalysisAborted, _PreparationAborted
from source_integrity_toolkit.runtime import boundary
from source_integrity_toolkit.runtime.diagnostics import _SafeDiagnostic
from source_integrity_toolkit.runtime.resources import _new_budget
from source_integrity_toolkit.validation import semantics
from source_integrity_toolkit.validation.limits import _InputLedger
from source_integrity_toolkit.validation.structure import _shape_walk


# Reuse the independently authored W07 input and frozen-value reader.
_spec = importlib.util.spec_from_file_location(
    "w03_cases", Path(__file__).resolve().parents[1] / "integration/test_preparation_pipeline.py")
cases = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cases)

_basis_spec = importlib.util.spec_from_file_location(
    "w04_basis", Path(__file__).resolve().parents[1] / "contract/test_analytical_basis.py")
basis = importlib.util.module_from_spec(_basis_spec)
_basis_spec.loader.exec_module(basis)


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


def _date(value):
    return {"state": "known", "precision": "date", "value": value}


def _conflict_case(with_tail):
    source = basis.dossier()
    inquiry = source["inquiries"][0]
    inquiry["dependency_dimensions"].append("analytical_method")
    inquiry["target_claim_refs"].append("claim2")
    # Reject candidates at different positions in the relation key. A
    # mismatched field must never end the scan of the remaining assertions.
    basis.contrary(source, id="B", **{"data.predicate": "same_identity_as",
        "data.dimension": None, "data.details": {"identity_level": "origin_event"}})
    basis.contrary(source, id="C", **{"data.from_ref": "origin2", "data.to_ref": "origin"})
    basis.contrary(source, id="D", **{"data.dimension": "analytical_method"})
    basis.contrary(source, id="E", **{"data.polarity": "affirmed"})
    # These exact opposing relations still need scope, lifecycle and time.
    basis.contrary(source, id="F", **{"scope.claim_refs": ["claim2"]})
    basis.contrary(source, id="G", lifecycle_state="withdrawn", lifecycle_basis_ref_ids=["support"])
    basis.contrary(source, id="H", **{"scope.effective_window": {
        "start": _date("2024-01-01"), "end": _date("2024-12-31")}})
    if with_tail:
        basis.contrary(source, id="zz-denial")
        source["assertions"].append(basis.cases.assertion("zz-dispute", "assessment", {
            "assessment_kind": "conflict", "subject_refs": ["E", "A"],
            "details": {"conflict_kind": "scope_dispute", "resolution_state": "unresolved",
                        "resolution_evaluation_ref": None, "scope_note": "A and E only."}}))
    return source


def _timed_context(**scope):
    requested = _Node("TimeValue", _Object(tuple(sorted(_date("2025-01-01").items()))))
    return basis.context(temporal_basis="time_specific", requested_time=requested, **scope)


@pytest.mark.parametrize("with_tail", (False, True))
def test_conflicts_retain_only_applicable_late_sources_in_either_order(with_tail):
    source = _conflict_case(with_tail)
    expected = ("zz-denial", "zz-dispute") if with_tail else ()
    for mode in ("value", "utf8"):
        snapshot = (basis.prepared(source) if mode == "value" else
                    boundary._prepare_utf8(json.dumps(source).encode()))
        assert type(snapshot) is _PreparedBundle
        owner, job = basis.analysis_context()
        start = owner.used
        result = semantics._qualify_conflicts(snapshot, "A", _timed_context(), job)
        assert result.state == ("unmet" if with_tail else "met")
        assert result.reason_codes == (("premise_disputed", "time_applicability_unknown") if with_tail else ())
        assert tuple(ref.record_id for ref in result.support_refs) == expected
        assert owner.used - start == job.used > 0
        source["assertions"].reverse()


def test_late_conflict_requires_full_payment_and_cannot_resume_after_shortfall():
    snapshot = basis.prepared(_conflict_case(True))
    context = _timed_context()
    owner, job = basis.analysis_context()
    complete = semantics._qualify_conflicts(snapshot, "A", context, job)
    cost = job.used
    assert cost > 0 and len(complete.support_refs) == 2
    for shortfall in (0, 1):
        owner, job = basis.analysis_context()
        start = owner.used
        job.charge(1_000_000 - cost + shortfall)
        if not shortfall:
            exact = semantics._qualify_conflicts(snapshot, "A", context, job)
            assert exact is not complete and exact.context is context
            assert (exact.state, exact.reason_codes) == (complete.state, complete.reason_codes)
            assert tuple(ref.record_id for ref in exact.support_refs) == ("zz-denial", "zz-dispute")
            assert owner.used - start == job.used == 1_000_000
        with pytest.raises(_AnalysisAborted) as stopped:
            semantics._qualify_conflicts(snapshot, "A", context, job)
        assert stopped.value.limit_id == "WU9-L11" and owner._stop_kind == "job"
        spent = (owner.used, job.used)
        with pytest.raises(_AnalysisAborted) as retry:
            semantics._qualify_conflicts(snapshot, "A", context, job)
        assert retry.value is stopped.value and (owner.used, job.used) == spent


def test_identity_rechecks_target_only_alias_and_withdrawal_basis_per_claim():
    source = basis.dossier()
    source["inquiries"][0]["target_claim_refs"].append("claim2")
    missing = copy.deepcopy(basis.named(source, "support"))
    missing.update(id="missing", reference_kind="external_locator", availability="withheld",
                   excerpt=None, locator="https://fictional.invalid/status")
    source["evidence_references"].append(missing)
    for name, claim, ref in (("early", "claim", "support"), ("zz-alias", "claim2", "missing")):
        alias = basis.cases.relation("same_identity_as")
        alias.update(id=name, lifecycle_state="withdrawn", lifecycle_basis_ref_ids=[ref])
        alias["scope"]["claim_refs"] = [claim]
        source["assertions"].append(alias)
    snapshot = basis.prepared(source)
    owner, job = basis.analysis_context()
    # Only the alias target is queried. A withdrawal with no inspectable
    # basis cannot erase it, even in a view asking about other predicates.
    for claim in ("claim", "claim2", "claim"):
        context = basis.context(claim_refs=(claim,), subject_refs=("artifact2",))
        start = owner.used
        result = semantics._qualify_identity(snapshot, context.subject_refs, context, job)
        assert owner.used > start and result.context is context and result.source.record_id == "artifact2"
        if claim == "claim2":
            assert result.state == "unmet"
            assert result.reason_codes == ("identity_unresolved", "documentary_basis_incomplete")
            assert tuple(r.record_id for r in result.support_refs) == ("zz-alias",)
        else:
            assert (result.state, result.reason_codes, result.support_refs) == ("met", (), ())


def test_coverage_rechecks_late_outgoing_branch_from_an_unqueried_member_per_claim():
    source = basis.coverage_dossier()
    source["inquiries"][0]["target_claim_refs"].append("claim2")
    scope = basis.named(source, "coverage")["scope"]
    scope.update(claim_refs=["claim", "claim2"], effective_window={
        "start": _date("2024-01-01"), "end": _date("2026-01-01")})
    third = copy.deepcopy(basis.named(source, "origin2"))
    third["id"] = third["data"]["event_key"] = "origin3"
    source["records"].append(third)
    for name in ("incoming", "denied", "expired", "withdrawn", "zz-outgoing"):
        edge = copy.deepcopy(basis.named(source, "A"))
        edge["id"] = name
        edge["data"].update(from_ref="origin2", to_ref="origin3")
        edge["scope"]["effective_window"] = copy.deepcopy(scope["effective_window"])
        source["assertions"].append(edge)
    basis.named(source, "incoming")["data"].update(from_ref="origin3", to_ref="origin2")
    basis.named(source, "denied")["data"]["polarity"] = "denied"
    basis.named(source, "expired")["scope"]["effective_window"]["end"] = _date("2024-12-31")
    basis.named(source, "withdrawn").update(lifecycle_state="withdrawn", lifecycle_basis_ref_ids=["support"])
    basis.named(source, "zz-outgoing")["scope"]["claim_refs"] = ["claim2"]
    snapshot = basis.prepared(source)
    owner, job = basis.analysis_context()
    for claim in ("claim2", "claim", "claim2"):
        context = _timed_context(claim_refs=(claim,), subject_refs=("origin",))
        start = owner.used
        result, = semantics._qualify_coverage(snapshot, ("coverage",), context, job)
        assert owner.used > start and result.context is context
        assert result.coverage is basis.source_entity(snapshot, "coverage")
        assert basis.source_ids(result.support_refs) == {"support"}
        assert result.state == ("unmet" if claim == "claim2" else "met")
        assert result.reason_codes == (("upstream_coverage_incomplete",) if claim == "claim2" else ())


def test_enumerating_an_unresolved_edge_target_does_not_close_coverage():
    source = basis.coverage_dossier()
    basis.named(source, "unresolved")["data"]["expected_kinds"] = ["origin_event"]
    coverage = basis.named(source, "coverage")["data"]
    coverage["subject_refs"] = ["origin"]
    for target in ("unresolved", "origin2"):
        basis.named(source, "A")["data"]["to_ref"] = target
        coverage["details"]["member_refs"] = ["origin", target]
        result, _, _ = basis.coverage_check(source, subject_refs=("origin",))
        assert result.state == ("unmet" if target == "unresolved" else "met")
        assert result.reason_codes == (("upstream_coverage_incomplete",) if target == "unresolved" else ())


def _offline():
    from source_integrity_toolkit.runtime import resources

    owner = resources._new_analysis_budget()
    owner.request_large_audit()
    return owner


def test_large_audit_requires_a_trusted_invocation_before_acceptance(monkeypatch):
    from source_integrity_toolkit.runtime import resources

    now = 37
    monkeypatch.setattr(resources, "monotonic_ns", lambda: now)
    owner = _offline()
    assert owner.used + owner.remaining == 10_000_000
    owner.charge(owner.remaining)
    with pytest.raises(_AnalysisAborted) as stopped:
        owner.charge(1)
    assert stopped.value.limit_id == "WU9-L11" and owner.input_state == "not_completed"
    assert owner.take_emergency() is stopped.value
    with pytest.raises(RuntimeError):
        owner.take_emergency()

    owner = _offline()
    now += 60_000_000_001
    with pytest.raises(_AnalysisAborted) as expired:
        owner.record_input_acceptance()
    assert expired.value.limit_id == "WU9-L12" and owner.input_state == "not_completed"

    owner = resources._new_analysis_budget()
    owner.record_input_acceptance()
    with pytest.raises(_AnalysisAborted):
        owner.request_large_audit()
    assert owner._stop_kind == "failure"


@pytest.mark.parametrize("family,ceiling", [
    ("SIT-M008", 1_000_000), ("SIT-M010", 1_000_000),
    ("SIT-M014", 1_650_000), ("SIT-M015", 7_600_000)])
def test_large_audit_family_caps_are_prospective_and_not_transferable(family, ceiling):
    owner = _offline()
    owner.record_input_acceptance()
    original = owner.used
    job = owner.start_job(family)
    job.charge(ceiling - 1)
    job.charge(1)
    assert job.used == ceiling and owner.used == original + 5 + ceiling
    with pytest.raises(_AnalysisAborted) as first:
        owner.finish_job(job)
    assert job.used == ceiling and first.value.limit_id == "WU9-L11" and owner._stop_kind == "job"
    finalizer = owner.begin_finalization()
    with pytest.raises(_AnalysisAborted) as second:
        finalizer.charge(owner.remaining + 1)
    assert first.value is second.value and owner._finalization_blocked


def test_large_audit_uses_one_start_one_reserve_and_separate_limits(monkeypatch):
    from source_integrity_toolkit.runtime import resources

    now = 57
    monkeypatch.setattr(resources, "monotonic_ns", lambda: now)
    owner = _offline()
    now += 59_000_000_000
    owner.charge(500)
    before = owner.used
    owner.record_input_acceptance()
    assert owner.used == before and owner.remaining + before == 260_000_000
    owner.check_schedule(352)
    held = owner.start_job("SIT-M008")
    owner.retain_cells(5375)
    owner.retain_cells(1)
    owner.finish_job(held)
    owner.charge(owner.remaining)
    with pytest.raises(_AnalysisAborted):
        owner.charge(1)
    assert owner.used == 260_000_000 and owner._stop_kind == "global"

    owner = _offline()
    started = now
    now += 59_000_000_000
    owner.record_input_acceptance()
    now = started + 2_700_000_000_000 - 1
    port = owner.begin_report_encoding(owner.begin_finalization())
    port.check()
    now += 1
    port.charge(0)
    now += 1
    with pytest.raises(_AnalysisAborted) as expired:
        port.charge(1)
    assert expired.value.limit_id == "WU9-L12"
    assert owner._start == started and owner._stop_kind == "time"

    owner = _offline()
    owner.record_input_acceptance()
    port = owner.begin_report_encoding(owner.begin_finalization())
    assert owner.used + owner.remaining == 2_400_000_000
    port.charge(owner.remaining - 1)
    port.charge(1)
    with pytest.raises(_AnalysisAborted) as exhausted:
        port.charge(1)
    assert owner.used == 2_400_000_000 and exhausted.value.limit_id == "WU9-L11"


def test_large_profile_bounds_retained_cells_jobs_and_cancellation():
    from source_integrity_toolkit.contracts.execution import _AuditCancelled

    for call in (lambda o: o.check_schedule(353), lambda o: o.retain_cells(5377)):
        owner = _offline()
        owner.record_input_acceptance()
        owner.start_job("SIT-M008")
        with pytest.raises(_AnalysisAborted) as error:
            call(owner)
        assert error.value.limit_id == "WU9-L11" and owner._held_cells == 0
    owner = _offline()
    owner.record_input_acceptance()
    job = owner.start_job("SIT-M015")
    with pytest.raises(_AuditCancelled) as first:
        owner.cancel()
    with pytest.raises(_AuditCancelled) as later:
        job.charge(1)
    assert later.value is first.value and job.used == 0


@pytest.mark.parametrize("kind", ["json", "markdown"])
def test_large_profile_still_refuses_extra_bytes_and_witness_members(kind):
    from source_integrity_toolkit.contracts.execution import _ReportAborted

    owner = _offline()
    owner.record_input_acceptance()
    port = owner.begin_report_encoding(owner.begin_finalization())
    port.charge_output("json", 67_108_864)
    port.charge_output("markdown", 83_886_079)
    port.charge_output("markdown", 1)
    with pytest.raises(_ReportAborted) as stopped:
        port.charge_output(kind, 1)
    assert stopped.value.limit_id == "WU9-L14"
    owner = _offline()
    owner.record_input_acceptance()
    port = owner.begin_report_encoding(owner.begin_finalization())
    port.reserve_report_witness(20_000, 100_000)
    with pytest.raises(_AnalysisAborted) as stopped:
        port.reserve_report_witness(0, 1)
    assert stopped.value.limit_id == "WU9-L13"


def _case_channel():
    spec = importlib.util.spec_from_file_location(
        "w06_route_inputs", Path(__file__).resolve().parents[1] / "unit/test_correction_routes.py")
    route = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(route)
    source = route.small()
    pool = route.h.cases.pool()
    for name, time in (("submission", "12:10:00"), ("change", "13:00:00")):
        row = route.h.cases.by_id(pool, name)
        row["data"]["occurred_at"] = route.known("2026-01-10T" + time + "Z")
        source["records"].append(route.supplied(row))
    source["inquiries"][0]["as_of"] = route.known("2026-01-10T14:00:00Z")
    return source, route


def _routes(source):
    owner = _offline()
    prepared = boundary._admit(source, supplied_utf8=False, budget=owner)
    plan = boundary._plan_analysis(prepared, owner)
    owner.record_input_acceptance()
    executed = {}
    for spec in plan.jobs:
        if spec.operation_key[0] != "route":
            continue
        assert spec.operation_key not in executed
        port = owner.start_job(spec.family)
        boundary._execute_job(prepared, spec, owner.witnesses, port)
        owner.finish_job(port)
        declared, authorized, disclosure = port._committed[0]
        assert all(row.execution_state == "completed" for row in (declared, authorized, disclosure))
        assert declared.ref.scope is authorized.ref.scope is disclosure.ref.scope
        executed[spec.operation_key] = (declared, authorized)
    return executed


@pytest.mark.parametrize("policy", ("expired", "later", "omitted"))
def test_window_controls_at_change_request_and_unbound_inquiry(policy):
    source, route = _case_channel()
    grant = route.h.cases.by_id(source, "grant")["data"]["details"]
    if policy == "expired":
        grant["valid_window"]["end"] = route.known("2026-01-10T12:59:59Z")
    elif policy == "later":
        grant["valid_window"]["start"] = route.known("2026-01-10T13:00:01Z")
    else:
        grant["target_refs"] = ["claim2"]
    for event, clock, allows in (("change", "13:00:00", False), ("submission", "12:10:00", policy == "expired"),
                                  (None, "14:00:00", policy == "later")):
        (declared, authorized), = _routes(source).values()
        assert declared.result_state == "available" and len(declared.value.witness_refs) == 1
        scope = authorized.ref.scope
        assert scope.operation_anchor == (("amend", event) if event else ("amend",))
        assert dict(scope.requested_time.fields.items) == route.known("2026-01-10T" + clock + "Z")
        if allows:
            assert authorized.result_state == "available" and len(authorized.value.witness_refs) == 1
        else:
            assert authorized.result_state == "unavailable" and authorized.value is None
            assert "authority_inapplicable" in {r.code for r in authorized.reason_refs}
        source["records"] = [r for r in source["records"] if r["id"] != event]


@pytest.mark.parametrize("mode", ("unknown", "date", "future"))
def test_event_precision_and_cutoff_never_borrow_inquiry_authority(mode):
    source, route = _case_channel()
    at = {"unknown": route.h.cases.unknown(), "date": _date("2026-01-10"),
          "future": route.known("2026-01-10T14:00:00.001Z")}[mode]
    route.h.cases.by_id(source, "change")["data"]["occurred_at"] = at
    (declared, authorized), = _routes(source).values()
    assert dict(declared.ref.scope.requested_time.fields.items) == at
    assert declared.ref.scope.operation_anchor == ("amend", "change")
    assert authorized.value is None and authorized.result_state == "unavailable"
    assert "time_applicability_unknown" in {reason.code for reason in authorized.reason_refs}
    assert not any(check.check_id == "PC10" and check.state == "met" for check in authorized.check_refs)


def test_only_a_bound_case_extends_the_route_within_its_system_and_channel():
    source, route = _case_channel()
    lookup = route.h.cases.by_id
    inquiry = source["inquiries"][0]
    channel = lookup(source, "channel")["data"]
    request = lookup(source, "submission")["data"]
    channel["target_refs"] += ["model", "model2"]
    request["target_refs"].append("model")
    inquiry["boundary"]["system_refs"] = ["model", "model2"]
    route.channel(source, "other", ("model",))
    primary = ("route", "channel", "claim", "amend")
    extension = ("route", "channel", "model", "amend")
    routes = _routes(source)
    assert set(routes) == {primary, extension}
    assert routes[extension][0].ref.scope.operation_anchor == ("amend", "submission")
    assert routes[extension][1].value is None
    inquiry["boundary"]["system_refs"].remove("model")
    assert set(_routes(source)) == {primary}
    inquiry["boundary"]["system_refs"].append("model")
    channel["declared_action_types"].append("withdraw")
    assert set(_routes(source)) == {primary, ("route", "channel", "claim", "withdraw")}
    channel["declared_action_types"] = ["amend"]
    source["records"] = [r for r in source["records"] if r["id"] != "change"]
    request["target_refs"] = ["model"]
    routes = _routes(source)
    assert set(routes) == {primary} and routes[primary][0].ref.scope.operation_anchor == ("amend",)


def test_equal_and_distinct_occurrences_have_separate_results_and_stable_keys():
    source, route = _case_channel()
    lookup = route.h.cases.by_id
    for identifier, at in (("repeat", "13:00:00"), ("earlier", "12:30:00")):
        change = copy.deepcopy(lookup(source, "change"))
        change["id"] = identifier
        change["data"]["occurred_at"] = route.known("2026-01-10T" + at + "Z")
        source["records"].append(change)
    lookup(source, "grant")["data"]["details"]["valid_window"]["end"] = route.known("2026-01-10T12:59:59Z")
    primary = ("route", "channel", "claim", "amend")
    for unused in range(2):
        owner = _offline()
        prepared = boundary._admit(source, supplied_utf8=False, budget=owner)
        plan = boundary._plan_analysis(prepared, owner)
        owner.record_input_acceptance()
        outcome, port = boundary._complete_analysis(prepared, plan, owner)
        assert outcome.execution_state == "completed" and owner._cause is None
        jobs = [job.job for job in outcome.jobs if job.job.family == "SIT-M011"]
        assert [job.operation_key for job in jobs] == [primary, primary + ("earlier",), primary + ("repeat",)]
        rows = [r for r in outcome.results if r.ref.field_key == "applicable_authorized_route_witnesses"]
        assert len(rows) == 3 and len({row.ref._key() for row in rows}) == 3
        for row in rows:
            action, event = row.ref.scope.operation_anchor
            assert action == "amend"
            assert (event, "data.occurred_at") in {(b.source.identifier, b.source.selector) for b in row.basis_refs}
            assert dict(row.ref.scope.requested_time.fields.items) == lookup(source, event)["data"]["occurred_at"]
            assert (row.result_state == "available") == (event == "earlier")
        source["records"].reverse()


def test_undated_occurrences_share_only_the_declaration_and_keep_all_sources():
    source, route = _case_channel()
    change = route.h.cases.by_id(source, "change")
    change["data"]["occurred_at"] = route.h.cases.unknown()
    again = copy.deepcopy(change)
    again["id"] = "repeat"
    again["data"]["occurred_at"]["reason"] = "A different missing date."
    source["records"].append(again)
    (declared, authorized), = _routes(source).values()
    assert declared.value.witness_refs and declared.ref.scope.temporal_basis == "snapshot_structural"
    assert declared.ref.scope.requested_time is None
    assert declared.ref.scope.operation_anchor == ("amend", "change", "repeat")
    assert authorized.result_state == "unavailable" and authorized.value is None
    assert {"time_applicability_unknown", "authority_unestablished"} <= {r.code for r in authorized.reason_refs}
    assert {b.source.identifier for b in authorized.basis_refs if b.source.selector == "data.occurred_at"} == {
        "change", "repeat"}
    known = copy.deepcopy(change)
    known["id"] = "timed"
    known["data"]["occurred_at"] = route.known()
    source["records"].insert(0, known)
    questions = {r.ref.scope.operation_anchor: r for _, r in _routes(source).values()}
    assert set(questions) == {("amend", "timed"), ("amend", "change", "repeat")}
    assert questions["amend", "timed"].value.witness_refs
    assert questions["amend", "change", "repeat"].value is None
