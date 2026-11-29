import copy
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
BANK = ROOT / "data" / "questions.jsonl"
RESPONSES = ROOT / "examples" / "responses.jsonl"

GOOD = {
    "id": "T-1",
    "topic": "thermodynamics",
    "difficulty": "easy",
    "stem": "Which property is the same for water before and after an adiabatic throttling valve?",
    "options": {"A": "Specific enthalpy", "B": "Specific entropy", "C": "Static pressure", "D": "Specific volume"},
    "answer": "A",
    "explanation": "Steady flow with no work, heat or elevation change leaves h unchanged.",
    "distractor_rationale": {
        "B": "Confused throttling with an isentropic process.",
        "C": "Forgot that the valve drops the pressure.",
        "D": "Assumed the fluid is incompressible.",
    },
}


@pytest.fixture
def good():
    return copy.deepcopy(GOOD)


def write_jsonl(path, records):
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")
    return path
