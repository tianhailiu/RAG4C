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
and requirement documents of several disciplines. Test results are statements of
the requirement document of the requirement they meet, under their condition, and
name the measured quantity with the words of that requirement (revision of
2026-12-02, below).
The documents are unambiguous (design note §10.1) and use the glossary's
terms; numbers come in mixed units (g/kg, Wh/kWh, Ah/mAh, kN, mm/s, min).

**Revision of 2026-12-02 (test statements).** Until then every benchmark had a test
report `tst.txt`. Its statements moved into a requirement document and got that
document's identifiers (drone TST-01 → PRS-04; automotive TST-01/02 → ECS-06/07;
medical TST-01/02 → ACT-04/05; cx_1 TST-01 → ELE-03, cx_2 → ELE-05, cx_3 TST-01..03 →
ELE-06..08; nasa_x38 TST-01..04 → FTP-292/293, SRS-305/306). Their conditions stay:
a condition lets a quantity take a different value in each test while a
requirement still applies in all of them, and removing it would make two tests of
one quantity contradict each other. Each now names the measured quantity with the
words of the requirement it meets, e.g. "In the lifting test, the **lifting speed
of the mattress platform** moved it 360 mm upwards in 20 s" (before: "the mattress
platform travelled 360 mm upwards in 20 s"). Numbers, scenarios, cores and decoys
are unchanged. The reason: the evaluation is about hidden constraints, not
alignment; with the old wording the LLM often named the test's quantity differently
(`load_test_server_rack_power`), and a strict alignment did not join it with the
requirement's. Made after seeing results, and to be reported.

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

`gold_raw.json` (field benchmarks): reviewed raw records (the format of a
run's `raw_records.json`) for the oracle-extraction setting:
`scripts/oracle_extraction.py benchmarks/<name> <run> --out <dir>` runs
stages 03–08 on them without API calls (design note §7.8).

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

## Size ladder (`ds_30/`, `ds_300/`, `ds_3000/`)

The earlier synthetic datasets `evaluation/datasets/synthetic/ds-30.txt`,
`ds-300.txt` and `ds-3000.txt` (vehicle requirements, MRS/ERS/SRS), adapted
as padding, with one planted part that is the same at every size, so that
size is the only thing that varies. Generated by `scripts/make_ladder.py`
from `ladder/` (do not edit the generated folders):

- `ladder/kit.yaml`, the planted part: a power front seat (system
  description, 12 glossary entries, 13 statements interleaved into the
  sections, seeded) with three in-scope conflicts (composition with a carried
  load, aggregation over four identical motors, a definitional power relation
  from a test) and two unit decoys. The seat shares no observable with the
  padding, so the conflicts do not depend on padding numbers.
- `ladder/ds30.yaml`: ds-30 as written (only the layout changes); it is
  consistent.
- `ladder/ds300.yaml`: each of the 30 synonym pairs rewritten to one term
  (we study implicit relations, not synonym grouping); contradicting bounds
  (random in the original) redrawn around the split value that keeps the most
  original bounds.
- `ladder/ds3000.yaml`: the original numbers are uniform in 1..2000 for
  every quantity and many units do not fit; per term a fitting unit, a scale
  into a plausible range and a realistic design value (target). The targets
  describe one plausible vehicle; bounds the target meets are kept, the others
  redrawn around it; counts and bit widths are whole numbers. Relations a
  reader may infer between padding quantities (cache hit + miss rate = 100 %,
  thread pool within the threads, availability from monthly downtime, ...)
  and integrality are in the oracle (`PAD-*`), so Z3 checks that the padding
  stays consistent under them. (Added after the LLM alone found such padding
  conflicts in the first version, `out/*_ds_3000_v1`.)

The padding follows the assumption of unambiguous documents (design note
§10.1), as the field benchmarks do: a statement whose term does not name the
owner of its quantity names it ("The response time of the software ..."),
with the same noun as the glossary definition; glossary definitions describe
quantities; owners have glossary entries; torque is written N·m. (Added after
the first ds_300 run, `out/*_ds_300_v1`: ownerless statements got guessed
owners that contradicted the glossary, and our alignment merged log storage
with memory usage and map update age with response time, so Φ was unsat.
ds_30 already named its owners.)

Each folder has `input/` (des, gls, mrs, ers, srs, tst), a generated
`ground_truth.yaml` (Φ alone and the decoy scenario are sat, the three
conflict scenarios unsat; the oracle covers every statement) and
`mapping.csv` (per statement: origin, kind of change, original and adapted
text) for review. Sizes: 43, 313 and 3013 statements; glossaries of 48, 59
and 332 entries.

## Industrial benchmark (later, scalability only)

A larger industrial specification is planned to measure run time, cost and
the size of the SMT problem, not correctness, because its results cannot be
checked by hand. It goes into its own folder with `input/` and a short
`README.md` (source, size, how it was prepared); no `ground_truth.yaml`.

## Earlier files

The flat files in this folder (`ds-*`, `gpt-5-6-sol-*`, `AI4CSM-*`,
`example.txt`, `results.*`) belong to the earlier pipeline and paper and are
kept for reference.
