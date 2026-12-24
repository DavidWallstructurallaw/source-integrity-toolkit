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


def _lineage(case):
    """Single-claim seed with a finite parent, boundary or withheld endpoint."""
    h = _module('tests/unit/test_origins.py')
    if case in ('two-seeds', 'two-origins'):
        return _origin_pair(case)
    endpoint = {'opaque-one': 'unresolved', 'parent': 'e2', 'baseline': 'origin',
                'unqualified': 'origin', 'absent': None}[case]
    source = _pool('artifact', 'e', endpoint)
    q = source['inquiries'][0]
    q.update(dependency_dimensions=['acquisition'], seed_evidence_refs=['e'], seed_artifact_refs=['artifact'])
    source['evidence_references'] = h.cases.pool()['evidence_references']
    if case == 'absent':
        return source
    record = h.cases.by_id(source, endpoint)
    if case == 'parent':
        record['data']['artifact_ref'] = 'artifact'
    if case == 'opaque-one':
        record['data']['expected_kinds'] = ['origin_event']
    predicate = 'copies' if case == 'parent' else 'originates_from'
    source['assertions'].append(h.relation('edge0', predicate, 'e', endpoint))
    if case != 'opaque-one':
        h.add_coverage(source, ['e', endpoint])
    if case == 'baseline':
        h.add_boundary(source, role='reference_baseline')
    return source


def _origin_pair(case):
    h = _module('tests/unit/test_origins.py')
    shared = case == 'two-seeds'
    source = _pool('artifact', 'e', 'origin', 'e2' if shared else 'origin2')
    source['inquiries'][0].update(dependency_dimensions=['acquisition'], seed_evidence_refs=(
        ['e', 'e2'] if shared else ['e']), seed_artifact_refs=['artifact'])
    source['evidence_references'] = h.cases.pool()['evidence_references']
    if shared:
        h.cases.by_id(source, 'e2')['data']['artifact_ref'] = 'artifact'
    source['assertions'].append(h.relation('edge0', 'originates_from', 'e', 'origin'))
    source['assertions'].append(h.relation('edge1', 'originates_from',
                                            'e2' if shared else 'e', 'origin' if shared else 'origin2'))
    h.add_coverage(source, ['e', 'e2', 'origin'] if shared else ['e', 'origin', 'origin2'])
    h.add_boundary(source)
    if not shared:
        h.add_boundary(source, origin='origin2', identifier='boundary2')
    return source


def _compact_origin(*, frontier=False, unsupported=False, pair=None):
    """One identified seed and a withheld endpoint or an unsupported documentary claim."""
    source = _lineage(pair or ('opaque-one' if frontier else 'baseline'))
    q = source['inquiries'][0]
    q['seed_artifact_refs'] = []
    q['boundary'].update(description='Run', criterion='All')
    if frontier:
        source['records'].append({
            'id': 'z', 'kind': 'pipeline_record', 'provenance': copy.deepcopy(q['provenance']),
            'data': {'subject_ref': 'e', 'run_key': 'r', 'stage_key': 't', 'stage': 'admission',
                     'state': 'occurred', 'output_refs': ['artifact'], 'linkage_kind': 'use_record',
                     'observed_at': {'state': 'known', 'precision': 'instant', 'value': '2026-01-01T00:00:00Z'},
                     'detail': 'Admitted.'}})
    for row in source['inquiries'] + source['records'] + source['assertions']:
        row['provenance'].update(method='Log', qualifications=[])
        data = row.get('data', {})
        if row.get('kind') == 'artifact':
            data['checksums'] = []
        if data.get('assessment_kind') == 'coverage':
            data['details']['scope_note'] = 'Run'
        if data.get('assessment_kind') == 'origin_boundary':
            data['details'].update(boundary_role='documented_origin', termination_reason='End')
            if unsupported:
                row['provenance'].update(basis_kind='declaration', evidence_ref_ids=[])
    source['evidence_references'][0].update(excerpt='Supplied log.', scope_note='Run')
    names = {'inquiry': 'I', 'actor': 'a', 'claim': 'C', 'artifact': 'A', 'origin': 'O',
             'support': 's', 'coverage': 'K', 'boundary': 'b', 'edge0': 'x', 'unresolved': 'u',
             'edge1': 'y', 'boundary2': 'd', 'origin2': 'P', 'e2': 'f'}

    def small(item, key=''):
        if type(item) is list:
            return [small(x, key) for x in item]
        if type(item) is dict:
            return {k: small(v, k) for k, v in item.items()}
        if key == 'id' or key.endswith(('_ref', '_refs', '_ref_ids')):
            return names.get(item, item)
        return item

    return small(source)


ORIGIN_CASES = {
    'absent': lambda: _lineage('absent'),
    'parent': lambda: _lineage('parent'),
    'unqualified': lambda: _lineage('unqualified'),
    'baseline': lambda: _lineage('baseline'),
    'two-seeds': lambda: _compact_origin(pair='two-seeds'),
    'two-origins': lambda: _compact_origin(pair='two-origins'),
    'frontier': lambda: _compact_origin(frontier=True),
    'documented': _compact_origin,
    'unsupported': lambda: _compact_origin(unsupported=True),
}


ORIGIN_ROWS = {
    '006-P': ('two-origins', 'Two reached origin IDs backed by the two distinct paths.'),
    '006-N': ('frontier', 'A withheld expected OriginEvent cannot increment the reached count.'),
    '006-M': ('frontier', 'Zero reached with one supplied frontier and an unresolved branch.'),
    '006-B': ('two-seeds', 'Two paths converge on one origin, counted once.'),
    '007-P': ('two-origins', 'Both supplied boundaries independently qualify.'),
    '007-N': ('unsupported', 'Withdrawing documentary support leaves the label but zero qualified boundaries.'),
    '007-M': ('unqualified', 'Available zero despite a reached OriginEvent lacking an assessment.'),
    '007-B': ('baseline', 'A qualified reference baseline is not a documentary origin.'),
    '008-P': ('two-origins', 'Both native origin boundaries retain scope, coverage and support.'),
    '008-N': ('baseline', 'Relabeling a baseline as a documentary origin is rejected.'),
    '008-M': ('absent', 'The explicit empty boundary inventory creates no root.'),
    '008-B': ('unsupported', 'The native label remains visible beside its failed qualification.'),
    '013-P': ('two-seeds', 'Both seed rows retain a path to the shared origin.'),
    '013-N': ('absent', 'An Artifact binding without an acquisition edge cannot create a membership.'),
    '013-M': ('frontier', 'Retain the unresolved seed with an empty origin list.'),
    '013-B': ('two-origins', 'The same seed reaches two distinct documentary parents.'),
    '014-P': ('two-seeds', 'The one bucket has exactly two distinct contributions.'),
    '014-N': ('two-origins', 'Reject normalizing overlapping root counts into exclusive shares.'),
    '014-M': ('frontier', 'Full N is one, with no documentary incidence, never a known-only N.'),
    '014-B': ('two-origins', 'Two incidences on a single seed are nonexclusive and sum to 2/1.'),
    '015-P': ('reference', 'All five categories and the unique single-origin membership.'),
    '015-N': ('frontier', 'Reject a documentary single-origin assignment for the unresolved seed.'),
    '015-M': ('absent', 'Keep the seed with no parent in the unresolved category.'),
    '015-B': ('two-origins', 'The unique seed occupies only the multiple documentary origin bucket.'),
    '016-P': ('two-origins', 'A fully known multi-origin seed is resolved.'),
    '016-N': ('frontier', 'Dropping the unresolved seed changes the full denominator.'),
    '016-M': ('pair', 'With no seed contributions there is no point fraction.'),
    '016-B': ('two-origins', 'Documentary resolution 1/1 coexists with unavailable HHI.'),
    '017-P': ('two-seeds', 'Two sources of contribution in one bucket give the unreduced ratio 4/4.'),
    '017-N': ('two-origins', 'Reject an invented fractional allocation to obtain an HHI.'),
    '017-M': ('frontier', 'Unknown endpoint and incomplete upstream coverage withhold HHI.'),
    '017-B': ('pair', 'A submitted pair is not the missing seed denominator.'),
    '018-P': ('parent', 'A documentary copy has one inherited-only seed.'),
    '018-N': ('parent', 'An evidence-only link cannot be reclassified as mixed.'),
    '018-M': ('frontier', 'The immediate unknown occupies its own fourth bucket.'),
    '018-B': ('unqualified', 'A known direct link survives a missing distant qualification.'),
    '019-P': ('parent', 'Inherited-only seed fraction is one of one.'),
    '019-N': ('parent', 'Overcounting the one seed by path occurrences must fail.'),
    '019-M': ('frontier', 'Unknown immediate classification excludes an interval endpoint as a point.'),
    '019-B': ('pair', 'Empty seed population gives no inherited-only ratio.'),
    '020-P': ('frontier', 'One unresolved immediate seed gives finite completion from 0/1 to 1/1.'),
    '020-N': ('frontier', 'Reject a confidence interval label for finite completion.'),
    '020-M': ('pair', 'No endpoints for the empty seed population.'),
    '020-B': ('reference', 'A fully classified immediate layer needs no interval.'),
    '021-P': ('frontier', 'Exactly the one withheld reference, with its typed population.'),
    '021-N': ('frontier', 'Reject counting the same endpoint twice for its multiple gap mentions.'),
    '021-M': ('reference', 'Available zero frontiers in the completed acquisition trace.'),
    '021-B': ('frontier', 'One typed opaque position does not enumerate unobserved roots.'),
    '022-P': ('unqualified', 'Only the finite OriginEvent terminal lacks a boundary.'),
    '022-N': ('unqualified', 'Reject dropping the parentless terminal as if it were qualified.'),
    '022-M': ('unqualified', 'Coverage remains visible without documentary termination.'),
    '022-B': ('baseline', 'A baseline and an unqualified terminal have different meanings.'),
    '023-P': ('frontier', 'One affected seed and a separately identified frontier.'),
    '023-N': ('parent', 'Reject copying zero frontiers into the nonzero affected-seed count.'),
    '023-M': ('absent', 'The completed finite population includes the parentless seed.'),
    '023-B': ('parent', 'One affected seed coexists with a one-of-one immediate inheritance result.'),
    '024-P': ('frontier', 'Preserve withheld identity, expected kind, path, coverage and reason.'),
    '024-N': ('frontier', 'Removing the withheld reference cannot complete the branch.'),
    '024-M': ('absent', 'Sparse supplied history remains valid without an invented endpoint.'),
    '024-B': ('frontier', 'The withheld ID remains stable and the private protected key stays absent.'),
}
ORIGIN_DELTAS = {'007-N': 'documented'}


def _check_origin_pair(doc, case):
    """Transposed two-by-one versus one-by-two finite incidence tables."""
    shared = case == 'two-seeds'
    seeds, origins = (['e', 'f'], ['O']) if shared else (['e'], ['O', 'P'])
    n = len(seeds)

    def row(i):
        r = _one(doc, _FIELD[i][0])
        assert _scope(doc, r)['dependency_dimension'] == 'acquisition'
        assert _ids(_scope(doc, r)['claim_refs']) == ['C']
        return r

    for index in (6, 7):
        count = row(index)
        assert count['value'] == len(origins)
        _origin_population(doc, count, origins)
        paths = {tuple(_ids([node['ref'] for node in c['nodes']]))
                 for ref in count['witness_refs'] for c in _lookup(doc, 'findings', ref)['witness']['components']
                 if c.get('kind') == 'path'}
        assert paths == {(seed, origin) for seed in seeds for origin in origins}
    boundaries = row(8)['value']['records']
    assert _ids([e['source'] for e in boundaries]) == (['b'] if shared else ['b', 'd'])
    for boundary, origin in zip(boundaries, origins):
        assert boundary['fields']['qualification_state'] == 'met'
        native = boundary['fields']['native_record']
        assert native['data']['subject_refs'] == [origin]
        assert native['data']['details']['boundary_role'] == 'documented_origin'
        assert native['data']['details']['coverage_ref'] == 'K'
        assert native['provenance']['evidence_ref_ids'] == ['s']
    for index in (13, 14):
        incidence = row(index)
        value = incidence['value']
        assert value['total'] == n and value['nonexclusive'] is True
        assert value['population_ref'] == _origin_population(doc, incidence, seeds)
        assert [(m['member_ref']['identifier'], _ids(m['origin_refs']))
                for m in value['memberships']] == [(seed, origins) for seed in seeds]
        assert [(b['origin_ref']['identifier'], b['count'], _ids(b['member_refs']))
                for b in value['origin_counts']] == [(origin, n, seeds) for origin in origins]
        assert sum(b['count'] for b in value['origin_counts']) == 2
    labels = ['unresolved_or_conflicted', 'contains_baseline_or_scope_cut', 'contains_declared_origin',
              'multiple_documented_origins', 'single_documented_origin']
    _origin_partition(row(15)['value'], labels, labels[4 if shared else 3],
                      _origin_population(doc, row(15), seeds), seeds)
    assert row(16)['value'] == {'numerator': n, 'denominator': n}
    _origin_population(doc, row(17), seeds)
    if shared:
        assert row(17)['value'] == {'numerator': 4, 'denominator': 4}
    else:
        assert row(17)['value'] is None and row(17)['result_state'] == 'unavailable'
        assert 'multi_origin_unallocated' in _codes(doc, row(17))


def _origin_population(doc, row, members):
    pop = _pop(doc, row)
    assert pop['membership_state'] == 'enumerated_for_scope'
    assert _ids(pop['member_refs']) == members
    assert all(ref['collection'] == 'records' and ref['selector'] is None for ref in pop['member_refs'])
    return pop['id']


def _origin_partition(value, labels, assigned, population, seeds):
    assert value['population_ref'] == population and value['total'] == len(seeds)
    categories = value['categories']
    assert [c['label'] for c in categories] == labels
    for entry in categories:
        members = seeds if entry['label'] == assigned else []
        assert entry['count'] == len(members) and _ids(entry['member_refs']) == members


