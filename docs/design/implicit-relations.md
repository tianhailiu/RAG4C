# Design note: implicit relations proposed by the LLM, checked by code and solver

Status: describes the implementation on branch `redesign-implicit-relations`,
2026-12-02. It replaces the rule-based approach of
`units-and-implicit-relations.md` (tag `rules-v1`), whose modules are still in
the repository but are no longer called by the pipeline. It is written as a
source for the approach section of the paper; section 13 lists what the paper
can and cannot claim.

## 1. Idea

Conflicts between numerical requirements often depend on relations that nobody
wrote down: the mass of a whole is the sum over its parts, the thrust of all
units is four times the thrust of one, the number of revolutions is the
rotational speed times the duration.

- The **LLM supplies knowledge**: it extracts what the text states, and proposes
  the relations that the text does not state but that must hold.
- **Code checks** the proposals against dimensions and the system structure, and
  joins records that denote the same thing.
- The **solver decides**: all values are converted to SI exactly, and an SMT
  solver checks each scenario. A conflict comes with one minimal core.

The LLM never converts a number, never computes, and gives no verdict.

## 2. Pipeline

```
input files ──► merged document ──► text units (system description in front of each)
                                        │
 02  GraphRAG extraction (LLM)          ▼
     systems, observables, requirements, relations, part-of, carries
                                        │
 03  reading            names, formulas, conditions; completeness check
 04  dimensions         dimension of every observable; consistency of formulas
 05a align systems      embedding, limited by the structure
 05b check relations    sums, totals, laws
 05c align observables  embedding, limited by system, dimension, relations
 08  SMT                exact SI, one check per scenario, one minimal core
                                        │
                                        ▼
     consistent (+ model) | conflict (+ minimal core, with the records it joins)
```

Only step 02 calls a chat model; 05a and 05c use text embeddings. Given the
extraction and the embeddings, the rest is deterministic up to the solver's
choice among several minimal cores or models.

The order in step 05 matters: the relation checks need the aligned part tree,
and the accepted relations in turn restrict the alignment of observables.

## 3. Input and text units

