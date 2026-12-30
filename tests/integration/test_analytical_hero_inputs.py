# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""W14 intact hero executions, bounded stops and independently frozen inventory.

The original logical oracles assume completion of each required operation. A
whole-invocation stop cannot certify their later fields. A test-only observer
checks actual completed atomic inventory before any stop; it never supplies
answers, changes limits, resumes a job or returns those cells to a caller.
"""
import copy
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HEROES = ('H7-01', 'H7-V01', 'H7-V02', 'H7-V03')


def _hero_expectation(case):
    oracle = json.loads((ROOT / 'tests/golden' / (case + '.logical.json')).read_bytes())
    fields = {name.split('.', 1)[1]: value for name, value in
              oracle['selected_field_expectations'].items() if name.startswith('SIT-M001.')}
    artifacts = oracle['populations']['source_artifacts']
    seeds = oracle['populations']['source_contributions']
    members = {
        'nominal_seed_artifact_record_count': artifacts,
        'unresolved_seed_artifact_reference_count': [],
        'seed_evidence_item_count': seeds,
        'claim_artifact_record_count': artifacts,
        'claim_unassigned_seed_artifact_record_count': [],
    }
    return {'case': case, 'fields': fields, 'members': members,
            'inquiry': 'H7-I1', 'claim': 'H7-C1'}


def _hero_analysis(raw, expected, mode):
    """Shared test harness also transmitted as test code to the clean runtime.

    Record the first rejected *actual* charge and prove its fixed inequality.
    Ordinary charge/commit methods execute unchanged. Real monotonic time stays
    enabled, including honest deadline interruption on a slow machine.
    """
    from source_integrity_toolkit.runtime import boundary, resources
    from source_integrity_toolkit.runtime.diagnostics import _AnalyticalDiagnostic
    from source_integrity_toolkit.contracts.execution import _AnalysisAborted
    from source_integrity_toolkit.contracts.report import _AnalyticalOutcome
    source = json.loads(raw)
    before = copy.deepcopy(source)
    budgets, committed, rejected, final_rejected = [], [], [], []
    factory, commit, charge = (boundary._new_analysis_budget, boundary._commit_job,
                               resources._AnalysisBudget.charge)
    final_charge = resources._AnalysisBudget._finalization_charge
    execute, finish = boundary._execute_job, resources._AnalysisBudget.finish_job
    jobs, finished = [], []

    def observe_execute(prepared, spec, ledger, job):
        jobs.append(spec.family)
        return execute(prepared, spec, ledger, job)

    def observe_finish(owner, job):
        finish(owner, job)
        finished.append(job.used)

    def new_budget():
        owner = factory()
        budgets.append(owner)
        return owner

    def observe_commit(port, results, findings, witnesses):
        result = commit(port, results, findings, witnesses)
        committed.extend(results)
        return result

    def observe_charge(owner, units):
        before_used = owner.used
        before_job = None if owner._job is None else owner._job.used
        first = owner._cause is None
        try:
            return charge(owner, units)
        except _AnalysisAborted:
            if first:
                rejected.append({'used_before': before_used, 'job_before': before_job,
                                 'requested': units, 'kind': owner._stop_kind,
                                 'elapsed_ns': owner._last - owner._start})
            raise

    def observe_final_charge(owner, port, units):
        before_used = owner.used
        unblocked = not owner._finalization_blocked
        try:
            return final_charge(owner, port, units)
        except _AnalysisAborted:
            if unblocked:
                final_rejected.append({'used_before': before_used, 'requested': units,
                                       'elapsed_ns': owner._last - owner._start})
            raise

    boundary._new_analysis_budget = new_budget
    boundary._execute_job = observe_execute
    resources._AnalysisBudget.finish_job = observe_finish
    boundary._commit_job = observe_commit
    resources._AnalysisBudget.charge = observe_charge
    resources._AnalysisBudget._finalization_charge = observe_final_charge
    try:
        result = (boundary._analyze_value(source) if mode == 'value' else
                  boundary._analyze_utf8(raw))
    finally:
        boundary._new_analysis_budget = factory
        boundary._execute_job = execute
        resources._AnalysisBudget.finish_job = finish
        boundary._commit_job = commit
        resources._AnalysisBudget.charge = charge
        resources._AnalysisBudget._finalization_charge = final_charge
    assert source == before
    assert len(budgets) == 1
    owner = budgets[0]
    assert resources._WORK_LIMIT == 10_000_000
    assert resources._JOB_WORK_LIMIT == 1_000_000
    assert resources._DEADLINE_NS == 60_000_000_000
    assert 1024 < owner.used <= 10_000_000
    assert result.input_state == 'accepted'
    assert result.execution_state in ('completed', 'interrupted')
    checked = []
    origins, members = {}, {}
    acquisition = {}
    for row in committed:
        if row.ref.diagnostic_id in ('SIT-M004', 'SIT-M005') and row.ref.scope.dependency_dimension == 'acquisition':
            field = row.ref.field_key
            assert row.ref.scope.inquiry_ref.identifier == expected['inquiry']
            assert [r.identifier for r in row.ref.scope.claim_refs] == [expected['claim']]
            assert row.execution_state == 'completed' and row.result_state == 'available'
            if field == 'per_seed_origin_memberships':
                acquisition[field] = {item.member_ref.identifier: [r.identifier for r in item.origin_refs]
                                      for item in row.value.memberships}
            elif field in ('documentary_origin_resolution_fraction', 'single_origin_contribution_hhi'):
                acquisition[field] = {'numerator': row.value.numerator, 'denominator': row.value.denominator}
        if row.ref.diagnostic_id == 'SIT-M002' and row.ref.scope.dependency_dimension == 'acquisition':
            field = row.ref.field_key
            assert field not in origins
            assert row.execution_state == 'completed' and row.result_state == 'available'
            assert row.ref.scope.inquiry_ref.identifier == expected['inquiry']
            assert [r.identifier for r in row.ref.scope.claim_refs] == [expected['claim']]
            if field == 'origin_boundary_disclosures':
                origins[field] = [item.source.identifier for item in row.value.records]
            else:
                origins[field] = row.value.value
                members[field] = [r.identifier for r in row.value.population.member_refs]
        if row.ref.diagnostic_id != 'SIT-M001':
            continue
        field = row.ref.field_key
        oracle = expected['fields'][field]
        assert row.execution_state == oracle['execution_state'] == 'completed'
        assert row.result_state == oracle['result_state'] == 'available'
        assert row.value.value == oracle['value']
        assert [ref.identifier for ref in row.value.population.member_refs] == expected['members'][field]
        assert row.ref.scope.inquiry_ref.identifier == expected['inquiry']
        claims = [ref.identifier for ref in row.ref.scope.claim_refs]
        assert claims == ([expected['claim']] if field in
                          ('seed_evidence_item_count', 'claim_artifact_record_count') else [])
        assert row.basis_refs and row.witness_refs and row.interpretation_limit
        assert {check.check_id: check.state for check in row.check_refs} == {
            'PC01': 'met', 'PC02': 'met', 'PC03': 'met', 'PC24': 'met'}
        assert not row.reason_refs
        checked.append(field)
    if type(result) is _AnalyticalDiagnostic:
        assert result.execution_state == 'interrupted' and result.code == 'resource_limit_reached'
        assert result.qualifications == (owner._cause.limit_id,)
        assert result.location is None
        assert not hasattr(result, 'results') and not hasattr(result, 'prepared')
        assert owner._stop_kind in ('global', 'job', 'time')
        if owner._stop_kind == 'global':
            assert rejected and rejected[0]['kind'] == 'global'
            assert rejected[0]['requested'] > 10_000_000 - rejected[0]['used_before']
            # The fixed work stop happens after the first completed owner.
            assert set(checked) == set(expected['fields'])
        elif owner._stop_kind == 'job':
            assert rejected and rejected[0]['kind'] == 'job'
            assert rejected[0]['requested'] > 1_000_000 - rejected[0]['job_before']
            assert owner._finalization_blocked
            assert (final_rejected and final_rejected[0]['requested'] >
                    10_000_000 - final_rejected[0]['used_before']) or (
                        owner._last - owner._start > 60_000_000_000)
            assert set(checked) == set(expected['fields'])
        else:
            assert owner._last - owner._start > 60_000_000_000
    else:
        assert type(result) is _AnalyticalOutcome
        assert set(checked) == set(expected['fields'])
        for row in result.results:
            if row.execution_state != 'completed':
                assert row.result_state == 'not_evaluated' and row.value is None
            elif row.result_state == 'available':
                assert next(c.state for c in row.check_refs if c.check_id == 'PC24') == 'met'
    return {'case': expected['case'], 'mode': mode, 'input_state': result.input_state,
            'execution_state': result.execution_state, 'delivery_type': type(result).__name__,
            'used': owner.used, 'stop_kind': owner._stop_kind,
            'limit': None if owner._cause is None else owner._cause.limit_id,
            'first_rejected_charge': rejected[:1], 'finalization_rejected_charge': final_rejected[:1],
            'completed_inventory_fields': sorted(checked),
            'jobs': jobs, 'finished': len(finished), 'finished_units': finished,
            'origins': origins, 'members': members, 'acquisition': acquisition,
            'delivered_result_count': len(result.results) if type(result) is _AnalyticalOutcome else 0,
            'input_unchanged': source == before}


@pytest.mark.parametrize('case', HEROES)
@pytest.mark.parametrize('mode', ('value', 'utf8'))
def test_original_hero_actual_analysis_preserves_fixed_limits_and_atomic_oracle(case, mode):
    path = ROOT / 'tests/fixtures/hero' / (case + '.bundle.json')
    raw = path.read_bytes()
    before = hashlib.sha256(raw).hexdigest()
    observed = _hero_analysis(raw, _hero_expectation(case), mode)
    assert observed['input_unchanged']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == before
    _p6_check_original_stops(observed)


def _p6_check_original_stops(row):
    """Actual W04 prefix; read the oracle only in the parent, outside the audited child."""
    case = row['case']
    oracle = json.loads((ROOT / 'tests/golden' / (case + '.logical.json')).read_bytes())
    expected = {k.split('.')[1]: v['value'] for k, v in oracle['selected_field_expectations'].items()
                if k.startswith('SIT-M002.')}
    assert row['origins'] == expected
    ids = [i['origin_ref'] for i in oracle['origin_incidences']]
    assert row['members'] == {'reached_origin_record_count': ids,
                              'documentary_origin_boundary_record_count': ids}
    prefix = (['SIT-M001'] + ['SIT-M002'] * 5 + ['SIT-M003'] * 5 +
              ['SIT-M004'] * 5 + ['SIT-M005'] * 5)
    ordinal = {'H7-01': (18, 17), 'H7-V01': (19, 18), 'H7-V02': (15, 14),
               'H7-V03': (16, 15)}[case][('value', 'utf8').index(row['mode'])]
    # Include unassigned seeds and multiple parents. Only completed M005
    # acquisition jobs contribute an HHI, never a projected or resumed value.
    fields = oracle['selected_field_expectations']
    acquisition = {
        'per_seed_origin_memberships': {
            seed: [i['origin_ref'] for i in oracle['origin_incidences'] if seed in i['member_refs']]
            for seed in oracle['populations']['source_contributions']},
        'documentary_origin_resolution_fraction': fields['SIT-M004.documentary_origin_resolution_fraction']['value']}
    if ordinal > 17:
        acquisition['single_origin_contribution_hhi'] = fields['SIT-M005.single_origin_contribution_hhi']['value']
    assert row['acquisition'] == acquisition
    assert row['jobs'] == prefix[:ordinal]
    assert row['finished'] == len(row['finished_units']) == ordinal - 1
    assert all(0 < n <= 1_000_000 for n in row['finished_units'])
    assert row['input_state'] == 'accepted' and row['input_unchanged']
    assert row['execution_state'] == 'interrupted' and row['delivery_type'] == '_AnalyticalDiagnostic'
    assert row['limit'] == 'WU9-L11'
    assert row['delivered_result_count'] == 0 and len(set(row['completed_inventory_fields'])) == 5
    first, = row['first_rejected_charge']
    assert 0 <= first['elapsed_ns'] <= 60_000_000_000
    assert 0 < first['job_before'] <= 1_000_000
    assert first['kind'] == row['stop_kind'] == 'global'
    assert row['used'] == first['used_before'] and not row['finalization_rejected_charge']
    assert 0 <= 10_000_000 - row['used'] < first['requested'] <= 1_000_000 - first['job_before']
