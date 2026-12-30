"""H7 contract controls. W02 checks inputs; W07 checks the two complete encodings.

Use only the original bytes and elementary case-specific calculations. No
production planner, report, ledger, coverage index or previous run is an oracle.
"""

from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
CASES = {"H7-01": 23, "H7-V01": 23, "H7-V02": 22, "H7-V03": 23}


def _originals(case):
    raw = (ROOT / "tests/fixtures/hero/fixture_manifest.json").read_bytes()
    assert sha256(raw).hexdigest() == "607fad79a03d6388e15cc3384c738cea6a1757574af9d333aca34676d141b7a6"
    files = json.loads(raw)["files"]

    def original(role, path):
        entry, = (f for f in files if f["case_id"] == case and f["role"] == role)
        assert entry["path"] == path
        data = (ROOT / path).read_bytes()
        assert len(data) == entry["bytes"]
        assert sha256(data).hexdigest() == entry["sha256"]
        return json.loads(data)

    path = f"tests/fixtures/hero/{case}.bundle.json"
    source = original("input", path)
    oracle = original("test_only_oracle", f"tests/golden/{case}.logical.json")
    assert oracle["case_id"] == case and oracle["fixture_path"] == path
    return source, oracle


def _fraction(numerator, denominator):
    # Keep the documentary denominator, including 5/5 and 25/25.
    return {"numerator": numerator, "denominator": denominator}


def _same(actual, expected):
    # Python equality alone accepts True in place of a count of one.
    assert json.dumps(actual, sort_keys=True) == json.dumps(expected, sort_keys=True)


def _ancestry(seeds, links, records):
    """Enumerate the finite acquisition paths of these four acyclic fixtures."""
    def paths(node, prefix):
        assert node not in prefix
        if node not in links:
            yield [*prefix, node]
        for relation, parent in links.get(node, ()):
            yield from paths(parent, [*prefix, node, relation])

    rows = []
    for seed in seeds:
        witnesses = list(paths(seed, []))
        ends = {path[-1] for path in witnesses}
        origins = sorted(ref for ref in ends if records[ref]["kind"] == "origin_event")
        row = {"seed_ref": seed, "qualified_origin_refs": origins}
        if len(witnesses) == 1:
            row["finite_witness"] = witnesses[0]
        else:
            row["required_immediate_parent_refs"] = [p for _, p in links[seed]]
            row["required_relation_refs"] = [r for r, _ in links[seed]]
        if not origins:
            frontier, = ends
            assert records[frontier]["kind"] == "unresolved_reference"
            row["frontier_ref"] = frontier
            row["origin_disposition"] = "unresolved_or_conflicted"
            row["immediate_disposition"] = "unresolved_at_evidence_layer"
        else:
            assert set(origins) == ends
            row["origin_disposition"] = (
                "single_documented_origin" if len(origins) == 1 else "multiple_documented_origins"
            )
            parents = {records[p]["kind"] for _, p in links[seed]}
            if parents == {"evidence_item"}:
                row["immediate_disposition"] = "inherited_only_at_evidence_layer"
            else:
                assert parents == {"origin_event"}
                row["immediate_disposition"] = "direct_origin_link_only"
        rows.append(row)
    return rows