The files are merged into one document with a header per file
(`=== FILE: sys.txt ===`). GraphRAG splits it with its default settings
(1,200 tokens per text unit, overlap 100, one gleaning round). The system
description is not part of the merged text: it is put in front of **every** text
unit (GraphRAG's `prepend_metadata`), so each unit knows the parts and their
numbers. A small specification is a single text unit.

Assumptions:
- one file is the system description with the parts and their numbers;
- statements start with an identifier (`SYS-01:`), in requirement documents only:
  a test result is a statement of the requirement document of the requirement it
  meets, under its condition ("In the lifting test, ...");
- units are written as unit symbols;
- the focus is on hidden constraints, not on alignment: a statement names a quantity
  with the words of the requirement it meets ("the lifting speed of the mattress
  platform"). Aliases are still handled (section 7), but conservatively.

## 4. Extraction

GraphRAG runs with our prompt (`prompts/extract_graph_implicit.txt`). The records
per text unit are taken from GraphRAG's raw snapshot, before it merges or
summarises entities.

| Record | Content |
|---|---|
| SYSTEM | one phrase; also items that are carried or handled; no tests or modes |
| OBSERVABLE | one phrase and the SI unit in brackets: `Mass of one wheel [kg]` |
| REQUIREMENT | `when` ; `then` ; `evidence`, one per identifier |
| RELATION | `expression` ; `origin` (stated or implicit) ; `evidence` |
| CONTAINS | whole → part, with the number of parts |
| CARRIES | carrier → item that is carried but is not a part |
| HAS_OBSERVABLE | system → its observable |

Instructions that matter for the approach:

- **Units.** The LLM gives the SI unit of each *observable*. Numbers and units in
  *formulas* stay exactly as written: `lid_mass <= 90[g]`.
- **Conditions** belong in `when`, not in an observable: the pressure of a pump in
  a test is the observable pressure of the pump.
- **Reuse.** Before writing a new record, the LLM checks whether an existing one
  denotes the same thing. If it is sure, it reuses the name and notes the other
  word ("also: ..."); if not, it writes a separate record.
- **No selection.** One REQUIREMENT record for every identifier; `then: none` if
  the statement has no numerical constraint.
- **Implicit relations** of three forms:
  1. *whole and parts*: `whole = a + 3 * b`, with carried items if the observable
     of the whole includes them; `>=` unless the text says that the parts are all;
  2. *several items*: `total = 3 * item`, one factor per level (`5 * 7 * item`);
  3. *law or defining equation*: `z = x * y`, `z = x / y`, with constants if
     needed; this includes `amount = rate * duration`.

  If a relation needs an observable that no text mentions (the mass of a part
  without a stated value), the LLM adds it.

## 5. Reading

For each text unit, formulas are parsed and their names are bound to the
OBSERVABLE records of the same unit.

- `when` becomes a **condition formula** if it compares known observables with
  values; otherwise it is a named **scenario** (`With the payload on board` →
  `payload_on_board`); absent means that the statement always applies.
- A name that a formula uses but that has no OBSERVABLE record is **created** and
  reported; its dimension is inferred (section 6).
- Slips of the format are repaired and reported (`key>`, a stray delimiter).
- **Completeness:** every identifier of the form `XXX-<number>` at the start of a
  line that has no REQUIREMENT record is reported. This reveals a shortened or
  cut-off answer.

Nothing is dropped silently: what cannot be read is listed as an issue.

## 6. Dimensions and SI

A dimension is a vector of rational exponents over the seven SI base dimensions.

- The dimension of an observable comes from its SI unit. If a statement compares
  it with a value in a unit of another dimension, the written unit counts and the
  mismatch is reported.
- The dimension of an observable without any unit (created, or the LLM left the unit
  out) is **inferred**: every comparison and sum is an equation between dimensions,
  solved as far as each has a single unknown (`count = rate * duration`).
- A formula is **consistent** if both sides of every comparison and all summands
  have the same dimension. An inconsistent formula is rejected: reported and not
  given to the solver.
- Conversion is exact, `si = factor * value + offset` with rational numbers
  (Pint). Offset units (°C) are allowed only where a value is compared directly
  with one observable.
- One revolution counts as 1 (ISO 80000-3), so `9000 rpm = 150 s^-1`. Turns and
  angles have the same dimension but differ by 2π; an observable given in both is
  rejected.

## 7. Alignment

Both levels use average-linkage clustering of embeddings of "name: text" with a
strict distance threshold, **0.10** for systems and for observables. Two systems
with the same name have distance 0, and so have two observables with the same name
and a common system. Pairs that may never share a cluster are vetoed, and a veto
holds for whole clusters.

**Systems.** Never in one cluster:
- a whole and its part, over any number of levels and clusters;
- two systems that one text unit lists as separate parts of one whole;
- a carried item and its carrier, or anything that contains the carrier.

The part-of relations of all units are combined on the clusters. If units give
different numbers for a part, the first counts and the difference is reported.

**Observables** are compared across all systems. Never in one cluster:
- different dimensions;
- no common system, and the structure keeps their systems apart (whole and part,
  parts of one whole, carried item and carrier);
- both in one accepted relation, or in one statement;
- one measured in turns and the other in angles.

The third rule is the link between the two techniques: a relation shows that its
observables differ. Merging the two sides of `T_total = 4 * T` would give
`T = 4 * T` and force `T = 0`.

All joins are treated alike, whether by name or by embedding: a same name can mean
different things as well. A join makes its records one solver variable; the report
lists the joined records of every conflict.

**Why strict.** A wrong join costs more than a missing one: a join that contradicts
the unconditional statements (`minor_frame_interval = major_frame_interval`, so 50 Hz
= 1 Hz) makes every check unsatisfiable with the same core and hides all other
conflicts; a missing join loses one conflict. Embeddings cannot separate the two
cases: on the X-38 copy, the right join of the timing test's frame rate with the
minor frame frequency and the wrong join of minor and major frame interval are both
about 0.35 apart. The threshold was chosen on the recorded runs (paper benchmarks,
X-38 copies) and confirmed on cx_1-cx_3, where 0.20 already gives 9 false alarms.

## 8. Checking the proposed relations

All relations are checked, stated ones too. The form of the expression decides:

| Form | Must hold |
|---|---|
| **sum** `w = k1*x1 + ... ` (or `>=`) | where the system of a summand is a part of the system of `w`: `k` is the number of such parts over all levels of the part tree; no summand is contained in another; `w` is not `<=` the sum of its parts |
| **total** `w = k*x` | likewise for `k` |
| **law** (product or quotient, with constants) | consistent dimensions only |

Rules of judgement:

- **Dimensions** are the only reason to reject a quantity; there is no list of
  additive quantities that a sum may be about.
- **Only a contradiction with the part tree is a reason to reject:** a factor 3 for
  four wheels, a part counted twice, a whole that is at most the sum of its parts.
- **Everything else is not checked:** unknown systems, unknown numbers of parts, and
  observables whose systems are not whole and part (unrelated systems, carried
  items, two observables of one system).
- A sum of mass, volume, charge or energy with `=` that leaves out a listed part is
  weakened to `>=`.
- A relation that the text *states* (with a verbatim quote) is kept even if it has
  none of these forms, but must be dimensionally consistent.

The checks are necessary, not sufficient. Code adds no relation that the LLM did
not propose.

## 9. Constraints

Let the **variables** be the groups of observables that the alignment formed. In SI:

- each requirement: `[id] condition ⇒ then`;
- each accepted relation: `[R_n] expression` (duplicates once);
- background facts without a label: mass, volume and duration are `>= 0`, and so
  are the terms of an accepted sum of mass, volume, charge or energy; divisors
  are not 0.

All formulas, linear or not, are encoded as they are in non-linear real arithmetic
(QF_NRA). Every observable has **one value per check**, also a rate: a law
`amount = rate * duration` is asserted directly. A limit on the rate at all times
then limits the amount, as it should; e.g. 2 pumps with at most 4 kW each cannot
take up more than 8 kW * duration, which needs the total relation and the limit of
one pump. The assumption behind it is that a scenario does not restrict the same
rate in two different ways, at single moments and on average (section 14).

## 10. Checks and verdicts

Let Φ be the unconditional statements and the accepted relations.

1. Φ is checked alone.
2. Φ is checked with each **scenario**: the statements of that scenario are added.
   A condition formula is a scenario in which the condition is asserted; if it
   cannot hold at all, the result is `unreachable`, not a conflict.
3. One **minimal core** per unsatisfiable check: Z3's core, reduced by leaving out
   each label in turn. If the solver cannot decide one of these checks (QF_NRA is
   decidable, but there is a time limit), the core is marked as not verified minimal.
4. A satisfiable check is marked **not fully checked** if a requirement or
   relation could not be judged, or if a statement with a number was not
   extracted. A relation that the checks refute is no gap.

One core per check means: a conflict among the unconditional statements is
reported in every scenario and hides the conflicts of the scenarios. The benchmarks
therefore put every conflict under a condition.

## 11. Output

`03_reading.json`, `04_dimensions.json`, `05_alignment.json` (systems, accepted
and rejected relations with reasons, observables, similar pairs that were kept
apart and why), `08_smt/report.json` and `report.txt`. Each label of a core is
shown with its formula in SI and its source: requirement and file, relation with
origin and quote. For each core, the report lists the records that the
variables in it join.

## 12. Running example (drone_x4)

**Input.** The system description, a glossary, and six requirement documents; there
is no test report. The test result is a requirement of `prs.txt`, under its
condition, and names the measured quantity with the words of the requirement it
meets (PRS-03):

```
des.txt  The drone consists of an airframe with an integrated payload bay, a battery
         pack, and four identical propulsion units. The drone has no other components.
         Each propulsion unit consists of a motor, a propeller, and a speed controller.
         The payload is carried in the payload bay; it is not a component of the drone.
mrs.txt  MRS-01: The airframe mass shall be at least 1000 g to withstand the specified
         landing loads.
ers.txt  ERS-01: The battery pack has a mass of 0.85 kg.
prs.txt  PRS-01: Each propulsion unit has a mass of 120 g.
         PRS-02: The maximum static thrust of each propulsion unit shall not exceed 1.8 kgf.
         PRS-03: The rotational speed of each propeller shall not exceed 9000 rpm.
         PRS-04: In the endurance test at full throttle, the rotational speed of each
         propeller gave 2400 revolutions in 15 s.
sys.txt  SYS-01: The drone shall carry a payload with a mass of 1.5 kg.
         SYS-02: The take-off mass of the drone, including the payload, shall be less
         than 4 kg.
fcs.txt  FCS-01: With the payload on board, the thrust-to-weight ratio of the drone,
         TWR = T/(m*g), shall be at least 2, where T is the total maximum static thrust
         of all propulsion units of the drone, m is the take-off mass of the drone, and
         g = 9.81 m/s^2.
gls.txt  definitions of 18 terms (drone, airframe, ..., take-off mass, total maximum
         static thrust, rotational speed, endurance test, full throttle, ...)
```

**Extraction** (GPT-6 Luna, one run, `out/samename_luna/drone_x4`): one text unit;
9 systems, 17 observables, 9 requirements, 7 relations. The requirements as read
(numbers and units as written):

```
ERS-01                      battery_pack_mass = 0.85[kg]
FCS-01  payload on board    thrust_to_weight_ratio >= 2
MRS-01                      airframe_mass >= 1000[g]
PRS-01                      propulsion_unit_mass = 120[g]
PRS-02                      maximum_static_thrust_per_propulsion_unit <= 1.8[kgf]
PRS-03                      propeller_rotational_speed <= 9000[rpm]
PRS-04  endurance test      propeller_revolutions = 2400 AND rotational_speed_measurement_duration = 15[s]
SYS-01                      payload_mass = 1.5[kg]
SYS-02                      take_off_mass < 4[kg]
```

The relations proposed by the LLM, all accepted:

```
R_1 stated    law    thrust_to_weight_ratio = total_maximum_static_thrust / (take_off_mass * gravitational_acceleration)
R_2 stated           gravitational_acceleration = 9.81[m/s^2]
R_3 implicit  sum    take_off_mass = airframe_mass + battery_pack_mass + 4 * propulsion_unit_mass + payload_mass
R_4 implicit  sum    propulsion_unit_mass = motor_mass + propeller_mass + speed_controller_mass
R_5 implicit  total  total_maximum_static_thrust = 4 * maximum_static_thrust_per_propulsion_unit
R_6 implicit  law    propeller_rotational_speed = propeller_revolutions / rotational_speed_measurement_duration
R_7 implicit  law    drone_weight = take_off_mass * gravitational_acceleration
```

PRS-04 uses the observable of PRS-03, so no record had to be joined; the alignment
joined none. The factors 4 in R_3 and R_5 match the four propulsion units of the
system description. `drone_weight` had no record; it was created, with its dimension
inferred from R_7.

**Output.**

| Check | Result | Minimal core |
|---|---|---|
| unconditional statements | consistent | – |
| With the payload on board | conflict | ERS-01, FCS-01, MRS-01, PRS-01, PRS-02, SYS-01, R_1, R_2, R_3, R_5 |
| In the endurance test at full throttle | conflict | PRS-03, PRS-04, R_6 |

- *Payload on board:* the take-off mass is at least 1 + 0.85 + 4 * 0.12 + 1.5 =
  3.83 kg, so a ratio of 2 needs 2 * 3.83 kg * 9.81 m/s^2 = 75.1 N, but the four
  units give at most 4 * 1.8 kgf = 70.6 N. SYS-02 (< 4 kg) is not involved.
- *Endurance test:* 2400 revolutions in 15 s are 160 s^-1, above 9000 rpm = 150 s^-1.

## 13. What the paper can and cannot say

Can:
- The LLM proposes relations, and does not decide consistency; the verdict comes
  from the solver with exact SI arithmetic.
- All proposed relations are checked against dimensions; sums and totals also against
  the numbers of parts, wherever the part tree gives them.
- Accepted relations restrict the alignment, and the structure and dimensions
  restrict what embeddings may join.
- Every conflict traces back to requirements and relations (with origin and quote),
  and the report lists the joins it relies on.
- A consistent result says if it is not complete.

Cannot:
- that relations are derived deterministically, or that accepted relations are
  correct: the checks are necessary only, and weak for laws;
- that extraction is complete or repeatable: results differ between runs;
- that one term per thing is assumed (it is not any more);
- that alignment is a contribution: it is strict on purpose, and the benchmarks name
  each quantity with the words of its requirement;
- that a reported conflict is real: it depends on the extraction, the accepted
  relations and the joins.

To change in the approach section: relations are no longer built by rules
(aggregation, composition, the definition library of ISO 80000); kinds of
quantity, statistic, scope and state, the CL/ML rules, the enumeration types and
the separate glossary handling are gone; text units, the system description in
front of each, the relation checks, the created records with inferred dimensions
and the non-linear encoding are new. There is no separate variable for the mean of a rate
and no transfer of bounds any more.

## 14. Limits

- A relation must be recognisable within one text unit (with the system
  description). Relations across units are the open problem on the large
  benchmark.
- The LLM can forget a relation; nothing replaces it.
- A wrong law with consistent dimensions is accepted and can cause a false
  alarm. The same holds for a sum or total of a quantity that does not add up, and
  for a summand of an unrelated system.
- A name that the LLM reuses wrongly is a wrong join.
- Embeddings do not separate opposites (lifting and lowering speed are closer than
  many true aliases); the strict threshold leaves most such pairs apart, and so
  misses some real aliases.
- One core per check: an unconditional conflict hides the others.
- The LLM sometimes puts a condition into an observable's name
  (`flight_load_vxworks_dram_usage`), against the prompt; the record is then not
  joined with the requirement's. Removing the condition from names was tried and
  dropped: the names also keep relations between test quantities inside their test
  (`lowering_speed = lowering_test_travel / lowering_test_duration` would otherwise
  also hold in the lifting test).
- The same condition in different words gives two scenarios.
- One value per observable and check: a scenario that gives a rate both at single
  moments and on average, with different values, is reported as a conflict.
- Several tests under the same condition share their observables, so their values
  can collide.

## 15. Evidence so far

See `docs/evaluation/2026-12-02-results.md`: one run per benchmark with the current
prompt, code and benchmark texts, and the history of the development runs.

## 16. Modules

| Step | Module (`src/rag4c/pipeline/`) |
|---|---|
| merging, system description | `stages/merging.py` |
| 02 | `stages/graphrag_vectorizer.py`, `prompts/extract_graph_implicit.txt` |
| 03 | `stages/reading.py`, `utils/expr_parser.py` |
| 04 | `stages/dimensions.py` |
| 05a, 05c | `stages/align.py` |
| 05b | `stages/relation_checks.py` |
| 08 | `stages/solve.py` |
| order, outputs | `runner.py` |

Parameters: `graphrag.system_description` (`des.txt`), `graphrag.chunk_size` and
`graphrag.max_gleanings` (GraphRAG's defaults), `alignment.system_distance` and
`alignment.observable_distance` (0.10), `smt.timeout_ms` (60000).
