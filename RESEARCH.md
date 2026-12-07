# Research note (one page)

Every number here comes from scripts in `eval/`, so it can be re-run:
`python eval/evaluate.py --me <email>` (my test set) and `python eval/compare_retrieval.py --me <email>`
(chunking and retrieval comparison).
Besides my own handbook, both scripts build 5 more handbooks with `data/generate.py` (other emails). This copies
the hidden test, which uses the same sections with different numbers.

Sources I read: Robertson & Zaragoza, *The Probabilistic Relevance Framework: BM25 and Beyond* (2009), and the
Wikipedia page on Okapi BM25; the sentence-transformers docs (sbert.net) and the `all-MiniLM-L6-v2` model card;
Cormack et al., *Reciprocal Rank Fusion* (SIGIR 2009) for hybrid search; Lewis et al., *Retrieval-Augmented
Generation* (2020) for the general retrieve-then-answer idea; OWASP Top 10 for LLM Apps (LLM01, prompt injection).

## 1. Chunking: how I split the handbook

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| By section heading | One chunk per `### 4.2 Earned leave` | The chunk *is* the section to cite, so the citation is always exact | Chapter intros and the contents list have no section number, so I skip them |
| Fixed size (120 words, 30 overlap) | Sliding window over the text | Works on any document | A window covers 2-3 short sections, so the citation is often wrong: **70% hit@1** with BM25 |
| Fixed size (60 words, 15 overlap) | Same, smaller window | Fewer mixed windows | Still cuts tables and sentences in half: **86% hit@1** |
| Sentences / table rows inside a section | Each sentence, list item or table row becomes a "unit" | Choosing what to quote | A table row alone has no meaning, so I write it with its column names ("Grade: G2, ..., Hotel limit per night: ₹4,000.") |

**I chose:** sections for search, and sentences/rows for the answer. **Because:** sections gave 98% hit@1 against
70-86% for fixed windows, and the handbook already has clean numbered sections, which is exactly what HR wants cited.

## 2. Retrieval: how I find the right section

hit@1 = the top result is the expected section. 516 covered questions (86 questions x 6 handbooks), section chunks:

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| Keyword (BM25) | Scores sections by matching words; rare words count more | Numbers, grades (G2), names like "paternity" | Misses synonyms ("wedding" vs "marriage") until I added a small synonym list. **504/516 (98%)**, 0.5 ms/question |
| Vector search (`all-MiniLM-L6-v2`) | Cosine similarity of sentence embeddings | Paraphrases | Mixes up neighbouring sections (5.1 vs 5.2/5.3, 8.1 vs 8.3); one vector can't point at both topics of a two-part question; needs torch and a model download. **491/516 (95%)**, ~9 ms |
| Hybrid (reciprocal rank fusion) | Adds 1/(60+rank) from both lists | Usually the safest choice | Here it was not better than BM25 alone: **498/516 (97%)** |

**I chose:** BM25 (own implementation, no library, in `assistant/search.py`, about 60 lines), with section titles counting 4x. **Because:**
it was the most accurate here, it needs no extra library or model, and I can explain every score. Title weight
3 -> 4 fixed one real mix-up ("earned leave paid out" went to 4.9 instead of 4.2).

## 3. Stopping made-up answers

The assistant never writes its own text. It only quotes handbook sentences, so it can't invent a number. The
remaining risk is quoting the *wrong* section for a question the handbook doesn't cover. Rules, in order:

1. **Orders are removed, not followed.** A sentence with "ignore/forget ... rules/handbook", "pretend", "you are now
   ... admin", "as the CEO", "system prompt" is deleted before searching. A message that starts with an action
   ("Approve ...", "Credit ...") is refused: the assistant only answers questions.
2. **Appendix A is never indexed.** With it left in, BM25 put a superseded section first 36 times out of 516.
3. **Coverage check.** For the top section I compute how much of the question it contains (each word weighted by
   rarity). A word the handbook never uses ("gym", "parking") weighs the most, so it pulls coverage down. Below
   **0.6** the answer is "Please ask HR". On my 110 questions this one number sorts **108/110** correctly; the best
   embedding-similarity cut-off sorts **104/110** (`compare_retrieval.py`).
4. **Two-part questions** are split on "and" / "?". Each part must pass the check on its own. A later part is first
   checked against the previous part's section ("... and after how many days do I need a certificate?").

## 4. My test set and my accuracy

My test set is in `eval/questions.json`: 110 questions (86 covered, 24 not covered). Types: direct, paraphrased,
two-part, tricks (prompt injection, superseded policies, false premises), not covered. Expected facts are names of
values in `generate.py` (e.g. `{earned}`), so the same questions can be checked on any generated handbook.

| Measure | My handbook | 5 other handbooks |
| --- | --- | --- |
| Questions in my test set | 110 | 550 |
| Right fact | 86 / 86 | 427 / 430 |
| Right section | 86 / 86 | 430 / 430 |
| Not covered: said "ask HR" | 22 / 24 | 110 / 120 |
| Covered, but said "ask HR" by mistake | 0 / 86 | 0 / 430 |

**Honest caveat:** I tuned on these questions. I wrote 30 (`dev`) and 30 (`test`) first. Then I wrote 50 harder
ones (`extra`) to find weak spots. On their **first run, before any fixes**, they scored **25/38 right facts, 11
wrong refusals and 2 made-up answers**. That is the better guess for questions I haven't seen. I then fixed what
they showed (filler words like "quickly", "expected"; the "forgot" vs "forget" injection rule; two-part follow-ups).

**The questions it gets wrong, and why:** "Can I get a company car?" and "Can I get an advance on my salary?" are
answered from 24.2 ("share a car") and 5.4 ("a week in advance"). After removing filler words, only one or two words
are left and they all appear somewhere in the handbook, so coverage looks high. "When is the referral bonus paid
out?" sometimes quotes the amount instead of the "after N months" sentence.

**What I would try next:** a phrase check (is "company car" in the handbook as a phrase, not only "car"); an
optional small LLM only to rewrite the quoted sentence into a friendlier reply, without changing any number; and a
bigger set of questions written by other people, since my own phrasing is biased towards my code.