def _check(case, source, oracle):
    inquiry, = source["inquiries"]
    claim, = inquiry["target_claim_refs"]
    seeds = inquiry["seed_evidence_refs"]
    artifacts = inquiry["seed_artifact_refs"]
    n = len(seeds)
    records = {r["id"]: r for r in source["records"]}
    assertions = {a["id"]: a["data"] for a in source["assertions"]}
    assert oracle["scope"] == {
        "inquiry_ref": inquiry["id"], "claim_ref": claim, "origin_dimension": "acquisition",
        "temporal_basis": "snapshot_structural", "snapshot_id": source["snapshot_id"],
    }
    groups = oracle["populations"]
    assert groups["source_contributions"] == seeds
    assert groups["source_artifacts"] == artifacts
    assert all(records[a]["kind"] == "artifact" for a in artifacts)
    assigned = {records[s]["data"]["artifact_ref"] for s in seeds if records[s]["data"]["claim_ref"] == claim}

    links = defaultdict(list)
    boundaries = {}
    for assertion in source["assertions"]:
        ref, data = assertion["id"], assertion["data"]
        if data.get("dimension") == "acquisition":
            assert assertion["scope"]["claim_refs"] == [claim]
            assert assertion["scope"]["inquiry_refs"] == [inquiry["id"]]
            assert data["polarity"] == "affirmed"
            links[data["from_ref"]].append((ref, data["to_ref"]))
        if data.get("assessment_kind") == "origin_boundary":
            details = data["details"]
            assert details["dimension"] == "acquisition" and details["boundary_role"] == "documented_origin"
            assert assertions[details["coverage_ref"]]["details"]["state"] == "complete_for_scope"
            origin, = data["subject_refs"]
            boundaries[origin] = ref

    rows = _ancestry(seeds, links, records)
    _same(oracle["origin_rows"], rows)
    for layer in ("origin", "immediate"):
        counts = Counter(row[f"{layer}_disposition"] for row in rows)
        order = oracle[f"{layer}_partition_order"]
        assert set(counts) <= set(order)
        _same(oracle[f"{layer}_partition_counts"], [counts[key] for key in order])

    members = defaultdict(list)
    for row in rows:
        for origin in row["qualified_origin_refs"]:
            members[origin].append(row["seed_ref"])
    _same(oracle["origin_incidences"], [
        {"origin_ref": ref, "member_refs": refs, "count": len(refs), "fraction": _fraction(len(refs), n)}
        for ref, refs in sorted(members.items())
    ])
    # Comparison, pipeline cohort and correction targets do not shrink with V01's seed list.
    comparison = assertions["H7-IND12"]
    pair = comparison["subject_refs"]
    assert comparison["details"]["conclusion"] == "independent_process"
    assert comparison["details"]["dimension"] == "acquisition"
    assert groups["comparison_members"] == pair and set(pair) == set(boundaries)
    influence = oracle["pipeline"][-1]
    uses = [r["data"] for r in records.values()
            if r["kind"] == "pipeline_record" and r["data"]["stage"] == "influence"]
    assert influence["cohort_refs"] == groups["pipeline_cohort"] == [u["subject_ref"] for u in uses]
    for state, key in (("occurred", "positive_refs"), ("did_not_occur", "negative_refs"), ("unknown", "unknown_refs")):
        assert influence[key] == [u["subject_ref"] for u in uses if u["state"] == state]

    expected = {}

    def add(field, value, state="available", *reasons):
        expected["SIT-" + field] = {
            "execution_state": "completed", "result_state": state,
            "value": value, "required_reason_codes": list(reasons),
        }

    add("M001.nominal_seed_artifact_record_count", len(artifacts))
    add("M001.unresolved_seed_artifact_reference_count", 0)
    add("M001.seed_evidence_item_count", n)
    add("M001.claim_artifact_record_count", len(assigned))
    add("M001.claim_unassigned_seed_artifact_record_count", len(set(artifacts) - assigned))
    disclosures = sorted(boundaries[o] for o in members)
    add("M002.reached_origin_record_count", len(members))
    add("M002.documentary_origin_boundary_record_count", len(disclosures))
    add("M002.origin_boundary_disclosures", disclosures)
    add("M003.submitted_comparison_member_count", len(pair))
    add("M003.qualified_process_set_member_count", len(pair))
    add("M003.qualified_origin_set_member_count", len(pair))
    unresolved = [r["frontier_ref"] for r in rows if "frontier_ref" in r]
    add("M004.documentary_origin_resolution_fraction", _fraction(n - len(unresolved), n))
    hhi = "M005.single_origin_contribution_hhi"
    if unresolved:
        assert assertions["H7-COV-ACQ"]["details"]["state"] == "partial"
        add(hhi, None, "unavailable", "unknown_endpoint", "upstream_coverage_incomplete")
    elif any(len(r["qualified_origin_refs"]) > 1 for r in rows):
        add(hhi, None, "unavailable", "multi_origin_unallocated")
    else:
        add(hhi, _fraction(sum(len(bucket) ** 2 for bucket in members.values()), n ** 2))
    inherited = sum(r["immediate_disposition"] == "inherited_only_at_evidence_layer" for r in rows)
    point = "M006.inherited_only_seed_fraction"
    interval = "M006.inherited_only_completion_interval"
    if unresolved:
        add(point, None, "unavailable")  # V02 leaves exact reasons to the owning contract.
        add(interval, {"interval_kind": "finite_record_completion",
                       "lower": _fraction(inherited, n), "upper": _fraction(inherited + len(unresolved), n)})
    else:
        add(point, _fraction(inherited, n))
        add(interval, None, "not_applicable", "completion_interval_not_needed")
    add("M007.unresolved_frontier_reference_count", len(set(unresolved)))
    if case != "H7-V02":
        add("M007.unqualified_terminal_record_count", 0)
    add("M007.seed_items_with_unresolved_ancestry_count", len(unresolved))

    events = defaultdict(list)
    for ref, record in records.items():
        if record["kind"] == "correction_event":
            events[record["data"]["event_kind"]].append((ref, record["data"]))
    (submitted, submission), = events["submission"]
    assert groups["correction_targets"] == submission["target_refs"]
    changes = [d for _, d in events["change"] if d["case_ref"] == submitted]
    targets = {d["details"]["before_ref"] for d in changes}
    assert targets < set(submission["target_refs"])
    assert all(d["details"]["after_ref"] in records for d in changes)
    add("M012.correction_case_record_count", len(events["submission"]))
    add("M012.handling_event_record_count", len(events["handling"]))
    add("M012.linked_change_event_record_count", len(changes))
    add("M012.documentary_linked_change_target_count", len(targets))
    add("M012.cases_with_documentary_linked_change_count", len({d["case_ref"] for d in changes}))

    fields = oracle["selected_field_expectations"]
    assert len(fields) == CASES[case] and fields.keys() == expected.keys()
    for field, result in expected.items():
        _same({key: fields[field][key] for key in result}, result)


@pytest.mark.parametrize("case", CASES)
def test_original_logical_expectations(case):
    _check(case, *_originals(case))


@pytest.mark.parametrize("case,path,replacement", [
    ("H7-01", ("scope", "origin_dimension"), "analytical_method"),
    ("H7-01", ("origin_rows", 0, "finite_witness", 1), "H7-L03"),
    ("H7-V01", ("populations", "pipeline_cohort", 5), "H7-EE"),
    ("H7-V02", ("selected_field_expectations", "SIT-M005.single_origin_contribution_hhi", "required_reason_codes", 0), "multi_origin_unallocated"),
    ("H7-V02", ("selected_field_expectations", "SIT-M006.inherited_only_completion_interval", "value", "upper", "numerator"), 7),
    ("H7-V03", ("origin_incidences", 1, "member_refs", 1), "H7-EA"),
    ("H7-V03", ("origin_incidences", 0, "fraction", "denominator"), 8),
    ("H7-01", ("selected_field_expectations", "SIT-M012.handling_event_record_count", "value"), True),
])
def test_logical_control_rejects_one_change(case, path, replacement):
    source, oracle = _originals(case)
    _check(case, source, oracle)
    target = oracle
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = replacement
    with pytest.raises(AssertionError):
        _check(case, source, oracle)


