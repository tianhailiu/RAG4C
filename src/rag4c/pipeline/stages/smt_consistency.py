import json
import os
import re
from dataclasses import dataclass
from typing import List, Optional, Tuple

import pandas as pd
import logging

logger = logging.getLogger(__name__)

# Global set of known enum literal identifiers (e.g., FAIL_SAFE_MODE)
# Do NOT include boolean literals here; handle them separately.
KNOWN_ENUMS: set[str] = set()

# Recognized boolean literals in requirements (case-insensitive mapped to upper)
BOOLEAN_LITS: set[str] = {"TRUE", "FALSE"}

# Reserved function identifiers we provide in SMT output
RESERVED_FUNS: set[str] = {"ABS", "MAX", "MIN"}

# SMT-LIB reserved keywords/symbols we should avoid generating as identifiers
SMT_RESERVED: set[str] = {
    "as", "let", "forall", "exists", "match", "par",
    "assert", "check", "check-sat", "declare-const", "declare-fun",
    "define-fun", "set-logic", "get-model", "get-unsat-core",
    "ite", "and", "or", "not", "=>", "=", "_", "!"
}

# Public sanitizer to convert arbitrary tokens into SMT-LIB safe identifiers
# - keeps numbers as-is (but note: numbers are not valid identifiers)
# - replaces non [A-Za-z0-9_] with '_', collapses repeats, trims edges
# - ensures first char is letter or '_'
# - maps enum-like tokens to canonical uppercase if known

def sanitize_symbol(tok: str) -> str:
    if tok is None:
        return ""
    # Strip trailing sentence punctuation
    tok = re.sub(r"[\.:;,]+$", "", str(tok))
    # If number, return as-is (caller should avoid declaring as symbol)
    if re.fullmatch(r"\d+(?:\.\d+)?", tok):
        return tok
    up = tok.upper()
    if up in KNOWN_ENUMS:
        return up
    s = re.sub(r"[^A-Za-z0-9_]", "_", tok)
    s = re.sub(r"_+", "_", s).strip("_")
    if not s:
        s = "_"
    if not re.match(r"[A-Za-z_]", s[0]):
        s = "_" + s
    # Avoid reserved words
    if s in SMT_RESERVED:
        s = "v_" + s
    if s.upper() in KNOWN_ENUMS:
        return s.upper()
    return s

@dataclass
class RequirementBNF:
    id: Optional[str]
    name: Optional[str]
    normalized_expression: str
    requirement: str
    document: Optional[str] = None

LOGIC_MAP = {
    "implies": "IMPLIES",
    "iff": "IFF",
    "and": "AND",
    "or": "OR",
    "not": "NOT",
}

COMPARATORS = ["<=", ">=", "<", ">", "="]
OPERATORS = ["+", "-", "*", "/"]

def load_entities_parquet_path(vector_space_json: str) -> str:
    with open(vector_space_json, "r", encoding="utf-8") as f:
        data = json.load(f)
    parquet_files = data.get("artifacts", {}).get("parquet_files", [])
    for p in parquet_files:
        if p.endswith("entities.parquet"):
            return p
    raise FileNotFoundError("entities.parquet path not found in 02_vector_space.json")


def extract_normalized_expression(description: str) -> Optional[str]:
    if not description:
        return None
    # Prefer explicitly marked normalized expression if present
    m = re.search(r"Normalized Expression:\s*(.+)$", description, flags=re.IGNORECASE | re.MULTILINE)
    if m:
        expr = m.group(1).strip()
        return expr
    # Fallback: treat the whole description as a normalized expression
    # if it contains comparators or logical operators.
    text = description.strip()
    if not text:
        return None
    if re.search(r"(<=|>=|<|>|=)", text) or re.search(r"\b(AND|OR|IMPLIES|IFF|NOT)\b", text, flags=re.IGNORECASE):
        return text
    return None


def tokenize(expr: str) -> List[str]:
    # Normalize hyphens inside identifiers to underscores to avoid splitting enums/ids
    # e.g., "base-t1s-ethernet" -> "base_t1s_ethernet"
    expr = re.sub(r"(?<=\w)-(?!\s)|(?<!\s)-(?!\s)(?=\w)", "_", expr)
    # Add spacing around multi-char operators first
    for s in ["<=", ">=", "!="]:
        expr = expr.replace(s, f" {s} ")
    # Then around single-char operators and punctuation
    for s in ["+", "-", "*", "/", "<", ">", "=", "(", ")", ","]:
        expr = expr.replace(s, f" {s} ")
    expr = re.sub(r"\s+", " ", expr).strip()
    tokens = expr.split(" ") if expr else []
    return tokens


def normalize_tokens(tokens: List[str]) -> List[str]:
    normalized = []
    for t in tokens:
        tl = t.lower()
        # Normalize logical operators to uppercase keywords
        if tl in LOGIC_MAP:
            normalized.append(LOGIC_MAP[tl])
            continue
        # Keep comparators and arithmetic operators as-is
        if t in COMPARATORS or t in OPERATORS or t in ("(", ")", ","):
            normalized.append(t)
            continue
        # Numbers: keep as-is
        if re.fullmatch(r"\d+(?:\.\d+)?", t):
            normalized.append(t)
            continue
        # Identifiers and others: sanitize to valid SMT symbols; also normalize enums to uppercase
        normalized.append(sanitize_symbol(t))
    return normalized


def _merge_comparator_tokens(tokens: List[str]) -> List[str]:
    merged: List[str] = []
    i = 0
    while i < len(tokens):
        if i + 1 < len(tokens) and tokens[i] in ('<', '>') and tokens[i + 1] == '=':
            merged.append(tokens[i] + '=')
            i += 2
        else:
            merged.append(tokens[i])
            i += 1
    return merged


