# RAG A: Standard Vector

A question-answering system over 30 pages of the official Python 3.13 documentation. It finds the passages closest in meaning to a question, then asks a language model to answer from those passages only, with sources.

This is the simplest complete form of Retrieval-Augmented Generation (RAG): one vector index and one retrieval step. A companion project, [RAG B: Hybrid with Reranking](https://github.com/mudasiryasin/rag-hybrid-reranking), uses the same documents, chunks, prompt and language model, so the two differ only in how they retrieve.

## How it works

```mermaid
flowchart LR
    subgraph Offline["Build once"]
        A[30 web pages] --> B[Clean text blocks] --> C[874 chunks] --> D[Embedding model] --> E[(Vector index)]
    end
    subgraph Online["For each question"]
        Q[Question] --> F[Embedding model] --> G[Top 5 by cosine similarity]
        E --> G
        G --> H[Prompt with numbered passages] --> I[Language model] --> J[Answer and sources]
    end
```

| Stage | What happens | Code |
|---|---|---|
| Processing | Pages are cleaned and split along headings into chunks of about 350 tokens. Each chunk keeps its page, section and link | `chunking.py` |
| Indexing | A local model turns each chunk into 384 numbers (a vector). FAISS stores the vectors | `embedding.py`, `index.py` |
| Retrieval | The question becomes a vector too. The 5 chunks with the highest cosine similarity are selected | `pipeline.py` |
| Generation | The model receives the 5 numbered passages and must answer only from them, cite them, or say the context is insufficient | `prompt.py`, `llm.py` |

**Strengths:** simple, quick to search, and able to match a question to text that uses different words.
**Limits:** it can miss exact terms such as function names, and the first-pass order is final because nothing checks it.

## Setup

You need [uv](https://docs.astral.sh/uv/) and internet access. uv installs Python 3.13 if it is missing. A GPU is not needed.

```text
git clone https://github.com/mudasiryasin/rag-standard-vector.git
cd rag-standard-vector
uv sync
```

To get generated answers, create a free key at <https://console.groq.com/keys>, copy `.env.example` to `.env`, and add the key there:

```text
GROQ_API_KEY=your-key
```

Git ignores `.env`, so never commit the key anywhere else. The program also looks for `.env` in the parent folder. **Without a key it still runs in retrieve-only mode:** it shows the passages it found and says that no answer was generated.

## Run

```text
uv run rag-standard ask "What happens when functools.lru_cache is used with maxsize=None?"
```

The first run downloads the embedding model (about 67 MB) into `models/`.

| Command | Purpose |
|---|---|
| `uv run rag-standard ask "..."` | Answer a question with sources |
| `uv run rag-standard ask "..." --retrieve-only` | Show the passages without calling the language model |
| `uv run rag-standard trace "..."` | Show every stage: processing, indexing, retrieval scores, full prompt, answer |
| `uv run rag-standard trace "..." --save out.md` | Also save the trace to a file |
| `uv run rag-standard check-index` | Check that the saved index matches the documents |
| `uv run rag-standard build-index` | Chunk and embed everything again |

Add `--backend numpy` to `ask` or `trace` to search without FAISS. Results are the same, because both compare the question with every vector.

A prebuilt index is included, because building took about 10 minutes on an old 2-core laptop. The program refuses an index that does not match the corpus checksum, the embedding model or its own vectors.

Real saved runs are in [`examples/`](examples/): one answered question, and one the documents cannot answer.

## Results

Both systems answered the same 12 frozen questions with the same language model. The full results are in [`results/`](results/), starting with [`FINDINGS.md`](results/FINDINGS.md).

| Measure | RAG A: Standard Vector | RAG B: Hybrid with Reranking |
|---|---|---|
| Section hit@1 | 100% | 90% |
| Section MRR | 1.000 | 0.933 |
| Evidence hit@5 | 100% | 90% |
| Evidence MRR | 0.933 | 0.900 |
| Answers correct (AI-assisted check) | 10/10 | 10/10 |
| Unanswerable questions declined | 2/2 | 2/2 |
| Median retrieval time | 46 ms | 5.03 s |

**RAG B did not beat RAG A on this small test.** The documents are well organised, and vector search alone already found the right section first every time. With only 10 answerable questions, one question changes a hit rate by 10 points.

## Test

```text
uv run pytest -rs
```

The tests use fake models and a mocked Groq client, so they need no key or network. Two kinds can be skipped:

- The test that repeats the full chunking needs the embedding model files. Run `ask` once to download them.
- The test that makes a real Groq request runs only with `RUN_API_TESTS=1`.

[`TESTING.md`](TESTING.md) records what was checked and what was not.

## Dependencies

Exact versions are pinned in `pyproject.toml` and `uv.lock`.

| Package | Use |
|---|---|
| fastembed, onnxruntime, tokenizers | Run the embedding model locally on the CPU |
| huggingface-hub | Download the embedding model |
| faiss-cpu | Vector search (NumPy is the fallback) |
| numpy | Vectors |
| groq | Official client for the language model |
| python-dotenv | Read `.env` |
| pytest | Tests |
| beautifulsoup4 | Only to clean the web pages again |

## Models

**Embeddings: `BAAI/bge-small-en-v1.5`.** It is small and runs on an ordinary CPU. The exact revision and file checksum are pinned in `config.toml`.

**Answers: `openai/gpt-oss-120b` on GroqCloud.** The first choice was `llama-3.3-70b-versatile`, but Groq shut it down for free and developer accounts on 2026-08-16 and it was not available to our key. Groq's [deprecations page](https://console.groq.com/docs/deprecations) recommends `gpt-oss-120b` as a replacement, and it is listed as a production model.

Settings are fixed in `config.toml`: temperature 0, a fixed seed and low reasoning effort. These reduce variation, but identical answers are not guaranteed.

**Rate limits:** our key allowed 100 requests a day and 8,000 tokens a minute. If Groq answers "too many requests" (429), the program waits for the time the server gives, or otherwise for an increasing, partly random delay. It gives up after 5 retries.

**Another provider:** add a class with a `generate` method to `PROVIDERS` in `llm.py`, then change `provider` in `config.toml`.

## Project layout

```text
config.toml      every setting that affects results
src/rag_standard the program
corpus/          documents, clean text, chunks and checksums
index/           prebuilt vector index
eval/            12 evaluation questions, frozen before this system was built
examples/        traces of real runs
results/         evaluation of both systems
tests/           automated tests
```

## Documents and licence

The documents are pages of the Python 3.13.18 documentation, Copyright © 2001-2024 Python Software Foundation, used under the PSF License Version 2. See [`SOURCES.md`](SOURCES.md) for every link and the changes made, and [`LICENSE-PYTHON-DOCS.txt`](LICENSE-PYTHON-DOCS.txt) for the licence. This project is not affiliated with the Python Software Foundation.
