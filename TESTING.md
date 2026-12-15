# Testing

Checks run on 16 December 2026, on Windows 10 with Python 3.13.7.

| Check | Result |
|---|---|
| Automated tests (`uv run pytest -rs`) | 48 passed, 1 skipped |
| Installation from a fresh clone, following the README | Passed |
| Prebuilt index against the corpus checksum (`check-index`) | Passed |
| Operation without an API key | Passages shown, no answer generated |
| FAISS and NumPy search on the same question | Same five passages and scores |
| Real answer with citations | [`examples/q01-lru-cache.md`](examples/q01-lru-cache.md) |
| Question that the documents cannot answer | Declined, [`examples/q11-unanswerable.md`](examples/q11-unanswerable.md) |

## What the automated tests cover

- Chunking: size limits, overlap, headings, metadata, and identical output when the corpus is processed again
- Index: saving, loading, and refusal of an index that does not match the corpus or the embedding model
- Retrieval on a small example, and equal results from FAISS and NumPy
- Prompt and citations, including citations to passages that do not exist
- Provider settings, missing key, HTTP errors, and removal of the key from error messages
- Rate limits: waiting for `retry-after`, increasing delays, and giving up after five retries

## What they do not cover

- The skipped test makes a real Groq request. It runs only with `RUN_API_TESTS=1` and was not run.
- No rate limit occurred during real use, so that handling has been tested only with a simulated client.
- Other operating systems were not tested.