def to_bnf_requirement(expr: str) -> str:
    tokens = tokenize(expr)
    tokens = normalize_tokens(tokens)
    tokens = _merge_comparator_tokens(tokens)
    return " ".join(tokens)


def _is_bnf_normalized(expr: str) -> bool:
    # Consider expression normalized if, after tokenization+normalization,
    # all tokens are from the allowed vocabulary: identifiers, numbers,
    # KNOWN_ENUMS, BOOLEAN_LITS, operators/comparators, parentheses, commas,
    # and logic ops. Also disallow long sequences of plain English words by
    # requiring that at least one operator/comparator/logical op appears.
    if not expr or not expr.strip():
        return False
    toks_raw = tokenize(expr)
    toks = normalize_tokens(toks_raw)
    toks = _merge_comparator_tokens(toks)
    if not toks:
        return False
    logic_ops = {"IMPLIES","IFF","AND","OR","NOT"}
    allowed = set(OPERATORS) | set(COMPARATORS) | {"(", ")", ","} | logic_ops | BOOLEAN_LITS | KNOWN_ENUMS
    symbol_pat = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    has_structure = any(t in logic_ops or t in OPERATORS or t in COMPARATORS for t in toks)
    if not has_structure:
        return False
    # Reject presence of capitalized English-like words (e.g., The, This, Additionally)
    cap_word = re.compile(r"[A-Z][a-z]+")
    for t in toks:
        if cap_word.fullmatch(t):
            return False
        if t in allowed:
            continue
        if _is_number(t):
            continue
        if symbol_pat.fullmatch(t):
            # symbols are fine
            continue
        # anything else (like free-form words/punctuation) => not normalized
        return False
    return True


def process_requirements(entities_parquet: str, discarded_output_dir: Optional[str] = "output/07_consistency") -> List[RequirementBNF]:
    df = pd.read_parquet(entities_parquet)
    id_col = next((c for c in df.columns if c.lower() in ("id", "entity_id")), None)
    name_col = next((c for c in df.columns if c.lower() in ("name", "title", "label")), None)
    type_col = next((c for c in df.columns if c.lower() in ("type", "entity_type", "category")), None)
    desc_col = next((c for c in df.columns if c.lower() in ("description", "desc", "text")), None)

    if not type_col or not desc_col:
        raise ValueError("Expected columns for type and description not found in entities.parquet")

    req_rows = df[df[type_col].astype(str).str.lower() == "requirement"].copy()

    def _infer_doc_group(name: Optional[str]) -> str:
        if not name:
            return "UNKNOWN"
        m = re.match(r"([A-Za-z]+)", str(name))
        return m.group(1).upper() if m else "UNKNOWN"

    results: List[RequirementBNF] = []
    discarded: List[dict] = []
    for _, row in req_rows.iterrows():
        description = str(row[desc_col]) if pd.notna(row[desc_col]) else ""
        norm_expr = extract_normalized_expression(description)
        rid = str(row[id_col]) if id_col and pd.notna(row[id_col]) else None
        rname = str(row[name_col]) if name_col and pd.notna(row[name_col]) else None
        if not norm_expr:
            discarded.append({"id": rid, "name": rname, "reason": "no normalized expression found", "witness": description})
            continue
        # Skip expressions with unsupported set literals for now
        if '{' in norm_expr or '}' in norm_expr:
            discarded.append({"id": rid, "name": rname, "reason": "set literals unsupported", "witness": norm_expr})
            continue
        if not _is_bnf_normalized(norm_expr):
            discarded.append({"id": rid, "name": rname, "reason": "expression not BNF-normalized", "witness": norm_expr})
            continue
        requirement = to_bnf_requirement(norm_expr)
        rdoc = _infer_doc_group(rname)
        results.append(RequirementBNF(id=rid, name=rname, normalized_expression=norm_expr, requirement=requirement, document=rdoc))

    # Save discarded report next to outputs (called from run())
    try:
        if discarded_output_dir is None:
            return results
        base_dir = discarded_output_dir
        os.makedirs(base_dir, exist_ok=True)
        with open(os.path.join(base_dir, "07_requirements_bnf_discarded.json"), "w", encoding="utf-8") as f:
            json.dump(discarded, f, indent=2, ensure_ascii=False)
        with open(os.path.join(base_dir, "07_requirements_bnf_discarded.txt"), "w", encoding="utf-8") as f:
            for d in discarded:
                parts = []
                if d.get("id"): parts.append(f"id={d['id']}")
                if d.get("name"): parts.append(f"name={d['name']}")
                if d.get("reason"): parts.append(f"reason={d['reason']}")
                # Add witness with newlines condensed for readability
                wit = d.get("witness")
                if wit is not None:
                    safe_wit = re.sub(r"\s+", " ", str(wit)).strip()
                    if safe_wit:
                        parts.append(f"witness={safe_wit}")
                f.write("# " + ", ".join(parts) + "\n")
    except Exception:
        pass

    return results


def save_requirements(results: List[RequirementBNF], out_path: str) -> None:
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    serializable = [r.__dict__ for r in results]
    json_path = out_path if out_path.endswith(".json") else out_path + ".json"
    txt_path = os.path.splitext(json_path)[0] + ".txt"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2, ensure_ascii=False)
    with open(txt_path, "w", encoding="utf-8") as f:
        for r in results:
            header = []
            if r.id:
                header.append(f"id={r.id}")
            if r.name:
                header.append(f"name={r.name}")
            if getattr(r, 'document', None):
                header.append(f"document={r.document}")
            if header:
                f.write("# " + ", ".join(header) + "\n")
            f.write(r.requirement + "\n")


def _is_number(tok: str) -> bool:
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", tok))


