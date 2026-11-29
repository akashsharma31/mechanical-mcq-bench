import math

import pytest

from mcq_bench.analyse import analyse, point_biserial
from mcq_bench.bank import BankError
from mcq_bench.score import score


def item(n, answer, topic="t1", difficulty="easy"):
    return {"id": f"q{n}", "topic": topic, "difficulty": difficulty, "answer": answer,
            "options": {l: l for l in "ABCD"}}


ITEMS = [item(1, "A", "t1", "easy"), item(2, "B", "t1", "hard"), item(3, "C", "t2", "easy")]


def resp(who, qid, choice):
    return {"respondent": who, "id": qid, "choice": choice}


RESPONSES = [
    resp("a", "q1", "A"), resp("a", "q2", "B"), resp("a", "q3", "C"),
    resp("b", "q1", "A"), resp("b", "q2", "B"), resp("b", "q3", "D"),
    resp("c", "q1", "A"), resp("c", "q2", "D"), resp("c", "q3", "D"),
    resp("d", "q1", "B"), resp("d", "q2", "D"), resp("d", "q3", "D"),
]


def test_score_overall_and_breakdowns():
    results = {r.respondent: r for r in score(ITEMS, RESPONSES)}
    assert (results["a"].overall.correct, results["a"].overall.answered) == (3, 3)
    assert results["b"].overall.accuracy == pytest.approx(2 / 3)
    assert results["b"].by_topic["t1"].correct == 2
    assert results["b"].by_topic["t2"].correct == 0
    assert results["c"].by_difficulty["hard"].correct == 0
    assert results["c"].by_difficulty["easy"].answered == 2
    assert results["d"].overall.correct == 0
    partial = score(ITEMS, [resp("a", "q1", "A"), resp("a", "q2", "C")])
    assert (partial[0].overall.correct, partial[0].overall.answered) == (1, 2)


def test_score_rejects_unknown_item_and_repeated_answer():
    with pytest.raises(BankError, match="unknown item q9"):
        score(ITEMS, [resp("a", "q9", "A")])
    with pytest.raises(BankError, match="more than once"):
        score(ITEMS, [resp("a", "q1", "A"), resp("a", "q1", "B")])


def test_point_biserial_hand_values():
    # M1 = 3.5, M0 = 1.5, population sd = sqrt(1.25), p = q = 0.5  ->  2 / sqrt(5)
    assert point_biserial([0, 0, 1, 1], [1, 2, 3, 4]) == pytest.approx(2 / math.sqrt(5))
    assert point_biserial([1, 1, 0, 0], [1, 2, 3, 4]) == pytest.approx(-2 / math.sqrt(5))
    # M1 = 4, M0 = 4/3, sd = sqrt(1.5), p = 0.25  ->  2 * sqrt(2) / 3
    assert point_biserial([1, 0, 0, 0], [4, 2, 1, 1]) == pytest.approx(2 * math.sqrt(2) / 3)


def test_point_biserial_is_undefined_without_variation():
    for correct, scores in [([1, 1, 1], [1, 2, 3]), ([0, 0, 0], [1, 2, 3]), ([1, 0, 1], [2, 2, 2]), ([], [])]:
        assert point_biserial(correct, scores) is None


def test_analyse_difficulty_counts_and_discrimination():
    stats = {s.id: s for s in analyse(ITEMS, RESPONSES)}
    assert stats["q1"].difficulty == pytest.approx(0.75)
    assert stats["q2"].difficulty == pytest.approx(0.5)
    assert stats["q3"].counts == {"A": 0, "B": 0, "C": 1, "D": 3}
    # q1 is correct for a, b, c. Rest scores a 2, b 1, c 0, d 0.
    # M1 = 1, M0 = 0, mean 0.75, sd = sqrt(0.6875), p = 0.75
    expected = 1 / math.sqrt(0.6875) * math.sqrt(0.75 * 0.25)
    assert stats["q1"].discrimination == pytest.approx(expected)


def test_analyse_flags_easy_hard_and_unchosen_distractors():
    items = [item(1, "A"), item(2, "A"), item(3, "A")]
    picks = {"a": "ABA", "b": "ABA", "c": "ABA", "d": "ABB", "e": "ABC", "f": "ABD"}
    responses = []
    for who, p in picks.items():
        responses += [resp(who, f"q{n}", c) for n, c in enumerate(p, start=1)]
    stats = {s.id: s for s in analyse(items, responses)}
    assert stats["q1"].flags == ["too easy", "unchosen distractor B, C, D"]
    assert stats["q2"].flags == ["too hard", "unchosen distractor C, D"]
    assert stats["q3"].flags == []


def test_analyse_negative_discrimination_and_ignore():
    items = [item(n, "A") for n in range(1, 5)]
    # q4 is answered correctly only by the two weakest respondents
    picks = {"a": "AAAB", "b": "AAAB", "c": "ABBA", "d": "BBBA"}
    responses = []
    for who, p in picks.items():
        responses += [resp(who, f"q{n}", c) for n, c in enumerate(p, start=1)]
    stats = {s.id: s for s in analyse(items, responses)}
    assert stats["q4"].discrimination < 0
    assert "negative discrimination" in stats["q4"].flags
    quiet = {s.id: s for s in analyse(items, responses, ignore=["discrimination", "distractors"])}
    assert quiet["q4"].flags == []


def test_unanswered_item_is_flagged():
    stats = analyse(ITEMS + [item(4, "D")], RESPONSES)
    assert stats[-1].n == 0 and stats[-1].flags == ["no responses"]
