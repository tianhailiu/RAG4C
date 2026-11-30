# Task: neutral prompt + three general robustness fixes

**Progress (2026-11-30):** step 0 (old pipeline removed; commit by the user),
step 1 done (neutral prompt with a kiln example, leak check
`scripts/check_prompt_leak.py` + pytest; the cart draft leaked and was
replaced), step 4 done (closed kind list generated from the table, pattern /
head / glossary / embedding rules, table review; design note §6.2.1), step 5
partly (fixtures `x4_gls`, `x4_v3` instead of the cart-draft runs; synthetic
tests), step 6 done for the current input (`out/x4_closed_kinds`: 3/3 and
3/3). By the user's decision a glossary is now part of the input (§6.4a).
Open: step 2 (total never owned by X) and step 3 (head-match / relative
system mapping) — not needed on the current input, still general gaps (seen
with the cart-draft and kiln runs without glossary); §7.3 labels; step 7
documentation (§7, §8, §10).

Date: 2026-11-30. Context: design note §6.1.3 item 8 ("Status (2026-11-30)").
With the neutral prompt (Appendix A) conflict 1 was found 0/3 and conflict 2
2/3 (`out/x4_clean_prompt/run1..3`); with the leaky prompt both 3/3. Two of
the three causes are not LLM errors but brittleness of stages 04/05/07 against
legitimate wording. Goal: make the deterministic stages robust, with the
neutral prompt, **without tuning anything to the X4 benchmark**.

## Ground rules (apply to every step)

- No word, phrase or value from any benchmark (X4 inputs, synthetic ds-*,
  AI4CSM) in the prompt, in code rules, in `quantity_kinds.yaml` aliases, or
  in `definitional_relations.yaml`. Each rule must be stated in general terms
  and be justifiable without the running example (ISO 80000 / VIM, part–whole
  semantics, etc.).
- Add `scripts/check_prompt_leak.py`: extracts word n-grams (n = 1..4, minus a
  stop list of generic English and generic physics words) and all numbers
  with units from `input/`, `evaluation/datasets/`, and fails if any appears
  in `prompts/extract_graph.txt` or in the aliases of the two YAML files.
  Run it before every evaluation and in a pytest.
- New thresholds are fixed from first principles, marked `untuned` in the
  config and the design note; no threshold search on X4. A sensitivity sweep
  comes later on a separate benchmark.
- Every new default or inference is reported (flag in the stage output) and,
  where it changes the SMT problem, becomes a **named assertion** so that it
  shows up in unsat cores, like the existing ALIAS assertions.

## Step 0: housekeeping

Commit the current uncommitted work (`smt_check.py`, `runner.py`,
`tests/test_runner_new_stages.py`, design note) first, as its own commit.

## Step 1: neutral prompt

Replace `prompts/extract_graph.txt` with the neutral version from Appendix A
of the design note (verbatim, then fix only what step 4 below requires). Keep
the leaky version as `prompts/archive/extract_graph_leaky_2026-11-29.txt` for
the comparison table in the paper; it must not be referenced by any config.
Run the leak check.

## Step 2: fix (a) — a total over X is never owned by X

In `alignment.resolve_owners`: if an occurrence has `aggregation=total` and
`over=X`, any owner edge (stated or not) to X or to a part of X is
contradictory. Drop it, add the flag `owner edge to <X> contradicts total
over <X>; owner from aggregation`, and use the aggregation rule (the whole
that contains X). Precedence becomes: (1) stated edge not contradicting the
aggregation, (2) aggregation, (3) inferred, (4) root.

First check in `out/x4_clean_prompt/run*/raw_records.md` whether the failing
runs actually set `aggregation=total` and `over=propulsion_unit` on the total
thrust. If the LLM did not mark the aggregation at all, report that; then the
fix belongs in the prompt (generic wording: "a quantity described as the
total/sum over all parts of a kind is aggregation=total over that kind"), not
in a heuristic on the observable's name.

## Step 3: fix (b) — robust system mapping

In `alignment.align_systems` / `_by_similarity`, before the embedding rule add
a deterministic **head-match rule**: after normalisation (lower case,
underscores → spaces), if exactly one anchor name equals the system name with
leading modifiers removed (the anchor name is a suffix of the system name on
word boundaries, e.g. "<modifier> <anchor>"), map to that anchor
(rule `head`). Ambiguous (several anchors match) → no mapping by this rule.

Then make the embedding rule relative instead of absolute: accept the best
anchor if `best >= entity_floor` (untuned, 0.5) **and**
`best - second >= entity_margin_strict` (untuned, 0.15); keep the old
`best >= entity_similarity` as the high-confidence path. Mappings via the
relative path get confidence `medium`, and any SMT assertion that depends on
such a mapping (owner → composition / aggregation) carries the mapping as a
named assumption `MAP-<system>-<anchor>` so it appears in cores. Config keys
in `config.example.yaml` with comments; ablation switch to disable each rule.

## Step 4: fix (c) — kind words

1. Prompt: give a closed list of kind values, generated at run time from the
   kind names in `quantity_kinds.yaml` (not the aliases), plus `other:<free
   text>` for anything else. Generating it keeps prompt and table in sync.
   The leak check must still pass on the generated prompt.
2. `units.kind_candidates` fallback for a text not in the table: normalise
   (lemmatise plural, drop "count of"/"number of"/"amount of" style generic
   wrappers only if they are listed as generic patterns in the YAML, not
   hard-coded words from the benchmark), then embedding nearest kind name with
   a margin; if still ambiguous, leave `kind=None` and let the dimension and
   formula inference decide (existing `default_for_dimension`). Report
   `kind_source` as `table`, `pattern`, `embedding` or `dimension`.
3. Review `quantity_kinds.yaml`: every kind and alias must be justified by
   ISO 80000 / common engineering usage, not added because a run failed.
   Note in the design note which entries were added after inspecting X4 runs
   (e.g. "number of revolutions" as its own kind) and why they are general.

## Step 5: tests (offline, no API)

- Freeze `out/x4_clean_prompt/run1..3` raw outputs as fixtures
  `tests/fixtures/x4/clean_run1..3` (same mechanism as the existing ones).
- Unit tests for each fix with **synthetic non-drone examples** (e.g. a pump
  station: "total flow of all pumps", a "spare pump" mapping to "pump", a kind
  text not in the table). The X4 fixtures are regression tests only.
- On the three clean fixtures: report per fixture which conflicts are found
  and why not if missing. Do not edit code to make a specific fixture pass
  unless the change is one of the general rules above.
- All existing tests (incl. §7.4 variants) must still pass.

## Step 6: end-to-end runs with the neutral prompt

Three runs (`out/x4_neutral_fixed/run1..3`, ~$0.10 each). Report a table:
conflict 1 found, conflict 2 found, cores equal to §7.3 (yes/no, diff),
unmapped systems, flags. If a conflict is still missed, diagnose and write
the cause down; do not iterate on the prompt more than once, and any prompt
change must be generic and pass the leak check.

## Step 7: documentation

- Design note: update §6.1.3 item 8 status, §6.3/§6.4 (new rules), §6.2
  (kind fallback), §7, §8 (phases), §10.2/10.3 (limitations: rules found by
  inspecting failures on one benchmark; need validation on a second domain).
- Update `config.example.yaml` workflow steps and README to the new pipeline.
- Commit with a message summarising the fixes and the new results table.

Stop and ask before: changing §7.3 expected cores, deleting old stages, or
spending more than ~$1 on API calls.
