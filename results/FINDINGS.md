# What the evaluation shows

Date: 2026-12-16. Figures come from `SUMMARY.md`, which `score.py` generates from `raw/`.

**RAG B did not beat RAG A on this test.** Both answered all 10 answerable questions correctly and declined both unanswerable ones. RAG A ranked passages slightly better and was about 100 times faster at retrieval.

## Why

- **The exact-term questions were easy for both.** RAG B was expected to do better on names such as `lru_cache`, but vector search alone already put the right passage first on all five. There was nothing left to improve.
- **Reranking hurt one paraphrased question, q08** ("How can I guarantee that some code runs at the end..."). Vector search ranked a correct passage first, and fusion kept it fourth. The cross-encoder then moved it to 19th and put a passage about `else` first. RAG B still answered correctly, from another passage in the right section at rank 3.
- **Reranking costs time.** It accounts for almost all of RAG B's 5 seconds on this old CPU.

## Limits

- Ten answerable questions is a small test. One question moves a hit rate by 10 points, so the gap between the systems is one question, not proof that either is better in general.
- The evidence score is strict: a passage must contain one of the quotes chosen in advance. On q08 RAG B's third passage also answers the question in other words, but counts as a miss. The quotes were frozen, so they were not changed.
- The section score is lenient for q07, because that page is mostly one long section.
- The documents are 30 well-organised pages. Keyword search and reranking may help more on larger or messier collections. This was not tested.
- The answers were checked against their passages with an AI model, not by an independent human reviewer.
- q01 and q11 were run once before the evaluation, as the example traces. Nothing was tuned after that, or after these results.

## Repeating it

Clone both projects side by side. From a project's `results/` folder, `uv run python score.py` recalculates the tables from the saved raw results, without any requests. To make new answers, delete the files in `raw/` and use `run_eval.py`, which needs a Groq key.

## Run details

- 24 Groq requests, no retries and no rate-limit errors.
- Retrieval was timed 5 times per question after a warm-up run, with the models already loaded. Generation was timed once per question and includes the network.