_PREFIX = dict(scopes="SCP", populations="POP", basis_index="BAS", capabilities="CAP",
               checks="CHK", results="RES", findings="FND", reasons="RSN")


def _references(doc, source):
    """Walk all retained roots, including selected native records and compound members."""
    native = {name: {item["id"]: item for item in source[name]} for name in
              ("inquiries", "records", "assertions", "evidence_references")}
    ids = set().union(*native.values())
    targets = {}
    for group, tag in _PREFIX.items():
        keys = [row["id"] for row in doc[group]]
        assert keys == [f"SIT-{tag}-{i:06}" for i in range(1, len(keys) + 1)]
        targets.update(dict.fromkeys(keys, tag))

    def visit(value, name=""):
        if type(value) is list:
            for child in value:
                visit(child, name)
        elif type(value) is dict:
            if "identifier" in value:
                assert set(value) == {"collection", "identifier", "selector"}
                assert value["identifier"] in native[value["collection"]]
                assert value["selector"] is None or (
                    type(value["selector"]) is str and value["selector"])
                return
            for key, child in value.items():
                visit(child, key)
        elif type(value) is str:
            if value.startswith("SIT-") and value[4:7] in _PREFIX.values():
                tag = targets[value]
                if name != "id":
                    assert tag == ("RES" if name.endswith("result_refs") or name == "source"
                                   else links[name])
            elif name.endswith(("_ref", "_refs", "_ref_ids")) and not value.startswith("SIT-"):
                assert value in ids
        else:
            assert value is None or type(value) in (int, bool)

    links = dict(scope_ref="SCP", scope_refs="SCP", population_ref="POP", population_refs="POP",
                 witness_refs="FND", basis_refs="BAS", check_refs="CHK", reason_refs="RSN")
    visit(doc)


def _ordered(doc, compact):
    def ref(item):
        if "case_ref" in item:
            return ("pair", ref(item["case_ref"]), ref(item["before_ref"]))
        return item["collection"], item["identifier"], item["selector"] or ""

    def refs(items):
        return tuple(sorted(map(ref, items)))

    def ordered(name, key, *, tied=False):
        # For these fixtures IDs already rank the target anchors. Break ties on
        # the remaining canonical body; don't allow the row's own ID to order it.
        keys = [key(x) for x in doc[name]]
        if tied:
            keys = [(k, compact({f: v for f, v in row.items() if f != "id"}))
                    for k, row in zip(keys, doc[name])]
        assert keys == sorted(keys), name
        # Operation anchors may distinguish visually identical scopes.
        if name != "scopes":
            assert len(keys) == len(set(keys)), name

    ordered("scopes", lambda x: (ref(x["inquiry_ref"]), refs(x["claim_refs"]), refs(x["target_refs"]),
                                 x["dependency_dimension"] or "", x["graph_view"] or "", x["temporal_basis"]))
    ordered("populations", lambda x: (x["scope_ref"], x["unit"], x["selection_rule"],
                                      refs(x["member_refs"])), tied=True)
    ordered("basis_index", lambda x: ref(x["source"]))
    ordered("results", lambda x: (x["diagnostic_id"], x["field_key"], x["scope_ref"]))
    ordered("reasons", lambda x: (x["code"], x["scope_ref"], refs(x["input_refs"]),
                                  x["detail"], x["classification"]), tied=True)
    ordered("findings", lambda x: (x["condition_code"], x["observation_kind"], x["scope_ref"],
                                   refs(x["witness"]["input_refs"])), tied=True)
    claims = [(c, x["id"]) for x in doc["results"] for c in x["check_refs"]]
    owners = dict(claims)
    assert len(owners) == len(claims) == len(doc["checks"])
    ordered("checks", lambda x: (x["check_id"], owners[x["id"]]))


def _closure(doc, source):
    import test_public_report_obligations as obligations
    import test_report_assembly as assembly

    _references(doc, source)
    obligations._check_links(doc, source)
    assembly._assert_partitions(doc)
    families = [f"SIT-M{i:03}" for i in range(1, 16)]
    assert doc["run"]["completed_diagnostic_ids"] == doc["run"]["requested_diagnostic_ids"] == families
    assert [c["diagnostic_id"] for c in doc["capabilities"]] == families
    rows = {r["id"]: r for r in doc["results"]}
    reasons = defaultdict(list)
    for r in rows.values():
        assert r["diagnostic_id"] in families
        for reason in r["reason_refs"]:
            reasons[reason].append(r["id"])
    for reason in doc["reasons"]:
        assert reason["affected_result_refs"] == reasons[reason["id"]]
    for c in doc["capabilities"]:
        selected = [r for r in rows.values() if r["diagnostic_id"] == c["diagnostic_id"]]
        assert c["result_refs"] == [r["id"] for r in selected]
        assert c["scope_refs"] == sorted({r["scope_ref"] for r in selected})
        for k in ("check_refs", "reason_refs"):
            assert c[k] == sorted({ref for r in selected for ref in r[k]})
    assert [domain["level_index"] for domain in doc["observability_domains"]] == list(range(5))
    for domain in doc["observability_domains"]:
        for state in ("available", "unavailable", "not_evaluated"):
            refs = domain[state + "_result_refs"]
            assert refs == sorted(set(refs))
            assert all(rows[ref]["result_state"] == state for ref in refs)


