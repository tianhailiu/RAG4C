"""Check that no benchmark wording leaks into the prompt or the YAML data.

Reports every word n-gram (n = 1..4) and every number with a unit that occurs
both in a benchmark text and in a checked target:

- benchmark texts: ``input/*.txt`` (or ``tests/fixtures/x4/input`` when
  ``input/`` is absent), ``evaluation/datasets/**/*.txt``, and the inputs of
  the field benchmarks ``benchmarks/*/input/*.txt`` (``drone_x4`` is a copy of
  ``input/``);
- targets: ``prompts/extract_graph_implicit.txt``, the aliases, ambiguous words and
  unit spellings of ``quantity_kinds.yaml``, and the names and kinds of
  ``definitional_relations.yaml`` (not their ``source`` citations).

Rules (no general-English frequency list is used, so single words are only
checked where every content word is specific):

- numbers with a unit, and decimals with three or more significant digits:
  reported against every benchmark;
- phrases of 3 or 4 words: reported against every benchmark unless they
  consist only of English function words (spaCy's stop words); a shared
  phrase of generic words is still evidence of copied wording;
- single words and word pairs: reported against the running example
  (``input/``) unless they consist only of stop words (function words plus
  ``scripts/leak_check_stopwords.txt``); against the other benchmarks, which
  are large and mostly ordinary English, they are listed with ``--verbose``
  for information only.

The stop words that suppressed a hit are listed with ``--verbose``, so that
the stop list stays reviewable. Reviewed hits go into
``scripts/leak_check_allow.txt`` with a reason.

Exit status 1 if an unreviewed hit remains.

    python scripts/check_prompt_leak.py [--prompt FILE] [--verbose]
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Set, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "src" / "rag4c" / "pipeline" / "data"
HERE = Path(__file__).resolve().parent

_WORD = re.compile(r"[a-z][a-z0-9]*|\d+(?:\.\d+)?")
# A number followed by a unit, in text ("9.81 m/s^2") or prompt notation ("9.81[m/s^2]").
_QUANTITY = re.compile(r"(?<![\w.])(\d+(?:\.\d+)?)\s*\[?\s*((?:[a-zA-Zµ°%]|·)[\w/^·*°%.-]*)\]?")
# A decimal with at least three significant digits is distinctive without a unit.
_DECIMAL = re.compile(r"(?<![\w.])(\d+\.\d+)(?![\w.])")


def words(text: str) -> List[str]:
    """Lower-case words; a number becomes the separator ``#`` (numbers are checked as quantities)."""
    return ["#" if t[0].isdigit() else t for t in _WORD.findall(text.lower().replace("_", " "))]


def ngrams(tokens: List[str], n: int) -> Set[str]:
    grams = (tokens[i:i + n] for i in range(len(tokens) - n + 1))
    return {" ".join(g) for g in grams if "#" not in g}


def quantities(text: str) -> Set[str]:
    out = {f"{v} {u.rstrip('.').lower()}" for v, u in _QUANTITY.findall(text)}
    out |= {d for d in _DECIMAL.findall(text) if len(d.replace(".", "").strip("0")) >= 3}
    return out


def function_words() -> Set[str]:
    from spacy.lang.en.stop_words import STOP_WORDS  # spaCy is a dependency of graphrag
    return set(STOP_WORDS)


def load_stopwords() -> Set[str]:
    stop = function_words()
    for line in (HERE / "leak_check_stopwords.txt").read_text(encoding="utf-8").splitlines():
        stop.update(line.split("#", 1)[0].split())
    return stop


