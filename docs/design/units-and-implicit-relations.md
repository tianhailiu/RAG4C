# Design note: unit- and system-aware constraint construction

Status: draft for discussion, revised 2026-11-28.
Scope: the RAG4C pipeline (`src/rag4c/pipeline`) and the approach described in
`paper/main.tex` (ImpliCon). Existing benchmarks and evaluation scripts are out
of scope; new synthetic benchmarks and a real benchmark will follow.
Input for the running example: the split files in `input/` (`des.txt`,
`mrs.txt`, `ers.txt`, `prs.txt`, `sys.txt`, `fcs.txt`, `tst.txt`).

## 0. Terminology

This note, the code and the paper use **observable** for a property of the
system whose value the documents constrain, measure or define, as in RAG4C.

- A **numerical observable** is a quantity in the sense of the VIM: it has a
  dimension, and its values are numbers with units. Mass, thrust, rotational
  frequency, duration, number of revolutions and thrust-to-weight ratio are
  numerical observables.
- An **enumerated observable** takes named values (operating mode, test
  phase). Enumerated observables express scenarios and applicability
  conditions.
- An **observable occurrence** is one OBSERVABLE record extracted from one
  text unit; it covers every place where that text refers to the observable.
  Alignment maps occurrences to observables: α : Occ → Obs.
- "Quantity" is kept only in standard terms: *kind of quantity*, *extensive
  quantity*, *International System of Quantities*, *defining equation of a
  quantity*.

## 1. Purpose

The paper claims four capabilities that the implementation does not have yet:

1. dimension-aware alignment of observable occurrences,
2. deterministic unit normalisation to coherent SI,
3. relation construction (stated, compositional, definitional) with guards,
4. traceable SMT checking, where unsatisfiable cores name requirements and relations.

The central idea of this design is that units and the system structure are
used to *construct* constraints, not only to check them, in two places:

- **Alignment constraints.** Units (dimension, kind of quantity) and the system
  structure (owner, part–whole relations, multiplicity, aggregation) yield
  cannot-link and must-link constraints for grouping observable occurrences. This
  is what fixes synonym precision.
- **Relations for the solver.** The same information yields the implicit
  equations and inequalities (compositional and definitional relations) that
  are added to the SMT problem.

## 2. Current state and why it fails

### 2.1 What the pipeline does

| Stage | Code | Behaviour |
|---|---|---|
| Extraction | `prompts/extract_graph.txt`, `stages/graphrag_vectorizer.py` | GraphRAG with a custom prompt. Requirements become one formula string each. The prompt forbids units: "Requirement expressions MUST NOT contain units". |
| Observables | `stages/observables.py` | Observable entities (name, description) from the *merged and summarised* `entities.parquet`. Units only appear as free text ("Unit: kg."). |
| Synonyms | `stages/synonyms.py` | Regex for explicit synonym statements; agglomerative clustering of embeddings of "name + description" (cosine, average linkage, τ = 0.35); a post-merge step that attaches singletons to their best match if a TF-IDF score is ≥ 0.6, or if descriptions are similar (≥ 0.4) and the names share one token. |
| Ontology | `stages/ontology.py` | First member of each group becomes the representative. |
| SMT | `stages/smt_consistency.py` | Token-based translation; every synonym pair becomes an *unnamed* equality; Z3. |

### 2.2 Observed failures (earlier single-file run, `out/example/`)

- **Units are lost or converted invisibly.** The LLM converted some literals
  (1000 g → 1, 1.8 kgf → 17.65197) and left others (9000 rpm stayed 9000).
  Original units are not recorded and conversions are not checked.
- **Over-merging.** All five masses form one group; per-unit thrust, total
  thrust and thrust-to-weight ratio form another; rotational speed and
  revolution count a third. All 13 observables are distinct, so all 14 merged
  pairs are wrong. The post-merge heuristic alone already merges the masses
  and the thrusts.
- **Lossy formula translation.** `_emit_smt_for_requirement` splits only at the
  first logical operator. FCS-01 loses `TWR = T/(m*g)` and `TWR >= 2`; TST-01
  loses its whole consequent. Enum literals are declared `Real`.
- **Wrong conflict, invisible cause.** `unsat` with core {MRS-01, ERS-01},
  caused by the unnamed alias `battery_pack_mass = airframe_mass`.

### 2.3 Why dimensions alone are not enough

Of the 14 wrong pairs, only 3 have different dimensions. The other 11 differ
only by **owner** (airframe vs. battery vs. drone) or **aggregation** (per
propulsion unit vs. total). Alignment therefore has to be *dimension-aware and
structure-aware*. The paper's example in §3.3 ("take-off mass" vs. "maximum
take-off mass") has the same issue: both are masses; they differ by statistic.

### 2.4 What changes with multi-file input

Each file is now extracted separately, so the LLM no longer sees all documents
at once. Expected effects (to be confirmed by a run):

- *all-up weight* (FCS) and *take-off mass* (SYS) will get different names, so
  their alignment becomes a real cross-document task, as intended.
- *drone* (SYS, FCS) and *X4 delivery quadcopter* (SD) become separate
  entities. Entities need alignment too.
- Unit choices made by the LLM will differ per file, so the unit-unaware false
  positive described in the paper becomes realistic.
- GraphRAG merges entities with the same title and type across files and
  summarises their descriptions with an LLM (§6.1.1). This loses provenance
  and structured attributes, and conflates different observables that happen
  to get the same name.

## 3. Goals and non-goals

- **G1 Traceability.** Every constraint, alias and relation in the SMT problem
  has a name and points to source text.
- **G2 Deterministic units.** Units are parsed and converted by code (Pint),
  never by the LLM.
- **G3 Soundness of inferred relations.** Relations inferred without explicit
  text must never cause a false alarm on correct documents. When unsure,
  weaken (lower bound, fresh variable) or omit and report.
- **G4 Precision first in alignment.** Hard constraints block wrong merges;
  missed merges are reported for review.
- **G5 Offline testability.** Everything after LLM extraction runs on fixtures
  without API calls. This also gives the paper's "oracle extraction" setting.
- **G6 Ablations.** Each capability can be switched off to reproduce baselines.

Non-goals for now: temporal behaviour beyond scenario guards; differences of
affine quantities (°C); vector sums other than those stated in the text.

## 4. Architecture

```
inputs (*.txt)
  │
  ├─ 01 cleaning                          (unchanged)
  ├─ 02 knowledge graph (GraphRAG)        CHANGED: new prompt, raw snapshot, fewer workflows
  ├─ 03 graph reading                     NEW, deterministic → 03_structure.json, 03_occurrences.json, 03_statements.json
  ├─ 03r resolution (optional)            NEW, retrieval-augmented LLM, only for unresolved items
  ├─ 04 units and dimensions              NEW → 04_units.json
  ├─ 05 alignment (entities, observables) NEW → 05_alignment.json   (replaces synonyms/ontology)
  ├─ 06 normalisation to SI               NEW → 06_constraints.json
  ├─ 07 relation construction             NEW → 07_relations.json
  ├─ 08 SMT encoding and checking         REWRITE → 08_consistency/{problem.smt2, report.txt, report.json}
  └─ 09 visualisation                     (unchanged, reads the merged graph)
```

There is **one** LLM extraction pass: GraphRAG's `extract_graph`, with a new
prompt. Stages 03–08 are deterministic, except the embedding similarity in
05 and the optional 03r.

Who does what:

| Step | What happens | Done by | Output |
|---|---|---|---|
| 1 Preprocessing | one file per document; cleaning; system-description files named in the config | user (manual) and code | `01_cleaned/` |
| 2 Extraction | systems and their structure (CONTAINS, CARRIES, completeness); observables with attributes and owners; requirement constraints (`when`/`then`, units as written); formulas stated in any document (RELATION) | LLM, through GraphRAG and the prompt | raw graph |
| 3 Graph reading | parse attributes, formulas and evidence | code | `03_*.json` |
| 4 Units | dimension, kind and SI factor of every unit; dimension of unitless symbols inferred from formulas | code (Pint) | `04_units.json` |
| 5 Alignment | entities first, then observables; cannot-link and must-link constraints from units and structure; constrained clustering | code and embeddings | `05_alignment.json` (the "ontology") |
| 6 Normalisation | literals converted to SI | code (Pint) | `06_constraints.json` |
| 7 Relations | stated (bind formulas to observables), compositional (from structure), definitional (ISO library) | code | `07_relations.json` |
| 8 SMT | encode, check per scenario, cores and witness | code (Z3) | `08_consistency/` |
| 9 Diagram | system component diagram | code (PlantUML) | `09_visualization/` |

Relations (step 7) come after alignment because they are built over aligned
observables: the composition `m_to = m_af + …` needs to know which occurrences in
different files denote the airframe mass, the battery mass, and so on.

## 5. Data model

All records carry `provenance = {file, text_unit_id, evidence, span?}`. The
evidence is copied verbatim by the LLM; stage 03 locates it in the text unit to
get the span, and flags it if it cannot be found.

```text
Entity        id, name, definition, parts_complete (yes|no|unknown), provenance
Contains      whole, part, multiplicity (int | null), identical (yes|no|unknown), provenance
Carries       carrier, load, provenance

Occurrence    id, name, text_unit_id, term, kind_text, owner_edges [system, stated]
              (stage 03), owner (Entity id | null) and
              owner_source (stated | aggregation | inferred | root) (stage 05),
              statistic, aggregation, over, state, scope, symbol, unit_as_written,
              enum_type, definition, provenance
Requirement   id, file, modality (shall|fact|test), when (formula|null), when_text,
              then (formula), provenance
StatedRel     id, requirement?, expression, symbols {symbol → occurrence | constant},
              when, when_text, provenance
EnumType      name, values[], provenance

UnitInfo      unit text → pint unit, dimension ∈ Z^7, kind, exact SI factor, offset
Observable    id (group), members [Occurrence ids], owner group, kind, dimension, SI unit,
              qualifiers, confidence, flags
Relation      id, type (stated|compositional|definitional), expression over Observable ids,
              guard, provenance, assumptions
```

Formulas use the syntax of §6.1.3: numbers carry their unit as written,
`1000[g]`. Units are therefore never stripped from formulas and never need to
be re-attached.

## 6. Stage designs

### 6.1 Knowledge-graph extraction with GraphRAG (02) and graph reading (03)

#### 6.1.1 What GraphRAG does with the extraction output (GraphRAG 3.3)

From `graphrag/index/operations/extract_graph/` and `index/workflows/extract_graph.py`:

1. The input is split into text units (default 1200 tokens, overlap 100); each
   input file is a document, so a text unit never spans two files.
2. For each text unit, the prompt is filled with `prompt.format(input_text=…,
   entity_types=…)` and sent to the LLM.
3. The response is split at `##`; each record at `<|>`. Only two record types
   are parsed:
   - `"entity"` with ≥ 4 fields → `title` (uppercased), `type` (uppercased),
     `description`. Further fields are **ignored**.
   - `"relationship"` with ≥ 5 fields → `source`, `target`, `description`
     (field 3), `weight` (last field). Fields in between are **ignored**.
   - Any other record type is **silently dropped**.
4. `clean_str` removes control characters, including line breaks.
5. Entities are merged by `(title, type)` across all text units; relationships
   by `(source, target)`. Lists of descriptions are summarised by an LLM
   (`summarize_descriptions`). Relationships whose endpoints are not entities
   are dropped.
6. If `snapshots.raw_graph` is true, the records are also written *before*
   summarisation to `raw_entities.parquet` and `raw_relationships.parquet`.
   They are already grouped (entities by `(title, type)`, relationships by
   `(source, target)`), but each row keeps two aligned lists: `description`
   (one unsummarised description per record) and `text_unit_ids` (the text
   unit of each record). Exploding the two lists together gives back one
   record per text unit. Only the relationship weight is summed. Relationships
   whose endpoints are not entities are already dropped.

Consequences for the design:

- Structured attributes must be encoded in the **description field**, on one
  line.
- The prompt must not contain literal `{` or `}` other than the placeholders
  (`str.format`), so attributes use a `key=value ; …` syntax, not JSON.
- The pipeline must read the **raw** snapshot and explode its lists. The
  final `entities.parquet` has summarised descriptions, has lost the
  per-occurrence attributes, and has merged different observables that share
  a name.

#### 6.1.2 Changes to the GraphRAG configuration (`graphrag_vectorizer.py`)

| Setting | Now | New | Why |
|---|---|---|---|
| `snapshots.raw_graph` | false | **true** | per-text-unit records with provenance, before merging and summarising |
| prompt `extract_graph` | `prompts/extract_graph.txt` (units forbidden) | new prompt, Appendix A | structured attributes, units as written |
| workflows | … `extract_covariates`, `create_communities`, `create_community_reports` | drop `extract_covariates` and `create_community_reports`; keep `create_communities` only for diagnostics | covariates and community reports are never read by RAG4C and cost LLM calls |
| `extract_graph.entity_types` | config `observable` (a single string, inconsistent with the prompt) | `[SYSTEM, OBSERVABLE, REQUIREMENT, RELATION, ENUMTYPE]` | consistency with the prompt; the prompt lists the types itself |
| `max_gleanings` | 0 | 0 (try 1 later) | gleaning may improve recall but duplicates records |
| chunking | 1200 tokens / 100 overlap | unchanged for now | overlap can duplicate a requirement in two text units; stage 03 deduplicates by requirement id and flags disagreement. Long documents may later need chunking at requirement boundaries. |

The merged graph (`entities.parquet`, `relationships.parquet`) is still
produced and used for visualisation and for retrieval in 03r.

#### 6.1.3 The new prompt in brief

The full draft is in Appendix A. Its design:

| Record | Encodes | Main attributes |
|---|---|---|
| `SYSTEM` entity | systems, components, carried items (payload) | `definition`, `parts_complete` |
| `OBSERVABLE` entity | one record per distinct observable per text unit | `term`, `kind`, `statistic`, `aggregation`, `over`, `state`, `scope`, `symbol`, `unit_as_written`, `enum_type`, `definition` |
| `REQUIREMENT` entity | one record per numbered statement | `modality`, `when`, `when_text`, `then` |
| `RELATION` entity | a numerical relation stated as a formula or in words | `expression`, `symbols`, `when`, `when_text` |
| `ENUMTYPE` entity | values of an enumerated observable | `values` |
| `CONTAINS` relationship | whole → part | `multiplicity`, `identical` |
| `CARRIES` relationship | carrier → carried item | — |
| `HAS_OBSERVABLE` relationship | system → observable it is a property of | `stated` (yes: the text says so; no: inferred from context) |
| `COVERS` relationship | requirement → observable it constrains | — |
| `PRODUCES` / `CONSUMES` | system → signal or flow (kept for visualisation) | — |

