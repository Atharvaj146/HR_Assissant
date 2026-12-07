"""The comparison behind RESEARCH.md: which chunking and which retrieval find the right section most often?

    pip install -r eval/requirements.txt      # sentence-transformers, only needed for this script
    python eval/compare_retrieval.py --me <your email>

For every covered question in eval/questions.json, on my handbook and 5 other generated ones, it checks whether
the top result comes from the expected section (hit@1). Chunking: whole sections vs fixed windows of words with
overlap (120/30 and 60/15). Retrieval: BM25 (my own, assistant/search.py), embeddings (all-MiniLM-L6-v2) and
hybrid (reciprocal rank fusion of both). It also counts how often Appendix A (superseded) would come first if it
were left in the index.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from assistant.handbook import Section, parse_sections  # noqa: E402
from assistant.search import SectionSearch  # noqa: E402
from assistant.text import query_terms  # noqa: E402
from evaluate import OTHER_EMAILS, load_generator  # noqa: E402

def fixed_chunks(sections: list[Section], window: int, overlap: int) -> list[Section]:
    """Windows of `window` words over the whole handbook, ignoring headings. Each window is labelled with the
    section most of its words come from (the fairest citation a fixed-size chunker can give)."""
    words = [(word, s) for s in sections for word in f"{s.title} {s.text}".split()]
    chunks = []
    for start in range(0, len(words), window - overlap):
        piece = words[start:start + window]
        label = Counter(s.number for _, s in piece).most_common(1)[0][0]
        title = next(s.title for _, s in piece if s.number == label)
        chunks.append(Section(label, title, " ".join(w for w, _ in piece), []))
    return chunks


def bm25_ranking(chunks: list[Section]):
    search = SectionSearch(chunks)
    return lambda question: [i for _, i in search.ranked(query_terms(question))]


def embedding_ranking(chunks: list[Section], model):
    vectors = model.encode([f"{c.title}. {c.text}" for c in chunks], normalize_embeddings=True)
    def rank(question: str) -> list[int]:
        scores = vectors @ model.encode([question], normalize_embeddings=True)[0]
        return sorted(range(len(chunks)), key=lambda i: -scores[i])
    return rank


def hybrid_ranking(first, second, k: int = 60):
    """Reciprocal rank fusion: a chunk's score is the sum of 1 / (k + its rank) in each list."""
    def rank(question: str) -> list[int]:
        scores = {}
        for ranking in (first(question), second(question)):
            for position, i in enumerate(ranking):
                scores[i] = scores.get(i, 0) + 1 / (k + position)
        return sorted(scores, key=lambda i: -scores[i])
    return rank


def best_threshold(covered: list[float], uncovered: list[float]) -> tuple[float, int]:
    """The cut-off that sorts the most questions right (covered above it, uncovered below), and how many."""
    cuts = sorted(set(covered + uncovered))
    return max(((cut, sum(c >= cut for c in covered) + sum(u < cut for u in uncovered)) for cut in cuts),
               key=lambda pair: pair[1])


def refusal_signals(sections: list[Section], questions: list[dict], model) -> None:
    """Can one number tell covered from uncovered questions? My coverage measure vs embedding similarity."""
    search = SectionSearch(sections)
    vectors = model.encode([f"{s.title}. {s.text}" for s in sections], normalize_embeddings=True)
    signals = {"coverage of top BM25 section": ([], []), "cosine of top embedding match": ([], [])}
    for q in questions:
        query = query_terms(q["question"])
        top = search.ranked(query)[0][1] if query else 0
        coverage = search.coverage(query, top) if query else 0.0
        cosine = float(max(vectors @ model.encode([q["question"]], normalize_embeddings=True)[0]))
        side = 1 if q["section"] is None else 0
        signals["coverage of top BM25 section"][side].append(coverage)
        signals["cosine of top embedding match"][side].append(cosine)
    print(f"\nRefusal: one threshold to separate {len(questions)} questions on my handbook")
    for name, (covered, uncovered) in signals.items():
        cut, right = best_threshold(covered, uncovered)
        print(f"  {name:30} covered min {min(covered):.2f}, uncovered max {max(uncovered):.2f}, "
              f"best cut {cut:.2f} sorts {right} / {len(questions)}")


def main() -> None:
    from sentence_transformers import SentenceTransformer

    parser = argparse.ArgumentParser()
    parser.add_argument("--me", required=True, help="the email you gave data/generate.py")
    my_email = parser.parse_args().me

    model = SentenceTransformer("all-MiniLM-L6-v2")
    generate = load_generator()
    all_questions = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    questions = [q for q in all_questions if q["section"] is not None]
    hits, times = {}, {}
    superseded_first = total = 0
    for email in [my_email] + OTHER_EMAILS:
        all_sections = parse_sections(generate.handbook(generate.values(email)))
        current = [s for s in all_sections if not s.superseded]
        chunkings = (("sections", current), ("fixed 120 words", fixed_chunks(current, 120, 30)),
                     ("fixed 60 words", fixed_chunks(current, 60, 15)))
        for chunking, chunks in chunkings:
            bm25, embed = bm25_ranking(chunks), embedding_ranking(chunks, model)
            for name, rank in (("BM25", bm25), ("embeddings", embed), ("hybrid", hybrid_ranking(bm25, embed))):
                key = f"{chunking:16} {name}"
                start = time.perf_counter()
                hits[key] = hits.get(key, 0) + sum(chunks[rank(q["question"])[0]].number == q["section"]
                                                   for q in questions)
                times[key] = times.get(key, 0) + time.perf_counter() - start
        kept = bm25_ranking(all_sections)
        superseded_first += sum(all_sections[kept(q["question"])[0]].superseded for q in questions)
        total += len(questions)

    print(f"hit@1 on {total} covered questions ({len(questions)} questions x 6 handbooks)\n")
    for key, hit in hits.items():
        print(f"  {key:30} {hit:4} / {total}  ({hit / total:.0%})   {1000 * times[key] / total:.1f} ms per question")
    print(f"\nBM25 by section with Appendix A left in: a superseded section comes first {superseded_first} times")
    mine = [s for s in parse_sections(generate.handbook(generate.values(my_email))) if not s.superseded]
    refusal_signals(mine, all_questions, model)


if __name__ == "__main__":
    main()
