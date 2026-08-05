import json
import os
import re
from typing import List, Dict, Tuple, Optional
import logging

from . import smt_consistency as smtgen

logger = logging.getLogger(__name__)

# We reuse KNOWN_ENUMS, RESERVED_FUNS, DEFAULT_ENUM_VAR and helper functions from smt_consistency


def _group_by_document(reqs: List[smtgen.RequirementBNF]) -> Tuple[Dict[str, List[smtgen.RequirementBNF]], List[str]]:
    def _infer_doc_group(name: Optional[str]) -> str:
        if not name:
            return "UNKNOWN"
        m = re.match(r"([A-Za-z]+)", str(name))
        return m.group(1).upper() if m else "UNKNOWN"

    groups: Dict[str, List[smtgen.RequirementBNF]] = {}
    order: List[str] = []
    for r in reqs:
        grp = r.document or _infer_doc_group(r.name)
        if grp not in groups:
            groups[grp] = []
            order.append(grp)
        groups[grp].append(r)
    return groups, order


def _emit_common_header(results: List[smtgen.RequirementBNF],
                        ontology_path: str = "output/05_ontologies.json") -> Tuple[List[str], Dict[str, str]]:
    # Mirrors save_smt2 up to (but not including) the per-requirement assertions
    reqs = [r.requirement for r in results]
    sym_sorts, req_enums = smtgen._collect_symbols_and_enums(reqs)
    sym_sorts.setdefault(smtgen.DEFAULT_ENUM_VAR, 'Enum')

    # Preserve-casing declaration completion
    symbol_pat = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    tokens_in_reqs: set[str] = set()
    logic_ops = {"IMPLIES","IFF","AND","OR","NOT"}
    for req in reqs:
        for tok in req.split():
            if (tok in logic_ops or tok in smtgen.OPERATORS or tok in smtgen.COMPARATORS
                or smtgen._is_number(tok) or tok in smtgen.RESERVED_FUNS
                or tok in smtgen.KNOWN_ENUMS or tok in smtgen.BOOLEAN_LITS or tok.lower() in ("true", "false")):
                continue
            if symbol_pat.fullmatch(tok):
                tokens_in_reqs.add(tok)
    for t in tokens_in_reqs:
        if t not in sym_sorts:
            match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
            inferred_sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
            sym_sorts[t] = inferred_sort

    # Exclude boolean literals from enum declarations
    enum_literals = sorted((smtgen.KNOWN_ENUMS.union(req_enums)) - smtgen.BOOLEAN_LITS)

    lines: List[str] = []
    lines.append("; Auto-generated SMT-LIB2 (document-negation variant)")
    lines.append("(set-logic QF_NRA)")
    lines.append("(set-option :produce-models true)")
    lines.append("(set-option :produce-unsat-cores true)")
    # Always declare Enum sort up-front if it will be referenced anywhere
    lines.append("(declare-sort Enum 0)")
    if enum_literals:
        for lit in enum_literals:
            # Avoid declaring a const that collides with a variable/function name
            if lit in sym_sorts or lit == smtgen.DEFAULT_ENUM_VAR or lit in smtgen.BOOLEAN_LITS:
                continue
            lines.append(f"(declare-const {lit} Enum)")
    # Do not declare TRUE/FALSE as Enum or symbols; SMT-LIB uses lowercase true/false literals
    declared: set[str] = set()
    for sym, sort in sorted(sym_sorts.items()):
        # don't declare reserved funs, enum literals, boolean literals, or lowercase true/false
        if sym in smtgen.RESERVED_FUNS or sym in enum_literals or sym in smtgen.BOOLEAN_LITS or sym.lower() in ("true", "false"):
            continue
        if sort == 'Enum':
            lines.append(f"(declare-fun {sym} () Enum)")
        else:
            lines.append(f"(declare-fun {sym} () Real)")
        declared.add(sym)

    # Complete declarations for any leftover tokens (inherit sort if possible)
    for t in sorted(tokens_in_reqs):
        # Skip already-declared, reserved funs, enum literals, boolean literals, and lowercase true/false
        if t in declared or t in smtgen.RESERVED_FUNS or t in smtgen.KNOWN_ENUMS or t in smtgen.BOOLEAN_LITS or t.lower() in ("true", "false"):
            continue
        # Inherit sort from case-insensitive sibling if any
        match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
        sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
        # If the symbol itself is recognized as enum-typed in sym_sorts, keep Enum
        if sort == 'Enum':
            lines.append(f"(declare-fun {t} () Enum)")
        else:
            lines.append(f"(declare-fun {t} () Real)")
        declared.add(t)

    # Failsafe for operating_mode variants
    if any("OPERATING_MODE" in req for req in reqs) and "OPERATING_MODE" not in declared:
        lines.append("(declare-fun OPERATING_MODE () Enum)")
        declared.add("OPERATING_MODE")
    if any("operating_mode" in req for req in reqs) and "operating_mode" not in declared:
        lines.append("(declare-fun operating_mode () Enum)")
        declared.add("operating_mode")

    # Math functions
    lines.append("(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))")
    lines.append("(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))")
    lines.append("(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))")

    # Ontology equalities (with sort checking similar to smt_consistency.save_smt2)
    try:
        with open(ontology_path, "r", encoding="utf-8") as f:
            ont = json.load(f)
        if isinstance(ont, dict) and ont:
            lines.append("")
            lines.append("; Ontology equalities (from 05_ontologies.json)")
            for k, v in ont.items():
                if not k or not v:
                    continue
                # Sanitize symbols consistent with requirement processing
                k_sym = smtgen.sanitize_symbol(k)
                v_sym = smtgen.sanitize_symbol(v)
                if not k_sym or not v_sym or k_sym == v_sym:
                    continue
                def sort_of(sym: str) -> str:
                    if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                        return 'Enum'
                    return sym_sorts.get(sym, 'Real')
                k_sort = sort_of(k_sym)
                v_sort = sort_of(v_sym)
                # Declare if unseen with appropriate sorts
                if k_sym not in declared and k_sym not in smtgen.RESERVED_FUNS and k_sym not in smtgen.KNOWN_ENUMS:
                    if k_sort == 'Enum':
                        lines.append(f"(declare-fun {k_sym} () Enum)")
                    else:
                        lines.append(f"(declare-fun {k_sym} () Real)")
                    declared.add(k_sym)
                if v_sym not in declared and v_sym not in smtgen.RESERVED_FUNS and v_sym not in smtgen.KNOWN_ENUMS:
                    if v_sort == 'Enum':
                        lines.append(f"(declare-fun {v_sym} () Enum)")
                    else:
                        lines.append(f"(declare-fun {v_sym} () Real)")
                    declared.add(v_sym)
                # Only assert equality when sorts agree; otherwise, skip with a comment
                if k_sort == v_sort:
                    lines.append(f"(assert (= {k_sym} {v_sym}))")
                else:
                    lines.append(f"; Skipped ontology equality due to sort mismatch: {k_sym}:{k_sort} = {v_sym}:{v_sort}")
    except Exception as e:
        lines.append(f"; Warning: failed to load ontology equalities: {e}")

    lines.append("")
    return lines, sym_sorts