def _is_enum(tok: str) -> bool:
    # Token is an enum literal if it's in the known enums set populated from entities.parquet
    return tok in KNOWN_ENUMS


def _infer_sorts_from_requirement(bnf: str, sym_sorts: dict, enum_literals: set):
    toks = bnf.split()
    comparators = set(COMPARATORS)
    i = 0
    while i < len(toks):
        t = toks[i]
        if t not in comparators:
            i += 1
            continue
        if i - 1 >= 0 and i + 1 < len(toks):
            left = toks[i - 1]
            right = toks[i + 1]
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", left) and not _is_enum(left):
                if _is_number(right):
                    sym_sorts[left] = 'Real'
                elif _is_enum(right):
                    sym_sorts[left] = 'Enum'
                    enum_literals.add(right)
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", right) and not _is_enum(right):
                if _is_number(left):
                    sym_sorts[right] = 'Real'
                elif _is_enum(left):
                    sym_sorts[right] = 'Enum'
                    enum_literals.add(left)
        i += 1


def _collect_symbols_and_enums(requirements: List[str]) -> Tuple[dict, set]:
    sym_sorts: dict = {}
    enum_literals: set = set()
    symbol_pat = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    logic_ops = {"IMPLIES","IFF","AND","OR","NOT"}
    ops = set(OPERATORS) | set(COMPARATORS) | logic_ops
    for req in requirements:
        _infer_sorts_from_requirement(req, sym_sorts, enum_literals)
        for tok in req.split():
            if tok in ops or _is_number(tok) or _is_enum(tok) or tok in RESERVED_FUNS or tok in BOOLEAN_LITS:
                if _is_enum(tok):
                    enum_literals.add(tok)
                continue
            if symbol_pat.fullmatch(tok):
                sym_sorts.setdefault(tok, 'Real')
    # Only keep enum literals that are known
    enum_literals = {e for e in enum_literals if e in KNOWN_ENUMS}
    return sym_sorts, enum_literals


def _to_real_literal(tok: str) -> str:
    if '.' in tok:
        return tok
    return tok + '.0'


DEFAULT_ENUM_VAR = "OPERATING_MODE"

