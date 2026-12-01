"""Compared approach "LLM alone" (RQ3): the chat model reads all documents and judges consistency.

    python scripts/llm_only.py benchmarks/<name>/input <out_dir> [--runs N] [--prompt guided|plain]
                               [--config config.yaml] [--model NAME] [--per-file]

Two prompts: ``guided`` names what to take into account (units, the parts of
the system, physical relations) and how to check conditions (each separately,
with all unconditional statements); ``plain`` only asks whether the
specification is consistent and which statements conflict under which
condition. Comparing them shows how much the LLM depends on being told what
to look for.

One request per run: a system message, one user message per document (so the
documents arrive one by one, in one context), and the question. The model
answers in JSON; the answer is written in the shape of our stage 08 report
(``<run>/08_smt/report.json``), so that ``scripts/score_benchmark.py`` scores
both the same way. Runtime and token use go to ``<run>/00_llm_only.json``.

``--per-file`` simulates a short context, as for documents too large for one
request (our pipeline's extraction also reads one text unit per request):
first one request per document, each in a fresh context, in which the model
writes notes on that document alone (the same neutral note prompt for both
prompts); then one request with all the notes and the question. The notes
go to ``<run>/notes/<document>.txt``. Token use covers all requests.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from pathlib import Path
from typing import Dict, List

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from rag4c.pipeline.utils.token_costs import TokenCosts, format_cost_report  # noqa: E402

SYSTEM = "You are a requirements engineer who checks specifications for consistency."

QUESTION = """The messages above are the documents of one specification, one document per message.

Decide whether the numbered statements can all hold together. Take into account everything the
documents state or imply, including units of measurement, the parts the system consists of, and
physical relations between quantities.

Statements without a condition always hold. Some statements hold only under a condition (for
example a test, an operating mode, a variant, or a state). Check:
1. the statements without a condition on their own;
2. for each condition that occurs in the documents, separately: the statements under that
   condition together with all statements without a condition.

Answer with JSON only, in this form:
{
  "unconditional": {"consistent": true, "conflicting": [], "explanation": ""},
  "conditions": [
    {"condition": "<the condition exactly as written in the documents>",
     "consistent": false,
     "conflicting": ["<statement id>", "..."],
     "explanation": "<short reason with the numbers>"}
  ]
}
"conflicting" lists the identifiers of a smallest set of statements that cannot hold together
(empty if consistent). List every condition that occurs in the documents, consistent or not."""


NOTES = """Above is one document of a specification. You will not see this document again: later you
will answer questions about the whole specification from your notes on each of its documents.

Write notes on this document. Keep every numbered statement with its identifier, its numbers,
units and conditions exactly as written, and every other fact the document gives (for example
definitions, the parts of a system and how many there are, quantities and their values).

Answer with JSON only, in this form: {"notes": "<your notes>"}"""

NOTES_HEADER = ("The messages above are your notes on the documents of one specification, one message per "
                "document; you wrote each while reading that document alone.")

PLAIN = """The messages above are the documents of one specification, one document per message.

Is this specification consistent? If not, which statements conflict, and under which conditions?