def _emit_named_assert(name: str, body: str) -> str:
    # Use :named for unsat-core extraction
    # Names must be symbols; sanitize
    n = re.sub(r"[^A-Za-z0-9_]+", "_", name)
    return f"(assert (! {body} :named {n}))"


def generate_per_doc_negation_smt(results: List[smtgen.RequirementBNF], target_doc: str,
                                  ontology_path: str = "output/05_ontologies.json") -> str:
    groups, order = _group_by_document(results)
    header_lines, sym_sorts = _emit_common_header(results, ontology_path=ontology_path)

    lines: List[str] = []
    lines.extend(header_lines)

    # Build conjunction for target_doc, and assertions for others
    # For unsat-cores, assert each requirement body as a named assertion. For the target doc we collect bodies and wrap with (not (and ...)). Name the negated block.

    # Helper to emit a body from requirement
    def body_of(req: smtgen.RequirementBNF) -> str:
        b = smtgen._emit_smt_for_requirement(req.requirement, sym_sorts)
        # Normalize accidental boolean-arithmetic coercions for document-wise generation
        # These can arise from clause segmentation around logical ops; map them to proper booleans
        b = b.replace("(> TRUE 0.0)", "true").replace("(> FALSE 0.0)", "false")
        # Also normalize enum-flag numeric comparisons like (> FLAG 0.0) or (>= FLAG 1.0)
        # into (= FLAG TRUE) when possible, or (distinct FLAG FALSE) as a fallback.
        def _rewrite_enum_flag_comparisons(text: str) -> str:
            # Patterns we handle:
            #  (> SYMBOL 0.0) / (> SYMBOL 0) / (>= SYMBOL 1.0) / (>= SYMBOL 1)
            #  (= SYMBOL 1.0|1) -> true when SYMBOL is Enum-like
            #  (= SYMBOL 0.0|0) / (<= SYMBOL 0.0|0) -> false when SYMBOL is Enum-like
            #  (= SYMBOL TRUE) / (= SYMBOL FALSE) -> true/false when SYMBOL is Enum-like
            def repl_gt(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "true"
                return m.group(0)
            def repl_ge(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "true"
                return m.group(0)
            def repl_eq1(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "true"
                return m.group(0)
            def repl_eq0(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "false"
                return m.group(0)
            def repl_eq_true(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "true"
                return m.group(0)
            def repl_eq_false(m):
                sym = m.group(1)
                if sym in smtgen.KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                    return "false"
                return m.group(0)
            text = re.sub(r"\(>\s+([A-Za-z_][A-Za-z0-9_]*)\s+0(?:\.0)?\)", repl_gt, text)
            text = re.sub(r"\(>=\s+([A-Za-z_][A-Za-z0-9_]*)\s+1(?:\.0)?\)", repl_ge, text)
            text = re.sub(r"\(=\s+([A-Za-z_][A-Za-z0-9_]*)\s+1(?:\.0)?\)", repl_eq1, text)
            text = re.sub(r"\(=\s+([A-Za-z_][A-Za-z0-9_]*)\s+0(?:\.0)?\)", repl_eq0, text)
            text = re.sub(r"\(<=\s+([A-Za-z_][A-Za-z0-9_]*)\s+0(?:\.0)?\)", repl_eq0, text)
            text = re.sub(r"\(=\s+([A-Za-z_][A-Za-z0-9_]*)\s+TRUE\)", repl_eq_true, text)
            text = re.sub(r"\(=\s+([A-Za-z_][A-Za-z0-9_]*)\s+FALSE\)", repl_eq_false, text)
            return text
        b = _rewrite_enum_flag_comparisons(b)
        # Fix remaining mismatched enum-vs-real equalities produced by upstream generator
        # Pattern: (= sym1 sym2) where exactly one of sym1, sym2 is enum-typed -> coerce to (> non_enum 0.0)
        def _rewrite_mismatched_enum_equals(text: str) -> str:
            pat = re.compile(r"\(=\s+([A-Za-z_][A-Za-z0-9_]*)\s+([A-Za-z_][A-Za-z0-9_]*)\)")
            def repl(m):
                a, b2 = m.group(1), m.group(2)
                a_is_enum = (a in smtgen.KNOWN_ENUMS) or (smt_sorts.get(a) == 'Enum') if (smt_sorts := sym_sorts) else False
                b_is_enum = (b2 in smtgen.KNOWN_ENUMS) or (smt_sorts.get(b2) == 'Enum') if (smt_sorts := sym_sorts) else False
                if a_is_enum ^ b_is_enum:
                    non_enum = a if not a_is_enum else b2
                    return f"(> {non_enum} 0.0)"
                return m.group(0)
            return pat.sub(repl, text)
        b = _rewrite_mismatched_enum_equals(b)
        return b

    # Emit non-target documents' constraints (each named)
    for doc in order:
        if doc == target_doc:
            continue
        lines.append(f"; ===== Document (kept): {doc} =====")
        for r in groups[doc]:
            b = body_of(r)
            nm = f"{doc}_{r.name or r.id or 'REQ'}"
            lines.append(_emit_named_assert(nm, b))
        lines.append("")

    # Emit negated conjunction for target_doc
    lines.append(f"; ===== Document (negated): {target_doc} =====")
    tgt_bodies: List[str] = []
    for r in groups.get(target_doc, []):
        tgt_bodies.append(body_of(r))
    conj = "(and " + " ".join(tgt_bodies) + ")" if tgt_bodies else "true"
    neg = f"(not {conj})"
    lines.append(_emit_named_assert(f"NEGATE_{target_doc}", neg))

    lines.append("(check-sat)")
    lines.append("(get-model)")
    lines.append("(get-unsat-core)")
    lines.append("(exit)")

    return "\n".join(lines) + "\n"


def run(vector_space_json: str = "output/02_vector_space.json",
        bnf_path: str = "output/07_requirements_bnf.json",
        out_dir: str = "output/08_equivalence",
        ontology_path: str = "output/05_ontologies.json") -> Tuple[str, int]:
    logger.info("smt_equivalence: start (bnf=%s, out_dir=%s)", bnf_path, out_dir)
    os.makedirs(out_dir, exist_ok=True)

    # Always attempt to populate KNOWN_ENUMS from entities.parquet so enum literals are available
    entities_parquet = smtgen.load_entities_parquet_path(vector_space_json)
    try:
        import pandas as pd
        df = pd.read_parquet(entities_parquet)
        type_col = next((c for c in df.columns if c.lower() in ("type", "entity_type", "category")), None)
        name_col = next((c for c in df.columns if c.lower() in ("name", "title", "label")), None)
        if type_col and name_col:
            enum_rows = df[df[type_col].astype(str).str.upper().isin(["ENUMTYPE", "ENUM", "MODE"])].copy()
            for _, row in enum_rows.iterrows():
                val = str(row[name_col]).strip().upper()
                if re.fullmatch(r"[A-Z][A-Z0-9_]*", val):
                    smtgen.KNOWN_ENUMS.add(val)
    except Exception:
        pass

    # Ensure we have requirements with documents
    results: List[smtgen.RequirementBNF]
    if os.path.exists(bnf_path):
        with open(bnf_path, 'r', encoding='utf-8') as f:
            arr = json.load(f)
        results = [smtgen.RequirementBNF(**item) for item in arr]
    else:
        # Recompute via smt generator pipeline
        results = smtgen.process_requirements(entities_parquet, discarded_output_dir=None)
        smtgen.save_requirements(results, bnf_path)

    groups, order = _group_by_document(results)
    logger.info("smt_equivalence: documents discovered=%s", order)

    # If no documents found, still emit a report and return
    if not order:
        report_path = os.path.join(out_dir, "report.txt")
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("No documents found in 07_requirements_bnf.json\n")
        return out_dir, 0

    # For each document, generate SMT with its negation and solve via z3 python API
    try:
        from z3 import Solver, parse_smt2_string, unsat, sat
    except Exception as e:
        print("Z3 not available:", e)
        sat_count = 0
        for doc in order:
            path = os.path.join(out_dir, f"{doc}.smt2")
            with open(path, 'w', encoding='utf-8') as f:
                f.write(generate_per_doc_negation_smt(results, doc, ontology_path=ontology_path))
        return out_dir, len(order)

    summary_lines: List[str] = []
    sat_cases = 0
    for doc in order:
        logger.info("smt_equivalence: generating and solving for doc=%s", doc)
        smt_text = generate_per_doc_negation_smt(results, doc, ontology_path=ontology_path)
        smt_path = os.path.join(out_dir, f"{doc}.smt2")
        with open(smt_path, 'w', encoding='utf-8') as f:
            f.write(smt_text)
        # Solve using shared helper for consistency with 07_consistency
        z3res = smtgen.solve_with_z3(smt_path) or {"status": "unknown"}
        status = z3res.get("status")
        if status == 'sat':
            sat_cases += 1
            summary_lines.append(f"{doc}: SAT")
            if z3res.get("model"):
                summary_lines.append(str(z3res.get("model")))
        elif status == 'unsat':
            summary_lines.append(f"{doc}: UNSAT")
            core = z3res.get("unsat_core") or []
            if core:
                summary_lines.append("unsat-core: " + ", ".join(core))
        elif status == 'error':
            summary_lines.append(f"{doc}: ERROR {z3res.get('error')}")
        else:
            summary_lines.append(f"{doc}: {status}")
        summary_lines.append("")

    report_path = os.path.join(out_dir, "report.txt")
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(summary_lines))
    logger.info("smt_equivalence: wrote report to %s (sat=%d/%d)", report_path, sat_cases, len(order))

    return out_dir, len(order)