def _emit_smt_for_requirement(req: str, sym_sorts: dict) -> str:
    toks = req.split()
    logic_ops = {"IMPLIES", "IFF", "AND", "OR", "NOT"}

    op = None
    op_idx = -1
    for idx, t in enumerate(toks):
        if t in logic_ops:
            op = t
            op_idx = idx
            break
    if op is None:
        left_clause = toks
        right_clause = None
    else:
        if op == 'NOT':
            # Unary NOT applies to the rest of the tokens or to a parenthesized clause
            left_clause = toks[op_idx + 1:]
            right_clause = None
        else:
            left_clause = toks[:op_idx]
            right_clause = toks[op_idx + 1:]

    def build_arith(term_tokens: List[str]) -> str:
        # Recursive descent parser with support for parentheses and ABS/MIN/MAX functions
        i = 0
        n = len(term_tokens)

        def peek() -> Optional[str]:
            return term_tokens[i] if i < n else None

        def consume(expected: Optional[str] = None) -> Optional[str]:
            nonlocal i
            if i >= n:
                return None
            t = term_tokens[i]
            if expected is not None and t != expected:
                return None
            i += 1
            return t

        def parse_primary() -> str:
            t = peek()
            if t is None:
                return ''
            if t == '(':
                consume('(')
                expr = parse_expr()
                consume(')')
                return expr
            # Functions ABS(x) or MAX(a,b)
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", t):
                ident = consume()
                if peek() == '(':
                    consume('(')
                    args: List[str] = []
                    if peek() != ')':
                        args.append(parse_expr())
                        while peek() == ',':
                            consume(',')
                            args.append(parse_expr())
                    consume(')')
                    up = ident.upper()
                    if up == 'ABS' and len(args) == 1:
                        return f"(ABS {args[0]})"
                    if up == 'MAX' and len(args) == 2:
                        a, b = args
                        return f"(MAX {a} {b})"
                    if up == 'MIN' and len(args) == 2:
                        a, b = args
                        return f"(MIN {a} {b})"
                    # Unknown function: treat as variable applied? fallback to symbol
                    # Use the identifier as a symbol if function form unsupported
                    return ident
                # Not a function call: symbol or enum
                if _is_enum(ident):
                    return ident
                return ident
            if _is_number(t):
                return _to_real_literal(consume())
            # Unary minus handled in parse_unary
            return consume()

        def parse_unary() -> str:
            t = peek()
            if t == '-':
                consume('-')
                expr = parse_unary()
                return f"(- {expr})"
            return parse_primary()

        def parse_mul_div() -> str:
            left = parse_unary()
            while True:
                t = peek()
                if t not in ('*', '/'):
                    break
                op = consume()
                right = parse_unary()
                left = f"({op} {left} {right})"
            return left

        def parse_add_sub() -> str:
            left = parse_mul_div()
            while True:
                t = peek()
                if t not in ('+', '-'):
                    break
                op = consume()
                right = parse_mul_div()
                left = f"({op} {left} {right})"
            return left

        def parse_expr() -> str:
            return parse_add_sub()

        result = parse_expr()
        return result

    def build_clause(clause_tokens: List[str], boolean_mode: bool = False) -> str:
        # Handle unary NOT at clause level (only meaningful in boolean mode)
        if boolean_mode and clause_tokens and clause_tokens[0] == 'NOT':
            inner = build_clause(clause_tokens[1:], boolean_mode=True)
            return f"(not {inner})"
        # Single boolean literal in boolean context
        if boolean_mode and len(clause_tokens) == 1 and clause_tokens[0] in BOOLEAN_LITS:
            return "true" if clause_tokens[0] == "TRUE" else "false"
        cmp_idx = -1
        cmp_op = None
        for i, t in enumerate(clause_tokens):
            if t in COMPARATORS:
                cmp_idx = i
                cmp_op = t
                break
        if cmp_op is None:
            if boolean_mode:
                # Heuristics:
                # - a bare enum literal used as predicate -> (= OPERATING_MODE LIT)
                if len(clause_tokens) == 1 and clause_tokens[0] in KNOWN_ENUMS:
                    sym_sorts[DEFAULT_ENUM_VAR] = 'Enum'
                    return f"(= {DEFAULT_ENUM_VAR} {clause_tokens[0]})"
                # - a bare enum-typed symbol used as predicate -> (= OPERATING_MODE sym)
                if len(clause_tokens) == 1 and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", clause_tokens[0]) and sym_sorts.get(clause_tokens[0]) == 'Enum':
                    sym_sorts[DEFAULT_ENUM_VAR] = 'Enum'
                    return f"(= {DEFAULT_ENUM_VAR} {clause_tokens[0]})"
                # - otherwise interpret arithmetic expr as (> expr 0.0) to coerce Real to Bool
                ar = build_arith(clause_tokens)
                return f"(> {ar} 0.0)" if ar else ar
            # Non-boolean context: return arithmetic
            return build_arith(clause_tokens)
        left_tokens = clause_tokens[:cmp_idx]
        right_tokens = clause_tokens[cmp_idx + 1:]
        # If either side is an enum literal or an enum-typed single symbol, force equality comparison
        def is_enum_side(side_tokens: List[str]) -> bool:
            if len(side_tokens) != 1:
                return False
            t = side_tokens[0]
            if t in KNOWN_ENUMS:
                return True
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", t) and sym_sorts.get(t) == 'Enum':
                return True
            return False
        if cmp_op in ('<', '>', '<=', '>=') and (is_enum_side(left_tokens) or is_enum_side(right_tokens)):
            cmp = '='
        else:
            cmp = cmp_op
        # Handle equality involving boolean literals or mismatched sorts
        if cmp == '=':
            # Boolean literal on right: (= expr TRUE/FALSE)
            if len(right_tokens) == 1 and right_tokens[0] in BOOLEAN_LITS:
                ar = build_arith(left_tokens)
                return f"(> {ar} 0.0)" if right_tokens[0] == 'TRUE' else f"(= {ar} 0.0)"
            # Boolean literal on left: (= TRUE/FALSE expr)
            if len(left_tokens) == 1 and left_tokens[0] in BOOLEAN_LITS:
                ar = build_arith(right_tokens)
                return f"(> {ar} 0.0)" if left_tokens[0] == 'TRUE' else f"(= {ar} 0.0)"
            left_is_enum = is_enum_side(left_tokens)
            right_is_enum = is_enum_side(right_tokens)
            if left_is_enum != right_is_enum:
                # Coerce non-enum side to boolean via (> expr 0.0) in boolean context; otherwise return arithmetic
                non_enum_tokens = left_tokens if not left_is_enum else right_tokens
                ar = build_arith(non_enum_tokens)
                return f"(> {ar} 0.0)" if boolean_mode else ar
        left = build_arith(left_tokens)
        right = build_arith(right_tokens)
        return f"({cmp} {left} {right})"

    # Determine if we are building a boolean formula (when a logical op is present)
    boolean_mode = op is not None
    left_s = build_clause(left_clause, boolean_mode=boolean_mode)
    if right_clause is None:
        return left_s
    right_s = build_clause(right_clause, boolean_mode=True)

    if op == 'IMPLIES':
        return f"(=> {left_s} {right_s})"
    if op == 'IFF':
        return f"(= {left_s} {right_s})"
    if op == 'AND':
        return f"(and {left_s} {right_s})"
    if op == 'OR':
        return f"(or {left_s} {right_s})"
    if op == 'NOT':
        return f"(not {left_s})"
    return f"(=> {left_s} {right_s})"


