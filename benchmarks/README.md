# Benchmarks

## Field benchmarks (manually checkable)

Three small specifications, one per field, each about the size of the
running example, so that every result can be checked by hand:

| Folder | Field | System | Statements | Conflicts (in scope + stretch) | Decoys |
|---|---|---|---|---|---|
| `drone_x4/` | aerospace (unmanned aircraft) | delivery quadcopter (the paper's running example, a copy of `input/`) | 9 | 2 + 0 | 1 |
| `automotive_ev_battery/` | automotive | traction battery pack of an electric vehicle | 14 | 2 + 1 | 2 |
| `medical_hospital_bed/` | medical | electrically adjustable hospital bed (IEC 60601-2-52) | 15 | 2 + 1 | 2 |

Each folder has `input/` (the documents, one file per document) and
`ground_truth.yaml`. Every input has a system description (`des.txt`) with
the parts list, a glossary (`gls.txt`) of the terms the documents use,
requirement documents of several disciplines, and a test report (`tst.txt`).
The documents are unambiguous (design note §10.1) and use the glossary's
terms; numbers come in mixed units (g/kg, Wh/kWh, Ah/mAh, kN, mm/s, min).

What the benchmarks contain:

- **Conflicts** that no single statement shows and that need implicit
  relations: composition of extensive quantities over the parts list
  (including carried loads named by a scope), aggregation of a stated total
  over identical parts, definitional relations of ISO 80000 in mean-value
  form (rotational frequency, electric current, speed), and unit conversion.
  Every conflict is scoped to a named scenario (a condition, a variant or a
  test), so Φ alone is satisfiable and each conflict is checked on its own.
- **Stretch conflicts** (`in_scope: false`), realistic but beyond the
  method as described in the paper: an aggregation two levels down the part
  tree (6 modules × 12 cells), and a test whose rate observable must be chosen
  by direction (lifting versus lowering speed of the same platform).
- **Decoys**: consistent statements that a checker which ignores units
  would report as conflicts (`naive` gives that reading).

Wording, structure and units deliberately differ from the running example
("comprises", "is made up of", "no further components", "supported by",
variants as conditions).

## Ground truth

`ground_truth.yaml`:

- `scenarios`: name → condition text as written;
- `expected`: verdict of Φ (`all`) and of Φ with each scenario;
- `conflicts`: per conflict the scenario, `in_scope`, one or more minimal
  `cores` (statement ids plus the implicit relations they need, named
  independently of the pipeline's labels), `needs` (the mechanisms the
  conflict requires) and the arithmetic;
- `decoys`: statements, trap, arithmetic, and the unit-unaware reading;
- `oracle`: every statement and implicit relation as a formula over SI
  values; statements under a condition carry their scenario.

`python scripts/check_benchmarks.py` checks the ground truth with Z3: the
oracle covers exactly the statement ids of the input; the verdicts are as
expected; every listed core is unsatisfiable and minimal; every decoy is
consistent and its unit-unaware reading is not (also run by
`tests/test_benchmarks.py`). `scripts/check_prompt_leak.py` includes the
inputs of these benchmarks, so the extraction prompt shares no phrase or
value with them.

## Evaluation protocol

1. Freeze the code and the prompt (a commit) before running on a benchmark;
   changes made after looking at results are reported separately, as error
   analysis, with a second run.
2. Run the pipeline several times per benchmark (LLM variance), with the
   benchmark's `des.txt` and `gls.txt` named in `alignment.system_descriptions`
   and `alignment.glossaries`.
3. Per scenario: a conflict counts as found if the scenario is unsat and a
   reported core's statement ids equal those of a listed core (implicit
   relations are compared by type). An unsat scenario without a matching core,
   or an unsat check where the ground truth says sat, is a false positive.
   A decoy is passed if no reported core contains all its statements.
4. Report in-scope and stretch conflicts separately.
5. Compared approaches (RQ3), all on the same benchmarks and scored the same
   way:
   - **RAG4C**, the earlier pipeline (tag `rag4c-baseline`), run from a git
     worktree with `scripts/run_rag4c_baseline.sh` and converted with
     `scripts/rag4c_to_report.py` (it checks all requirements once, without
     scenarios; `score_benchmark.py --lenient-global` also credits a global
     core that matches a conflict);
   - **RAG4C + units**: our pipeline with unit normalisation and the
     definitional relations derived from units, without the structural
     relations (`smt.exclude_relation_types: [compositional, aggregation]`;
     offline on our runs);
   - **LLM alone** (`scripts/llm_only.py`): one request with all documents
     of a benchmark (one message per document), three runs, the same chat
     model as our extraction, in two variants: `guided` (names units, parts
     and physical relations, and asks for each condition separately) and
     `plain` ("Is this specification consistent? If not, which statements
     conflict, and under which conditions?"); JSON output scored by
     `score_benchmark.py`;
   - **ours**: units and structure.
   Ablations of ours, offline on the same runs: without definitional
   relations, without unit conversion, without the glossary.

Threat to validity: these benchmarks were written by Claude in the same
working session in which the pipeline was developed, from the specification
above, so they may share blind spots with it. Mitigations: different wording
and units, stretch items, and a machine-checked ground truth. A stronger
check is a benchmark written independently (by another person, or by a
separate model session given only this specification and no access to the
code or prompt).

## Large synthesized benchmarks (planned)

A size ladder: the planted conflicts of each field benchmark embedded in
specifications of growing size (e.g. 50, 200, 1000 statements), padded with
consistent statements that the oracle also covers, so the ground truth stays
machine-checked. It tests whether accuracy holds as specifications grow,
for our approach and for the LLM alone.

## Industrial benchmark (later, scalability only)

A larger industrial specification is planned to measure run time, cost and
the size of the SMT problem, not correctness, because its results cannot be
checked by hand. It goes into its own folder with `input/` and a short
`README.md` (source, size, how it was prepared); no `ground_truth.yaml`.

## Earlier files

The flat files in this folder (`ds-*`, `gpt-5-6-sol-*`, `AI4CSM-*`,
`example.txt`, `results.*`) belong to the earlier pipeline and paper and are
kept for reference.
