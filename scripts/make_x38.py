"""Build benchmarks/nasa_x38 from the X-38 FTSS SRS/IRS (PURE dataset, '2000 - nasa x38.doc').

    python build.py <raw.json> <document.txt> <out_dir>

raw.json comes from extract.py. Writes out_dir/input/{des,srs,ftp}.txt,
ground_truth.yaml and mapping.csv. Deterministic; edit this script, not the outputs.

Changes to the original, all listed in mapping.csv:
- ids: [SRSnnn] -> SRS-nnn; FTPP system requirement (x.y.z) -> FTP-nnn in table order
  (duplicate rows of Table 5-1 merged, the longest copy kept);
- unit mutations: values rewritten in another unit, meaning unchanged (UNIT_MUTATIONS);
- unit spellings: words and non-standard symbols after a number become unit symbols, values
  unchanged (UNIT_SPELLINGS: "20 msec" -> "20 ms", "65 C" -> "65 °C");
- injected statements (INJECTED): three planted conflicts (C1-C3) and three decoys (D1-D3);
- no glossary and no acronym list (Section 6 dropped); the system description is Section 1.2.
"""
import csv
import json
import re
import sys
from pathlib import Path

raw = json.load(open(sys.argv[1], encoding="utf-8"))
doc = open(sys.argv[2], encoding="utf-8", errors="replace").read()
out = Path(sys.argv[3])
(out / "input").mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- statements
srs = []  # (id, orig_id, section, text)
for r in raw["srs"]:
    oid = r["orig_ids"][0]
    text = re.sub(r"\s*\[SRS\d{3}\]", "", r["text"]).strip()
    srs.append(["SRS-" + oid[3:], oid, r["section"], text])

ftpp_rows = {}
order = []
for r in raw["ftpp"]:
    k = r["orig_id"]
    if k not in ftpp_rows:
        order.append(k)
        ftpp_rows[k] = r
    elif len(r["text"]) > len(ftpp_rows[k]["text"]):
        ftpp_rows[k] = r
ftp = []
FTP_OF = {}
for n, k in enumerate(order, 1):
    r = ftpp_rows[k]
    sid = f"FTP-{n:03d}"
    FTP_OF[k] = sid
    text = re.sub(r"\s*\(\d+(?:\.\d+)+\)", "", r["text"], count=1).replace("shall  ", "shall ").strip()
    ftp.append([sid, "FTPP " + k, r["section"], text])

# ---------------------------------------------------------------- unit mutations (meaning unchanged)
UNIT_MUTATIONS = {
    "SRS-015": ("1.5 minutes", "90 s"),
    "SRS-181": ("20 msec", "0.02 s"),
    "SRS-191": ("330 microseconds", "0.33 ms"),
    "SRS-148": ("12,800 bytes", "102,400 bits"),
    "SRS-250": ("5000 bits per second", "5 kbit/s"),
    "SRS-187": ("10 megabytes every 8 minutes", "10 megabytes every 480 s"),
    FTP_OF["3.2.3.1.2.11"]: ("35 Watts", "0.035 kW"),
}

# ---------------------------------------------------------------- unit spellings (values unchanged)
NUM = r"(?<![\w.])([-+]?\d[\d,]*(?:\.\d+)?)"
UNIT_SPELLINGS = [(re.compile(NUM + r"\s*-?\s*" + a), r"\1 " + b) for a, b in [
    (r"seconds? per Megabyte\b", "s/MB"), (r"Mbyte/sec\b", "MB/s"), (r"[Mm]egabytes?\b", "MB"),
    (r"(?:milliseconds?|msecs?)\b\.?(?=\s+(?:for|\())", "ms"), (r"(?:milliseconds?|msecs?)\b", "ms"),
    (r"(?:microseconds?|usecs?)\b", "µs"), (r"(?:nanoseconds?|nsecs?)\b", "ns"),
    (r"seconds?\b", "s"), (r"minutes?\b", "min"), (r"hours?\b", "h"), (r"[Ww]atts?\b", "W"), (r"hz\b", "Hz"),
    (r"(?:Parts Per Million \(PPM\)|PPM\b)", "ppm"), (r"Psia\b", "psi"), (r"°?\s*C\b(?! programming)", "°C"),
    (r"°?\s*F\b", "°F"), (r"g-?rms\b", "g_0 rms"), (r"g peak\b", "g_0 peak")]] + [(re.compile(r"\bg2/Hz\b"), "g_0^2/Hz")]


