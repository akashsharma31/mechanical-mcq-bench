"""Classical item analysis: difficulty, discrimination and distractor use."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .bank import LETTERS, check_responses, require_scorable

TOO_EASY = 0.95
TOO_HARD = 0.2
FLAG_KINDS = ("difficulty", "discrimination", "distractors")


@dataclass
class ItemStats:
    id: str
    topic: str
    answer: str
    n: int
    difficulty: Optional[float]
    discrimination: Optional[float]
    counts: Dict[str, int]
    flags: List[str] = field(default_factory=list)


def point_biserial(correct: Sequence[int], scores: Sequence[float]) -> Optional[float]:
    """Point-biserial correlation between a 0/1 item result and a score.

    r = (M1 - M0) / s * sqrt(p * q), with s the population standard deviation of
    the scores. Returns None when it is undefined: nobody or everybody correct,
    or all scores equal.
    """
    n = len(correct)
    ones = [s for c, s in zip(correct, scores) if c]
    zeros = [s for c, s in zip(correct, scores) if not c]
    if n == 0 or not ones or not zeros:
        return None
    mean = sum(scores) / n
    sd = math.sqrt(sum((s - mean) ** 2 for s in scores) / n)
    if sd == 0:
        return None
    p = len(ones) / n
    m1 = sum(ones) / len(ones)
    m0 = sum(zeros) / len(zeros)
    return (m1 - m0) / sd * math.sqrt(p * (1 - p))


def analyse(items: List[dict], responses: List[dict], ignore: Sequence[str] = ()) -> List[ItemStats]:
    """Item statistics in bank order.

    ``ignore`` silences one kind of flag: "difficulty", "discrimination" or "distractors".

    Discrimination is the point-biserial between the item result and the
    respondent's rest score: the number of other items they got right.
    """
    by_id = require_scorable(items)
    check_responses(by_id, responses)
    given: Dict[str, Dict[str, str]] = {}
    for r in responses:
        given.setdefault(r["respondent"], {})[r["id"]] = r["choice"]
    totals = {
        who: sum(1 for item_id, choice in answers.items() if choice == by_id[item_id]["answer"])
        for who, answers in given.items()
    }

    stats = []
    for item in items:
        counts = {letter: 0 for letter in LETTERS}
        results: List[int] = []
        rest: List[float] = []
        for who, answers in given.items():
            choice = answers.get(item["id"])
            if choice is None:
                continue
            counts[choice] += 1
            hit = int(choice == item["answer"])
            results.append(hit)
            rest.append(totals[who] - hit)
        n = len(results)
        difficulty = sum(results) / n if n else None
        disc = point_biserial(results, rest)
        flags: List[str] = []
        if n == 0:
            flags.append("no responses")
        else:
            if "difficulty" not in ignore and difficulty > TOO_EASY:
                flags.append("too easy")
            if "difficulty" not in ignore and difficulty < TOO_HARD:
                flags.append("too hard")
            if "discrimination" not in ignore and disc is not None and disc < 0:
                flags.append("negative discrimination")
            unchosen = [l for l in LETTERS if l != item["answer"] and counts[l] == 0]
            if "distractors" not in ignore and unchosen:
                flags.append("unchosen distractor " + ", ".join(unchosen))
        stats.append(ItemStats(item["id"], item["topic"], item["answer"], n, difficulty, disc, counts, flags))
    return stats