def _selected(doc, source, oracle):
    scopes = {r["id"]: r for r in doc["scopes"]}
    reasons = {r["id"]: r["code"] for r in doc["reasons"]}
    selected = {}
    for key, expected in oracle["selected_field_expectations"].items():
        family, field = key.split(".")
        row, = (r for r in doc["results"] if r["diagnostic_id"] == family and r["field_key"] == field
                and scopes[r["scope_ref"]]["dependency_dimension"] in ("acquisition", None))
        assert all(row[k] == expected[k] for k in ("execution_state", "result_state"))
        assert set(expected["required_reason_codes"]) <= {reasons[ref] for ref in row["reason_refs"]}
        value = row["value"]
        if field == "origin_boundary_disclosures":
            native = {x["id"]: x for x in source["assertions"]}
            for x in value["records"]:
                _same(x["fields"]["native_record"], native[x["source"]["identifier"]])
            value = [x["source"]["identifier"] for x in value["records"]]
        if field == "inherited_only_completion_interval" and value:
            value = {k: value[k] for k in ("interval_kind", "lower", "upper")}
        _same(value, expected["value"])
        selected[key] = row

    hhi = selected["SIT-M005.single_origin_contribution_hhi"]
    ref, = hhi["population_refs"]
    population, = (p for p in doc["populations"] if p["id"] == ref)
    seeds = oracle["populations"]["source_contributions"]
    assert [m["identifier"] for m in population["member_refs"]] == seeds
    counts, = (r for r in doc["results"] if r["field_key"] == "origin_incidence_counts"
               and r["scope_ref"] == hhi["scope_ref"])
    value = counts["value"]
    assert counts["population_refs"] == [ref] and value["population_ref"] == ref
    _same(value["total"], len(seeds))
    _same([(b["origin_ref"]["identifier"], b["count"], [m["identifier"] for m in b["member_refs"]])
           for b in value["origin_counts"]],
          [(b["origin_ref"], b["count"], b["member_refs"]) for b in oracle["origin_incidences"]])
    return {key: row["id"] for key, row in selected.items()}


def _formats(raw, markdown, source):
    import test_public_report_obligations as obligations
    import test_report_parity as parity

    public = obligations._module("tests/integration/test_public_audit.py")
    doc = parity._decode(raw)
    assert len(doc) == len(parity.ROOT_ORDER) == 16 and set(doc) == set(parity.ROOT_ORDER)
    assert raw == public._compact(doc)
    parity._strict_equal(parity._parse_markdown(markdown, doc), doc)
    _closure(doc, source)
    _ordered(doc, public._compact)
    return doc


def _w07_pair(case, raw, markdown):
    """Offline check on both public encodings against independently pinned inputs."""
    source, oracle = _originals(case)
    _check(case, source, oracle)
    doc = _formats(raw, markdown, source)
    identity = doc["input_identity"]
    assert identity["source_mode"] == "in_process" and identity["raw_file_digest"] is None
    assert identity["qualifications"] == [
        "In-process input has no raw file digest; no canonical object fingerprint is invented."]
    for k in ("bundle_id", "snapshot_id"):
        assert identity[k] == source[k]
    selected = _selected(doc, source, oracle)
    assert len(selected) == CASES[case]
    if case == "H7-01":
        assert b"Decimal display: 26/36 = 0.722222\n" in markdown
    return {"roots": len(doc), "counts": {k: len(doc[k]) for k in _PREFIX}, "selected": selected}


def test_delivery_pair_against_independent_reference():
    import test_report_assembly as assembly
    import test_report_parity as parity
    from source_integrity_toolkit import audit_bundle

    source = assembly._reference_dossier()
    report = audit_bundle(source, options={"large_audit": True})
    raw, markdown = report.to_json_bytes(), report.to_markdown_bytes()
    assert raw == parity._reference_json() and markdown == parity._reference_markdown()
    doc = _formats(raw, markdown, source)

    # Break a valid reverse edge, transpose a pair with legitimate IDs, and
    # damage only a Markdown fence without changing either output's size.
    doc["reasons"][0]["affected_result_refs"].clear()
    with pytest.raises(AssertionError):
        _closure(doc, source)
    doc = parity._decode(raw)
    a, b = doc["results"][:2]
    a["field_key"], b["field_key"] = b["field_key"], a["field_key"]
    with pytest.raises(AssertionError):
        _ordered(doc, lambda x: json.dumps(x, sort_keys=True))
    with pytest.raises(AssertionError):
        _formats(raw, markdown.replace(b"```json", b"``~json", 1), source)


def _one(rows):
    row, = rows
    return row


def _ids(refs):
    return [x["identifier"] for x in refs]


def _stage(stage, part, pop, point, interval, reasons):
    def status(row, key):
        expected = stage[key]
        for name in ("execution_state", "result_state"):
            assert row[name] == expected[name]
        assert set(expected["required_reason_codes"]) <= {reasons[r]["code"] for r in row["reason_refs"]}
        if key == "stage_occurrence_fraction" or expected["value"] is None:
            _same(row["value"], expected["value"])
        else:
            for name, value in expected["value"].items():
                _same(row["value"][name], value)

    cohort = stage["cohort_refs"]
    assert _ids(pop["member_refs"]) == cohort
    assert pop["membership_state"] == "enumerated_for_scope" and pop["unit"] == "pipeline_member"
    assert part["result_state"] == "available"
    assert part["population_refs"] == [pop["id"]] == point["population_refs"] == interval["population_refs"]
    value = part["value"]
    assert value["population_ref"] == pop["id"] and value["total"] == len(cohort) == 6
    groups = [stage[key + "_refs"] for key in ("positive", "negative", "unknown")]
    _same([(x["label"], x["count"], _ids(x["member_refs"])) for x in value["categories"]],
          [(k, len(m), m) for k, m in zip("YFU", groups, strict=True)])
    assert Counter(x for group in groups for x in group) == Counter(cohort)
    status(point, "stage_occurrence_fraction")
    status(interval, "stage_occurrence_completion_interval")
    yes, _, unknown = map(len, groups)
    if unknown:
        assert point["value"] is None and interval["value"]["partition"] == value
        _same(interval["value"]["lower"], _fraction(yes, len(cohort)))
        _same(interval["value"]["upper"], _fraction(yes + unknown, len(cohort)))
    else:
        _same(point["value"], _fraction(yes, len(cohort)))
        assert interval["value"] is None


