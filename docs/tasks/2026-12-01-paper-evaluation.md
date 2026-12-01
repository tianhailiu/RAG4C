# Task: update the evaluation section of the paper (2026-12-01)

Update `\section{Evaluation}` in `paper/main.tex` (Setup, Results, Threats to
Validity) to the evaluation we actually ran. Replace the placeholders with
real numbers where we have them; keep `\tbd{}` where we do not. Do not
invent numbers, and do not claim experiments that were not run.

## Sources (read these first)

- `docs/design/units-and-implicit-relations.md`:
  - §7.5: field benchmarks, protocol, and the frozen-code first run;
  - §7.6: compared configurations and ablations, RQ1/RQ2 scores;
  - §7.8: oracle extraction;
  - §10.1: decisions and input assumptions;
  - §10.2: limitations.
- `benchmarks/README.md`: the benchmark format, the protocol and the compared approaches.
- `benchmarks/<name>/ground_truth.yaml` and `annotation.yaml`: conflicts, decoys, gold quantities.
- `out/tables.md`, produced by `python scripts/collect_results.py`: the RQ3 and RQ4 tables. Use only the columns `drone_x4`, `automotive_ev_battery` and `medical_hospital_bed`.
- `scripts/score_annotation.py`: RQ1/RQ2 scores. Run it on `out/fresh_<name>_g/run{1,2,3}` and on `out/oracle_<name>`.

## Scope decisions (from the author)

- **Benchmarks:** only the three field benchmarks: drone (`drone_x4`, the running example), automotive (`automotive_ev_battery`) and medical (`medical_hospital_bed`).
  - Do not mention the ds_30/ds_300/ds_3000 size ladder or the earlier 30-requirement drone benchmark.
  - The industrial benchmark comes later, for scalability only. Keep it as `\tbd{}` in one sentence, or drop it.
- **LLM alone:** set aside for now. Do not report its numbers. Leave RQ3's row out, or keep it as `\tbd{}` with a `\tianhaiToAll{}` note.
- **Logic-LM-style direct translation:** not implemented. Remove it from RQ3 and from the comparison list.
- **Wording:** call them "compared approaches", not "baselines". The compared approaches are:
  - **RAG4C,** the earlier pipeline: tag `rag4c-baseline`, run unchanged, three runs per benchmark;
  - **RAG4C + units:** our pipeline with unit normalisation and definitional relations, but without compositional and aggregation relations (offline, on our runs);
  - **ours.**
- **Ablations of ours (offline, on the same runs):**
  - without definitional relations;
  - without unit conversion;
  - without the glossary.
- **Oracle extraction (§7.8)** is the setting "with manually annotated relations" that the skeleton mentions: stages 03–08 on reviewed raw records. Its results are identical to the real runs, so the remaining errors are not extraction errors.
- **Unit variants:** we did not rerun unit variants with the LLM.
  - The decoys (consistent statements that a unit-unaware checker reports as conflicts) and the offline variants of §7.4 (1000 g ↔ 1 kg, 1.8 kgf ↔ 17.65 N: same verdicts) are what we have.
  - Rephrase RQ4's "stability across unit variants" accordingly: report stability across three runs only.
- **Positioning:** the contribution is relations inferred from units and system structure, checked formally (solver-checked minimal cores, a witness when consistent, exact SI arithmetic, provenance for each relation) and deterministically after extraction, under the input assumption: a glossary and unambiguous documents, one term per quantity.

## Facts for Setup

- **Benchmarks:**

  | benchmark | field | statements | gold quantities | conflicts in scope + stretch | decoys |
  |---|---|---|---|---|---|
  | drone | aerospace | 9 | 11 | 2 + 0 | 1 |
  | automotive (EV battery pack) | automotive | 14 | 13 | 2 + 1 | 2 |
  | medical (hospital bed) | medical | 15 | 16 | 2 + 1 | 2 |

  Each benchmark has:
  - a system description with a parts list;
  - a glossary;
  - requirement documents of several disciplines;
  - a test report;
  - mixed units.

  Every conflict is tied to a scenario (a condition, a variant or a test), so Φ alone is satisfiable. The ground truth is machine-checked with Z3 (`scripts/check_benchmarks.py`), and the gold annotations were reviewed by the author.
- **Protocol:**
  - the code and prompt were frozen at a commit before the runs;
  - three runs per benchmark;
  - fixes made after looking at results are reported separately, followed by fresh runs.
- **Metric:** a conflict counts as found only if its scenario is unsat and a reported core has the expected statement ids. Report false alarms (an unsat result where the ground truth says sat) and failed decoys.
- **RQ1/RQ2 scoring:**
  - B-cubed precision and recall of the quantity groups;
  - exact quantities;
  - kind and unit accuracy;
  - conditions, constraints and relations compared semantically with Z3.
- **Implementation:**
  - Python 3.12.16 (the paper says 3.14; fix it), GraphRAG 3.3.0, Pint 0.25.3, Z3 5.4.1;
  - chat model `gpt-6.2-sol`, embeddings `text-embedding-3-small`;
  - alignment distance threshold τ = 0.35, kind-embedding margin 0.05 (untuned).
  - Read other settings from `config.example.yaml`. Never open or print `config.yaml`: it contains an API key.

## Results to report

- **RQ3:** take the table from `out/tables.md` for the three field benchmarks. In short:
  - ours finds every in-scope conflict in every run (6/6, 6/6, 6/6), with no false alarm and every decoy passed;
  - on the stretch conflicts, ours finds automotive's 3/3 and medical's 0/3;
  - RAG4C finds 0 and raises a false alarm in every run, because it merges different quantities, even a force with a mass;
  - RAG4C + units finds only the test-report conflicts;
  - without unit conversion, Φ is unsat in every run;
  - without the glossary, the verdicts are the same on these benchmarks.
- **RQ1/RQ2** (the same in all runs, and in the oracle extraction):
  - drone and automotive are perfect;
  - medical: grouping precision 0.88, 12/16 quantities exact, TST-01's constraint wrong, the four stretch definitional relations missed.
  - Cause: upward and downward travel are merged by the embedding fallback, because the glossary has a single entry "Travel" for both; and the method does not choose the rate by direction.
- **RQ4:** take the RQ4 table from `out/tables.md`:
  - extraction takes 62–77 s per run, stages 03–08 take 0.5–1.7 s, and the cost is $0.10–0.14 per run;
  - the verdicts were identical across the three runs.
- **Threats to validity:**
  - the benchmarks were written by Claude in the same working session in which the pipeline was developed (`benchmarks/README.md`);
  - they are small, and an industrial benchmark is still open;
  - the results hold under the input assumption (§10.1);
  - the limitations of §10.2 apply.

## Constraints

- Change only the Evaluation section, plus anything elsewhere that directly contradicts it (for example the contribution list in the Introduction, if it promises a Logic-LM comparison). List those other changes for the author instead of making them silently.
- Keep the paper's style: British spelling, the macros (`\OurTool`, `\tbd`, `\qty`, `\unit`, `\cref`), and `\tianhaiToAll{}` for notes to the author.
- Mind the page limit (12 pages, SCITEPRESS). Prefer one compact RQ3 table and one combined RQ1/RQ2 table.
- Build with `make` in `paper/` and fix LaTeX errors.
- Do not commit. `paper/` is a separate git repository, and the author commits.