def _origin_check(code, doc, case):
    if case in ('two-seeds', 'two-origins'):
        _check_origin_pair(doc, case)
        return
    number = int(code[:3])

    def result(index):
        r = _one(doc, _FIELD[index][0])
        scope = _scope(doc, r)
        assert scope['graph_view'] == 'claim_origin' and scope['dependency_dimension'] == 'acquisition'
        return r

    row = result(number)
    if case == 'pair':
        assert row['result_state'] == 'unavailable' and row['value'] is None
        assert {'no_seed_contributions', 'zero_denominator'} <= _codes(doc, row)
        assert _pop(doc, row)['member_refs'] == []
        return
    seed = 'P4-E1' if case == 'reference' else 'e'
    seeds = [seed]
    path_end = {'reference': 'P4-O1', 'documented': 'O', 'unsupported': 'O',
                'frontier': 'u', 'unqualified': 'origin', 'baseline': 'origin',
                'parent': 'e2', 'absent': 'e'}[case]
    documentary = case in ('reference', 'documented')
    reached = [] if case in ('parent', 'absent', 'frontier') else [path_end]
    documented = reached if documentary else []
    terminals = [path_end] if case in ('parent', 'unqualified', 'unsupported', 'absent') else []
    frontiers = ['u'] if case == 'frontier' else []
    affected = seeds if terminals or frontiers else []
    for index, expected in ((6, reached), (7, documented), (21, frontiers),
                            (22, terminals), (23, affected)):
        count = result(index)
        assert count['result_state'] == 'available'
        assert type(count['value']) is int and count['value'] == len(expected)
        _origin_population(doc, count, expected)
    witnesses = [_lookup(doc, 'findings', ref) for ref in result(6)['witness_refs']]
    paths = [part for w in witnesses for part in w['witness']['components']
             if part['type'] == 'graph_witness' and part['kind'] == 'path']
    assert any([n['ref']['identifier'] for n in path['nodes']] == (
        [seed] if seed == path_end else [seed, path_end]) for path in paths)
    if case == 'frontier':
        assert {'unknown_endpoint', 'upstream_coverage_incomplete'} <= _codes(doc, result(6))
    if number <= 8:
        boundary = result(8)
        entries = boundary['value']['records']
        if not documentary and case not in ('baseline', 'unsupported'):
            assert entries == []
            return
        entry, = entries
        identifier = {'reference': 'P4-BOUND', 'baseline': 'boundary'}.get(case, 'b')
        assert entry['source']['identifier'] == identifier
        fields = entry['fields']
        original = next(a for a in _CASES[case]()['assertions'] if a['id'] == identifier)
        assert fields['native_record'] == original
        assert original['data']['subject_refs'] == reached
        details = original['data']['details']
        assert details['dimension'] == 'acquisition'
        assert details['boundary_role'] == ('reference_baseline' if case == 'baseline' else 'documented_origin')
        assert details['coverage_ref'] in _ids(_scope(doc, boundary)['coverage_refs'])
        if case == 'unsupported':
            assert fields['qualification_state'] == 'unmet'
            assert 'support_uninspectable' in _codes(doc, result(7))
            assert original['provenance']['evidence_ref_ids'] == []
        else:
            assert fields['qualification_state'] == 'met' and original['provenance']['evidence_ref_ids']
        return
    if 13 <= number <= 17:
        for index in (13, 14):
            incidence = result(index)
            value = incidence['value']
            assert value['population_ref'] == _origin_population(doc, incidence, seeds)
            assert value['nonexclusive'] is True and value['total'] == len(seeds)
            assert [(m['member_ref']['identifier'], _ids(m['origin_refs']))
                    for m in value['memberships']] == [(seed, documented)]
            assert [(b['origin_ref']['identifier'], b['count'], _ids(b['member_refs']))
                    for b in value['origin_counts']] == [(origin, 1, seeds) for origin in documented]
        labels = ['unresolved_or_conflicted', 'contains_baseline_or_scope_cut', 'contains_declared_origin',
                  'multiple_documented_origins', 'single_documented_origin']
        disposition = labels[4] if documentary else labels[1] if case == 'baseline' else labels[0]
        assigned = result(15)
        _origin_partition(assigned['value'], labels, disposition,
                          _origin_population(doc, assigned, seeds), seeds)
        for index in (16, 17):
            _origin_population(doc, result(index), seeds)
        assert result(16)['value'] == {'numerator': int(documentary), 'denominator': 1}
        hhi = result(17)
        if documentary:
            assert hhi['value'] == {'numerator': 1, 'denominator': 1}
        else:
            assert hhi['value'] is None and hhi['result_state'] == 'unavailable'
            if case == 'frontier':
                assert {'unknown_endpoint', 'upstream_coverage_incomplete'} <= _codes(doc, hhi)
        return
    if 18 <= number <= 20 or number == 23:
        partition, fraction, interval = (result(i) for i in (18, 19, 20))
        labels = ['inherited_only_at_evidence_layer', 'direct_origin_link_only',
                  'mixed_direct_and_inherited', 'unresolved_at_evidence_layer']
        unresolved = case in ('frontier', 'absent')
        bucket = labels[3] if unresolved else labels[0] if case == 'parent' else labels[1]
        population = _origin_population(doc, partition, seeds)
        _origin_partition(partition['value'], labels, bucket, population, seeds)
        if unresolved:
            assert fraction['value'] is None and fraction['result_state'] == 'unavailable'
            assert interval['value'] == {'interval_kind': 'finite_record_completion',
                'lower': {'numerator': 0, 'denominator': 1}, 'upper': {'numerator': 1, 'denominator': 1},
                'population_ref': population, 'partition': partition['value']}
        else:
            assert fraction['value'] == {'numerator': int(case == 'parent'), 'denominator': 1}
            assert interval['result_state'] == 'not_applicable'
            assert 'completion_interval_not_needed' in _codes(doc, interval)
        return
    assert number in (21, 22, 24)
    gaps = result(24)['value']['records']
    if not affected:
        assert gaps == []
        return
    entry, = gaps
    fields = entry['fields']
    assert entry['source']['identifier'] == fields['seed_ref']['identifier'] == seed
    assert fields['dimension'] == 'acquisition'
    assert [f['id'] for f in fields['frontiers']] == frontiers
    reasons = {g['source']['identifier']: g['reason_codes'] for g in fields['gaps']}
    if case == 'frontier':
        withheld, = fields['frontiers']
        assert withheld['kind'] == 'unresolved_reference' and withheld['data']['reason'] == 'withheld'
        assert withheld['data']['expected_kinds'] == ['origin_event']
        assert 'protected_key' not in withheld['data']
        assert 'unknown_endpoint' in reasons['u'] and 'unknown_endpoint' in reasons['x']
        assert 'upstream_coverage_incomplete' in reasons[seed]
        path, = fields['witness_paths']
        assert _ids(path['nodes']) == ['e', 'u'] and _ids(path['assertions']) == ['x']
        assert fields['coverage'] == []
    else:
        assert any('unqualified_origin_boundary' in g['reason_codes'] for g in fields['gaps'])
        if case == 'unqualified':
            assert fields['coverage'][0]['qualification_state'] == 'met'
            assert fields['coverage'][0]['coverage_ref']['identifier'] == 'coverage'


def _origin_mutate(code, doc):
    number = int(code[:3])
    row = _one(doc, _FIELD[number][0])
    value = row['value']
    if number in (6, 21, 22, 23):
        row['value'] += -1 if number in (22, 23) else 1
    elif number == 8:
        value['records'][0]['fields']['native_record']['data']['details']['boundary_role'] = 'documented_origin'
    elif number == 13:
        value['memberships'][0]['origin_refs'].append({'collection': 'records',
            'identifier': 'artifact', 'selector': None})
    elif number == 14:
        value['nonexclusive'] = False
    elif number in (15, 18):
        index = 4 if number == 15 else 2
        value['categories'][index]['member_refs'] = [{'collection': 'records', 'identifier': 'e', 'selector': None}]
    elif number == 16:
        value['denominator'] = 0
    elif number == 17:
        row['value'] = {'numerator': 1, 'denominator': 2}
    elif number == 19:
        value['numerator'] += 1
    elif number == 20:
        value['interval_kind'] = 'confidence_interval'
    else:
        assert number == 24
        value['records'][0]['fields']['frontiers'] = []


def _comparison(kind):
    h = _module('tests/unit/test_origins.py')
    source = _case('P4-DECLARED-ORIGIN-PAIR')
    assessment, = source['assertions']
    data = assessment['data']
    detail = data['details']
    if kind == 'triple':
        third = dict(copy.deepcopy(source['records'][-1]), id='third')
        third['data']['event_key'] = 'third'
        source['records'].append(third)
        data['subject_refs'].append('third')
        detail['comparison_form'] = 'setwise'
        return source
    if kind in ('overlap', 'contrary'):
        if kind == 'overlap':
            source['records'] = _comparison('triple')['records']
        second = dict(copy.deepcopy(assessment), id='second')
        if kind == 'overlap':
            second['data']['subject_refs'] = ['origin2', 'third']
        else:
            second['data']['details']['conclusion'] = 'shared_dependency'
        source['assertions'].append(second)
        return source
    source['evidence_references'] = h.cases.pool()['evidence_references']
    if kind == 'models':
        rows = _pool('model', 'model2')['records'][-2:]
        source['records'] = source['records'][:3] + rows
        data['subject_refs'] = [r['id'] for r in rows]
        detail.update(dimension='analytical_method', unexamined_dimensions=[
            'acquisition', 'model_ancestry', 'evaluation_rubric', 'organizational_control'])
        source['inquiries'][0]['dependency_dimensions'] = ['analytical_method']
    members = data['subject_refs']
    h.add_coverage(source, members, subjects=members, predicates=() if kind == 'models' else ('depends_on',),
                   dimension=detail['dimension'], identifier='compare')
    examined = []
    if kind != 'models':
        for index, member in enumerate(members):
            name = 'boundary' + str(index)
            h.add_boundary(source, origin=member, identifier=name, coverage='compare')
            examined.append(name)
    detail.update(coverage_ref='compare', examined_dependency_refs=examined + ['compare'])
    assessment['gaps'] = []
    h.supplied(assessment)
    if kind == 'weak':
        assessment['provenance'].update(basis_kind='declaration', evidence_ref_ids=[])
    return source


COMP_CASES = {key: (lambda key=key: _comparison(key)) for key in (
    'triple', 'overlap', 'contrary', 'models', 'strong', 'weak')}

COMP_ROWS = {
    '009-P': ('strong', 'Two named origins in one submitted pair, scoped to its assessment.'),
    '009-N': ('overlap', 'Overlapping pairs cannot be summed into a four-member assessment.'),
    '009-M': ('reference', 'No assessment means unavailable, not an empty submitted set.'),
    '009-B': ('triple', 'Three explicit setwise members survive weak documentation.'),
    '010-P': ('strong', 'Two qualified acquisition processes with four unexamined dimensions.'),
    '010-N': ('weak', 'Self-declaration alone removes qualification without changing subjects.'),
    '010-M': ('reference', 'The missing process comparison has its own blocker.'),
    '010-B': ('tail-compare', 'Two Evaluation procedures qualify only in analytical method.'),
    '011-P': ('strong', 'Both pair members have the two required documented origin boundaries.'),
    '011-N': ('models', 'Two model procedures cannot substitute for origin subjects.'),
    '011-M': ('triple', 'Unqualified origin boundaries withhold the three-member count.'),
    '011-B': ('tail-compare', 'A process qualification on Evaluations is not an origin count.'),
    '012-P': ('strong', 'Native conclusion, provenance, examined assertions and coverage preserved.'),
    '012-N': ('contrary', 'Removing the contrary dependence record must fail.'),
    '012-M': ('reference', 'No supplied independence assessment, no invented member.'),
    '012-B': ('contrary', 'Both differing conclusions remain under both assessment scopes.'),
}
COMP_DELTAS = {'010-N': 'strong'}


def _comp_check(code, doc, case):
    keys = [_FIELD[i][0] for i in range(9, 13)]
    if case == 'reference':
        for name in keys[:3]:
            r = _one(doc, name)
            assert r['result_state'] == 'unavailable' and r['value'] is None
            assert 'missing_comparison_assessment' in _codes(doc, r)
        assert _one(doc, keys[3])['value'] == {'records': []}
        return
    if case == 'tail-compare':
        _tail_comparison_check(doc, case)
        row = _one(doc, keys[2])
        assert _scope(doc, row)['dependency_dimension'] == 'analytical_method'
        assert row['result_state'] == 'not_applicable' and row['value'] is None
        assert 'no_applicable_subject' in _codes(doc, row)
        return
    source = COMP_CASES[case]()
    supplied = {a['id']: a for a in source['assertions']}
    pairs = {'comparison': ['origin', 'origin2']}
    if case == 'triple':
        pairs['comparison'].append('third')
    elif case in ('overlap', 'contrary'):
        pairs['second'] = ['origin2', 'third'] if case == 'overlap' else ['origin', 'origin2']
    elif case == 'models':
        pairs['comparison'] = ['model', 'model2']
    for key in keys:
        assert len(_rows(doc, key)) == len(pairs)
    for owner, members in pairs.items():
        def selected(name):
            row, = [r for r in _rows(doc, name) if _ids(_scope(doc, r)['target_refs']) == [owner]]
            return row

        submitted, process, origin, disclosures = map(selected, keys)
        assert {r['scope_ref'] for r in (submitted, process, origin)} == {disclosures['scope_ref']}
        scope = _scope(doc, submitted)
        assert _ids(scope['claim_refs']) == ['claim']
        assert scope['dependency_dimension'] == ('analytical_method' if case == 'models' else 'acquisition')
        for row in (submitted, process, origin):
            assert _ids(_pop(doc, row)['member_refs']) == members
        assert submitted['value'] == len(members)
        entries = disclosures['value']['records']
        by_source = {r['source']['identifier']: r['fields'] for r in entries}
        assert len(entries) == len(by_source)
        expected = {owner} if case == 'overlap' else set(supplied)
        assert set(by_source) == expected
        for name in expected:
            assert by_source[name]['native_record'] == supplied[name]
        native = by_source[owner]['native_record']['data']
        assert native['subject_refs'] == members
        assert native['details']['comparison_form'] == ('setwise' if case == 'triple' else 'pairwise')
        assert len(native['details']['unexamined_dimensions']) == 4
        if case in ('strong', 'models'):
            assert process['value'] == 2 and by_source[owner]['process_qualification_state'] == 'met'
            if case == 'strong':
                assert origin['value'] == 2 and by_source[owner]['origin_qualification_state'] == 'met'
                assert _ids(scope['coverage_refs']) == ['compare']
                for i, member in enumerate(members):
                    boundary = by_source['boundary' + str(i)]['native_record']['data']
                    assert boundary['subject_refs'] == [member]
                    assert boundary['details']['boundary_role'] == 'documented_origin'
                witness, = [_lookup(doc, 'findings', ref) for ref in process['witness_refs']]
                assert witness['condition_code'] == 'scoped_no_witness'
                assert witness['threat_family_refs'] == [] and witness['scope_ref'] == process['scope_ref']
                trace, = witness['witness']['components']
                assert trace['kind'] == 'complete_trace' and not trace['examined_edges']
                assert [n['ref']['identifier'] for n in trace['terminals']] == members
            else:
                assert origin['value'] is None and origin['result_state'] == 'not_applicable'
                assert 'no_applicable_subject' in _codes(doc, origin)
        else:
            assert process['value'] is None and origin['value'] is None
            assert by_source[owner]['process_qualification_state'] != 'met'
            assert 'documentary_basis_incomplete' in _codes(doc, process)
            if case == 'triple':
                assert 'unqualified_origin_boundary' in _codes(doc, origin)
            if case == 'contrary' and owner == 'comparison':
                assert 'premise_disputed' in _codes(doc, process)


def _comp_mutate(code, doc):
    if code == '009-N':
        _rows(doc, _FIELD[9][0])[0]['value'] = 4
    elif code == '011-N':
        _one(doc, _FIELD[11][0])['value'] = 2
    else:
        assert code == '012-N'
        row = next(r for r in _rows(doc, _FIELD[12][0]) if _ids(_scope(doc, r)['target_refs']) == ['comparison'])
        entries = row['value']['records']
        entries.remove(next(r for r in entries if r['source']['identifier'] == 'second'))


def _mid_eval(kind):
    """Finite generator/judge graph, no implied coverage from supplied role labels."""
    owner = _module('tests/unit/test_evaluator_lineage.py')
    shared = kind in ('ancestor', 'removed', 'loop')
    source = owner.small(edges=(('left', 'model_derived_from', 'model', 'model3'),))
    keep = {'actor', 'claim', 'model', 'model3', 'evaluation'}
    if not shared:
        keep.add('model2')
    source['records'] = [r for r in source['records'] if r['id'] in keep]
    source['inquiries'][0].update(seed_evidence_refs=[], seed_artifact_refs=[], coverage_assertion_refs=[],
                                  dependency_dimensions=[] if kind == 'role' else ['model_ancestry'])
    source['assertions'] = source['assertions'][:1] if kind in ('ancestor', 'loop') else []
    source['evidence_references'] = []
    rows = {r['id']: r for r in source['records']}
    for r in source['records'] + source['assertions']:
        r['provenance'] = copy.deepcopy(rows['actor']['provenance'])
    evaluation = rows['evaluation']
    evaluation['data']['result_refs'] = []
    bindings = evaluation['data']['role_bindings']
    for binding in bindings:
        binding['evidence_ref_ids'] = []
    if shared:
        bindings[1]['object_ref'] = 'model'
    if kind == 'loop':
        source['assertions'][0]['data']['to_ref'] = 'model'
    if kind == 'case':
        rows['model2']['data']['family_label'] = 'f'
    if kind == 'label-gap':
        rows['model2']['data'].update(family_label=None, model_key='F')
        rows['model2']['gaps'] = [{'field': 'data.family_label', 'reason': 'not_recorded',
                                   'detail': 'Family exposure unexamined; no provider fallback.'}]
    if kind == 'role':
        bindings.pop()
        evaluation['gaps'] = [{'field': 'data.role_bindings', 'reason': 'not_recorded',
                               'detail': 'No judge was supplied.'}]
    if kind == 'actor':
        for binding in bindings:
            binding['object_ref'] = 'actor'
    return source


