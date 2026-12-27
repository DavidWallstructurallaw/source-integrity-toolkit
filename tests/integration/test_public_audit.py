# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""W08 real public memory composition, retaining W07 private regression.

The finite dossier below is independently authored from the bundle contract.
Its empty seed/dimension populations have literal expectations, not snapshots
generated from the new implementation. Exact formatting is checked independently
against its frozen logical document; the larger W02 reference retains its
original independent goldens and its real same-invocation budget outcome.
"""
import copy
import hashlib
from dataclasses import FrozenInstanceError
import importlib.util
import json
from pathlib import Path
import re

import pytest

from source_integrity_toolkit.contracts import report as contract
from source_integrity_toolkit import AuditAbort, audit_bundle
from source_integrity_toolkit.runtime import boundary, resources


ROOT = Path(__file__).resolve().parents[2]
FAMILIES = tuple('SIT-M' + str(number).zfill(3) for number in range(1, 16))
ROOT_MEMBERS = (
    'contract_version', 'report_kind', 'report_id', 'run', 'input_identity',
    'input_validation', 'scopes', 'populations', 'basis_index', 'capabilities',
    'checks', 'observability_domains', 'results', 'findings', 'reasons',
    'release_limits',
)
DIMENSIONAL = {'SIT-M002', 'SIT-M003', 'SIT-M004', 'SIT-M005',
               'SIT-M006', 'SIT-M007', 'SIT-M013'}


def _load(name, relative):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _unknown():
    return {'state': 'unknown', 'value': None, 'precision': None,
            'reason': 'P4-W07 fictional occurrence time is not supplied.'}


def _provenance():
    return {'attributed_to_ref': 'P4-W07-ACTOR', 'basis_kind': 'declaration',
            'evidence_ref_ids': [], 'method': 'Finite W07 supplied declaration.',
            'qualifications': ['Supplied declaration only; no authentication.']}


def _minimal_value():
    """One declared claim, no seeds/dimensions, and no implicit world subjects."""
    return {
        'contract_version': 'sit-bundle/0.1', 'bundle_id': 'P4-W07-BUNDLE',
        'snapshot_id': 'P4-W07-SNAPSHOT', 'recorded_at': _unknown(),
        'predecessor': None,
        'inquiries': [{
            'id': 'P4-W07-I', 'target_claim_refs': ['P4-W07-CLAIM'],
            'target_object_refs': [], 'seed_artifact_refs': [],
            'seed_evidence_refs': [],
            'boundary': {'description': 'Finite W07 declared boundary.',
                         'criterion': 'Only supplied typed bindings.',
                         'system_refs': []},
            'time_window': {'start': _unknown(), 'end': _unknown()},
            'as_of': _unknown(), 'dependency_dimensions': [],
            'coverage_assertion_refs': [], 'provenance': _provenance(),
        }],
        'records': [
            {'id': 'P4-W07-ACTOR', 'kind': 'actor',
             'data': {'actor_kind': 'human', 'identity_disclosure': 'pseudonymous',
                      'display_name': 'W07-PRIVATE-DISPLAY-NOT-EXPORTED'},
             'provenance': _provenance()},
            {'id': 'P4-W07-CLAIM', 'kind': 'claim',
             'data': {'claim_key': 'P4-W07-CLAIM-FAMILY', 'version_label': 'v1',
                      'text': 'Finite W07 fictional claim.',
                      'context': 'Finite W07 supplied context.'},
             'provenance': _provenance()},
        ],
        'assertions': [], 'evidence_references': [],
    }


def _plain(value):
    if type(value) is contract._ReportMapping:
        return {name: _plain(value[name]) for name in value}
    if type(value) is tuple:
        return [_plain(item) for item in value]
    assert value is None or type(value) in (str, bool, int)
    return value


def _compact(value):
    """Independent J scalar spellings on the exposed logical report only."""
    raw = json.dumps(value, ensure_ascii=False, sort_keys=True,
                     separators=(',', ':'), allow_nan=False)
    short = {'\\b': '\\u0008', '\\f': '\\u000c', '\\n': '\\u000a',
             '\\r': '\\u000d', '\\t': '\\u0009'}

    def replace(match):
        token = match.group()
        if token.startswith('\\'):
            return short.get(token, token)
        return '\\u' + format(ord(token), '04x')

    raw = re.sub(r'\\.|[\u007f-\u009f\u061c\u200e\u200f\u2028-\u202e\u2066-\u2069]',
                 replace, raw)
    return (raw + '\n').encode('utf-8')


def _assert_complete_formats(report):
    assert type(report) is contract.AuditReport
    document = {name: _plain(getattr(report, name)) for name in ROOT_MEMBERS}
    json_raw = report.to_json_bytes()
    markdown_raw = report.to_markdown_bytes()
    assert type(json_raw) is type(markdown_raw) is bytes
    assert json_raw == _compact(document)
    parity = _load('sit_w07_independent_parity', 'tests/contract/test_report_parity.py')
    parity._strict_equal(parity._parse_markdown(markdown_raw, document), document)
    schema = _load('sit_w07_report_schema', 'tests/contract/test_report_contract.py')
    assert schema.schema_accepts(document, schema.report_schema(), schema.report_schema())
    return document


@pytest.fixture(scope='module')
def completed():
    source = _minimal_value()
    before = copy.deepcopy(source)
    owners = []
    factory = boundary._new_analysis_budget

    def observe():
        owner = factory()
        owners.append(owner)
        return owner

    patch = pytest.MonkeyPatch()
    try:
        patch.setattr(boundary, '_new_analysis_budget', observe)
        report = audit_bundle(source)
    finally:
        patch.undo()
    assert source == before
    assert len(owners) == 1
    return report, _assert_complete_formats(report), owners[0]


def test_one_actual_invocation_delivers_both_formats_on_one_unchanged_budget(completed):
    report, document, owner = completed
    assert document['report_kind'] == 'audit_report'
    assert document['run']['processing_state'] == 'completed'
    assert document['input_validation'] == {'state': 'accepted', 'diagnostics': []}
    assert 1024 < owner.used <= 10_000_000
    assert owner.remaining == 10_000_000 - owner.used
    assert owner._json_output_bytes == len(report.to_json_bytes())
    assert owner._markdown_output_bytes == len(report.to_markdown_bytes())
    assert owner._start > 0 and owner._last >= owner._start
    assert owner._last - owner._start <= 60_000_000_000
    assert resources._WORK_LIMIT == 10_000_000
    assert resources._EMERGENCY_RESERVE == 1024
    assert resources._DEADLINE_NS == 60_000_000_000


def test_finite_declared_inputs_have_literal_public_inventory_and_family_facts(completed):
    _, document, _ = completed
    assert document['report_id'] == 'SIT-RPT-000001'
    assert document['run']['requested_diagnostic_ids'] == list(FAMILIES)
    assert document['run']['completed_diagnostic_ids'] == list(FAMILIES)
    assert document['run']['diagnostics'] == []
    assert len(document['capabilities']) == 15
    assert {row['diagnostic_id'] for row in document['capabilities']} == set(FAMILIES)
    assert [row['level_index'] for row in document['observability_domains']] == list(range(5))
    assert all(row['execution_state'] == 'completed' for row in document['results'])
    for field in ('nominal_seed_artifact_record_count', 'seed_evidence_item_count',
                  'claim_artifact_record_count', 'unresolved_seed_artifact_reference_count'):
        rows = [row for row in document['results'] if row['field_key'] == field]
        assert len(rows) == 1
        assert rows[0]['result_state'] == 'available'
        assert type(rows[0]['value']) is int and rows[0]['value'] == 0
    inventory = next(row for row in document['results']
                     if row['field_key'] == 'declared_basis_inventory')
    assert inventory['result_state'] == 'available' and inventory['value']['total'] == 3
    declaration = next(row for row in inventory['value']['categories']
                       if row['label'] == 'declaration')
    assert declaration['count'] == 3
    assert {(ref['collection'], ref['identifier']) for ref in declaration['member_refs']} == {
        ('inquiries', 'P4-W07-I'), ('records', 'P4-W07-ACTOR'),
        ('records', 'P4-W07-CLAIM'),
    }


def test_empty_declared_dimensions_preserve_explicit_nonresults(completed):
    _, document, _ = completed
    reasons = {row['id']: row for row in document['reasons']}
    scopes = {row['id']: row for row in document['scopes']}
    dimensional = [row for row in document['results'] if row['diagnostic_id'] in DIMENSIONAL]
    assert {row['diagnostic_id'] for row in dimensional} == DIMENSIONAL
    for row in dimensional:
        assert row['result_state'] == 'not_applicable' and row['value'] is None
        assert scopes[row['scope_ref']]['dependency_dimension'] is None
        assert row['reason_refs']
        actual = [reasons[identifier] for identifier in row['reason_refs']]
        assert {reason['code'] for reason in actual} == {'dimension_not_selected'}
        assert {reason['classification'] for reason in actual} == {'structural_inapplicability'}
        assert all(row['id'] in reason['affected_result_refs'] for reason in actual)


def test_explicit_dimension_empty_seed_ratios_complete_as_unavailable():
    """Reporting W4-10 and Definitions 22: known N=0 is not a ratio zero."""
    source = _minimal_value()
    source['inquiries'][0]['dependency_dimensions'] = ['acquisition']
    before = copy.deepcopy(source)
    report = audit_bundle(source)
    document = _assert_complete_formats(report)
    assert source == before
    assert document['run']['processing_state'] == 'completed'
    assert document['input_validation']['state'] == 'accepted'
    reasons = {row['id']: row for row in document['reasons']}
    for field in ('single_origin_contribution_hhi', 'documentary_origin_resolution_fraction',
                  'inherited_only_seed_fraction'):
        rows = [row for row in document['results'] if row['field_key'] == field]
        assert len(rows) == 1
        row = rows[0]
        assert row['execution_state'] == 'completed'
        assert row['result_state'] == 'unavailable' and row['value'] is None
        assert row['reason_refs']
        assert 'zero_denominator' in {reasons[identifier]['code'] for identifier in row['reason_refs']}


def test_run_identity_unknown_times_and_disclosure_are_retained(completed):
    report, document, _ = completed
    identity = document['input_identity']
    assert identity['bundle_id'] == 'P4-W07-BUNDLE'
    assert identity['snapshot_id'] == 'P4-W07-SNAPSHOT'
    assert identity['source_mode'] == 'in_process'
    assert identity['raw_file_digest'] is None and identity['qualifications']
    for field in ('started_at', 'finished_at'):
        assert document['run'][field] == {'state': 'unknown', 'value': None,
            'precision': None, 'reason': 'not_recorded_by_SIT-RP-0.1'}
    assert b'W07-PRIVATE-DISPLAY-NOT-EXPORTED' not in report.to_json_bytes()
    assert b'W07-PRIVATE-DISPLAY-NOT-EXPORTED' not in report.to_markdown_bytes()


def test_delivered_report_caches_and_frozen_graph_do_not_reenter_runtime(completed, monkeypatch):
    report, document, owner = completed
    original_used, original_last = owner.used, owner._last
    json_raw, markdown_raw = report.to_json_bytes(), report.to_markdown_bytes()

    def forbidden(*args, **kwargs):
        raise AssertionError('completed report reentered execution')

    monkeypatch.setattr(resources, 'monotonic_ns', forbidden)
    monkeypatch.setattr(boundary, '_new_analysis_budget', forbidden)
    for _ in range(3):
        assert report.to_json_bytes() is json_raw
        assert report.to_markdown_bytes() is markdown_raw
        assert report.report_id == document['report_id']
    assert (owner.used, owner._last) == (original_used, original_last)
    assert set(type(report).__slots__) == {'_document', '_json_bytes', '_markdown_bytes'}
    original_results = report.results
    with pytest.raises((TypeError, FrozenInstanceError)):
        report.results = ()
    assert report.results is original_results
    with pytest.raises(TypeError):
        report.results[0]['value'] = 99
    with pytest.raises(TypeError):
        report.run['requested_diagnostic_ids'][0] = 'altered'
    assert report.to_json_bytes() is json_raw
    assert report.to_markdown_bytes() is markdown_raw
    assert (owner.used, owner._last) == (original_used, original_last)


def test_source_mutation_after_delivery_cannot_change_report_or_encodings():
    source = _minimal_value()
    before = copy.deepcopy(source)
    report = audit_bundle(source)
    assert source == before
    json_raw, markdown_raw = report.to_json_bytes(), report.to_markdown_bytes()
    source['inquiries'][0]['target_claim_refs'].clear()
    source['records'][1]['data']['text'] = 'MUTATED-AFTER-DELIVERY'
    source.clear()
    assert report.input_identity['bundle_id'] == 'P4-W07-BUNDLE'
    assert report.to_json_bytes() is json_raw
    assert report.to_markdown_bytes() is markdown_raw
    assert b'MUTATED-AFTER-DELIVERY' not in json_raw + markdown_raw


@pytest.mark.parametrize('mode', ('value', 'utf8'))
def test_existing_private_entry_preserves_real_analysis_without_public_delivery(mode):
    source = _minimal_value()
    before = copy.deepcopy(source)
    argument = source if mode == 'value' else json.dumps(source).encode('utf-8')
    out = boundary._analyze_value(argument) if mode == 'value' else boundary._analyze_utf8(argument)
    assert type(out) is contract._AnalyticalOutcome
    assert out.execution_state == 'completed' and out.input_state == 'accepted'
    assert not hasattr(out, 'to_json_bytes') and not hasattr(out, 'report_kind')
    assert len(out.capabilities) == 15 and len(out.domains) == 5
    assert source == before
    for field in ('nominal_seed_artifact_record_count', 'seed_evidence_item_count'):
        row = next(row for row in out.results if row.ref.field_key == field)
        assert row.result_state == 'available' and row.value.value == 0


@pytest.mark.parametrize('mutation,code', (
    ('missing', 'missing_required_field'),
    ('contract', 'unsupported_input_contract'),
    ('duplicate', 'duplicate_identifier'),
    ('dangling', 'dangling_reference'),
))
def test_structural_rejection_delivers_complete_safe_diagnostic_formats(mutation, code):
    source = _minimal_value()
    if mutation == 'missing':
        del source['snapshot_id']
    elif mutation == 'contract':
        source['contract_version'] = 'unsupported-private-contract-canary'
    elif mutation == 'duplicate':
        source['records'].append(copy.deepcopy(source['records'][1]))
    else:
        source['inquiries'][0]['target_claim_refs'] = ['PRIVATE-MISSING-CLAIM']
    before = copy.deepcopy(source)
    report = audit_bundle(source)
    document = _assert_complete_formats(report)
    assert source == before
    assert document['report_kind'] == 'validation_diagnostics'
    assert document['run']['processing_state'] == 'rejected'
    assert document['input_validation']['state'] == 'rejected'
    assert [row['code'] for row in document['input_validation']['diagnostics']] == [code]
    assert {row['code'] for row in document['reasons']} == {'input_not_accepted'}
    for name in ('scopes', 'populations', 'basis_index', 'capabilities', 'checks',
                 'observability_domains', 'results', 'findings'):
        assert document[name] == []
    assert document['input_identity']['bundle_id'] is None
    assert document['input_identity']['snapshot_id'] is None
    for canary in (b'PRIVATE-MISSING-CLAIM', b'unsupported-private-contract-canary',
                   b'W07-PRIVATE-DISPLAY-NOT-EXPORTED'):
        assert canary not in report.to_json_bytes() + report.to_markdown_bytes()


def _public_case(case_id):
    cases = json.loads((ROOT / 'tests/fixtures/micro/phase4_public_cases.json').read_bytes())
    case, = (case for case in cases['cases'] if case['id'] == case_id)
    return case['dossier']


def _observed_delivery(source, monkeypatch, *, allow_global_stop=False):
    before = copy.deepcopy(source)
    owners = []
    factory = boundary._new_analysis_budget

    def observe():
        owner = factory()
        owners.append(owner)
        return owner

    monkeypatch.setattr(boundary, '_new_analysis_budget', observe)
    try:
        report = audit_bundle(source)
    except AuditAbort as stopped:
        assert allow_global_stop, 'required finite public report stopped'
        assert stopped.processing_state == 'interrupted'
        assert stopped.input_validation_state == 'accepted'
        assert stopped.reason_code == 'resource_limit_reached'
        assert stopped.publication_state == 'not_published'
        assert len(owners) == 1 and owners[0]._cause.limit_id == 'WU9-L11'
        assert owners[0]._stop_kind == 'global' and owners[0]._emergency_taken
        report = None
    assert len(owners) == 1 and 1024 < owners[0].used <= 10_000_000
    assert source == before
    owner = owners[0]
    assert owner.remaining == 10_000_000 - owner.used
    if report is not None:
        assert not owner._emergency_taken and owner._stop_kind is None
        assert report.run['processing_state'] == 'completed'
        assert report.input_validation['state'] == 'accepted'
        assert owner._json_output_bytes == len(report.to_json_bytes())
        assert owner._markdown_output_bytes == len(report.to_markdown_bytes())
    return report


def test_full_reference_is_subject_to_the_actual_whole_invocation_limit(monkeypatch):
    """The unchanged complete independent pair must now fit one real ledger."""
    report = _observed_delivery(_public_case('P4-REFERENCE-ONE-ORIGIN'), monkeypatch)
    assert report.to_json_bytes() == (ROOT / 'tests/golden/phase4_reference_report.json').read_bytes()
    assert report.to_markdown_bytes() == (ROOT / 'tests/golden/phase4_reference_report.md').read_bytes()
    document = _assert_complete_formats(report)
    assert len(document['checks']) == 671 and len(document['results']) == 78


def test_declared_pair_completes_without_promoting_attributed_independence(monkeypatch):
    source = _public_case('P4-DECLARED-ORIGIN-PAIR')
    report = _observed_delivery(source, monkeypatch)
    document = _assert_complete_formats(report)
    rows = [row for row in document['results'] if row['diagnostic_id'] == 'SIT-M003']

    def result(name):
        row, = (row for row in rows if row['field_key'] == name)
        return row

    submitted = result('submitted_comparison_member_count')
    assert submitted['result_state'] == 'available' and submitted['value'] == 2
    population, = (p for p in document['populations']
                   if p['id'] in submitted['population_refs'] and p['unit'] == 'comparison_member')
    assert len(population['member_refs']) == 2
    assert {r['identifier'] for r in population['member_refs']} == {'origin', 'origin2'}
    for key in ('qualified_process_set_member_count', 'qualified_origin_set_member_count'):
        qualified = result(key)
        assert qualified['result_state'] == 'unavailable' and qualified['value'] is None
        codes = {reason['code'] for reason in document['reasons']
                 if reason['id'] in qualified['reason_refs']}
        assert {'documentary_basis_incomplete', 'support_uninspectable'} <= codes
    disclosure = result('independence_assessment_disclosures')
    assert disclosure['result_state'] == 'available'
    assert disclosure['result_origin'] == 'attributed_record'
    record, = disclosure['value']['records']
    assert record['source']['collection'] == 'assertions'
    assert record['source']['identifier'] == 'comparison'
    native = record['fields']['native_record']
    assert native['data']['subject_refs'] == ['origin', 'origin2']
    assert native['data']['details']['conclusion'] == 'independent_process'
    assert native['provenance']['basis_kind'] == 'declaration'


def test_documented_two_seed_boundary_never_delivers_a_partial_report(monkeypatch):
    """This larger stress case is not used as positive public field coverage."""
    pipeline = _load('sit_w09_analytical_cases', 'tests/integration/test_analytical_pipeline.py')
    report = _observed_delivery(pipeline._documented_value(), monkeypatch, allow_global_stop=True)
    if report is not None:
        document = _assert_complete_formats(report)
        counts = [r for r in document['results'] if r['field_key'] == 'seed_evidence_item_count']
        assert len(counts) == 1 and counts[0]['result_state'] == 'available'
        assert counts[0]['value'] == 2


def _p6_trace_original_jobs(monkeypatch, owners, stops):
    """Track the real two-step publication and the separately paid job finish."""
    from source_integrity_toolkit.contracts.execution import _AnalysisAborted

    execute, commit = boundary._execute_job, boundary._commit_job
    finish = resources._AnalysisBudget.finish_job
    jobs, finished = [], []

    def run_job(prepared, spec, ledger, port):
        assert not stops and port._owner is owners[0]
        assert len(jobs) == len(finished)
        jobs.append((spec, port, []))
        return execute(prepared, spec, ledger, port)

    def observe_commit(port, results, findings, witnesses):
        outcome = commit(port, results, findings, witnesses)
        assert not stops and port._owner is owners[0] and port is jobs[-1][1]
        jobs[-1][2].append((results, findings, witnesses))
        return outcome

    def observe_finish(owner, job):
        finish(owner, job)
        assert not stops and owner is owners[0] and job is jobs[-1][1]
        finished.append(job)

    def observe(method):
        original = getattr(resources._AnalysisBudget, method)

        def charge(owner, *args):
            try:
                return original(owner, *args)
            except _AnalysisAborted as cause:
                assert owner is owners[0] and cause is owner._cause
                stops.append({'phase': owner._phase, 'requested': args[-1],
                              'used': owner.used, 'remaining': owner.remaining,
                              'job_used': owner._job.used if owner._job else None,
                              'elapsed_ns': owner._last - owner._start, 'cause': cause})
                raise

        monkeypatch.setattr(resources._AnalysisBudget, method, charge)

    observe('charge')
    observe('_finalization_charge')
    monkeypatch.setattr(boundary, '_execute_job', run_job)
    monkeypatch.setattr(boundary, '_commit_job', observe_commit)
    monkeypatch.setattr(resources._AnalysisBudget, 'finish_job', observe_finish)
    return jobs, finished


def _p6_check_original_stop(owner, stops, jobs):
    """Each original now exhausts the shared ledger inside an unfinished job."""
    assert owner.input_state == 'accepted' and owner._phase == 'stopped'
    assert owner._emergency_taken and owner._finalization_blocked
    assert owner._json_output_bytes == owner._markdown_output_bytes == 0
    assert resources._WORK_LIMIT == 10_000_000 and resources._JOB_WORK_LIMIT == 1_000_000
    assert resources._DEADLINE_NS == 60_000_000_000
    assert 1024 < owner.used <= 10_000_000 and owner.remaining == 10_000_000 - owner.used
    first, = stops
    assert first['cause'] is owner._cause and owner._cause.limit_id == 'WU9-L11'
    assert owner._stop_kind == 'global' and owner._finalizer is None
    assert first['phase'] == 'analysis' and first['job_used'] == jobs[-1][1].used
    assert 0 <= first['elapsed_ns'] <= 60_000_000_000
    assert first['used'] == owner.used and first['remaining'] == owner.remaining
    assert owner.remaining < first['requested'] <= 1_000_000 - first['job_used']
    return [{k: v for k, v in first.items() if k != 'cause'}]


def _p6_check_original_fraction(row, oracle):
    """Check the unreduced acquisition fractions and preserve unknown dimensions."""
    scope = row.ref.scope
    assert [c.identifier for c in scope.claim_refs] == [oracle['scope']['claim_ref']]
    assert row.value_kind == 'fraction'
    population, = row.population_refs
    seeds = oracle['populations']['source_contributions']
    assert [r.identifier for r in population.member_refs] == seeds
    if scope.dependency_dimension == oracle['scope']['origin_dimension']:
        expected = oracle['selected_field_expectations'][row.ref.diagnostic_id + '.' + row.ref.field_key]
        assert row.result_state == expected['result_state']
        assert set(expected['required_reason_codes']) <= {r.code for r in row.reason_refs}
        value = expected['value']
    else:
        assert scope.dependency_dimension in oracle['comparison']['unexamined_dimensions']
        if row.ref.diagnostic_id == 'SIT-M005':
            assert row.result_state == 'unavailable'
            assert {'upstream_coverage_incomplete', 'unqualified_origin_boundary'} <= {
                r.code for r in row.reason_refs}
            value = None
        else:
            assert row.ref.diagnostic_id == 'SIT-M004' and row.result_state == 'available'
            value = {'numerator': 0, 'denominator': len(seeds)}
    if value is None:
        assert row.value is None
    else:
        assert row.value.population is population
        assert {'numerator': row.value.numerator, 'denominator': row.value.denominator} == value


def _p6_check_original_prefix(case, jobs, finished, *, file):
    """Check original operation anchors independently of the product planner."""
    # The file route has already paid for capture and UTF-8 admission.
    memory_stop, file_stop = {
        'H7-01': (18, 17), 'H7-V01': (19, 18),
        'H7-V02': (15, 14), 'H7-V03': (16, 15),
    }[case]
    stop = file_stop if file else memory_stop
    partial = case == 'H7-V01' and not file
    dimensions = ('acquisition', 'analytical_method', 'evaluation_rubric',
                  'model_ancestry', 'organizational_control')
    keys = [('SIT-M001', ('inventory', 'H7-C1'))]
    for family in ('SIT-M002', 'SIT-M003', 'SIT-M004', 'SIT-M005'):
        for dimension in dimensions:
            if family == 'SIT-M003':
                assessment = 'H7-IND12' if dimension == 'acquisition' else 'no_assessment'
                key = ('assessment', 'H7-C1', dimension, assessment)
            else:
                key = ('claim_dimension', 'H7-C1', dimension)
            keys.append((family, key))
    assert [(s.family, s.operation_key) for s, _, _ in jobs] == keys[:stop]
    assert len(finished) == stop - 1
    fields = {
        'SIT-M001': ('nominal_seed_artifact_record_count', 'unresolved_seed_artifact_reference_count',
                     'seed_evidence_item_count', 'claim_artifact_record_count',
                     'claim_unassigned_seed_artifact_record_count'),
        'SIT-M002': ('reached_origin_record_count', 'documentary_origin_boundary_record_count',
                     'origin_boundary_disclosures'),
        'SIT-M003': ('submitted_comparison_member_count', 'qualified_process_set_member_count',
                     'qualified_origin_set_member_count', 'independence_assessment_disclosures'),
        'SIT-M004': ('per_seed_origin_memberships', 'origin_incidence_counts',
                     'seed_origin_dispositions', 'documentary_origin_resolution_fraction'),
        'SIT-M005': ('single_origin_contribution_hhi',),
    }
    oracle = json.loads((ROOT / 'tests/golden' / (case + '.logical.json')).read_bytes())
    assert oracle['case_id'] == case
    committed = []
    for index, (spec, port, commits) in enumerate(jobs):
        assert spec.inquiry_ref == 'H7-I1' and spec.field_keys == fields[spec.family]
        assert 0 < port.used <= 1_000_000
        complete = index < len(finished)
        assert len(commits) == (2 if complete else int(partial))
        if not commits:
            assert port._committed is None
            committed.append(())
            continue
        rows, empty, witnesses = commits[0]
        assert not empty and witnesses
        if complete:
            assert finished[index] is port
            no_rows, findings, no_witnesses = commits[1]
            assert not no_rows and findings and not no_witnesses
        else:
            findings = ()
        assert port._committed == (rows, findings, witnesses)
        assert tuple(r.ref.field_key for r in rows) == fields[spec.family]
        for row in rows:
            assert row.ref.diagnostic_id == spec.family and row.execution_state == 'completed'
            assert row.ref.scope.inquiry_ref.identifier == 'H7-I1'
            assert row.ref.scope.dependency_dimension == (None if index == 0 else spec.operation_key[2])
            if row.ref.field_key in ('documentary_origin_resolution_fraction', 'single_origin_contribution_hhi'):
                _p6_check_original_fraction(row, oracle)
            elif spec.operation_key[-1] == 'no_assessment' and row.value_kind == 'count':
                assert row.result_state == 'unavailable' and row.value is None and row.reason_refs
            else:
                assert row.result_state == 'available' and row.value is not None
        committed.append(tuple(r.ref.field_key for r in rows))
    return {'jobs': [s.family for s, _, _ in jobs], 'finished': len(finished),
            'operation_keys': [s.operation_key for s, _, _ in jobs], 'committed_fields': committed}


def _observe_original_hero(case, monkeypatch):
    """Observe one genuine API call; no private replay or fresh finalizer."""

    fixture = ROOT / 'tests/fixtures/hero'
    manifest = json.loads((fixture / 'fixture_manifest.json').read_bytes())
    paths = {'input': fixture / (case + '.bundle.json'),
             'test_only_oracle': ROOT / 'tests/golden' / (case + '.logical.json')}
    hashes = {}
    for role, path in paths.items():
        entry, = (row for row in manifest['files'] if row['case_id'] == case and row['role'] == role)
        assert path.relative_to(ROOT).as_posix() == entry['path']
        raw = path.read_bytes()
        hashes[role] = hashlib.sha256(raw).hexdigest()
        assert len(raw) == entry['bytes'] and hashes[role] == entry['sha256']
    source = json.loads(paths['input'].read_bytes())
    before = copy.deepcopy(source)
    oracle = _load('sit_w09_original_h7', 'tests/integration/test_analytical_hero_inputs.py')
    expected = oracle._hero_expectation(case)
    owners, stops = [], []
    factory = boundary._new_analysis_budget
    jobs, finished = _p6_trace_original_jobs(monkeypatch, owners, stops)

    def create():
        owner = factory()
        assert owner.used == resources._EMERGENCY_RESERVE == 1024
        owners.append(owner)
        return owner

    monkeypatch.setattr(boundary, '_new_analysis_budget', create)
    with pytest.raises(AuditAbort) as caught:
        audit_bundle(source)
    assert source == before
    for role, path in paths.items():
        assert hashlib.sha256(path.read_bytes()).hexdigest() == hashes[role]
    owner, = owners
    stopped = caught.value
    assert type(stopped) is AuditAbort
    assert (stopped.input_validation_state, stopped.processing_state,
            stopped.reason_code, stopped.publication_state) == (
                'accepted', 'interrupted', 'resource_limit_reached', 'not_published')
    assert stopped.args == ('Audit could not be completed.',)
    for name in ('report', 'results', 'findings', 'prepared', 'source', 'budget',
                 'to_json_bytes', 'to_markdown_bytes'):
        assert not hasattr(stopped, name)
    prefix = _p6_check_original_prefix(case, jobs, finished, file=False)
    refusals = _p6_check_original_stop(owner, stops, jobs)
    inventory = jobs[0][1]._committed[0]
    assert {row.ref.field_key for row in inventory} == set(expected['fields'])
    for row in inventory:
        key = row.ref.field_key
        assert row.execution_state == expected['fields'][key]['execution_state'] == 'completed'
        assert row.result_state == expected['fields'][key]['result_state'] == 'available'
        assert row.value.value == expected['fields'][key]['value']
        assert [ref.identifier for ref in row.value.population.member_refs] == expected['members'][key]
        assert row.ref.scope.inquiry_ref.identifier == expected['inquiry']
        assert row.basis_refs and row.witness_refs and row.interpretation_limit and not row.reason_refs
        assert {c.check_id: c.state for c in row.check_refs} == {
            'PC01': 'met', 'PC02': 'met', 'PC03': 'met', 'PC24': 'met'}
    return {'case': case, 'sha256': hashes, **prefix, 'used': owner.used,
            'first_limit': owner._cause.limit_id, 'first_kind': owner._stop_kind,
            'refusals': refusals,
            'inventory_before_stop': sorted(row.ref.field_key for row in inventory),
            'public_delivery': type(stopped).__name__, 'input_unchanged': source == before}


@pytest.mark.parametrize('case', ('H7-01', 'H7-V01', 'H7-V02', 'H7-V03'))
def test_original_hero_public_stop_preserves_atomic_inventory_and_first_cause(case, monkeypatch):
    receipt = _observe_original_hero(case, monkeypatch)
    assert receipt['case'] == case and receipt['input_unchanged']
    assert receipt['public_delivery'] == 'AuditAbort'
    assert receipt['finished'] == len(receipt['jobs']) - 1
    assert (receipt['first_kind'], receipt['first_limit']) == ('global', 'WU9-L11')
    assert receipt['refusals'][-1]['requested'] > 10_000_000 - receipt['used']


def test_p6_job_and_finalization_refusals_keep_first_cause(monkeypatch, record_testsuite_property):
    """Force both limits on a small non-H7 input through the real ledger."""
    from source_integrity_toolkit.contracts.execution import _AnalysisAborted

    execute, assemble = boundary._execute_job, boundary._assemble_analysis
    jobs, stops = [], []

    def exhaust_job(prepared, spec, ledger, port):
        jobs.append(spec.family)
        assert port._owner.input_state == 'accepted'
        if spec.family == 'SIT-M001':
            return execute(prepared, spec, ledger, port)
        assert spec.family == 'SIT-M002' and port._committed is None
        port.charge(1_000_000 - port.used)
        owner = port._owner
        assert port.used == 1_000_000 and owner.remaining > 1
        used = owner.used
        try:
            port.charge(1)
        except _AnalysisAborted as cause:
            assert owner.used == used and port.used == 1_000_000
            stops.append((owner, cause, used))
            raise
        pytest.fail('the next unit must exceed the job limit')

    def exhaust_assembly(prepared, plan, outcomes, results, findings, witnesses, port, execution_state):
        owner, first, used = stops[0]
        assert port._owner is owner and owner._phase == 'finalization'
        assert owner._cause is first and owner.used > used
        assert execution_state == 'interrupted'
        assert [row.execution_state for row in outcomes] == (
            ['completed', 'interrupted'] + ['not_performed'] * (len(plan.jobs) - 2))
        assert [row for row in results if row.ref.diagnostic_id == 'SIT-M001']
        assert all(row.execution_state == 'completed' if row.ref.diagnostic_id == 'SIT-M001'
                   else row.result_state == 'not_evaluated' and row.value is None for row in results)
        port.charge(owner.remaining)
        assert owner.remaining == 0
        try:
            return assemble(prepared, plan, outcomes, results, findings, witnesses, port,
                            execution_state=execution_state)
        except _AnalysisAborted as cause:
            stops.append((owner, cause, owner.used))
            raise

    monkeypatch.setattr(boundary, '_execute_job', exhaust_job)
    monkeypatch.setattr(boundary, '_assemble_analysis', exhaust_assembly)
    source = _minimal_value()
    before = copy.deepcopy(source)
    with pytest.raises(AuditAbort) as caught:
        audit_bundle(source)
    assert source == before and jobs == ['SIT-M001', 'SIT-M002']
    (owner, first, used), (later, final, total) = stops
    assert owner is later and owner._cause is first is final
    assert owner._stop_kind == 'job' and first.limit_id == 'WU9-L11'
    assert total == owner.used == 10_000_000 and owner._last - owner._start <= 60_000_000_000
    assert owner._phase == 'stopped' and owner._emergency_taken and owner._finalization_blocked
    assert owner._json_output_bytes == owner._markdown_output_bytes == 0
    error = caught.value
    assert (error.input_validation_state, error.processing_state, error.reason_code,
            error.publication_state) == ('accepted', 'interrupted', 'resource_limit_reached', 'not_published')
    record_testsuite_property('P6-forced-work', json.dumps({
        'controlled': True, 'first_job_used': 1_000_000, 'first_total': used,
        'final_total': total, 'first_cause_preserved': True}))


def _p6_w08_public_memory(source):
    """Opt-in completion is mandatory for the separately scheduled H7 calls."""
    before = copy.deepcopy(source)
    report = audit_bundle(source, options={"large_audit": True})
    assert report.run["processing_state"] == "completed"
    assert report.input_validation["state"] == "accepted"
    assert _compact(source) == _compact(before)
    raw = report.to_json_bytes()
    markdown = report.to_markdown_bytes()
    assert raw is report.to_json_bytes() and markdown is report.to_markdown_bytes()
    assert raw == _compact({name: _plain(getattr(report, name)) for name in ROOT_MEMBERS})
    with pytest.raises(TypeError):
        report.run["processing_state"] = "interrupted"
    assert report.run["processing_state"] == "completed"
    return raw, markdown