Every record ends with `evidence=<verbatim text>`.

Main changes compared with the current prompt:

1. **Units are kept exactly as written**, inside formulas (`1000[g]`) and as
   `unit_as_written` on observables. The LLM never converts or computes.
2. **Systems become structured.** Multiplicity and "identical" go on
   CONTAINS, completeness on the whole (`parts_complete`), carried loads on
   CARRIES, and owners on HAS_OBSERVABLE. Before, these were free text or
   missing (the masses had no link to their system).
3. **Observables get a signature.** Kind, statistic, aggregation, state, scope
   and symbol are what alignment (§6.4) and relation construction (§6.6) need.
4. **Requirements separate condition and constraint** (`when`/`then`), and
   carry a modality. This enables scenario checks (§6.7). `modality=test`
   marks reported test results, whose scenario is assumed to happen.
5. **Stated relations get their own records** with a symbol table. The
   requirement's `then` contains only the constraint. The current prompt lets
   the LLM inline formulas and even aggregations (`total = 4 * pu`) into the
   requirement formula.
6. **Names come from the text's own wording.** The LLM must not rename
   observables to match terms it expects in other documents. Alignment is the
   pipeline's job, so that it is traceable and can be evaluated.
7. **Inferred owners are marked; nothing else is guessed.** The LLM may infer
   the owner of an observable from context when the text names the system but
   does not link it explicitly; the HAS_OBSERVABLE edge then carries
   `stated=no`. Conditions, multiplicities and completeness are left
   `none`/`unknown` when the text does not state them. Remaining defaults are
   applied by the pipeline and flagged (§6.3).