def _mid_ext(kind):
    owner = _module('tests/unit/test_presence.py')
    source = owner.small_presence()
    source['inquiries'][0].update(seed_evidence_refs=[], seed_artifact_refs=[], dependency_dimensions=[])
    by_id = {r['id']: r for r in source['records']}
    row = by_id['pa']
    if kind in ('internal', 'stages'):
        for key, stage, state in (('save', 'preservation', 'occurred'),
                                  ('select', 'selection', 'did_not_occur'),
                                  ('use', 'influence', 'did_not_occur')):
            item = copy.deepcopy(row)
            item['id'] = key
            item['data'].update(stage_key=key, stage=stage, state=state,
                                output_refs=['e'] if state == 'occurred' else [], detail=stage)
            source['records'].append(item)
    if kind == 'internal':
        other = copy.deepcopy(by_id['e'])
        other['id'] = 'e2'
        extra = copy.deepcopy(row)
        extra['id'] = 'extra'
        extra['data']['subject_ref'] = 'e2'
        internal = copy.deepcopy(source['assertions'][0])
        internal['id'] = 'int'
        internal['data']['subject_refs'] = ['e2']
        internal['data']['details'].update(conclusion='internal', grounding_basis='Inside the declared boundary.')
        source['assertions'].append(internal)
        source['records'].extend([other, extra])
    if kind == 'stages':
        source['inquiries'][0].update(seed_evidence_refs=['e'], seed_artifact_refs=['artifact'])
        source['assertions'] = []
        by_id['artifact']['data'].update(locators=['https://example.invalid/new-external-source'],
                                       published_at=owner.h.known('2026-01-10T08:00:00Z'))
        by_id['actor']['data']['display_name'] = 'Independent human external reviewer'
    if kind in ('repeat', 'retry'):
        source['inquiries'][0].update(seed_evidence_refs=['e'], seed_artifact_refs=['artifact'])
        row['data'].update(stage='influence', stage_key='use', detail='Supplied use')
        for key, state in (('again', 'did_not_occur'), ('unclear', 'unknown')):
            another = copy.deepcopy(row)
            another['id'] = key
            another['data'].update(state=state, output_refs=[],
                                   stage_key='retry' if kind == 'retry' and key == 'again' else 'use',
                                   linkage_kind='unspecified' if state == 'unknown' else 'use_record')
            source['records'].append(another)
    if kind == 'gap':
        assessment = source['assertions'][0]
        assessment['data']['details']['grounding_basis'] = None
        assessment['gaps'] = [{'field': 'data.details.grounding_basis', 'reason': 'not_recorded',
                               'detail': 'Grounding is missing.'}]
        source['records'].remove(row)
    return source


def _mid_stage(kind):
    """Shrink the fictional stage matrix and its explicit enumerations together."""
    owner = _module('tests/unit/test_pipeline_cohorts.py')
    source = owner.small()
    letters = 'ACE' if kind == 'use' else 'AF' if kind in ('fraction', 'denied') else 'AB'
    stages = {'selection', 'admission'}
    if kind == 'use':
        stages = {'influence'}
    if kind in ('single', 'competing', 'both'):
        letters = 'A'
    if kind == 'both':
        stages.add('preservation')
    if kind == 'competing':
        owner.competing_baseline(source)
    if kind in ('missing', 'multi', 'negative'):
        stages = {'selection'}
    if kind in ('missing', 'interval', 'changed'):
        source['records'] = [r for r in source['records'] if r['id'] != 'H7-PS-B']
    if kind == 'changed':
        source['records'] = [r for r in source['records'] if r['id'] != 'H7-PA-B']
    if kind == 'denied':
        owner.observed(source, 'H7-PA-F', 'did_not_occur')
    if kind == 'negative':
        for letter in letters:
            owner.observed(source, 'H7-PS-' + letter, 'did_not_occur')
    if kind == 'multi':
        owner.observed(source, 'H7-PS-B', 'unknown')
        owner.duplicate(source, 'H7-PS-A', 'dupe-A', 'unknown')
        owner.duplicate(source, 'H7-PS-B', 'yes-B', 'occurred')
        owner.duplicate(source, 'H7-PS-B', 'no-B', 'did_not_occur')
    members = ['H7-E' + letter for letter in letters]
    keep = set(members) | {'H7-C1', 'H7-PREP', 'H7-ANSWER', 'H7-DOC-PIPE'}
    source['records'] = [r for r in source['records'] if r['id'] in keep or
                         (r['kind'] == 'pipeline_record' and r['data']['stage'] in stages and
                          r['data']['subject_ref'] in members)]
    record_ids = {r['id'] for r in source['records']}
    source['assertions'] = [a for a in source['assertions'] if a['data']['subject_refs'][0] in record_ids]
    for a in source['assertions']:
        mismatch = kind == 'changed' and a['id'] == 'H7-COV-ADM'
        a['data']['details']['member_refs'] = ['H7-EA'] if mismatch else members.copy()
    source['inquiries'][0]['coverage_assertion_refs'] = [a['id'] for a in source['assertions']]
    return source


def _mid_ids(refs):
    return [r['identifier'] for r in refs]


def _mid_target(doc, field, target):
    scopes = {s['id'] for s in doc['scopes'] if target in _mid_ids(s['target_refs'])}
    selected = [r for r in _rows(doc, field) if r['scope_ref'] in scopes]
    assert len(selected) == 1
    return selected[0]


def _mid_fields(row):
    assert row['execution_state'] == 'completed' and row['result_state'] == 'available'
    records = row['value']['records']
    fields = {rec['source']['identifier']: rec['fields'] for rec in records}
    assert len(fields) == len(records)
    return fields


def _mid_null(doc, row, reason, state='unavailable'):
    assert (row['execution_state'], row['result_state'], row['value']) == ('completed', state, None)
    assert reason in _codes(doc, row)


def _mid_components(doc, row):
    assert row['value']['witness_refs'] == row['witness_refs']
    findings = [_lookup(doc, 'findings', ref) for ref in row['witness_refs']]
    assert all(f['scope_ref'] == row['scope_ref'] for f in findings)
    return [w for f in findings for w in f['witness']['components']]


def _mid_eval_check(code, doc, case):
    count = _one(doc, 'shared_recorded_ancestor_count')
    if case == 'mid-role':
        _mid_null(doc, count, 'roles_incomplete')
        return
    family = _one(doc, 'matching_family_label_count')
    disclosure = _one(doc, 'evaluator_overlap_disclosures')
    fields = _mid_fields(disclosure)
    pair = fields['evaluation']
    same = case in ('mid-ancestor', 'mid-removed', 'mid-loop')
    left = 'actor' if case == 'mid-actor' else 'model'
    right = left if same or case == 'mid-actor' else 'model2'
    ancestors = ['model3'] if case == 'mid-ancestor' else []
    labels = ['F'] if same or case == 'mid-family' else []
    assert pair['roles_complete'] and pair['roles'] == ['generator', 'judge']
    assert _mid_ids(pair['left_object_refs']) == [left]
    assert _mid_ids(pair['right_object_refs']) == [right]
    assert _mid_ids(pair['shared_object_refs']) == ([left] if left == right else [])
    assert pair['native_record']['data']['target_refs'] == ['claim']
    assert _mid_ids(pair['common_ancestor_refs']) == ancestors
    assert pair['matching_family_labels'] == labels
    assert (count['result_state'], count['value']) == ('available', len(ancestors))
    assert (family['result_state'], family['value']) == ('available', len(labels))
    assert _mid_ids(_pop(doc, count)['member_refs']) == ancestors
    assert _pop(doc, family)['member_refs'] == [
        {'collection': 'records', 'identifier': 'model', 'selector': 'data.family_label'} for _ in labels]
    assert 'upstream_coverage_incomplete' in _codes(doc, count) & _codes(doc, disclosure)
    checks = [_lookup(doc, 'checks', key) for key in disclosure['check_refs']]
    assert [c['state'] for c in checks if c['check_id'] == 'PC06'] == ['unknown']
    assert 'independence' in disclosure['interpretation_limit']
    if case == 'mid-label-gap':
        native = fields['model2']['native_record']
        assert native['data']['family_label'] is None and native['data']['model_key'] == 'F'
        assert [g['field'] for g in native['gaps']] == ['data.family_label']
        assert _mid_ids(pair['missing_family_model_refs']) == ['model2']
        assert 'context_withheld_or_unavailable' in _codes(doc, family)
    if case == 'mid-actor':
        assert fields['actor']['native_record']['kind'] == 'actor'
    if not code.startswith('028'):
        return
    row = _one(doc, 'evaluator_overlap_witnesses')
    assert (row['execution_state'], row['result_state']) == ('completed', 'available')
    assert 'upstream_coverage_incomplete' in _codes(doc, row)
    components = _mid_components(doc, row)
    paths = [(w['kind'], tuple(n['ref']['identifier'] for n in w['nodes']),
              tuple(edge['source_ref']['identifier'] for edge in w['edges']))
             for w in components if w['kind'] in ('path', 'cycle')]
    if code == '028-P':
        assert paths == [('path', ('model', 'model3'), ('left',))] * 2
    elif code == '028-B':
        assert paths == [('cycle', ('model', 'model'), ('left',))]
        assert 'lineage_cycle' in _codes(doc, row)
    else:
        assert not paths
        if code == '028-M':
            assert not row['witness_refs'] and 'inspected' in row['interpretation_limit']
        else:
            assert any(w['kind'] == 'members' for w in components)


def _mid_ext_check(code, doc, case):
    assessments = 'externality_assessment_disclosures'
    links = 'externality_stage_links'
    if code == '029-N':
        _mid_null(doc, _one(doc, assessments), 'externality_unestablished')
        return
    source = MID_CASES[case]()
    inputs = {r['id']: r for r in source['records'] + source['assertions']}
    if case == 'mid-gap':
        row = _one(doc, assessments)
        fields = _mid_fields(row)
        assert set(fields) == {'ext'} and fields['ext']['native_record'] == inputs['ext']
        assert 'externality_unestablished' in _codes(doc, row)
        assert fields['ext']['qualified_externality'] == 'unavailable'
        assert _mid_fields(_one(doc, links)) == {}
        return
    if case == 'mid-internal':
        assert len(_rows(doc, assessments)) == len(_rows(doc, links)) == 2
        for key, subject, conclusion, expected in (
            ('ext', 'e', 'external', {'pa', 'save', 'select', 'use'}),
            ('int', 'e2', 'internal', {'extra'}),
        ):
            assessment = _mid_fields(_mid_target(doc, assessments, key))
            assert set(assessment) == {key} and assessment[key]['qualified_externality'] == 'available'
            native = assessment[key]['native_record']
            assert native == inputs[key] and native['data']['subject_refs'] == [subject]
            assert native['data']['details']['conclusion'] == conclusion
            assert native['data']['details']['boundary_inquiry_ref'] == 'inquiry'
            assert native['provenance']['evidence_ref_ids'] == ['support']
            stages = _mid_fields(_mid_target(doc, links, key))
            assert set(stages) == expected
            for name, fields in stages.items():
                assert _mid_ids(fields['externality_subject_refs']) == [subject]
                assert fields['mapping_assertion_refs'] == []
                assert fields['native_record'] == inputs[name]
                assert fields['native_record']['data']['subject_ref'] == subject
        return
    expected = {
        'mid-stages': [('pa',), ('save',), ('select',), ('use',)],
        'mid-repeat': [('again', 'pa', 'unclear')],
        'mid-retry': [('again',), ('pa', 'unclear')],
    }[case]
    groups = [_mid_fields(r) for r in _rows(doc, 'pipeline_stage_disclosures')]
    assert sorted(tuple(sorted(g)) for g in groups) == expected
    for group in groups:
        for key, fields in group.items():
            assert fields['native_record'] == inputs[key]
    if code == '030-B':
        direct = _mid_fields(_one(doc, links))
        assert set(direct) == {'again', 'pa', 'unclear'}
        for key, fields in direct.items():
            assert fields['native_record'] == inputs[key]
            assert fields['native_record']['data']['stage'] == 'influence'


def _mid_buckets(value, population, members, buckets):
    assert population['unit'] == 'pipeline_member'
    assert population['membership_state'] == 'enumerated_for_scope'
    assert _mid_ids(population['member_refs']) == ['H7-E' + m for m in members]
    assert value['population_ref'] == population['id'] and value['total'] == len(members)
    assert [(c['label'], c['count'], _mid_ids(c['member_refs'])) for c in value['categories']] == [
        (label, len(group), ['H7-E' + letter for letter in group]) for label, group in zip('YFU', buckets)]


def _mid_fraction(row, numerator, denominator):
    assert row['result_state'] == 'available'
    assert row['value'] == {'numerator': numerator, 'denominator': denominator}


def _mid_interval(doc, row, members, buckets, reason='stage_classification_unresolved'):
    assert row['result_state'] == 'available'
    assert reason in _codes(doc, row)
    value = row['value']
    population = _pop(doc, row)
    assert value['population_ref'] == population['id']
    assert value['interval_kind'] == 'finite_cohort_completion'
    assert value['lower'] == {'numerator': len(buckets[0]), 'denominator': len(members)}
    assert value['upper'] == {'numerator': len(buckets[0] + buckets[2]), 'denominator': len(members)}
    _mid_buckets(value['partition'], population, members, buckets)


def _mid_transition(doc, target, admissions, qualified, members):
    row = _mid_target(doc, 'cohort_transition_disclosures', target)
    fields = _mid_fields(row)
    anchors = {'H7-COV-ADM': ('admission', 'intake-1'), 'other-intake-coverage': ('admission', 'intake-2'),
               'H7-COV-SEL': ('selection', 'select-1'), 'H7-COV-PRES': ('preservation', 'store-1'),
               'H7-COV-USE': ('influence', 'answer-use-1')}
    assert set(fields) == {target, *admissions}
    assert set(_mid_ids(_scope(doc, row)['coverage_refs'])) == ({target, *admissions} if qualified else {target})
    assert ('transition_baseline_unestablished' in _codes(doc, row)) == (not qualified)
    for key, item in fields.items():
        stage, name = anchors[key]
        assert item['stage_anchor'] == {'run_key': 'answer-run-1', 'stage': stage, 'stage_key': name}
        assert item['transition_qualification_state'] == ('met' if qualified else 'unmet')
        assert item['native_record']['data']['details']['member_refs'] == ['H7-E' + m for m in members]


