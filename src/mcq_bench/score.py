"""Accuracy per respondent, split by topic and difficulty."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List

from .bank import check_responses, require_scorable


@dataclass
class Tally:
    correct: int = 0
    answered: int = 0

    @property
    def accuracy(self) -> float:
        return self.correct / self.answered if self.answered else 0.0

    def add(self, is_correct: bool) -> None:
        self.answered += 1
        self.correct += int(is_correct)


@dataclass
class RespondentScore:
    respondent: str
    overall: Tally = field(default_factory=Tally)
    by_topic: Dict[str, Tally] = field(default_factory=dict)
    by_difficulty: Dict[str, Tally] = field(default_factory=dict)


def score(items: List[dict], responses: List[dict]) -> List[RespondentScore]:
    """Score responses against the key. Respondents keep their order of first appearance."""
    by_id = require_scorable(items)
    check_responses(by_id, responses)
    scores: Dict[str, RespondentScore] = {}
    for r in responses:
        item = by_id[r["id"]]
        entry = scores.setdefault(r["respondent"], RespondentScore(r["respondent"]))
        is_correct = r["choice"] == item["answer"]
        entry.overall.add(is_correct)
        entry.by_topic.setdefault(item["topic"], Tally()).add(is_correct)
        entry.by_difficulty.setdefault(item["difficulty"], Tally()).add(is_correct)
    return list(scores.values())
