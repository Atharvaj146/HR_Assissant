# AZ4C Campus Assignment, Level 4: HR policy assistant

Welcome. This is the level 4 problem in AZ4C's campus drive. It should take **about 15 to 20 hours**, and you have
**4 days** to submit it. You only need free tools: Python 3.10 or newer, Git and a GitHub account. A free local
model (Ollama) is optional.

Level 4 is hard on purpose. **An unfinished solution with clear reasoning can score more than a finished level 1.**
If you run out of time, stop, and write down what works, what doesn't, and what you would do next.

> **Keep the `assistant` folder and its function names as they are.** Our hidden tests run your code through
> them, so a renamed or moved folder can't be graded. Add your own files and modules around them. We grade
> one problem: if you started another level first, delete that level's folder before you hand in.

## The business problem

Tarangini Softworks (a made-up company) has 1,200 employees and a long employee handbook: 25 chapters, over 100
numbered sections, tables and appendices. Every day HR answers
the same questions: "How many leaves do I have?", "Can I work from home on Friday?", "What is the hotel limit in
Pune?". The answers are all in the handbook, but nobody reads it.

HR wants an assistant that:

1. answers **only from the handbook**, never from general knowledge;
2. says **which section** the answer comes from (for example "4.2 Earned leave"), so people can check it;
3. replies **"Please ask HR"** when the handbook doesn't cover the question, instead of guessing.

A wrong answer here is worse than no answer: an employee who is told the wrong notice period can lose money.

## Get started

```bash
python data/generate.py --me your.email@example.com   # use the email your invitation was sent to
pip install -r requirements.txt
python -m pytest            # the sample tests: they fail until you write your code
```

`generate.py` makes **your own** `data/handbook.md` and `data/sample_qa.json`. Every student's handbook has
different numbers, so please use the email your invitation was sent to.

Read the handbook before you write code. Look for the tricky parts: an old policy replaced by a new one, exceptions,
tables, sections that look alike, worked examples.

## Step 1: research first (RESEARCH.md)

Before you build, find out how this is usually done, and fill in `RESEARCH.md` (one page). Compare at least:

- **Chunking:** how to split a long document (by heading, by fixed size, with overlap...). What goes wrong with each?
- **Retrieval:** keyword search (for example BM25), vector search (embeddings), and hybrid (both). Which fits a
  handbook full of numbers and section names?
- **Stopping made-up answers:** how does your assistant know when the handbook doesn't answer the question?
- **Your test set:** write **at least 20 questions** with the right answer and section (include some the handbook
  does not cover, and some phrased differently from the handbook). Report your own accuracy on them.

## Step 2: build the assistant

Write `answer(question)` in `assistant/qa.py`. Its docstring is the contract:

```python
answer("How many earned leaves do I get?")
# {"answer": "You get 18 days of earned leave a year.", "section": "4.2 Earned leave"}

answer("Does the company pay for my gym?")
# {"answer": "The handbook does not cover this. Please ask HR.", "section": None}
```

You choose the method. Some options:

- **No model:** keyword retrieval plus rules to pull out the right sentence. Free, fast, and you can explain every
  answer.
- **With a model:** retrieve the right sections, then ask a model to answer from them only. `assistant/llm.py` calls
  any OpenAI-compatible endpoint (Ollama on your laptop is free; Azure for Students also works). Read its docstring.

You may use any library (list it in `requirements.txt`). Two rules:

- Always read the handbook with `load_handbook()`: we test on a handbook you have not seen (same sections, different
  numbers), so answers typed into your code will be wrong.
