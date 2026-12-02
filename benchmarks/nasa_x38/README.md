# nasa_x38: industrial benchmark from the NASA X-38 FTSS specification

## Source

`original/nasa_x38_ftss_srs_irs.doc`: *Software Requirements Specification /
Interface Requirements Specification for the X-38 Fault Tolerant System
Services* (FTSS), Draper Laboratory for NASA Johnson Space Center, contract
NAS 9-97216, 12 April 2000, "Approved for public release; distribution is
unlimited". Taken unchanged from the PURE dataset (Ferrari, Spagnolo, Gnesi,
RE 2017; file `2000 - nasa x38.doc`), here from the plain-text mirror
github.com/MeMartijn/PurePlainDataset. `original/*.txt` and `*.pdf` are
LibreOffice conversions of the `.doc`.

The system is the quad-redundant Flight Critical Computer of the X-38 Crew
Return Vehicle: five fault containment regions (channels), four Flight
Critical Processors (FCPs), five Instrument Control Processors (ICPs), five
Network Elements (NEs) and I/O cards, with the FTSS middleware on VxWorks.

## Preprocessing (`scripts/x38_extract.py`, `scripts/make_x38.py`)

```
python scripts/x38_extract.py benchmarks/nasa_x38/original/nasa_x38_ftss_srs_irs.txt /tmp/x38_raw.json
python scripts/make_x38.py /tmp/x38_raw.json benchmarks/nasa_x38/original/nasa_x38_ftss_srs_irs.txt benchmarks/nasa_x38
```

| File | Content | Statements |
|---|---|---|
| `input/des.txt` | Section 1.2 System Overview, verbatim (parts list with multiplicities) | – |
| `input/srs.txt` | Section 3 software requirements, `[SRSnnn]` → `SRS-nnn` | 199 (195 original + 4 injected) |
| `input/ftp.txt` | FTPP system requirements from Table 5-1, in table order → `FTP-001..291` | 291 |
| (test results) | injected into `ftp.txt` (FTP-292, FTP-293) and `srs.txt` (SRS-305, SRS-306) | 4 |

- **No glossary**: Section 6 (acronyms and glossary) is dropped. Terms keep
  their in-text expansions and the document's own synonyms ("minor frame" /
  "50 Hz frame" / "50 Hz rate group"; "FCR" / "channel"; "FCC" is used both
  for the whole computer and, in the FTPP table, for one channel).
- Descriptive text, figures, tables and the qualification section are
  dropped; requirement text is otherwise verbatim (references such as
  "requirement 3.4.2.2" keep the original numbering).
- Table 5-1 repeats six rows, one copy truncated; the longest copy is kept.
- `mapping.csv` lists every statement: id, origin (original id), section,
  kind (original / unit mutation / injected), original and adapted text.

## Unit mutations (meaning unchanged)

SRS-015 1.5 minutes → 90 s; SRS-181 20 msec → 0.02 s; SRS-191 330
microseconds → 0.33 ms; SRS-148 12,800 bytes → 102,400 bits; SRS-250 5000 bits
per second → 5 kbit/s; SRS-187 every 8 minutes → every 480 s; FTP-088 (flight
NE) 35 Watts → 0.035 kW. Their counterparts in the other document keep the
original unit, so the same quantity appears in two units across documents.

## Unit spellings (values unchanged)

Unit words and non-standard symbols after a number are written as unit symbols
(`UNIT_SPELLINGS` in `scripts/make_x38.py`): "20 msec" → "20 ms", "9 Megabytes"
→ "9 MB", "35 Watts" → "35 W", "50 PPM" → "50 ppm", "65 C" → "65 °C", "10.8
grms" → "10.8 g_0 rms". Without this, "F", "C" and "g" would be read as farad,
coulomb and gram. Marked `unit spelling` in `mapping.csv`.

## Planted items

| Id | Scenario | Statements | Mechanism | Arithmetic |
|---|---|---|---|---|
| C1 | thermal vacuum test | TST-01, FTP-088 | aggregation over the five NEs, E = mean(P)·t, kWh/min/kW | 108 kJ / 600 s = 180 W > 5 × 35 W (2.9 %) |
| C2 | scheduler timing test | TST-03 + one of SRS-035, FTP-164, SRS-181, FTP-166 | f = N/t, synonym minor frame = 50 Hz rate group, min/s (f = 1/T for the period cores) | 3060 / 60 s = 51 Hz ≠ 50 Hz |
| C3 (stretch) | flight load | SRS-263, SRS-268 + SRS-258 or FTP-128 | sum named in the requirement ("the FTSS software and the VxWorks operating system"), kB/MB | 6600 kB + 2.8 MB = 9.4 MB > 9 MB, also with binary (9.245 MiB) or mixed prefixes (9.094, 9.558) |
| D1 | thermal soak test | TST-02, FTP-088 | decoy, unit-unaware | 600 kJ / 1 h = 166.7 W ≤ 175 W |
| D2 | endurance run | TST-04, SRS-035 | decoy, unit-unaware | 2,160,000 / 12 h = 50 Hz |
| D3 | engineering load | SRS-273, SRS-279, SRS-258 | decoy, unit-unaware | 5800 kB + 3 MB = 8.8 MB ≤ 9 MB |
| D4 | – (original text) | FTP-065, FTP-066 | decoy already in the document: approximation | 2^32 × 1.28 µs = 5497.6 s ≈ "approximately 5500 seconds" |