def save_smt2(results: List[RequirementBNF], smt_path: str = "output/07_consistency.smt2",
              ontology_path: str = "output/05_ontologies.json") -> str:
    os.makedirs(os.path.dirname(smt_path), exist_ok=True)
    reqs = [r.requirement for r in results]
    sym_sorts, req_enums = _collect_symbols_and_enums(reqs)

    # Ensure DEFAULT_ENUM_VAR is declared (needed for boolean-enum heuristic)
    sym_sorts.setdefault(DEFAULT_ENUM_VAR, 'Enum')

    # Ensure symbols are declared exactly as referenced in requirements (preserve casing)
    symbol_pat = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    tokens_in_reqs: set[str] = set()
    logic_ops = {"IMPLIES","IFF","AND","OR","NOT"}
    for req in reqs:
        for tok in req.split():
            if tok in logic_ops or tok in OPERATORS or tok in COMPARATORS or _is_number(tok) or tok in RESERVED_FUNS or tok in KNOWN_ENUMS:
                continue
            if symbol_pat.fullmatch(tok):
                tokens_in_reqs.add(tok)
    for t in tokens_in_reqs:
        if t not in sym_sorts:
            # Try to find a case-insensitive match in collected symbols to inherit sort
            match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
            inferred_sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
            sym_sorts[t] = inferred_sort

    # Merge known enums discovered from parquet with those referenced in requirements
    # Exclude boolean literals from enum declarations
    enum_literals = sorted((KNOWN_ENUMS.union(req_enums)) - BOOLEAN_LITS)

    lines = []
    lines.append("; Auto-generated SMT-LIB2 from requirement BNF")
    lines.append("(set-logic QF_NRA)")
    lines.append("(set-option :produce-models true)")
    lines.append("(set-option :produce-unsat-cores true)")
    if enum_literals:
        lines.append("(declare-sort Enum 0)")
        for lit in enum_literals:
            # Avoid declaring a const that collides with a variable/function name
            if lit in sym_sorts or lit == DEFAULT_ENUM_VAR:
                continue
            lines.append(f"(declare-const {lit} Enum)")
    declared_names: set[str] = set()
    for sym, sort in sorted(sym_sorts.items()):
        if sym in RESERVED_FUNS:
            continue
        if sort == 'Enum':
            lines.append(f"(declare-fun {sym} () Enum)")
        else:
            lines.append(f"(declare-fun {sym} () Real)")
        declared_names.add(sym)

    # Ensure any identifier referenced in requirements is declared (fallback Real/Enum)
    for t in sorted(tokens_in_reqs):
        if t in declared_names or t in RESERVED_FUNS or t in KNOWN_ENUMS:
            continue
        # Inherit sort from case-insensitive sibling if any
        match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
        sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
        if sort == 'Enum':
            lines.append(f"(declare-fun {t} () Enum)")
        else:
            lines.append(f"(declare-fun {t} () Real)")
        declared_names.add(t)

    # Failsafe: ensure DEFAULT_ENUM_VAR casing variants declared if referenced
    if any("OPERATING_MODE" in req for req in reqs) and "OPERATING_MODE" not in declared_names:
        lines.append(f"(declare-fun OPERATING_MODE () Enum)")
        declared_names.add("OPERATING_MODE")
    if any("operating_mode" in req for req in reqs) and "operating_mode" not in declared_names:
        lines.append(f"(declare-fun operating_mode () Enum)")
        declared_names.add("operating_mode")

    # Define classic math functions over Real
    lines.append("(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))")
    lines.append("(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))")
    lines.append("(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))")

    # Inject ontology equalities: for each entry in 05_ontologies.json, assert key = value
    try:
        with open(ontology_path, "r", encoding="utf-8") as f:
            ont = json.load(f)
        if isinstance(ont, dict) and ont:
            lines.append("")
            lines.append("; Ontology equalities (from 05_ontologies.json)")
            for k, v in ont.items():
                if not k or not v:
                    continue
                # Sanitize symbols
                k_sym = sanitize_symbol(k)
                v_sym = sanitize_symbol(v)
                if not k_sym or not v_sym:
                    continue
                # Determine sorts based on known enums and previously inferred symbol sorts
                def sort_of(sym: str) -> str:
                    if sym in KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                        return 'Enum'
                    return sym_sorts.get(sym, 'Real')
                k_sort = sort_of(k_sym)
                v_sort = sort_of(v_sym)
                # Declare if unseen with appropriate sorts
                if k_sym not in sym_sorts and k_sym not in RESERVED_FUNS and k_sym not in KNOWN_ENUMS:
                    sym_sorts[k_sym] = k_sort
                    if k_sort == 'Enum':
                        lines.append(f"(declare-fun {k_sym} () Enum)")
                    else:
                        lines.append(f"(declare-fun {k_sym} () Real)")
                if v_sym not in sym_sorts and v_sym not in RESERVED_FUNS and v_sym not in KNOWN_ENUMS:
                    sym_sorts[v_sym] = v_sort
                    if v_sort == 'Enum':
                        lines.append(f"(declare-fun {v_sym} () Enum)")
                    else:
                        lines.append(f"(declare-fun {v_sym} () Real)")
                # Only assert equality when sorts agree; otherwise, skip with a comment
                if k_sort == v_sort:
                    lines.append(f"(assert (= {k_sym} {v_sym}))")
                else:
                    lines.append(f"; Skipped ontology equality due to sort mismatch: {k_sym}:{k_sort} = {v_sym}:{v_sort}")
    except Exception as e:
        # Be tolerant if ontologies file is missing or malformed
        lines.append(f"; Warning: failed to load ontology equalities: {e}")

    lines.append("")

    # Group requirements by their source document inferred from the name prefix (e.g., MRS, SRS, ERS)
    def _infer_doc_group(name: Optional[str]) -> str:
        if not name:
            return "UNKNOWN"
        m = re.match(r"([A-Za-z]+)", str(name))
        return m.group(1).upper() if m else "UNKNOWN"

    groups: dict[str, list[RequirementBNF]] = {}
    group_order: list[str] = []
    for r in results:
        grp = _infer_doc_group(r.name)
        if grp not in groups:
            groups[grp] = []
            group_order.append(grp)
        groups[grp].append(r)

    for grp in group_order:
        lines.append(f"; ===== Document: {grp} =====")
        for r in groups[grp]:
            lines.append(f"; id={r.id or ''}, name={r.name or ''}")
            body = _emit_smt_for_requirement(r.requirement, sym_sorts)
            # Name each assertion to enable unsat-core extraction; sanitize label
            raw_name = r.name or r.id or "REQ"
            label = re.sub(r"[^A-Za-z0-9_]+", "_", f"{grp}_{raw_name}")
            lines.append(f"(assert (! {body} :named {label}))")
        lines.append("")

    # Helpful options for external solvers and direct CLI use
    lines.append("(check-sat)")
    lines.append("(get-model)")
    lines.append("(get-unsat-core)")
    lines.append("(exit)")

    with open(smt_path, 'w', encoding='utf-8') as f:
        f.write("\n".join(lines) + "\n")
    return smt_path


