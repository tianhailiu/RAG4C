"""Build the size ladder benchmarks (benchmarks/ds_<n>) from the earlier ds files and the planted kit.

    python scripts/make_ladder.py [30 300 3000]

Sources, in benchmarks/ladder/:
- kit.yaml: the planted part (system description, glossary entries,
  statements with oracle formulas, conflicts, decoys), the same at every size;
- ds<n>.yaml: how the padding is adopted from evaluation/datasets/synthetic/
  ds-<n>.txt (oracle formulas or the rules that derive them, glossary).

Output, in benchmarks/ds_<n>/:
- input/: des.txt (system description), gls.txt (glossary), mrs.txt, ers.txt,
  srs.txt (padding with the kit statements interleaved, seeded) and tst.txt
  (the kit's tests); every statement is one line "ID: text";
- ground_truth.yaml: as for the field benchmarks (benchmarks/README.md), with
  the kit's keys replaced by the final ids; checked by check_benchmarks.py;
- mapping.csv: final id, origin (ds file id or kit key), whether the text was
  changed, original and final text, for review.
"""

from __future__ import annotations

import csv
import math
import random
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

import yaml

ROOT = Path(__file__).resolve().parent.parent
LADDER = ROOT / "benchmarks" / "ladder"
SEED = 20261130

SECTIONS = {
    "MRS": ("mrs.txt", "Mechanical Requirements Specification (MRS)"),
    "ERS": ("ers.txt", "Electronic Requirements Specification (ERS)"),
    "SRS": ("srs.txt", "Software Requirements Specification (SRS)"),
    "TST": ("tst.txt", "Test Report (TST)"),
}

_ID_LINE = re.compile(r"^\[?([A-Z]{3})-(\d+)\]?\s*(.*)$")


def read_source(path: Path) -> List[Tuple[str, str, str]]:
    """(section, original id, text) for each statement of a ds file, in order.

    Handles the three layouts: "MRS-001" then "Description: ...", "[MRS-001] ...",
    and "MRS-0001 ..."."""
    out: List[Tuple[str, str, str]] = []
    pending = None
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("==="):
            continue
        if pending and line.startswith("Description:"):
            out.append((pending[0], pending[1], line[len("Description:"):].strip()))
            pending = None
            continue
        m = _ID_LINE.match(line)
        if not m:
            raise ValueError(f"{path.name}: cannot read line {line!r}")
        sec, sid, text = m.group(1), f"{m.group(1)}-{m.group(2)}", m.group(3).strip()
        if text:
            out.append((sec, sid, text))
        else:
            pending = (sec, sid)
    return out


def padding_ds30(spec: Dict[str, object]) -> Tuple[List[Dict[str, str]], Dict[str, str], Dict[str, str]]:
    rows = []
    for sec, sid, text in read_source(ROOT / spec["source"]):
        rows.append({"origin": f"ds-30:{sid}", "section": sec, "original": text, "text": text,
                     "oracle": spec["oracle"][sid]})
    return rows, dict(spec["glossary"]), {}


_BOUND = re.compile(r"^The (?P<term>.+?) shall (?P<op>be at most|be at least|be smaller than|be greater than|"
                    r"be less than|be no more than|be not exceed) (?P<num>-?[\d.]+) ?(?P<unit>\S*)\.$")
# phrase as written -> (oracle operator, side, phrase in the adapted text)
_OPS = {
    "be at most": ("<=", "upper", "be at most"),
    "be no more than": ("<=", "upper", "be no more than"),
    "be not exceed": ("<=", "upper", "not exceed"),
    "be smaller than": ("<", "upper", "be smaller than"),
    "be less than": ("<", "upper", "be less than"),
    "be at least": (">=", "lower", "be at least"),
    "be greater than": (">", "lower", "be greater than"),
}


def _decimals(num: str) -> int:
    return len(num.split(".")[1].rstrip("0")) if "." in num else 0


def _fmt(x: float, d: int) -> str:
    """x with at most d decimals, without trailing zeros."""
    s = f"{x:.{d}f}" if d else str(int(round(x)))
    return s.rstrip("0").rstrip(".") if "." in s else s


def _slug(term: str) -> str:
    return re.sub(r"\W+", "_", term.lower()).strip("_")