def _mid_stage_check(code, doc, case):
    if case == 'mid-repeat':
        for field in ('stage_member_partition', 'stage_occurrence_fraction', 'stage_occurrence_completion_interval'):
            _mid_null(doc, _one(doc, field), 'cohort_universe_unestablished')
        return
    members, buckets = {
        'mid-use': ('ACE', ('A', 'C', 'E')), 'mid-multi': ('AB', ('A', '', 'B')),
        'mid-missing': ('AB', ('A', '', 'B')), 'mid-negative': ('AB', ('', 'AB', '')),
        'mid-fraction': ('AF', ('A', 'F', '')), 'mid-denied': ('AF', ('A', 'F', '')),
        'mid-single': ('A', ('A', '', '')), 'mid-competing': ('A', ('A', '', '')),
        'mid-both': ('A', ('A', '', '')), 'mid-interval': ('AB', ('A', '', 'B')),
        'mid-changed': ('AB', ('A', '', 'B')),
    }[case]
    target = 'H7-COV-USE' if case == 'mid-use' else 'H7-COV-SEL'
    partition = _mid_target(doc, 'stage_member_partition', target)
    assert partition['result_state'] == 'available'
    _mid_buckets(partition['value'], _pop(doc, partition), members, buckets)
    stages = _mid_fields(_mid_target(doc, 'pipeline_stage_disclosures', target))
    if case == 'mid-multi':
        assert {k: f['native_record']['data']['state'] for k, f in stages.items()} == {
            'H7-PS-A': 'occurred', 'dupe-A': 'unknown', 'H7-PS-B': 'unknown',
            'yes-B': 'occurred', 'no-B': 'did_not_occur'}
    elif case in ('mid-missing', 'mid-interval', 'mid-changed'):
        assert set(stages) == {'H7-PS-A'}
    point = _mid_target(doc, 'stage_occurrence_fraction', target)
    interval = _mid_target(doc, 'stage_occurrence_completion_interval', target)
    assert point['population_refs'] == interval['population_refs'] == partition['population_refs']
    if buckets[2]:
        _mid_null(doc, point, 'stage_classification_unresolved')
        reason = 'premise_disputed' if case == 'mid-multi' else 'stage_classification_unresolved'
        _mid_interval(doc, interval, members, buckets, reason)
    else:
        _mid_fraction(point, len(buckets[0]), len(members))
        _mid_null(doc, interval, 'completion_interval_not_needed', 'not_applicable')
    if int(code[:3]) < 35:
        return
    qualified = case in ('mid-single', 'mid-both', 'mid-fraction', 'mid-interval')
    admissions = ['H7-COV-ADM'] if qualified or case in ('mid-denied', 'mid-competing') else []
    if case == 'mid-competing':
        admissions.append('other-intake-coverage')
    _mid_transition(doc, target, admissions, qualified, members)
    if case == 'mid-both':
        _mid_transition(doc, 'H7-COV-PRES', admissions, True, members)
        _mid_fraction(_mid_target(doc, 'cohort_transition_fraction', 'H7-COV-PRES'), 1, 1)
    if admissions:
        baseline = _mid_target(doc, 'stage_occurrence_fraction', 'H7-COV-ADM')
        _mid_fraction(baseline, 1 if case == 'mid-denied' else len(members), len(members))
    if case == 'mid-changed':
        baseline = _mid_target(doc, 'stage_occurrence_fraction', 'H7-COV-ADM')
        assert _mid_ids(_pop(doc, baseline)['member_refs']) == ['H7-EA']
    point = _mid_target(doc, 'cohort_transition_fraction', target)
    interval = _mid_target(doc, 'cohort_transition_completion_interval', target)
    assert point['population_refs'] == interval['population_refs']
    if case == 'mid-use':
        for row in (point, interval):
            _mid_null(doc, row, 'no_applicable_subject', 'not_applicable')
    elif not qualified:
        for row in (point, interval):
            _mid_null(doc, row, 'transition_baseline_unestablished')
    elif buckets[2]:
        _mid_null(doc, point, 'stage_classification_unresolved')
        _mid_interval(doc, interval, members, buckets)
    else:
        _mid_fraction(point, len(buckets[0]), len(members))
        _mid_null(doc, interval, 'completion_interval_not_needed', 'not_applicable')


MID_CASES = {
    **{'mid-' + key: (lambda key=key: _mid_eval(key))
       for key in ('ancestor', 'removed', 'family', 'case', 'label-gap', 'role', 'actor', 'loop')},
    **{'mid-' + key: (lambda key=key: _mid_ext(key))
       for key in ('internal', 'gap', 'stages', 'repeat', 'retry')},
    **{'mid-' + key: (lambda key=key: _mid_stage(key))
       for key in ('use', 'single', 'competing', 'both', 'missing', 'multi', 'negative', 'fraction', 'denied', 'interval', 'changed')},
}

MID_ROWS = {
    '025-P': ('mid-ancestor', 'One strict ancestor model3 survives incomplete history for both bound roles.'),
    '025-N': ('mid-removed', 'Remove just the explicit edge: exact identity and label F remain, strict count zero.'),
    '025-M': ('mid-role', 'Missing judge binding blocks the ancestor comparison.'),
    '025-B': ('mid-ancestor', 'The shared role object model remains distinct from strict ancestor model3.'),
    '026-P': ('mid-family', 'Two different Models share exactly one literal family F.'),
    '026-N': ('mid-case', 'Only the judge label changes from F to f; provider equality gives no match.'),
    '026-M': ('mid-label-gap', 'Missing family label with model key F leaves an inspected zero and its Gap.'),
    '026-B': ('mid-removed', 'Two bindings to the same F Model count once and give no strict ancestry.'),
    '027-P': ('mid-ancestor', 'Generator/judge bindings, exact identity and strict ancestor coexist under partial history.'),
    '027-N': ('mid-family', 'The reviewed claim is not evidence for shared review ancestry.'),
    '027-M': ('mid-label-gap', 'The disclosed pair and unknown history remain separate from any independence claim.'),
    '027-B': ('mid-actor', 'Shared Actor identity gives neither a Model family nor a strict ancestor.'),
    '028-P': ('mid-ancestor', 'The two roles each retain the ordered model to model3 path via left.'),
    '028-N': ('mid-family', 'Family membership cannot become a path witness.'),
    '028-M': ('mid-case', 'Completed partial search has no eligible witnesses; zero remains scoped.'),
    '028-B': ('mid-loop', 'An explicit finite self-cycle preserves the ordered edge without self ancestry.'),
    '029-P': ('mid-internal', 'Separate external e and internal e2 assessments retain boundary, time, grounding and support.'),
    '029-N': ('mid-stages', 'A recent URL, named reviewer and admission give no externality assessment.'),
    '029-M': ('mid-gap', 'Grounding gap preserves the assessment but withholds qualified externality.'),
    '029-B': ('mid-internal', 'Explicit non-selection and non-use do not revoke external status.'),
    '030-P': ('mid-internal', 'Only e links intake, preservation, negative selection and negative use for ext.'),
    '030-N': ('mid-internal', 'Equal admission text cannot substitute subject e2 for e.'),
    '030-M': ('mid-gap', 'Assessment retained with no invented stage links.'),
    '030-B': ('mid-repeat', 'A supplied influence group cannot supply the other three stages.'),
    '031-P': ('mid-stages', 'Four native stage keys retain exact subjects, times, states, outputs and linkage.'),
    '031-N': ('mid-retry', 'Changing just one stage key separates attempts without dropping earlier logs.'),
    '031-M': ('mid-repeat', 'Only influence is supplied; no synthetic earlier stages.'),
    '031-B': ('mid-repeat', 'Positive, negative and unknown records on the same key all survive.'),
    '032-P': ('mid-use', 'Influence has Y={A}, F={C}, U={E} on exactly three members.'),
    '032-N': ('mid-multi', 'Duplicate logs cannot increase the Y member count.'),
    '032-M': ('mid-missing', 'Absent B observation leaves B in U for a known A,B cohort.'),
    '032-B': ('mid-multi', 'Unknown beside A positive preserves Y; opposing B observations put B in U.'),
    '033-P': ('mid-fraction', 'Selection 1/2 is scoped to A and F with no unresolved member.'),
    '033-N': ('mid-use', 'Influence cannot drop unknown E and report 1/2.'),
    '033-M': ('mid-use', 'The unresolved member withholds the measured point.'),
    '033-B': ('mid-negative', 'Two known negatives produce the exact point 0/2.'),
    '034-P': ('mid-use', 'Influence completion is [1/3,2/3] on the same Y,F,U partition.'),
    '034-N': ('mid-use', 'The finite completion interval is not a measured use rate.'),
    '034-M': ('mid-repeat', 'Source logs without a declared cohort supply neither denominator nor interval.'),
    '034-B': ('mid-fraction', 'Exact stage point needs no interval on A,F.'),
    '035-P': ('mid-both', 'Separate intake to store and intake to select transitions share the fully admitted A.'),
    '035-N': ('mid-competing', 'A second admission baseline blocks transition while preserving selection.'),
    '035-M': ('mid-missing', 'No baseline: target A and unresolved B remain disclosed.'),
    '035-B': ('mid-use', 'Influence has no admission transition.'),
    '036-P': ('mid-fraction', 'Fully admitted A,F give an exact selection transition of 1/2.'),
    '036-N': ('mid-denied', 'Changing F admission to negative blocks transition but not standalone 1/2.'),
    '036-M': ('mid-missing', 'No compatible intake leaves transition point null.'),
    '036-B': ('mid-interval', 'Unobserved B prevents a transition point even with fully qualified intake.'),
    '037-P': ('mid-interval', 'Only the unique admitted A,B baseline permits transition bounds [1/2,2/2].'),
    '037-N': ('mid-changed', 'An A-only intake cannot authorize copying the A,B target interval.'),
    '037-M': ('mid-missing', 'The target interval survives missing intake without transition endpoints.'),
    '037-B': ('mid-fraction', 'The exact 1/2 transition needs no completion interval.'),
}

MID_DELTAS = {
    '025-N': 'mid-ancestor',
    '026-N': 'mid-family',
    '031-N': 'mid-repeat',
    '035-N': 'mid-single',
    '036-N': 'mid-fraction',
}


def _mid_check(code, doc, case):
    if int(code[:3]) <= 28:
        _mid_eval_check(code, doc, case)
    elif int(code[:3]) <= 31:
        _mid_ext_check(code, doc, case)
    elif int(code[:3]) <= 37:
        _mid_stage_check(code, doc, case)
    else:
        raise AssertionError(code)


def _mid_mutate(code, doc):
    if code == '027-N':
        fields = _mid_fields(_one(doc, 'evaluator_overlap_disclosures'))
        fields['evaluation']['common_ancestor_refs'] = [
            {'collection': 'records', 'identifier': 'claim', 'selector': None}]
    elif code == '028-N':
        row = _one(doc, 'evaluator_overlap_witnesses')
        components = _mid_components(doc, row)
        next(w for w in components if w['kind'] == 'members')['kind'] = 'path'
    elif code == '029-N':
        _one(doc, 'externality_assessment_disclosures')['value'] = {'records': [
            {'source': {'collection': 'records', 'identifier': 'artifact', 'selector': None},
             'fields': {'qualified_externality': 'available', 'conclusion': 'external'}}]}
    elif code == '030-N':
        row = _mid_target(doc, 'externality_stage_links', 'ext')
        _mid_fields(row)['pa']['native_record']['data']['subject_ref'] = 'e2'
    elif code == '032-N':
        _one(doc, 'stage_member_partition')['value']['categories'][0]['count'] += 1
    elif code == '033-N':
        _one(doc, 'stage_occurrence_fraction')['value'] = {'numerator': 1, 'denominator': 2}
    elif code == '034-N':
        _one(doc, 'stage_occurrence_completion_interval')['value']['interval_kind'] = 'measured_use_rate'
    elif code == '037-N':
        standalone = _mid_target(doc, 'stage_occurrence_completion_interval', 'H7-COV-SEL')
        transition = _mid_target(doc, 'cohort_transition_completion_interval', 'H7-COV-SEL')
        transition['value'] = copy.deepcopy(standalone['value'])
    else:
        raise AssertionError(code)


def _tail_typed():
    return _module('tests/contract/test_typed_records.py')


def _tail_compact(source, *records):
    keep = {'actor', 'claim', 'artifact', *records}
    source['records'] = [r for r in source['records'] if r['id'] in keep]
    source['inquiries'][0].update(target_object_refs=[], seed_artifact_refs=[],
                                  seed_evidence_refs=[], dependency_dimensions=[])
    return source


def _tail_log(source):
    for row in source['records'] + source['assertions'] + source['inquiries']:
        row['provenance'].update(method='Read log.', qualifications=[])
    return source


def _tail_route(mode):
    route = _module('tests/unit/test_correction_routes.py')
    by_id = _tail_typed().by_id
    chain = mode in ('cycle', 'granted', 'unknown')
    source = _tail_compact(route.small(direct=not chain), 'channel')
    inquiry = source['inquiries'][0]
    if mode == 'dates':
        inquiry['as_of'] = route.known('2026-01-10', 'date')
        by_id(source, 'grant')['data']['details']['action_types'] = ['review']
        return _tail_log(source)
    if mode == 'absent':
        by_id(source, 'channel')['data']['valid_window'] = route.window(
            '2026-01-01T00:00:00Z', '2026-01-01T01:00:00Z')
        return _tail_log(source)
    if mode == 'direct':
        inquiry['target_object_refs'] = ['artifact']
        by_id(source, 'channel')['data']['target_refs'].append('artifact')
        by_id(source, 'grant')['data']['details']['target_refs'].append('artifact')
    elif mode == 'states':
        by_id(source, 'grant')['data']['details']['grant_state'] = 'denied'
        for name, state in [('expire', 'expired'), ('mystery', 'unknown')]:
            route.grant(source, name, 'channel', state=state, targets=('artifact',))
    else:
        # Only the first channel solicits an inquiry. Both propagation legs
        # explicitly supply amend; a return edge cannot multiply the path.
        route.channel(source, 'channel2', ())['data']['declared_action_types'] = []
        route.edge(source, 'leg-1', 'channel', 'channel2')
        route.edge(source, 'last', 'channel2', 'claim')
        if mode == 'cycle':
            route.edge(source, 'back', 'channel2', 'channel')
            source['assertions'] = [a for a in source['assertions'] if a['id'] != 'grant']
        else:
            route.grant(source, 'grant-2', 'channel2', state=mode)
    inquiry['coverage_assertion_refs'] = []
    source['assertions'] = [a for a in source['assertions'] if a['id'] != 'coverage']
    for a in source['assertions']:
        if 'coverage_ref' in a['data']['details']:
            a['data']['details'].update(coverage_ref=None, authority_basis='Dated log.')
            a['gaps'] = [dict(field='data.details.coverage_ref', reason='not_recorded', detail='No census.')]
    return _tail_log(source)


def _tail_cases(mode):
    events = _module('tests/unit/test_correction_outcomes.py')
    by_id = _tail_typed().by_id
    keep = {'history': ('handling', 'claim2', 'change', 'artifact2'), 'empty': (),
            'two': ('claim2', 'change'), 'bad': ('change', 'unresolved'), 'capacity': ()}
    source = _tail_compact(events.small(), 'channel', 'submission', *keep[mode])
    by_id(source, 'channel')['data']['declared_action_types'] = ['amend']
    if mode == 'two':
        events.duplicate(source, 'submission', 'second')
        events.duplicate(source, 'change', 'other')['data']['case_ref'] = 'second'
    elif mode == 'bad':
        by_id(source, 'change')['data']['details']['after_ref'] = 'unresolved'
    elif mode == 'history':
        for name in ('failed', 'rejected', 'accepted'):
            events.duplicate(source, 'handling', name)['data']['details'].update(
                outcome=name, reason='Separate handling record: ' + name)
        by_id(source, 'submission')['data']['target_refs'] = ['artifact', 'artifact2', 'claim']
        events.duplicate(source, 'change', 'repeat')
        removal = events.duplicate(source, 'change', 'removal')['data']
        removal['target_refs'] = ['artifact']
        removal['details'].update(action_type='retract', before_ref='artifact', after_ref=None,
                                  after_absence_reason='Removal documented for this artifact.')
    elif mode == 'capacity':
        events.capacity(source)
        hidden = events.capacity(source, 'hidden', value=None, unit=None, load=None)
        hidden['gaps'] = [{'field': 'data.details.' + name, 'reason': 'withheld',
                           'detail': 'Assessor withheld this string.'}
                          for name in ('reported_capacity', 'unit', 'reported_load')]
        other = events.capacity(source, 'other', value='twenty per quarter',
                                unit='appeals/quarter', load='unmeasured')
        other['data']['details']['horizon']['start'] = {
            'state': 'known', 'value': '2026-01-01', 'precision': 'date'}
    return _tail_log(source)