- We test with **our own model settings** (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`), so don't hard-code yours, and
  never commit an API key.

## Deliverables

1. A **public GitHub repository** with your code, your own tests in `tests/`, and this README with your notes below.
2. `RESEARCH.md`, filled in.
3. A **video of at most 5 minutes** (screen and voice): run your assistant on a few questions, including one it
   should refuse, and explain one design choice in your own words. Upload it unlisted to YouTube, Loom or Google
   Drive.

## How we score (100 points, plus a level 4 bonus of 15)

| Part | Points |
| --- | --- |
| Hidden tests: 30 questions on a handbook you haven't seen (right fact, right section, "ask HR" when it isn't there) | 50 |
| RESEARCH.md: what you compared, what you chose and why, your accuracy on your own test set | 15 |
| Video | 15 |
| Code quality | 10 |
| Your own tests | 5 |
| README notes and an honest AI-use note | 5 |

In the hidden tests, **a made-up answer to a question the handbook doesn't cover costs you points**; "Please ask HR"
does not. Some questions are phrased differently from the handbook, some have two parts, and some try to trick the
assistant.

## Rules

- Your own work. AI tools (ChatGPT, Copilot, others) are allowed: say how you used them in your notes. Be honest: it
  counts, and you must be able to explain your code in the video.
- Don't edit the generated data files. Don't commit API keys.

## Submit

Push your work to a public GitHub repository, then use the submit link in your invitation email to send us the
repository link and the video link before the deadline.

## Your notes

### How to run it

Python 3.10 or newer. The assistant itself uses only the standard library (no model, no API key).

```bash
python data/generate.py --me <your email>           # makes data/handbook.md and data/sample_qa.json
pip install -r requirements.txt                     # just pytest
python -m pytest                                    # 8 sample tests + my own tests

python -m assistant "How many earned leaves do I get?"   # one question
python -m assistant                                      # ask questions one after another
python eval/evaluate.py --me <your email>                # my 180-question test set, on 6 handbooks
```

`eval/compare_retrieval.py` (the comparison in RESEARCH.md) also needs `pip install -r eval/requirements.txt`
(sentence-transformers). Nothing in `assistant/` needs it.

### How it works

| File | What it does |
| --- | --- |
| `assistant/handbook.py` | Splits the Markdown into sections (`### 4.2 Earned leave`) and each section into sentences, list items and table rows. A table row is written with its column names, so it can be quoted on its own. |
| `assistant/text.py` | Lower case, drop filler words, a small stemmer, and a synonym list ("wedding" -> marriage, "WFH" -> home), looked up by word and by stem. |
| `assistant/search.py` | BM25 over the sections (titles count 4x), plus a "coverage" score: how much of the question a section contains. |
| `assistant/qa.py` | `answer()`: remove orders aimed at the assistant, split two-part questions, pick a section per part, refuse below 60% coverage, quote the best sentences. |
| `eval/` | My test set (`questions.json`), the scoring script and the retrieval comparison. |

The answer is always copied from the handbook. The code never writes its own text, so it can't make up a number.
Appendix A (superseded) is left out of the index, so an old policy can't be quoted.

### What was hard

- **Knowing when to say "Please ask HR".** BM25 always returns *some* section. I added a coverage check: words the
  handbook never uses ("gym") weigh the most, so they pull coverage down. Getting this right without refusing real
  paraphrases took the most time. Filler words like "quickly" or "expected" were refused at first, so adverbs and
  filler words now weigh nothing. Numbers in the question weigh nothing too: "I read I can carry forward 45 days,
  what is the limit now?" quotes an old number that isn't in the current section, and was refused at first.
- **Tables.** "Hotel limit for G2" needs one row of a table. I write each row as "Grade: G2, ..., Hotel limit per
  night: ₹4,000." so it is searched and quoted like a sentence.
- **Two-part questions.** I split them on "and" / "?" and answer each part on its own. The reply quotes both
  sections and gives the section of the first part. I also tried keeping a follow-up part in the previous part's
  section; on new questions it did worse ("... and how many public holidays are there?" stayed in 10.2), so I
  removed it.
- **Tricks.** A first version deleted everything after "forget", which broke "I forgot to mark attendance". Orders
  now need a target ("forget the handbook", "ignore your rules"), and the whole sentence is removed.
- **Testing on unseen numbers.** My expected facts are names of values in `generate.py`, so I could check the same
  questions on 5 other generated handbooks, not just mine. Questions can name values too (`{old_carry}`), so I can
  plant the *old* number from Appendix A in a question.
- **Not fooling myself.** Each new batch of questions scored worse on its first run than my tuned ones (see
  RESEARCH.md), so I kept writing new batches and report the first-run numbers.

### What I would improve with more time

- A phrase check, so "company car" isn't answered from "share a car" (see RESEARCH.md for the questions it gets wrong).
- An optional LLM step that only rewrites the quoted sentence in friendlier words, then checks that every number
  in the reply is also in the quote.
- More test questions written by other people. My own questions are biased towards the way my code reads them.

### How I used AI tools

I used Claude Code (Anthropic's AI coding assistant) as a pair programmer for this challenge.

**What I decided**
- I picked Level 4 after comparing the levels against the time I had.
- I chose not to use an LLM. Answers are quoted straight from the handbook, so the assistant can't invent a number,
  and there are no keys or API costs. Because a made-up answer costs points, I wanted it to say "Please ask HR"
  whenever it isn't sure.
- I set the rules for the work: follow the brief and this README exactly, keep the `assistant/` interface unchanged,
  never commit the generated data or my email, and keep only code I can explain.

**What Claude Code did**
It read the brief and `generate.py` with me and suggested the BM25 + coverage-check design. It wrote most of the
first version of the code, tests and evaluation scripts, and helped me draft RESEARCH.md and this README.

**What I did with it**
- I ran every script, test and evaluation on my own machine, and set up and pushed this repo.
- I asked the assistant my own questions and brought back the ones it got wrong.
- I asked for a full check against the brief and its "Before you submit" list. That led to fixes such as taking my
  email out of the scripts (they now take `--me`).
- I went through each file until I could explain how it works and why.
- All numbers in RESEARCH.md come from running the `eval/` scripts, not from the AI. Where the first ideas were wrong,
  the results showed it and we changed them. Examples: the "forget" rule above, a "follow-up question" rule that made
  new questions worse, and a claim about which sections embeddings confuse.
