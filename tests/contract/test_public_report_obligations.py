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


MID_CASES = {
    **{'mid-' + key: (lambda key=key: _mid_eval(key))
       for key in ('ancestor', 'removed', 'family', 'case', 'label-gap', 'role', 'actor', 'loop')},
    **{'mid-' + key: (lambda key=key: _mid_ext(key))
       for key in ('internal', 'gap', 'stages', 'repeat', 'retry')},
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
}

MID_DELTAS = {
    '025-N': 'mid-ancestor',
    '026-N': 'mid-family',
    '031-N': 'mid-repeat',
}


def _mid_check(code, doc, case):
    if int(code[:3]) <= 28:
        _mid_eval_check(code, doc, case)
    elif int(code[:3]) <= 31:
        _mid_ext_check(code, doc, case)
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
    else:
        raise AssertionError(code)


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
}
_ROWS = {**INV_ROWS, **MID_ROWS}
_CASES = {**BASE_CASES, **MID_CASES}
_DELTAS = {**MID_DELTAS}
_HANDLERS = {
    **dict.fromkeys(INV_ROWS, (_inv_check, _inv_mutate)),
    **dict.fromkeys(MID_ROWS, (_mid_check, _mid_mutate)),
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