TAIL_CASES = {
    'tail-direct': lambda: _tail_route('direct'),
    'tail-baseline': lambda: _tail_route('granted'),
    'tail-cycle': lambda: _tail_route('cycle'),
    'tail-limited': lambda: _tail_route('unknown'),
    'tail-absent': lambda: _tail_route('absent'),
    'tail-grants': lambda: _tail_route('states'),
    'tail-dates': lambda: _tail_route('dates'),
    'tail-history': lambda: _tail_cases('history'),
    'tail-empty': lambda: _tail_cases('empty'),
    'tail-two': lambda: _tail_cases('two'),
    'tail-bad': lambda: _tail_cases('bad'),
    'tail-capacity': lambda: _tail_cases('capacity'),
}

TAIL_DELTAS = {'039-N': 'tail-baseline'}


TAIL_ROWS = {
    '038-P': ('tail-direct', 'One channel supplies two exact direct target/amend tuples.'),
    '038-N': ('tail-direct', 'Both declared routes share one channel identity.'),
    '038-M': ('tail-absent', 'An expired window gives only a bounded partial-history absence.'),
    '038-B': ('tail-cycle', 'Two ordered amend legs suffice despite a return edge.'),
    '039-P': ('tail-direct', 'Both exact direct tuples fall within the one documented grant.'),
    '039-N': ('tail-limited', 'Changing only the second grant preserves the declared path only.'),
    '039-M': ('tail-dates', 'A review-only grant cannot authorize amendment.'),
    '039-B': ('tail-dates', 'Date precision and a mismatched grant limit authority.'),
    '040-P': ('tail-direct', 'Channel, action, target, time and authority remain scoped together.'),
    '040-N': ('tail-limited', 'A supplied owner and mailbox cannot replace a missing grant.'),
    '040-M': ('tail-limited', 'The second leg remains declared under unknown authority.'),
    '040-B': ('tail-grants', 'Denied, expired and unknown grants remain attributed.'),
    '041-P': ('tail-history', 'One submission is the sole case.'),
    '041-N': ('tail-history', 'Handling and change records cannot increase case count.'),
    '041-M': ('minimal', 'An empty scoped case inventory is available with zero members.'),
    '041-B': ('tail-two', 'Two distinct submissions share one target.'),
    '042-P': ('tail-history', 'Four handling records retain all their identifiers.'),
    '042-N': ('tail-history', 'Accepted and failed events remain separate.'),
    '042-M': ('tail-empty', 'Submission alone has exactly zero supplied handling events.'),
    '042-B': ('tail-history', 'Two accepted events remain separately counted.'),
    '043-P': ('tail-history', 'Three change events are explicitly linked to the case.'),
    '043-N': ('tail-history', 'Accepted handling cannot add a fourth change.'),
    '043-M': ('tail-empty', 'Zero changes coexist with unavailable requested effect.'),
    '043-B': ('tail-history', 'Two change IDs for the same claim both count.'),
    '044-P': ('tail-history', 'Three events support two distinct case/before pairs.'),
    '044-N': ('tail-history', 'A repeated change does not add a documentary target.'),
    '044-M': ('tail-bad', 'An unresolved change is retained but cannot qualify on its own.'),
    '044-B': ('tail-history', 'Explicitly supported removal qualifies without an after-version.'),
    '045-P': ('tail-history', 'Two qualified pairs belong to one qualifying case.'),
    '045-N': ('tail-history', 'Qualifying targets cannot multiply the case count.'),
    '045-M': ('tail-empty', 'A submission without changes has zero qualifying cases.'),
    '045-B': ('tail-two', 'Supported changes in two cases for one target count separately.'),
    '046-P': ('tail-history', 'Preserve the native request, acceptance and provenance.'),
    '046-N': ('tail-history', 'Native failed handling coexists with acceptance.'),
    '046-M': ('tail-empty', 'Missing changes leave the native request intact.'),
    '046-B': ('tail-history', 'Reasoned rejection is a handling event without a truth verdict.'),
    '047-P': ('tail-history', 'Two selected targets qualify and one lacks documentary linkage.'),
    '047-N': ('tail-history', 'An undocumented selected target has no failure verdict.'),
    '047-M': ('tail-empty', 'An empty event set leaves the requested effect unavailable.'),
    '047-B': ('tail-history', 'Explicit removal survives missing route authority.'),
    '048-P': ('tail-capacity', 'Preserve reported capacity, unit, horizon, load and provenance.'),
    '048-N': ('tail-capacity', 'Reported capacity cannot become a calculated utilization.'),
    '048-M': ('minimal', 'An empty assessment inventory supplies no capacity estimate.'),
    '048-B': ('tail-capacity', 'Withheld strings keep gaps beside distinct reported units.'),
}


TAIL_FIELDS = {
    38: 'declared_correction_route_witnesses',
    39: 'applicable_authorized_route_witnesses',
    40: 'correction_route_disclosures',
    41: 'correction_case_record_count',
    42: 'handling_event_record_count',
    43: 'linked_change_event_record_count',
    44: 'documentary_linked_change_target_count',
    45: 'cases_with_documentary_linked_change_count',
    46: 'correction_case_disclosures',
    47: 'correction_target_change_disclosures',
    48: 'reported_capacity_disclosures',
}


def _tail_fields(row):
    assert row['result_state'] == 'available'
    records = row['value']['records']
    indexed = {entry['source']['identifier']: entry['fields'] for entry in records}
    assert len(indexed) == len(records)
    return indexed


def _tail_disclosures(doc, number):
    return _tail_fields(_one(doc, TAIL_FIELDS[number]))


def _tail_paths(doc, row):
    assert row['result_state'] == 'available'
    ref, = row['value']['witness_refs']
    assert row['witness_refs'] == [ref]
    finding = _lookup(doc, 'findings', ref)
    assert finding['scope_ref'] == row['scope_ref']
    paths = [c for c in finding['witness']['components'] if c['kind'] == 'path']
    assert paths
    return paths


def _tail_routing(doc, case):
    expected = TAIL_CASES[case]()
    targets = {'artifact', 'claim'} if case == 'tail-direct' else {'claim'}
    chain = case in ('tail-cycle', 'tail-baseline', 'tail-limited')
    declared = case not in ('tail-absent', 'tail-dates')
    authorized = case in ('tail-direct', 'tail-baseline')
    for number in (38, 39, 40):
        rows = _rows(doc, TAIL_FIELDS[number])
        assert len(rows) == len(targets)
        seen = set()
        for row in rows:
            scope = _scope(doc, row)
            assert scope['requested_time'] == expected['inquiries'][0]['as_of']
            members = set(_ids(scope['target_refs']))
            assert 'channel' in members
            target, = members - {'channel'}
            seen.add(target)
            if number == 40:
                fields = _tail_fields(row)
                ch = fields['channel']
                assert ch['target_ref']['identifier'] == target and ch['action_type'] == 'amend'
                assert ch['declared_route_recorded'] is declared
                assert ch['authorized_route_recorded'] is authorized
                if not declared:
                    assert ch['absence_description'] == 'no_witness_in_examined_view'
                if case == 'tail-cycle':
                    assert fields['back']['native_record']['data']['to_ref'] == 'channel'
                for item in expected['assertions']:
                    if item['data'].get('assessment_kind') != 'authority':
                        continue
                    grant = fields[item['id']]
                    native = grant['native_record']
                    assert native['data']['subject_refs'] == item['data']['subject_refs']
                    item['data']['details']['target_refs'].sort()
                    assert native['data']['details'] == item['data']['details']
                    if case == 'tail-limited' and item['id'] == 'grant-2':
                        assert grant['grant_qualification_state'] == 'unknown'
                    elif case in ('tail-grants', 'tail-dates'):
                        assert grant['grant_qualification_state'] == 'unmet'
                        assert 'authority_inapplicable' in grant['grant_reason_codes']
                    else:
                        assert grant['grant_qualification_state'] == 'met'
                continue
            reasons = _codes(doc, row)
            assert 'upstream_coverage_incomplete' in reasons
            if case == 'tail-dates':
                assert {'authority_inapplicable', 'time_applicability_unknown'} <= reasons
            if number == 39 and not authorized and case != 'tail-absent':
                assert row['result_state'] == 'unavailable' and row['value'] is None
                if case == 'tail-limited':
                    assert 'authority_unestablished' in reasons
                    assert {c['state'] for c in doc['checks']
                            if c['id'] in row['check_refs'] and c['check_id'] == 'PC20'} == {'unknown'}
            elif not declared:
                assert row['result_state'] == 'available' and row['value'] == {'witness_refs': []}
                assert 'route_not_recorded' in reasons
            else:
                for path in _tail_paths(doc, row):
                    assert _ids([n['ref'] for n in path['nodes']]) == (
                        ['channel', 'channel2', target] if chain else ['channel', target])
                    assert _ids([e['source_ref'] for e in path['edges']]) == (
                        ['leg-1', 'last'] if chain else ['channel'])
                    assert all(e['eligible'] for e in path['edges'])
                    assert [e['predicate'] for e in path['edges']] == (
                        ['propagates_to', 'propagates_to'] if chain else [None])
        assert seen == targets


def _tail_counts(doc, case, number):
    expected = {
        'tail-history': (['submission'], ['accepted', 'failed', 'handling', 'rejected'],
                         ['change', 'removal', 'repeat'], [('submission', 'artifact'), ('submission', 'claim')],
                         ['submission']),
        'tail-two': (['second', 'submission'], [], ['change', 'other'],
                     [('second', 'claim'), ('submission', 'claim')], ['second', 'submission']),
        'tail-bad': (['submission'], [], ['change'], [], []),
        'tail-empty': (['submission'], [], [], [], []),
        'minimal': ([], [], [], [], []),
    }[case]
    units = ('correction_case', 'handling_event', 'correction_change_record', 'case_target', 'correction_case')
    for offset, wanted in enumerate(expected):
        rows = _rows(doc, TAIL_FIELDS[41 + offset])
        assert len(rows) == (2 if case == 'tail-two' else 1)
        actual = []
        for row in rows:
            population = _pop(doc, row)
            assert population['unit'] == units[offset]
            assert population['scope_ref'] == row['scope_ref']
            members = population['member_refs']
            assert row['result_state'] == 'available' and row['value'] == len(members)
            if offset == 3:
                actual.extend((m['case_ref']['identifier'], m['before_ref']['identifier']) for m in members)
            else:
                actual.extend(_ids(members))
        assert sorted(actual) == wanted
    if number in (43, 44, 47) and case != 'tail-two':
        _tail_changes(doc, case)


def _tail_changes(doc, case):
    fields = _tail_disclosures(doc, 47)
    if case == 'tail-history':
        events = {'claim': ['change', 'repeat'], 'artifact': ['removal'], 'artifact2': []}
        assert _tail_disclosures(doc, 46)['removal']['explicit_removal'] is True
        assert 'authority_unestablished' in _codes(doc, _one(doc, TAIL_FIELDS[39]))
    else:
        events = {'claim': ['change'] if case == 'tail-bad' else []}
    assert fields.keys() == events.keys()
    for target, ids in events.items():
        row, = fields[target]['case_rows']
        assert row['case_ref']['identifier'] == 'submission' and row['selected'] and row['declared']
        assert sorted(_ids(row['change_event_refs'])) == ids
        qualifies = case == 'tail-history' and bool(ids)
        assert sorted(_ids(row['qualified_change_event_refs'])) == (ids if qualifies else [])
        if qualifies:
            assert (row['documentary_state'], row['requested_effect_state']) == ('met', 'available')
        else:
            assert (row['documentary_state'], row['requested_effect_state']) == ('unknown', 'unavailable')
            assert 'change_evidence_missing' in row['reason_codes']
            if case == 'tail-bad':
                assert 'before_after_unresolved' in row['reason_codes']


def _tail_events(doc, case, number):
    if number <= 45 or number == 47:
        _tail_counts(doc, case, number)
        return
    fields = _tail_disclosures(doc, number)
    if case == 'minimal':
        assert fields == {}
        return
    source = TAIL_CASES[case]()
    if number == 46:
        records = [r for r in source['records'] if r['kind'] == 'correction_event']
    else:
        records = source['assertions']
    assert set(fields) == {r['id'] for r in records}
    for item in records:
        native = fields[item['id']]['native_record']
        assert native['data'] == item['data'] and native['provenance'] == item['provenance']
        if 'gaps' in item:
            assert sorted(native['gaps'], key=lambda g: g['field']) == sorted(item['gaps'], key=lambda g: g['field'])


def _tail_check(code, doc, case):
    number = int(code[:3])
    if number <= 40:
        _tail_routing(doc, case)
    elif number <= 48:
        _tail_events(doc, case, number)
    else:
        _tail_more_check(doc, case, number)


def _tail_mutate(code, doc):
    number = int(code[:3])
    if number == 38:
        path = _tail_paths(doc, _rows(doc, TAIL_FIELDS[38])[0])[0]
        path['nodes'][0]['ref']['identifier'] = 'independent-channel'
    elif number == 40:
        _tail_disclosures(doc, 40)['channel']['authorized_route_recorded'] = True
    elif 41 <= number <= 45:
        _one(doc, TAIL_FIELDS[number])['value'] = {41: 8, 42: 1, 43: 4, 44: 3, 45: 2}[number]
    elif number == 46:
        _tail_disclosures(doc, 46)['failed']['native_record']['data']['details']['outcome'] = 'execution_failed'
    elif number == 47:
        _tail_disclosures(doc, 47)['artifact2']['case_rows'][0]['requested_effect_state'] = 'failed'
    elif number == 48:
        _tail_disclosures(doc, 48)['capacity']['native_record']['data']['details']['reported_capacity'] = 0.7
    else:
        _tail_more_mutate(doc, number)


def _tail_review(mode):
    t = _tail_typed()
    r = _module('tests/unit/test_correction_routes.py')
    c = _module('tests/unit/test_correction_outcomes.py')
    source = _tail_compact(t.pool(), 'evaluation', 'artifact2')
    q = source['inquiries'][0]
    q.update(dependency_dimensions=['analytical_method'])
    actor = t.by_id(source, 'actor')
    actor['data'].update(identity_disclosure='protected', display_name=None)
    actor['gaps'] = [{'field': 'data.display_name', 'reason': 'withheld', 'detail': 'Protected person.'}]
    t.by_id(source, 'support').update(reference_kind='protected_attestation', attestor_ref='actor',
                                     excerpt='Reviewer checked the dated claim against the supplied method.')
    review = c.supported(t.by_id(source, 'evaluation'))
    review['provenance']['basis_kind'] = 'protected_attestation'
    review['data'].update(evaluation_kind='human_review', occurred_at=r.known(),
                          review_contribution='Compared dates and explained the discrepancy.',
                          result_refs=['artifact2'], role_bindings=[
                              dict(role=role, object_ref=obj, evidence_ref_ids=['support'], qualifications=[])
                              for role, obj in [('human_reviewer', 'actor'), ('method_input', 'artifact')]])
    if mode == 'missing':
        review['data']['review_contribution'] = None
        review['gaps'] = [{'field': 'data.review_contribution', 'reason': 'not_recorded',
                           'detail': 'Reasoning absent.'}]
        review['data']['role_bindings'].pop()
    q.update(as_of=t.unknown(), time_window=t.window())
    return _tail_log(source)


