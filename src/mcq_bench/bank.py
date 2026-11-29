"""Reading the question bank and response files (JSON Lines)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Tuple

LETTERS = ("A", "B", "C", "D")


class BankError(Exception):
    """A file could not be read or does not have the expected shape."""


def _read_jsonl(path) -> List[Tuple[int, dict]]:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise BankError(str(exc)) from exc
    records = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise BankError(f"{path}:{number}: invalid JSON ({exc.msg})") from exc
        if not isinstance(record, dict):
            raise BankError(f"{path}:{number}: expected a JSON object")
        records.append((number, record))
    return records


def load_items(path) -> List[dict]:
    """Return the question records of a bank file."""
    return [record for _, record in _read_jsonl(path)]


def load_responses(path) -> List[dict]:
    """Return responses as dicts with keys respondent, id, choice.

    The respondent is read from "respondent" or, failing that, "model". A
    missing or empty choice means the item was skipped and is left out.
    """
    out = []
    for number, record in _read_jsonl(path):
        respondent = record.get("respondent") or record.get("model")
        if not isinstance(respondent, str) or not respondent:
            raise BankError(f"{path}:{number}: missing respondent (or model)")
        item_id = record.get("id")
        if not isinstance(item_id, str) or not item_id:
            raise BankError(f"{path}:{number}: missing id")
        choice = record.get("choice")
        if choice is None or choice == "":
            continue
        if not isinstance(choice, str) or choice.strip().upper() not in LETTERS:
            raise BankError(f"{path}:{number}: choice must be one of A, B, C, D")
        out.append({"respondent": respondent, "id": item_id, "choice": choice.strip().upper()})
    return out


def require_scorable(items: List[dict]) -> Dict[str, dict]:
    """Check that items carry what scoring needs and return them by id."""
    by_id: Dict[str, dict] = {}
    for item in items:
        for key in ("id", "topic", "difficulty", "answer"):
            if not isinstance(item.get(key), str) or not item.get(key):
                raise BankError(f"item {item.get('id', '?')}: missing {key}; run 'mcq-bench lint' first")
        if item["id"] in by_id:
            raise BankError(f"duplicate item id {item['id']}; run 'mcq-bench lint' first")
        by_id[item["id"]] = item
    return by_id


def check_responses(items_by_id: Dict[str, dict], responses: List[dict]) -> None:
    """Reject responses to unknown items and repeated answers."""
    seen = set()
    for r in responses:
        if r["id"] not in items_by_id:
            raise BankError(f"response from {r['respondent']} names unknown item {r['id']}")
        key = (r["respondent"], r["id"])
        if key in seen:
            raise BankError(f"{r['respondent']} answered {r['id']} more than once")
        seen.add(key)
