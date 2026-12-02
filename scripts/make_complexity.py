"""Build the complexity benchmarks benchmarks/cx_1, cx_2, cx_3 (a server rack, growing complexity).

    python scripts/make_complexity.py

Same mechanisms at every level (composition of mass over the parts list with a
carried load, aggregation over identical parts, definitional power from a
test), with growing complexity:

| level | part tree | units | conflict margins | near-miss decoys | chained relation |
|---|---|---|---|---|---|
| cx_1 | 1 level | kg, W, kWh, h | about 3-6 % | 1 | - |
| cx_2 | 2 levels | + g, min | about 1 % | 2 | - |
| cx_3 | 3 levels (4 x 8 x 16 = 512) | + lb, oz | 0.13-0.5 % | 3 | aggregation into a definitional relation |

Every relation is of a kind the method infers (units, parts lists,
multiplicities, ISO 80000 rates). Output per level: input/ (des, gls, mec,
ele, sys) and ground_truth.yaml (format: benchmarks/README.md), checked by
scripts/check_benchmarks.py.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, List

import yaml

ROOT = Path(__file__).resolve().parent.parent
LB = "0.45359237"           # kg per pound (exact)
OZ = "0.45359237 / 16"      # kg per ounce (exact)

FILES = {"MEC": ("mec.txt", "Mechanical (MEC)"), "ELE": ("ele.txt", "Electrical (ELE)"),
         "SYS": ("sys.txt", "System (SYS)")}

COMMON_GLOSSARY = {
    "Server rack": "the cabinet that holds the servers of a data centre row, with its equipment.",
    "Rack frame": "the steel frame of the server rack.",
    "Power distribution unit": "a unit that distributes electrical power to the equipment of the server rack.",
    "Cabling": "the power and network cables routed in the server rack.",
    "Processor": "a central processing unit of a server.",
    "Memory module": "a module of working memory of a server.",
    "Solid-state drive": "a flash storage device of a server.",
    "Power": "of a component, the electrical power that it takes up.",
    "Energy taken up": "the electrical energy that a component takes up during a test.",
    "Operating state": "the state in which the server rack is installed, cabled and in operation.",
    "Transport state": "the state in which the server rack is shipped, without cabling.",
    "Load test": "a test of the server rack at full computing load.",
}


def level_1() -> Dict[str, object]:
    return {
        "des": ("The server rack comprises a rack frame, two identical power distribution units, and ten "
                "identical servers. The server rack has no further components. The cabling is carried by the "
                "server rack; the cabling is not a component of the server rack."),
        "glossary": {"Server": "a computer mounted in the server rack.",
                     "High-performance variant": "the variant of the server rack with the most computing power."},
        "drop_glossary": ["Processor", "Memory module", "Solid-state drive"],
        "statements": [
            ("MEC-01", "The rack frame has a mass of 120 kg.", "m_frame == 120", None),
            ("MEC-02", "Each power distribution unit has a mass of 8 kg.", "m_pdu == 8", None),
            ("MEC-03", "Each server has a mass of 16 kg.", "m_server == 16", None),
            ("MEC-04", "The cabling has a mass of 12 kg.", "m_cabling == 12", None),
            ("ELE-01", "The power taken up by each server shall not exceed 800 W.", "P_server <= 800", None),
            ("ELE-02", "The power taken up by the server rack shall not exceed 9.2 kW.", "P_rack <= 9200", None),
            ("SYS-01", "In the operating state, the mass of the server rack, including the cabling, shall not "
                       "exceed 300 kg.", "m_rack_loaded <= 300", "operating_state"),
            ("SYS-02", "In the transport state, the mass of the server rack shall not exceed 311 kg.",
             "m_rack <= 311", "transport_state"),
            ("SYS-03", "For the high-performance variant, the total power taken up by all servers of the server rack "
                       "shall be at least 8.5 kW.", "P_server_total >= 8500", "high_performance_variant"),
            ("TST-01", "In the load test, the power taken up by the server rack amounted to an energy of 19 kWh in 2 h.",
             "And(E1 == 19 * 3600000, t1 == 2 * 3600)", "load_test"),
        ],
        "scenarios": {"operating_state": "In the operating state", "transport_state": "In the transport state",
                      "high_performance_variant": "For the high-performance variant", "load_test": "In the load test"},
        "expected": {"all": "sat", "operating_state": "unsat", "transport_state": "sat",
                     "high_performance_variant": "unsat", "load_test": "unsat"},
        "implicit": {
            "SD-mass-rack": "m_rack == m_frame + 2 * m_pdu + 10 * m_server",
            "SD-mass-loaded": "m_rack_loaded == m_rack + m_cabling",
            "AGG-server": "P_server_total == 10 * P_server",
            "DEF-power-load": "E1 == P1 * t1",
            "DEF-mean-load": "P1 <= P_rack",
            "DOM": "And(m_rack >= 0, t1 > 0)",
        },
        "conflicts": [
            {"id": "C1", "scenario": "operating_state", "in_scope": True,
             "cores": [{"statements": ["SYS-01", "MEC-01", "MEC-02", "MEC-03", "MEC-04"],
                        "implicit": ["SD-mass-rack", "SD-mass-loaded"]}],
             "needs": ["composition over the parts list (complete, one level)", "carried load included by scope"],
             "arithmetic": "120 + 2*8 + 10*16 + 12 = 308 kg > 300 kg (2.7 %)"},
            {"id": "C2", "scenario": "high_performance_variant", "in_scope": True,
             "cores": [{"statements": ["SYS-03", "ELE-01"], "implicit": ["AGG-server"]}],
             "needs": ["aggregation over identical parts (ten servers)", "unit conversion W/kW"],
             "arithmetic": "total <= 10 * 800 W = 8 kW < 8.5 kW (5.9 %)"},
            {"id": "C3", "scenario": "load_test", "in_scope": True,
             "cores": [{"statements": ["TST-01", "ELE-02"], "implicit": ["DEF-power-load", "DEF-mean-load"]}],
             "needs": ["definitional relation E = mean(P) * t (ISO 80000-5)", "bound of the maximum carried to the mean"],
             "arithmetic": "19 kWh / 2 h = 9.5 kW > 9.2 kW (3.3 %)"},
        ],
        "decoys": [
            {"id": "D1", "scenario": "transport_state", "statements": ["SYS-02", "MEC-01", "MEC-02", "MEC-03"],
             "implicit": ["SD-mass-rack"], "trap": "near-miss",
             "arithmetic": "120 + 2*8 + 10*16 = 296 kg <= 311 kg (fits by 4.8 %; the cabling is not included)"},
        ],
    }


def level_2() -> Dict[str, object]:
    return {
        "des": ("The server rack comprises a rack frame, two identical power distribution units, a network switch, "
                "and ten identical servers. The server rack has no further components. Each server comprises a "
                "server chassis, two identical processors, eight identical memory modules, and two identical "
                "solid-state drives. The server has no further components. The cabling is carried by the server "
                "rack; the cabling is not a component of the server rack."),
        "glossary": {"Server": "a computer mounted in the server rack.",
                     "Server chassis": "the housing and main board of a server.",
                     "Network switch": "the switch that connects the servers of the server rack to the network.",
                     "High-memory variant": "the variant of the server rack with the most working memory.",
                     "Standard variant": "the variant of the server rack with the standard equipment."},
        "drop_glossary": [],
        "statements": [
            ("MEC-01", "The rack frame has a mass of 120 kg.", "m_frame == 120", None),
            ("MEC-02", "Each power distribution unit has a mass of 8000 g.", "m_pdu == 8", None),
            ("MEC-03", "The mass of the network switch shall be at least 6.5 kg.", "m_switch >= 6.5", None),
            ("MEC-04", "Each server chassis has a mass of 14 kg.", "m_chassis == 14", None),
            ("MEC-05", "Each processor has a mass of 450 g.", "m_cpu == 0.45", None),
            ("MEC-06", "Each memory module has a mass of 35 g.", "m_dimm == 0.035", None),
            ("MEC-07", "Each solid-state drive has a mass of 150 g.", "m_ssd == 0.15", None),
            ("MEC-08", "The cabling has a mass of 12 kg.", "m_cabling == 12", None),
            ("ELE-01", "The power taken up by each memory module shall not exceed 10 W.", "P_dimm <= 10", None),
            ("ELE-02", "The power taken up by each processor shall not exceed 300 W.", "P_cpu <= 300", None),
            ("ELE-03", "The power taken up by the server rack shall not exceed 9.2 kW.", "P_rack <= 9200", None),
            ("ELE-04", "The power taken up by the network switch shall not exceed 350 W.", "P_switch <= 350", None),
            ("SYS-01", "In the operating state, the mass of the server rack, including the cabling, shall not "
                       "exceed 306.8 kg.", "m_rack_loaded <= 306.8", "operating_state"),
            ("SYS-02", "In the transport state, the mass of the server rack shall not exceed 301.8 kg.",
             "m_rack <= 301.8", "transport_state"),
            ("SYS-03", "For the high-memory variant, the total power taken up by all memory modules of the server rack shall "
                       "be at least 0.81 kW.", "P_dimm_total >= 810", "high_memory_variant"),
            ("SYS-04", "For the standard variant, the total power taken up by all processors of the server rack shall be at "
                       "least 5.9 kW.", "P_cpu_total >= 5900", "standard_variant"),
            ("TST-01", "In the load test, the power taken up by the server rack amounted to an energy of 30.9 kWh in 200 min.",
             "And(E1 == 30.9 * 3600000, t1 == 200 * 60)", "load_test"),
        ],
        "scenarios": {"operating_state": "In the operating state", "transport_state": "In the transport state",
                      "high_memory_variant": "For the high-memory variant", "standard_variant": "For the standard variant",
                      "load_test": "In the load test"},
        "expected": {"all": "sat", "operating_state": "unsat", "transport_state": "sat",
                     "high_memory_variant": "unsat", "standard_variant": "sat", "load_test": "unsat"},
        "implicit": {
            "SD-mass-server": "m_server == m_chassis + 2 * m_cpu + 8 * m_dimm + 2 * m_ssd",
            "SD-mass-rack": "m_rack == m_frame + 2 * m_pdu + m_switch + 10 * m_server",
            "SD-mass-loaded": "m_rack_loaded == m_rack + m_cabling",
            "AGG-dimm": "P_dimm_total == 80 * P_dimm",
            "AGG-cpu": "P_cpu_total == 20 * P_cpu",
            "DEF-power-load": "E1 == P1 * t1",
            "DEF-mean-load": "P1 <= P_rack",
            "DOM": "And(m_switch >= 0, m_server >= 0, m_rack >= 0, t1 > 0)",
        },
        "conflicts": [
            {"id": "C1", "scenario": "operating_state", "in_scope": True,
             "cores": [{"statements": ["SYS-01", "MEC-01", "MEC-02", "MEC-03", "MEC-04", "MEC-05", "MEC-06",
                                       "MEC-07", "MEC-08"],
                        "implicit": ["SD-mass-server", "SD-mass-rack", "SD-mass-loaded"]}],
             "needs": ["composition over a two-level parts list (multiplicities 10 x 2, 10 x 8)",
                       "carried load included by scope", "unit conversion g/kg"],
             "arithmetic": ("server = 14 + 2*0.45 + 8*0.035 + 2*0.15 = 15.48 kg; rack >= 120 + 2*8 + 6.5 + 10*15.48 "
                            "= 297.3 kg; with cabling 309.3 kg > 306.8 kg (0.8 %); smallest contribution "
                            "(memory, 2.8 kg) exceeds the margin, so every statement is needed")},
            {"id": "C2", "scenario": "high_memory_variant", "in_scope": True,
             "cores": [{"statements": ["SYS-03", "ELE-01"], "implicit": ["AGG-dimm"]}],
             "needs": ["aggregation two levels down (10 servers x 8 modules = 80)", "unit conversion W/kW"],
             "arithmetic": "total <= 80 * 10 W = 800 W < 0.81 kW (1.2 %)"},
            {"id": "C3", "scenario": "load_test", "in_scope": True,
             "cores": [{"statements": ["TST-01", "ELE-03"], "implicit": ["DEF-power-load", "DEF-mean-load"]}],
             "needs": ["definitional relation E = mean(P) * t (ISO 80000-5)", "unit conversion kWh/min"],
             "arithmetic": "30.9 kWh / 200 min = 9.27 kW > 9.2 kW (0.8 %)"},
        ],
        "decoys": [
            {"id": "D1", "scenario": "transport_state",
             "statements": ["SYS-02", "MEC-01", "MEC-02", "MEC-03", "MEC-04", "MEC-05", "MEC-06", "MEC-07"],
             "implicit": ["SD-mass-server", "SD-mass-rack"], "trap": "unit-unaware",
             "arithmetic": "rack = 297.3 kg <= 301.8 kg (fits by 1.5 %); unit-unaware, 2*8000 g alone exceeds it",
             "naive": ["m_rack == 120 + 2 * 8000 + 6.5 + 10 * (14 + 2 * 450 + 8 * 35 + 2 * 150)", "m_rack <= 301.8"]},
            {"id": "D2", "scenario": "standard_variant", "statements": ["SYS-04", "ELE-02"],
             "implicit": ["AGG-cpu"], "trap": "wrong multiplicity",
             "arithmetic": "20 * 300 W = 6 kW >= 5.9 kW (fits by 1.7 %); with the per-server multiplicity 2 it would not",
             "naive": ["P_cpu_total == 2 * P_cpu", "P_cpu <= 300", "P_cpu_total >= 5900"]},
        ],
    }


def level_3() -> Dict[str, object]:
    mec = ["MEC-%02d" % i for i in range(1, 12)]
    return {
        "des": ("The server rack comprises a rack frame, two identical power distribution units, a top-of-rack "
                "switch, and four identical blade chassis. The server rack has no further components. Each blade "
                "chassis comprises a chassis frame, two identical power supply units, a management module, and "
                "eight identical blade servers. The blade chassis has no further components. Each blade server "
                "comprises a server board, two identical processors, sixteen identical memory modules, and two "
                "identical solid-state drives. The blade server has no further components. The cabling is carried "
                "by the server rack; the cabling is not a component of the server rack."),
        "glossary": {"Top-of-rack switch": "the network switch at the top of the server rack.",
                     "Blade chassis": "an enclosure in the server rack that holds blade servers.",
                     "Chassis frame": "the housing of a blade chassis.",
                     "Power supply unit": "a unit of a blade chassis that converts the supply voltage for the blade servers.",
                     "Rated output power": "the largest power that a power supply unit delivers.",
                     "Management module": "the module that monitors and controls a blade chassis.",
                     "Blade server": "a computer on a single board in a blade chassis.",
                     "Server board": "the main board of a blade server.",
                     "High-memory variant": "the variant of the server rack with the most working memory.",
                     "Standard variant": "the variant of the server rack with the standard equipment.",
                     "Endurance test": "a test of the server rack at high load over a long time.",
                     "Stress test": "a test in which all processors run at full load."},
        "drop_glossary": [],
        "statements": [
            ("MEC-01", "The rack frame has a mass of 142 kg.", "m_frame == 142", None),
            ("MEC-02", "Each power distribution unit has a mass of 9500 g.", "m_pdu == 9.5", None),
            ("MEC-03", "The mass of the top-of-rack switch shall be at least 8.2 lb.", f"m_switch >= 8.2 * {LB}", None),
            ("MEC-04", "Each chassis frame has a mass of 38 kg.", "m_cframe == 38", None),
            ("MEC-05", "Each power supply unit has a mass of 2900 g.", "m_psu == 2.9", None),
            ("MEC-06", "Each management module has a mass of 1.1 kg.", "m_mm == 1.1", None),
            ("MEC-07", "Each server board has a mass of 3.2 lb.", f"m_board == 3.2 * {LB}", None),
            ("MEC-08", "Each processor has a mass of 450 g.", "m_cpu == 0.45", None),
            ("MEC-09", "Each memory module has a mass of 1.2 oz.", f"m_dimm == 1.2 * {OZ}", None),
            ("MEC-10", "Each solid-state drive has a mass of 80 g.", "m_ssd == 0.08", None),
            ("MEC-11", "The cabling has a mass of 18 kg.", "m_cabling == 18", None),
            ("ELE-01", "The power taken up by each memory module shall not exceed 12 W.", "P_dimm <= 12", None),
            ("ELE-02", "The power taken up by each processor shall not exceed 350 W.", "P_cpu <= 350", None),
            ("ELE-03", "The power taken up by the server rack shall not exceed 28 kW.", "P_rack <= 28000", None),
            ("ELE-04", "The rated output power of every power supply unit shall be at least 3 kW.", "P_psu_out >= 3000", None),
            ("ELE-05", "The power taken up by the top-of-rack switch shall not exceed 450 W.", "P_switch <= 450", None),
            ("SYS-01", "In the operating state, the mass of the server rack, including the cabling, shall not "
                       "exceed 459.5 kg.", "m_rack_loaded <= 459.5", "operating_state"),
            ("SYS-02", "In the transport state, the mass of the server rack shall not exceed 975 lb.",
             f"m_rack <= 975 * {LB}", "transport_state"),
            ("SYS-03", "For the high-memory variant, the total power taken up by all memory modules of the server rack shall "
                       "be at least 6.16 kW.", "P_dimm_total >= 6160", "high_memory_variant"),
            ("SYS-04", "For the standard variant, the total power taken up by all processors of the server rack shall be at "
                       "least 22.35 kW.", "P_cpu_total >= 22350", "standard_variant"),
            ("TST-01", "In the load test, the power taken up by the server rack amounted to an energy of 95.4 kWh in 204 min.",
             "And(E1 == 95.4 * 3600000, t1 == 204 * 60)", "load_test"),
            ("TST-02", "In the endurance test, the power taken up by the server rack amounted to an energy of 333 kWh in 11.9 h.",
             "And(E2 == 333 * 3600000, t2 == 11.9 * 3600)", "endurance_test"),
            ("TST-03", "In the stress test, the total power taken up by all processors of the server rack amounted to an energy of "
                       "15.75 kWh in 42 min.", "And(E3 == 15.75 * 3600000, t3 == 42 * 60)", "stress_test"),
        ],
        "scenarios": {"operating_state": "In the operating state", "transport_state": "In the transport state",
                      "high_memory_variant": "For the high-memory variant", "standard_variant": "For the standard variant",
                      "load_test": "In the load test", "endurance_test": "In the endurance test",
                      "stress_test": "In the stress test"},
        "expected": {"all": "sat", "operating_state": "unsat", "transport_state": "sat", "high_memory_variant": "unsat",
                     "standard_variant": "sat", "load_test": "unsat", "endurance_test": "sat", "stress_test": "unsat"},
        "implicit": {
            "SD-mass-blade": "m_blade == m_board + 2 * m_cpu + 16 * m_dimm + 2 * m_ssd",
            "SD-mass-chassis": "m_chassis == m_cframe + 2 * m_psu + m_mm + 8 * m_blade",
            "SD-mass-rack": "m_rack == m_frame + 2 * m_pdu + m_switch + 4 * m_chassis",
            "SD-mass-loaded": "m_rack_loaded == m_rack + m_cabling",
            "AGG-dimm": "P_dimm_total == 512 * P_dimm",
            "AGG-cpu": "P_cpu_total == 64 * P_cpu",
            "DEF-power-load": "E1 == P1 * t1",
            "DEF-mean-load": "P1 <= P_rack",
            "DEF-power-endurance": "E2 == P2 * t2",
            "DEF-mean-endurance": "P2 <= P_rack",
            "DEF-power-stress": "E3 == P3 * t3",
            "DEF-mean-stress": "P3 <= P_cpu_total",
            "DOM": "And(m_switch >= 0, m_blade >= 0, m_chassis >= 0, m_rack >= 0, t1 > 0, t2 > 0, t3 > 0)",
        },
        "conflicts": [
            {"id": "C1", "scenario": "operating_state", "in_scope": True,
             "cores": [{"statements": ["SYS-01"] + mec,
                        "implicit": ["SD-mass-blade", "SD-mass-chassis", "SD-mass-rack", "SD-mass-loaded"]}],
             "needs": ["composition over a three-level parts list (4 x 8 x 16)", "carried load included by scope",
                       "unit conversion g/kg/lb/oz"],
             "arithmetic": ("blade = 1.4515 + 0.9 + 0.5443 + 0.16 = 3.0558 kg; chassis = 38 + 5.8 + 1.1 + 8*3.0558 "
                            "= 69.3465 kg; rack >= 142 + 19 + 3.7195 + 4*69.3465 = 442.1053 kg; with cabling "
                            "460.1053 kg > 459.5 kg (0.13 %); smallest contribution (switch, 3.72 kg) exceeds the margin")},
            {"id": "C2", "scenario": "high_memory_variant", "in_scope": True,
             "cores": [{"statements": ["SYS-03", "ELE-01"], "implicit": ["AGG-dimm"]}],
             "needs": ["aggregation three levels down (4 x 8 x 16 = 512)", "unit conversion W/kW"],
             "arithmetic": "total <= 512 * 12 W = 6.144 kW < 6.16 kW (0.26 %)"},
            {"id": "C3", "scenario": "load_test", "in_scope": True,
             "cores": [{"statements": ["TST-01", "ELE-03"], "implicit": ["DEF-power-load", "DEF-mean-load"]}],
             "needs": ["definitional relation E = mean(P) * t (ISO 80000-5)", "unit conversion kWh/min"],
             "arithmetic": "95.4 kWh / 204 min = 28.059 kW > 28 kW (0.21 %)"},
            {"id": "C4", "scenario": "stress_test", "in_scope": True,
             "cores": [{"statements": ["TST-03", "ELE-02"],
                        "implicit": ["AGG-cpu", "DEF-power-stress", "DEF-mean-stress"]}],
             "needs": ["definitional relation on an aggregated total (mean power of all processors)",
                       "aggregation three levels down (4 x 8 x 2 = 64)", "unit conversion kWh/min"],
             "arithmetic": "15.75 kWh / 42 min = 22.5 kW > 64 * 350 W = 22.4 kW (0.45 %)"},
        ],
        "decoys": [
            {"id": "D1", "scenario": "transport_state", "statements": ["SYS-02"] + mec[:-1],
             "implicit": ["SD-mass-blade", "SD-mass-chassis", "SD-mass-rack"], "trap": "unit-unaware",
             "arithmetic": "rack = 442.1053 kg <= 975 lb = 442.2526 kg (fits by 0.15 kg, 0.03 %)",
             "naive": ["m_rack == 142 + 2 * 9500 + 8.2 + 4 * (38 + 2 * 2900 + 1.1 + 8 * (3.2 + 2 * 450 + 16 * 1.2 + 2 * 80))",
                       "m_rack <= 975"]},
            {"id": "D2", "scenario": "standard_variant", "statements": ["SYS-04", "ELE-02"],
             "implicit": ["AGG-cpu"], "trap": "wrong multiplicity",
             "arithmetic": "64 * 350 W = 22.4 kW >= 22.35 kW (fits by 0.22 %); with 8 x 2 = 16 it would not",
             "naive": ["P_cpu_total == 16 * P_cpu", "P_cpu <= 350", "P_cpu_total >= 22350"]},
            {"id": "D3", "scenario": "endurance_test", "statements": ["TST-02", "ELE-03"],
             "implicit": ["DEF-power-endurance", "DEF-mean-endurance"], "trap": "near-miss",
             "arithmetic": "333 kWh / 11.9 h = 27.983 kW <= 28 kW (fits by 0.06 %)"},
        ],
    }


def build(name: str, spec: Dict[str, object]) -> Path:
    out = ROOT / "benchmarks" / name
    spec = move_tests(spec)
    (out / "input").mkdir(parents=True, exist_ok=True)
    (out / "input" / "tst.txt").unlink(missing_ok=True)
    (out / "input" / "des.txt").write_text(f"=== System Description (SD) ===\n{spec['des']}\n", encoding="utf-8")
    gls = {k: v for k, v in COMMON_GLOSSARY.items() if k not in spec["drop_glossary"]}
    scen = set(spec["scenarios"])
    if "transport_state" not in scen:
        gls.pop("Transport state", None)
    gls.update(spec["glossary"])
    body = "\n".join(f"{t}: {d}" for t, d in sorted(gls.items(), key=lambda x: x[0].lower()))
    (out / "input" / "gls.txt").write_text(f"=== Glossary (GLS) ===\n{body}\n", encoding="utf-8")
    by_file: Dict[str, List[str]] = {}
    oracle: Dict[str, object] = {}
    for sid, text, formula, scenario in spec["statements"]:
        by_file.setdefault(sid.split("-")[0], []).append(f"{sid}: {text}")
        oracle[sid] = {"formula": formula, "scenario": scenario} if scenario else formula
    for prefix, lines in by_file.items():
        fname, title = FILES[prefix]
        (out / "input" / fname).write_text(f"=== {title} ===\n" + "\n".join(lines) + "\n", encoding="utf-8")
    gt = {
        "benchmark": name, "field": "data centre", "system_description": "des.txt", "glossary": "gls.txt",
        "statements": len(spec["statements"]), "scenarios": spec["scenarios"], "expected": spec["expected"],
        "conflicts": spec["conflicts"], "decoys": spec["decoys"],
        "oracle": {"statements": oracle, "implicit": spec["implicit"]},
    }
    header = (f"# Ground truth of benchmarks/{name}, generated by scripts/make_complexity.py; do not edit.\n"
              "# Format: benchmarks/README.md. Checked by scripts/check_benchmarks.py.\n")
    (out / "ground_truth.yaml").write_text(header + yaml.safe_dump(gt, sort_keys=False, allow_unicode=True, width=120),
                                           encoding="utf-8")
    return out


def move_tests(spec: Dict[str, object]) -> Dict[str, object]:
    """Test results (TST-n, with their condition) go into ele.txt, after the requirements they meet."""
    import json
    import re

    n = max(int(s.split("-")[1]) for s, *_ in spec["statements"] if s.startswith("ELE-"))
    new = {}
    for sid, *_ in spec["statements"]:
        if sid.startswith("TST-"):
            n += 1
            new[sid] = f"ELE-{n:02d}"
    text = re.sub(r"\bTST-\d+\b", lambda m: new[m.group()], json.dumps(spec))
    return json.loads(text, object_hook=None) | {"statements": [tuple(s) for s in json.loads(text)["statements"]]}


def main() -> int:
    for name, spec in (("cx_1", level_1()), ("cx_2", level_2()), ("cx_3", level_3())):
        print(f"wrote {build(name, spec).relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