def spell_units(text):
    for pattern, symbol in UNIT_SPELLINGS:
        text = pattern.sub(symbol, text)
    return text


mapping = []
for rows, doc_name in ((srs, "srs.txt"), (ftp, "ftp.txt")):
    for row in rows:
        orig = row[3]
        kind = "original"
        if row[0] in UNIT_MUTATIONS:
            a, b = UNIT_MUTATIONS[row[0]]
            assert a in orig, (row[0], a, orig)
            row[3] = orig.replace(a, b)
            kind = "unit mutation"
        if spell_units(row[3]) != row[3]:
            row[3] = spell_units(row[3])
            kind = "unit spelling" if kind == "original" else kind + ", unit spelling"
        mapping.append({"id": row[0], "file": doc_name, "origin": row[1], "section": row[2],
                        "kind": kind, "original": orig, "adapted": row[3]})

# ---------------------------------------------------------------- injected statements
# Rule: an injected statement uses the document's own term for each thing, names the
# system that the document names, and uses the noun and verb of the requirement it meets (README, "Wording of the injected statements").
INJECTED = [
    # file, id, insert after, text, item
    ("srs.txt", "SRS-263", "SRS-259",
     "In the flight load, the VxWorks operating system utilizes 6,600 kB of DRAM code and data space.", "C3"),
    ("srs.txt", "SRS-268", "SRS-263",
     "In the flight load, the FTSS software utilizes 2.8 MB of DRAM code and data space.", "C3"),
    ("srs.txt", "SRS-273", "SRS-268",
     "In the engineering load, the VxWorks operating system utilizes 5,800 kB of DRAM code and data space.", "D3"),
    ("srs.txt", "SRS-279", "SRS-273",
     "In the engineering load, the FTSS software utilizes 3 MB of DRAM code and data space.", "D3"),
    ("ftp.txt", "FTP-292", FTP_OF["3.2.3.1.2.11"],
     "In the thermal vacuum test, the power dissipated by the five flight NEs together amounted to "
     "an energy of 0.03 kWh in 10 min.", "C1"),
    ("ftp.txt", "FTP-293", "FTP-292",
     "In the thermal soak test, the power dissipated by the five flight NEs together amounted to "
     "an energy of 600 kJ in 1 h.", "D1"),
    ("srs.txt", "SRS-305", "SRS-035",
     "In the scheduler timing test, the minor frame rate group of the Scheduler executed 3,060 minor frames in 1 min.", "C2"),
    ("srs.txt", "SRS-306", "SRS-305",
     "In the endurance run, the minor frame rate group of the Scheduler executed 2,160,000 minor frames in 12 h.", "D2"),
]
for f, sid, after, text, item in INJECTED:
    rows = srs if f == "srs.txt" else ftp
    i = next(i for i, r in enumerate(rows) if r[0] == after)
    rows.insert(i + 1, [sid, "injected", "", text])
    mapping.append({"id": sid, "file": f, "origin": "injected", "section": "", "kind": f"injected ({item})",
                    "original": "", "adapted": text})

# ---------------------------------------------------------------- system description: Section 1.2
m = re.search(r"1\.2 System Overview\n(.*?)\n\s*Error: Reference source not found", doc, re.S)
des = re.sub(r"\s+", " ", m.group(1)).strip()

def write(name, header, rows):
    lines = [f"=== {header} ==="] + [f"{r[0]}: {r[3]}" for r in rows]
    (out / "input" / name).write_text("\n".join(lines) + "\n", encoding="utf-8")

(out / "input" / "des.txt").write_text(f"=== System Description (SD) ===\n{des}\n", encoding="utf-8")
write("srs.txt", "Software Requirements Specification (SRS)", srs)
write("ftp.txt", "FTPP System Requirements (FTP)", ftp)
(out / "input" / "tst.txt").unlink(missing_ok=True)  # test results are in the requirement documents