Answer with JSON only, in this form:
{
  "consistent": false,
  "conflicts": [
    {"condition": "<the condition as written in the documents, or none>",
     "statements": ["<statement id>", "..."],
     "explanation": "<short reason>"}
  ]
}"""


def _client(cfg: Dict[str, object]):
    from openai import OpenAI

    api = cfg.get("api") or {}
    key = os.path.expandvars(str(api.get("chat_model_api_key") or "")) or os.getenv("OPENAI_API_KEY")
    if not key or key.startswith("$"):
        key = os.getenv("OPENAI_API_KEY")
    base = api.get("chat_model_api_base")
    return OpenAI(api_key=key, base_url=base) if base else OpenAI(api_key=key), str(api.get("chat_model_name"))


def _messages(input_dir: Path, question: str = QUESTION) -> List[Dict[str, str]]:
    msgs = [{"role": "system", "content": SYSTEM}]
    for f in sorted(input_dir.glob("*.txt")):
        msgs.append({"role": "user", "content": f"Document {f.name}:\n{f.read_text(encoding='utf-8').strip()}"})
    msgs.append({"role": "user", "content": question})
    return msgs


def _per_file(client, model: str, input_dir: Path, question: str, costs: TokenCosts, call_args,
              notes_dir: Path) -> str:
    """One request per document for notes, then the question over all notes."""
    notes_dir.mkdir(parents=True, exist_ok=True)
    final = [{"role": "system", "content": SYSTEM}]
    for f in sorted(input_dir.glob("*.txt")):
        raw = _ask(client, model, [
            {"role": "system", "content": SYSTEM},
            {"role": "user", "content": f"Document {f.name}:\n{f.read_text(encoding='utf-8').strip()}"},
            {"role": "user", "content": NOTES}], costs, call_args)
        try:
            notes = json.loads(raw).get("notes")
            notes = notes if isinstance(notes, str) else json.dumps(notes, ensure_ascii=False)
        except (json.JSONDecodeError, AttributeError):
            notes = raw
        (notes_dir / f.name).write_text(notes, encoding="utf-8")
        final.append({"role": "user", "content": f"Notes on document {f.name}:\n{notes.strip()}"})
    first, rest = question.split("\n", 1)
    assert first.startswith("The messages above are the documents")
    final.append({"role": "user", "content": NOTES_HEADER + "\n" + rest})
    return _ask(client, model, final, costs, call_args)


def _ask(client, model: str, messages, costs: TokenCosts, call_args: Dict[str, object] = None) -> str:
    kwargs = {"model": model, "messages": messages, "response_format": {"type": "json_object"},
              **(call_args or {})}
    try:
        resp = client.chat.completions.create(temperature=0, **kwargs)
    except Exception as err:  # some models accept only the default temperature
        if "temperature" not in str(err):
            raise
        resp = client.chat.completions.create(**kwargs)
    costs.record(f"openai/{resp.model or model}", resp.usage.model_dump() if resp.usage else None,
                 api_base=str(client.base_url))
    return resp.choices[0].message.content or ""


def _scenario_name(text: str) -> str:
    return re.sub(r"\W+", "_", text.lower()).strip("_") or "condition"


def plain_to_report(answer: Dict[str, object]) -> Dict[str, object]:
    """Plain answer: each conflict is an unsat check of its condition (or of Phi)."""
    by_condition: Dict[str, Dict[str, object]] = {}
    for c in answer.get("conflicts") or []:
        text = str(c.get("condition") or "none").strip()
        key = "" if text.lower() in ("none", "", "null") else text
        chk = by_condition.setdefault(key, {"scenario": _scenario_name(key) if key else None,
                                            "scenario_text": key or None, "result": "unsat", "cores": [],
                                            "explanation": []})
        chk["cores"].append({"labels": [str(i) for i in c.get("statements") or []]})
        chk["explanation"].append(c.get("explanation"))
    checks = list(by_condition.values())
    if "" not in by_condition:
        checks.insert(0, {"scenario": None, "scenario_text": None, "result": "sat", "cores": []})
    return {"checks": checks, "source": "llm_only plain"}


def to_report(answer: Dict[str, object]) -> Dict[str, object]:
    """The answer in the shape of 08_smt/report.json (checks with result and cores)."""
    def check(scenario, text, item):
        consistent = bool(item.get("consistent", True))
        ids = [str(i) for i in item.get("conflicting") or []]
        return {"scenario": scenario, "scenario_text": text, "result": "sat" if consistent else "unsat",
                "cores": [] if consistent else [{"labels": ids}],
                "explanation": item.get("explanation")}

    checks = [check(None, None, answer.get("unconditional") or {})]
    for c in answer.get("conditions") or []:
        text = str(c.get("condition") or "")
        checks.append(check(_scenario_name(text), text, c))
    return {"checks": checks, "source": "llm_only"}


def main(argv: List[str]) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input_dir", type=Path)
    ap.add_argument("out_dir", type=Path)
    ap.add_argument("--runs", type=int, default=1)
    ap.add_argument("--config", type=Path, default=ROOT / "config.yaml")
    ap.add_argument("--prompt", choices=["guided", "plain"], default="guided")
    ap.add_argument("--model", help="chat model instead of the configured one (e.g. a non-reasoning model)")
    ap.add_argument("--per-file", action="store_true",
                    help="short context: notes per document in separate requests, then the question over the notes")
    args = ap.parse_args(argv)
    cfg = yaml.safe_load(os.path.expandvars(args.config.read_text(encoding="utf-8")))
    client, model = _client(cfg)
    model = args.model or model
    # Extra API arguments of the configured model (api.chat_model_call_args), e.g. reasoning_effort.
    call_args = dict((cfg.get("api") or {}).get("chat_model_call_args") or {}) if not args.model else {}
    question = QUESTION if args.prompt == "guided" else PLAIN
    messages = _messages(args.input_dir, question)
    convert = to_report if args.prompt == "guided" else plain_to_report
    for i in range(1, args.runs + 1):
        run = args.out_dir / f"run{i}" if args.runs > 1 else args.out_dir
        (run / "08_smt").mkdir(parents=True, exist_ok=True)
        costs = TokenCosts()
        t0 = time.perf_counter()
        if args.per_file:
            raw = _per_file(client, model, args.input_dir, question, costs, call_args, run / "notes")
        else:
            raw = _ask(client, model, messages, costs, call_args)
        elapsed = time.perf_counter() - t0
        try:
            answer = json.loads(raw)
            report = convert(answer)
        except (json.JSONDecodeError, AttributeError) as err:
            answer, report = None, {"checks": [], "source": "llm_only", "error": f"no JSON answer: {err}"}
        (run / "08_smt" / "report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        (run / "llm_answer.txt").write_text(raw, encoding="utf-8")
        summary = costs.summary()
        (run / "00_llm_only.json").write_text(json.dumps(
            {"model": model, "call_args": call_args, "prompt": args.prompt,
             "context": "per-file notes" if args.per_file else "all documents", "duration_sec": round(elapsed, 3),
             "api_cost": summary}, indent=2, default=str),
            encoding="utf-8")
        verdicts = ", ".join(f"{c['scenario'] or 'all'}: {c['result']}" for c in report["checks"])
        print(f"=== {run}: {verdicts or report.get('error')} ({elapsed:.1f} s)")
        print(format_cost_report(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