def solve_with_z3(smt_path: str) -> Optional[dict]:
    try:
        from z3 import Solver, parse_smt2_string, Bool, sat
    except Exception as e:
        print("Z3 not available. Please install 'z3-solver' to enable solving. Error:", e)
        return None
    try:
        with open(smt_path, 'r', encoding='utf-8') as f:
            txt = f.read()
        filtered = []
        for ln in txt.splitlines():
            s = ln.strip()
            if s.startswith("(check-sat") or s.startswith("(exit") or s.startswith("(get-model") or s.startswith("(get-unsat-core"):
                continue
            filtered.append(ln)
        smt_body = "\n".join(filtered)

        solver = Solver()
        try:
            solver.set(unsat_core=True)
        except Exception:
            pass
        assertions = parse_smt2_string(smt_body)
        # Collect assertions list
        as_list = []
        if assertions is not None:
            if isinstance(assertions, (list, tuple)):
                as_list = list(assertions)
            else:
                as_list = [assertions]
        # Add assertions normally first
        if as_list:
            solver.add(*as_list)
        # Build mapping from SMT2 lines to assertion indices and extract :named labels
        # We assume parse_smt2_string preserves the order of (assert ...) as they appear in the SMT2 body.
        assert_indices_named: list[tuple[int, str]] = []
        try:
            idx = 0
            for ln in smt_body.splitlines():
                s = ln.strip()
                if not s.startswith('(assert'):
                    continue
                # Determine if this assert has a :named label
                if s.startswith('(assert (!') and ':named' in s:
                    # capture label token following :named
                    try:
                        # Simple parse: split by ':named' and take next token before closing parens
                        after = s.split(':named', 1)[1].strip()
                        label_tok = after.split()[0].rstrip(')')
                        assert_indices_named.append((idx, label_tok))
                    except Exception:
                        pass
                idx += 1
        except Exception:
            assert_indices_named = []

        # If we have named mapping, use a tracked solver with those labels as assumptions.
        if assert_indices_named:
            tracked = Solver()
            try:
                tracked.set(unsat_core=True)
            except Exception:
                pass
            # Add all unlabeled assertions directly
            named_positions = {pos for (pos, _) in assert_indices_named}
            for i, a in enumerate(as_list):
                if i not in named_positions:
                    tracked.add(a)
            # Add labeled assertions guarded by their Boolean labels
            label_refs = []
            for pos, name in assert_indices_named:
                t = Bool(name)
                label_refs.append(t)
                if 0 <= pos < len(as_list):
                    try:
                        tracked.add(t.implies(as_list[pos]))
                    except Exception:
                        # If index mismatch occurs, add unguarded as a fallback
                        try:
                            tracked.add(as_list[pos])
                        except Exception:
                            pass
                else:
                    # Out-of-range defensive fallback: ignore labeling and add all assertions unguarded later
                    pass
            res = tracked.check(*label_refs) if label_refs else tracked.check()
            status = str(res)
            model_text = str(tracked.model()) if status == 'sat' else ""
            core_names: list[str] = []
            if status != 'sat':
                try:
                    core = tracked.unsat_core()
                    core_names = [str(c) for c in core]
                except Exception:
                    core_names = []
            return {"status": status, "model": model_text, "unsat_core": core_names}

        # Fallback: build a tracked solver with artificial assumptions when no named labels were present
        track_literals = []
        try:
            tracked_solver = Solver()
            try:
                tracked_solver.set(unsat_core=True)
            except Exception:
                pass
            rebuilt = []
            for idx, a in enumerate(as_list):
                t = Bool(f"A{idx}")
                track_literals.append(t)
                rebuilt.append((t, a))
            for t, a in rebuilt:
                tracked_solver.add((t.implies(a)))
            res = tracked_solver.check(*track_literals) if track_literals else tracked_solver.check()
            status = str(res)
            model_text = ""
            core_names: list[str] = []
            if status == 'sat':
                model_text = str(tracked_solver.model())
            else:
                try:
                    core = tracked_solver.unsat_core()
                    core_names = [str(c) for c in core]
                except Exception:
                    core_names = []
            return {"status": status, "model": model_text, "unsat_core": core_names}
        except Exception:
            # Final fallback: plain check without assumptions
            res = solver.check()
            status = str(res)
            model_text = str(solver.model()) if status == 'sat' else ""
            core_names: list[str] = []
            if status != 'sat':
                try:
                    core = solver.unsat_core()
                    core_names = [str(c) for c in core]
                except Exception:
                    core_names = []
            return {"status": status, "model": model_text, "unsat_core": core_names}
    except Exception as e:
        print(f"Z3 solving failed for {smt_path}: {e}")
        return {"status": "error", "error": str(e)}