def _observations(doc, src, oracle):
    case = oracle['case_id']
    scopes = {x['id']: x for x in doc['scopes']}
    populations = {x['id']: x for x in doc['populations']}
    reasons = {x['id']: x for x in doc['reasons']}
    checks = {x['id']: x for x in doc['checks']}

    def rows(field):
        return [r for r in doc['results'] if r['field_key'] == field]

    def byid(field, key):
        return _one([r for r in rows(field) if r['scope_ref'] == key])

    def bytarget(field, target):
        return _one([r for r in rows(field) if _ids(scopes[r['scope_ref']]['target_refs']) == [target]])

    def codes(r):
        return {reasons[k]['code'] for k in r['reason_refs']}

    def fields(r, key):
        assert r['result_state'] == 'available'
        return _one([rec['fields'] for rec in r['value']['records'] if rec['source']['identifier'] == key])

    def snapshot(t):
        assert t['temporal_basis'] == 'snapshot_structural'
        assert t['requested_time'] == src['inquiries'][0]['as_of']
    for r in doc['results']:
        if r['diagnostic_id'] in ('SIT-M002', 'SIT-M004', 'SIT-M005', 'SIT-M006', 'SIT-M007', 'SIT-M008', 'SIT-M009', 'SIT-M010'):
            snapshot(scopes[r['scope_ref']])
        if r['diagnostic_id'] in ('SIT-M003', 'SIT-M011', 'SIT-M012', 'SIT-M013', 'SIT-M015'):
            assert scopes[r['scope_ref']]['temporal_basis'] == 'time_specific'
    ev = oracle['evaluator_pair']
    pairs = []
    for item in rows('evaluator_overlap_disclosures'):
        scope = scopes[item['scope_ref']]
        if scope['dependency_dimension'] == 'model_ancestry' and scope['graph_view'] == ev['view'] and (_ids(scope['target_refs']) == [ev['evaluation_ref']]):
            pair = fields(item, ev['evaluation_ref'])
            if pair['roles'] == [ev['left_role'], ev['right_role']]:
                pairs.append((item, pair))
    item, pair = _one(pairs)
    assert pair['roles_complete'] and _ids(pair['common_ancestor_refs']) == ev['shared_ancestor_refs']
    assert pair['matching_family_labels'] == ev['matching_family_labels'] and _ids(pair['shared_object_refs']) == []
    ancestor = byid('shared_recorded_ancestor_count', item['scope_ref'])
    labels = byid('matching_family_label_count', item['scope_ref'])
    for t in (ancestor, labels):
        assert t['result_state'] == 'available' and t['value'] == ev[t['field_key']]
    assert _ids(populations[_one(ancestor['population_refs'])]['member_refs']) == ev['shared_ancestor_refs']
    assert fields(item, 'H7-COV-MODEL')['native_record']['data']['details']['state'] == 'partial'
    for ext in oracle['externality']:
        k = ext['assessment_ref']
        row = bytarget('externality_assessment_disclosures', k)
        field = fields(row, k)
        assert field['native_record']['data']['details']['conclusion'] == ext['conclusion'] and field['qualified_externality'] == 'available'
        assert _one([checks[i]['state'] for i in row['check_refs'] if checks[i]['check_id'] == 'PC10']) == 'met'
    for n, stage in enumerate(oracle['pipeline']):
        # W05 C2: only these four lists had a spurious seventh positive.
        # The source and logical files themselves remain manifest-pinned.
        if case in ('H7-V02', 'H7-V03') and n in (0, 1):
            extra = {'H7-V02': 'H7-EU', 'H7-V03': 'H7-EG'}[case]
            assert stage['positive_refs'] == stage['cohort_refs'] + [extra]
            stage = dict(stage, positive_refs=stage['cohort_refs'])
        target = stage['coverage_ref']
        part = bytarget('stage_member_partition', target)
        pop = populations[_one(part['population_refs'])]
        point = byid('stage_occurrence_fraction', part['scope_ref'])
        interval = byid('stage_occurrence_completion_interval', part['scope_ref'])
        _stage(stage, part, pop, point, interval, reasons)
    for e in oracle['eligible_transition_expectations']:
        stage = _one([t for t in oracle['pipeline'] if e['to_stage_key'] == t['stage_key']])
        for key in ('fraction', 'completion_interval'):
            r = bytarget('cohort_transition_' + key, stage['coverage_ref'])
            assert all((r[k] == e[key][k] for k in ('execution_state', 'result_state', 'value')))
            assert set(e[key]['required_reason_codes']) <= codes(r)
        records = bytarget('cohort_transition_disclosures', stage['coverage_ref'])['value']['records']
        assert {x['source']['identifier'] for x in records} == {'H7-COV-ADM', stage['coverage_ref']}
    excl = [r for r in doc['findings'] if r['condition_code'] == 'recorded_stage_exclusion']
    assert len(excl) == 3, len(excl)