def _tail_stage(anchored):
    stages = _module('tests/unit/test_pipeline_cohorts.py')
    source = stages.small()
    keep = {'H7-PREP', 'H7-C1', 'H7-DOC-PIPE', 'H7-AN1', 'H7-PS-F'}
    source['records'] = [r for r in source['records'] if r['id'] in keep]
    stages.by_id(source, 'H7-PS-F')['data']['subject_ref'] = 'H7-AN1'
    coverage = stages.by_id(source, 'H7-COV-SEL')
    coverage['data']['subject_refs'] = ['H7-PS-F']
    coverage['data']['details']['member_refs'] = ['H7-AN1']
    source['assertions'] = [coverage] if anchored else []
    source['inquiries'][0].update(coverage_assertion_refs=['H7-COV-SEL'] if anchored else [],
                                  dependency_dimensions=[])
    return source


def _tail_stance():
    t = _tail_typed()
    source = _tail_compact(t.pool(), 'e', 'origin')
    source['inquiries'][0].update(seed_evidence_refs=['e'], seed_artifact_refs=['artifact'])
    source['assertions'] = [t.relation('contradicts'), t.relation('originates_from')]
    source['evidence_references'] = []
    return _tail_log(source)


def _tail_gaps():
    t = _tail_typed()
    source = _tail_compact(t.pool(), 'anomaly', 'artifact2')
    q = source['inquiries'][0]
    q['seed_artifact_refs'] = ['artifact', 'artifact2']
    def by_id(name):
        return t.by_id(source, name)
    for availability in ('locator_only', 'withheld', 'unavailable'):
        ref = dict(by_id('support'), id=availability, reference_kind='external_locator',
                   availability=availability, excerpt=None, artifact_ref=None,
                   locator='https://example.invalid/' + availability)
        source['evidence_references'].append(ref)
    by_id('support').update(reference_kind='protected_attestation', attestor_ref='actor',
                            excerpt='Visible attestation only; underlying record withheld.')
    q['provenance']['evidence_ref_ids'] = ['support', 'locator_only', 'withheld', 'unavailable']
    by_id('claim')['provenance'].update(basis_kind='documented_record', evidence_ref_ids=['locator_only'])
    by_id('artifact')['provenance'].update(basis_kind='upstream_inference')
    by_id('artifact2')['provenance'].update(basis_kind='documented_record', method=None)
    by_id('artifact2')['gaps'] = [{'field': 'provenance.method', 'reason': 'not_recorded',
                                   'detail': 'Method absent.'}]
    by_id('actor')['provenance']['basis_kind'] = 'unspecified'
    anomaly = by_id('anomaly')
    anomaly['provenance'].update(basis_kind='protected_attestation', evidence_ref_ids=['support'])
    anomaly['data'].update(classification_state='caller_classified', caller_label='Timing',
                           original_context=None, context_evidence_ref='withheld')
    anomaly['gaps'] = [{'field': 'data.original_context', 'reason': 'withheld', 'detail': 'Protected context.'}]
    return source


def _tail_omitted():
    t = _tail_typed()
    source = _tail_route('absent')
    t.by_id(source, 'coverage')['data']['details'].update(
        state='complete_for_scope', universe_enumerated=True, omitted_refs=['unresolved'])
    source['records'].append(t.by_id(t.pool(), 'unresolved'))
    return source


TAIL_CASES.update({
    'tail-review': lambda: _tail_review('recorded'),
    'tail-missing': lambda: _tail_review('missing'),
    'tail-omitted': _tail_omitted,
    'tail-cohort': lambda: _tail_stage(True),
    'tail-no-cohort': lambda: _tail_stage(False),
    'tail-stance': _tail_stance,
    'tail-gaps': _tail_gaps,
})


TAIL_FIELDS.update({
    49: 'corrective_independence_disclosures',
    50: 'human_contribution_disclosures',
    51: 'anomaly_context_disclosures',
    52: 'contestation_disclosures',
    53: 'tail_stage_result_links',
    54: 'coverage_disclosures',
    55: 'documentary_basis_gap_disclosures',
    56: 'declared_basis_inventory',
    57: 'reference_availability_inventory',
})

TAIL_ROWS.update({
    '049-N': ('tail-review', 'A human reviewer alone cannot supply independent corrective capacity.'),
    '049-M': ('tail-review', 'A recorded contribution survives a missing comparison.'),
    '050-P': ('tail-review', 'Preserve the reviewer, method, result, contribution and attestation.'),
    '050-N': ('tail-review', 'Software cannot fill the human reviewer role.'),
    '050-M': ('tail-missing', 'A named human with an explicit contribution gap remains missing.'),
    '050-B': ('tail-review', 'A protected person and visible attestation retain their limits.'),
    '051-P': ('tail-cohort', 'The timing concern remains unclassified with no claim binding.'),
    '051-N': ('tail-cohort', 'The timing concern may not be forced into a claim taxonomy.'),
    '051-M': ('tail-gaps', 'Protected context remains null with its gap and withheld reference.'),
    '051-B': ('tail-gaps', 'Timing is an attributed caller label only.'),
    '052-P': ('tail-stance', 'One contradicting seed retains its acquisition assertion.'),
    '052-N': ('tail-stance', 'Contradiction cannot remove the source from the seed population.'),
    '052-M': ('minimal', 'An empty stance inventory discloses no supplied contestation.'),
    '052-B': ('tail-stance', 'A contrary stance coexists with an affirmed acquisition edge.'),
    '053-P': ('tail-cohort', 'Links address the eligible M010 rows for the supplied anomaly.'),
    '053-N': ('tail-cohort', 'A link cannot duplicate a numerator as a second metric.'),
    '053-M': ('tail-no-cohort', 'The same stage observation without intake has no fraction.'),
    '053-B': ('tail-cohort', 'The independent anomaly cohort has one F member despite no seeds.'),
    '054-P': ('reference', 'Preserve exact acquisition coverage predicates, subjects and members.'),
    '054-N': ('reference', 'Acquisition coverage cannot be promoted to model history.'),
    '054-M': ('tail-direct', 'Absent coverage coexists with direct scoped positive witnesses.'),
    '054-B': ('tail-omitted', 'The complete label survives beside a disqualifying omitted branch.'),
    '055-P': ('tail-gaps', 'Locator-only support leaves a documentary label unqualified.'),
    '055-N': ('tail-gaps', 'A support gap does not rewrite the declared documentary basis.'),
    '055-M': ('tail-gaps', 'An explicit missing method keeps the input admissible with a gap.'),
    '055-B': ('tail-gaps', 'Visible attestation and withheld content retain different availability.'),
    '056-P': ('reference', 'All three scoped assertions retain documented labels in the full inventory.'),
    '056-N': ('tail-gaps', 'An upstream inference cannot be silently upgraded to documentation.'),
    '056-M': ('minimal', 'Every category has zero assertion members within the three-record inventory.'),
    '056-B': ('tail-gaps', 'Six supplied records partition across all five declared labels.'),
    '057-P': ('reference', 'The sole supplied reference is the whole availability population.'),
    '057-N': ('tail-gaps', 'A locator-only reference cannot increase the supplied count.'),
    '057-M': ('minimal', 'All four availability counts are zero beside documentary gaps.'),
    '057-B': ('tail-gaps', 'Each availability has one explicit member, including visible attestation.'),
})


def _tail_review_check(doc, case):
    original = TAIL_CASES[case]()
    review = _tail_typed().by_id(original, 'evaluation')
    fields = _tail_disclosures(doc, 50)
    actor = fields['actor']['native_record']
    assert actor['data'] == {'actor_kind': 'human', 'identity_disclosure': 'protected'}
    assert actor['gaps'] == _tail_typed().by_id(original, 'actor')['gaps']
    actual = fields['evaluation']
    assert actual['native_record'] == review
    assert actual['documentary_state'] == 'met'
    assert actual['contribution_status'] == (
        'missing_contribution' if case == 'tail-missing' else 'recorded_human_contribution')
    support = fields['support']['native_record']
    assert support['reference_kind'] == 'protected_attestation' and support['availability'] == 'supplied'
    comparison = _one(doc, TAIL_FIELDS[49])
    assert 'missing_comparison_assessment' in _codes(doc, comparison)
    for entry in comparison['value']['records']:
        assert entry['fields'].get('process_qualification_state') != 'met'
        assert 'independent_corrective_capacity' not in entry['fields']


def _tail_records(doc, number):
    rows = _rows(doc, TAIL_FIELDS[number])
    assert rows and all(row['result_state'] == 'available' for row in rows)
    return [entry for row in rows for entry in row['value']['records']]


def _tail_context(doc, case, number):
    if number == 52:
        records = _tail_records(doc, 52)
        if case == 'minimal':
            assert not records
            return
        entry, = records
        stance = entry['fields']['native_record']
        assert stance['data'] == _tail_typed().relation('contradicts')['data']
        context = {r['id']: r for r in entry['fields']['context_records']}
        assert context['r-originates_from']['data'] == _tail_typed().relation('originates_from')['data']
        seed = _one(doc, 'seed_evidence_item_count')
        assert seed['value'] == 1 and _ids(_pop(doc, seed)['member_refs']) == ['e']
        return
    subject = 'anomaly' if case == 'tail-gaps' else 'H7-AN1'
    expected = _tail_typed().by_id(TAIL_CASES[case](), subject)
    anomalies = _tail_records(doc, 51)
    assert anomalies
    for entry in anomalies:
        fields = entry['fields']
        assert fields['native_record'] == expected
        if case == 'tail-gaps':
            refs = {r['id']: r for r in fields['context_records']}
            assert 'context_withheld_or_unavailable' in fields['reason_codes']
            assert refs['withheld']['availability'] == 'withheld'
            assert refs['support']['reference_kind'] == 'protected_attestation'
            assert refs['support']['availability'] == 'supplied'
    if number != 53:
        return
    links = _tail_records(doc, 53)
    eligible = {r['id'] for r in doc['results']
                if r['diagnostic_id'] == 'SIT-M010' and r['result_state'] == 'available'}
    assert sorted(entry['source'] for entry in links) == sorted(eligible)
    for entry in links:
        target = _lookup(doc, 'results', entry['source'])
        assert entry['fields'] == {'source_result_state': 'available', 'source_value_kind': target['value_kind']}
    fractions = _rows(doc, 'stage_occurrence_fraction')
    if case == 'tail-no-cohort':
        assert fractions
        for row in fractions:
            assert row['value'] is None and 'cohort_universe_unestablished' in _codes(doc, row)
    else:
        assert [r['value'] for r in fractions if r['value']] == [{'numerator': 0, 'denominator': 1}]
        partition, = [r['value'] for r in _rows(doc, 'stage_member_partition') if r['value']]
        assert {c['label']: _ids(c['member_refs']) for c in partition['categories']} == {
            'Y': [], 'F': ['H7-AN1'], 'U': []}
        assert _one(doc, 'seed_evidence_item_count')['value'] == 0


def _tail_provenance(doc, case, number):
    if number == 54:
        coverage = _tail_disclosures(doc, 54)
        if case == 'tail-direct':
            assert coverage == {}
            _tail_routing(doc, case)
            return
        if case == 'reference':
            source = _case('P4-REFERENCE-ONE-ORIGIN')
            row = coverage['P4-COVER']
            assert row['qualification_state'] == 'met'
            assert row['native_record'] == _tail_typed().by_id(source, 'P4-COVER')
        else:
            row = coverage['coverage']
            details = row['native_record']['data']['details']
            assert details['state'] == 'complete_for_scope' and details['omitted_refs'] == ['unresolved']
            assert row['qualification_state'] == 'unmet' and 'upstream_coverage_incomplete' in row['reason_codes']
        return
    if number == 55:
        gaps = _tail_disclosures(doc, 55)
        claim = gaps['claim']
        assert claim['native_record']['provenance']['basis_kind'] == 'documented_record'
        assert claim['native_record']['provenance']['evidence_ref_ids'] == ['locator_only']
        assert claim['qualification_state'] == 'unmet' and 'support_uninspectable' in claim['reason_codes']
        missing = gaps['artifact2']
        assert missing['native_record']['provenance']['method'] is None
        assert missing['native_record']['gaps'][0]['field'] == 'provenance.method'
        assert 'documentary_basis_incomplete' in missing['reason_codes']
        _tail_context(doc, case, 51)
        return
    if case == 'reference':
        source = _case('P4-REFERENCE-ONE-ORIGIN')
    else:
        source = _minimal() if case == 'minimal' else TAIL_CASES[case]()
    if number == 56:
        expected = {label: [] for label in ('declaration', 'documented_record', 'upstream_inference',
                                            'protected_attestation', 'unspecified')}
        for collection in ('inquiries', 'records', 'assertions'):
            for item in source[collection]:
                expected[item['provenance']['basis_kind']].append((collection, item['id']))
    else:
        expected = {label: [] for label in ('supplied', 'locator_only', 'withheld', 'unavailable')}
        for item in source['evidence_references']:
            expected[item['availability']].append(('evidence_references', item['id']))
        if case == 'minimal':
            assert 'support_uninspectable' in _tail_disclosures(doc, 55)['P4-W07-CLAIM']['reason_codes']
    row = _one(doc, TAIL_FIELDS[number])
    value = row['value']
    assert row['result_state'] == 'available' and value['total'] == sum(map(len, expected.values()))
    assert {c['label'] for c in value['categories']} == expected.keys()
    for category in value['categories']:
        members = expected[category['label']]
        assert category['count'] == len(members)
        assert sorted((r['collection'], r['identifier']) for r in category['member_refs']) == sorted(members)
        if number == 56 and case == 'minimal':
            assert not any(r['collection'] == 'assertions' for r in category['member_refs'])


def _tail_more_check(doc, case, number):
    if case in ('tail-compare', 'tail-unknown-method'):
        _tail_comparison_check(doc, case)
    elif number <= 50:
        _tail_review_check(doc, case)
    elif number <= 53:
        _tail_context(doc, case, number)
    else:
        _tail_provenance(doc, case, number)


def _tail_more_mutate(doc, number):
    if number == 49:
        entry = next(e for e in _tail_records(doc, 49) if 'contribution_status' in e['fields'])
        entry['fields']['independent_corrective_capacity'] = 1
    elif number == 50:
        _tail_disclosures(doc, 50)['actor']['native_record']['data']['actor_kind'] = 'software_agent'
    elif number == 51:
        _tail_records(doc, 51)[0]['fields']['native_record']['data']['claim_ref'] = 'H7-C1'
    elif number == 52:
        _pop(doc, _one(doc, 'seed_evidence_item_count'))['member_refs'] = []
    elif number == 53:
        link = next(e for e in _tail_records(doc, 53)
                    if _lookup(doc, 'results', e['source'])['field_key'] == 'stage_occurrence_fraction')
        link['fields']['numerator'] = 0
    elif number == 54:
        _tail_disclosures(doc, 54)['P4-COVER']['native_record']['data']['details']['dimensions'] = ['model_ancestry']
    elif number == 55:
        _tail_disclosures(doc, 55)['claim']['native_record']['provenance']['basis_kind'] = 'declaration'
    elif number == 56:
        categories = _one(doc, TAIL_FIELDS[56])['value']['categories']
        next(c for c in categories if c['label'] == 'upstream_inference')['label'] = 'documented_record'
    elif number == 57:
        categories = _one(doc, TAIL_FIELDS[57])['value']['categories']
        next(c for c in categories if c['label'] == 'supplied')['count'] = 2
    else:
        raise AssertionError(number)


