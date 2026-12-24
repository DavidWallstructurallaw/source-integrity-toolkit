# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""Finite public companions to the immutable §12 source cases.

One real API call per distinct input, reused only by test assertions. The
historical H7 oracles and owner-local cases retain their exact populations.
No logical output is obtained from private analysis or generated goldens.
"""
import copy
from functools import lru_cache
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

from source_integrity_toolkit import audit_bundle

ROOT = Path(__file__).resolve().parents[2]


@lru_cache(maxsize=None)
def _module(path):
    spec = importlib.util.spec_from_file_location('sit_w09_' + Path(path).stem, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _case(identifier):
    return _module('tests/integration/test_public_audit.py')._public_case(identifier)


def _minimal():
    return _module('tests/integration/test_public_audit.py')._minimal_value()


def _rows(doc, field_key):
    return [r for r in doc['results'] if r['field_key'] == field_key]


def _one(doc, field_key):
    rows = _rows(doc, field_key)
    assert len(rows) == 1, field_key
    return rows[0]


def _codes(doc, row):
    return {r['code'] for r in doc['reasons'] if r['id'] in row['reason_refs']}


def _ids(refs):
    return [ref['identifier'] for ref in refs]


def _lookup(doc, collection, identifier):
    matches = [r for r in doc[collection] if r['id'] == identifier]
    assert len(matches) == 1, (collection, identifier)
    return matches[0]


def _scope(doc, row):
    return _lookup(doc, 'scopes', row['scope_ref'])


def _pop(doc, row):
    assert len(row['population_refs']) == 1
    return _lookup(doc, 'populations', row['population_refs'][0])


def _pool(*names):
    typed = _module('tests/contract/test_typed_records.py')
    source = typed.sparse()
    source['records'].extend(r for r in typed.pool()['records'] if r['id'] in names)
    return source


def _inventory(case):
    """Definitions §21.1: two versions, three contributions and one extra object."""
    source = _pool('artifact', 'artifact2', 'dataset', 'claim2', 'e', 'e2', 'unresolved')
    records = {r['id']: r for r in source['records']}
    q = source['inquiries'][0]
    q.update(seed_artifact_refs=['artifact', 'artifact2'], seed_evidence_refs=['e', 'e2'])
    if case == 'versions':
        for key in ('artifact', 'artifact2'):
            records[key]['data'].update(locators=['https://invalid.example/same'], work_key='artifact')
        records['artifact2']['data']['version_label'] = 'v2'
        source['records'].append(dict(copy.deepcopy(records['e']), id='e3'))
        q['seed_evidence_refs'].append('e3')
    elif case == 'unresolved':
        q['seed_artifact_refs'] = ['unresolved']
        for key in ('e', 'e2'):
            records[key]['data']['artifact_ref'] = 'unresolved'
    elif case == 'shared':
        q.update(target_claim_refs=['claim', 'claim2'], seed_artifact_refs=['artifact'])
        records['e2']['data'].update(claim_ref='claim2', artifact_ref='artifact')
    else:
        assert case == 'unassigned'
        q['seed_evidence_refs'] = []
    return source


BASE_CASES = {
    'reference': lambda: _case('P4-REFERENCE-ONE-ORIGIN'),
    'pair': lambda: _case('P4-DECLARED-ORIGIN-PAIR'),
    'minimal': _minimal,
    'versions': lambda: _inventory('versions'),
    'unresolved': lambda: _inventory('unresolved'),
    'shared': lambda: _inventory('shared'),
    'unassigned': lambda: _inventory('unassigned'),
}


INV_ROWS = {
    '001-P': ('versions', 'Exactly two selected versions; unrelated dataset excluded.'),
    '001-N': ('versions', 'Reject counting the third, non-seed Artifact.'),
    '001-M': ('minimal', 'Available zero in the explicit empty inventory.'),
    '001-B': ('shared', 'One Artifact in the union despite two Claim roles.'),
    '002-P': ('unresolved', 'One typed placeholder, no resolved Artifact.'),
    '002-N': ('versions', 'No Artifact placeholder may be inferred from another gap.'),
    '002-M': ('minimal', 'No unresolved position in an explicit empty population.'),
    '002-B': ('unresolved', 'Two links to the same opaque reference give one position.'),
    '003-P': ('versions', 'Three distinct contributions, without non-seeds.'),
    '003-N': ('versions', 'Reject an extra seed outside the three supplied positions.'),
    '003-M': ('unassigned', 'Zero seed EvidenceItems despite two selected Artifacts.'),
    '003-B': ('versions', 'Three separately identified contributions from two versions.'),
    '004-P': ('versions', 'The Claim has two resolved Artifact bindings.'),
    '004-N': ('versions', 'Reject collapsing two versions with a common locator.'),
    '004-M': ('unresolved', 'A typed placeholder has a gap but adds no resolved member.'),
    '004-B': ('shared', 'The same Artifact belongs to both Claim populations.'),
    '005-P': ('unassigned', 'Two seed Artifacts with no seed assignments.'),
    '005-N': ('versions', 'Reject a non-seed support object as an unassigned seed.'),
    '005-M': ('minimal', 'Zero unassigned members in the supplied empty set.'),
    '005-B': ('shared', 'Cross-Claim assignment is resolved at Inquiry scope.'),
}


def _inv_check(code, doc, case):
    n = int(code[:3])
    key = _FIELD[n][0]
    fields = _rows(doc, key)
    expected = {
        'versions': (['artifact', 'artifact2'], [], ['e', 'e2', 'e3'], ['artifact', 'artifact2'], []),
        'minimal': ([], [], [], [], []),
        'unassigned': (['artifact', 'artifact2'], [], [], [], ['artifact', 'artifact2']),
        'unresolved': ([], ['unresolved'], ['e', 'e2'], [], []),
        'shared': (['artifact'], [], [], ['artifact'], []),
    }[case][n - 1]
    claims = [('claim',), ('claim2',)] if case == 'shared' else [
        ('P4-W07-CLAIM' if case == 'minimal' else 'claim',)]
    scopes = claims if n in (3, 4) else [()]
    assert len(fields) == len(scopes)
    assert sorted(tuple(_ids(_scope(doc, r)['claim_refs'])) for r in fields) == scopes
    for row in fields:
        scope = _scope(doc, row)
        assert scope['graph_view'] is None and scope['dependency_dimension'] is None
        assert row['result_state'] == 'available' and row['result_origin'] == 'inventory'
        assert row['basis_refs'] and 'actual sources' in row['interpretation_limit']
        pop = _pop(doc, row)
        assert pop['unit'] == ('artifact_record', 'unresolved_reference', 'evidence_item',
                               'artifact_record', 'artifact_record')[n - 1]
        assert pop['membership_state'] == 'enumerated_for_scope'
        assert {c['check_id']: c['state'] for c in doc['checks'] if c['id'] in row['check_refs']} == {
            'PC01': 'met', 'PC02': 'met', 'PC03': 'met', 'PC24': 'met'}
        if case == 'unresolved' and n in (1, 2, 4):
            assert _codes(doc, row) == {'unknown_endpoint'}
            assert all('unresolved' in _ids(r['input_refs']) for r in doc['reasons']
                       if r['id'] in row['reason_refs'])
        assert type(row['value']) is int and row['value'] == len(expected)
        assert pop['member_refs'] == [
            {'collection': 'records', 'identifier': name, 'selector': None} for name in expected]


def _inv_mutate(code, doc):
    row = _one(doc, _FIELD[int(code[:3])][0])
    row['value'] = {'001-N': 3, '002-N': 1, '003-N': 4, '004-N': 1, '005-N': 1}[code]


# Field number, public field key, diagnostic and value kind (Reporting §17).
_FIELD = {
    1: ('nominal_seed_artifact_record_count', 'SIT-M001', 'count'),
    2: ('unresolved_seed_artifact_reference_count', 'SIT-M001', 'count'),
    3: ('seed_evidence_item_count', 'SIT-M001', 'count'),
    4: ('claim_artifact_record_count', 'SIT-M001', 'count'),
    5: ('claim_unassigned_seed_artifact_record_count', 'SIT-M001', 'count'),
}
_ROWS = {**INV_ROWS}
_CASES = {**BASE_CASES}
_DELTAS = {}
_HANDLERS = {
    **dict.fromkeys(INV_ROWS, (_inv_check, _inv_mutate)),
}


def _check_links(doc, source):
    """Full report baseline, independent of the specific field under test."""
    assert doc['report_kind'] == 'audit_report'
    assert doc['run']['processing_state'] == 'completed'
    assert doc['input_validation'] == {'state': 'accepted', 'diagnostics': []}
    assert len(doc['capabilities']) == 15 and len(doc['observability_domains']) == 5
    indexes = {}
    for group in ('results', 'scopes', 'populations', 'basis_index', 'checks', 'findings', 'reasons'):
        indexes[group] = {r['id']: r for r in doc[group]}
        assert len(indexes[group]) == len(doc[group])
    inquiry, = source['inquiries']
    for row in doc['results']:
        scope = indexes['scopes'][row['scope_ref']]
        assert scope['inquiry_ref']['identifier'] == inquiry['id']
        assert set(_ids(scope['claim_refs'])) <= set(inquiry['target_claim_refs'])
        assert row['execution_state'] == 'completed' and row['interpretation_limit'].strip()
        assert row['result_state'] in ('available', 'unavailable', 'not_applicable')
        assert (row['value'] is not None) == (row['result_state'] == 'available')
        if row['value'] is None:
            assert row['reason_refs']
        for key, group in [('population_refs', 'populations'), ('basis_refs', 'basis_index'),
                           ('check_refs', 'checks'), ('witness_refs', 'findings'), ('reason_refs', 'reasons')]:
            refs = row[key]
            assert len(refs) == len(set(refs)) and set(refs) <= indexes[group].keys()
            for ref in refs:
                target = indexes[group][ref]
                if group in ('populations', 'checks'):
                    assert target['scope_ref'] == row['scope_ref']
                if group == 'reasons':
                    assert row['id'] in target['affected_result_refs']
        checks = [indexes['checks'][ref] for ref in row['check_refs']]
        states = {c['check_id']: c['state'] for c in checks}
        assert states['PC01'] == states['PC02'] == states['PC24'] == 'met'


@pytest.fixture(scope='module')
def reports():
    """Memoize only test observations; every new dossier takes the full public path."""
    documents = {}
    fingerprints = {}
    parity = _module('tests/contract/test_report_parity.py')
    public = _module('tests/integration/test_public_audit.py')

    def report(case):
        if case not in documents:
            source = _CASES[case]()
            before = copy.deepcopy(source)
            result = audit_bundle(source)
            assert source == before
            doc = public._assert_complete_formats(result)
            parity._strict_equal(parity._decode(result.to_json_bytes()), doc)
            _check_links(doc, source)
            if case == 'reference':
                assert result.to_json_bytes() == (ROOT / 'tests/golden/phase4_reference_report.json').read_bytes()
                assert result.to_markdown_bytes() == (ROOT / 'tests/golden/phase4_reference_report.md').read_bytes()
            fingerprints[case] = hashlib.sha256(public._compact(doc)).digest()
            documents[case] = doc
        return documents[case]

    yield report
    for case, doc in documents.items():
        assert hashlib.sha256(public._compact(doc)).digest() == fingerprints[case]


def _changed_properties(left, right):
    """Count changed properties, treating a changed list membership as one edit."""
    if type(left) is not type(right):
        return 1
    if type(left) is dict:
        return len(left.keys() ^ right.keys()) + sum(
            _changed_properties(left[k], right[k]) for k in left.keys() & right.keys())
    if type(left) is list:
        if len(left) != len(right):
            return 1
        return sum(_changed_properties(a, b) for a, b in zip(left, right))
    return int(left != right)


@pytest.mark.parametrize('code', tuple(_ROWS), ids=lambda code: 'SIT-VF' + code)
def test_public_field_obligation(code, reports):
    case, description = _ROWS[code]
    number = int(code[:3])
    field, family, kind = _FIELD[number]
    check, mutate = _HANDLERS[code]
    assert description
    if code in _DELTAS:
        base = _DELTAS[code]
        assert base != case and _CASES[base]() != _CASES[case]()
        check(code, reports(base), base)
    document = reports(case)
    matches = _rows(document, field)
    assert matches and all((row['diagnostic_id'], row['value_kind']) == (family, kind)
                           for row in matches)
    check(code, document, case)
    if code.endswith('-N') and code not in _DELTAS:
        changed = copy.deepcopy(document)
        mutate(code, changed)
        assert _changed_properties(document, changed) == 1
        with pytest.raises(AssertionError):
            check(code, changed, case)
