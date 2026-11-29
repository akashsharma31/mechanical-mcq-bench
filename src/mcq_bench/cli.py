"""mcq-bench: lint a question bank, score responses and run item analysis."""

from __future__ import annotations

import argparse
import json
import sys
from typing import List, Optional

from .analyse import FLAG_KINDS, analyse
from .bank import LETTERS, BankError, load_items, load_responses
from .lint import key_distribution, lint_bank
from .score import score


def _fmt(value: Optional[float], width: int = 0) -> str:
    text = "n/a" if value is None else f"{value:.2f}"
    return text.ljust(width)


def _cmd_lint(args) -> int:
    items = load_items(args.bank)
    issues = lint_bank(items)
    errors = [i for i in issues if i.severity == "error"]
    warnings = [i for i in issues if i.severity == "warning"]
    if args.json:
        print(json.dumps({
            "items": len(items),
            "errors": len(errors),
            "warnings": len(warnings),
            "answer_key": key_distribution(items),
            "issues": [i.__dict__ for i in issues],
        }, indent=2))
    else:
        for i in issues:
            print(f"{i.item_id:<10} {i.severity.upper():<8} {i.rule:<18} {i.message}")
        print(f"{len(items)} items checked, {len(errors)} errors, {len(warnings)} warnings")
    failed = errors or (args.strict and warnings)
    return 1 if failed else 0


def _cmd_score(args) -> int:
    items = load_items(args.bank)
    results = score(items, load_responses(args.responses))
    if args.json:
        def tally(t):
            return {"correct": t.correct, "answered": t.answered, "accuracy": round(t.accuracy, 4)}
        print(json.dumps([{
            "respondent": r.respondent,
            **tally(r.overall),
            "by_topic": {k: tally(v) for k, v in r.by_topic.items()},
            "by_difficulty": {k: tally(v) for k, v in r.by_difficulty.items()},
        } for r in results], indent=2))
        return 0

    width = max([len(r.respondent) for r in results] + [10])
    print("Overall")
    for r in results:
        o = r.overall
        print(f"{r.respondent:<{width}}  {o.correct:>3}/{o.answered:<3}  {o.accuracy:6.1%}")
    topics = sorted({t for r in results for t in r.by_topic})
    difficulties = [d for d in ("easy", "medium", "hard") if any(d in r.by_difficulty for r in results)]
    for title, columns, getter in (
        ("By topic", topics, lambda r: r.by_topic),
        ("By difficulty", difficulties, lambda r: r.by_difficulty),
    ):
        print()
        print(title)
        labels = [c.split()[0] if title == "By topic" else c for c in columns]
        print(f"{'':<{width}}  " + "  ".join(f"{l:>14}" for l in labels))
        for r in results:
            cells = []
            for c in columns:
                t = getter(r).get(c)
                cells.append(f"{t.correct}/{t.answered} {t.accuracy:5.0%}".rjust(14) if t else "-".rjust(14))
            print(f"{r.respondent:<{width}}  " + "  ".join(cells))
    return 0


def _cmd_analyse(args) -> int:
    items = load_items(args.bank)
    responses = load_responses(args.responses)
    stats = analyse(items, responses, ignore=args.ignore)
    flagged = [s for s in stats if s.flags]
    respondents = len({r["respondent"] for r in responses})
    shown = flagged if args.flagged else stats
    if args.json:
        print(json.dumps({
            "respondents": respondents,
            "items": [{
                "id": s.id, "topic": s.topic, "answer": s.answer, "n": s.n,
                "difficulty": None if s.difficulty is None else round(s.difficulty, 4),
                "discrimination": None if s.discrimination is None else round(s.discrimination, 4),
                "counts": s.counts, "flags": s.flags,
            } for s in shown],
            "flagged": len(flagged),
        }, indent=2))
    else:
        print(f"{'id':<10} {'n':>2}  {'diff':<5} {'disc':<5} " + " ".join(f"{l:>3}" for l in LETTERS) + "  flags")
        for s in shown:
            cells = " ".join((f"{s.counts[l]}*" if l == s.answer else f"{s.counts[l]}").rjust(3) for l in LETTERS)
            print(f"{s.id:<10} {s.n:>2}  {_fmt(s.difficulty, 5)} {_fmt(s.discrimination, 5)} {cells}  {'; '.join(s.flags)}")
        print(f"{len(stats)} items, {respondents} respondents, {len(flagged)} flagged (* marks the key)")
    return 1 if flagged else 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(prog="mcq-bench", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("lint", help="check item-writing rules")
    p.add_argument("bank", help="questions file (JSON Lines)")
    p.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_lint)

    p = sub.add_parser("score", help="accuracy per respondent, topic and difficulty")
    p.add_argument("bank")
    p.add_argument("responses", help="responses file (JSON Lines: respondent or model, id, choice)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_score)

    p = sub.add_parser("analyse", help="difficulty, discrimination and distractor counts")
    p.add_argument("bank")
    p.add_argument("responses")
    p.add_argument("--flagged", action="store_true", help="show only flagged items")
    p.add_argument("--ignore", action="append", default=[], choices=FLAG_KINDS, metavar="KIND",
                   help="do not flag this kind: " + ", ".join(FLAG_KINDS) + " (repeatable)")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=_cmd_analyse)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except BankError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