def _tail_comparison(unresolved):
    typed = _tail_typed()
    events = _module('tests/unit/test_correction_outcomes.py')
    source = _tail_compact(typed.pool(), 'evaluation')
    source['inquiries'][0]['dependency_dimensions'] = ['analytical_method']
    review = typed.by_id(source, 'evaluation')
    review['data'].update(evaluation_kind='human_review', target_refs=['claim'], result_refs=[],
                          role_bindings=[dict(role='human_reviewer', object_ref='actor',
                                              evidence_ref_ids=[], qualifications=[])],
                          review_contribution='Checked dates directly.')
    second = events.duplicate(source, 'evaluation', 'other')
    second['data']['review_contribution'] = 'Recomputed elapsed time.'
    typed.by_id(source, 'support')['excerpt'] = (
        'Two procedures for one claim: date check and elapsed time calculation.')
    if unresolved:
        source['records'].append(typed.by_id(typed.pool(), 'unresolved'))
        events.duplicate(source, 'unresolved', 'missing')
        for item, dependency in ((review, 'missing'), (second, 'unresolved')):
            item['data']['role_bindings'][0].update(role='method_input', object_ref=dependency)
    else:
        events.duplicate(source, 'actor', 'peer')
        second['data']['role_bindings'][0]['object_ref'] = 'peer'
    assessment = typed.assertion('pair', 'assessment', dict(
        assessment_kind='independence', subject_refs=['evaluation', 'other'],
        details=dict(comparison_form='pairwise', dimension='analytical_method',
                     conclusion='independent_process', examined_dependency_refs=[],
                     unexamined_dimensions=['acquisition', 'model_ancestry', 'evaluation_rubric',
                                            'organizational_control'],
                     coverage_ref=None, scope_note='Two procedures on one object; method only.')))
    assessment['gaps'] = [dict(field='data.details.coverage_ref', reason='not_recorded', detail='No census.')]
    source['assertions'] = [events.supported(assessment)]
    for item in (review, second):
        events.supported(item)
    return _tail_log(source)


TAIL_CASES.update({
    'tail-compare': lambda: _tail_comparison(False),
    'tail-unknown-method': lambda: _tail_comparison(True),
})

TAIL_ROWS.update({
    '049-P': ('tail-compare', 'The two methods on one claim qualify only in the analytical dimension.'),
    '049-B': ('tail-unknown-method', 'Unknown method inputs block qualification but retain both native reviews.'),
})


def _tail_comparison_check(doc, case):
    expected = TAIL_CASES[case]()
    typed = _tail_typed()
    entries = _tail_records(doc, 49)
    pair, = [e['fields'] for e in entries if 'process_qualification_state' in e['fields']]
    assert pair['native_record'] == typed.by_id(expected, 'pair')
    assert pair['origin_qualification_state'] == 'not_applicable'
    for name in ('evaluation', 'other'):
        record, = [e['fields'] for e in entries if e['source']['identifier'] == name
                   and 'contribution_status' in e['fields']]
        assert record['native_record']['data'] == typed.by_id(expected, name)['data']
        assert record['documentary_state'] == 'met'
    assert _one(doc, 'submitted_comparison_member_count')['value'] == 2
    result = _one(doc, 'qualified_process_set_member_count')
    if case == 'tail-compare':
        assert pair['process_qualification_state'] == 'met'
        assert result['result_state'] == 'available' and result['value'] == 2
        assert sorted(_ids(_pop(doc, result)['member_refs'])) == ['evaluation', 'other']
    else:
        assert pair['process_qualification_state'] == 'unmet' and 'unknown_endpoint' in pair['reason_codes']
        assert result['result_state'] == 'unavailable' and result['value'] is None
        assert 'unknown_endpoint' in _codes(doc, result)
        traces = [c for f in doc['findings'] if 'SIT-M013' in f['diagnostic_refs'] and f['witness']
                  for c in f['witness']['components'] if c.get('kind') == 'complete_trace']
        assert any(len(t['observations']) == 2 and all('unknown_endpoint' in e['reason_codes'] for e in t['observations'])
                   for t in traces)