def load_allowed() -> Dict[str, str]:
    allowed = {}
    for i, line in enumerate((HERE / "leak_check_allow.txt").read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        phrase, _, reason = line.partition("#")
        if not reason.strip():
            raise SystemExit(f"leak_check_allow.txt:{i}: no reason given for {phrase.strip()!r}")
        allowed[" ".join(phrase.lower().split())] = reason.strip()
    return allowed


def benchmark_texts(root: Path = ROOT) -> Tuple[Dict[str, str], Dict[str, str]]:
    """(running example, other benchmarks), each file name -> text."""
    inp = root / "input"
    if not any(inp.glob("*.txt")):
        inp = root / "tests" / "fixtures" / "x4" / "input"
    read = lambda fs: {str(f.relative_to(root)): f.read_text(encoding="utf-8", errors="ignore") for f in fs}
    others = sorted((root / "evaluation" / "datasets").rglob("*.txt"))
    others += sorted(f for f in (root / "benchmarks").glob("*/input/*.txt") if f.parent.parent.name != "drone_x4")
    return read(sorted(inp.glob("*.txt"))), read(others)


def filled_prompt(path: Path) -> str:
    """The prompt as GraphRAG gets it (RAG4C placeholders such as {kind_list} filled)."""
    from rag4c.pipeline.stages.graphrag_vectorizer import fill_prompt

    return fill_prompt(path.read_text(encoding="utf-8"))


def yaml_targets() -> Dict[str, str]:
    """Texts of the YAML data that an LLM run could have shaped: one entry per value."""
    out: Dict[str, str] = {}
    if not (DATA / "quantity_kinds.yaml").exists():  # the data of the rule-based stages
        return out
    qk = yaml.safe_load((DATA / "quantity_kinds.yaml").read_text(encoding="utf-8"))
    for kind, spec in (qk.get("kinds") or {}).items():
        for a in (spec or {}).get("aliases") or []:
            out[f"quantity_kinds.yaml kinds.{kind}.aliases: {a}"] = str(a)
    for word in qk.get("ambiguous") or {}:
        out[f"quantity_kinds.yaml ambiguous: {word}"] = str(word)
    for section in ("unit_aliases", "unit_kind_hints"):
        for unit in qk.get(section) or {}:
            out[f"quantity_kinds.yaml {section}: {unit}"] = str(unit)
    dr = yaml.safe_load((DATA / "definitional_relations.yaml").read_text(encoding="utf-8"))
    for rel in dr.get("relations") or []:
        for key, value in rel.items():
            if key != "source":
                out[f"definitional_relations.yaml {rel.get('id')}.{key}: {value}"] = str(value)
    return out


@dataclass
class Report:
    hits: Dict[Tuple[str, str], Set[str]] = field(default_factory=lambda: defaultdict(set))  # (target, gram) -> sources
    allowed: Dict[Tuple[str, str], str] = field(default_factory=dict)
    info: Dict[Tuple[str, str], Set[str]] = field(default_factory=lambda: defaultdict(set))  # words shared with large benchmarks
    suppressed: Dict[str, Set[str]] = field(default_factory=lambda: defaultdict(set))  # stop word -> grams

    @property
    def failures(self) -> Dict[Tuple[str, str], Set[str]]:
        return {k: v for k, v in self.hits.items() if k not in self.allowed}


def check(targets: Dict[str, str], example: Dict[str, str], others: Dict[str, str], max_n: int = 4) -> Report:
    function, stop = function_words(), load_stopwords()
    allowed = load_allowed()
    texts = {**example, **others}
    index = {name: ({n: ngrams(words(t), n) for n in range(1, max_n + 1)}, quantities(t)) for name, t in texts.items()}
    report = Report()

    def hit(target: str, g: str, sources: Set[str]) -> None:
        report.hits[(target, g)] |= sources
        if g in allowed:
            report.allowed[(target, g)] = allowed[g]

    for target, text in targets.items():
        tokens = words(text)
        for n in range(1, max_n + 1):
            for g in ngrams(tokens, n):
                sources = {name for name, (grams, _) in index.items() if g in grams[n]}
                if not sources:
                    continue
                ws = g.split()
                if n >= 3:
                    if not all(w in function for w in ws):
                        hit(target, g, sources)
                    continue
                if all(w in stop for w in ws):
                    for w in ws:
                        if w not in function:
                            report.suppressed[w].add(g)
                    continue
                in_example = sources & example.keys()
                if in_example:
                    hit(target, g, in_example)
                if sources - example.keys():
                    report.info[(target, g)] |= sources - example.keys()
        for q in quantities(text):
            sources = {name for name, (_, qs) in index.items() if q in qs}
            if sources:
                hit(target, q, sources)
    return report


def _maximal(grams: Iterable[str]) -> List[str]:
    """Drop n-grams contained in a longer reported n-gram."""
    grams = sorted(set(grams), key=lambda g: (-len(g.split()), g))
    kept: List[str] = []
    for g in grams:
        if not any(f" {g} " in f" {k} " for k in kept):
            kept.append(g)
    return kept


def render(report: Report, verbose: bool = False) -> str:
    lines: List[str] = []
    by_target: Dict[str, Dict[str, Set[str]]] = defaultdict(dict)
    for (target, g), sources in report.failures.items():
        by_target[target][g] = sources
    if by_target:
        lines.append("Unreviewed hits (word n-grams and numbers with units found in a benchmark):")
        for target in sorted(by_target):
            lines.append(f"  {target}")
            for g in _maximal(by_target[target]):
                srcs = sorted(by_target[target][g])
                more = f" (+{len(srcs) - 3} more)" if len(srcs) > 3 else ""
                lines.append(f"    {g!r}: {', '.join(srcs[:3])}{more}")
    else:
        lines.append("No unreviewed hits.")
    if report.allowed:
        lines.append(f"Allowed after review: {len(report.allowed)} hits")
    if verbose and report.info:
        lines.append("For information: single words and word pairs shared with the other benchmarks:")
        info: Dict[str, Set[str]] = defaultdict(set)
        for (target, g), sources in report.info.items():
            info[target].add(g)
        for target in sorted(info):
            lines.append(f"  {target}: {', '.join(sorted(info[target]))}")
    if verbose and report.suppressed:
        lines.append("Stop words (from leak_check_stopwords.txt) that suppressed hits:")
        lines.append("  " + ", ".join(f"{w} ({len(report.suppressed[w])})" for w in sorted(report.suppressed)))
    return "\n".join(lines)


def main(argv: List[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--prompt", type=Path, default=ROOT / "prompts" / "extract_graph_implicit.txt")
    ap.add_argument("--verbose", action="store_true", help="list the stop words that suppressed hits")
    args = ap.parse_args(argv)
    targets = {str(args.prompt.relative_to(ROOT)) if args.prompt.is_relative_to(ROOT) else str(args.prompt):
               filled_prompt(args.prompt)}
    targets.update(yaml_targets())
    report = check(targets, *benchmark_texts())
    print(render(report, args.verbose))
    return 1 if report.failures else 0


if __name__ == "__main__":
    sys.exit(main())