def _solve_consistency_with_labels(results: List[RequirementBNF],
                                   ontology_path: str = "output/05_ontologies.json") -> Optional[dict]:
    """
    Build a Z3 solver with background constraints always-on and each requirement
    guarded by a unique Bool assumption literal corresponding to a human-readable label.
    Returns dict with keys: status, model (if sat), unsat_core (list of labels).
    """
    try:
        from z3 import Solver, parse_smt2_string, Bool
    except Exception as e:
        print("Z3 not available. Please install 'z3-solver' to enable solving. Error:", e)
        return None
    # Recreate the header (declarations, enum literals, ontology equalities) similar to save_smt2
    reqs = [r.requirement for r in results]
    sym_sorts, req_enums = _collect_symbols_and_enums(reqs)
    # Boolean-enum heuristic default var
    sym_sorts.setdefault(DEFAULT_ENUM_VAR, 'Enum')

    # Preserve-casing declaration completion like save_smt2
    symbol_pat = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
    tokens_in_reqs: set[str] = set()
    logic_ops = {"IMPLIES","IFF","AND","OR","NOT"}
    for req in reqs:
        for tok in req.split():
            if tok in logic_ops or tok in OPERATORS or tok in COMPARATORS or _is_number(tok) or tok in RESERVED_FUNS or tok in KNOWN_ENUMS:
                continue
            if symbol_pat.fullmatch(tok):
                tokens_in_reqs.add(tok)
    for t in tokens_in_reqs:
        if t not in sym_sorts:
            match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
            inferred_sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
            sym_sorts[t] = inferred_sort

    enum_literals = sorted((KNOWN_ENUMS.union(req_enums)) - BOOLEAN_LITS)

    header = []
    header.append("(set-logic QF_NRA)")
    if enum_literals:
        header.append("(declare-sort Enum 0)")
        for lit in enum_literals:
            if lit in sym_sorts or lit == DEFAULT_ENUM_VAR:
                continue
            header.append(f"(declare-const {lit} Enum)")
    declared_names: set[str] = set()
    for sym, sort in sorted(sym_sorts.items()):
        if sym in RESERVED_FUNS:
            continue
        if sort == 'Enum':
            header.append(f"(declare-fun {sym} () Enum)")
        else:
            header.append(f"(declare-fun {sym} () Real)")
        declared_names.add(sym)
    for t in sorted(tokens_in_reqs):
        if t in declared_names or t in RESERVED_FUNS or t in KNOWN_ENUMS:
            continue
        match_key = next((k for k in sym_sorts.keys() if k.lower() == t.lower()), None)
        sort = sym_sorts.get(match_key, 'Real') if match_key else 'Real'
        if sort == 'Enum':
            header.append(f"(declare-fun {t} () Enum)")
        else:
            header.append(f"(declare-fun {t} () Real)")
        declared_names.add(t)
    # Classic math fn defs
    header.append("(define-fun ABS ((x Real)) Real (ite (>= x 0.0) x (- x)))")
    header.append("(define-fun MAX ((a Real) (b Real)) Real (ite (>= a b) a b))")
    header.append("(define-fun MIN ((a Real) (b Real)) Real (ite (<= a b) a b))")
    # Ontology equalities
    try:
        with open(ontology_path, "r", encoding="utf-8") as f:
            ont = json.load(f)
        if isinstance(ont, dict) and ont:
            for k, v in ont.items():
                if not k or not v:
                    continue
                k_sym = sanitize_symbol(k)
                v_sym = sanitize_symbol(v)
                if not k_sym or not v_sym:
                    continue
                def sort_of(sym: str) -> str:
                    if sym in KNOWN_ENUMS or sym_sorts.get(sym) == 'Enum':
                        return 'Enum'
                    return sym_sorts.get(sym, 'Real')
                k_sort = sort_of(k_sym)
                v_sort = sort_of(v_sym)
                if k_sym not in sym_sorts and k_sym not in RESERVED_FUNS and k_sym not in KNOWN_ENUMS:
                    sym_sorts[k_sym] = k_sort
                    header.append(f"(declare-fun {k_sym} () {'Enum' if k_sort=='Enum' else 'Real'})")
                if v_sym not in sym_sorts and v_sym not in RESERVED_FUNS and v_sym not in KNOWN_ENUMS:
                    sym_sorts[v_sym] = v_sort
                    header.append(f"(declare-fun {v_sym} () {'Enum' if v_sort=='Enum' else 'Real'})")
                if k_sort == v_sort:
                    header.append(f"(assert (= {k_sym} {v_sym}))")
    except Exception:
        pass

    # Build background solver from header
    bg_text = "\n".join(header) + "\n"
    try:
        bg = parse_smt2_string(bg_text)
    except Exception as e:
        return {"status": "error", "error": f"header parse failed: {e}"}

    solver = Solver()
    try:
        solver.set(unsat_core=True)  # type: ignore
    except Exception:
        pass
    if isinstance(bg, (list, tuple)):
        solver.add(*bg)

    # Group requirements by doc to build labels
    def _infer_doc_group(name: Optional[str]) -> str:
        if not name:
            return "UNKNOWN"
        m = re.match(r"([A-Za-z]+)", str(name))
        return m.group(1).upper() if m else "UNKNOWN"

    labels = []
    for r in results:
        grp = _infer_doc_group(r.name)
        raw_name = r.name or r.id or "REQ"
        label = re.sub(r"[^A-Za-z0-9_]+", "_", f"{grp}_{raw_name}")
        body = _emit_smt_for_requirement(r.requirement, sym_sorts)
        # Build implication guarded by label; parse as SMT2 using existing declarations
        clause_text = bg_text + f"(assert (=> {label} {body}))\n"
        try:
            parts = parse_smt2_string(clause_text)
            if isinstance(parts, (list, tuple)):
                for p in parts:
                    # add only the last assertion if any
                    pass
            # Add full parsed content (safe: duplicates of declares are ignored by Solver)
            if isinstance(parts, (list, tuple)):
                solver.add(*parts)
            else:
                solver.add(parts)
            labels.append(label)
        except Exception as e:
            # If parsing body fails, skip this requirement
            continue

    # Check under assumptions corresponding to all labels
    label_refs = [Bool(n) for n in labels]
    res = solver.check(*label_refs) if label_refs else solver.check()
    status = str(res)
    model_text = str(solver.model()) if status == 'sat' else ""
    core_names: list[str] = []
    if status != 'sat':
        try:
            core = solver.unsat_core()
            core_names = [str(c) for c in core]
        except Exception:
            core_names = []
    return {"status": status, "model": model_text, "unsat_core": core_names}