8. **The few-shot example comes from a different domain** (an electric cart),
   so it does not leak the drone benchmarks. **The key descriptions use
   neutral examples too** (pumps, heaters, `250[mm]`, `3.5[bar]`). An earlier
   draft illustrated the keys with the benchmark's own phrases and values
   ("maximum static thrust", "each propulsion unit", "including payload",
   *take-off*/*all-up* as states, `1.8[kgf]`, `9000[rpm]`, "2400
   revolutions") and listed *weight* as a kind; found on 2026-11-30. The
   neutral version (Appendix A) describes an ambiguous kind word generally
   ("load", "capacity"). The prompt must contain no word or value of any
   benchmark; check this with a grep before each evaluation.

   **Status (2026-11-30, updated): `prompts/extract_graph.txt` is the
   neutral version (Appendix A); the earlier version is kept as
   `prompts/archive/extract_graph_leaky_2026-11-29.txt` for the comparison and
   is referenced by no config.** `scripts/check_prompt_leak.py` (also a
   pytest) compares the prompt and the YAML data with the running example and
   with `evaluation/datasets/`: numbers with units and phrases of 3–4 words
   against every benchmark, single words and word pairs against the running
   example only (the other benchmarks are large and mostly ordinary English;
   no general-English frequency list is used). The first neutral draft still
   failed: its constant `g:9.81[m/s^2]` was FCS-01's, "no other components" was
   des.txt's wording, its cart example (battery, motors, a set of identical
   parts, a carried load) mirrored the quadcopter's structure, and "pump flow
   rate" came from a synthetic benchmark. The example was therefore moved to
   a kiln (a domain no benchmark touches), with the same teaching points; the
   prompt now has no unreviewed hits (generic requirement phrases such as
   "shall not exceed" are allow-listed with reasons in
   `scripts/leak_check_allow.txt`). The aliases of `quantity_kinds.yaml` had
   hits too (thrust, endurance, flight time, battery capacity, weight from
   X4; "number of cycles" from AI4CSM); the review of §6.2.1 removed or
   justified them, and the leak check now passes for the YAML data as well.
   The trial below used the first neutral draft (cart example). Trial, three
   runs each, same code:

   | prompt | conflict 1 found | conflict 2 found |
   |---|---|---|
   | earlier version (benchmark examples) | 3/3 | 3/3 |
   | neutral version (Appendix A) | 0/3 | 2/3 |

   Causes with the neutral version: (a) an owner edge *propulsion unit → total
   thrust* marked stated (2 runs), so the total belongs to one propulsion unit
   and `T = 4·T_pu` is skipped; (b) the system "selected battery pack" (2
   runs) maps to no anchor (similarity 0.67 to *battery pack*, below the
   untuned 0.80 threshold, next anchor 0.41), so the battery mass drops out of
   the composition; (c) the kind word "count of revolutions" (1 run) is not
   in the kind table, so no definitional relation. Weight was inferred as
   mass in all runs; the take-off mass / all-up weight merge was found in all
   runs. Candidate general fixes (not implemented): a total over X is never
   owned by X; relative-margin system mapping on name and definition;
   closed kind list in the prompt with an embedding fallback that leaves
   ambiguous words to the dimension inference.

   **Kiln prompt trial (2026-11-30), three runs, `out/x4_kiln_prompt/run1..3`
   ($0.23):**

   | run | conflict 1 | conflict 2 | cause of a miss |
   |---|---|---|---|
   | 1 | missed | missed | (b) "selected battery pack" maps to no anchor; (c) kind "count of revolutions" |
   | 2 | found, core as §7.3 | missed | (c) kind "count of revolutions" |
   | 3 | found, core as §7.3 | found, core as §7.3 | — |

   The total thrust has `aggregation=total, over=propulsion_unit` in all
   runs, with an owner edge to the drone (none to the propulsion unit this
   time). The hits depend on two kind aliases that were added after
   inspecting X4 runs: runs 2 and 3 write `kind=thrust` (alias of force) and
   run 3 writes `revolution count` (alias of number of revolutions). Re-run
   offline without these two aliases, runs 2 and 3 find neither conflict:
   without a dimension for the total thrust, FCS-01's formula no longer
   determines that the all-up weight is a mass, so both the aggregation and
   the mass composition drop out. This is the case for the kind-word fallback
   (task step 4); the aliases themselves go to the review of
   `quantity_kinds.yaml`. The re-run also exposed a crash in stage 07 when a
   total has no kind; it now skips the aggregation with an issue.

#### 6.1.4 Graph reading (03, deterministic)

1. Read `raw_entities.parquet`, `raw_relationships.parquet`,
   `text_units.parquet` and `documents.parquet`; explode the aligned
   `description` and `text_unit_ids` lists into one record per text unit, and
   map each record to its text unit and file.
2. Parse the `key=value ; …` attributes. The key `evidence` is last and takes
   the rest of the line. Unknown keys are kept; missing required keys and
   unparseable values are reported, not guessed.
3. Locate each evidence string in its text unit; record the span or flag it.
4. Build occurrences: an OBSERVABLE record plus the HAS_OBSERVABLE edges to it
   in the same text unit (`owner_edges`, with `stated`). Stage 03 does not
   choose the owner: rules 2 and 4 of §6.3 need the structure of other files,
   so alignment (05) applies the owner rules. Ids are `<file stem>:<name>`
   (`fcs:drone_all_up_weight`), with `#k` after the stem if a file has several
   text units. Closed vocabularies (statistic, aggregation, modality,
   parts_complete, identical, stated) are checked; `over` and `enum_type` must
   name a SYSTEM or ENUMTYPE of the same text unit.
5. Build the system structure from SYSTEM, CONTAINS and CARRIES records.
6. Parse `then`, `when` and `expression` with the grammar of §6.7. Symbols in
   formulas must resolve to OBSERVABLE names of the same text unit, to enum
   values, or to constants in the symbol table; otherwise report. Matching is
   case-insensitive, because GraphRAG uppercases titles but formulas keep the
   LLM's snake_case.
7. Deduplicate requirements that appear in two overlapping text units; if the
   two records disagree, keep both and flag. A requirement id in two files is
   flagged.
8. Check that an enumeration value compared with an enumerated observable
   (`test = ENDURANCE`) belongs to that observable's ENUMTYPE.

Outputs: `03_structure.json` (systems, contains, carries, enum types),
`03_occurrences.json`, and `03_statements.json` (requirements and stated
relations, each formula with its normalised text and the binding of every
name). Every record carries its provenance and its issues. Implemented in
`stages/graph_reading.py`; runner step `graph_reading`.

#### 6.1.5 Optional retrieval-augmented resolution (03r)

This is the only extra LLM step. It is bounded to items stage 03 cannot
resolve:

- an observable without an owner (none in the running example; it would be
  an *all-up weight* in a text that does not name the vehicle),
- a system name that matches no system-description entity,
- a symbol without a binding.

For each item, retrieve the top-k candidates from the merged graph (embedding
similarity over entity names and definitions, restricted to SYSTEM entities
from system-description files) and ask the LLM to choose one or answer
`none`, with evidence. The answer is stored with the item and shown in reports.

This step makes the "retrieval-augmented" claim concrete. It is not needed for
the running example: the structure rule (§6.3) resolves *drone*, and every
observable has a stated owner. Implement it after the deterministic pipeline
works.

### 6.2 Units and dimensions (04)

- Parse units with Pint into a dimension vector over the seven SI base
  dimensions and an exact SI factor (`Fraction` or `Decimal`). Pint knows
  `kgf` (9.80665 N) and `rpm`. Normalise spellings before parsing (`N·m` →
  `N*m`, `m/s^2` → `m/s**2`).
- **Kinds of quantity.** Dimensions cannot separate dimensionless observables
  (count, ratio, angle) or observables of equal dimension (torque vs. energy).
  A small table (`data/quantity_kinds.yaml`) maps units and `kind` texts to
  kinds: `rpm`, "rotational speed" → rotational frequency; "number of
  revolutions" → count; "ratio" → ratio; "weight" → ambiguous {mass, force}.
  Conversion happens only within a kind. For rotational frequency,
  9000 rpm = 150 s⁻¹, not 942.5 rad/s.
- **Dimension inference.** Each occurrence without a unit gets a dimension
  variable; each stated relation gives linear equations over Z⁷, solved by
  propagation. In FCS-01, TWR is a ratio, T a force (kind; total of a thrust
  given in kgf), g an acceleration, so dim(m) = dim(T) − dim(g) = M: the
  *all-up weight* is a mass. This also resolves the ambiguous kind "weight".
- Occurrences whose dimension stays unknown get no dimension constraint in
  alignment and are flagged.

Implementation notes (`stages/units.py`, `pipeline/data/quantity_kinds.yaml`):

- Pint runs with `non_int_type=Fraction`, so factors are exact (g = 1/1000,
  kgf = 196133/20000, km/h = 5/18). Offsets are kept (°C: factor 1, offset
  273.15); `si = factor·value + offset`.
- Pint defines `rpm` as 2π rad/min. The kind table rewrites `rpm` to `1/min`
  before Pint sees it, with the kind *rotational frequency*, so that one
  revolution counts as 1 (ISO 80000-3) and 9000 rpm = 150 s⁻¹. Angular
  velocity (rad/s) is a different kind and is never converted to it.
- `Nm` is nanometre in Pint, not newton metre; it is not rewritten. Under the
  unambiguity assumption (§10.1) documents write `N·m` or `N*m`.
- Sources are recorded per occurrence: `dimension_source` is `unit`, `kind`,
  or `inferred from <statement> <part>`; `kind_source` says whether the kind
  came from the kind text, a unit hint, the dimension (resolving *weight*), or
  the default kind of a dimension. Every equation is logged as consistent,
  conflict or underdetermined in `04_units.json`.
- A bare number compared with a dimensional observable (`box_mass <= 2`) is a
  dimension conflict and is reported.

#### 6.2.1 Kind words (task step 4, 2026-11-30)

The prompt now gives a closed list of kind names, generated at load time from
`quantity_kinds.yaml` (`{kind_list}` in `prompts/extract_graph.txt`, filled by
`graphrag_vectorizer.fill_prompt`), plus `other:<plain words>` for anything
else and for ambiguous words. Stage 04 reads a kind text by these rules, in
order, and records the rule (`kind_rule`, `kind_rule_note` in `04_units.json`):

1. **table**: kind names, aliases and ambiguous words, after lower case,
   plural reduction and removal of `other:`;
2. **pattern**: generic count wrappers listed in the YAML (`number of X`,
   `count of X`, `X count`): the kind of X if X names a kind marked
   `counts: true` (count, number of revolutions), otherwise count;
3. **head**: the longest trailing word sequence of a compound noun that is in
   the table ("motor current" → electric current, "battery capacity" →
   ambiguous capacity);
4. the occurrence's **glossary term**'s kind text, by rules 1–3 (§6.4a);
5. **embedding**: the nearest kind name, if its cosine similarity exceeds the
   second's by at least `units.kind_margin` (0.05, untuned, the same value as
   the entity margin);
6. otherwise no kind; the dimension (unit or formula) decides.

Table review: see the header of `quantity_kinds.yaml`. Removed: thrust and
endurance (added after inspecting X4 runs, not justified in general), flight
time and response time (head rule), revolution count, number of cycles,
number of items (pattern rule), capacity and battery capacity (capacity is
ambiguous: charge, energy or volume; now in `ambiguous`), range (ambiguous).
Kept although added after inspecting X4 runs, as ISO 80000 quantities: the
kind "number of revolutions" and the rpm/rev unit aliases; "weight" as
ambiguous (ISO 80000-4 force, common usage mass). The leak check now passes
for the YAML data too.

Results, stages 03–08 rerun offline on the earlier GraphRAG outputs (which
were extracted with the open kind wording, before the closed list):

| runs | conflict 1 | conflict 2 | remaining cause |
|---|---|---|---|
| glossary input (`out/x4_glossary_step4`) | 3/3 | 3/3 | — |
| kiln prompt, no glossary (`out/x4_kiln_step4`) | 0/3 | 3/3 | run 1: system "selected battery pack" unmapped (cause b); runs 2, 3: kind "thrust" unresolved |

Conflict 2 is now independent of the removed aliases ("count of
revolutions", "revolution count" resolve by the pattern rule). For "thrust"
the embedding rule abstains, correctly: the nearest kind names of the bare
word are pressure 0.469, torque 0.427, force 0.409 (text-embedding-3-small),
so a guess would have been wrong. What should resolve it is the closed list
(the LLM must choose force or write `other:thrust`) and, with a glossary, the
glossary term's kind.

New extraction runs with the closed list and the current input (glossary
included, `out/x4_closed_kinds/run1..3`, $0.42; frozen as
`tests/fixtures/x4_v3`): both conflicts found in 3/3 runs, with the cores of
§7.3 (conflict 1 with `GLOSS-take_off_mass-sys__drone_take_off_mass` in
place of the ALIAS label). Every kind word the LLM wrote is a kind name of
the table (`kind_rule: table` throughout; "force" for the total thrust), and
no system is unmapped. Without the glossary (offline,
`out/x4_closed_kinds_noglossary`) also 3/3, with the ALIAS label. So on X4,
with unambiguous input, a glossary and the closed list, the fallback rules
2–5 are not needed; they matter for inputs whose kind words the LLM does not
map to the list.

### 6.3 Entity alignment (05, level 1)

(Update 2026-11-30: owner rules for totals and the part-of cycle check, see
§7.5 "Fixes"; `stages/alignment.py` docstring has the current order.)

Observables are properties of entities, so entities are aligned first.

- Anchors are the SYSTEM entities extracted from system-description files.
- A SYSTEM record from another file maps to an anchor by: (1) the same
  normalised name (`propulsion_unit` in PRS and SD); (2) the 03r answer, if
  available; (3) embedding similarity of name and definition above a strict
  threshold.
- **Structure rule** (implemented instead of a list of vehicle words, which
  would be a domain list). A system that contains a part must be a proper
  ancestor of that part; a system that carries a load must be the load's
  carrier or contain it. Systems with the same name in several files are one
  group, and the constraints of all its records are intersected: in `fcs.txt`
  the drone contains the propulsion units (→ the quadcopter only), in
  `sys.txt` it carries the payload (→ payload bay, airframe or quadcopter).
  If several anchors remain, embedding similarity chooses among them; with no
  structural evidence it must pass a strict threshold and margin. A group that
  maps to nothing stays a system of its own and is reported.
- **Owner of an observable**, in this order:
  1. a HAS_OBSERVABLE edge with `stated=yes`;
  2. for `aggregation=total ; over=X`: the whole that contains X (CONTAINS).
     FCS-01's total thrust belongs to the quadcopter because the quadcopter
     contains the propulsion units;
  3. a HAS_OBSERVABLE edge with `stated=no` (inferred by the LLM);
  4. otherwise the root.

  Rules 3 and 4 are flagged, and groups that depend on them get confidence
  `low` (§6.4), so their merges appear as named aliases in cores.
  Enumerated observables (scenario variables such as the test and the
  throttle setting) have no owner.
- Every rule application is recorded.
- System-description files are named in the config
  (`alignment.system_descriptions`). Without the setting, a file with part-of
  relations and no requirements counts as one; this fallback is fragile (any
  such file becomes a source of anchors).

### 6.4 Observable alignment (05, level 2)

Each occurrence gets a **signature**: (owner group, kind, dimension, statistic,
aggregation, state, scope). Alignment is constrained clustering.

**Cannot-link (hard), when both values are known:**

| Rule | Source of the constraint | Example |
|---|---|---|
| CL1 dimension differs | units, dimension inference | thrust (N) vs. TWR (1) |
| CL2 kind differs | kind table; for enumerations, disjoint value sets | number of revolutions vs. ratio; test vs. throttle setting |
| CL3 owner groups differ | entity alignment | airframe mass vs. battery-pack mass |
| CL4 part–whole owners | CONTAINS (transitive) | propulsion-unit mass vs. take-off mass |
| CL5 statistic differs | `statistic` | maximum thrust vs. nominal thrust |
| CL6 total vs. not total | `aggregation` | per-unit thrust vs. total thrust (per_instance and none are not separated: the owner already says whether a value is per item) |
| CL7 distinct symbols of one formula | relation symbol table | T vs. m in FCS-01 |
| CL8 related as different terms | relations of §6.6 (feedback) | whole vs. part in a composition |
| CL9 totals over different parts | `aggregation=total`, `over` | total power of all memory modules vs. of all processors (both owned by the rack, same kind) |

`state` is open vocabulary, so it gives no hard constraint. It only enters the
similarity ("all-up" ≈ "take-off" must be found by the embeddings).

**Must-link (hard):**

| Rule | Source | Example |
|---|---|---|
| ML1 same observable in overlapping text units | same name, same file | a requirement repeated by chunk overlap |
| ML2 explicit synonym statement | (not implemented yet) | "A and B name the same force" |

An apposition such as "m the all-up weight (AUW)" yields a single OBSERVABLE
record, so it needs no must-link. ML2 is not needed for the running example;
a stated equality between two observables is a relation for the solver.

**Algorithm:**

1. Union-find over must-links. A must-link group containing a cannot-link pair
   is an *alignment conflict*: do not merge, report.
2. Similarity: embed `term + owner name + kind + state`, not the description
   template ("Mass of X. Unit: kg."), which dominated the old embeddings.
3. Precomputed distance matrix. Cannot-link pairs get a large constant (e.g.
   10⁶, not `inf`, which sklearn rejects); must-link groups are pre-merged.
4. Agglomerative clustering, average linkage, threshold τ. Any cluster pair
   containing a cannot-link pair has an average distance above τ, so it is
   never merged.
5. Post-check that no cluster contains a cannot-link pair.
6. Delete the old post-merge heuristic. It ignores all constraints and is the
   main source of wrong groups.
7. Confidence per group: `high` (all signature fields known and equal),
   `medium`, `low` (an owner from rule 3 or 4 of §6.3, or an unknown
   dimension). Low and medium merges are
   flagged and kept as named aliases in the SMT problem (§6.7).

Expected for the running example: one merge, *take-off mass* (SYS-02) ≡
*take-off mass* (FCS-01), both owned by the root, both mass, through the
glossary (§6.4a, §7.1); everything else is a singleton. The results below
were obtained on the earlier input, where FCS-01 said *all-up weight* and
the merge rested on the embeddings alone.

**Result (2026-11-29, `stages/alignment.py`, text-embedding-3-small,
τ = 0.35).** Exactly this, in all four fixture runs and in a fresh end-to-end
run: one group {all-up weight, take-off mass}, cosine distance 0.19,
confidence `medium` (state and scope differ); 13 observables in total. 13
pairs are closer than τ but cannot-linked, e.g. propulsion-unit mass vs.
payload mass (0.20, CL3) and per-unit vs. total maximum static thrust (0.26,
CL4 and CL6). With all cannot-link rules off, the old over-merging returns:
{airframe, battery, propulsion-unit, payload mass}, {TWR, total thrust,
all-up weight, take-off mass} and {rotational speed, number of revolutions}.
With only the owner rules off, the four component masses merge; with only
the dimension and kind rules off, rotational speed and revolutions merge.

**Embedding text (ablation, `alignment.embedding_text`).** Four modes:
`term` (the term as written), `signature` (term + aligned owner + kind from
stage 04 + state; default), `signature+definition`, and `definition` (the
LLM's definition alone). `scripts/ablation_alignment.py` compares them on the
fixture runs against `tests/fixtures/x4/gold_alignment.json` (means over the
four runs, τ = 0.35):

| embedding text | F1, constraints on | F1, off | gold distance | closest wrong pair | margin |
|---|---|---|---|---|---|
| term | 1.00 | 0.25 | 0.302 | 0.000 | −0.302 |
| signature | 1.00 | 0.15 | 0.192 | 0.195 | +0.004 |
| signature+definition | 1.00 | 0.14 | 0.238 | 0.188 | −0.050 |
| definition | 1.00 | 0.18 | 0.291 | 0.175 | −0.116 |

(Refreshed 2026-11-30 after *number of revolutions* became its own kind.)

Only the signature text puts the gold pair closer than every wrong pair, and
only barely; the definition adds the original wording back ("weight", "AUW",
"Mass of …") and pulls wrong pairs together. With the term alone, the three
occurrences called "mass" are identical (distance 0). In every mode, the
constraints are what makes the result correct; embeddings only rank the
remaining candidates. The example is small, so these numbers motivate the
ablation on the synthetic benchmarks; they do not replace it.

### 6.4a Glossary (input document; stages 03–08)

Assumption: the input contains a glossary (`gls.txt`) of the terms the
documents use, as requirements specifications usually do (ISO/IEC/IEEE 29148,
"definitions, acronyms and abbreviations"), and the documents use these
terms. The glossary goes through GraphRAG with the same prompt as every other
file; `alignment.glossaries` names it, like `system_descriptions` names the
system description. Its records are definitions, not statements about the
system, so `stages/glossary.py` takes them out of the document reading right
after stage 03 (`03_glossary.json`):

1. **Terms.** A glossary OBSERVABLE record is a term; it never becomes a
   solver variable. A document occurrence matches a term if the term appears
   as a phrase in the occurrence's term or name (lower case, hyphens and
   underscores as spaces, regular plurals reduced; no fuzzy match); the
   longest term wins, a tie is reported and not resolved.
2. **Kinds (04).** A term's kind is used only if the occurrence's own kind
   text is missing or not in the kind table (`kind_source: glossary kind`).
3. **Merges (05).** Occurrences that match the same term are must-linked
   (ML-G). A match whose owner, total-ness or statistic contradicts the
   glossary entry is not linked, and an ML-G pair that a cannot-link forbids
   is not merged; both are reported as glossary–document conflicts.
4. **Assertions (06/08).** An equality between occurrences of the same term is
   `GLOSS-<term>-<var>` instead of `ALIAS-…`; the report quotes the glossary
   sentence. GLOSS labels are not synonym decisions of the method, so the
   alias re-check of §6.7 does not apply to them.
5. **Formulas.** A glossary RELATION is kept only if every symbol is a term
   that some document occurrence matches (its symbols are then bound to
   those occurrences); otherwise it is dropped and reported.
6. **Structure.** Glossary CONTAINS/CARRIES records do not change the part-of
   tree; they are compared with the system description and differences are
   reported. Glossary SYSTEM records are mapped like any other system, so a
   system the system description lacks is reported.
7. Requirements and enumerations in a glossary are dropped and reported.
   `alignment.use_glossary: false` is the ablation (the glossary records are
   still taken out of the reading, but not used).

Trial (2026-11-30). With the glossary in `input/` but read as an ordinary
document (`out/x4_glossary/run1..3`, $0.40), the glossary itself caused two
misses: a word in a definition ("thrust") became a second per-unit force, so
the aggregation fell back to a fresh variable (run 1, conflict 1), and a
glossary occurrence decided a group's kind ("count of propeller revolutions",
run 2, conflict 2). Rerun offline with the handling above
(`scripts/rerun_stages.py`, `out/x4_glossary_offline`): conflict 1 found 3/3,
conflict 2 found 2/3 (run 1: the test report's own kind word "count of
revolutions", not in the table; §6.1.3 cause c). Conflict 1's core is that of
§7.3 with `GLOSS-take_off_mass-sys__drone_take_off_mass` in place of the
ALIAS label. Without the glossary (`use_glossary: false`) the verdicts are
the same, because the documents now use the same terms; the merge then rests
on the alignment (`ALIAS-…`, medium confidence) and the report says the
conflict depends on that decision. The checks reported the stray system
`rotor` that an earlier glossary wording ("an aircraft with four rotors")
introduced, and the two glossary formulas `TWR = T/W` and `S = N/t`, whose
symbols W, N, t are not terms the documents use.

### 6.5 Normalisation (06)

- Each observable gets the coherent SI unit of its dimension and kind.
- Literals are converted exactly: 1000 g → 1 kg; 1.8 kgf → 17.65197 N;
  9000 rpm → 150 s⁻¹. SMT literals are exact decimals or rationals.
- Constants are normalised the same way and used as written (g = 9.81 m/s²,
  not standard gravity).
- A literal whose unit conflicts with its observable's dimension is an error in
  the report and is not converted.
- The original value and unit are kept for the report and the witness.

Implementation notes (`stages/normalisation.py`, runner step `constraints`,
output `06_constraints.json`):

- Variables: one per single occurrence or `high` group (substitution); one
  per member plus `ALIAS-<a>-<b>` for `medium`/`low` groups; enumerations get
  a variable over their values. Names are the occurrence ids with `:` → `__`
  (`sys__drone_take_off_mass`), so formulas stay in the syntax of §6.1.3.
- Numbers are exact: a terminating decimal (`17.65197`) or a quotient
  (`1 / 60`). Each literal keeps `as_written` next to its SI value.
- A literal whose unit implies another kind than the observable it is
  compared with (`100[rad/s]` against a rotational frequency) is reported and
  not converted; an offset unit (°C) is converted only when compared directly
  with an observable.
- A condition given only as text becomes a scenario name: leading
  preposition and articles removed (`With the payload on board` →
  `payload_on_board`).

### 6.6 Relation construction (07)

Every relation has an id, a type, a guard, provenance, and the assumptions it
rests on. After binding, every relation is checked for dimensional homogeneity
and rejected (and reported) if it fails.

**Stated relations** (RELATION records).

- Bind each symbol to the observable of the occurrence it names (the symbol table
  is local to the text unit, so this binding is reliable), or to a constant.
- Rewrite divisions into multiplications (`TWR = T/(m*g)` → `TWR·m·g = T`) and
  add `m > 0`, `g > 0` as domain axioms.
- **Aggregations.** An occurrence with `aggregation=total ; over=propulsion_unit`
  is an explicit sum over instances. With multiplicity 4 from CONTAINS this
  gives `T = 4·T_pu`, where `T_pu` is the observable owned by the propulsion
  unit with the same kind and statistic and `aggregation=per_instance`. Thrust
  is a force and not additive in general, so this relation comes from the
  stated aggregation, not from the composition rule.

**Compositional relations.**

- For a whole `s` with direct parts `p_i` (multiplicity `k_i`) and an
  extensive kind `K` (`data/extensive_kinds.yaml`: mass, volume, energy,
  electric charge, amount of substance):
  - `parts_complete = yes`: `x_K(s) = Σ k_i · x_K(p_i)`
  - otherwise: `x_K(s) ≥ Σ k_i · x_K(p_i)`
- Only direct parts are summed. Nested parts contribute through their parent
  (the payload bay is inside the airframe).
- **Scope.** If the whole's observable has `scope=+payload`, loads carried by
  `s` or any of its parts (CARRIES) are added.
- **Missing part observables.** If a part has no observable of kind `K`, use a
  fresh variable with `x_K(p) ≥ 0`. This is sound and stronger than omitting
  the relation.
- Instantiate only if the whole has an observable of kind `K` that some
  requirement constrains.

Running example: `m_to = m_af + m_bat + 4·m_pu + m_pl`.

**Definitional relations.**

- A fixed library (`data/definitional_relations.yaml`) of ISO/IEC 80000
  defining equations in mean-value form: rotational frequency `n̄ = ΔN/Δt`;
  speed `v̄ = Δs/Δt`; current `Ī = ΔQ/Δt`; power `P̄ = ΔE/Δt`.
- Instantiate only if: (i) dimensions and kinds match; (ii) the counted
  observable (N) and the rate observable (n) have the same owner group; (iii)
  the interval Δt occurs in the same statement as ΔN, whose condition becomes
  the guard. Condition (iii) refines the paper's "same entity", since the
  test duration has no owner.
- **Derived observable.** The mean `n̄` over the interval is a new observable
  owned by (propeller, scenario). No document mentions it.
- **Bound transfer.** A bound on the instantaneous observable that applies at
  all times (PRS-03, unconditional, `statistic=none`) also bounds its mean
  over any interval: `n̄ ≤ n_max`.

Running example: `DEF-rot: n̄·Δt = N` and `DEF-mean: n̄ ≤ n_max`, guarded by
the TST-01 scenario.

Implementation notes (`stages/relations.py`, `data/definitional_relations.yaml`,
`extensive: true` in `data/quantity_kinds.yaml`; runner step `relations`,
output `07_relations.json`):

- Divisions are kept (Z3's real division is exact); every variable in a
  divisor gets `DOM-pos-<var>: x > 0`. Extensive kinds, counts, numbers of
  revolutions and durations get `DOM-nonneg-<var>: x >= 0`.
- **Scope not stated** (`scope=none`, as for the *all-up weight*): the
  composition is a lower bound without the carried loads, because the text
  does not say whether they are included. An equality without the payload
  would contradict the alias with the take-off mass and create a spurious
  conflict. With `+payload` the loads are added; with `-payload` they are
  excluded.
- A composition whose terms are all fresh variables constrains nothing and
  is left out (airframe ⊃ payload bay; propulsion unit = motor + propeller +
  speed controller, none of which has a mass in the example).
- Compositions skip observables with a statistic or `aggregation=total`
  (a maximum is not the sum of the parts' values).
- *Number of revolutions* is its own kind (ISO 80000-3), separate from a
  generic count, so the definitional relation cannot fire on, say, a count of
  battery cells.
- **Bound transfer** is a relation with `requires: [PRS-03]`. Stage 08
  encodes it as `PRS-03 ⇒ (DEF-mean ⇒ n̄ ≤ 150)` with tracking literals, so
  PRS-03 appears in the core together with DEF-mean (otherwise the core would
  show the copied bound but not the requirement it comes from).
- Labels: `<statement>-agg` when one statement uses the total (`FCS-01-agg`),
  `SD-<kind>-<variable>` for compositions, `DEF-<id>-<statement>` and
  `DEF-mean-<bound>-<statement>` for definitional relations.

**Preview of stage 08 (2026-11-30, a throw-away Z3 script over the stage 06
and 07 output of the final fixture run).** Φ is satisfiable (witness:
take-off mass 3.83 kg, total thrust 70.60788 N). Φ ∧ `payload_on_board` is
unsat with core {MRS-01, ERS-01, PRS-01, PRS-02, SYS-01, FCS-01,
SD-mass-sys__drone_take_off_mass, FCS-01-agg, FCS-01_R1,
ALIAS-fcs__drone_all_up_weight-sys__drone_take_off_mass}; Φ ∧ TST-01 scenario
is unsat with core {PRS-03, TST-01, DEF-rot-TST-01, DEF-mean-PRS-03-TST-01}.
This is §7.3. The preview also showed that **every enumeration needs an extra
value** (`OTHER`): the documents name only `ENDURANCE` and `FULL`, so without
it the solver cannot make the test scenario false and Φ itself becomes unsat.

### 6.7 SMT encoding and checking (08)

**Expression grammar**, for `then`, `when` and `expression` (Lark with Earley,
or hand-written recursive descent with backtracking):

```ebnf
formula    := iff
iff        := implies ("IFF" implies)*
implies    := or ("IMPLIES" implies)?          (* right associative *)
or         := and ("OR" and)*
and        := not ("AND" not)*
not        := "NOT" not | atom
atom       := "(" formula ")" | comparison | "TRUE" | "FALSE"
comparison := expr cmp expr (cmp expr)?        (* allows 2 <= x <= 16 *)
expr       := term (("+" | "-") term)*
term       := factor (("*" | "/") factor)*
factor     := "-" factor | power
power      := primary ("^" INT)?
primary    := quantity | ID | ID "(" expr ("," expr)* ")" | "(" expr ")"
quantity   := NUMBER ("[" UNIT "]")?
cmp        := "<=" | ">=" | "<" | ">" | "=" | "!="
```

Unparseable input is an error in the report, never a silent truncation.

**Encoding.**

- One Real per numerical observable (SI). Enumerated observables get an SMT
  datatype whose constructors are the enum *values*.
- Every assertion is named: requirements by id, relations by id (`SD-mass`,
  `FCS-01_R1`, `DEF-rot`), domain axioms (`DOM-…`).
- **Aliases.** High-confidence groups use substitution (one variable, the
  paper's α). Medium- and low-confidence merges become named equalities
  `ALIAS-<a>-<b>`, so a conflict that depends on an uncertain merge shows it in
  the core.
- `QF_NRA` if products of variables occur, otherwise `QF_LRA`.

**Scenario realisability.** If TST-01 is encoded as `scenario ⇒ …`, the solver
can make the scenario false and conflict 2 disappears. Therefore:

1. check Φ (all constraints and relations);
2. for each scenario `S` in a guard, check `Φ ∧ S`. A requirement with
   `modality=test` or `fact` states that its scenario happens; for `shall`
   requirements, the scenario is assumed possible;
3. report "inconsistent under scenario S" with the core.

A condition without a formula (`when=none`, `when_text` given) becomes a named
Boolean scenario variable, and conflicts depending on it are reported as
conditional.

**Cores.** Minimise cores (`smt.core.minimize=true`). Enumerate several minimal
cores, by re-checking with each core requirement removed or with a MARCO-style
enumerator. The report maps each label to its provenance: requirement text,
relation with assumptions, alias with similarity evidence.

Implementation notes (`stages/smt_check.py`, runner step `smt_check`,
outputs `08_smt/{problem.smt2, report.json, report.txt}`):

- Every assertion is `label ⇒ body` with the labels passed as assumptions;
  cores are sets of labels. Guards: `label ⇒ (guard ⇒ body)`. A relation with
  `requires` (bound transfer): `label ⇒ (required labels ⇒ body)`.
- Enumerations get one extra value `OTHER__<var>` (see the stage 06/07
  preview). Each check uses its own Z3 context.
- Scenarios are the distinct guards of encoded statements; a guard given only
  as text is reported as *conditional*.
- Further cores: leave out one label of a known core at a time (up to
  `smt.max_cores`). Alias feedback (§6.8): a core with `ALIAS-*` labels is
  re-checked without them; the report says whether the conflict disappears.
- Witness: each variable in SI and, where the documents gave a unit, in that
  unit.
- Ablation switches: `normalisation.convert_units: false` (unit-unaware),
  `smt.exclude_relation_types`, `smt.exclude_aliases`.

### 6.8 Feedback between alignment and solving (later)

- A composition relation is evidence against merging the whole with a part
  (CL8): compute relations from the structure, then re-run alignment with CL8.
- If a core contains `ALIAS-*` labels, re-check without them. If the conflict
  disappears, report it as depending on a synonym decision.

## 7. Acceptance test: the running example

The example in `input/` is the first acceptance test (updated 2026-11-30):
a system description (`des.txt`), a glossary of the terms the documents use
(`gls.txt`, §6.4a), five requirement documents and a test report. All
documents use the glossary's terms: *drone* (also in the system
description), *battery pack*, *take-off mass* (FCS-01 says "m is the
take-off mass of the drone"; it said "all-up weight (AUW)" before). Frozen
GraphRAG outputs let stages 03–08 be tested without the LLM:
`tests/fixtures/x4_v3` (current input and prompt), `tests/fixtures/x4_gls`
(glossary input, open kind wording, a stray *rotor* in the glossary), and
`tests/fixtures/x4` (the earlier input with *all-up weight*, used by the
oracle variants of §7.4 and the unit tests of the dimension inference).

### 7.1 Expected occurrences and normalisation

| Occurrence | File | Owner | Kind / dim | As written | SI |
|---|---|---|---|---|---|
| airframe mass | mrs | airframe | mass, M | ≥ 1000 g | ≥ 1 kg |
| battery pack mass | ers | battery_pack | mass, M | = 0.85 kg | 0.85 kg |
| propulsion unit mass | prs | propulsion_unit (per instance) | mass, M | = 120 g | 0.12 kg |
| maximum static thrust | prs | propulsion_unit (per instance, max) | force, LMT⁻² | ≤ 1.8 kgf | ≤ 17.65197 N |
| rotational speed | prs | propeller (per instance) | rot. frequency, T⁻¹ | ≤ 9000 rpm | ≤ 150 s⁻¹ |
| payload (mass) | sys | payload | mass, M | = 1.5 kg | 1.5 kg |
| take-off mass | sys | drone → root, scope +payload | mass, M | < 4 kg | < 4 kg |
| thrust-to-weight ratio, TWR | fcs | drone → root (stated) | ratio, 1 | ≥ 2 | ≥ 2 |
| total maximum static thrust, T | fcs | drone → root (stated; rule 2 gives the same), total over propulsion_unit, max | force | – | – |
| take-off mass, m | fcs | drone → root (stated) | mass | – | – |
| number of revolutions | tst | propeller (per instance) | number of revolutions, 1 | = 2400 | 2400 |
| duration | tst | propeller (per instance) | duration, T | = 15 s | 15 s |

Expected groups: {take-off mass (sys), take-off mass (fcs)}, merged through
the glossary term *take-off mass* (ML-G); everything else singleton.
Glossary terms that also match a document occurrence: thrust-to-weight
ratio, total maximum static thrust, maximum static thrust, rotational speed
(singletons, so no assertion). With the closed kind list every kind word is
a kind name of the table (§6.2.1).

### 7.2 Expected relations

| Id | Type | Relation | Guard | Provenance |
|---|---|---|---|---|
| SD-mass (`SD-mass-sys__drone_take_off_mass`) | compositional | m_to = m_af + m_bat + 4·m_pu + m_pl | true | des (complete, ×4, CARRIES), sys (+payload) |
| `SD-mass-fcs__drone_take_off_mass` | compositional | m_fcs ≥ m_af + m_bat + 4·m_pu | true | des; fcs (scope not stated: lower bound) |
| FCS-01-agg | stated aggregation | T = 4·T_pu | true | fcs (total over propulsion_unit), des (×4) |
| FCS-01_R1 | stated | TWR = T/(m_fcs·g), g = 9.81 | true | fcs |
| DEF-rot (`DEF-rot-TST-01`) | definitional | n̄·Δt = N | scenario of TST-01 | ISO 80000-3, tst |
| DEF-mean (`DEF-mean-PRS-03-TST-01`) | definitional | n̄ ≤ n_max, requires PRS-03 | scenario of TST-01 | prs (unconditional) |
| GLOSS (`GLOSS-take_off_mass-sys__drone_take_off_mass`) | glossary | m_fcs = m_to | true | gls ("Take-off mass: the total mass of the drone at take-off.") |
| DOM-* | domain | masses, counts, durations ≥ 0; divisors (m_fcs, Δt) > 0 | true | — |

The glossary formulas `TWR = T/W` and `n = N/t` (definitions of
thrust-to-weight ratio and rotational speed) are dropped: W, N and t are no
terms the documents use.

FCS-01 itself is `payload_on_board ⇒ TWR ≥ 2`. Its condition "With the
payload on board" has no formula over observables in `fcs.txt`, so it becomes
the named scenario `payload_on_board`. If the LLM writes it as
`payload_mass > 0` instead, the result is the same, because SYS-01 fixes the
payload mass. Without the per-scenario check of §6.7, the solver would make
`payload_on_board` false and miss conflict 1.

### 7.3 Expected verdicts

Φ alone is satisfiable; two scenarios are not.

- Conflict 1 (scenario `payload_on_board`): core {MRS-01, ERS-01, PRS-01,
  PRS-02, SYS-01, FCS-01, SD-mass-sys__drone_take_off_mass, FCS-01-agg,
  FCS-01_R1, GLOSS-take_off_mass-sys__drone_take_off_mass}. Required thrust
  ≥ 2·9.81·3.83 = 75.1446 N; available ≤ 4·17.65197 = 70.60788 N. SYS-02 is
  not in the core. The two take-off-mass occurrences are separate variables
  joined by a named equality, because their scopes differ (none, *+payload*)
  and the merge therefore has confidence `medium`. With the glossary the
  equality rests on the glossary entry (`GLOSS-…`, quoted in the report);
  without it (`alignment.use_glossary: false`) it is the alignment's decision
  `ALIAS-fcs__drone_take_off_mass-sys__drone_take_off_mass`, and the report
  says that the conflict disappears without that decision. The result is
  conditional on the scenario, which the text only names.
- Conflict 2 (scenario `endurance_test_at_full_throttle`): core {PRS-03,
  TST-01, DEF-rot-TST-01, DEF-mean-PRS-03-TST-01}. n̄ = 2400/15 s = 160 s⁻¹
  > 150 s⁻¹ (TST-01 is a reported result with an exact duration).

Results (2026-11-30, `out/x4_closed_kinds/run1..3`, current input and
prompt): both conflicts in 3/3 runs with exactly these cores; without the
glossary (offline) also 3/3 with the ALIAS label
(`tests/test_x4_glossary_runs.py`). The running example no longer exercises
the inference of *weight* as a mass from FCS-01's formula, since FCS-01 now
says *take-off mass*; that inference stays covered by `tests/test_units.py`
on the earlier fixture.

### 7.4 Variants that must behave as stated

Results (2026-11-30, `tests/test_smt_check.py`, oracle extraction: the
`final` run of the earlier fixture `tests/fixtures/x4` (input with *all-up
weight*, so the alias label there is `ALIAS-fcs__drone_all_up_weight-…`) with
the extracted formula, condition or completeness changed): all rows below
behave as expected; the extra row "payload 1.0 kg" was added. The glossary
rows use `tests/fixtures/x4_gls`, `x4_v3` and the runs of §6.4a.

| Variant | Expected |
|---|---|
| PRS-02 = 2.0 kgf | conflict 1 disappears (T ≤ 78.4532 N ≥ 75.1446 N; m_to ∈ [3.83, 4) satisfies SYS-02) |
| PRS-03 "in cruise flight" | conflict 2 disappears (scenarios do not overlap) |
| SYS-01 payload 1.0 kg | conflict 1 disappears (m_to ≥ 3.33 kg, 65.33 N ≤ 70.61 N) |
| "No other components" removed | SD-mass becomes ≥; conflict 1 remains |
| 1000 g ↔ 1 kg, 0.85 kg ↔ 850 g, 1.8 kgf ↔ 17.65197 N | same verdicts and cores |
| ablation: units off | false positive on SYS-02 (1000 + 0.85 + 480 + 1.5 = 1482.35 > 4) |
| ablation: structure-aware alignment off | masses and thrusts merge again; spurious cores |
| ablation: embedding text (`term`, `signature`, `signature+definition`, `definition`) | same groups with constraints; without them all modes over-merge; `signature` has the largest margin (§6.4) |
| ablation: relations off | both conflicts missed |
| all files concatenated into one input | same verdicts (alignment then partly done by the LLM, which the raw records still show) |
| ablation: glossary ignored (`use_glossary: false`) | same verdicts on the current input; conflict 1's core has the ALIAS label instead of GLOSS (verified) |
| glossary read as an ordinary document (no glossary handling) | misses: a word in a definition becomes a second per-unit force, a glossary occurrence decides a group's kind (§6.4a; verified on `out/x4_glossary`) |
| kind fallback rules only, open kind wording, no glossary | conflict 2 3/3; conflict 1 0/3 ("thrust" unresolved, "selected battery pack" unmapped) (§6.2.1; verified) |

### 7.5 Field benchmarks: first run at frozen code (2026-11-30)

Benchmarks `benchmarks/automotive_ev_battery` and `benchmarks/medical_hospital_bed`
(ground truth checked by `scripts/check_benchmarks.py`), code and prompt
frozen at commit `dba0ff6`, three extraction runs each
(`out/bench_<name>/run1..3`, $0.82), scored by `scripts/score_benchmark.py`:

| benchmark | in-scope conflicts | stretch conflict | false positives / decoys |
|---|---|---|---|
| drone_x4 (`out/x4_closed_kinds`) | C1 3/3, C2 3/3 | – | none / passed |
| automotive_ev_battery | C1 0/3, C2 0/3 | C3 1/3 (wrong reason) | none / passed |
| medical_hospital_bed | C1 0/3, C3 1/3 | C2 3/3 | none / passed |

Error analysis (after the frozen run):

1. **Several units in `unit_as_written`.** When one file uses an observable
   with two units (decoys: 1800 g and 2.5 kg; 52 Ah and 16000 mAh; 3200 g and
   4 kg), the LLM writes `unit_as_written=g, kg`, and Pint reads the comma as
   a product (dimension M²). The occurrence then has no valid dimension, drops
   out of the composition or the definitional relation, and the conflict is
   missed (automotive C1, C2; medical C1). Probe (in-memory, first unit only,
   same GraphRAG outputs): all three found 3/3. Fix: read a list of units, all
   of one dimension, and report a list with different dimensions.
2. **Owner edge from the part to a total over that part** (medical C3, runs 2
   and 3: `HAS_OBSERVABLE lifting_actuator -> total maximum lifting force`,
   stated=yes): the aggregation is skipped. This is task step 2 (a total over
   X is never owned by X), so far seen only with the cart-draft prompt.
3. **Nested totals** (automotive C3, stretch): "the total nominal energy of
   all cells of the battery pack" is a total over cells two levels down
   (6 × 12). In run 1 the owner from the text was only inferred (stated=no),
   so the aggregation rule took the cell's immediate whole, the module, and
   built *total = 12 · cell energy*: the verdict and the statement ids match
   the ground truth, but for the wrong reason (3.36 kWh instead of
   20.16 kWh); with a limit below 20.16 kWh it would be a false alarm. Fix:
   when the owner named in the text is an ancestor of X, use it, and multiply
   the multiplicities along the part-of path (all levels identical).

The medical stretch conflict C2 (lifting versus lowering speed of the same
platform) was found 3/3 with the expected core.

**Fixes after the error analysis** (general rules, none mentions a benchmark):

- F1, stage 04: `unit_as_written` is a list of units (separated by commas,
  semicolons, "and", "or"); all must have one dimension, which they then
  give; different dimensions or different kind hints are reported.
- F2, stage 05: for a total over X, an owner edge to X or to a part of X is
  dropped and flagged (task step 2).
- F3, stages 05/07: the owner of a total over X is, after a stated edge, an
  inferred edge to a system above X, else the one system above X named in
  the occurrence's term, else the direct whole if it is the only system
  above X; if X is nested deeper and nothing names the owner, no owner is
  guessed (flagged; no aggregation). The aggregation follows the part-of
  path from X to the owner and multiplies the multiplicities (every level
  must be identical parts with a known number).
- Part-of cycles: a system that contains itself, directly or through other
  systems, in the system description or across the documents' CONTAINS
  records, raises `StructureError`; stage 05 reports it and the pipeline
  stops.

Rerun offline on the same GraphRAG outputs (`out/bench_<name>_fixed`,
`out/x4_closed_kinds_fixed`): every conflict found 3/3 in all three
benchmarks, in scope and stretch, with the expected cores and the right
arithmetic (automotive C3: total = 72 · cell energy in all runs; medical C3:
total = 4 · actuator force); no false positives; all decoys passed. These
numbers come after looking at the frozen results and must be reported as
such; fresh extraction runs on the fixed code are the next check.

**Fresh runs at commit `bbf524d`** (three new extraction runs per benchmark,
`out/fresh_<name>/run1..3`, $1.07):

| benchmark | in-scope conflicts | stretch conflict | false positives / decoys |
|---|---|---|---|
| drone_x4 | C1 3/3, C2 3/3 | – | none / passed |
| automotive_ev_battery | C1 3/3, C2 3/3 | C3 3/3 | none / passed |
| medical_hospital_bed | C1 3/3, C3 3/3 | C2 3/3 | none / passed |

All cores as listed in the ground truth; aggregations 72 · cell energy and
4 · actuator force in every run; no relation issues. Remaining noise in the
reports: systems that only glossary definitions mention (castor, nut,
charging station) are reported as unmapped, enumerations in glossaries as
not used, and the glossary term *travel* also matches the occurrences
*upwards travel duration* by phrase containment, so a glossary–document
conflict is reported where the cannot-link rules correctly keep them apart.
Candidate fix: match a glossary term only at the head of an occurrence's
term (at its end, or before "of …").

**Correction (2026-11-30): medical C2 was not genuinely found.** A closer look
at the fresh medical runs showed two wrong merges in all three runs: the
generic glossary term *Travel* matched *upwards travel*, *downwards travel*
and both *travel durations* by phrase containment, which merged the two
travels and the two durations (confidence high, no label); and the
embeddings merged *lifting speed* with *lowering speed* (ALIAS), although
they match different glossary entries. Stage 07 also instantiated the speed
relation of each test for *every* speed observable of the platform, so the
lifting test asserted a mean lowering speed of 18 mm/s too (and two
assertions shared the label `DEF-speed-TST-01`). The verdict and the
statement ids of C2 matched only because both limits are 15 mm/s; with a
lower lowering limit the core would have cited ACT-03. Fixes, under the
assumption that the glossary is good enough (§10.1):

- G1, glossary matching is exact: an occurrence matches a term if its term
  or name equals it after removing system names and a trailing
  "of/for …" phrase (and an abbreviation in parentheses); a more specific
  term ("upwards travel", "travel duration") does not match a general entry.
- G2, CL-G: occurrences that match different glossary terms are never
  merged (lifting speed ≠ lowering speed).
- Definitional relations are not guessed: if the owner of the measured
  amount has several observables of the rate kind, the relation is not
  instantiated and the ambiguity is reported. Relation labels are unique
  (a repeated label is renamed and reported).

Rerun offline on the fresh runs (`out/fresh_<name>_g`): drone C1, C2 3/3;
automotive C1, C2, C3 3/3; medical C1, C3 3/3 and the stretch C2 **0/3**,
reported as "several speed observables of the mattress platform; the rate
that TST-01 measures is not determined"; no false positives, all decoys
passed. Upwards and downwards travel (and their durations) are still merged
by the embeddings with confidence high: harmless here, since each test is
its own scenario, but silent (§10.2).

### 7.6 Compared configurations and ablations (offline, 2026-11-30)

On the fresh runs of §7.5 at commit `bf3cff9`, rerun offline
(`scripts/rerun_stages.py --set ...`, outputs `out/cmp_<config>_<name>`),
scored by `scripts/score_benchmark.py`; in-scope conflicts found over three
runs (two in-scope conflicts per benchmark):

| configuration | drone | automotive | medical | stretch (auto / med) | false alarms |
|---|---|---|---|---|---|
| ours | 6/6 | 6/6 | 6/6 | 3/3 / 0/3 | none |
| RAG4C + units (no compositional, no aggregation relations) | 3/6 | 3/6 | 0/6 | 0/3 / 0/3 | none |
| ours without definitional relations | 3/6 | 3/6 | 6/6 | 3/3 / 0/3 | none |
| ours without unit conversion | Φ unsat | Φ unsat, D1 D2 | Φ unsat, D1 | – | every run |
| ours without glossary | 6/6 | 6/6 | 6/6 | 3/3 / 0/3 | none |

RAG4C + units finds only the test-report conflicts (definitional); every
conflict that needs the system structure is missed. Without unit conversion
Φ itself is unsatisfiable in every run (the decoys and the mixed g/kg sums),
so no scenario result means anything. Without the glossary the verdicts are
the same on these benchmarks, because the documents use the same terms; the
drone's conflict 1 then rests on an ALIAS (medium confidence) instead of a
glossary entry.

**RAG4C** (the earlier pipeline, tag `rag4c-baseline` = commit `ae5daef`, the
last before the redesign; run from a git worktree with
`scripts/run_rag4c_baseline.sh`, converted by `scripts/rag4c_to_report.py`,
three runs per benchmark, `out/rag4c_<name>`, $0.09–0.13 per run): no
conflict found in any run, even when a global core that matches a conflict
is credited (`--lenient-global`), and a false alarm in every run, the same in
all three runs: Φ unsat with core {MRS-01, PRS-01} (drone: airframe mass and
propulsion unit mass), {ECS-04, VIS-01} (automotive: BMS mass and module
mass), {ACT-01, MEC-03} (medical: an actuator's force and its mass). Without
units and owners its synonym clustering merges different quantities, even
a force with a mass, and it has no scenarios for the conditional conflicts.

**LLM alone** (`scripts/llm_only.py`, the same chat model, one request per
run with one message per document, three runs per benchmark,
`out/llm_<name>`, `out/llmplain_<name>`):

| prompt | drone | automotive | medical | stretch (auto / med) | false alarms | time, cost per run |
|---|---|---|---|---|---|---|
| guided (units, parts, physical relations; each condition separately) | 6/6 | 6/6 | 6/6 | 3/3 / 3/3 | none | 7–14 s, $0.006–0.012 |
| plain ("Is this specification consistent? …") | 6/6 | 6/6 | 6/6 | 3/3 / 3/3 | none | 5–8 s, $0.004–0.006 |

The explanations contain the right arithmetic (260 A, 20.16 kWh, 290.9 kg,
18 mm/s, 75.14 N against 70.61 N) and tie the lifting test to the lifting
speed. On benchmarks of this size (9–15 statements, about 500 words,
unambiguous, one term per thing) a current LLM given all documents solves
the task, faster and about 20 times cheaper than our pipeline, so these
benchmarks do not separate the approaches; the paper must say so. What our
approach adds here is verifiability (a solver-checked minimal core, exact SI
arithmetic, provenance per label), not accuracy. Whether it adds accuracy
must be tested where LLMs are known to degrade: long specifications (phase
14, size ladder).

RQ1/RQ2 on the fresh runs (`scripts/score_annotation.py` against the
reviewed annotations; identical in all runs): drone and automotive perfect
(grouping B-cubed 1.00/1.00, every quantity exact, kinds and units 1.00,
all conditions, constraints, relations and bindings correct, no wrong
relation; one sound redundant lower bound in the drone); medical grouping
precision 0.88 and 12/16 quantities exact (upwards and downwards travel and
their durations merged), TST-01's constraint consequently wrong, relations
2/2 with no wrong relation, the four stretch definitional relations missed.

### 7.7 Size ladder (2026-11-30 / 12-01)

`benchmarks/ds_30`, `ds_300`, `ds_3000` (benchmarks/README.md): the earlier
synthetic datasets ds-30, ds-300 and ds-3000 adapted as padding, with one
planted part that is the same at every size (`benchmarks/ladder/kit.yaml`: a
power front seat with a system description, glossary entries, three in-scope
conflicts (composition with a carried load, aggregation over four identical
motors, mean power from a test) and two unit decoys), generated by
`scripts/make_ladder.py`. Sizes 43, 313 and 3013 statements. Synonyms of
ds-300 are rewritten to one term each (we study relations from units and
structure, not synonym grouping). The ground truth is machine-checked as for
the field benchmarks.

The benchmarks were corrected twice to meet the input assumption (§10.1);
the first versions are kept as records (`out/*_v1`):

- **ds_300 v1**: padding statements without an owner ("The response time
  shall be ...") got guessed owners that contradicted the glossary, so the
  glossary links were dropped and the embeddings merged log storage with
  memory usage and map update age with response time; Φ unsat. Now every
  statement names the owner of its quantity with the glossary's noun, glossary
  definitions describe quantities, owners have glossary entries, torque is
  written N·m.
- **ds_3000 v1**: the LLM alone found padding bounds that no whole number or
  no real system meets (ADC resolution > 3 bit and < 4 bit, cache hit and miss
  rates that cannot add up to 100 %, ...). Now every term has a realistic
  design value; the values describe one plausible vehicle, bounds are kept or
  redrawn around them, counts are whole numbers, and 30 relations between
  padding quantities plus integrality are in the oracle (`PAD-*`).

Unit spellings found on the way and fixed before the runs (general notation,
not benchmark-specific): exponents as digits (m/s2, cd/m2), and `fps`, `px`,
`mcd`, which Pint reads as foot per second, a typographic length and a
micro-day (`unit_aliases`).

Results (`scripts/collect_results.py`, `out/tables.md`; ds_30 three runs,
ds_300 one run; ablations offline on the same runs):

| configuration | ds_30 | ds_300 |
|---|---|---|
| ours | 9/9 | 3/3 |
| RAG4C (earlier pipeline) | 0/9, false alarm 3/3 | 0/3, false alarm 1/1 |
| RAG4C + units | 3/9 | 1/3 |
| ours without definitional relations | 6/9 | 2/3 |
| ours without unit conversion | 3/9, false alarm 3/3, decoys failed | 1/3, false alarm, decoys failed |
| ours without glossary | 9/9 | **0/3, false alarm** |

No false alarm and every decoy passed for ours. RAG4C's false alarms come
from merged quantities (seat heater power with its mass, cushion mass with
backrest mass, battery voltage with battery current). The glossary is
necessary at 300 statements: without it, alignment merges stopping
distance, turning radius, wheelbase and ground clearance (all lengths of the
vehicle); only the glossary's cannot-link keeps distinct terms apart. On
the smaller benchmarks this did not show.

Cost and time of ours (means over runs):

| benchmark | statements | extraction (s) | stages 03–08 (s) | API cost ($) | SMT assertions |
|---|---|---|---|---|---|
| ds_30 | 43 | 124 | 9.9 | 0.29 | 68 |
| ds_300 | 313 | 319 | 9.3 | 0.94 | 358 |

ds_3000: no completed run of ours or of RAG4C (stopped on the author's
decision to save cost; estimates about $9 and $8 per run); the size ladder
of the evaluation ends at 313 statements unless it is run later.

LLM alone (set aside for now, 2026-12-01): both prompts find all conflicts
on ds_30 (3 runs), ds_300 and the corrected ds_3000 (1 run each), for about
$0.01–0.20 per run. Its accuracy is the same as ours; what our approach
adds is that its verdicts are formally checked (solver-checked cores, a
witness for "consistent", explicit relations and assumptions) and
deterministic after extraction (§9).

### 7.8 Oracle extraction (2026-12-01)

`scripts/oracle_extraction.py` runs stages 03–08 on reviewed raw records
(`benchmarks/<name>/gold_raw.json`) instead of GraphRAG's output, without API
calls (goal G5). The gold records are the run-1 records of each field
benchmark (`out/fresh_<name>/run1/raw_records.json`), reviewed against the
gold annotation: every gold quantity is extracted with the right kind, unit,
statistic, aggregation, scope and owner; requirements, conditions and tests
have the right formulas; the parts lists, multiplicities and carried loads
are right. Upwards and downwards travel are separate records.

Results (`out/oracle_<name>`) are identical to the real runs (§7.5): drone
and automotive perfect on RQ1–RQ3; medical C1 and C3 found, stretch C2
missed, grouping precision 0.88 with 12/16 quantities exact, TST-01's
constraint wrong, the four stretch definitional relations missed. So on the
field benchmarks the extraction makes no error that matters, and every
remaining error is in the deterministic stages or outside the method:

- upwards and downwards travel (and their durations) are merged by the
  embedding fallback of stage 05 (distance 0.04 and 0.10): same owner, same
  kind, and no glossary entry tells them apart (the glossary has only
  *Travel*), so the medical input does not fully meet the assumption of one
  glossary term per quantity (§10.1);
- the stretch definitional relations need the rate chosen by direction
  (lifting versus lowering speed), which the method does not do (§10.2).

## 8. Implementation plan

| Phase | Work | Modules (proposed) | Done when |
|---|---|---|---|
| 0 | Expression parser; named assertions incl. aliases; enum datatypes; errors instead of truncation | `utils/expr_parser.py`, `stages/smt_check.py` | FCS-01 and TST-01 translate completely; cores show aliases (**done** 2026-11-30) |
| 1 | Data model; raw-graph fixture for the example (Appendix B, all files) | `model.py`, `tests/fixtures/x4/raw_*.parquet` (or CSV) | fixture validates |
| 2 | Graph reading (03): attribute parser, evidence spans, dedup | `stages/graph_reading.py` | fixture → `03_*.json` (**done** 2026-11-29, with phase 0's parser in `utils/expr_parser.py`) |
| 3 | Units, kinds, dimension inference, exact conversion | `stages/units.py`, `data/quantity_kinds.yaml` | table 7.1 SI column; *all-up weight* (earlier input) inferred as mass (**done** 2026-11-29: kinds, dimensions, inference and exact factors; the conversion of literals is stage 06) |
| 4 | Entity and observable alignment; remove post-merge | `stages/alignment.py`, `utils/embeddings.py` | groups as in §6.4; ablation reproduces old over-merge (**done** 2026-11-29; the old stages were removed on 2026-11-30, see below) |
| 5 | Relations; homogeneity check | `stages/normalisation.py`, `stages/relations.py`, `data/definitional_relations.yaml` (extensive kinds in `quantity_kinds.yaml`) | table 7.2 (**done** 2026-11-30, with phase-3 conversion; homogeneity is checked by stage 04's equation log) |
| 6 | Scenario checks, core minimisation and enumeration, report | `stages/smt_check.py` | §7.3 and §7.4 pass offline (**done** 2026-11-30; the "all files concatenated" row needs an LLM run) |
| 7 | GraphRAG changes (§6.1.2) and new prompt (Appendix A) | `graphrag_vectorizer.py`, `prompts/extract_graph.txt` | end-to-end run on `input/` gives raw records close to Appendix B and the verdicts of §7.3 (**done** 2026-11-30: neutral prompt with a kiln example, closed kind list, `out/x4_closed_kinds` 3/3 and 3/3) |
| 8 | Optional 03r resolution | `stages/resolution.py` | unresolved owners and symbols drop on harder inputs |
| 9 | Ablation switches | `runner.py`, `config.example.yaml` | each row of §7.4 reproducible by config (**mostly done**: `normalisation.convert_units`, `smt.exclude_relation_types`, `smt.exclude_aliases`, `alignment.disabled_rules`, `alignment.embedding_text`, `alignment.use_glossary`, `units.kind_embedding`; `scripts/rerun_stages.py --set` reruns stages 03–08 without LLM calls; open: "all files concatenated") |
| 10 | Remove the old pipeline end | `runner.py`, configs, README | default steps are stages 01–08 (**done** 2026-11-30) |
| 11 | Glossary as input document | `stages/glossary.py`, stages 04–08, `input/gls.txt` | §6.4a; GLOSS labels in cores (**done** 2026-11-30) |
| 12 | Prompt leak check; kind words (closed list, fallback rules, table review) | `scripts/check_prompt_leak.py`, `stages/units.py`, `quantity_kinds.yaml` | leak check passes for prompt and YAML; §6.2.1 (**done** 2026-11-30) |
| 13 | Robust owners of totals and system mapping without glossary (task steps 2, 3) | `stages/alignment.py` | open; not needed on the current input |
| 14 | Large synthesized benchmarks (size ladder) | `scripts/make_ladder.py`, `benchmarks/ladder/`, `benchmarks/ds_*` | planted conflicts embedded in specifications of growing size, ground truth checked by the oracle (**done** 2026-12-01 for 43 and 313 statements, §7.7; 3013 generated, not run) |

Phase 10 (2026-11-30): the stages observable, synonym, ontology,
normalization (natural-language rewriting), consistency and equivalence are
removed (`stages/observables.py`, `synonyms.py`, `ontology.py`,
`normalized_specification.py`, `smt_consistency.py`, `smt_equivalence.py`,
the `synonyms` config section, `scripts/loadObservablesFromJson.py`). They are
in git history (commit 24212da and earlier) for the comparison with the
earlier paper. The default steps are cleaning, vectorization, graph_reading,
units, alignment, constraints, relations, smt_check; visualization (PlantUML
diagram of GraphRAG's merged graph) stays as an optional step. The API cost
report is appended to `08_smt/report.txt`.

Phases 0–6 need no API calls. Phase 7 is where the main empirical risk lies,
so the GraphRAG part of it comes **first** (order revised 2026-11-29):

1. Phase 7a: new prompt and GraphRAG settings; run cleaning and extraction
   only (`scripts/run_extraction.py`, optionally several runs); read the raw
   records per file (`scripts/dump_raw_graph.py`, built on the first part of
   stage 03 in `stages/graph_reading.py`). Compare with Appendix B and adjust
   the prompt.
2. Phase 1 then freezes one real raw output as the fixture, instead of
   hand-writing all of Appendix B.
3. Phases 0, 2–6 follow offline on that fixture; phase 7 ends with the
   end-to-end run.

**Phase 7a trial (2026-11-29), three runs per input version, about $0.05–0.10
per run.** On the original wording, units, the RELATION record, FCS-01's
`when_text`, multiplicity 4 and `parts_complete=yes` were stable, but the
ambiguous sentences varied: the motor contained the propeller (1 of 3 runs),
PRS-02 lost its per-unit reading (1 of 3), and the total thrust got an owner
edge from the propulsion unit (1 of 3). After rewording the input (§10.1)
these variations disappeared in all three runs: every observable has a stated
owner, PRS-02 is per instance, the propulsion unit contains motor, propeller
and speed controller, and TST-01 gives `= 15[s]`. What still varies is
harmless: observable names, `stated=yes/no` on an edge whose owner is the same,
and `parts_complete` of the propulsion unit (whose part masses are unknown
anyway). The LLM once wrote a SYSTEM record without its last two keys (1 of 3
runs); graph reading flags it.

The earlier stages (`observables.py`, `ontology.py`, `synonyms.py`,
`smt_consistency.py`, `normalized_specification.py`, `smt_equivalence.py`)
were removed in phase 10; `visualization.py` stays as an optional step.

## 9. Consequences for the paper

**Status (2026-11-30): not yet applied to the paper.** Since this list was
written the running example changed again: it has a glossary (`gls.txt`),
the documents use one term per thing (*drone*, *battery pack*, *take-off
mass* instead of *all-up weight (AUW)*), and conflict 1's core has the
glossary entry `GLOSS-take_off_mass-…` instead of the alias. Listing 1 in
`paper/main.tex` already follows `input/` (now 12 pages); the text around
the "Terminology" obstacle of conflict 1, the *weight*-as-mass argument and
the "all-up weight" example of §3.1 is stale. The prompt's example is a kiln
(Appendix A), and the kind list is closed.

- **Terminology:** use "observable" throughout (§0), define it once via the
  VIM, and drop the footnote that equates quantities with RAG4C's observables.
  Keep "quantity" only in standard terms (kind of quantity, extensive
  quantity, ISQ, defining equation). "Observable" also covers enumerated
  observables, which express scenarios; "quantity" would not. Readers from
  control engineering may associate "observable" with observability, so the
  definition should come early (introduction or §3.1). "Quantity mention"
  becomes **observable occurrence**, and the alignment α : M → Q becomes
  α : Occ → Obs (§3.1 and §3.3 of the paper).
- §3.2 (extraction): one GraphRAG pass with structured records, units as
  written, raw per-chunk records for provenance; optional retrieval-augmented
  resolution. Listing 2 should show the new record types (shortened Appendix A).
- §3.3: alignment is **dimension- and structure-aware** (owner, part–whole,
  aggregation, statistic), with entities aligned first; replace the "take-off
  mass" vs. "maximum take-off mass" example (it is separated by the statistic,
  not the dimension).
- §3.4: the grammar actually used; fresh non-negative variables for parts
  without an observable; scope and carried loads; the refined condition (iii)
  for definitional relations.
- §3.4/§3.5: scenario realisability (checking Φ ∧ S per scenario); aliases kept
  as named equalities for uncertain merges.
- §4.1: Python version (README: GraphRAG 3.3.0 requires Python < 3.14; the
  paper says 3.14).
- Running example: Listing 1 must follow the reworded files in `input/`
  (unambiguous input, §10.1):
  - SD: "… and four identical propulsion units. The quadcopter has no other
    components. Each propulsion unit consists of a motor, a propeller, and a
    speed controller. The payload is carried in the payload bay; it is not a
    component of the quadcopter."
  - PRS-02: "of *each* propulsion unit".
  - SYS-01: "a payload *with a mass of* 1.5 kg"; SYS-02: "including *the*
    payload".
  - FCS-01: "With the payload on board, the thrust-to-weight ratio *of the
    drone*, TWR = T/(m*g), shall be at least 2, where T is the total maximum
    static thrust of all propulsion units *of the drone*, m *is* the all-up
    weight (AUW) *of the drone*, and g = 9.81 m/s^2." ("rated" is gone.)
  - TST: the section becomes a *Test Report*, and TST-01 says "each propeller
    *completed* 2400 revolutions *in* 15 s", which matches ΔN = 2400 and
    Δt = 15 s in §3.4.

  The paper also uses `m_pl = 1.5 kg` as the guard for FCS-01 in §3.4 and
  `(= m_pl 1.5)` in Listing 3; the condition is now the scenario
  `payload_on_board`. Add the alias to the core of conflict 1 (§7.3), and
  state the unambiguity assumption in §3 or the threats to validity.
- Limitations section: snapshot semantics, non-additive quantities, named
  reference values (§10.2).

## 10. Decisions, limitations and remaining risks

### 10.1 Decisions

- **Assumption: the input documents are unambiguous.** Every statement has
  exactly one reading for a careful human reader who has all documents. This
  is a precondition of the approach, not something it repairs. In practice:
  - the owner of every observable is named ("the take-off mass *of the
    drone*"), and per-item versus total values are explicit ("*each*
    propulsion unit", "the total … of all propulsion units");
  - part lists say which item has which parts and whether the list is
    complete ("Each propulsion unit consists of …", "no other components");
  - a stated value is distinguishable from a capacity or a bound ("a payload
    *with a mass of* 1.5 kg");
  - a requirement is distinguishable from a reported result ("shall" versus a
    test report in the past tense), and an exact duration from a bound ("in
    15 s" versus "within 15 s").

  What the approach *does* handle (with or without a glossary) is variation
  between documents that is not ambiguity: different names for the same thing (*drone* / *X4 delivery
  quadcopter*, *all-up weight* / *take-off mass*), different units (g, kg,
  kgf), a kind word that the context settles (*weight* used as a mass, fixed
  by the formula of FCS-01), and relations that no document states. The first
  extraction trial (§8) showed what ambiguous wording costs: the LLM read
  "each a motor with propeller and speed controller" as the motor containing
  the propeller, and dropped the per-unit reading of "the maximum static
  thrust of *a* propulsion unit" in one of three runs. The example in `input/`
  was reworded accordingly (2026-11-29).
- **Assumption: a glossary of the terms is part of the input, and the
  documents use its terms** (2026-11-30). This follows practice
  (ISO/IEC/IEEE 29148, "definitions, acronyms and abbreviations") and puts
  the focus of the evaluation on what the paper contributes: constraints
  implied by units and by the system structure. The glossary is optional
  (`use_glossary: false`), and naming variation without a glossary is still
  handled by the alignment (ALIAS, §6.4), but it is not what the running
  example tests. The glossary is read by GraphRAG like every other file; its
  records only define terms (§6.4a).
  **The glossary is assumed to be good enough** (decision 2026-11-30): it
  covers the terms the documents use and its definitions are correct. Its
  checks (unmapped glossary systems, glossary structure versus the system
  description, glossary–document conflicts) are diagnostics in the report,
  not part of what is evaluated, and are not made more robust. Known noise
  of this kind: systems that only definitions mention (castor, nut) and the
  phrase match of *travel* inside *travel duration* (§7.5).
- **Closed list of kind names in the prompt**, generated from
  `quantity_kinds.yaml`, with `other:` for the rest (§6.2.1).
- **Rated payload.** Removed from the example: FCS-01 now says "With the
  payload on board", which becomes a scenario (§7.2).
- **State qualifiers** ("take-off", "all-up", "empty", "maximum take-off"):
  decided by the embeddings only. No domain list.
- **Owners.** Taken from the text where stated, from the structure for totals,
  from the LLM's inference otherwise, and from the root as the last resort
  (§6.3).

- **Benchmarks must meet the input assumption** (2026-12-01). When a
  benchmark violates it (statements without the owner of their quantity,
  glossary entries that describe things, owners that differ from the
  glossary's), the benchmark is corrected, not the code: the evaluation shows
  that the approach works under its assumptions, not that it repairs any
  input (§7.7).

### 10.2 Limitations (to state in the paper)

- **Only relations from units and structure.** Other relations a reader may
  infer are not derived: whole-number quantities (a count cannot lie strictly
  between 3 and 4), shares that add up to 100 % (cache hits and misses),
  inclusion (a thread pool within all threads), or engineering relations
  (displacement from bore and stroke). The LLM alone found such relations in
  the first ds_3000 padding (§7.7).

- **Non-additive quantities.** Forces, voltages, pressures and temperatures
  are summed only when the text states the sum ("total thrust of all
  propulsion units"), never by the composition rule.
- **Named reference values.** Values that a document defines by name and
  another document uses by that name ("rated payload", "nominal load") are not
  resolved.
- **Snapshot semantics.** Each observable is one variable in the SMT problem,
  so each check describes one moment in one scenario (Φ ∧ S, §6.7).
  Requirements on the same observable in different scenarios are fine:
  "voltage ≥ 12 V in cruise" and "voltage ≤ 10 V at the end of the mission"
  are checked in separate scenarios and do not conflict. Statements that
  relate values at *different* moments cannot be expressed: "the voltage drops
  by at most 2 V during the test", "the speed is reached within 5 s after
  take-off". The one exception is the mean over an interval, which the
  definitional relations handle with a derived observable (conflict 2). The
  synthetic benchmarks should avoid such statements, or include a few as known
  limitations.
- **Affine quantities.** Differences of temperatures in °C are not supported.
- **Combinations of conditions are not checked.** Each scenario is checked on
  its own (Φ ∧ S, §6.7): this keeps conditional requirements from being
  satisfied vacuously and keeps the values of different tests apart, but a
  conflict that arises only when two conditions hold together (an operating
  state and a vehicle variant) is missed. Tests exclude each other; states
  and variants may combine. A pairwise check would need to know which
  conditions can co-occur (from the documents, or a rule such as "tests are
  exclusive").
- **Qualifiers of direction or phase** ("upwards" / "downwards" travel, the
  lifting / lowering test) are not distinguished unless the glossary names
  the quantities separately: two such occurrences with the same owner, kind
  and statistic may be merged by the embeddings (with confidence high, so
  without a label in cores), and a test cannot be tied to one of several rate
  observables of the same system (medical stretch conflict C2).
- **Charge is not always additive.** `quantity_kinds.yaml` marks electric
  charge as extensive, which holds for cells in parallel but not in series
  (series cells share the charge, their energies add). The benchmarks use
  energy; the table entry needs a condition or removal.
- **Rules found on one benchmark.** The count patterns, the head rule, the
  glossary matching and the table review were written while inspecting X4
  runs, although each is stated in general terms and checked by the leak
  check; they need validation on a second domain.
- **Embedding fallback for kind words is weak for bare words.** For "thrust"
  the nearest kind names are pressure, torque, force; the margin rule
  abstains. The closed list in the prompt is what resolves such words.
- **Glossary matching is phrase containment.** A document term that does not
  contain the glossary term (an abbreviation, a reordered phrase) is not
  matched; synonyms listed in a glossary entry are not used yet.

### 10.3 Remaining risks

- **Extraction reliability.** Everything after step 2 is only as good as the
  attributes the LLM writes, and we do not yet know how reliably current LLMs
  fill them. Each mistake has a specific effect:
  - CONTAINS without `multiplicity=4`: the composition counts one propulsion
    unit instead of four, and conflict 1 may be missed.
  - `parts_complete=yes` for an open list ("includes"): the composition
    becomes an equality instead of a lower bound and may cause a false alarm.
  - `statistic=max` missing on "maximum static thrust": nothing separates it
    from a nominal thrust of the same unit, so the two may be merged.
  - A missing owner: the root default applies, and the occurrence may be merged
    with a root-level observable of the same kind (shown as a named alias in
    cores).

  Mitigation: the few-shot example, closed vocabularies, confidence flags,
  early trial runs of the prompt (phase 7), and measuring extraction accuracy
  separately in the evaluation (RQ1).
- **Dependence on GraphRAG internals.** GraphRAG stores only name, type and
  description for an entity. The design puts all attributes into the
  description text and reads them from the raw snapshot. This works with
  GraphRAG 3.3: its parser and the few-shot example were checked for this note.
  A later version could change the parser, drop the raw snapshot, or rewrite
  descriptions, and attributes would then be lost without an error.
  `pyproject.toml` allows any 3.x (`>=3.3.0,<4.0.0`); `poetry.lock` pins the
  exact version. Pin GraphRAG to 3.3.x, and add a test that parses the prompt's
  own example with GraphRAG's parser. Fallback: call the LLM directly with the
  same prompt and parse the response ourselves.

## Appendix A. Draft prompt for `prompts/extract_graph.txt`

Placeholders: `{tuple_delimiter}`, `{record_delimiter}` and
`{completion_delimiter}` are replaced by `graphrag_vectorizer._update_prompts`;
`{input_text}` is filled by GraphRAG; `{kind_list}` is filled by
`graphrag_vectorizer.fill_prompt` with the kind names of `quantity_kinds.yaml`.
The prompt must contain no other braces.

```text
-Goal-
Extract a knowledge graph from one section of an engineering specification (system descriptions, requirements, test specifications). The graph is used to check whether the numerical requirements of different documents can be satisfied together.
Extract only what the text states. Never convert units, never compute or simplify values, and never add knowledge that is not in the text.

-Record format-
Entity:       ("entity"{tuple_delimiter}<name>{tuple_delimiter}<type>{tuple_delimiter}<attributes>)
Relationship: ("relationship"{tuple_delimiter}<source>{tuple_delimiter}<target>{tuple_delimiter}<TYPE>: <attributes>{tuple_delimiter}<strength 1-10>)
<attributes> is a single line of key=value pairs separated by " ; ". Write every listed key, in the listed order; write none for an unknown or absent value. The key evidence is always last; its value is the exact sentence or phrase from the text that supports the record, copied verbatim. Never use line breaks inside a record.

-Entity types-
SYSTEM: a system, subsystem, component, or a physical item that is carried or handled (for example a tool or a container).
  keys: definition ; parts_complete ; evidence
  parts_complete = yes only if the text states that the listed parts are all of its parts (for example "it has no further parts"); no if the text says the list is not exhaustive ("includes", "such as"); otherwise unknown.
OBSERVABLE: a property whose value a statement constrains, measures, or defines. It is either numerical (mass, force, speed, duration, count, ratio) or enumerated (mode, test, phase).
  keys: term ; kind ; statistic ; aggregation ; over ; state ; scope ; symbol ; unit_as_written ; enum_type ; definition ; evidence
REQUIREMENT: a numbered statement: a requirement, a stated fact, or a reported test result. Its name is its identifier exactly as written.
  keys: modality ; when ; when_text ; then ; evidence
RELATION: a numerical relation between observables that the text states, as a formula or in words. Its name is <statement identifier>_R<n>, or <document abbreviation>_R<n> if there is no identifier.
  keys: expression ; symbols ; when ; when_text ; evidence
ENUMTYPE: the set of named values of an enumerated observable.
  keys: values ; evidence

-Observable keys-
term: the noun phrase that names the observable in the text, as written.
kind: the kind of quantity, one of: {kind_list}. If none of these fits, write other:<the kind in plain words>. Write only what the text determines: if the name is a word that can denote several kinds of quantity (for example "load", which can be a mass or a force, or "capacity", which can be a charge or a volume) and the text does not say which, write other:<that word>.
statistic: max, min, mean, nominal or rated, only if this word is part of the observable's name ("maximum operating pressure" gives max, "peak current" gives max). A bound stated by the requirement ("shall not exceed", "at least") is not a statistic.
aggregation: per_instance if the value holds for each one of several items ("each pump"); total if the value is the sum over several items ("the combined power of all heaters"); otherwise none.
over: for aggregation=total, the name of the item that is summed over; otherwise none.
state: a condition or phase that is part of the name, for example idle, cold-start, fully charged; otherwise none.
scope: items that the text explicitly says are included in or excluded from the value, written +item or -item ("including the cables" gives +cables, "without packaging" gives -packaging); otherwise none.
symbol: the symbol the text uses for the observable, for example T or m; otherwise none.
unit_as_written: the unit used with this observable in the text, exactly as written (mm, bar, psi, mA·h, km/h, °C); none if no unit is written.
enum_type: for an enumerated observable, the name of its ENUMTYPE; otherwise none.

-Requirement keys-
modality: shall for an obligation; fact for a stated value ("it weighs", "it is rated at"); test for a reported test result or measurement.
when: the applicability condition as a formula over observables, if it can be expressed that way; otherwise none.
when_text: the applicability condition as written; none if the statement is unconditional.
then: the constraint as a formula. Write only the constraint itself. A formula that relates observables goes into a RELATION record. A sum over several items is expressed by an observable with aggregation=total; do not write it out and do not multiply by a number of items.

-Relation keys-
expression: the formula exactly as written; for a relation stated in words, a formula over symbols that says the same.
symbols: a comma-separated list of symbol:binding, where binding is the name of an OBSERVABLE record from this text, or a constant value with its unit in square brackets (U:230[V]).

-Formulas-
Operands are observable names; numbers; numbers with a unit, written value[unit] with the unit exactly as in the text (250[mm], 3.5[bar], 120[km/h], 30[min]); and enumeration values in UPPER_SNAKE_CASE.
A number written without a unit stays a bare number. Counts are bare numbers: "500 cycles" gives 500, and the counted thing goes into the kind of the observable.
Operators: AND, OR, NOT, IMPLIES, IFF; <, <=, >, >=, =, !=; +, -, *, /, ^; parentheses.
"at least" gives >=; "at most" and "shall not exceed" give <=; "less than" gives <; "between a and b" gives >= a AND <= b.

-Relationship types-
CONTAINS: whole -> part. keys: multiplicity ; identical ; evidence. multiplicity is the number of such parts, or none; identical is yes, no or unknown.
CARRIES: carrier -> carried item. keys: evidence
HAS_OBSERVABLE: system -> observable that is a property of this system. keys: stated ; evidence. stated=yes if the text says explicitly that the observable belongs to this system; stated=no if the text names the system but you infer from the context that the observable belongs to it. If the system is not named in this text, or you cannot tell, omit the relationship.
COVERS: requirement -> observable that the requirement constrains. keys: evidence
PRODUCES: system -> signal or flow it outputs. keys: evidence
CONSUMES: system -> signal or flow it takes as input. keys: evidence

-Naming rules-
Names are in snake_case and built from the words of this text (chamber_volume, standby_current).
Do not rename an observable to match terms that other documents might use, and do not merge observables that this text names differently.
Include the system in an observable name if the text names it (heating_element_rated_power).
Write one OBSERVABLE record per distinct observable in this text, even if several statements mention it.
Use requirement identifiers exactly as written; never invent identifiers.

-Steps-
1. Output all entities, then all relationships.
2. Use {record_delimiter} between records.
3. End with {completion_delimiter}.

-Example-
Input:
=== Kiln Description ===
The kiln is made up of a firing chamber, a lid and three identical heating elements. It has no further parts. Ware is placed in the firing chamber.
=== Heating Requirements (HTR) ===
HTR-02: Each heating element shall have a rated power of at least 2.5 kW.
HTR-05: In glaze firing, the element power P = U * I shall not exceed 3.2 kW, where I is the element current and U = 230 V is the supply voltage.
HTR-08: The combined power of all three heating elements shall not exceed 9 kW.

Output:
("entity"{tuple_delimiter}kiln{tuple_delimiter}SYSTEM{tuple_delimiter}definition=Kiln with a firing chamber, a lid and three heating elements ; parts_complete=yes ; evidence=It has no further parts.){record_delimiter}
("entity"{tuple_delimiter}firing_chamber{tuple_delimiter}SYSTEM{tuple_delimiter}definition=Chamber of the kiln in which ware is placed ; parts_complete=unknown ; evidence=The kiln is made up of a firing chamber){record_delimiter}
("entity"{tuple_delimiter}lid{tuple_delimiter}SYSTEM{tuple_delimiter}definition=Lid of the kiln ; parts_complete=unknown ; evidence=a lid){record_delimiter}
("entity"{tuple_delimiter}heating_element{tuple_delimiter}SYSTEM{tuple_delimiter}definition=One of three identical heating elements of the kiln ; parts_complete=unknown ; evidence=three identical heating elements){record_delimiter}
("entity"{tuple_delimiter}ware{tuple_delimiter}SYSTEM{tuple_delimiter}definition=Items placed in the firing chamber ; parts_complete=unknown ; evidence=Ware is placed in the firing chamber.){record_delimiter}
("entity"{tuple_delimiter}heating_element_rated_power{tuple_delimiter}OBSERVABLE{tuple_delimiter}term=rated power ; kind=power ; statistic=rated ; aggregation=per_instance ; over=none ; state=none ; scope=none ; symbol=none ; unit_as_written=kW ; enum_type=none ; definition=Rated power of each heating element ; evidence=Each heating element shall have a rated power of at least 2.5 kW.){record_delimiter}
("entity"{tuple_delimiter}heating_element_power{tuple_delimiter}OBSERVABLE{tuple_delimiter}term=element power ; kind=power ; statistic=none ; aggregation=none ; over=none ; state=none ; scope=none ; symbol=P ; unit_as_written=kW ; enum_type=none ; definition=Power drawn by a heating element ; evidence=the element power P = U * I shall not exceed 3.2 kW){record_delimiter}
("entity"{tuple_delimiter}heating_element_current{tuple_delimiter}OBSERVABLE{tuple_delimiter}term=element current ; kind=electric current ; statistic=none ; aggregation=none ; over=none ; state=none ; scope=none ; symbol=I ; unit_as_written=none ; enum_type=none ; definition=Electric current through a heating element ; evidence=I is the element current){record_delimiter}
("entity"{tuple_delimiter}heating_element_total_power{tuple_delimiter}OBSERVABLE{tuple_delimiter}term=combined power of all three heating elements ; kind=power ; statistic=none ; aggregation=total ; over=heating_element ; state=none ; scope=none ; symbol=none ; unit_as_written=kW ; enum_type=none ; definition=Sum of the powers of the heating elements ; evidence=The combined power of all three heating elements shall not exceed 9 kW.){record_delimiter}
("entity"{tuple_delimiter}firing_mode{tuple_delimiter}OBSERVABLE{tuple_delimiter}term=firing ; kind=enumeration ; statistic=none ; aggregation=none ; over=none ; state=none ; scope=none ; symbol=none ; unit_as_written=none ; enum_type=firing_type ; definition=Current kind of firing ; evidence=In glaze firing){record_delimiter}
("entity"{tuple_delimiter}firing_type{tuple_delimiter}ENUMTYPE{tuple_delimiter}values=GLAZE ; evidence=In glaze firing){record_delimiter}
("entity"{tuple_delimiter}HTR-02{tuple_delimiter}REQUIREMENT{tuple_delimiter}modality=shall ; when=none ; when_text=none ; then=heating_element_rated_power >= 2.5[kW] ; evidence=HTR-02: Each heating element shall have a rated power of at least 2.5 kW.){record_delimiter}
("entity"{tuple_delimiter}HTR-05{tuple_delimiter}REQUIREMENT{tuple_delimiter}modality=shall ; when=firing_mode = GLAZE ; when_text=In glaze firing ; then=heating_element_power <= 3.2[kW] ; evidence=HTR-05: In glaze firing, the element power P = U * I shall not exceed 3.2 kW, where I is the element current and U = 230 V is the supply voltage.){record_delimiter}
("entity"{tuple_delimiter}HTR-05_R1{tuple_delimiter}RELATION{tuple_delimiter}expression=P = U * I ; symbols=P:heating_element_power, U:230[V], I:heating_element_current ; when=none ; when_text=none ; evidence=P = U * I){record_delimiter}
("entity"{tuple_delimiter}HTR-08{tuple_delimiter}REQUIREMENT{tuple_delimiter}modality=shall ; when=none ; when_text=none ; then=heating_element_total_power <= 9[kW] ; evidence=HTR-08: The combined power of all three heating elements shall not exceed 9 kW.){record_delimiter}
("relationship"{tuple_delimiter}kiln{tuple_delimiter}firing_chamber{tuple_delimiter}CONTAINS: multiplicity=1 ; identical=unknown ; evidence=The kiln is made up of a firing chamber{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}kiln{tuple_delimiter}lid{tuple_delimiter}CONTAINS: multiplicity=1 ; identical=unknown ; evidence=a lid{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}kiln{tuple_delimiter}heating_element{tuple_delimiter}CONTAINS: multiplicity=3 ; identical=yes ; evidence=three identical heating elements{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}firing_chamber{tuple_delimiter}ware{tuple_delimiter}CARRIES: evidence=Ware is placed in the firing chamber.{tuple_delimiter}8){record_delimiter}
("relationship"{tuple_delimiter}heating_element{tuple_delimiter}heating_element_rated_power{tuple_delimiter}HAS_OBSERVABLE: stated=yes ; evidence=Each heating element shall have a rated power{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}heating_element{tuple_delimiter}heating_element_power{tuple_delimiter}HAS_OBSERVABLE: stated=yes ; evidence=the element power{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}heating_element{tuple_delimiter}heating_element_current{tuple_delimiter}HAS_OBSERVABLE: stated=yes ; evidence=the element current{tuple_delimiter}9){record_delimiter}
("relationship"{tuple_delimiter}kiln{tuple_delimiter}firing_mode{tuple_delimiter}HAS_OBSERVABLE: stated=no ; evidence=In glaze firing, the element power{tuple_delimiter}5){record_delimiter}
("relationship"{tuple_delimiter}HTR-02{tuple_delimiter}heating_element_rated_power{tuple_delimiter}COVERS: evidence=Each heating element shall have a rated power of at least 2.5 kW.{tuple_delimiter}10){record_delimiter}
("relationship"{tuple_delimiter}HTR-05{tuple_delimiter}heating_element_power{tuple_delimiter}COVERS: evidence=the element power P = U * I shall not exceed 3.2 kW{tuple_delimiter}10){record_delimiter}
("relationship"{tuple_delimiter}HTR-05{tuple_delimiter}firing_mode{tuple_delimiter}COVERS: evidence=In glaze firing{tuple_delimiter}6){record_delimiter}
("relationship"{tuple_delimiter}HTR-08{tuple_delimiter}heating_element_total_power{tuple_delimiter}COVERS: evidence=The combined power of all three heating elements shall not exceed 9 kW.{tuple_delimiter}10)
{completion_delimiter}

-Real Data-
Text: {input_text}
Output:
```

Notes on the example (a kiln, chosen because no benchmark is about one; the
leak check passes):

- `firing_mode` gets an inferred owner (`stated=no`): the text names the
  kiln only through its parts and does not say whose firing it is.
- `heating_element_total_power` gets no HAS_OBSERVABLE edge. As a total over
  the heating elements, its owner follows from CONTAINS (§6.3, rule 2).
- HTR-05 keeps the firing condition in the requirement. The formula `P = U *
  I` is an unconditional relation; the condition belongs to the bound. The
  element current has no unit in the text (`unit_as_written=none`); its
  dimension follows from the formula.
- HTR-08 says "combined power of all three heating elements" and is written
  as an aggregation; the formula is not expanded to `3 * …`.
- The rated power (HTR-02, per element) and the element power (HTR-05) are
  separate observables, because the text names them differently.

## Appendix B. Expected raw records for the tricky files

Abbreviated (`|` stands for `{tuple_delimiter}`; evidence shortened). The
remaining files (`mrs`, `ers`, `prs`, `sys`) follow the same pattern and
complete the fixture. The records are for the reworded, unambiguous example
(§10.1) as of 2026-11-29, before the glossary (FCS-01 still says *all-up
weight*, the system description *quadcopter*); phase 1 froze real runs as
fixtures instead of these (current: `tests/fixtures/x4_v3`).

`des.txt`:

```text
("entity"|x4_delivery_quadcopter|SYSTEM|definition=Delivery quadcopter ; parts_complete=yes ; evidence=The quadcopter has no other components.)
("entity"|airframe|SYSTEM|definition=Airframe with an integrated payload bay ; parts_complete=unknown ; evidence=an airframe with an integrated payload bay)
("entity"|payload_bay|SYSTEM|definition=Payload bay integrated in the airframe ; parts_complete=unknown ; evidence=an integrated payload bay)
("entity"|battery_pack|SYSTEM|… ; evidence=a battery pack)
("entity"|propulsion_unit|SYSTEM|definition=One of four identical propulsion units ; parts_complete=yes ; evidence=Each propulsion unit consists of a motor, a propeller, and a speed controller.)
("entity"|motor|SYSTEM|…)  ("entity"|propeller|SYSTEM|…)  ("entity"|speed_controller|SYSTEM|…)
("entity"|payload|SYSTEM|definition=Payload carried in the payload bay, not a component of the quadcopter ; parts_complete=unknown ; evidence=The payload is carried in the payload bay; it is not a component of the quadcopter.)
("relationship"|x4_delivery_quadcopter|airframe|CONTAINS: multiplicity=1 ; identical=unknown ; evidence=…|9)
("relationship"|x4_delivery_quadcopter|battery_pack|CONTAINS: multiplicity=1 ; identical=unknown ; evidence=…|9)
("relationship"|x4_delivery_quadcopter|propulsion_unit|CONTAINS: multiplicity=4 ; identical=yes ; evidence=four identical propulsion units|9)
("relationship"|airframe|payload_bay|CONTAINS: multiplicity=1 ; identical=unknown ; evidence=an integrated payload bay|9)
("relationship"|propulsion_unit|motor|CONTAINS: multiplicity=1 ; …)  (same for propeller, speed_controller)
("relationship"|payload_bay|payload|CARRIES: evidence=The payload is carried in the payload bay|8)
```

`fcs.txt`:

```text
("entity"|drone|SYSTEM|definition=Drone ; parts_complete=unknown ; evidence=the thrust-to-weight ratio of the drone)
("entity"|propulsion_unit|SYSTEM|definition=Propulsion unit of the drone ; parts_complete=unknown ; evidence=all propulsion units of the drone)
("entity"|thrust_to_weight_ratio|OBSERVABLE|term=thrust-to-weight ratio ; kind=ratio ; statistic=none ; aggregation=none ; over=none ; state=none ; scope=none ; symbol=TWR ; unit_as_written=none ; enum_type=none ; definition=… ; evidence=the thrust-to-weight ratio of the drone, TWR = T/(m*g))
("entity"|total_maximum_static_thrust|OBSERVABLE|term=total maximum static thrust of all propulsion units ; kind=force ; statistic=max ; aggregation=total ; over=propulsion_unit ; state=none ; scope=none ; symbol=T ; unit_as_written=none ; … ; evidence=T is the total maximum static thrust of all propulsion units of the drone)
("entity"|all_up_weight|OBSERVABLE|term=all-up weight (AUW) ; kind=weight ; statistic=none ; aggregation=none ; over=none ; state=all-up ; scope=none ; symbol=m ; unit_as_written=none ; … ; evidence=m is the all-up weight (AUW) of the drone)
("entity"|FCS-01|REQUIREMENT|modality=shall ; when=none ; when_text=With the payload on board ; then=thrust_to_weight_ratio >= 2 ; evidence=FCS-01: …)
("entity"|FCS-01_R1|RELATION|expression=TWR = T/(m*g) ; symbols=TWR:thrust_to_weight_ratio, T:total_maximum_static_thrust, m:all_up_weight, g:9.81[m/s^2] ; when=none ; when_text=none ; evidence=TWR = T/(m*g))
("relationship"|drone|thrust_to_weight_ratio|HAS_OBSERVABLE: stated=yes ; evidence=the thrust-to-weight ratio of the drone|9)
("relationship"|drone|total_maximum_static_thrust|HAS_OBSERVABLE: stated=yes ; evidence=all propulsion units of the drone|9)
("relationship"|drone|all_up_weight|HAS_OBSERVABLE: stated=yes ; evidence=the all-up weight (AUW) of the drone|9)
("relationship"|FCS-01|thrust_to_weight_ratio|COVERS: evidence=…|10)
```

All three observables are owned by the drone (stated); entity alignment maps
the drone to the root. For T, rule 2 (total over propulsion_unit) gives the
same owner. There is no HAS_OBSERVABLE edge from propulsion_unit to T.

`tst.txt`:

```text
("entity"|propeller|SYSTEM|… ; evidence=each propeller)
("entity"|propeller_revolutions|OBSERVABLE|term=revolutions ; kind=number of revolutions ; statistic=none ; aggregation=per_instance ; over=none ; … ; unit_as_written=none ; … ; evidence=each propeller completed 2400 revolutions)
("entity"|propeller_revolution_duration|OBSERVABLE|term=none ; kind=duration ; … ; aggregation=per_instance ; … ; unit_as_written=s ; … ; evidence=completed 2400 revolutions in 15 s)
("entity"|test|OBSERVABLE|term=endurance test ; kind=enumeration ; … ; enum_type=test_type ; …)
("entity"|throttle|OBSERVABLE|term=full throttle ; kind=enumeration ; … ; enum_type=throttle_type ; …)
("entity"|test_type|ENUMTYPE|values=ENDURANCE ; …)  ("entity"|throttle_type|ENUMTYPE|values=FULL ; …)
("entity"|TST-01|REQUIREMENT|modality=test ; when=test = ENDURANCE AND throttle = FULL ; when_text=In the endurance test at full throttle ; then=propeller_revolutions = 2400 AND propeller_revolution_duration = 15[s] ; evidence=TST-01: …)
("relationship"|propeller|propeller_revolutions|HAS_OBSERVABLE: stated=yes ; evidence=each propeller completed 2400 revolutions|9)
("relationship"|TST-01|propeller_revolutions|COVERS: …|10)  ("relationship"|TST-01|propeller_revolution_duration|COVERS: …|10)
```