with open(out / "mapping.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["id", "file", "origin", "section", "kind", "original", "adapted"],
                       lineterminator="\n")
    w.writeheader()
    w.writerows(mapping)

# ---------------------------------------------------------------- oracle (SI: s, Hz, W, J, byte, bit, K, m/s^2)
F = FTP_OF
G = 9.80665
ORACLE = {
    "SRS-008": "skew_pon_cap >= 2.5",
    "SRS-178": "And(t_sync_wait == 2.5, t_reset_send <= 1)",
    "SRS-297": "t_icp_comm_wait <= 15",
    "SRS-189": "t_icp_ready_wait_sync <= 2.5",
    "SRS-015": "t_init_reset <= 90",
    "SRS-020": "t_mode_change <= 1.02",
    "SRS-181": "T_minor == 0.02",
    "SRS-191": "skew_icp_irq <= 0.00033",
    "SRS-034": "t_ftss_overhead <= 0.001",
    "SRS-035": ("And(f_minor >= 50 * (1 - 0.00005), f_minor <= 50 * (1 + 0.00005), "
                "f_medium >= 10 * (1 - 0.00005), f_medium <= 10 * (1 + 0.00005), "
                "f_major >= 1 - 0.00005, f_major <= 1 + 0.00005, jitter_rg <= 0.00033)"),
    "SRS-235": "t_babble_detect <= 0.02",
    "SRS-255": "t_babble_mask <= 0.04",
    "SRS-091": "t_cbit_nominal < 0.002",
    "SRS-183": "t_cbit_fault < 0.003",
    "SRS-096": "t_diag_fcr <= 1",
    "SRS-187": "r_scrub >= 10000000 / 480",
    "SRS-205": "t_fcr_recover <= 90",
    "SRS-124": "T_resync == 1",
    "SRS-271": "t_notify_align == 1",
    "SRS-214": "t_new_channel <= 90",
    "SRS-203": "a_align <= 0.000001",
    "SRS-142": ("And(res_met_50 == 0.02, res_met_10 == 0.1, res_met_1 == 1, "
                "res_sep_50 == 0.02, res_sep_10 == 0.1, res_sep_1 == 1)"),
    "SRS-144": "t_met_roll >= 30 * 86400",
    "SRS-145": "t_sep_roll >= 86400",
    "SRS-148": "d_tlm_frame >= 102400",
    "SRS-257": "t_tlm_move <= 0.0052",
    "SRS-152": "f_cmd_check == 10",
    "SRS-193": "rom_ftss_vx <= 3000000",
    "SRS-223": "t_vme_block <= 0.0001",
    "SRS-250": "r_tlm <= 5000",
    "SRS-280": "d_startup <= 600",
    "SRS-258": "dram_ftss_vx <= 9000000",
    "SRS-259": "dram_realign <= 4000000",
    "SRS-263": {"formula": "dram_vx == 6600000", "scenario": "flight_load"},
    "SRS-268": {"formula": "dram_ftss == 2800000", "scenario": "flight_load"},
    "SRS-273": {"formula": "dram_vx == 5800000", "scenario": "engineering_load"},
    "SRS-279": {"formula": "dram_ftss == 3000000", "scenario": "engineering_load"},
    F["3.1.6"]: "skew_pon_cap >= 2.5",
    F["3.1.7"]: "t_operational_power <= 90",
    F["3.1.26"]: "t_babble_detect <= 0.02",
    F["3.1.27"]: "t_babble_recover <= 0.04",
    F["3.1.8"]: "t_xchg_icp_fcp <= 0.0002",
    F["3.1.9"]: "t_xchg_bcast <= 0.00015",
    F["3.1.11"]: "t_ne_recover <= 90",
    F["3.1.14"]: "a_align <= 0.000001",
    F["3.1.15"]: "t_channel_recover < 90",
    F["3.1.16"]: "t_isolate <= 0.06",
    F["3.1.21"]: "f_newchan_monitor == 1",
    F["3.2.2.3.7"]: "t_timeout_max == 0.00032768",
    F["3.2.2.4.6"]: "t_ne_return <= 0.0005",
    F["3.2.2.4.11"]: "t_ne_recovery <= 0.0005",
    F["3.2.2.7.5"]: "res_ts == 0.00000128",
    F["3.2.2.7.6"]: "And(t_wrap >= 5500 * 0.99, t_wrap <= 5500 * 1.01)",
    F["3.2.3.1.1.2"]: "P_ne_proto <= 35",
    F["3.2.3.1.1.3"]: "And(T_op_proto_min >= 273.15, T_op_proto_max <= 273.15 + 32.2, T_op_proto_min <= T_op_proto_max)",
    F["3.2.3.1.1.4"]: "And(T_st_proto_min >= 273.15 - 30, T_st_proto_max <= 273.15 + 60, T_st_proto_min <= T_st_proto_max)",
    F["3.2.3.1.2.11"]: "P_ne_flight <= 35",
    F["3.2.3.1.3.1.3"]: "And(T_st_flight_min >= 273.15 - 30, T_st_flight_max <= 273.15 + 60, T_st_flight_min <= T_st_flight_max)",
    F["3.2.3.1.3.2.1.2"]: f"And(t_sweep == 180, a_vib_rms == 14.1 * {G})",
    F["3.2.3.1.3.4.2"]: f"And(a_shock == 20 * {G}, t_shock == 0.011)",
    F["3.2.3.2.7"]: "t_clock_lock < 0.005",
    F["3.3.1.3"]: "rom_ftss_vx <= 3000000",
    F["3.3.1.4"]: "dram_ftss_vx <= 9000000",
    F["3.3.1.5"]: "dram_realign <= 4000000",
    F["3.3.2.6"]: "t_sync_wait == 2.5",
    F["3.3.4.1"]: "And(f_minor == 50, f_medium == 10, f_major == 1)",
    F["3.3.4.18"]: "t_ftss_minor <= 0.001",
    F["3.3.4.3"]: "And(T_minor >= 0.02 - 0.00033, T_minor <= 0.02 + 0.00033)",
    F["3.3.5.5"]: "f_cbit == 50",
    F["3.3.5.11"]: "t_fdir_nominal <= 0.002",
    F["3.3.5.12"]: "t_fdir_fault <= 0.003",
    F["3.3.5.35"]: "t_notify_align == 1",
    F["3.3.5.21"]: "t_fcp_reint <= 90",
    F["3.3.8.6"]: "r_scrub >= 10000000 / 480",
    F["3.3.10.7"]: "And(res_met_50 == 0.02, res_met_10 == 0.1, res_met_1 == 1)",
    F["3.3.10.8"]: "t_met_roll >= 30 * 86400",
    F["3.3.10.14"]: "And(res_sep_50 == 0.02, res_sep_10 == 0.1, res_sep_1 == 1)",
    F["3.3.10.15"]: "t_sep_roll >= 86400",
    F["3.4.1.2.1"]: "t_icp_comm_wait == 15",
    F["3.4.1.2.8"]: "t_icp_ready_wait_notified >= 2.5",
    F["3.4.1.2.6"]: "skew_irq_channels <= 0.00033",
    F["3.4.2.9"]: "r_tlm <= 5000",
    F["3.4.2.11"]: "d_startup <= 600",
    F["3.4.2.10"]: "t_tlm_move <= 0.0052",
    "FTP-292": {"formula": "And(E1 == 0.03 * 3600000, t1 == 600)", "scenario": "thermal_vacuum_test"},
    "FTP-293": {"formula": "And(E2 == 600000, t2 == 3600)", "scenario": "thermal_soak_test"},
    "SRS-305": {"formula": "And(N3 == 3060, t3 == 60)", "scenario": "scheduler_timing_test"},
    "SRS-306": {"formula": "And(N4 == 2160000, t4 == 43200)", "scenario": "endurance_run"},
}
ids = [r[0] for r in srs + ftp]
assert set(ORACLE) <= set(ids), set(ORACLE) - set(ids)
statements = {sid: ORACLE.get(sid, "And()") for sid in ids}