def _split(bounds: List[Tuple[str, float]], cap: float = None) -> float:
    """The split value v that keeps the most bounds (lower < v < upper), nearest the median on ties."""
    vals = sorted({v for _, v in bounds})
    cands = [vals[0] * 0.9 if vals[0] > 0 else vals[0] - 1, vals[-1] * 1.1 if vals[-1] > 0 else vals[-1] + 1]
    cands += [(a + b) / 2 for a, b in zip(vals, vals[1:])]
    if cap is not None:
        cands = [c for c in cands if c < cap] or [cap * 0.9]
    median = vals[len(vals) // 2]

    def kept(c):
        return sum(1 for side, v in bounds if (cap is None or v <= cap)
                   and ((side == "lower" and v < c) or (side == "upper" and v > c)))
    return max(cands, key=lambda c: (kept(c), -abs(c - median)))


def _redraw(side: str, v: float, d: int, rng: random.Random, cap: float = None) -> str:
    for digits in range(d, d + 5):
        for _ in range(50):
            x = v * (rng.uniform(0.85, 0.98) if side == "lower" else rng.uniform(1.02, 1.15))
            if cap is not None and side == "upper":
                x = min(x, cap)
            s = _fmt(x, digits)
            y = float(s)
            if (side == "lower" and y < v) or (side == "upper" and y > v and (cap is None or y <= cap)):
                return s
    raise ValueError(f"cannot redraw a {side} bound around {v}")


def _display(term: str) -> str:
    return term if term[:2].isupper() else term[0].upper() + term[1:]


def padding_parsed(spec: Dict[str, object], n: int) -> Tuple[List[Dict[str, str]], Dict[str, str], Dict[str, str]]:
    """Padding from a ds file of single bounds ("The X shall be at most N unit."): synonyms
    rewritten to the canonical term, units fixed where the table says so, contradicting
    numbers scaled and redrawn around a split value (see benchmarks/ladder/ds300.yaml
    and ds3000.yaml)."""
    terms: Dict[str, Dict[str, object]] = spec["terms"]
    units = {u: str(f) for u, f in spec["units"].items()}
    canon = {}
    for t, info in terms.items():
        for name in [t] + list((info or {}).get("synonyms") or []):
            canon[name] = t
    rows: List[Dict[str, str]] = []
    for sec, sid, text in read_source(ROOT / spec["source"]):
        m = _BOUND.match(text)
        if not m:
            raise ValueError(f"{sid}: cannot read {text!r}")
        if m["term"] not in canon:
            raise ValueError(f"{sid}: term {m['term']!r} not in the table")
        t = canon[m["term"]]
        info = terms[t] or {}
        unit = str(info.get("unit", m["unit"]))
        op, side, phrase = _OPS[m["op"]]
        rows.append({"origin": f"ds-{n}:{sid}", "section": sec, "original": text, "term": t,
                     "unit": unit, "op": op, "side": side, "phrase": phrase, "num": m["num"],
                     "changes": [c for c, hit in (("term", t != m["term"]), ("unit", unit != m["unit"]),
                                                  ("grammar", phrase != m["op"])) if hit]})
    rng = random.Random(SEED + n)
    integers: List[str] = []
    by_term: Dict[str, List[Dict[str, str]]] = {}
    for r in rows:
        by_term.setdefault(r["term"], []).append(r)
    for t, rs in by_term.items():
        info = terms[t] or {}
        if len({units[r["unit"]] for r in rs}) != 1:
            raise ValueError(f"{t}: units with different factors {sorted({r['unit'] for r in rs})}")
        cap = None if info.get("max") is None else float(info["max"])
        scale = float(info.get("scale", 1))
        vals = [float(r["num"]) * scale for r in rs]
        if "decimals" in info:
            dec = int(info["decimals"])
        elif scale != 1:
            mid = sorted(vals)[len(vals) // 2]
            dec = max(0, 2 - math.floor(math.log10(mid))) if mid > 0 else 2
        else:
            dec = max(_decimals(r["num"]) for r in rs)
        vals = [round(x, dec) for x in vals]
        integer = dec == 0 and rs[0]["unit"] in ("", "bit")
        if integer:
            integers.append(t)
        # The split (or the table's target) in the unit as written: one unit (factor) per term, so
        # the order is the SI order. The target is a realistic design value; with targets the
        # padding has one plausible vehicle as witness, so relations between quantities hold.
        v = float(info["target"]) if "target" in info else _split([(r["side"], x) for r, x in zip(rs, vals)], cap)
        for r, x in zip(rs, vals):
            ok = {">": x < v, ">=": x <= v, "<": x > v, "<=": x >= v}[r["op"]] and (cap is None or x <= cap)
            if ok:
                num = _fmt(x, dec)
                if scale != 1:
                    r["changes"].append("scale")
                elif num != r["num"]:
                    r["changes"].append("format")
            else:
                if integer:
                    step = rng.randint(1, max(1, int(v) // 5))
                    num = str(int(v) - step if r["side"] == "lower" else int(v) + step)
                else:
                    num = _redraw(r["side"], v, dec, rng, cap)
                r["changes"].append("scale number" if scale != 1 else "number")
            unit = f" {r['unit']}" if r["unit"] else ""
            owner = f" of the {info['owner']}" if info.get("owner") else ""
            r["text"] = f"The {t}{owner} shall {r['phrase']} {num}{unit}."
            if owner and "owner" not in r["changes"]:
                r["changes"].append("owner")
            r["oracle"] = f"p_{_slug(t)} {r['op']} {num} {units[r['unit']]}"
    glossary = {_display(t): str((info or {})["definition"]) for t, info in terms.items()}
    glossary.update({str(k): str(v) for k, v in (spec.get("objects") or {}).items()})
    implicit = {f"PAD-int-{_slug(t)}": f"IsInt(p_{_slug(t)})" for t in sorted(integers)}
    implicit.update({f"PAD-rel-{i}": str(f) for i, f in enumerate(spec.get("relations") or [], 1)})
    return rows, glossary, implicit


def interleave(padding: List[Dict[str, str]], kit: List[Dict[str, object]], width: int,
               rng: random.Random) -> Tuple[Dict[str, List[Dict[str, str]]], Dict[str, str]]:
    """Statements per section with final ids; kit key -> final id."""
    by_sec: Dict[str, List[Dict[str, str]]] = {s: [] for s in SECTIONS}
    for row in padding:
        by_sec[row["section"]].append(row)
    for k in kit:
        rows = by_sec[k["section"]]
        rows.insert(rng.randint(0, len(rows)), {"origin": f"kit:{k['key']}", "section": k["section"],
                                                "original": "", "text": k["text"], "oracle": k["oracle"],
                                                "scenario": k.get("scenario"), "key": k["key"]})
    ids: Dict[str, str] = {}
    for sec, rows in by_sec.items():
        for i, row in enumerate(rows, 1):
            row["id"] = f"{sec}-{i:0{width}d}"
            if "key" in row:
                ids[row["key"]] = row["id"]
    return by_sec, ids


def build(n: int) -> Path:
    kit = yaml.safe_load((LADDER / "kit.yaml").read_text(encoding="utf-8"))
    spec = yaml.safe_load((LADDER / f"ds{n}.yaml").read_text(encoding="utf-8"))
    padding, glossary, pad_implicit = padding_ds30(spec) if n == 30 else padding_parsed(spec, n)
    clash = set(k.lower() for k in glossary) & set(k.lower() for k in kit["glossary"])
    if clash:
        raise ValueError(f"glossary terms in both kit and padding: {sorted(clash)}")
    glossary.update(kit["glossary"])

    rng = random.Random(SEED + n)
    by_sec, ids = interleave(padding, kit["statements"], int(spec["id_width"]), rng)

    out = ROOT / "benchmarks" / f"ds_{n}"
    (out / "input").mkdir(parents=True, exist_ok=True)
    (out / "input" / "des.txt").write_text(
        f"=== System Description (SD) ===\n{kit['system_description'].strip()}\n", encoding="utf-8")
    gls = "\n".join(f"{t}: {d}" for t, d in sorted(glossary.items(), key=lambda x: x[0].lower()))
    (out / "input" / "gls.txt").write_text(f"=== Glossary (GLS) ===\n{gls}\n", encoding="utf-8")
    for sec, rows in by_sec.items():
        name, title = SECTIONS[sec]
        body = "\n".join(f"{r['id']}: {r['text']}" for r in rows)
        (out / "input" / name).write_text(f"=== {title} ===\n{body}\n", encoding="utf-8")

    def ren(keys: List[str]) -> List[str]:
        return [ids[k] for k in keys]

    conflicts = []
    for c in kit["conflicts"]:
        c = dict(c)
        c["cores"] = [{**core, "statements": ren(core["statements"])} for core in c["cores"]]
        conflicts.append(c)
    decoys = [{**d, "statements": ren(d["statements"])} for d in kit["decoys"]]
    statements: Dict[str, object] = {}
    rows = [r for sec in SECTIONS for r in by_sec[sec]]
    for r in rows:
        statements[r["id"]] = {"formula": r["oracle"], "scenario": r["scenario"]} if r.get("scenario") else r["oracle"]
    gt = {
        "benchmark": f"ds_{n}",
        "field": "automotive",
        "source": f"{spec['source']} (padding, adapted: benchmarks/ladder/ds{n}.yaml) and benchmarks/ladder/kit.yaml",
        "system_description": "des.txt",
        "glossary": "gls.txt",
        "statements": len(rows),
        "scenarios": kit["scenarios"],
        "expected": kit["expected"],
        "conflicts": conflicts,
        "decoys": decoys,
        # PAD-*: whole numbers and relations between padding quantities (benchmarks/ladder/ds<n>.yaml).
        "oracle": {"statements": statements, "implicit": {**kit["implicit"], **pad_implicit}},
    }
    header = (f"# Ground truth of benchmarks/ds_{n}, generated by scripts/make_ladder.py; do not edit.\n"
              "# Format: benchmarks/README.md. Checked by scripts/check_benchmarks.py.\n")
    (out / "ground_truth.yaml").write_text(
        header + yaml.safe_dump(gt, sort_keys=False, allow_unicode=True, width=120), encoding="utf-8")
    with (out / "mapping.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "origin", "changes", "original", "text"])
        for r in rows:
            changed = "planted" if r["origin"].startswith("kit:") else (" ".join(r.get("changes") or []) or "no")
            w.writerow([r["id"], r["origin"], changed, r["original"], r["text"]])
    return out


def main(argv: List[str]) -> int:
    for n in [int(a) for a in argv] or [30]:
        out = build(n)
        print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
