import copy
import pytest

from mcq_bench.bank import load_items
from mcq_bench.numeric import CALCS, check_bank, check_item, numbers_in, parse_option, recompute

from conftest import BANK

# Correct values worked out by hand, independent of the formulas in numeric.py.
HAND_VALUES = {
    "TD-01": 2.3229,    # 400 kPa * 0.5 m3 / (287 * 300 K)
    "TD-02": 312.5,     # 500 kW * (1 - 300/800)
    "TD-03": 448.33,    # sqrt(2 * 1005 * 100)
    "TD-04": 543.43,    # 300 * 8^(0.4/1.4)
    "TD-05": 70.0,      # 120 - 200 * 0.25
    "FM-01": 219.02,    # 101.3 + 117.72
    "FM-03": 20000.0,   # 1000 * 0.5 * 0.04 / 0.001
    "FM-04": 9.9045,    # sqrt(98.1)
    "FM-06": 7.848,     # 5.886 kW / 0.75
    "FM-07": 4.0775,    # 0.02 * 1000 * 4 / 19.62
    "SM-02": 1.5915,    # 1e8 / (314.16 * 2e5)
    "SM-03": 39.789,    # 8e6 / (pi * 64000)
    "SM-04": 60.0,      # 5e6 / 83333
    "SM-05": 34.882,    # 9.8696 * 7952 / 2.25 N
    "SM-06": 100.0,     # 50 + sqrt(900 + 1600)
    "MD-01": 49.393,    # 7500 / 151.84
    "MD-02": 86.4,      # 30 * 3 * 0.96
    "MD-03": 127.32,    # 10000 / 78.54
    "MD-04": 1.5385,    # 1 / 0.65
    "MD-05": 27.0,      # 3 ** 3
    "MP-01": 636.62,    # 120000 / (pi * 60)
    "MP-02": 40.0,      # 100 * 0.2 * 2
    "MP-03": 75.398,    # 300 * 251.33 mm2
    "MP-04": 360.0,     # 90 * 4
    "MP-05": 0.96,      # 0.8 * 4800 / 4 J/mm
}


@pytest.fixture(scope="module")
def bank():
    return load_items(BANK)


@pytest.fixture
def numeric_item(bank):
    return copy.deepcopy(next(i for i in bank if i["id"] == "FM-04"))


def test_parse_option():
    assert parse_option("2.32 kg") == (2.32, "kg")
    assert parse_option("20,000") == (20000.0, "")
    assert parse_option("49.4 N·m") == (49.4, "N·m")
    assert parse_option("40 cm³/min") == (40.0, "cm³/min")
    assert parse_option("27 million revolutions") == (27.0, "million revolutions")
    assert parse_option("1,320 K") == (1320.0, "K")
    for text in ("Specific enthalpy", "1/8 of the original", "A factor of 4", ""):
        assert parse_option(text) is None, text
    assert sorted(numbers_in("two bolts carry 1,200 N")) == [2.0, 1200.0]


def test_recomputed_values_match_hand_values(bank):
    numeric = {i["id"]: i for i in bank if i.get("calc")}
    assert set(numeric) == set(HAND_VALUES)
    for item_id, expected in HAND_VALUES.items():
        correct, _ = recompute(numeric[item_id]["calc"])
        assert correct == pytest.approx(expected, rel=1e-3), item_id


def test_numeric_check_passes_on_the_real_bank(bank):
    checked, problems = check_bank(bank)
    assert checked == 25
    assert problems == []


def test_formulas_are_all_used_and_distractors_differ_from_the_key(bank):
    used = {i["calc"]["formula"] for i in bank if i.get("calc")}
    assert used == set(CALCS)
    for item in bank:
        if item.get("calc"):
            correct, wrong = recompute(item["calc"])
            assert len(wrong) == 3
            for letter, value in wrong.items():
                assert abs(value - correct) > 0.01 * abs(correct), (item["id"], letter)


def test_check_catches_wrong_key_distractor_and_unit(numeric_item):
    key = numeric_item["answer"]
    other = next(l for l in "ABCD" if l != key)
    original = dict(numeric_item["options"])

    numeric_item["options"][key] = "9.50 m/s"
    assert any("keyed option" in p for p in check_item(numeric_item))
    numeric_item["options"] = dict(original)

    numeric_item["options"][other] = "12.3 m/s"
    assert any("mistake" in p for p in check_item(numeric_item))
    numeric_item["options"] = dict(original)

    numeric_item["options"][key] = "9.90 km/h"
    assert any("unit" in p for p in check_item(numeric_item))


def test_check_catches_missing_input_and_unknown_formula(numeric_item, bank):
    numeric_item["calc"]["inputs"]["h"] = 6.0
    assert any("input h=6.0" in p for p in check_item(numeric_item))
    numeric_item["calc"]["formula"] = "no_such_formula"
    assert "unknown formula" in check_item(numeric_item)[0]
    conceptual = next(i for i in bank if not i.get("calc"))
    assert check_item(conceptual) == []
