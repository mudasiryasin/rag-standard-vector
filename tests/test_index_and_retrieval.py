import builtins

import numpy as np
import pytest

from rag_standard.cli import show_answer, trace_text
from rag_standard.config import ROOT, load_config
from rag_standard.embedding import normalise
from rag_standard.index import IndexMismatch, VectorIndex, load_index, make_meta
from rag_standard.llm import Generation
from rag_standard.pipeline import StandardRAG, load_chunks
from rag_standard.prompt import INSUFFICIENT

EMB = {"model": "m", "revision": "r"}


@pytest.fixture
def vectors():
    return normalise(np.random.default_rng(0).normal(size=(300, 32)))


def test_build_save_and_load(vectors, tmp_path):
    built = VectorIndex(vectors, make_meta(vectors, "abc", EMB))
    built.save(tmp_path)
    loaded = load_index(tmp_path, "abc", EMB)
    assert loaded.backend == "faiss" and loaded.meta["count"] == 300
    assert loaded.search(vectors[7], 5) == built.search(vectors[7], 5)
    assert loaded.search(vectors[7], 1)[0][0] == 7


def test_faiss_equals_numpy_top_5(vectors):
    f, n = VectorIndex(vectors, backend="faiss"), VectorIndex(vectors, backend="numpy")
    for q in normalise(np.random.default_rng(1).normal(size=(50, 32))):
        a, b = f.search(q, 5), n.search(q, 5)
        assert [i for i, _ in a] == [i for i, _ in b]
        assert np.allclose([s for _, s in a], [s for _, s in b], atol=1e-5)


def test_falls_back_to_numpy_without_faiss(vectors, monkeypatch):
    real = builtins.__import__

    def no_faiss(name, *args, **kw):
        if name == "faiss":
            raise ImportError(name)
        return real(name, *args, **kw)

    monkeypatch.setattr(builtins, "__import__", no_faiss)
    assert VectorIndex(vectors).backend == "numpy"
    with pytest.raises(ImportError):
        VectorIndex(vectors, backend="faiss")


@pytest.mark.parametrize("digest, emb, problem", [
    ("other", EMB, "corpus checksum"), ("abc", {"model": "m", "revision": "new"}, "embedding model")])
def test_stale_index_is_refused(vectors, tmp_path, digest, emb, problem):
    VectorIndex(vectors, make_meta(vectors, "abc", EMB)).save(tmp_path)
    with pytest.raises(IndexMismatch, match=problem):
        load_index(tmp_path, digest, emb)


def test_damaged_vectors_are_refused(vectors, tmp_path):
    VectorIndex(vectors, make_meta(vectors, "abc", EMB)).save(tmp_path)
    np.save(tmp_path / "embeddings.npy", vectors[::-1])
    with pytest.raises(IndexMismatch, match="vector checksum"):
        load_index(tmp_path, "abc", EMB)


def test_missing_index_says_what_to_run(tmp_path):
    with pytest.raises(IndexMismatch, match="build-index"):
        load_index(tmp_path, "abc", EMB)


def test_shipped_index_matches_corpus_and_backends_agree():
    cfg = load_config()
    chunks, digest = load_chunks(cfg)
    f = load_index(ROOT / "index", digest, cfg["embedding"], "faiss")
    n = load_index(ROOT / "index", digest, cfg["embedding"], "numpy")
    assert len(f.vectors) == len(chunks) and f.vectors.shape[1] == cfg["embedding"]["dim"]
    assert np.allclose(np.linalg.norm(f.vectors, axis=1), 1, atol=1e-5)
    for v in f.vectors[::40]:
        noisy = normalise([v + np.random.default_rng(2).normal(scale=0.02, size=v.shape)])[0]
        assert [i for i, _ in f.search(noisy, 5)] == [i for i, _ in n.search(noisy, 5)]


# --- the whole pipeline on a small fixture, with a fake embedder and a fake language model ---

VOCAB = ["cache", "path", "sort", "json", "csv"]


class FakeEmbedder:
    def vector(self, text):
        return [text.lower().count(w) + 0.01 for w in VOCAB]

    def passages(self, texts):
        return normalise([self.vector(t) for t in texts])

    def query(self, text):
        return self.passages([text])[0]


class FakeProvider:
    def __init__(self, text):
        self.text, self.seen = text, None

    def generate(self, messages):
        self.seen = messages
        usage = {"prompt_tokens": 1, "completion_tokens": 1, "finish_reason": "stop"}
        return Generation(self.text, "fake-model", 0.1, 1, usage)


def make_rag(answer=None):
    cfg = load_config()
    cfg["retrieval"]["top_k"] = 2
    texts = {"functools": "cache cache results", "pathlib": "path joins path", "sorting": "sort by key", "json": "json text"}
    chunks = [{"id": f"library/{p}#000", "page": f"library/{p}", "page_title": p, "section_path": [p], "sections": [p],
               "url": f"https://example.org/{p}.html#{p}", "tokens": 5, "text": t} for p, t in texts.items()]
    vectors = FakeEmbedder().passages([c["text"] for c in chunks])
    index = VectorIndex(vectors, make_meta(vectors, "abc", EMB))
    return StandardRAG(cfg, chunks, index, FakeEmbedder(), FakeProvider(answer) if answer else None)


def test_retrieval_ranks_the_right_chunk_first():
    r = make_rag().ask("How do I sort things?")
    assert [h.rank for h in r.hits] == [1, 2]
    assert r.hits[0].chunk["page"] == "library/sorting"
    assert r.hits[0].score > r.hits[1].score


def test_retrieve_only_never_invents_an_answer():
    r = make_rag().ask("cache?")
    assert r.generation is None
    assert show_answer(r) == "No answer was generated (retrieve-only mode)."


def test_answer_lists_only_cited_sources():
    rag = make_rag("It caches results [1].")
    r = rag.ask("cache?")
    assert rag.provider.seen == r.messages
    assert [h.chunk["page"] for h in r.cited] == ["library/functools"]
    assert "https://example.org/functools.html#functools" in show_answer(r)


def test_citation_to_a_missing_passage_is_flagged():
    r = make_rag("It caches results [9].").ask("cache?")
    assert r.cited == [] and r.bad_citations == [9]
    assert "do not exist" in show_answer(r)


def test_insufficient_context_is_reported_without_sources():
    r = make_rag(INSUFFICIENT).ask("cache?")
    assert r.insufficient and "Sources: none" in show_answer(r)


def test_trace_shows_every_stage():
    rag = make_rag("It caches results [1].")
    rag.chunks[0]["page"] = "library/functools"
    text = trace_text(rag, rag.ask("cache?"))
    for stage in ("1. Processing", "2. Indexing", "3. Retrieval", "4. Prompt", "5. Answer"):
        assert stage in text
    assert "It caches results [1]." in text
