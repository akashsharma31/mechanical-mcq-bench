from mcq_bench.lint import lint_bank, lint_item


def rules(item, severity=None):
    return sorted(i.rule for i in lint_item(item) if severity in (None, i.severity))


NUMERIC = {
    "id": "N-1", "topic": "t", "difficulty": "easy", "stem": "What is the power?",
    "options": {"A": "5 kW", "B": "7 kW", "C": "9 kW", "D": "11 kW"},
    "answer": "A", "explanation": "x",
    "distractor_rationale": {"B": "a", "C": "b", "D": "c"},
}


def test_good_item_is_clean(good):
    assert lint_item(good) == []


def test_exactly_four_options(good):
    del good["options"]["D"]
    assert "option-count" in rules(good, "error")
    good["options"].update(D="Specific volume", E="Internal energy")
    assert "option-count" in rules(good, "error")


def test_answer_must_be_an_option(good):
    good["answer"] = "E"
    assert "answer-not-option" in rules(good, "error")


def test_duplicate_options_text_and_numeric(good):
    good["options"]["B"] = "  specific   ENTHALPY "
    assert "duplicate-options" in rules(good, "error")
    item = dict(NUMERIC, options={"A": "2.5 kg", "B": "2.50 kg", "C": "3 kg", "D": "4 kg"})
    assert "duplicate-options" in rules(item, "error")


def test_all_or_none_of_the_above(good):
    for text in ("All of the above", "None of these", "none of the above"):
        good["options"]["D"] = text
        assert "all-none-of-above" in rules(good, "error"), text


def test_stem_must_be_a_question_or_an_instruction(good):
    good["stem"] = "The property that stays the same across the valve"
    assert "stem-form" in rules(good, "error")
    good["stem"] = "Enthalpy stays the same across a valve."
    assert "stem-form" in rules(good, "error")
    good["stem"] = "Select the property that stays the same across the valve."
    assert lint_item(good) == []


def test_negative_stem_must_use_capitals(good):
    for word in ("not", "Not", "except"):
        good["stem"] = f"Which of these is {word} a property of the fluid?"
        assert "negative-case" in rules(good, "error"), word
    for word in ("NOT", "EXCEPT"):
        good["stem"] = f"Which of these is {word} a property of the fluid?"
        assert lint_item(good) == [], word


def test_option_length_ratio_is_only_a_warning(good):
    good["options"]["C"] = "Static pressure measured at the inlet flange of the valve body"
    assert rules(good) == ["option-length"]
    assert rules(good, "error") == []


def test_numeric_options_must_share_units_and_not_mix_with_text(good):
    item = dict(NUMERIC, options={"A": "5 kW", "B": "7 kW", "C": "9 W", "D": "11 kW"})
    assert "numeric-units" in rules(item, "error")
    assert lint_item(NUMERIC) == []
    good["options"]["D"] = "5 kPa"
    assert "numeric-units" in rules(good, "error")


def test_explanation_and_rationales_are_required(good):
    good["explanation"] = "  "
    del good["distractor_rationale"]["C"]
    good["distractor_rationale"]["E"] = "extra"
    assert rules(good, "error") == ["bad-rationale-key", "missing-explanation", "missing-rationale"]


def test_missing_field_and_bad_difficulty(good):
    del good["topic"]
    good["difficulty"] = "impossible"
    assert rules(good, "error") == ["bad-difficulty", "missing-field"]


def test_duplicate_ids(good):
    issues = lint_bank([good, dict(good)])
    assert [i.rule for i in issues if i.severity == "error"] == ["duplicate-id"]


def test_unbalanced_key_warns_and_balanced_does_not(good):
    bank = [dict(good, id=f"T-{n}") for n in range(10)]
    warned = [i for i in lint_bank(bank) if i.rule == "key-balance"]
    assert len(warned) == 1 and "A for 10 of 10" in warned[0].message
    for n, letter in enumerate("ABCDABCDAB"):
        bank[n] = dict(good, id=f"T-{n}", answer=letter,
                       distractor_rationale={l: "wrong" for l in "ABCD" if l != letter})
    assert [i for i in lint_bank(bank) if i.rule == "key-balance"] == []