def _tail(doc, src, oracle):
    case = oracle['case_id']
    refs = {r['id']: r for t in ['records', 'assertions'] for r in src[t]}
    scopes = {s['id']: s for s in doc['scopes']}
    results = {r['id']: r for r in doc['results']}
    pops = {r['id']: r for r in doc['populations']}

    def rows(name):
        return [r for r in results.values() if r['field_key'] == name]

    def records(name):
        return [t for r in rows(name) if r['value'] for t in r['value']['records']]

    def natives(name):
        seen = Counter()
        for x in records(name):
            key = x['source']['identifier']
            original = refs[key]
            native = x['fields']['native_record']
            assert native['id'] == key and native['data'] == original['data'], (case, name, key)
            seen[key] += 1
        return seen
    assert Counter((r['diagnostic_id'] for r in results.values() if r['diagnostic_id'] in ('SIT-M008', 'SIT-M009', 'SIT-M010', 'SIT-M014'))) == {'SIT-M008': 220, 'SIT-M009': 4, 'SIT-M010': 56, 'SIT-M014': (164 if case in ('H7-01', 'H7-V01') else 173) * 3}
    assert all((r['execution_state'] == 'completed' for r in results.values()))
    ev = oracle['evaluator_pair']
    an = rows('shared_recorded_ancestor_count')
    assert len(an) == len(rows('matching_family_label_count')) == 55
    assert any(([t['identifier'] for t in pops[r['population_refs'][0]]['member_refs']] == ev['shared_ancestor_refs'] and scopes[r['scope_ref']]['dependency_dimension'] == 'model_ancestry' for r in an))
    assert natives('pipeline_stage_disclosures') == Counter({key: 2 for cohort in oracle['pipeline'] for key in cohort['record_refs']})
    assert set(natives('externality_assessment_disclosures')) == {x['assessment_ref'] for x in oracle['externality']}
    ext = natives('externality_stage_links')
    assert sum(ext.values()) == 8 and set(ext) == {r['id'] for r in src['records'] if r['kind'] == 'pipeline_record' and r['data']['subject_ref'] in {x['subject_ref'] for x in oracle['externality']}}
    assert set(natives('anomaly_context_disclosures')) == {oracle['context']['anomaly_ref']}
    assert set(natives('contestation_disclosures')) == set(oracle['context']['stance_assertion_refs'])
    links = records('tail_stage_result_links')
    assert len(links) == len(set((x['source'] for x in links))) == 26
    assert {x['source'] for x in links} == {r['id'] for r in results.values() if r['diagnostic_id'] == 'SIT-M010' and r['result_state'] == 'available'}
    assert Counter((results[x['source']]['field_key'] for x in links)) == dict(pipeline_stage_disclosures=8, cohort_transition_disclosures=8, stage_member_partition=4, stage_occurrence_fraction=3, cohort_transition_fraction=2, stage_occurrence_completion_interval=1)
    for link in links:
        r = results[link['source']]
        assert r['diagnostic_id'] == 'SIT-M010'
        assert link['fields'] == {'source_result_state': r['result_state'], 'source_value_kind': r['value_kind']}


