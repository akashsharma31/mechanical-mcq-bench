import json
from collections import Counter

import pytest

from mcq_bench.bank import BankError, load_items, load_responses
from mcq_bench.cli import main
from mcq_bench.lint import lint_bank

from conftest import BANK, RESPONSES, write_jsonl


@pytest.fixture(scope="module")
def bank():
    return load_items(BANK)


def test_bank_shape(bank):
    counts = Counter(i["topic"] for i in bank)
    assert counts == {
        "thermodynamics": 8, "fluid mechanics": 8, "strength of materials": 8,
        "machine design": 8, "manufacturing processes": 8,
    }
    assert len({i["id"] for i in bank}) == 40
    assert {i["difficulty"] for i in bank} == {"easy", "medium", "hard"}
    numeric = sum(1 for i in bank if i.get("calc"))
    assert 20 <= numeric <= 30 and 40 - numeric >= 10


def test_bank_passes_its_own_lint_and_key_is_balanced(bank):
    assert lint_bank(bank) == []
    counts = Counter(i["answer"] for i in bank)
    assert max(counts.values()) <= 16 and min(counts.values()) >= 4


def test_every_distractor_has_a_real_rationale(bank):
    for item in bank:
        wrong = {l for l in "ABCD" if l != item["answer"]}
        assert set(item["distractor_rationale"]) == wrong
        assert all(len(t) > 20 for t in item["distractor_rationale"].values())


def test_example_responses_cover_the_bank_and_leave_a_distractor_unchosen(bank):
    responses = load_responses(RESPONSES)
    assert {r["respondent"] for r in responses} == {f"model-{c}" for c in "abcdef"}
    assert len(responses) == 240
    chosen = {(r["id"], r["choice"]) for r in responses}
    never = [(i["id"], l) for i in bank for l in "ABCD" if l != i["answer"] and (i["id"], l) not in chosen]
    assert never


def test_loaders_report_bad_input_and_accept_both_respondent_keys(tmp_path):
    bad = tmp_path / "bad.jsonl"
    bad.write_text('{"id": "a"}\n{not json}\n', encoding="utf-8")
    with pytest.raises(BankError, match="bad.jsonl:2"):
        load_items(bad)
    wrong = write_jsonl(tmp_path / "w.jsonl", [{"model": "m", "id": "q1", "choice": "E"}])
    with pytest.raises(BankError, match="choice"):
        load_responses(wrong)
    ok = write_jsonl(tmp_path / "r.jsonl", [
        {"model": "m1", "id": "q1", "choice": "a"},
        {"respondent": "p2", "id": "q1", "choice": "B"},
        {"respondent": "p3", "id": "q1", "choice": None},
    ])
    assert load_responses(ok) == [
        {"respondent": "m1", "id": "q1", "choice": "A"},
        {"respondent": "p2", "id": "q1", "choice": "B"},
    ]


def test_cli_lint_real_bank(capsys):
    assert main(["lint", str(BANK)]) == 0
    assert "40 items checked, 0 errors, 0 warnings" in capsys.readouterr().out


def test_cli_lint_error_strict_and_json(tmp_path, capsys, good):
    broken = write_jsonl(tmp_path / "q.jsonl", [dict(good, answer="Z")])
    assert main(["lint", str(broken)]) == 1
    assert "answer-not-option" in capsys.readouterr().out

    warned = dict(good)
    warned["options"] = dict(good["options"], C="Static pressure measured at the inlet flange of the valve body")
    bank = write_jsonl(tmp_path / "w.jsonl", [warned])
    assert main(["lint", str(bank)]) == 0
    assert main(["lint", str(bank), "--strict"]) == 1
    capsys.readouterr()

    no_explanation = {k: v for k, v in good.items() if k != "explanation"}
    bank = write_jsonl(tmp_path / "e.jsonl", [no_explanation])
    assert main(["lint", str(bank), "--json"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["errors"] == 1 and data["issues"][0]["rule"] == "missing-explanation"


def test_cli_bad_input_is_exit_two(tmp_path, capsys):
    assert main(["lint", "nope.jsonl"]) == 2
    assert "error:" in capsys.readouterr().err
    broken = tmp_path / "q.jsonl"
    broken.write_text("{oops\n", encoding="utf-8")
    assert main(["lint", str(broken)]) == 2
    responses = write_jsonl(tmp_path / "r.jsonl", [{"model": "m", "id": "ZZ-9", "choice": "A"}])
    assert main(["score", str(BANK), str(responses)]) == 2
    assert "unknown item ZZ-9" in capsys.readouterr().err


def test_cli_score_text_and_json(capsys):
    assert main(["score", str(BANK), str(RESPONSES)]) == 0
    out = capsys.readouterr().out
    assert "model-a" in out and "By topic" in out and "By difficulty" in out
    assert main(["score", str(BANK), str(RESPONSES), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert [d["respondent"] for d in data] == [f"model-{c}" for c in "abcdef"]
    assert all(d["answered"] == 40 for d in data)
    assert data[0]["accuracy"] > data[-1]["accuracy"]


def test_cli_analyse_flags_and_exit_code(capsys):
    assert main(["analyse", str(BANK), str(RESPONSES)]) == 1
    out = capsys.readouterr().out
    assert "unchosen distractor" in out and "40 items, 6 respondents" in out


def test_cli_analyse_flagged_only_json(capsys):
    assert main(["analyse", str(BANK), str(RESPONSES), "--json", "--flagged", "--ignore", "distractors"]) == 1
    data = json.loads(capsys.readouterr().out)
    assert data["respondents"] == 6 and 0 < data["flagged"] < 40
    assert all(item["flags"] for item in data["items"])
    assert any("negative discrimination" in item["flags"] for item in data["items"])


def test_cli_analyse_clean_run_exits_zero(tmp_path, capsys):
    items = [
        {"id": f"q{n}", "topic": "t", "difficulty": "easy", "answer": "A", "options": {}}
        for n in range(1, 4)
    ]
    bank = write_jsonl(tmp_path / "q.jsonl", items)
    rows = []
    for who, picks in {"a": "AAA", "b": "ABC", "c": "BCD", "d": "CDB", "e": "DBA"}.items():
        rows += [{"model": who, "id": f"q{n}", "choice": c} for n, c in enumerate(picks, start=1)]
    responses = write_jsonl(tmp_path / "r.jsonl", rows)
    code = main(["analyse", str(bank), str(responses), "--ignore", "discrimination"])
    assert code == 0, capsys.readouterr().out