C3 is marked `in_scope: false`: the whole is named in the statement, not in
the parts list of the system description, which the method as described does
not cover. Distractors that are part of the original: the prototype NE has
the same 35 W limit (FTP-073) but is a different part; FTP-003 adds three
spare NEs outside the flight set.

Near-conflicts of the original, deliberately kept apart in the oracle: SRS-189
"wait up to 2.5 seconds" (from sending the FCP Ready Sync) and FTP-275 "wait
at least 2.5 seconds" (after notification of receipt) start at different
events; SRS-015 (from hardware reset) and FTP-008 (from power on of all five
chassis) bound different intervals.

## Wording of the injected statements (revised twice, 2026-12-01)

### First revision

Rule, independent of any tool: *an injected statement uses the document's own
term for each thing and names the system that the document names.* All eight
injected statements were checked against it; four did not follow it and were
reworded. Numbers, scenarios, cores and decoys are unchanged.

| Id | First version | Revised | Reason |
|---|---|---|---|
| TST-01 (C1) | "In the thermal vacuum test of the flight FTPP set, the network elements together …" | "In the thermal vacuum test, the five flight NEs together …" | `ftp.txt` says "flight NE" (20 times); "flight FTPP set" occurred nowhere in the specification, so which network elements were meant was a guess |
| TST-02 (D1) | "In the thermal soak test of the flight FTPP set, the network elements together …" | "In the thermal soak test, the five flight NEs together …" | same |
| TST-03 (C2) | "the FCP virtual group counted 3,060 minor frame interrupts" | "the Scheduler issued 3,060 minor frame interrupts" | FTP-164, FTP-166 and SRS-181 attribute minor frames and their interrupt to the Scheduler |
| TST-04 (D2) | "the FCP virtual group counted 2,160,000 minor frame interrupts" | "the Scheduler issued 2,160,000 minor frame interrupts" | same |

SRS-263, SRS-268, SRS-273 and SRS-279 (C3, D3) use the document's terms ("FTSS
software", "VxWorks operating system", "DRAM code and data space") and were kept.
"Five" is written out because "FCC" names both the whole computer and one channel
in this document.

The revision was made **after** a run in which our pipeline missed C1 and C2 with
the first wording (GPT-6 Luna, one run: C3 found, C1 and C2 missed, no certain
false alarm). With the revised wording, one run found none of C1, C2 and C3, again without
a certain false alarm; so the revision did not improve the result. Both have to be
reported together with the results. Results of other
approaches obtained with the first wording are not comparable.

### Second revision

Sharper rule: *an injected statement also uses the same noun and verb as the
requirement it meets.* Numbers, scenarios, cores and decoys are unchanged.

| Id | After the first revision | Second revision | Reason |
|---|---|---|---|
| TST-03 (C2), TST-04 (D2) | "the Scheduler issued … minor frame interrupts" | "the Scheduler executed … minor frames" | FTP-164: "50 Hz (minor frame)"; SRS-035: rate groups "execute at 50 Hz" |
| SRS-263, SRS-273 (C3, D3) | "the VxWorks operating system occupies …" | "… utilizes …" | SRS-258 and FTP-128: "shall utilize no more than 9 MB" |
| SRS-268, SRS-279 (C3, D3) | "the FTSS software occupies …" | "… utilizes …" | same |

Also made after seeing results: with the first revision and the code of the same
day, C1 was found (conditional), C2 and C3 were missed. The document's own synonyms
("minor frame", "50 Hz rate group", "50 Hz frame") are unchanged.

With the second revision (GPT-6 Luna, one run): no certain conflict at all. C3 is
found (conditional). C1 has the expected statements but for a wrong reason: the
power of all five NEs was joined with the limit of one, so its decoy D1 is reported
too (conditional). C2 is missed (a relation names an observable without a record).
The engineering load (D3) is reported because of a join of ROM and DRAM usage
(conditional). Four conditional conflicts are not planted.

### Third revision (2026-12-02)

The test report is gone: TST-01/02 are FTP-292/293 after FTP-088, TST-03/04 are
SRS-305/306 after SRS-035 (see `benchmarks/README.md`). Each names the measured
quantity with the words of its requirement: "the power dissipated by the five
flight NEs together amounted to an energy of …", "the minor frame rate group of the
Scheduler executed … minor frames". The tables above and below use the old
identifiers.

With the third revision (GPT-6 Luna, one run, current code): C1 found, C2 and C3
missed, no false alarm in a planted scenario; one conflict outside the planted ones
(FTP-105, an ambiguity of the original: "a total of six impact shocks, consisting of
six shocks ... along each of three orthogonal axes"). C3 is missed because the LLM
put the condition into the names (`flight_load_vxworks_dram_usage`), C2 because the
test's frame rate and the minor frame frequency are in different text units and were
not joined. 30 statements of one text unit (FTP-107 to FTP-136) have no record.

## Ground truth and its limits

`ground_truth.yaml` formalizes 88 quantitative statements in SI units (s, Hz,
W, J, byte, bit, K, m/s²); the remaining statements (functional and
interface requirements) have `And()`. Decimal prefixes are used (1 MB = 10^6
byte); C3 and D3 hold under either convention. `python
scripts/check_benchmarks.py benchmarks/nasa_x38` passes (494 statements, 3
conflicts, 4 decoys).

The original document was not checked beyond the oracle. An unsat result
outside C1–C3 must be reviewed by hand: it is either a false positive or a
real finding in the NASA specification, and it is reported as such.

Threat to validity: the injected statements were written by Claude, in the
same session as the pipeline work; the base text is an independent industrial
document.