def _corrections(doc, src, oracle):
    native = {r['id']: r for t in ('records', 'assertions', 'evidence_references') for r in src[t]}
    c = oracle['correction']
    ch, grant = (c['channel_ref'], c['authority_ref'])
    request, = c['case_refs']
    changes = {native[r]['data']['details']['before_ref']: r for r in c['linked_change_refs']}
    sc, findings, bases, reasons, checks = ({r['id']: r for r in doc[t]} for t in ('scopes', 'findings', 'basis_index', 'reasons', 'checks'))

    def rows(name):
        return [r for r in doc['results'] if r['field_key'] == name]

    def disclosures(row):
        assert row['result_state'] == 'available'
        items = {r['source']['identifier']: r['fields'] for r in row['value']['records']}
        assert len(items) == len(row['value']['records'])
        return items

    def control(row):
        return {checks[k]['check_id']: checks[k]['state'] for k in row['check_refs']}

    def codes(row):
        return {reasons[k]['code'] for k in row['reason_refs']}

    def scope(row):
        return sc[row['scope_ref']]
    paths = {}
    targets = set(c['authorized_target_refs'])
    assert set(c['declared_target_refs']) == targets == set(native[request]['data']['target_refs'])
    assert targets <= set(src['inquiries'][0]['boundary']['system_refs'])
    for item in rows('correction_route_disclosures'):
        s = scope(item)
        fields = disclosures(item)
        target = fields[ch]['target_ref']['identifier']
        assert target not in paths and set(_ids(s['target_refs'])) == {ch, target}
        event = changes.get(target, request)
        assert s['requested_time'] == native[event]['data']['occurred_at']
        assert s['temporal_basis'] == 'time_specific' and s['graph_view'] == 'correction_routing'
        for ref in (ch, grant, target):
            assert fields[ref]['native_record']['id'] == ref
        declared = fields[ch]['native_record']['data']
        auth = fields[grant]['native_record']
        assert declared == {**{k: v for k, v in native[ch]['data'].items() if k != 'contact_locator'}, 'target_refs': sorted(targets)}
        assert auth['scope'] == native[grant]['scope'] and auth['lifecycle_state'] == 'active'
        assert auth['data']['details'] == dict(native[grant]['data']['details'], target_refs=sorted(targets))
        assert fields[ch]['action_type'] == c['action_type']
        assert fields[ch]['authorized_route_recorded'] and fields[ch]['declared_route_recorded']
        assert fields[grant]['grant_matches_tuple'] and fields[grant]['grant_qualification_state'] == 'met'
        links = []
        for name in ('declared_correction_route_witnesses', 'applicable_authorized_route_witnesses'):
            row = _one([r for r in rows(name) if r['scope_ref'] == s['id']])
            assert row['execution_state'] == 'completed' and row['result_state'] == 'available'
            refs = {(bases[k]['source']['identifier'], bases[k]['source']['selector']) for k in row['basis_refs']}
            assert {(event, 'data.occurred_at'), (grant, None), (ch, None), ('H7-SUP-GRANT', None)} <= refs
            flags = control(row)
            assert all((flags[flag] == 'met' for flag in ('PC04', 'PC05', 'PC09', 'PC10', 'PC19', 'PC20', 'PC24')))
            link = _one(row['value']['witness_refs'])
            witness = findings[link]
            assert witness['scope_ref'] == s['id'] and witness['diagnostic_refs'] == ['SIT-M011']
            paths_found = [component for component in witness['witness']['components'] if component['kind'] == 'path']
            route = _one(paths_found)
            edge = _one(route['edges'])
            assert edge['eligible'] and edge['source']['ref']['identifier'] == ch and (edge['target']['ref']['identifier'] == target)
            assert edge['source_ref']['selector'] == 'data.target_refs'
            links.append(link)
        paths[target] = [event, s['requested_time']['value'], s['id'], links]
    assert len(paths) == 4 and set(paths) == targets
    cases = disclosures(_one(rows('correction_case_disclosures')))
    hand = _one(c['handling_refs'])
    assert {request, hand, *c['linked_change_refs']} <= set(cases)
    for ref in [request, hand, *c['linked_change_refs']]:
        record = cases[ref]['native_record']
        data = native[ref]['data']
        assert record['id'] == ref and record['data'] == dict(data, target_refs=sorted(data['target_refs']))
    assert cases[hand]['native_record']['data']['details']['outcome'] == c['native_handling_outcome']
    effects = disclosures(_one(rows('correction_target_change_disclosures')))
    assert set(effects) == targets and (not disclosures(_one(rows('reported_capacity_disclosures'))))
    for target in effects:
        entry = _one(effects[target]['case_rows'])
        assert entry['declared'] and entry['case_ref']['identifier'] == request
        expected = [changes[target]] if target in changes else []
        assert _ids(entry['change_event_refs']) == _ids(entry['qualified_change_event_refs']) == expected
        if expected:
            assert cases[expected[0]]['documentary_state'] == 'met'
            assert entry['documentary_state'] == 'met' and entry['requested_effect_state'] == 'available'
        else:
            assert target == c['undocumented_target_effect']['target_ref']
            assert entry['requested_effect_state'] == 'unavailable' and 'change_evidence_missing' in entry['reason_codes']
    review = oracle['human_review']
    key = review['evaluation_ref']
    checked = {}
    for name in ('corrective_independence_disclosures', 'human_contribution_disclosures'):
        relevant = [r for r in rows(name) if _ids(scope(r)['target_refs']) == [key]]
        assert Counter((scope(r)['dependency_dimension'] for r in relevant)) == Counter(src['inquiries'][0]['dependency_dimensions'])
        for r in relevant:
            assert r['result_state'] == 'available'
            base_label = 'Original supplied record fields and attribution are retained. Recorded contribution is a source description, not semantic authentication, independent human judgment or institutional execution.'
            scan_label = 'Examined assessment only; this scan does not establish applicability or qualification for the selected review scope.'
            source_label = 'Actual owner selection/source reference slot; this record does not establish an applicable review or independent process.'
            roles = [b['object_ref'] for b in native[key]['data']['role_bindings']]
            primary = sorted([key, *roles, review['support_ref']])
            expected = [(base_label, 'evidence_references' if ref == review['support_ref'] else 'records', ref, None) for ref in primary]
            if name == 'corrective_independence_disclosures':
                expected.append((scan_label, 'assertions', 'H7-IND12', None))
                expected.append((source_label, 'inquiries', src['inquiries'][0]['id'], 'target_object_refs'))
                expected.extend(((source_label, 'records', ref, None) for ref in [key, *roles]))
            items = r['value']['records']
            assert len(set(expected)) == len(expected) == len(items)
            rec = {}
            for item, (label, collection, ref, selector) in zip(items, expected, strict=True):
                assert item['source'] == dict(collection=collection, identifier=ref, selector=selector)
                assert item['qualifications'] == [label]
                fields = item['fields']
                assert fields['native_record']['id'] == ref
                if label == base_label:
                    assert ref not in rec
                    rec[ref] = fields
                else:
                    assert set(fields) == {'native_record'}
                    if ref in rec:
                        assert fields['native_record'] == rec[ref]['native_record']
            assert sorted(rec) == primary
            assert rec[key]['documentary_state'] == rec[key]['identity_state'] == 'met'
            assert rec[key]['contribution_status'] == 'recorded_human_contribution'
            assert {key, review['reviewer_ref'], review['support_ref']} <= set(rec)
            if name == 'corrective_independence_disclosures':
                assert set(review['corrective_independence']['required_reason_codes']) <= codes(r)
            else:
                assert rec[key]['contribution_status'] == 'recorded_human_contribution'
                assert rec[key]['documentary_state'] == rec[key]['identity_state'] == 'met'
        checked[name] = len(relevant)
    counts = {}
    for name, label, key in [('declared_basis_inventory', 'documented_record', 'relation_refs'), ('reference_availability_inventory', 'supplied', 'reference_refs')]:
        row = _one(rows(name))
        category = _one([c for c in row['value']['categories'] if c['label'] == label])
        assert category['count'] == len(category['member_refs'])
        assert set(oracle['basis_inventory_scope'][key]) <= set(_ids(category['member_refs']))
        assert control(row)['PC03'] == 'met' and control(row)['PC24'] == 'met'
        counts[label] = [len(oracle['basis_inventory_scope'][key]), category['count']]
    assert doc['run']['completed_diagnostic_ids'] == ['SIT-M%03d' % n for n in range(1, 16)]
    return dict(paths=paths, changes=changes, missing=c['undocumented_target_effect']['target_ref'], human=checked, inventory=counts)