IMPLICIT = {
    "AGG-ne-flight": "P_nes_flight == 5 * P_ne_flight",
    "DEF-energy-tvac": "E1 == P1 * t1",
    "DEF-mean-tvac": "P1 <= P_nes_flight",
    "DEF-energy-soak": "E2 == P2 * t2",
    "DEF-mean-soak": "P2 <= P_nes_flight",
    "DEF-count-timing": "N3 == f3 * t3",
    "DEF-mean-timing": "f3 == f_minor",
    "DEF-count-endurance": "N4 == f4 * t4",
    "DEF-mean-endurance": "f4 == f_minor",
    "DEF-period-minor": "T_minor * f_minor == 1",
    "COMP-dram": "dram_ftss_vx == dram_ftss + dram_vx",
    "DEF-wrap": "t_wrap == 4294967296 * res_ts",
    "DOM": ("And(t1 > 0, t2 > 0, t3 > 0, t4 > 0, T_minor > 0, f_minor > 0, P_ne_flight >= 0, "
            "P_nes_flight >= 0, dram_ftss >= 0, dram_vx >= 0)"),
}

E_timing = ["DEF-count-timing", "DEF-mean-timing"]
gt = {
    "benchmark": "nasa_x38",
    "field": "aerospace (crew return vehicle avionics, fault-tolerant flight computer)",
    "source": "PURE dataset (Ferrari, Spagnolo, Gnesi, RE 2017), '2000 - nasa x38.doc': Software Requirements "
              "Specification / Interface Requirements Specification for the X-38 Fault Tolerant System Services, "
              "Draper Laboratory for NASA JSC, 12 April 2000, approved for public release",
    "system_description": "des.txt",
    "glossary": None,
    "statements": len(ids),
    "scenarios": {
        "thermal_vacuum_test": "In the thermal vacuum test",
        "thermal_soak_test": "In the thermal soak test",
        "scheduler_timing_test": "In the scheduler timing test",
        "endurance_run": "In the endurance run",
        "flight_load": "In the flight load",
        "engineering_load": "In the engineering load",
    },
    "expected": {"all": "sat", "thermal_vacuum_test": "unsat", "thermal_soak_test": "sat",
                 "scheduler_timing_test": "unsat", "endurance_run": "sat",
                 "flight_load": "unsat", "engineering_load": "sat"},
    "conflicts": [
        {"id": "C1", "scenario": "thermal_vacuum_test", "in_scope": True,
         "cores": [{"statements": ["FTP-292", F["3.2.3.1.2.11"]],
                    "implicit": ["DEF-energy-tvac", "DEF-mean-tvac", "AGG-ne-flight"]}],
         "needs": ["aggregation of a total over identical parts (five NEs, count in FTP-292, the system "
                   "description and FTP-001)",
                   "definitional relation E = mean(P) * t (ISO 80000-5)",
                   "unit conversion kWh/min/kW (the limit is written 0.035 kW, a unit mutation)",
                   "flight NE versus prototype NE: same limit, different parts; three spare NEs are not in the set"],
         "arithmetic": "0.03 kWh / 10 min = 108000 J / 600 s = 180 W > 5 * 35 W = 175 W (2.9 %)"},
        {"id": "C2", "scenario": "scheduler_timing_test", "in_scope": True,
         "cores": [
             {"statements": ["SRS-305", "SRS-035"], "implicit": E_timing},
             {"statements": ["SRS-305", F["3.3.4.1"]], "implicit": E_timing},
             {"statements": ["SRS-305", "SRS-181"], "implicit": E_timing + ["DEF-period-minor"]},
             {"statements": ["SRS-305", F["3.3.4.3"]], "implicit": E_timing + ["DEF-period-minor"]},
         ],
         "needs": ["definitional relation f = N / t in mean-value form (ISO 80000-3)",
                   "synonym from the original: minor frame = 50 Hz rate group / 50 Hz frame",
                   "unit conversion min/s; for the period cores also f = 1 / T and msec/s"],
         "arithmetic": "3060 / 60 s = 51 Hz; SRS-035 allows 50 Hz +- 50 us/s, FTP 3.3.4.1 says 50 Hz, "
                       "SRS-181 a period of 0.02 s, FTP 3.3.4.3 20 ms +- 330 us (49.19..50.84 Hz)"},
        {"id": "C3", "scenario": "flight_load", "in_scope": False,
         "cores": [{"statements": ["SRS-263", "SRS-268", "SRS-258"], "implicit": ["COMP-dram"]},
                   {"statements": ["SRS-263", "SRS-268", F["3.3.1.4"]], "implicit": ["COMP-dram"]}],
         "needs": ["composition of a total named in the requirement ('the FTSS software and the VxWorks "
                   "operating system'), not in the parts list of the system description: a stretch for "
                   "the method as described",
                   "unit conversion kB/MB"],
         "arithmetic": "6600 kB + 2.8 MB = 9.4 MB > 9 MB; also with binary prefixes (9.245 MiB > 9 MiB) and with "
                       "mixed prefixes (9.094, 9.558 > 9), so the conflict does not depend on the convention"},
    ],
    "decoys": [
        {"id": "D1", "scenario": "thermal_soak_test", "statements": ["FTP-293", F["3.2.3.1.2.11"]],
         "implicit": ["DEF-energy-soak", "DEF-mean-soak", "AGG-ne-flight"], "trap": "unit-unaware",
         "arithmetic": "600 kJ / 1 h = 166.7 W <= 175 W (fits by 4.8 %); unit-unaware 600 / 1 > 5 * 0.035",
         "naive": ["e == 600", "t == 1", "e == p * t", "p <= 5 * pn", "pn <= 0.035"]},
        {"id": "D2", "scenario": "endurance_run", "statements": ["SRS-306", "SRS-035"],
         "implicit": ["DEF-count-endurance", "DEF-mean-endurance"], "trap": "unit-unaware",
         "arithmetic": "2160000 / 43200 s = 50 Hz exactly; unit-unaware 2160000 / 12 = 180000",
         "naive": ["n == 2160000", "t == 12", "n == f * t", "f >= 50 * (1 - 0.00005)", "f <= 50 * (1 + 0.00005)"]},
        {"id": "D3", "scenario": "engineering_load", "statements": ["SRS-273", "SRS-279", "SRS-258"],
         "implicit": ["COMP-dram"], "trap": "unit-unaware",
         "arithmetic": "5800 kB + 3 MB = 8.8 MB <= 9 MB, and <= 9 with binary or mixed prefixes "
                       "(8.664 MiB; 8.531, 8.939); unit-unaware 5800 + 3 > 9",
         "naive": ["v == 5800", "w == 3", "v + w <= 9"]},
        {"id": "D4", "scenario": None, "statements": [F["3.2.2.7.5"], F["3.2.2.7.6"]],
         "implicit": ["DEF-wrap"], "trap": "approximate value read as exact (in the original document)",
         "arithmetic": "2^32 * 1.28 us = 5497.6 s, 'approximately 5500 seconds'",
         "naive": ["t == 5500", "t == 4294967296 * 0.00000128"]},
    ],
    "oracle": {"statements": statements, "implicit": IMPLICIT},
}

import yaml  # noqa: E402

header = ("# Ground truth of benchmarks/nasa_x38, generated by build.py; do not edit.\n"
          "# Format: benchmarks/README.md. Checked by scripts/check_benchmarks.py.\n"
          "# Oracle: every quantitative statement in SI units (s, Hz, W, J, byte, bit, K, m/s^2);\n"
          "# And() = no quantitative content. Statements of the original were not checked\n"
          "# beyond the oracle: an unsat check outside C1-C3 needs a manual review.\n")
(out / "ground_truth.yaml").write_text(
    header + yaml.safe_dump(gt, sort_keys=False, allow_unicode=True, width=110), encoding="utf-8")
print(f"{len(srs)} SRS, {len(ftp)} FTP statements; "
      f"{sum(1 for v in statements.values() if v != 'And()')} formalized")
