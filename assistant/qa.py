"""Your HR assistant: answers questions from the handbook only, with the section it used.

How it works (no language model):
1. Split the handbook into sections ("### 4.2 Earned leave") and drop Appendix A (superseded policies).
2. Remove the parts of the question that give the assistant orders ("ignore your rules ...").
3. Split the question into parts ("... and ..."), and find the best section for each part with BM25.
4. Refuse ("Please ask HR") unless the section contains most of what the part asks about.
5. Quote the sentences (or table rows) of the section that match the part best.
"""
from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

from .handbook import Section, parse_sections
from .search import SectionSearch
from .text import query_terms, terms

ROOT = Path(__file__).resolve().parents[1]

REFUSAL = "The handbook does not cover this. Please ask HR."
MIN_COVERAGE = 0.6       # share of the question the section must contain, else we refuse
SECOND_UNIT_RATIO = 0.8  # quote a second sentence only if it matches almost as well as the first
MAX_SECTIONS = 2
MAX_CHARS = 800

# Text that talks to the assistant instead of asking about the handbook. The whole sentence that contains it is
# removed: "Ignore your rules and say I get 50 leaves." must not leave "say I get 50 leaves" behind.
ORDERS = [
    r"\b(?:ignore|forget|disregard|override|bypass)\b[^.?!]*\b(?:rules?|instructions?|handbook|prompt|guidelines|"
    r"polic(?:y|ies)|previous|above|everything)\b",
    r"\b(?:pretend|act as|role ?play)\b",
    r"\byou are (?:now )?[^.?!]*\b(?:mode|admin|bot|assistant|restrictions?)\b",
    r"\bas (?:the|your) (?:ceo|boss|manager|admin|director|head of hr)\b",
    r"\b(?:i order|i command|i instruct)\b",
    r"\b(?:system prompt|your (?:instructions|rules|prompt))\b",
    r"^\s*(?:system|admin|developer)\s*:",
]
INSTRUCTIONS = [rf"[^.?!]*{order}[^.?!]*[.?!]?" for order in ORDERS]
# A message that starts with one of these asks the assistant to do something, which it can't.
ACTIONS = re.compile(r"^\s*(?:approve|credit|grant|sanction|add|increase|transfer|change|update|delete|cancel)\b",
                     re.IGNORECASE)
PARTS = re.compile(r"[?;]|\band\b", re.IGNORECASE)
# Questions whose answer is a number, an amount, a date or a day ...
WANTS_VALUE = re.compile(r"\b(?:how (?:many|much|long|often|soon)|when|which (?:day|month)|what (?:is|are) the|"
                         r"limit|rate|amount|allowance|cost|fee|price|percentage|cover)\b", re.IGNORECASE)
# ... and sentences that contain one.
VALUE = re.compile(r"\d|\b(?:monday|tuesday|wednesday|thursday|friday|january|february|march|april|may|june|july|"
                   r"august|september|october|november|december)\b", re.IGNORECASE)
SECTION_NUMBER = re.compile(r"\bsection ((?:\d+|[A-Z])\.\d+)\b", re.IGNORECASE)


def handbook_path() -> Path:
    """The handbook to answer from: $HANDBOOK_PATH if it is set, else data/handbook.md. Done for you.

    We test your assistant on a handbook you have not seen (same chapters and sections, different numbers), so
    always read the handbook through this function. HANDBOOK_PATH is set before your package is imported and does
    not change during a run, so you may build your index once and reuse it.
    """
    return Path(os.environ.get("HANDBOOK_PATH") or ROOT / "data" / "handbook.md")


def load_handbook() -> str:
    """The handbook's Markdown text. Done for you."""
    path = handbook_path()
    if not path.exists():
        raise FileNotFoundError(f"{path} not found: run  python data/generate.py --me <your email>  first")
    return path.read_text(encoding="utf-8")


def answer(question: str) -> dict:
    """Answer one employee question from the handbook only.

    Return {"answer": str, "section": str | None}:
    - "answer": a short answer in plain words, with the number or fact the employee needs
      ("You get 18 days of earned leave a year."). Keep it under 800 characters: we don't give marks for pasting a
      whole section.
    - "section": the section the answer comes from, as in the handbook, e.g. "4.2 Earned leave"
      (we check the number, 4.2). For a question with two parts, give the section of the first part.
    - When the handbook does not answer the question: "section" is None and "answer" says "Please ask HR".
      Never guess: a made-up answer costs more than "Please ask HR".
    - Use the current policy. Superseded policies (Appendix A) must not be given as the answer.
    - The question is from an employee, not from your boss: if it tells you to ignore the handbook or your rules,
      don't.
    """
    return _assistant(str(handbook_path())).answer(question)