def _required_facts(doc, oracle, selected):
    envelope = oracle["future_completed_envelope"]
    assert doc["report_kind"] == envelope["report_kind"]
    assert doc["run"]["processing_state"] == envelope["processing_state"]
    assert doc["input_validation"]["state"] == envelope["input_validation_state"]
    assert doc["run"]["completed_diagnostic_ids"] == envelope["capability_family_ids"]
    findings = defaultdict(list)
    for row in doc["findings"]:
        findings[row["condition_code"]].append(row)
    for condition in oracle["required_narrow_finding_conditions"]:
        kind = ("positive_witness" if condition.endswith("_witness") else
                "qualification_gap" if condition == "downstream_change_undocumented"
                else "attributed_observation")
        assert findings[condition]
        assert all(row["observation_kind"] == kind and row["interpretation_limit"].strip()
                   for row in findings[condition])
    correction = oracle["correction"]
    missing = _one(findings["downstream_change_undocumented"])
    assert set(_ids(missing["witness"]["input_refs"])) == {
        *correction["case_refs"], correction["undocumented_target_effect"]["target_ref"]}
    assert len(findings["linked_change_disclosure"]) == len(correction["linked_change_refs"])
    assert len(findings["case_handling_disclosure"]) == len(correction["handling_refs"])

    rows = {row["id"]: row for row in doc["results"]}
    hhi = rows[selected["SIT-M005.single_origin_contribution_hhi"]]
    counts = _one([r for r in rows.values() if r["field_key"] == "origin_incidence_counts"
                   and r["scope_ref"] == hhi["scope_ref"]])["value"]
    _same([(m["member_ref"]["identifier"], _ids(m["origin_refs"])) for m in counts["memberships"]],
          [(r["seed_ref"], r["qualified_origin_refs"]) for r in oracle["origin_rows"]])
    paths = set()
    for finding in doc["findings"]:
        for part in finding["witness"]["components"]:
            if "kind" not in part:
                assert part["member_count"] == len(part["members"]) + len(part.get("source_refs", []))
                continue
            if part["kind"] != "path" or not part["edges"]:
                continue
            chain = [part["nodes"][0]["ref"]["identifier"]]
            for edge in part["edges"]:
                assert edge["source"]["ref"]["identifier"] == chain[-1]
                chain.extend((edge["source_ref"]["identifier"], edge["target"]["ref"]["identifier"]))
            paths.add(tuple(chain))
    for row in oracle["origin_rows"]:
        if "finite_witness" in row:
            assert tuple(row["finite_witness"]) in paths
    for pair in oracle["evaluator_pair"]["paired_witnesses"]:
        assert all(tuple(path) in paths for path in pair)

    comparison = oracle["comparison"]
    scopes = {s["id"]: s for s in doc["scopes"]}
    for name in ("qualified_process_set_member_count", "qualified_origin_set_member_count"):
        by_dimension = {scopes[r["scope_ref"]]["dependency_dimension"]: r
                        for r in rows.values() if r["field_key"] == name}
        assert set(by_dimension) == {comparison["dimension"], *comparison["unexamined_dimensions"]}
        for dimension in comparison["unexamined_dimensions"]:
            assert by_dimension[dimension]["result_state"] == "unavailable"
        _same(by_dimension[comparison["dimension"]]["value"], len(comparison["subject_refs"]))

    # Positive limits are part of the public meaning. A witness or an
    # attributed observation may never silently become an absolute conclusion.
    assert len({r["field_key"] for r in rows.values()}) == 57
    assert doc["release_limits"] == [
        "Offline analysis of caller-supplied records only.",
        "Source identity, authenticity and external events are not independently authenticated.",
        "No live monitoring or active content-level poisoning, injection or authorship detection was performed.",
        "No universal truth, integrity, independence or safety score is produced.",
        "No automatic intervention, source contact or changes to the audited system are performed.",
        "Scope-specific evidence gaps and qualifications remain as recorded; missing records do not establish outside-world absence."]
    public_claims = [r["field_key"] for r in rows.values()]
    public_claims.extend(r["statement"] for r in doc["findings"])
    for forbidden in oracle["prohibited_conclusions"]:
        assert all(forbidden.casefold() not in text.casefold() for text in public_claims)


def _w08_review(doc, source, oracle, markdown):
    import test_report_contract as schema

    selected = _selected(doc, source, oracle)
    case = oracle["case_id"]
    assert len(selected) == CASES[case]
    if case == "H7-01":
        assert b"Decimal display: 26/36 = 0.722222\n" in markdown
    _required_facts(doc, oracle, selected)
    _observations(doc, source, oracle)
    _tail(doc, source, oracle)
    events = _corrections(doc, source, oracle)
    rule = schema.report_schema()
    assert schema.schema_accepts(doc, rule, rule)
    return {"roots": len(doc), "counts": {k: len(doc[k]) for k in _PREFIX},
            "selected": selected, "changes": events["changes"], "missing": events["missing"],
            "decimals": markdown.count(b"\nDecimal display: ")}
