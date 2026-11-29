"""Write examples/responses.jsonl: invented responses from six made-up respondents.

The data is simulated, not collected from any real model or person. Each respondent
has a fixed ability, each item has a difficulty set by its label, and a seeded random
generator picks the answers. A few items are overridden by hand so the analysis shows
the cases it is meant to flag: items everyone gets right, a distractor nobody picks,
and one trap that the stronger respondents fall for.

    python scripts/make_example_responses.py
"""

from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

ABILITY = {"model-a": 1.8, "model-b": 1.1, "model-c": 0.5, "model-d": 0.0, "model-e": -0.6, "model-f": -1.3}
BASE_DIFFICULTY = {"easy": -1.2, "medium": 0.0, "hard": 1.1}
ALL_CORRECT = {"TD-05", "FM-02", "MD-07", "MP-08", "FM-04"}
TRAP_ITEM = "SM-07"  # the stronger respondents pick the "mid-depth" distractor
TRAP_MARKER = "halfway up the section"


def main() -> None:
    items = [json.loads(line) for line in (ROOT / "data" / "questions.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    rng = random.Random(2024)
    rows = []
    for item in items:
        wrong = [l for l in "ABCD" if l != item["answer"]]
        weights = {l: rng.uniform(0.3, 1.0) for l in wrong}
        if rng.random() < 0.5:  # one distractor that nobody finds tempting
            weights[rng.choice(wrong)] = 0.0
        difficulty = BASE_DIFFICULTY[item["difficulty"]] + rng.uniform(-0.5, 0.5)
        for who, ability in ABILITY.items():
            p_correct = 1 / (1 + math.exp(-(ability - difficulty) * 1.4))
            if item["id"] in ALL_CORRECT:
                choice = item["answer"]
            elif item["id"] == TRAP_ITEM:
                trap = next(l for l in wrong if TRAP_MARKER in item["distractor_rationale"][l])
                strong = ability >= 0.5
                choice = trap if strong else (item["answer"] if rng.random() < 0.8 else rng.choice(wrong))
            elif rng.random() < p_correct:
                choice = item["answer"]
            else:
                total = sum(weights.values())
                pick = rng.uniform(0, total)
                for l in wrong:
                    pick -= weights[l]
                    if pick <= 0:
                        choice = l
                        break
                else:
                    choice = wrong[-1]
            rows.append({"model": who, "id": item["id"], "choice": choice})
    out = ROOT / "examples" / "responses.jsonl"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    print(f"wrote {len(rows)} responses to {out}")


if __name__ == "__main__":
    sys.exit(main())
