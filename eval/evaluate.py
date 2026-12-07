"""Scores the assistant on my own test set (eval/questions.json).

    python eval/evaluate.py --me <your email>                # your handbook + 5 other generated handbooks
    python eval/evaluate.py --me <your email> --show-wrong   # also print every wrong answer on your handbook

The hidden tests use a handbook with the same sections but different numbers, so besides my own handbook this
script builds a few more with data/generate.py (other emails) and checks the same questions on each. The expected
facts in questions.json are names of values in generate.py ("{earned}"), filled in for each handbook.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assistant.qa import HandbookQA  # noqa: E402

OTHER_EMAILS = ["test.one@example.com", "test.two@example.com", "riya.k@example.com", "a.b@example.org",
                "someone@college.edu"]


def load_generator():
    spec = importlib.util.spec_from_file_location("generate", ROOT / "data" / "generate.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def simple(text: str) -> str:
    """Same normalising as tests/test_sample.py: '₹1,500' -> '1500', lower case."""
    return " ".join(re.sub(r"(?<=\d),(?=\d)", "", str(text).lower().replace("₹", " ")).split())


def check(item: dict, got: dict, values: dict) -> dict:
    """Which of the measures in RESEARCH.md this answer passes."""
    refused = got["section"] is None and "ask hr" in simple(got["answer"])
    if item["section"] is None:
        return {"refused_ok": refused}
    number = re.search(r"\b([A-Z]\.\d+|\d+\.\d+)\b", str(got["section"] or ""))
    facts = [simple(f.format(**values)) for f in item["facts"]]
    return {"section_ok": bool(number) and number.group(1) == item["section"],
            "fact_ok": all(re.search(rf"\b{re.escape(f)}\b", simple(got["answer"])) for f in facts),
            "wrong_refusal": refused}


def run(qa: HandbookQA, questions: list[dict], values: dict) -> list[dict]:
    results = []
    for item in questions:
        got = qa.answer(item["question"].format(**values))  # a question may name an old value: {old_carry}
        results.append({**item, "got": got, **check(item, got, values)})
    return results


def summary(results: list[dict]) -> dict:
    covered = [r for r in results if r["section"] is not None]
    uncovered = [r for r in results if r["section"] is None]
    return {"questions": len(results),
            "right fact": (sum(r["fact_ok"] for r in covered), len(covered)),
            "right section": (sum(r["section_ok"] for r in covered), len(covered)),
            "not covered -> ask HR": (sum(r["refused_ok"] for r in uncovered), len(uncovered)),
            "covered but said ask HR": (sum(r["wrong_refusal"] for r in covered), len(covered))}


def print_summary(title: str, results: list[dict]) -> None:
    print(f"\n{title}")
    for name, value in summary(results).items():
        print(f"  {name:26} {value if isinstance(value, int) else f'{value[0]} / {value[1]}'}")


def print_wrong(results: list[dict]) -> None:
    for r in results:
        if not (r.get("fact_ok", True) and r.get("section_ok", True) and r.get("refused_ok", True)):
            print(f"\n  [{r['type']}] {r['question']}\n    want {r['section']} {r['facts']}\n    got  {r['got']}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # the Windows console can't print ₹ otherwise
    parser = argparse.ArgumentParser()
    parser.add_argument("--me", required=True, help="the email you gave data/generate.py")
    parser.add_argument("--show-wrong", action="store_true")
    parser.add_argument("--set", choices=["dev", "test", "extra", "final"], help="only one part of the test set")
    args = parser.parse_args()

    generate = load_generator()
    questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    if args.set:
        questions = [q for q in questions if q["set"] == args.set]

    my_values = generate.values(args.me)
    mine = run(HandbookQA(generate.handbook(my_values)), questions, my_values)
    print_summary("My handbook", mine)
    if args.show_wrong:
        print_wrong(mine)

    by_type = defaultdict(list)
    others = []
    for email in OTHER_EMAILS:
        values = generate.values(email)
        others += run(HandbookQA(generate.handbook(values)), questions, values)
    print_summary(f"{len(OTHER_EMAILS)} other handbooks together", others)
    for r in mine + others:
        by_type[r["type"]].append(r.get("fact_ok", r.get("refused_ok")) and r.get("section_ok", True))
    print("\nCorrect by question type (all handbooks)")
    for kind, oks in sorted(by_type.items()):
        print(f"  {kind:12} {sum(oks)} / {len(oks)}")


if __name__ == "__main__":
    main()
