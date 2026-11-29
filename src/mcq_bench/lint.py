"""Item-writing rules for multiple-choice questions."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

from .bank import LETTERS
from .numeric import parse_option

DIFFICULTIES = ("easy", "medium", "hard")
IMPERATIVES = {
    "calculate", "choose", "compute", "determine", "estimate", "find",
    "identify", "name", "select", "state",
}
MAX_LENGTH_RATIO = 2.0
MAX_KEY_SHARE = 0.40
MIN_ITEMS_FOR_BALANCE = 5

_NONE_OF_ABOVE = re.compile(r"\b(all|none)\s+of\s+(the\s+)?(above|these)\b", re.I)
_NEGATION = re.compile(r"\b(not|except)\b", re.I)


@dataclass(frozen=True)
class Issue:
    item_id: str
    severity: str  # "error" or "warning"
    rule: str
    message: str


def _norm(text: str) -> str:
    return " ".join(str(text).lower().split())


def lint_item(item: dict) -> List[Issue]:
    """Check one question. Returns errors and warnings, empty when clean."""
    ident = str(item.get("id") or "?")
    issues: List[Issue] = []

    def error(rule: str, message: str) -> None:
        issues.append(Issue(ident, "error", rule, message))

    def warn(rule: str, message: str) -> None:
        issues.append(Issue(ident, "warning", rule, message))

    for key in ("id", "topic", "stem", "answer"):
        if not isinstance(item.get(key), str) or not item[key].strip():
            error("missing-field", f"{key} is missing or empty")
    difficulty = item.get("difficulty")
    if difficulty not in DIFFICULTIES:
        error("bad-difficulty", f"difficulty must be one of {', '.join(DIFFICULTIES)}, got {difficulty!r}")

    stem = item.get("stem") if isinstance(item.get("stem"), str) else ""
    if stem.strip():
        _lint_stem(stem.strip(), error)

    options = item.get("options")
    options_ok = isinstance(options, dict) and sorted(options) == list(LETTERS) and all(
        isinstance(v, str) and v.strip() for v in options.values()
    )
    if not options_ok:
        found = len(options) if isinstance(options, dict) else 0
        error("option-count", f"expected exactly four non-empty options A, B, C and D, found {found}")
    answer = item.get("answer")
    if options_ok:
        if answer not in options:
            error("answer-not-option", f"answer {answer!r} is not one of A, B, C, D")
        _lint_options(options, error, warn)

    explanation = item.get("explanation")
    if not isinstance(explanation, str) or not explanation.strip():
        error("missing-explanation", "explanation (the worked solution) is missing or empty")

    rationale = item.get("distractor_rationale")
    if not isinstance(rationale, dict):
        rationale = {}
    if options_ok:
        for letter in LETTERS:
            if letter == answer:
                continue
            text = rationale.get(letter)
            if not isinstance(text, str) or not text.strip():
                error("missing-rationale", f"distractor {letter} has no rationale")
    for letter in rationale:
        if letter not in LETTERS:
            error("bad-rationale-key", f"rationale key {letter!r} is not one of A, B, C, D")
    return issues


def _lint_stem(stem: str, error) -> None:
    first = re.split(r"\W+", stem.lower(), maxsplit=1)[0]
    if not (stem.endswith("?") or (stem.endswith(".") and first in IMPERATIVES)):
        error(
            "stem-form",
            "stem must end with a question mark or be a complete instruction such as 'Calculate ...'",
        )
    for match in _NEGATION.finditer(stem):
        if match.group() != match.group().upper():
            error("negative-case", f"'{match.group()}' in the stem must be written in capitals")
            break


def _lint_options(options: Dict[str, str], error, warn) -> None:
    seen: Dict[Tuple, str] = {}
    for letter in LETTERS:
        text = options[letter]
        parsed = parse_option(text)
        key = ("num", parsed[0], _norm(parsed[1])) if parsed else ("txt", _norm(text))
        if key in seen:
            error("duplicate-options", f"options {seen[key]} and {letter} are the same")
        seen.setdefault(key, letter)
        if _NONE_OF_ABOVE.search(text):
            error("all-none-of-above", f"option {letter} is an all/none of the above option")

    parsed = {letter: parse_option(options[letter]) for letter in LETTERS}
    numeric = [letter for letter in LETTERS if parsed[letter] is not None]
    if numeric and len(numeric) != len(LETTERS):
        error("numeric-units", "some options are numbers and some are text")
    elif numeric:
        units = {_norm(parsed[letter][1]) for letter in LETTERS}
        if len(units) > 1:
            error("numeric-units", "numeric options do not share the same unit")
    else:
        lengths = {letter: len(options[letter].strip()) for letter in LETTERS}
        longest = max(lengths.values())
        shortest = min(lengths.values())
        if longest > MAX_LENGTH_RATIO * shortest:
            warn(
                "option-length",
                f"longest option is {longest / shortest:.1f}x the shortest (limit {MAX_LENGTH_RATIO:g}x)",
            )


def lint_bank(items: List[dict]) -> List[Issue]:
    """Check every question, then the rules that span the whole bank."""
    issues: List[Issue] = []
    for item in items:
        issues.extend(lint_item(item))
    ids = Counter(str(item.get("id")) for item in items)
    for ident, count in ids.items():
        if count > 1:
            issues.append(Issue(ident, "error", "duplicate-id", f"id appears {count} times"))
    keys = [item.get("answer") for item in items if item.get("answer") in LETTERS]
    if len(keys) >= MIN_ITEMS_FOR_BALANCE:
        counts = Counter(keys)
        for letter in LETTERS:
            share = counts[letter] / len(keys)
            if share > MAX_KEY_SHARE:
                issues.append(Issue(
                    "(bank)", "warning", "key-balance",
                    f"answer key is {letter} for {counts[letter]} of {len(keys)} items ({share:.0%}, limit {MAX_KEY_SHARE:.0%})",
                ))
    return issues


def key_distribution(items: List[dict]) -> Dict[str, int]:
    counts = Counter(item.get("answer") for item in items)
    return {letter: counts.get(letter, 0) for letter in LETTERS}