# Field number, public field key, diagnostic and value kind (Reporting §17).
_FIELD = {
    1: ('nominal_seed_artifact_record_count', 'SIT-M001', 'count'),
    2: ('unresolved_seed_artifact_reference_count', 'SIT-M001', 'count'),
    3: ('seed_evidence_item_count', 'SIT-M001', 'count'),
    4: ('claim_artifact_record_count', 'SIT-M001', 'count'),
    5: ('claim_unassigned_seed_artifact_record_count', 'SIT-M001', 'count'),
    6: ('reached_origin_record_count', 'SIT-M002', 'count'),
    7: ('documentary_origin_boundary_record_count', 'SIT-M002', 'count'),
    8: ('origin_boundary_disclosures', 'SIT-M002', 'record_disclosures'),
    9: ('submitted_comparison_member_count', 'SIT-M003', 'count'),
    10: ('qualified_process_set_member_count', 'SIT-M003', 'count'),
    11: ('qualified_origin_set_member_count', 'SIT-M003', 'count'),
    12: ('independence_assessment_disclosures', 'SIT-M003', 'record_disclosures'),
    13: ('per_seed_origin_memberships', 'SIT-M004', 'incidence'),
    14: ('origin_incidence_counts', 'SIT-M004', 'incidence'),
    15: ('seed_origin_dispositions', 'SIT-M004', 'partition'),
    16: ('documentary_origin_resolution_fraction', 'SIT-M004', 'fraction'),
    17: ('single_origin_contribution_hhi', 'SIT-M005', 'fraction'),
    18: ('immediate_evidence_layer_dispositions', 'SIT-M006', 'partition'),
    19: ('inherited_only_seed_fraction', 'SIT-M006', 'fraction'),
    20: ('inherited_only_completion_interval', 'SIT-M006', 'completion_interval'),
    21: ('unresolved_frontier_reference_count', 'SIT-M007', 'count'),
    22: ('unqualified_terminal_record_count', 'SIT-M007', 'count'),
    23: ('seed_items_with_unresolved_ancestry_count', 'SIT-M007', 'count'),
    24: ('ancestry_gap_disclosures', 'SIT-M007', 'record_disclosures'),
    25: ('shared_recorded_ancestor_count', 'SIT-M008', 'count'),
    26: ('matching_family_label_count', 'SIT-M008', 'count'),
    27: ('evaluator_overlap_disclosures', 'SIT-M008', 'record_disclosures'),
    28: ('evaluator_overlap_witnesses', 'SIT-M008', 'witness_collection'),
    29: ('externality_assessment_disclosures', 'SIT-M009', 'record_disclosures'),
    30: ('externality_stage_links', 'SIT-M009', 'record_disclosures'),
    31: ('pipeline_stage_disclosures', 'SIT-M010', 'record_disclosures'),
    32: ('stage_member_partition', 'SIT-M010', 'partition'),
    33: ('stage_occurrence_fraction', 'SIT-M010', 'fraction'),
    34: ('stage_occurrence_completion_interval', 'SIT-M010', 'completion_interval'),
    35: ('cohort_transition_disclosures', 'SIT-M010', 'record_disclosures'),
    36: ('cohort_transition_fraction', 'SIT-M010', 'fraction'),
    37: ('cohort_transition_completion_interval', 'SIT-M010', 'completion_interval'),
    38: ('declared_correction_route_witnesses', 'SIT-M011', 'witness_collection'),
    39: ('applicable_authorized_route_witnesses', 'SIT-M011', 'witness_collection'),
    40: ('correction_route_disclosures', 'SIT-M011', 'record_disclosures'),
    41: ('correction_case_record_count', 'SIT-M012', 'count'),
    42: ('handling_event_record_count', 'SIT-M012', 'count'),
    43: ('linked_change_event_record_count', 'SIT-M012', 'count'),
    44: ('documentary_linked_change_target_count', 'SIT-M012', 'count'),
    45: ('cases_with_documentary_linked_change_count', 'SIT-M012', 'count'),
    46: ('correction_case_disclosures', 'SIT-M012', 'record_disclosures'),
    47: ('correction_target_change_disclosures', 'SIT-M012', 'record_disclosures'),
    48: ('reported_capacity_disclosures', 'SIT-M012', 'record_disclosures'),
    49: ('corrective_independence_disclosures', 'SIT-M013', 'record_disclosures'),
    50: ('human_contribution_disclosures', 'SIT-M013', 'record_disclosures'),
    51: ('anomaly_context_disclosures', 'SIT-M014', 'record_disclosures'),
    52: ('contestation_disclosures', 'SIT-M014', 'record_disclosures'),
    53: ('tail_stage_result_links', 'SIT-M014', 'record_disclosures'),
    54: ('coverage_disclosures', 'SIT-M015', 'record_disclosures'),
    55: ('documentary_basis_gap_disclosures', 'SIT-M015', 'record_disclosures'),
    56: ('declared_basis_inventory', 'SIT-M015', 'partition'),
    57: ('reference_availability_inventory', 'SIT-M015', 'partition'),
}
_ROWS = {**INV_ROWS, **ORIGIN_ROWS, **COMP_ROWS, **MID_ROWS, **TAIL_ROWS}
_CASES = {**BASE_CASES, **ORIGIN_CASES, **COMP_CASES, **MID_CASES, **TAIL_CASES}
_DELTAS = {**ORIGIN_DELTAS, **COMP_DELTAS, **MID_DELTAS, **TAIL_DELTAS}
_HANDLERS = {
    **dict.fromkeys(INV_ROWS, (_inv_check, _inv_mutate)),
    **dict.fromkeys(ORIGIN_ROWS, (_origin_check, _origin_mutate)),
    **dict.fromkeys(COMP_ROWS, (_comp_check, _comp_mutate)),
    **dict.fromkeys(MID_ROWS, (_mid_check, _mid_mutate)),
    **dict.fromkeys(TAIL_ROWS, (_tail_check, _tail_mutate)),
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



def _time_case():
    source = _case('P4-DECLARED-ORIGIN-PAIR')
    known = _module('tests/unit/test_process_comparison.py').known
    source['inquiries'][0]['as_of'] = known('2026-01-10T13:00:00Z')
    source['assertions'][0]['scope']['effective_window'].update(
        start=known('2026-01-10T15:00:00Z'), end=known('2026-01-10T11:00:00Z'))
    return source


def _registry_case(kind):
    """Validation §§14.2-3: distinct typed premises, no taxonomy by source prose."""
    owner = _module('tests/unit/test_findings.py')
    if kind == 'declared':
        source = _case('P4-REFERENCE-ONE-ORIGIN')
        boundary = next(r for r in source['assertions'] if r['data'].get('assessment_kind') == 'origin_boundary')
        boundary['data']['details']['boundary_role'] = 'declared_origin'
        return source
    if kind == 'ambiguous':
        source = _mid_stage('missing')
        extra = copy.deepcopy(owner.h.cases.by_id(source, 'H7-PS-A'))
        extra['id'] = 'other'
        extra['data']['stage_key'] = 'other'
        source['records'].append(extra)
        source['assertions'][0]['data']['subject_refs'].append('other')
        return source
    if kind == 'closed':
        source = owner.r.small(direct=False, coverage='complete_for_scope', authority=False)
        leg = owner.r.edge(source, 'denied-leg', 'channel', 'claim')
        leg['data']['polarity'] = 'denied'
        leg['provenance'].update(basis_kind='declaration', evidence_ref_ids=[])
        return _tail_compact(source, 'channel')
    if kind == 'control':
        source = _tail_compact(owner.corrective_control(), 'channel', 'model', 'unrelated-provider')
        source['inquiries'][0].update(target_object_refs=['model'], dependency_dimensions=['organizational_control'],
                                      coverage_assertion_refs=[])
        source['assertions'] = [r for r in source['assertions'] if r['id'] != 'coverage']
        return source
    source = _pool('artifact', 'artifact2', 'model', 'anomaly')
    row = owner.relation(source, 'cites')
    owner.assessment(source, 'classification')
    if kind == 'pointer':
        source['evidence_references'] = owner.h.cases.pool()['evidence_references']
        source['evidence_references'][0].update(reference_kind='record_pointer',
                                               record_ref='r-cites', artifact_ref=None, excerpt=None)
        row['provenance'].update(basis_kind='documented_record', evidence_ref_ids=['support'])
    else:
        assert kind == 'joint'
        data = owner.relation(source, 'derived_from')['data']
        data.update(from_ref='artifact', to_ref='artifact2', dimension=None)
        del data['details']['transformer_ref']
        owner.relation(source, 'generated_by')
    return source


_REGISTRY_CASES = {
    'reg-' + key: (lambda key=key: _registry_case(key))
    for key in ('joint', 'pointer', 'control', 'closed', 'ambiguous', 'declared')
}
_CASES.update(_REGISTRY_CASES)
_CASES['time-reversed'] = _time_case

# Independent branch choices from Validation §14.1. Each PC is checked on its
# own public field, not inferred from a global capability or registry count.
_PC_BRANCHES = {
    **{pc: ('reference', 'seed_evidence_item_count') for pc in ('PC01', 'PC02', 'PC03', 'PC24')},
    **{pc: ('reference', 'documentary_origin_boundary_record_count')
       for pc in ('PC04', 'PC05', 'PC06', 'PC07', 'PC08', 'PC09', 'PC10')},
    'PC11': ('strong', 'independence_assessment_disclosures'),
    'PC12': ('reference', 'single_origin_contribution_hhi'),
    'PC13': ('reference', 'immediate_evidence_layer_dispositions'),
    'PC14': ('mid-ancestor', 'evaluator_overlap_disclosures'),
    'PC15': ('mid-internal', 'externality_assessment_disclosures'),
    'PC16': ('mid-fraction', 'stage_occurrence_fraction'),
    'PC17': ('mid-fraction', 'stage_occurrence_fraction'),
    'PC18': ('mid-fraction', 'cohort_transition_fraction'),
    'PC19': ('tail-baseline', 'applicable_authorized_route_witnesses'),
    'PC20': ('tail-baseline', 'applicable_authorized_route_witnesses'),
    'PC21': ('tail-two', 'cases_with_documentary_linked_change_count'),
    'PC22': ('tail-review', 'human_contribution_disclosures'),
    'PC23': ('reg-joint', 'anomaly_context_disclosures'),
}

# Validation §14.2. Each tuple identifies the narrow Result field on which
# the reason applies and a completed control on which that premise is absent.
_REASON_BRANCHES = {
    'multi_origin_unallocated': ('two-origins', 'two-seeds', 'single_origin_contribution_hhi'),
    'temporal_inconsistency': ('time-reversed', 'strong', 'qualified_process_set_member_count'),
    'no_seed_contributions': ('minimal', 'reference', 'seed_evidence_item_count'),
    'zero_denominator': ('strong', 'reference', 'documentary_origin_resolution_fraction'),
    'missing_comparison_assessment': ('reference', 'strong', 'independence_assessment_disclosures'),
    'scope_unestablished': ('contrary', 'strong', 'independence_assessment_disclosures'),
    'dimension_not_selected': ('minimal', 'reference', 'documentary_origin_boundary_record_count'),
    'unknown_endpoint': ('unresolved', 'versions', 'unresolved_seed_artifact_reference_count'),
    'upstream_coverage_incomplete': ('mid-ancestor', 'reference', 'evaluator_overlap_disclosures'),
    'unqualified_origin_boundary': ('unqualified', 'reference', 'documentary_origin_resolution_fraction'),
    'baseline_or_scope_cut': ('baseline', 'reference', 'documentary_origin_resolution_fraction'),
    'declared_origin_only': ('reg-declared', 'reference', 'documentary_origin_resolution_fraction'),
    'identity_unresolved': ('tail-bad', 'tail-two', 'correction_case_disclosures'),
    'premise_disputed': ('mid-multi', 'mid-fraction', 'stage_member_partition'),
    'lineage_cycle': ('mid-loop', 'mid-ancestor', 'evaluator_overlap_witnesses'),
    'support_uninspectable': ('mid-ancestor', 'reference', 'human_contribution_disclosures'),
    'documentary_basis_incomplete': ('mid-ancestor', 'reference', 'human_contribution_disclosures'),
    'self_supporting_assurance': ('reg-pointer', 'reg-joint', 'documentary_basis_gap_disclosures'),
    'time_applicability_unknown': ('tail-dates', 'tail-baseline', 'coverage_disclosures'),
    'roles_incomplete': ('mid-role', 'mid-ancestor', 'evaluator_overlap_disclosures'),
    'externality_unestablished': ('mid-gap', 'mid-internal', 'externality_assessment_disclosures'),
    'cohort_anchor_missing': ('minimal', 'mid-fraction', 'stage_member_partition'),
    'cohort_anchor_ambiguous': ('reg-ambiguous', 'mid-fraction', 'stage_member_partition'),
    'cohort_universe_unestablished': ('mid-repeat', 'mid-fraction', 'stage_member_partition'),
    'stage_classification_unresolved': ('mid-use', 'mid-fraction', 'stage_occurrence_fraction'),
    'transition_baseline_unestablished': ('mid-missing', 'mid-fraction', 'cohort_transition_completion_interval'),
    'route_not_recorded': ('tail-absent', 'tail-direct', 'correction_route_disclosures'),
    'authority_unestablished': ('tail-limited', 'tail-baseline', 'correction_route_disclosures'),
    'authority_inapplicable': ('tail-dates', 'tail-baseline', 'correction_route_disclosures'),
    'change_evidence_missing': ('tail-bad', 'tail-two', 'correction_case_disclosures'),
    'before_after_unresolved': ('tail-bad', 'tail-two', 'correction_case_disclosures'),
    'context_withheld_or_unavailable': ('mid-label-gap', 'mid-family', 'evaluator_overlap_disclosures'),
    'no_applicable_subject': ('mid-use', 'mid-fraction', 'cohort_transition_fraction'),
    'completion_interval_not_needed': ('mid-fraction', 'mid-use', 'stage_occurrence_completion_interval'),
}
_DORMANT_REASONS = ('outside_v01', 'analysis_not_selected', 'comparison_scope_mismatch')
_STOP_REASONS = ('input_not_accepted', 'resource_limit_reached', 'execution_failed')

# Validation §14.3. Witness inputs are literal source IDs; only the listed
# evidentiary form and narrow associations are expected for each finite case.
_FINDING_BRANCHES = {
    'shared_origin_witness': ('two-seeds', 'positive_witness', (1,), ('e', 'f', 'O', 'x', 'y')),
    'citation_path_witness': ('reg-joint', 'positive_witness', (2,), ('r-cites',)),
    'transformation_path_witness': ('reg-joint', 'positive_witness', (2,), ('r-derived_from',)),
    'model_mediated_derivation_witness': ('reg-joint', 'positive_witness', (4,),
                                          ('r-generated_by', 'r-derived_from', 'model')),
    'view_cycle_witness': ('mid-loop', 'positive_witness', (5,), ('model', 'left')),
    'assurance_loop_limitation': ('reg-pointer', 'qualification_gap', (5,), ('r-cites', 'support')),
    'evaluator_overlap_witness': ('mid-ancestor', 'positive_witness', (6,), ('evaluation', 'model3')),
    'family_label_match': ('mid-family', 'attributed_observation', (6,), ('evaluation', 'model2')),
    'provenance_gap': ('unqualified', 'qualification_gap', (8,), ('e', 'origin')),
    'verification_scope_limitation': ('reg-joint', 'qualification_gap', (9,), ('a-classification',)),
    'independence_record_conflict': ('contrary', 'recorded_conflict', (), ('comparison', 'second')),
    'correction_dependency_witness': ('reg-control', 'positive_witness', (10,), ('target-owner', 'channel')),
    'correction_route_limitation': ('tail-dates', 'qualification_gap', (10, 11), ('channel',)),
    'case_handling_disclosure': ('tail-two', 'attributed_observation', (11,), ('submission',)),
    'linked_change_disclosure': ('tail-two', 'attributed_observation', (), ('submission', 'change')),
    'downstream_change_undocumented': ('tail-bad', 'qualification_gap', (11,), ('submission',)),
    'externality_stage_limitation': ('mid-gap', 'qualification_gap', (12,), ('ext',)),
    'recorded_stage_exclusion': ('mid-fraction', 'attributed_observation', (14,), ('H7-EF', 'H7-PS-F')),
    'anomaly_or_contestation_disclosure': ('reg-joint', 'attributed_observation', (), ('anomaly',)),
    'attributed_external_observation': ('mid-role', 'attributed_observation', (), ('evaluation',)),
    'scoped_no_witness': ('reg-closed', 'bounded_absence_under_declared_coverage', (), ('coverage', 'channel')),
    'recorded_data_conflict': ('mid-multi', 'recorded_conflict', (), ('yes-B', 'no-B')),
}
_OBSERVATION_BRANCHES = {
    'positive_witness': 'citation_path_witness',
    'no_witness_in_examined_view': 'scoped_no_witness',
    'bounded_absence_under_declared_coverage': 'scoped_no_witness',
    'attributed_observation': 'family_label_match',
    'qualification_gap': 'assurance_loop_limitation',
    'recorded_conflict': 'recorded_data_conflict',
}


def _registry_contract(item, shape, member):
    # N01 checks both the closed structural schema and the independent Python
    # component boundary. No component-only sample counts as a public trigger.
    contract = _module('tests/contract/test_report_contract.py')
    contract.assert_component(item, shape)
    changed = copy.deepcopy(item)
    changed[member] = 'UNREGISTERED_' + item[member]
    contract.reject_component(changed, shape)


@pytest.mark.parametrize('code', sorted(_PC_BRANCHES))
def test_public_prerequisite_scope(code, reports):
    case, field = _PC_BRANCHES[code]
    doc = reports(case)
    rows = _rows(doc, field)
    if code == 'PC18':
        rows = [_mid_target(doc, field, 'H7-COV-SEL')]
    assert rows
    for result in rows:
        checks = [_lookup(doc, 'checks', key) for key in result['check_refs']]
        selected = [c for c in checks if c['check_id'] == code]
        assert len(selected) == 1
        check = selected[0]
        assert check['scope_ref'] == result['scope_ref']
        assert check['state'] == 'met' and check['note'].strip()
        _registry_contract(check, 'PrerequisiteCheck', 'check_id')


def _registry_stop(code, monkeypatch):
    public = _module('tests/integration/test_public_audit.py')
    if code == 'input_not_accepted':
        doc = public._assert_complete_formats(audit_bundle({}))
        assert doc['input_validation']['state'] == 'rejected'
        assert doc['run']['processing_state'] == 'rejected'
    else:
        from source_integrity_toolkit import AuditAbort
        from source_integrity_toolkit.runtime import boundary

        def stop(prepared, plan, budget):
            if code == 'resource_limit_reached':
                budget.charge(budget.remaining + 1)
            raise RuntimeError('fictional execution fault')

        monkeypatch.setattr(boundary, '_complete_analysis', stop)
        if code == 'resource_limit_reached':
            with pytest.raises(AuditAbort) as stopped:
                audit_bundle(_minimal())
            error = stopped.value
            assert (error.reason_code, error.input_validation_state) == (code, 'accepted')
            assert (error.processing_state, error.publication_state) == ('interrupted', 'not_published')
            assert not hasattr(error, 'report')
            return
        doc = public._assert_complete_formats(audit_bundle(_minimal()))
        assert doc['input_validation']['state'] == 'accepted' and doc['run']['processing_state'] == 'failed'
    for key in ('results', 'checks', 'scopes', 'populations', 'basis_index', 'capabilities',
                'observability_domains', 'findings'):
        assert doc[key] == []
    assert {r['code'] for r in doc['reasons']} == {code}
    for reason in doc['reasons']:
        assert reason['classification'] == 'execution' and reason['scope_ref'] is None
        assert not reason['affected_result_refs'] and not reason['input_refs']
        _registry_contract(reason, 'Reason', 'code')


@pytest.mark.parametrize('code', (*_REASON_BRANCHES, *_DORMANT_REASONS, *_STOP_REASONS))
def test_public_reason_branch(code, reports, monkeypatch):
    if code in _REASON_BRANCHES:
        case, control, field = _REASON_BRANCHES[code]
        doc = reports(case)
        matched = [(result, reason) for result in _rows(doc, field) for reason in doc['reasons']
                   if reason['code'] == code and reason['id'] in result['reason_refs']]
        assert matched
        # Case-specific categories only, never a global code-to-class rule.
        expected = 'evidence_gap'
        if code in ('dimension_not_selected', 'completion_interval_not_needed', 'no_applicable_subject'):
            expected = 'structural_inapplicability'
        if code == 'premise_disputed':
            expected = 'conflict'
        for result, reason in matched:
            assert reason['classification'] == expected and reason['detail'].strip()
            assert reason['scope_ref'] == result['scope_ref']
            assert result['id'] in reason['affected_result_refs']
            _registry_contract(reason, 'Reason', 'code')
        other = reports(control)
        rows = _rows(other, field)
        if code in ('transition_baseline_unestablished', 'no_applicable_subject'):
            rows = [_mid_target(other, field, 'H7-COV-SEL')]
        assert rows and all(code not in _codes(other, r) for r in rows)
        return
    reference = reports('reference')
    assert code not in {r['code'] for r in reference['reasons']}
    if code in _STOP_REASONS:
        _registry_stop(code, monkeypatch)
        if code != 'resource_limit_reached':
            return
    sample = _module('tests/contract/test_report_contract.py').component_examples()['Reason']
    sample['code'] = code
    if code == 'resource_limit_reached':
        sample.update(classification='execution', scope_ref=None, affected_result_refs=[], input_refs=[])
    elif code in _DORMANT_REASONS:
        sample['classification'] = 'release_boundary'
        for case in ('minimal', 'mid-ancestor', 'reg-joint'):
            doc = reports(case)
            assert {c['diagnostic_id'] for c in doc['capabilities']} == {f'SIT-M{i:03d}' for i in range(1, 16)}
            assert {r['field_key'] for r in doc['results']} == {row[0] for row in _FIELD.values()}
            assert code not in {r['code'] for r in doc['reasons']}
            assert any('detection' in limit for limit in doc['release_limits'])
    _registry_contract(sample, 'Reason', 'code')


def _registry_findings(doc, code, kind, inputs):
    return [f for f in doc['findings'] if f['condition_code'] == code and f['observation_kind'] == kind
            and set(inputs) <= set(_ids(f['witness']['input_refs']))]


@pytest.mark.parametrize('code', tuple(_FINDING_BRANCHES))
def test_public_finding_condition(code, reports):
    case, kind, threats, inputs = _FINDING_BRANCHES[code]
    doc = reports(case)
    rows = _registry_findings(doc, code, kind, inputs)
    assert rows
    for finding in rows:
        assert set(finding['threat_family_refs']) == {f'SIT-TH{t:03d}' for t in threats}
        assert finding['statement'].strip() and finding['interpretation_limit'].strip()
        assert _scope(doc, finding)['inquiry_ref'] == doc['capabilities'][0]['inquiry_ref']
        if code == 'independence_record_conflict':
            assert 'second' in _ids(finding['contrary_input_refs'])
        _registry_contract(finding, 'Finding', 'condition_code')
    control = {'shared_origin_witness': 'reference', 'evaluator_overlap_witness': 'mid-family', 'family_label_match': 'mid-case',
               'view_cycle_witness': 'mid-ancestor', 'assurance_loop_limitation': 'reg-joint',
               'externality_stage_limitation': 'mid-internal', 'recorded_stage_exclusion': 'mid-single',
               'correction_route_limitation': 'tail-baseline', 'downstream_change_undocumented': 'tail-two',
               'independence_record_conflict': 'strong', 'recorded_data_conflict': 'mid-fraction',
               'scoped_no_witness': 'tail-absent'}.get(code, 'minimal')
    assert not _registry_findings(reports(control), code, kind, inputs)


@pytest.mark.parametrize('kind', tuple(_OBSERVATION_BRANCHES))
def test_public_observation_kind(kind, reports):
    code = _OBSERVATION_BRANCHES[kind]
    case, _, _, inputs = _FINDING_BRANCHES[code]
    if kind == 'no_witness_in_examined_view':
        case = 'tail-absent'
    doc = reports(case)
    rows = _registry_findings(doc, code, kind, inputs)
    assert rows
    for finding in rows:
        _registry_contract(finding, 'Finding', 'observation_kind')
        if code == 'scoped_no_witness':
            assert finding['population_refs'] and not finding['threat_family_refs']
            assert 'coverage' in _ids(_scope(doc, finding)['coverage_refs'])
            components = finding['witness']['components']
            assert components and all(c['kind'] != 'path' for c in components)
            coverage = _mid_fields(_one(doc, 'correction_route_disclosures'))['coverage']['native_record']
            status = 'complete_for_scope' if kind == 'bounded_absence_under_declared_coverage' else 'partial'
            assert coverage['data']['details']['state'] == status


@pytest.mark.parametrize('coverage, leg_id, absence', (
    ('partial', 'no', 'no_witness_in_examined_view'),
    ('complete_for_scope', 'denied-leg', 'bounded_absence_under_declared_coverage'),
))
def test_documented_denial_preserves_route_scope_without_a_positive_path(coverage, leg_id, absence):
    """P3-W12: a supplied basis for a denial does not affirm the propagation."""
    route = _module('tests/unit/test_correction_routes.py')
    source = _tail_compact(route.small(direct=False, authority=False, coverage=coverage), 'channel')
    leg = route.edge(source, leg_id, 'channel', 'claim')
    leg['data']['polarity'] = 'denied'
    if coverage == 'partial':
        _tail_log(source)
    assert leg['provenance']['evidence_ref_ids'] == ['support']
    assert source['evidence_references'][0]['availability'] == 'supplied'
    before = copy.deepcopy(source)
    report = audit_bundle(source)
    assert source == before
    assert report.run['processing_state'] == 'completed'
    doc = _module('tests/integration/test_public_audit.py')._assert_complete_formats(report)
    _check_links(doc, source)

    disclosure = _one(doc, 'correction_route_disclosures')
    fields = _tail_fields(disclosure)
    assert fields[leg_id]['native_record'] == leg
    assert fields['coverage']['native_record']['data']['details']['state'] == coverage
    assert fields['channel']['declared_route_recorded'] is False
    assert fields['channel']['authorized_route_recorded'] is False
    assert fields['channel']['absence_description'] == absence
    for field in ('declared_correction_route_witnesses', 'applicable_authorized_route_witnesses'):
        row = _one(doc, field)
        assert row['scope_ref'] == disclosure['scope_ref']
        assert row['result_state'] == 'available' and row['value'] == {'witness_refs': []}
        assert not row['witness_refs']
        reasons = _codes(doc, row)
        assert 'route_not_recorded' in reasons
        assert ('upstream_coverage_incomplete' in reasons) == (coverage == 'partial')
    scoped = [f for f in doc['findings'] if f['scope_ref'] == disclosure['scope_ref']]
    finding, = [f for f in scoped if f['condition_code'] == 'scoped_no_witness']
    assert finding['observation_kind'] == absence and not finding['threat_family_refs']
    assert set(_ids(finding['witness']['input_refs'])) == {'channel', 'claim', 'coverage'}
    assert not any(f['observation_kind'] == 'positive_witness' for f in doc['findings'])
    # The native assertion-to-support link exists. Only the route search is
    # empty; a non-affirmed owner cannot turn that link into an absent one.
    for item in doc['findings']:
        scope = _scope(doc, item)
        if scope['graph_view'] == 'assertion_assurance' and leg_id in _ids(scope['target_refs']):
            assert item['condition_code'] != 'scoped_no_witness'
