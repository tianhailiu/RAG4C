from rag4c.pipeline.stages.graph_reading import RawRecord, build_graph_reading, locate_evidence
from rag4c.pipeline.stages.merging import assign_sections, context, context_length, merge_documents, sections, unit_sections

DOCS = [("des.txt", "The cart comprises four identical wheels."),
        ("gls.txt", "Cart mass: the mass of the cart.\nWheel: a round part of the cart."),
        ("sys.txt", "SYS-01: The cart mass shall not exceed 50 kg.")]
TEXT = merge_documents(DOCS)


def _rec(type_, name, evidence, **attrs):
    return RawRecord(kind="entity", file="merged.txt", document="merged.txt", text_unit_id="tu", name=name,
                     type=type_, attributes={**attrs, "evidence": evidence},
                     evidence_span=locate_evidence(evidence, TEXT))


def _edge(source, target, type_, evidence, **attrs):
    return RawRecord(kind="relationship", file="merged.txt", document="merged.txt", text_unit_id="tu",
                     source=source, target=target, type=type_, attributes={**attrs, "evidence": evidence},
                     evidence_span=locate_evidence(evidence, TEXT))


def _assign(records):
    assign_sections(records, sections(TEXT), TEXT, ["des.txt"], ["gls.txt"])
    return records


def test_sections_follow_the_headers():
    assert [(f, TEXT[s:e].strip()) for s, e, f in sections(TEXT)] == DOCS
    assert sections("no headers here") == []


def test_chunk_that_starts_inside_a_section():
    start = TEXT.index("Wheel: a round")
    chunk = TEXT[start:]
    secs = unit_sections(chunk, TEXT)
    assert [f for _, _, f in secs] == ["gls.txt", "sys.txt"]
    s, e, _ = secs[0]
    assert chunk[s:e].startswith("Wheel: a round")


def test_records_go_back_to_their_files():
    wheel = _rec("SYSTEM", "WHEEL", "Wheel: a round part of the cart.")  # evidence from the glossary
    mass = _rec("OBSERVABLE", "CART_MASS", "Cart mass: the mass of the cart.")
    unused = _rec("OBSERVABLE", "ROUNDNESS", "a round part")
    req = _rec("REQUIREMENT", "SYS-01", "shall not exceed 50 kg", modality="shall", then="cart_mass <= 50[kg]")
    part = _edge("CART", "WHEEL", "CONTAINS", "four identical wheels", multiplicity="4", identical="yes")
    _assign([wheel, mass, unused, req, part])
    assert (wheel.file, mass.file, unused.file, req.file, part.file) == (
        "des.txt", "sys.txt", "gls.txt", "sys.txt", "des.txt")


def test_evidence_that_is_not_verbatim_goes_to_the_closest_section():
    part = _edge("CART", "WHEEL", "CONTAINS", "The cart comprises ... four wheels", multiplicity="4")
    _assign([part])
    assert part.evidence_span is None and part.file == "des.txt"


def test_names_resolve_across_the_sections_of_one_unit():
    recs = _assign([_rec("OBSERVABLE", "CART_MASS", "Cart mass: the mass of the cart.", kind="mass"),
                    _rec("REQUIREMENT", "SYS-01", "shall not exceed 50 kg", modality="shall", then="cart_mass <= 50[kg]")])
    g = build_graph_reading(recs)
    assert g.requirements[0]["file"] == "sys.txt"
    assert g.requirements[0]["then"]["bindings"]["cart_mass"] == {"kind": "occurrence", "target": "merged:cart_mass"}


def test_system_description_in_front_of_a_unit():
    doc = merge_documents(DOCS[1:])
    prefix = "system_description: " + context(*DOCS[0]) + ".\n"  # as GraphRAG writes metadata
    for start in (0, doc.index("Wheel: a round")):  # a unit may start inside a section
        unit = prefix + doc[start:]
        assert context_length(unit) == len(prefix)
        assert [f for _, _, f in unit_sections(unit, doc)] == ["des.txt", "gls.txt", "sys.txt"]
        assert {f: unit[s:e].strip() for s, e, f in unit_sections(unit, doc)}["sys.txt"] == DOCS[2][1]
        assert unit[unit_sections(unit, doc)[1][0]:].strip().startswith("Wheel" if start else "Cart mass")
    assert context_length(doc) == 0