def run(vector_space_json: str = "output/02_vector_space.json",
        output_path: str = "output/07_requirements_bnf.json",
        output_root: str = "output") -> Tuple[str, int]:
    logger.info("smt_consistency: start (vector_space=%s)", vector_space_json)
    entities_parquet = load_entities_parquet_path(vector_space_json)

    # Load known enum literals from the same entities parquet (e.g., FAIL_SAFE_MODE)
    try:
        df = pd.read_parquet(entities_parquet)
        type_col = next((c for c in df.columns if c.lower() in ("type", "entity_type", "category")), None)
        name_col = next((c for c in df.columns if c.lower() in ("name", "title", "label")), None)
        if type_col and name_col:
            enum_rows = df[df[type_col].astype(str).str.upper().isin(["ENUMTYPE", "ENUM", "MODE"])].copy()
            for _, row in enum_rows.iterrows():
                val = str(row[name_col]).strip().upper()
                if val in BOOLEAN_LITS:
                    continue
                if re.fullmatch(r"[A-Z][A-Z0-9_]*", val):
                    KNOWN_ENUMS.add(val)
    except Exception as e:
        print("Warning: failed to load enum literals from entities.parquet:", e)

    # The consistency stage is step 07 after normalized specification generation.
    base_dir = os.path.join(output_root, "07_consistency")
    os.makedirs(base_dir, exist_ok=True)
    json_path = os.path.join(base_dir, "07_requirements_bnf.json")
    txt_path = os.path.join(base_dir, "07_requirements_bnf.txt")
    smt2_path = os.path.join(base_dir, "07_consistency.smt2")
    report_path = os.path.join(base_dir, "report.txt")

    results = process_requirements(entities_parquet, discarded_output_dir=base_dir)
    logger.info("smt_consistency: processed %d requirement(s)", len(results))
    # Save requirements into the 07_consistency folder
    save_requirements(results, json_path)
    # Move the txt produced by save_requirements to our desired name/location if needed
    # save_requirements already writes <json>.json and <json>.txt; since we passed json_path, it will create json_path and the adjacent txt
    # But to ensure the txt has our name, if the produced .txt is not at txt_path, copy/rename
    produced_txt = os.path.splitext(json_path)[0] + ".txt"
    if produced_txt != txt_path:
        try:
            with open(produced_txt, 'r', encoding='utf-8') as fsrc, open(txt_path, 'w', encoding='utf-8') as fdst:
                fdst.write(fsrc.read())
        except Exception:
            pass

    # Save SMT2 into the 07_consistency folder
    save_smt2(results, smt2_path, ontology_path=os.path.join(output_root, "05_ontologies.json"))
    logger.info("smt_consistency: wrote SMT2 to %s", smt2_path)
    # Solve and write report (prefer running Z3 on SMT2 with named cores)
    def _solve_via_process(path: str):
        try:
            import subprocess
            txt = open(path, 'r', encoding='utf-8').read()
            # Remove any existing (check-sat), (exit), and queries
            filtered = []
            for ln in txt.splitlines():
                s = ln.strip()
                if s.startswith('(check-sat') or s.startswith('(exit') or s.startswith('(get-model') or s.startswith('(get-unsat-core'):
                    continue
                filtered.append(ln)
            inp = []
            inp.append('(set-option :produce-models true)')
            inp.append('(set-option :produce-unsat-cores true)')
            inp.extend(filtered)
            inp.append('(check-sat)')
            inp.append('(get-model)')
            inp.append('(get-unsat-core)')
            data = "\n".join(inp) + "\n"
            p = subprocess.run(['z3', '-in'], input=data.encode('utf-8'), stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
            out = p.stdout.decode('utf-8', errors='ignore')
            err = p.stderr.decode('utf-8', errors='ignore')
            if p.returncode != 0 and not out:
                return {"status": "error", "error": err or f"z3 exited {p.returncode}"}
            # Parse: first non-empty line is status
            lines_out = [l.strip() for l in out.splitlines() if l.strip()]
            status = 'unknown'
            model_text = ''
            core_list: list[str] = []
            for i, l in enumerate(lines_out):
                if l in ('sat', 'unsat', 'unknown'):
                    status = l
                    # model may follow; unsat-core typically last printed list
                    # naive parse: find last line that looks like a parenthesized list and treat as core
                    paren_lines = [x for x in lines_out if x.startswith('(') and x.endswith(')')]
                    if status == 'sat':
                        # keep model text as everything after 'sat' until possibly another keyword
                        model_text = "\n".join(lines_out[i+1:])
                    elif status == 'unsat' and paren_lines:
                        # core line like "(label1 label2 ...)"
                        last = paren_lines[-1]
                        core_list = [t for t in last.strip('()').split() if t]
                    break
            return {"status": status, "model": model_text, "unsat_core": core_list}
        except Exception as e:
            return {"status": "error", "error": str(e)}

    z3res = _solve_via_process(smt2_path)
    if not z3res or z3res.get('status') in (None, 'unknown', 'error'):
        # Fallbacks
        z3res = _solve_consistency_with_labels(
            results, ontology_path=os.path.join(output_root, "05_ontologies.json")
        ) or solve_with_z3(smt2_path) or {"status": "unknown"}
    lines = []
    lines.append(f"status: {z3res.get('status')}")
    if z3res.get('status') == 'sat':
        lines.append("model:")
        lines.append(str(z3res.get('model') or ""))
    elif z3res.get('status') == 'unsat':
        core = z3res.get('unsat_core') or []
        lines.append("unsat-core: " + (", ".join(core) if core else ""))
    elif z3res.get('status') == 'error':
        lines.append("error: " + str(z3res.get('error')))
    try:
        with open(report_path, 'w', encoding='utf-8') as f:
            f.write("\n".join(lines) + "\n")
        logger.info("smt_consistency: z3 status=%s (report at %s)", z3res.get('status'), report_path)
    except Exception:
        pass

    return json_path, len(results)

if __name__ == "__main__":
    path, n = run()
    print(f"Saved {n} requirements to {path}")
