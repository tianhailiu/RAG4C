"""Stage 06: SMT check of the aligned requirements and relations, in SI.

Every statement is asserted under a label: a requirement under its identifier, a
relation as ``R_<n>``, an uncertain merge (alignment by embedding) as ``MERGE:``.

- The unconditional statements are checked alone, and then together with each
  scenario. A condition that is a formula is a scenario in which it holds; its
  statements are otherwise implications.
- If a check is unsatisfiable, it is repeated without the uncertain merges:
  still unsatisfiable means the conflict is certain, otherwise conditional.
- If the unconditional statements conflict only because of uncertain merges, those
  merges are withdrawn and reported, so they do not repeat in every scenario.
- One minimal core is reported; minimality is verified by leaving out each label.

**Rates.** ``amount = rate * duration`` holds for the mean of the rate, not for its
value at any time. Each such law gets a mean of its own, and every linear
constraint that the rate takes part in also holds for the means (averaging keeps
linear constraints). The copy has the label of the constraint it comes from.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Callable, Dict, Iterable, Iterator, List, Optional, Set, Tuple

import z3

from ..utils.expr_parser import Arith, Compare, Expr, Logic, Name, Neg, Not, Num, names, walk
from .align import Observables, Systems, _phrase
from .dimensions import Dimensions, parse_unit, to_si
from .reading import Reading
from .relation_checks import ADDITIVE, RelationChecks

NONNEGATIVE = {parse_unit(u).dimension for u in ("kg", "m^3", "s")}

_LEADING = re.compile(r"^(with|in|during|when|while|at|if|for|under)\s+", re.IGNORECASE)
_ARTICLES = re.compile(r"\b(the|a|an)\b\s*", re.IGNORECASE)


def scenario_name(when: str) -> str:
    """``With the payload on board`` -> ``payload_on_board``."""
    t = _ARTICLES.sub("", _LEADING.sub("", when.strip().rstrip(",.;")))
    return re.sub(r"\W+", "_", t.lower()).strip("_") or "scenario"


# ---------------------------------------------------------------- assertions

@dataclass
class Assertion:
    label: str
    formula: Expr
    kind: str  # requirement | relation | merge
    scenario: Optional[str] = None
    condition: Optional[Expr] = None
    means: List[Expr] = field(default_factory=list)  # copies for the means of rates
    source: str = ""

    def linear(self) -> Iterator[Expr]:
        """The linear comparisons that hold whenever the assertion applies."""
        if self.condition is None:
            for e in conjuncts(self.formula):
                if isinstance(e, Compare) and e.op != "!=" and _linear(e.left) and _linear(e.right):
                    yield e


def conjuncts(e: Expr) -> List[Expr]:
    return conjuncts(e.left) + conjuncts(e.right) if isinstance(e, Logic) and e.op == "AND" else [e]


def _linear(e: Expr) -> bool:
    if isinstance(e, (Num, Name)):
        return True
    if isinstance(e, Neg):
        return _linear(e.operand)
    if isinstance(e, Arith) and e.op in "+-":
        return _linear(e.left) and _linear(e.right)
    if isinstance(e, Arith) and e.op == "*":
        return _linear(e.left) and _linear(e.right) and not (names(e.left) and names(e.right))
    return isinstance(e, Arith) and e.op == "/" and _linear(e.left) and not names(e.right)


def rename(e: Expr, to: Callable[[str], str]) -> Expr:
    if isinstance(e, Name):
        return Name(to(e.id))
    if isinstance(e, (Neg, Not)):
        return type(e)(rename(e.operand, to))
    if isinstance(e, (Arith, Compare, Logic)):
        return type(e)(e.op, rename(e.left, to), rename(e.right, to))
    return e


@dataclass
class Problem:
    assertions: List[Assertion] = field(default_factory=list)
    scenarios: Dict[str, Tuple[str, Optional[Expr]]] = field(default_factory=dict)  # name -> (text, formula)
    nonnegative: Set[str] = field(default_factory=set)
    not_checked: Dict[str, str] = field(default_factory=dict)  # requirement or relation -> reason
    # What a "sat" does not cover: (scenario or None for every check, statement)
    gaps: List[Tuple[Optional[str], str]] = field(default_factory=list)
    issues: List[str] = field(default_factory=list)


def build(r: Reading, d: Dimensions, s: Systems, checks: RelationChecks, obs: Observables) -> Problem:
    out = Problem()

    # Records of one variable that share their name and their system's name are
    # one solver variable; the other joins of the alignment are MERGE assertions.
    system_name = {x.id: _phrase(x.name) for x in r.systems}
    records = {o.id: o for o in r.observables}
    solver_var: Dict[str, str] = {}
    for v in obs.variables:
        groups: Dict[Tuple[str, frozenset], List[str]] = {}
        for m in v.members:
            o = records[m]
            groups.setdefault((_phrase(o.name), frozenset(system_name[x] for x in o.owners)), []).append(m)
        for k, (_, members) in enumerate(sorted(groups.items(), key=lambda g: (g[0][0], sorted(g[0][1])))):
            name = v.id if len(groups) == 1 else f"{v.id}.{_phrase(records[members[0]].name).replace(' ', '_')}"
            while name in solver_var.values():
                name += "_"
            solver_var.update({m: name for m in members})
            if k:
                out.assertions.append(Assertion(f"MERGE:{first}={name}", Compare("=", Name(first), Name(name)),
                                                "merge", source="similar names and definitions"))
            else:
                first = name
    var_dim = {solver_var[o]: dim for o, dim in d.of.items()}
    out.nonnegative |= {v for v, dim in var_dim.items() if dim in NONNEGATIVE}

    def solver(e: Expr, bindings: Dict[str, str]) -> Expr:
        return rename(to_si(e), lambda n: solver_var[bindings[n]])

    for q in r.requirements:
        if q.then is None and not q.unreadable:
            continue  # no numerical constraint
        scenario = None if q.scenario is None else scenario_name(q.scenario)
        if scenario is not None:
            out.scenarios.setdefault(scenario, (q.scenario, None))
        unknown = sorted(n for e in (q.then, q.condition) if e is not None for n in names(e) if n not in q.bindings)
        if q.id in d.rejected or q.then is None or unknown:
            out.not_checked[q.id] = d.rejected.get(q.id) or ("no readable constraint" if q.then is None
                                                              else f"{', '.join(unknown)} unknown")
            out.gaps.append((scenario, q.id))
            continue
        condition = None if q.condition is None else solver(q.condition, q.bindings)
        if condition is not None:
            out.scenarios.setdefault(str(condition), (str(q.condition), condition))
        out.assertions.append(Assertion(q.id, solver(q.then, q.bindings), "requirement", scenario, condition,
                                        source=f"{q.file}: {q.evidence or ''}"))

    out.not_checked.update(checks.rejected)
    # A relation that the checks refute is no gap, one that they cannot judge is.
    out.gaps += [(None, x.id) for x in r.relations if x.id in checks.rejected and (
        x.expression is None or "unknown" in checks.rejected[x.id] or "no OBSERVABLE record" in checks.rejected[x.id])]
    out.gaps += [(None, i) for i in r.missing_numeric]
    rates: List[Tuple[str, str]] = []  # (label, rate) of the rate laws
    seen: Dict[str, str] = {}
    single_unit = len({x.unit_id for x in r.relations}) <= 1
    for c in checks.accepted:
        rel = c.relation
        label = rel.id.split(":", 1)[1] if single_unit else rel.id
        e = solver(c.expression, rel.bindings)
        if c.rate:
            amount, rate, duration = (solver_var[rel.bindings[n]] for n in c.rate)
            e = Compare("=", Name(amount), Arith("*", Name(mean(label, rate)), Name(duration)))
        key = str(e).replace(f"mean__{label}__", "mean__")
        if key in seen:
            out.issues.append(f"{rel.id}: the same relation as {seen[key]}")
            continue
        seen[key] = rel.id
        if c.rate:
            rates.append((label, rate))
        if c.form == "sum":
            out.nonnegative |= {v for v in names(e) if var_dim.get(v) in ADDITIVE}
        out.assertions.append(Assertion(label, e, "relation", source=f"{rel.origin}, {rel.file}: {rel.evidence or ''}"))

    _add_means(out, rates)
    return out


def mean(label: str, variable: str) -> str:
    return f"mean__{label}__{variable}"


def _add_means(p: Problem, rates: Iterable[Tuple[str, str]]) -> None:
    """Copy the linear constraints around each rate for the means of its law."""
    constraints = [(a, e) for a in p.assertions for e in a.linear()]
    for label, rate in rates:
        closure, size = {rate}, 0
        while len(closure) != size:
            size = len(closure)
            for _, e in constraints:
                if names(e) & closure:
                    closure |= names(e)
        for a, e in constraints:
            if names(e) and names(e) <= closure:
                a.means.append(rename(e, lambda n: mean(label, n)))
        p.nonnegative |= {mean(label, v) for v in closure & p.nonnegative}


# ---------------------------------------------------------------- Z3

_OPS = {"+": lambda a, b: a + b, "-": lambda a, b: a - b, "*": lambda a, b: a * b, "/": lambda a, b: a / b,
        "<": lambda a, b: a < b, "<=": lambda a, b: a <= b, ">": lambda a, b: a > b, ">=": lambda a, b: a >= b,
        "=": lambda a, b: a == b, "!=": lambda a, b: a != b}


def encode(e: Expr) -> z3.ExprRef:
    if isinstance(e, Num):
        return z3.RealVal(str(Fraction(e.value)))
    if isinstance(e, Name):
        return z3.Real(e.id)
    if isinstance(e, Neg):
        return -encode(e.operand)
    if isinstance(e, Not):
        return z3.Not(encode(e.operand))
    a, b = encode(e.left), encode(e.right)
    if isinstance(e, Logic):
        return {"AND": z3.And, "OR": z3.Or, "IMPLIES": z3.Implies, "IFF": lambda x, y: x == y}[e.op](a, b)
    return a ** b if e.op == "^" else _OPS[e.op](a, b)


@dataclass
class Check:
    scenario: Optional[str]  # None: the unconditional statements
    scenario_text: Optional[str]
    result: str  # sat | unsat | unknown | unreachable (the condition cannot occur)
    core: List[str] = field(default_factory=list)
    minimal: Optional[bool] = None  # verified
    certain: Optional[bool] = None  # False: depends on an uncertain merge
    witness: Dict[str, str] = field(default_factory=dict)
    gaps: List[str] = field(default_factory=list)  # statements that could not be checked

    @property
    def summary(self) -> str:
        if self.result == "unsat" and self.certain is not True:
            return "unsat (conditional)"
        return f"{self.result} (not fully checked)" if self.result == "sat" and self.gaps else self.result

    def to_dict(self) -> Dict[str, object]:
        d = {"scenario": self.scenario, "scenario_text": self.scenario_text, "result": self.result,
             "fully_checked": not self.gaps, "gaps": self.gaps}
        if self.result == "unsat":
            d |= {"certain": self.certain, "cores": [{"labels": self.core, "minimal": self.minimal}]}
        if self.result == "sat":
            d["witness"] = self.witness
        return d


class Checker:
    def __init__(self, p: Problem, timeout_ms: int = 60000):
        self.p, self.timeout_ms = p, timeout_ms
        self.withdrawn: List[Check] = []  # conditional conflicts of the unconditional statements
        self.dropped: Set[str] = set()  # labels of the merges in them

    def _solver(self, assertions: List[Assertion], given: Optional[Expr]) -> z3.Solver:
        s = z3.Solver()
        s.set("timeout", self.timeout_ms)
        exprs = [e for a in assertions for e in (a.formula, a.condition, *a.means) if e is not None]
        exprs += [given] if given is not None else []
        used = {n for e in exprs for n in names(e)}
        for v in sorted(used & self.p.nonnegative):
            s.add(z3.Real(v) >= 0)
        for e in exprs:
            for x in walk(e):
                if isinstance(x, Arith) and x.op == "/":
                    for n in names(x.right):
                        s.add(z3.Real(n) != 0)
        if given is not None:
            s.add(encode(given))
        for a in assertions:
            f = encode(a.formula)
            if a.condition is not None:
                f = z3.Implies(encode(a.condition), f)
            s.assert_and_track(z3.And(f, *[encode(m) for m in a.means]), a.label)
        return s

    def _core(self, assertions: List[Assertion], given: Optional[Expr], solver: z3.Solver) -> Tuple[List[str], bool]:
        """A core, reduced until no label can be left out; False if the solver could not decide that."""
        inside = {str(x) for x in solver.unsat_core()}
        core = [a for a in assertions if a.label in inside]
        verified = True
        for a in list(core):
            rest = [x for x in core if x is not a]
            s = self._solver(rest, given)
            result = s.check()
            if result == z3.unsat:
                core = rest
            elif result == z3.unknown:
                verified = False
        return sorted(a.label for a in core), verified

    def check(self, scenario: Optional[str]) -> Check:
        c = self._check(scenario)
        c.gaps = [what for where, what in self.p.gaps if where in (None, scenario)]
        return c

    def _check(self, scenario: Optional[str]) -> Check:
        text, given = self.p.scenarios[scenario] if scenario is not None else (None, None)
        active = [a for a in self.p.assertions if a.scenario in (None, scenario) and a.label not in self.dropped]
        if given is not None:
            others = [a for a in active if a.condition != given]
            if self._solver(others, given).check() == z3.unsat:
                return Check(scenario, text, "unreachable")
        s = self._solver(active, given)
        result = s.check()
        if result == z3.sat:
            model = s.model()
            return Check(scenario, text, "sat", witness={str(v): _value(model[v]) for v in sorted(
                model.decls(), key=str) if v.range() == z3.RealSort()})
        if result == z3.unknown:
            return Check(scenario, text, "unknown")
        sure = [a for a in active if a.kind != "merge"]
        if len(sure) == len(active):
            certain = True
        else:
            t = self._solver(sure, given)
            again = t.check()
            certain = {"unsat": True, "sat": False}.get(str(again))
            if certain:
                active, s = sure, t
        core, minimal = self._core(active, given, s)
        return Check(scenario, text, "unsat", core, minimal, certain)

    def run(self) -> List[Check]:
        while True:
            c = self.check(None)
            merges = {x for x in c.core if x.startswith("MERGE:")}
            if c.result != "unsat" or c.certain is not False or not merges:
                break
            self.withdrawn.append(c)
            self.dropped |= merges
        return [c] + [self.check(n) for n in self.p.scenarios]


def _value(v) -> str:
    if z3.is_rational_value(v):
        f = Fraction(v.numerator_as_long(), v.denominator_as_long())
        return f"{float(f):.10g}"
    return v.as_decimal(10) if z3.is_algebraic_value(v) else str(v)


# ---------------------------------------------------------------- report

def report(p: Problem, checks: List[Check], withdrawn: Iterable[Check] = ()) -> Dict[str, object]:
    return {"checks": [c.to_dict() for c in checks],
            "withdrawn_merges": [{"core": c.core, "merges": [x for x in c.core if x.startswith("MERGE:")]}
                                 for c in withdrawn],
            "labels": {a.label: {"kind": a.kind, "formula": str(a.formula), "source": a.source}
                       for a in p.assertions},
            "not_checked": p.not_checked, "issues": p.issues}


def render(p: Problem, checks: List[Check], withdrawn: Iterable[Check] = ()) -> str:
    by_label = {a.label: a for a in p.assertions}
    lines = []
    for c in checks:
        where = c.scenario_text or "all unconditional statements"
        lines.append(f"{where}: {c.result if c.result == 'unsat' else c.summary}" + ("" if c.result != "unsat" else {
            True: " (certain)", False: " (conditional: depends on an uncertain merge)",
            None: " (not decided whether it depends on an uncertain merge)"}[c.certain]))
        if c.minimal is False:
            lines.append("  core not verified minimal")
        for label in c.core:
            a = by_label[label]
            lines.append(f"  {label}: {a.formula}   [{a.source}]")
    for c in withdrawn:
        lines.append("withdrawn, because it contradicts unconditional statements:")
        lines += [f"  {label}: {by_label[label].formula}   [{by_label[label].source}]" for label in c.core]
    missing = [i for where, i in p.gaps if where is None and i not in p.not_checked]
    if missing:
        lines.append(f"not extracted, with a number in the text: {', '.join(missing)}")
    for what, why in p.not_checked.items():
        lines.append(f"not checked: {what}: {why}")
    return "\n".join(lines) + "\n"


def write_report(p: Problem, checks: List[Check], out_dir: Path, withdrawn: Iterable[Check] = ()) -> Path:
    out = Path(out_dir) / "08_smt"
    out.mkdir(parents=True, exist_ok=True)
    (out / "report.txt").write_text(render(p, checks, withdrawn), encoding="utf-8")
    path = out / "report.json"
    path.write_text(json.dumps(report(p, checks, withdrawn), indent=2, ensure_ascii=False), encoding="utf-8")
    return path
