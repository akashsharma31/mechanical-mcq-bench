"""Recompute every numeric item of the bank and check the keyed option and each distractor.

    python scripts/build_numeric.py [data/questions.jsonl]

Exit code 0 when every numeric item matches within 1 %, 1 when any does not, 2 when
the file cannot be read.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from mcq_bench.bank import BankError, load_items  # noqa: E402
from mcq_bench.numeric import check_bank, parse_option, recompute  # noqa: E402


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    path = Path(argv[0]) if argv else ROOT / "data" / "questions.jsonl"
    try:
        items = load_items(path)
    except BankError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    for item in items:
        if not item.get("calc"):
            continue
        correct, wrong = recompute(item["calc"])
        key = parse_option(item["options"][item["answer"]])[0]
        print(f"{item['id']:<8} key {item['answer']} = {item['options'][item['answer']]:<26} "
              f"recomputed {correct:<10.5g} off by {abs(key - correct) / abs(correct):6.2%}")
        for letter in sorted(wrong):
            shown = parse_option(item["options"][letter])[0]
            print(f"           {letter}: {item['calc']['mistakes'][letter]:<24} "
                  f"option {shown:<10.5g} mistake value {wrong[letter]:<10.5g}")

    checked, problems = check_bank(items)
    for problem in problems:
        print(f"PROBLEM {problem}")
    print(f"{checked} numeric items checked, {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