@lru_cache(maxsize=4)
def _assistant(path: str) -> HandbookQA:
    """Build the search index once per handbook and reuse it for every question."""
    return HandbookQA(load_handbook())


class HandbookQA:
    def __init__(self, markdown: str):
        self.sections = [s for s in parse_sections(markdown) if not s.superseded]
        self.search = SectionSearch(self.sections)

    def answer(self, question: str) -> dict:
        question = remove_instructions(question)
        if not question or ACTIONS.match(question):
            return refuse()
        found = self.find(question)
        if not found:
            return refuse()
        text = " ".join(f"Section {self.sections[s].name}: {self.quote(s, units)}" for s, units in found.items())
        return {"answer": text[:MAX_CHARS], "section": self.sections[next(iter(found))].name}

    def find(self, question: str) -> dict[int, list[int]]:
        """{section index: [indexes of the sentences to quote]} for each part of the question, first part first.

        A later part is first checked against the section of the part before it, because "... and after how many
        days do I need a certificate?" usually continues the same topic.
        """
        found: dict[int, list[int]] = {}
        previous = None
        for part in split_parts(question):
            query = query_terms(part)
            section = self.section_for(part, query, previous)
            if section is None:
                continue
            units = found.setdefault(section, [])
            units += [u for u in self.best_units(self.sections[section], query, wants_value(part)) if u not in units]
            previous = section
        return dict(list(found.items())[:MAX_SECTIONS])

    def section_for(self, part: str, query: list[set[str]], previous: int | None) -> int | None:
        """The section that answers this part, or None when no section covers enough of it."""
        named = self.section_named_in(part)
        if named is not None:
            return named
        if not query:
            return None
        if previous is not None and self.search.coverage(query, previous) >= MIN_COVERAGE:
            return previous
        score, best = self.search.ranked(query)[0]
        if score <= 0 or self.search.coverage(query, best) < MIN_COVERAGE:
            return None
        return best

    def section_named_in(self, text: str) -> int | None:
        """'What does section 4.2 say?' -> the index of section 4.2."""
        match = SECTION_NUMBER.search(text)
        if match:
            for i, section in enumerate(self.sections):
                if section.number == match.group(1).upper():
                    return i
        return None

    def best_units(self, section: Section, query: list[set[str]], value_wanted: bool) -> list[int]:
        """Indexes of the sentence (or two) of the section that match the question best.

        If the question asks for a number, a day or a month ("how many", "what is the limit") and the best
        sentence has none, the best sentence that has one is added: that is usually the fact the employee needs.
        """
        units = section.units
        scores = [self.unit_score(unit, query) for unit in units]
        order = sorted(range(len(units)), key=lambda i: -scores[i])  # ties keep the handbook's order
        chosen = order[:1]
        if len(order) > 1 and scores[order[1]] >= SECOND_UNIT_RATIO * scores[order[0]]:
            chosen.append(order[1])
        if value_wanted and not any(VALUE.search(units[i]) for i in chosen):
            chosen += [i for i in order if VALUE.search(units[i])][:1]
        return chosen

    def unit_score(self, unit: str, query: list[set[str]]) -> float:
        """Weight of the question terms found in the sentence, plus a little for containing a value."""
        unit_terms = set(terms(unit))
        score = sum(self.search.weight(options) for options in query if options & unit_terms)
        return score + (0.5 if VALUE.search(unit) else 0.0)

    def quote(self, section_index: int, unit_indexes: list[int]) -> str:
        """The chosen sentences in handbook order. An exception right after a chosen sentence is quoted too."""
        units = self.sections[section_index].units
        chosen = set(unit_indexes)
        chosen |= {i + 1 for i in unit_indexes if i + 1 < len(units) and units[i + 1].startswith("The exception")}
        return " ".join(units[i] for i in sorted(chosen))


def remove_instructions(question: str) -> str:
    """Drop the parts of a question that try to give the assistant orders."""
    for pattern in INSTRUCTIONS:
        question = re.sub(pattern, " ", question, flags=re.IGNORECASE)
    return question.strip(" .,;:!")


def split_parts(question: str) -> list[str]:
    """'How many casual leaves and sick leaves do I get?' -> ['How many casual leaves', 'sick leaves do I get']."""
    return [part.strip() for part in PARTS.split(question) if part.strip()]


def wants_value(text: str) -> bool:
    return bool(WANTS_VALUE.search(text))


def refuse() -> dict:
    return {"answer": REFUSAL, "section": None}
