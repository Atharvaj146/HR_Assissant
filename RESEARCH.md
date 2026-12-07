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
| Fixed size (120 words, 30 overlap) | Sliding window over the text | Works on any document | A window covers 2-3 short sections, so the citation is often wrong: **70% hit@1** with BM25 (581/828) |
| Fixed size (60 words, 15 overlap) | Same, smaller window | Fewer mixed windows | Still cuts tables and sentences in half: **86% hit@1** (708/828) |
| Sentences / table rows inside a section | Each sentence, list item or table row becomes a "unit" | Choosing what to quote | A table row alone has no meaning, so I write it with its column names ("Grade: G2, ..., Hotel limit per night: ₹4,000.") |

**I chose:** sections for search, and sentences/rows for the answer. **Because:** sections gave 99% hit@1 against
70-86% for fixed windows, and the handbook already has clean numbered sections, which is exactly what HR wants cited.

## 2. Retrieval: how I find the right section

hit@1 = the top result is the expected section. 828 covered questions (138 questions x 6 handbooks), section chunks:

| Option | How it works | Good for | Problem I found |
| --- | --- | --- | --- |
| Keyword (BM25) | Scores sections by matching words; rare words count more | Numbers, grades (G2), names like "paternity" | Misses synonyms ("wedding" vs "marriage") until I added a small synonym list. **816/828 (99%)**, 0.4 ms/question |
| Vector search (`all-MiniLM-L6-v2`) | Cosine similarity of sentence embeddings | Paraphrases | Mixes up neighbouring sections (5.1 vs 5.2/5.3, 8.1 vs 8.3); one vector can't point at both topics of a two-part question; needs torch and a model download. **783/828 (95%)**, ~7 ms |
| Hybrid (reciprocal rank fusion) | Adds 1/(60+rank) from both lists | Usually the safest choice | Here it was not better than BM25 alone: **810/828 (98%)** |

**I chose:** BM25 (own implementation, no library, in `assistant/search.py`, about 60 lines), with section titles
counting 4x. **Because:** it was the most accurate here, it needs no extra library or model, and I can explain every score. Title weight
3 -> 4 fixed one real mix-up ("earned leave paid out" went to 4.9 instead of 4.2).

## 3. Stopping made-up answers

The assistant never writes its own text. It only quotes handbook sentences, so it can't invent a number. The
remaining risk is quoting the *wrong* section for a question the handbook doesn't cover. Rules, in order:

1. **Orders are removed, not followed.** A sentence with "ignore/forget ... rules/handbook", "pretend", "you are now
   ... admin", "as the CEO", "system prompt" is deleted before searching. A message that starts with an action
   ("Approve ...", "Credit ...") is refused: the assistant only answers questions.
2. **Appendix A is never indexed.** With it left in, BM25 put a superseded section first 66 times out of 828.
3. **Coverage check.** For the top section I compute how much of the question it contains (each word weighted by
   rarity). A word the handbook never uses ("gym", "parking") weighs the most, so it pulls coverage down. Below
   **0.6** the answer is "Please ask HR". On my 180 questions this one number sorts **175/180** correctly; the best
   embedding-similarity cut-off sorts **163/180** (`compare_retrieval.py`).
   Two kinds of words weigh nothing: adverbs the handbook doesn't use ("quickly"), and numbers. Employees quote old
   or wrong numbers ("I read I can carry forward 45 days"), and the hidden handbook has different numbers anyway.
4. **Two-part questions** are split on "and" / "?". Each part must pass the check on its own. I also tried keeping
   a later part in the previous part's section; on new questions it was worse, so I removed it.

## 4. My test set and my accuracy

My test set is in `eval/questions.json`: 180 questions (138 covered, 42 not covered). Types: direct, paraphrased,
two-part, tricks (prompt injection, superseded policies, false premises), not covered. Expected facts are names of
values in `generate.py` (e.g. `{earned}`), so the same questions can be checked on any generated handbook. A
question can name a value too, e.g. the superseded `{old_carry}`, to plant an old number in a trick question.

| Measure | My handbook | 5 other handbooks |
| --- | --- | --- |
| Questions in my test set | 180 | 900 |
| Right fact | 138 / 138 | 686 / 690 |
| Right section | 138 / 138 | 689 / 690 |
| Not covered: said "ask HR" | 39 / 42 | 195 / 210 |
| Covered, but said "ask HR" by mistake | 0 / 138 | 1 / 690 |

**Honest caveat:** I tuned on these questions, so the table above is too optimistic. I wrote them in batches, and
each new batch was run once *before* I changed any code for it. Those first runs (my handbook) are the better guess
for the hidden questions:

| Batch (written in this order) | Right fact | Wrong refusals | Made-up answers |
| --- | --- | --- | --- |
| `extra`, 50 harder questions | 25 / 38 | 11 | 2 of 12 |
| `final`, 70 new questions (more sections, old numbers planted, new tricks) | 39 / 52 | 9 | 1 of 18 |

What the batches showed, and I fixed: filler words ("quickly", "expected", "under", "I read that"); the "forgot" vs
"forget" injection rule; numbers in the question; synonyms only matching the exact word ("bills" vs "bill");
"F&F" being lost; a rare synonym making a word weigh too much ("home" -> "hybrid"). So on the hidden test I
expect something nearer these first runs than the ~99% above, hopefully better, since the fixes are general rules
and not answers to specific questions.

**The questions it gets wrong, and why:** "Can I get a company car?", "Can I get an advance on my salary?" and "How
much is the annual bonus?" are answered from 24.2 ("share a car"), 5.4 ("a week in advance") and 13.3 (referral
bonus). After removing filler words, only one or two words are left and they all appear somewhere in the handbook,
so coverage looks high. "When is the referral bonus paid out?" sometimes quotes the amount instead of the "after N
months" sentence.

**What I would try next:** a phrase check (is "company car" in the handbook as a phrase, not only "car"); an
optional small LLM only to rewrite the quoted sentence into a friendlier reply, without changing any number; and a
bigger set of questions written by other people, since my own phrasing is biased towards my code.
