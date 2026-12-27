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
