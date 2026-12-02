"""Parser for the formulas written by the extraction prompt.

Syntax (see ``prompts/extract_graph_implicit.txt``, section "Formulas"):

- operands: names (``airframe_mass``, ``TWR``, ``ENDURANCE``), numbers
  (``2``, ``0.85``, ``1e3``, ``3,060``) and numbers with a unit as written
  (``1000[g]``, ``9.81[m/s^2]``, ``12[N·m]``);
- logical operators ``AND``, ``OR``, ``NOT``, ``IMPLIES``, ``IFF``;
- comparisons ``<``, ``<=``, ``>``, ``>=``, ``=``, ``!=``;
- arithmetic ``+``, ``-``, ``*``, ``/``, ``^``; parentheses.

The parser checks syntax and sorts only: a formula is either boolean
(comparisons and their logical combinations) or a term (arithmetic over
operands). It does not decide what a name denotes (observable, symbol or
enumeration value) and does not interpret units: graph reading and the unit
stage do that. Anything it cannot parse raises :class:`ParseError` with the
position; nothing is dropped or guessed.

Precedence, lowest first: ``IFF``, ``IMPLIES`` (right-associative), ``OR``,
``AND``, ``NOT``, comparison (not chained), ``+ -``, ``* /``, unary ``-``,
``^`` (right-associative).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterator, List, Optional, Set, Tuple, Union

BOOL = "bool"
TERM = "term"

LOGICAL = ("IFF", "IMPLIES", "OR", "AND")
COMPARISONS = ("<", "<=", ">", ">=", "=", "!=")
KEYWORDS = {"AND", "OR", "NOT", "IMPLIES", "IFF"}

# Accepted spellings that are normalised to the operators above.
_ALIASES = {"≤": "<=", "≥": ">=", "≠": "!=", "==": "=", "=>": "IMPLIES", "<=>": "IFF"}


class ParseError(ValueError):
    """A formula that does not follow the syntax."""

    def __init__(self, message: str, text: str, pos: int):
        self.message = message
        self.text = text
        self.pos = pos
        super().__init__(f"{message} at column {pos + 1}: {text[:pos]}⟨here⟩{text[pos:]}")


# ---------------------------------------------------------------- AST


@dataclass(frozen=True)
class Num:
    """A number, kept exactly as written; ``unit`` is the unit as written or None."""

    value: str
    unit: Optional[str] = None

    sort = TERM

    def __str__(self) -> str:
        return f"{self.value}[{self.unit}]" if self.unit is not None else self.value


@dataclass(frozen=True)
class Name:
    """A name; what it denotes is decided by graph reading."""

    id: str

    sort = TERM

    def __str__(self) -> str:
        return self.id


@dataclass(frozen=True)
class Neg:
    operand: "Expr"

    sort = TERM

    def __str__(self) -> str:
        return f"-{_wrap(self.operand, 'neg')}"


@dataclass(frozen=True)
class Arith:
    op: str  # + - * / ^
    left: "Expr"
    right: "Expr"

    sort = TERM

    def __str__(self) -> str:
        return f"{_wrap(self.left, self.op, 'l')} {self.op} {_wrap(self.right, self.op, 'r')}"


@dataclass(frozen=True)
class Compare:
    op: str  # < <= > >= = !=
    left: "Expr"
    right: "Expr"

    sort = BOOL

    def __str__(self) -> str:
        return f"{self.left} {self.op} {self.right}"


@dataclass(frozen=True)
class Not:
    operand: "Expr"

    sort = BOOL

    def __str__(self) -> str:
        return f"NOT {_wrap(self.operand, 'NOT')}"


@dataclass(frozen=True)
class Logic:
    op: str  # AND OR IMPLIES IFF
    left: "Expr"
    right: "Expr"

    sort = BOOL

    def __str__(self) -> str:
        return f"{_wrap(self.left, self.op, 'l')} {self.op} {_wrap(self.right, self.op, 'r')}"


Expr = Union[Num, Name, Neg, Arith, Compare, Not, Logic]

_PREC = {"IFF": 1, "IMPLIES": 2, "OR": 3, "AND": 4, "NOT": 5, "cmp": 6,
         "+": 7, "-": 7, "*": 8, "/": 8, "neg": 9, "^": 10, "atom": 11}
_RIGHT_ASSOC = {"IMPLIES", "^"}


def _prec(e: Expr) -> int:
    if isinstance(e, (Logic, Arith)):
        return _PREC[e.op]
    if isinstance(e, Not):
        return _PREC["NOT"]
    if isinstance(e, Compare):
        return _PREC["cmp"]
    if isinstance(e, Neg):
        return _PREC["neg"]
    return _PREC["atom"]


def _wrap(child: Expr, parent_op: str, side: str = "") -> str:
    """Parenthesise ``child`` only where needed to keep the same tree."""
    p, c = _PREC[parent_op], _prec(child)
    need = c < p or (c == p and (
        (side == "l" and parent_op in _RIGHT_ASSOC)
        or (side == "r" and parent_op not in _RIGHT_ASSOC)
    ))
    return f"({child})" if need else str(child)


def walk(e: Expr) -> Iterator[Expr]:
    """All nodes of ``e``, parents before children."""
    yield e
    for child in children(e):
        yield from walk(child)


def children(e: Expr) -> Tuple[Expr, ...]:
    if isinstance(e, (Arith, Compare, Logic)):
        return (e.left, e.right)
    if isinstance(e, (Neg, Not)):
        return (e.operand,)
    return ()


def names(e: Expr) -> Set[str]:
    return {n.id for n in walk(e) if isinstance(n, Name)}


def literals(e: Expr) -> List[Num]:
    return [n for n in walk(e) if isinstance(n, Num)]


def conjuncts(e: Expr) -> List[Expr]:
    """Top-level conjuncts of a boolean formula (``a AND b AND c`` gives three)."""
    if isinstance(e, Logic) and e.op == "AND":
        return conjuncts(e.left) + conjuncts(e.right)
    return [e]


# ---------------------------------------------------------------- lexer

_TOKEN = re.compile(
    r"""
    (?P<ws>\s+)
  | (?P<num>(?:\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+\.\d*|\.\d+|\d+)(?:[eE][+-]?\d+)?)
  | (?P<unit>\[[^\[\]]*\])
  | (?P<name>[^\W\d]\w*)
  | (?P<op><=>|<=|>=|!=|==|=>|[<>=≤≥≠+\-*/^()])
    """,
    re.VERBOSE,
)


@dataclass(frozen=True)
class _Tok:
    kind: str  # num unit name kw op end
    text: str
    pos: int


def _lex(text: str) -> List[_Tok]:
    toks: List[_Tok] = []
    pos = 0
    while pos < len(text):
        m = _TOKEN.match(text, pos)
        if not m:
            raise ParseError(f"unexpected character {text[pos]!r}", text, pos)
        kind = m.lastgroup
        tok = m.group()
        if kind == "ws":
            pass
        elif kind == "unit":
            if not toks or toks[-1].kind != "num" or toks[-1].pos + len(toks[-1].text) != m.start():
                raise ParseError("a unit in brackets must follow a number directly", text, m.start())
            unit = tok[1:-1].strip()
            if not unit:
                raise ParseError("empty unit", text, m.start())
            toks.append(_Tok("unit", unit, m.start()))
        elif kind == "name" and tok in KEYWORDS:
            toks.append(_Tok("kw", tok, m.start()))
        elif kind == "op":
            tok = _ALIASES.get(tok, tok)
            toks.append(_Tok("kw" if tok in KEYWORDS else "op", tok, m.start()))
        else:
            toks.append(_Tok(kind, tok, m.start()))
        pos = m.end()
    toks.append(_Tok("end", "", len(text)))
    return toks


# ---------------------------------------------------------------- parser


class _Parser:
    def __init__(self, text: str):
        self.text = text
        self.toks = _lex(text)
        self.i = 0

    @property
    def tok(self) -> _Tok:
        return self.toks[self.i]

    def take(self) -> _Tok:
        t = self.toks[self.i]
        self.i += 1
        return t

    def error(self, message: str, tok: Optional[_Tok] = None) -> ParseError:
        t = tok or self.tok
        return ParseError(message, self.text, t.pos)

    def expect_sort(self, e: Expr, sort: str, tok: _Tok, what: str) -> None:
        if e.sort != sort:
            want = "a comparison or logical formula" if sort == BOOL else "a number or arithmetic term"
            raise self.error(f"{what} needs {want}", tok)

    # formula := iff
    def parse(self) -> Expr:
        if self.tok.kind == "end":
            raise self.error("empty formula")
        e = self.iff()
        if self.tok.kind != "end":
            raise self.error(f"unexpected {self.tok.text!r}")
        return e

    def iff(self) -> Expr:
        start = self.tok
        left = self.implies()
        while self.tok.kind == "kw" and self.tok.text == "IFF":
            op = self.take()
            self.expect_sort(left, BOOL, start, "IFF")
            rstart = self.tok
            right = self.implies()
            self.expect_sort(right, BOOL, rstart, "IFF")
            left = Logic(op.text, left, right)
        return left

    def implies(self) -> Expr:
        start = self.tok
        left = self.disj()
        if self.tok.kind == "kw" and self.tok.text == "IMPLIES":
            self.take()
            self.expect_sort(left, BOOL, start, "IMPLIES")
            rstart = self.tok
            right = self.implies()  # right-associative
            self.expect_sort(right, BOOL, rstart, "IMPLIES")
            return Logic("IMPLIES", left, right)
        return left

    def _assoc_logic(self, op: str, sub) -> Expr:
        start = self.tok
        left = sub()
        while self.tok.kind == "kw" and self.tok.text == op:
            self.take()
            self.expect_sort(left, BOOL, start, op)
            rstart = self.tok
            right = sub()
            self.expect_sort(right, BOOL, rstart, op)
            left = Logic(op, left, right)
        return left

    def disj(self) -> Expr:
        return self._assoc_logic("OR", self.conj)

    def conj(self) -> Expr:
        return self._assoc_logic("AND", self.negation)

    def negation(self) -> Expr:
        if self.tok.kind == "kw" and self.tok.text == "NOT":
            self.take()
            start = self.tok
            operand = self.negation()
            self.expect_sort(operand, BOOL, start, "NOT")
            return Not(operand)
        return self.comparison()

    def comparison(self) -> Expr:
        start = self.tok
        left = self.additive()
        if self.tok.kind == "op" and self.tok.text in COMPARISONS:
            op = self.take()
            self.expect_sort(left, TERM, start, f"comparison {op.text!r}")
            rstart = self.tok
            right = self.additive()
            self.expect_sort(right, TERM, rstart, f"comparison {op.text!r}")
            if self.tok.kind == "op" and self.tok.text in COMPARISONS:
                raise self.error("chained comparison; write a <= x AND x <= b")
            return Compare(op.text, left, right)
        return left

    def additive(self) -> Expr:
        start = self.tok
        left = self.multiplicative()
        while self.tok.kind == "op" and self.tok.text in "+-":
            op = self.take()
            self.expect_sort(left, TERM, start, f"{op.text!r}")
            rstart = self.tok
            right = self.multiplicative()
            self.expect_sort(right, TERM, rstart, f"{op.text!r}")
            left = Arith(op.text, left, right)
        return left

    def multiplicative(self) -> Expr:
        start = self.tok
        left = self.unary()
        while self.tok.kind == "op" and self.tok.text in "*/":
            op = self.take()
            self.expect_sort(left, TERM, start, f"{op.text!r}")
            rstart = self.tok
            right = self.unary()
            self.expect_sort(right, TERM, rstart, f"{op.text!r}")
            left = Arith(op.text, left, right)
        return left

    def unary(self) -> Expr:
        if self.tok.kind == "op" and self.tok.text == "-":
            self.take()
            start = self.tok
            operand = self.unary()
            self.expect_sort(operand, TERM, start, "unary '-'")
            if isinstance(operand, Num):
                return Num("-" + operand.value, operand.unit)
            return Neg(operand)
        return self.power()

    def power(self) -> Expr:
        start = self.tok
        base = self.atom()
        if self.tok.kind == "op" and self.tok.text == "^":
            self.take()
            self.expect_sort(base, TERM, start, "'^'")
            rstart = self.tok
            exponent = self.unary()  # right-associative, allows 2^-1
            self.expect_sort(exponent, TERM, rstart, "'^'")
            return Arith("^", base, exponent)
        return base

    def atom(self) -> Expr:
        t = self.tok
        if t.kind == "num":
            self.take()
            value = t.text.replace(",", "")  # thousands separators
            if self.tok.kind == "unit":
                return Num(value, self.take().text)
            return Num(value)
        if t.kind == "name":
            self.take()
            return Name(t.text)
        if t.kind == "op" and t.text == "(":
            self.take()
            e = self.iff()
            if not (self.tok.kind == "op" and self.tok.text == ")"):
                raise self.error("missing ')'")
            self.take()
            return e
        if t.kind == "end":
            raise self.error("formula ends too early")
        raise self.error(f"unexpected {t.text!r}")


def parse_formula(text: str, sort: Optional[str] = None) -> Expr:
    """Parse ``text``; with ``sort`` given (BOOL or TERM), also check its sort."""
    p = _Parser(text or "")
    e = p.parse()
    if sort is not None and e.sort != sort:
        what = "a comparison or logical formula" if sort == BOOL else "a term"
        raise ParseError(f"expected {what}", p.text, 0)
    return e
