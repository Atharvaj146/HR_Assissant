"""BM25 keyword search over the handbook sections.

BM25 gives a section points for each question term it contains. Rare terms ("paternity") are worth more than
common ones ("leave"), and a term repeated many times does not keep adding points.
"""
from __future__ import annotations

import math
from collections import Counter

from .handbook import Section
from .text import terms

TITLE_WEIGHT = 4  # a word in the section title counts as much as 4 words in the body


class SectionSearch:
    def __init__(self, sections: list[Section], k1: float = 1.2, b: float = 0.75):
        self.sections = sections
        self.k1, self.b = k1, b
        self.docs = [Counter(terms(s.title) * TITLE_WEIGHT + terms(s.text)) for s in sections]
        self.avg_length = sum(sum(d.values()) for d in self.docs) / len(self.docs)
        doc_freq = Counter(term for doc in self.docs for term in doc)
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - df + 0.5) / (df + 0.5)) for t, df in doc_freq.items()}
        self.unknown_idf = math.log(1 + (n + 0.5) / 0.5)  # a word that is nowhere in the handbook

    def weight(self, options: set[str]) -> float:
        """How much a question term matters: the idf of its most common known form, or the most if it is unknown.

        An unknown word is usually a topic the handbook doesn't cover ("gym"), so it weighs a lot. The exception is
        an adverb like "quickly" or "seriously": it doesn't change what the question is about, so it weighs nothing.
        Numbers weigh nothing too: employees often quote an old or wrong number ("I read it is 45 days"), and the
        numbers change from handbook to handbook anyway.
        """
        if all(t.isdigit() for t in options):
            return 0.0
        known = [self.idf[t] for t in options if t in self.idf]
        if known:
            return min(known)  # a rare synonym ("hybrid" for "home") helps a word match, not weigh more
        return 0.0 if any(t.endswith("ly") for t in options) else self.unknown_idf

    def term_score(self, term: str, doc: Counter) -> float:
        tf = doc.get(term, 0)
        if not tf:
            return 0.0
        length = sum(doc.values())
        return self.idf[term] * tf * (self.k1 + 1) / (tf + self.k1 * (1 - self.b + self.b * length / self.avg_length))

    def score(self, query: list[set[str]], index: int) -> float:
        doc = self.docs[index]
        return sum(max(self.term_score(t, doc) for t in options) for options in query)

    def coverage(self, query: list[set[str]], index: int) -> float:
        """Share of the question's meaning (weighted by rarity) that the section contains, from 0 to 1."""
        doc = self.docs[index]
        total = sum(self.weight(options) for options in query)
        found = sum(self.weight(options) for options in query if options & doc.keys())
        return found / total if total else 0.0

    def ranked(self, query: list[set[str]]) -> list[tuple[float, int]]:
        """(score, section index) for every section, best first."""
        return sorted(((self.score(query, i), i) for i in range(len(self.sections))), reverse=True)
