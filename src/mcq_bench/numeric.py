"""Recompute the numeric items of the bank from their stated inputs.

Every numeric question carries a "calc" record::

    "calc": {
      "formula": "torricelli",
      "inputs": {"g": 9.81, "h": 5.0},
      "mistakes": {"A": "no_factor_2", "C": "no_sqrt", "D": "half_g_h"}
    }

``formula`` names an entry of ``CALCS``. ``inputs`` are the numbers printed in
the stem, in the units the stem uses. ``mistakes`` maps each distractor letter to
the named wrong calculation it stands for. ``check_item`` recomputes the correct
value and every mistake and compares them with the option text within 1 %.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple

TOLERANCE = 0.01
R_UNIVERSAL = 8.314  # J/(mol K), used only by a distractor

Inputs = Dict[str, float]


@dataclass(frozen=True)
class Calc:
    unit: str
    correct: Callable[[Inputs], float]
    mistakes: Dict[str, Callable[[Inputs], float]]


def _hyp(a: float, b: float) -> float:
    return math.hypot(a, b)


CALCS: Dict[str, Calc] = {
    # --- thermodynamics -------------------------------------------------
    "ideal_gas_mass": Calc(
        "kg",
        lambda x: (x["p_gauge_kPa"] + x["p_atm_kPa"]) * 1e3 * x["V_m3"] / (x["R"] * (x["T_C"] + 273)),
        {
            "gauge_pressure": lambda x: x["p_gauge_kPa"] * 1e3 * x["V_m3"] / (x["R"] * (x["T_C"] + 273)),
            "celsius_as_kelvin": lambda x: (x["p_gauge_kPa"] + x["p_atm_kPa"]) * 1e3 * x["V_m3"] / (x["R"] * x["T_C"]),
            "universal_gas_constant": lambda x: (x["p_gauge_kPa"] + x["p_atm_kPa"]) * 1e3 * x["V_m3"] / (R_UNIVERSAL * (x["T_C"] + 273)),
        },
    ),
    "carnot_work": Calc(
        "kW",
        lambda x: x["Q_kW"] * (1 - (x["TL_C"] + 273) / (x["TH_C"] + 273)),
        {
            "celsius_in_ratio": lambda x: x["Q_kW"] * (1 - x["TL_C"] / x["TH_C"]),
            "ratio_inverted": lambda x: x["Q_kW"] * (x["TL_C"] + 273) / (x["TH_C"] + 273),
            "heat_pump_cop": lambda x: x["Q_kW"] * (x["TH_C"] + 273) / (x["TH_C"] - x["TL_C"]),
        },
    ),
    "nozzle_velocity": Calc(
        "m/s",
        lambda x: math.sqrt(2 * x["cp"] * (x["T1"] - x["T2"])),
        {
            "no_factor_2": lambda x: math.sqrt(x["cp"] * (x["T1"] - x["T2"])),
            "uses_cv": lambda x: math.sqrt(2 * x["cv"] * (x["T1"] - x["T2"])),
            "kj_unit_slip": lambda x: math.sqrt(2 * (x["cp"] / 1000) * (x["T1"] - x["T2"])),
        },
    ),
    "isentropic_T2": Calc(
        "K",
        lambda x: x["T1"] * (x["p2"] / x["p1"]) ** ((x["k"] - 1) / x["k"]),
        {
            "exponent_k_minus_1": lambda x: x["T1"] * (x["p2"] / x["p1"]) ** (x["k"] - 1),
            "exponent_one_over_k": lambda x: x["T1"] * (x["p2"] / x["p1"]) ** (1 / x["k"]),
            "constant_volume": lambda x: x["T1"] * x["p2"] / x["p1"],
        },
    ),
    "closed_system_dU": Calc(
        "kJ",
        lambda x: x["Q"] - x["p"] * (x["V2"] - x["V1"]),
        {
            "work_sign": lambda x: x["Q"] + x["p"] * (x["V2"] - x["V1"]),
            "ignore_work": lambda x: x["Q"],
            "final_volume_only": lambda x: x["Q"] - x["p"] * x["V2"],
        },
    ),
    # --- fluid mechanics ------------------------------------------------
    "abs_pressure_depth": Calc(
        "kPa",
        lambda x: x["p_atm"] + x["rho"] * x["g"] * x["h"] / 1e3,
        {
            "gauge_only": lambda x: x["rho"] * x["g"] * x["h"] / 1e3,
            "depth_added": lambda x: x["p_atm"] + x["h"],
            "density_unit_slip": lambda x: x["p_atm"] + (x["rho"] / 1e3) * x["g"] * x["h"] / 1e3,
        },
    ),
    "reynolds": Calc(
        "",
        lambda x: x["rho"] * x["V"] * (x["D_mm"] / 1e3) / (x["mu_mPas"] * 1e-3),
        {
            "radius_for_diameter": lambda x: x["rho"] * x["V"] * (x["D_mm"] / 2e3) / (x["mu_mPas"] * 1e-3),
            "no_density": lambda x: x["V"] * (x["D_mm"] / 1e3) / (x["mu_mPas"] * 1e-3),
            "decimal_slip": lambda x: x["rho"] * x["V"] * (x["D_mm"] / 1e4) / (x["mu_mPas"] * 1e-3),
        },
    ),
    "torricelli": Calc(
        "m/s",
        lambda x: math.sqrt(2 * x["g"] * x["h"]),
        {
            "no_factor_2": lambda x: math.sqrt(x["g"] * x["h"]),
            "no_sqrt": lambda x: 2 * x["g"] * x["h"],
            "half_g_h": lambda x: math.sqrt(x["g"] * x["h"] / 2),
        },
    ),
    "pump_power": Calc(
        "kW",
        lambda x: x["rho"] * x["g"] * (x["Q_Ls"] / 1e3) * x["H"] / (x["eta_pct"] / 100) / 1e3,
        {
            "efficiency_multiplied": lambda x: x["rho"] * x["g"] * (x["Q_Ls"] / 1e3) * x["H"] * (x["eta_pct"] / 100) / 1e3,
            "hydraulic_power_only": lambda x: x["rho"] * x["g"] * (x["Q_Ls"] / 1e3) * x["H"] / 1e3,
            "forgot_g": lambda x: x["rho"] * (x["Q_Ls"] / 1e3) * x["H"] / (x["eta_pct"] / 100) / 1e3,
        },
    ),
    "head_loss": Calc(
        "m",
        lambda x: x["f"] * (x["L"] / (x["D_mm"] / 1e3)) * x["V"] ** 2 / (2 * x["g"]),
        {
            "v2_over_g": lambda x: x["f"] * (x["L"] / (x["D_mm"] / 1e3)) * x["V"] ** 2 / x["g"],
            "velocity_not_squared": lambda x: x["f"] * (x["L"] / (x["D_mm"] / 1e3)) * x["V"] / (2 * x["g"]),
            "dropped_diameter": lambda x: x["f"] * x["L"] * x["V"] ** 2 / (2 * x["g"]),
        },
    ),
    # --- strength of materials ------------------------------------------
    "axial_elongation": Calc(
        "mm",
        lambda x: x["P_kN"] * 1e3 * x["L_m"] * 1e3 / (math.pi * x["d_mm"] ** 2 / 4 * x["E_GPa"] * 1e3),
        {
            "radius_as_diameter": lambda x: x["P_kN"] * 1e3 * x["L_m"] * 1e3 / (math.pi * (x["d_mm"] / 2) ** 2 / 4 * x["E_GPa"] * 1e3),
            "area_without_quarter": lambda x: x["P_kN"] * 1e3 * x["L_m"] * 1e3 / (math.pi * x["d_mm"] ** 2 * x["E_GPa"] * 1e3),
            "square_area": lambda x: x["P_kN"] * 1e3 * x["L_m"] * 1e3 / (x["d_mm"] ** 2 * x["E_GPa"] * 1e3),
        },
    ),
    "torsion_stress": Calc(
        "MPa",
        lambda x: 16 * x["T_Nm"] * 1e3 / (math.pi * x["d_mm"] ** 3),
        {
            "c_equals_d": lambda x: 32 * x["T_Nm"] * 1e3 / (math.pi * x["d_mm"] ** 3),
            "j_with_16": lambda x: 8 * x["T_Nm"] * 1e3 / (math.pi * x["d_mm"] ** 3),
            "diameter_for_radius": lambda x: 2 * x["T_Nm"] * 1e3 / (math.pi * x["d_mm"] ** 3),
        },
    ),
    "bending_stress": Calc(
        "MPa",
        lambda x: 6 * (x["P_kN"] * 1e3 * x["L_m"] * 1e3 / 4) / (x["b_mm"] * x["h_mm"] ** 2),
        {
            "moment_pl_over_8": lambda x: 6 * (x["P_kN"] * 1e3 * x["L_m"] * 1e3 / 8) / (x["b_mm"] * x["h_mm"] ** 2),
            "swapped_b_and_h": lambda x: 6 * (x["P_kN"] * 1e3 * x["L_m"] * 1e3 / 4) / (x["h_mm"] * x["b_mm"] ** 2),
            "moment_pl": lambda x: 6 * (x["P_kN"] * 1e3 * x["L_m"] * 1e3) / (x["b_mm"] * x["h_mm"] ** 2),
        },
    ),
    "euler_load": Calc(
        "kN",
        lambda x: math.pi ** 2 * x["E_GPa"] * 1e9 * (math.pi * (x["d_mm"] / 1e3) ** 4 / 64) / x["L_m"] ** 2 / 1e3,
        {
            "fixed_fixed_ends": lambda x: 4 * math.pi ** 2 * x["E_GPa"] * 1e9 * (math.pi * (x["d_mm"] / 1e3) ** 4 / 64) / x["L_m"] ** 2 / 1e3,
            "polar_moment": lambda x: math.pi ** 2 * x["E_GPa"] * 1e9 * (math.pi * (x["d_mm"] / 1e3) ** 4 / 32) / x["L_m"] ** 2 / 1e3,
            "cantilever_ends": lambda x: math.pi ** 2 * x["E_GPa"] * 1e9 * (math.pi * (x["d_mm"] / 1e3) ** 4 / 64) / (2 * x["L_m"]) ** 2 / 1e3,
        },
    ),
    "principal_stress": Calc(
        "MPa",
        lambda x: (x["sx"] + x["sy"]) / 2 + _hyp((x["sx"] - x["sy"]) / 2, x["txy"]),
        {
            "no_halving": lambda x: (x["sx"] + x["sy"]) / 2 + _hyp(x["sx"] - x["sy"], x["txy"]),
            "radius_only": lambda x: _hyp((x["sx"] - x["sy"]) / 2, x["txy"]),
            "linear_sum": lambda x: x["sx"] + x["txy"],
        },
    ),
    # --- machine design -------------------------------------------------
    "motor_torque": Calc(
        "N·m",
        lambda x: x["P_kW"] * 1e3 / (2 * math.pi * x["N_rpm"] / 60),
        {
            "rpm_not_converted": lambda x: x["P_kW"] * 1e3 / x["N_rpm"],
            "revolutions_per_second": lambda x: x["P_kW"] * 1e3 / (x["N_rpm"] / 60),
            "missing_divide_by_60": lambda x: x["P_kW"] * 1e3 / (2 * math.pi * x["N_rpm"]),
        },
    ),
    "gear_output_torque": Calc(
        "N·m",
        lambda x: x["T_in"] * (x["z_gear"] / x["z_pinion"]) * x["eta_pct"] / 100,
        {
            "ratio_inverted": lambda x: x["T_in"] * (x["z_pinion"] / x["z_gear"]) * x["eta_pct"] / 100,
            "ignore_efficiency": lambda x: x["T_in"] * (x["z_gear"] / x["z_pinion"]),
            "divide_by_efficiency": lambda x: x["T_in"] * (x["z_gear"] / x["z_pinion"]) / (x["eta_pct"] / 100),
        },
    ),
    "bolt_shear": Calc(
        "MPa",
        lambda x: x["F_kN"] * 1e3 / (x["n"] * math.pi * x["d_mm"] ** 2 / 4),
        {
            "one_bolt_carries_all": lambda x: x["F_kN"] * 1e3 / (math.pi * x["d_mm"] ** 2 / 4),
            "assumed_double_shear": lambda x: x["F_kN"] * 1e3 / (2 * x["n"] * math.pi * x["d_mm"] ** 2 / 4),
            "area_without_quarter": lambda x: x["F_kN"] * 1e3 / (x["n"] * math.pi * x["d_mm"] ** 2),
        },
    ),
    "goodman_factor": Calc(
        "",
        lambda x: 1 / (x["sa"] / x["Se"] + x["sm"] / x["Sut"]),
        {
            "ignore_mean_stress": lambda x: x["Se"] / x["sa"],
            "sum_not_inverted": lambda x: x["sa"] / x["Se"] + x["sm"] / x["Sut"],
            "limits_swapped": lambda x: 1 / (x["sa"] / x["Sut"] + x["sm"] / x["Se"]),
        },
    ),
    "bearing_life": Calc(
        "million revolutions",
        lambda x: (x["C_kN"] / x["P_kN"]) ** x["p"],
        {
            "roller_exponent": lambda x: (x["C_kN"] / x["P_kN"]) ** (10 / 3),
            "no_exponent": lambda x: x["C_kN"] / x["P_kN"],
            "exponent_two": lambda x: (x["C_kN"] / x["P_kN"]) ** 2,
        },
    ),
    # --- manufacturing processes ----------------------------------------
    "spindle_speed": Calc(
        "rpm",
        lambda x: 1000 * x["V_m_min"] / (math.pi * x["D_mm"]),
        {
            "radius_for_diameter": lambda x: 1000 * x["V_m_min"] / (math.pi * x["D_mm"] / 2),
            "no_unit_conversion": lambda x: x["V_m_min"] / (math.pi * x["D_mm"]),
            "pi_in_numerator": lambda x: 1000 * x["V_m_min"] * math.pi / x["D_mm"],
        },
    ),
    "mrr": Calc(
        "cm³/min",
        lambda x: x["V_m_min"] * x["f_mm"] * x["d_mm"],
        {
            "metres_not_converted": lambda x: x["V_m_min"] * x["f_mm"] * x["d_mm"] / 1e3,
            "mm3_read_as_cm3": lambda x: x["V_m_min"] * 1e3 * x["f_mm"] * x["d_mm"],
            "forgot_depth": lambda x: x["V_m_min"] * x["f_mm"],
        },
    ),
    "blanking_force": Calc(
        "kN",
        lambda x: x["tau_MPa"] * math.pi * x["D_mm"] * x["t_mm"] / 1e3,
        {
            "tensile_for_shear": lambda x: x["uts_MPa"] * math.pi * x["D_mm"] * x["t_mm"] / 1e3,
            "radius_for_diameter": lambda x: x["tau_MPa"] * math.pi * (x["D_mm"] / 2) * x["t_mm"] / 1e3,
            "area_for_perimeter": lambda x: x["tau_MPa"] * math.pi * x["D_mm"] ** 2 / 4 / 1e3,
        },
    ),
    "chvorinov_time": Calc(
        "s",
        lambda x: x["t0"] * (x["a1"] / x["a0"]) ** 2,
        {
            "linear_in_size": lambda x: x["t0"] * (x["a1"] / x["a0"]),
            "proportional_to_volume": lambda x: x["t0"] * (x["a1"] / x["a0"]) ** 3,
            "fourth_power": lambda x: x["t0"] * (x["a1"] / x["a0"]) ** 4,
        },
    ),
    "weld_heat_input": Calc(
        "kJ/mm",
        lambda x: x["eta"] * x["V"] * x["I"] / x["v_mm_s"] / 1e3,
        {
            "ignore_efficiency": lambda x: x["V"] * x["I"] / x["v_mm_s"] / 1e3,
            "divide_by_efficiency": lambda x: x["V"] * x["I"] / (x["eta"] * x["v_mm_s"]) / 1e3,
            "multiply_by_speed": lambda x: x["eta"] * x["V"] * x["I"] * x["v_mm_s"] / 1e3,
        },
    ),
}

_NUMBER = re.compile(r"[-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?")
_OPTION = re.compile(
    r"^\s*([-+]?\d[\d,]*(?:\.\d+)?(?:[eE][-+]?\d+)?)\s*([A-Za-zµΩ°%][^\d]*?)?\s*$"
)


def parse_option(text: str) -> Optional[Tuple[float, str]]:
    """Return (value, unit) when an option is a number with an optional unit."""
    match = _OPTION.match(text)
    if not match:
        return None
    value = float(match.group(1).replace(",", ""))
    unit = " ".join((match.group(2) or "").split())
    return value, unit


_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10}


def numbers_in(text: str) -> List[float]:
    """All numbers written in a piece of text, commas removed. Small number words count."""
    out = [float(_WORDS[w]) for w in re.findall(r"[a-z]+", text.lower()) if w in _WORDS]
    for token in _NUMBER.findall(text):
        try:
            out.append(float(token.replace(",", "")))
        except ValueError:
            pass
    return out


def close(value: float, expected: float, tol: float = TOLERANCE) -> bool:
    return abs(value - expected) <= tol * abs(expected)


def recompute(calc_spec: dict) -> Tuple[float, Dict[str, float]]:
    """Return the correct value and the value of each named mistake."""
    calc = CALCS[calc_spec["formula"]]
    inputs = calc_spec["inputs"]
    correct = calc.correct(inputs)
    mistakes = {}
    for letter, name in calc_spec.get("mistakes", {}).items():
        mistakes[letter] = calc.mistakes[name](inputs)
    return correct, mistakes


def check_item(item: dict) -> List[str]:
    """Return problems found when recomputing one item. Empty means it is sound."""
    spec = item.get("calc")
    if not spec:
        return []
    ident = item.get("id", "?")
    formula = spec.get("formula")
    if formula not in CALCS:
        return [f"{ident}: unknown formula {formula!r}"]
    calc = CALCS[formula]
    problems: List[str] = []
    inputs = spec.get("inputs", {})
    stem_numbers = numbers_in(item.get("stem", ""))
    for name, value in inputs.items():
        if not any(close(n, value, 1e-9) for n in stem_numbers):
            problems.append(f"{ident}: input {name}={value} is not written in the stem")
    mistakes = spec.get("mistakes", {})
    unknown = [m for m in mistakes.values() if m not in calc.mistakes]
    if unknown:
        return problems + [f"{ident}: unknown mistake {unknown[0]!r} for {formula}"]
    try:
        correct, wrong = recompute(spec)
    except KeyError as exc:
        return problems + [f"{ident}: formula {formula} needs input {exc}"]

    options = item.get("options", {})
    answer = item.get("answer")
    letters = sorted(options)
    expected_wrong = sorted(set(letters) - {answer})
    if sorted(mistakes) != expected_wrong:
        problems.append(f"{ident}: mistakes must cover exactly the distractors {expected_wrong}")
    for letter in letters:
        parsed = parse_option(str(options[letter]))
        if parsed is None:
            problems.append(f"{ident}: option {letter} is not a number with a unit: {options[letter]!r}")
            continue
        value, unit = parsed
        if unit != calc.unit:
            problems.append(f"{ident}: option {letter} has unit {unit!r}, formula gives {calc.unit!r}")
        if letter == answer:
            if not close(value, correct):
                problems.append(f"{ident}: keyed option {letter} is {value}, recomputed {correct:.4g}")
        elif letter in wrong:
            if not close(value, wrong[letter]):
                problems.append(
                    f"{ident}: option {letter} is {value}, mistake {mistakes[letter]} gives {wrong[letter]:.4g}"
                )
            if close(wrong[letter], correct):
                problems.append(f"{ident}: mistake {mistakes[letter]} lands within 1% of the key")
    return problems


def check_bank(items: List[dict]) -> Tuple[int, List[str]]:
    """Return (number of numeric items checked, problems)."""
    checked = 0
    problems: List[str] = []
    for item in items:
        if item.get("calc"):
            checked += 1
            problems.extend(check_item(item))
    return checked, problems
