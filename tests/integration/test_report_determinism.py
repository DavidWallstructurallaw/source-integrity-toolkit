# Copyright 2026 Xiangyu Guo
# SPDX-License-Identifier: Apache-2.0
"""VG018 / Reporting §19.2: public byte stability and source-native order."""
import copy
import importlib.util
from pathlib import Path

from source_integrity_toolkit import audit_bundle


_spec = importlib.util.spec_from_file_location(
    'sit_w09_delivery_oracle', Path(__file__).with_name('test_public_audit.py'))
public = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(public)


def _observe(source, qualifications):
    before = copy.deepcopy(source)
    report = audit_bundle(source)
    assert source == before
    doc = public._assert_complete_formats(report)
    assert doc['report_kind'] == 'audit_report'
    assert doc['input_validation']['state'] == 'accepted'
    assert doc['run']['processing_state'] == 'completed'

    def result(key):
        row, = (row for row in doc['results'] if row['field_key'] == key)
        assert row['result_state'] == 'available'
        return row

    origin = result('reached_origin_record_count')
    assert origin['value'] == 1
    assert result('single_origin_contribution_hhi')['value'] == {'numerator': 1, 'denominator': 1}
    path, = (part for finding in doc['findings'] if finding['id'] in origin['witness_refs']
             for part in finding['witness']['components'] if part.get('kind') == 'path')
    assert [node['ref']['identifier'] for node in path['nodes']] == ['P4-E1', 'P4-O1']
    assert [edge['source_ref']['identifier'] for edge in path['edges']] == ['P4-PARENT']
    disclosure, = result('origin_boundary_disclosures')['value']['records']
    assert disclosure['source']['identifier'] == 'P4-BOUND'
    provenance = disclosure['fields']['native_record']['provenance']
    assert provenance['evidence_ref_ids'] == ['P4-SECOND']
    assert provenance['qualifications'] == qualifications
    return report, (report.to_json_bytes(), report.to_markdown_bytes())


def test_public_replay_ignores_entity_order_but_preserves_native_order():
    source = public._public_case('P4-REFERENCE-ONE-ORIGIN')
    support, = source['evidence_references']
    source['evidence_references'].append(dict(support, id='P4-SECOND', excerpt='Boundary log.'))
    boundary, = (row for row in source['assertions'] if row['id'] == 'P4-BOUND')
    order = ['Z: supplied log only.', 'A: scope limited.']
    boundary['provenance'].update(evidence_ref_ids=['P4-SECOND'], qualifications=order[:])
    first, original = _observe(source, order)

    # Reuse identical source IDs in the same mutable dossier. Only this ordered
    # native array changes; a cache keyed by IDs would silently lose the edit.
    boundary['provenance']['qualifications'].reverse()
    second, changed = _observe(source, order[::-1])
    assert changed[0] != original[0] and changed[1] != original[1]

    boundary['provenance']['qualifications'].reverse()
    for group in ('records', 'assertions', 'evidence_references'):
        assert len(source[group]) > 1
        source[group].reverse()
    _, replay = _observe(source, order)
    assert replay == original
    for report, expected in ((first, original), (second, changed)):
        assert (report.to_json_bytes(), report.to_markdown_bytes()) == expected
        assert public._assert_complete_formats(report)['run']['processing_state'] == 'completed'


def _p6_w08_dossier(raw, variant):
    """Only entity sets may move. Keep every nested ordered array intact."""
    import json

    assert variant in ("original", "repeat", "permuted")
    source = json.loads(raw)
    if variant == "permuted":
        for name in ("records", "assertions", "evidence_references"):
            assert len(source[name]) > 1
            source[name].reverse()
        assert source != json.loads(raw)
    return source
