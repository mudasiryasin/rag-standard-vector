"""The RAG A pipeline: one dense index, one retrieval stage."""
import time
from dataclasses import dataclass

import numpy as np

from .chunking import Chunker, read_jsonl, sha256, to_jsonl
from .config import ROOT
from .embedding import Embedder, token_counter
from .index import VectorIndex, load_index, make_meta
from .llm import Generation, Provider
from .prompt import build_messages, cited_numbers, is_insufficient


@dataclass
class Hit:
    rank: int
    score: float
    chunk: dict


@dataclass
class Result:
    question: str
    hits: list[Hit]
    messages: list[dict]
    embed_ms: float
    search_ms: float
    query_vector: np.ndarray
    generation: Generation | None = None

    @property
    def insufficient(self) -> bool:
        return bool(self.generation) and is_insufficient(self.generation.text)

    @property
    def citations(self) -> list[int]:
        return cited_numbers(self.generation.text) if self.generation else []

    @property
    def cited(self) -> list[Hit]:
        return [self.hits[n - 1] for n in self.citations if 1 <= n <= len(self.hits)]

    @property
    def bad_citations(self) -> list[int]:
        return [n for n in self.citations if not 1 <= n <= len(self.hits)]


def load_chunks(cfg: dict) -> tuple[list[dict], str]:
    """Read the shipped chunks and check that they are the expected ones."""
    path, expected = ROOT / cfg["corpus"]["chunks"], cfg["corpus"]["chunks_sha256"]
    digest = sha256(path.read_bytes())
    if digest != expected:
        raise RuntimeError(f"{path.name} has checksum {digest[:12]}..., expected {expected[:12]}...")
    return read_jsonl(path), digest


def rebuild_chunks(cfg: dict) -> list[dict]:
    """Chunk the cleaned blocks again, from scratch."""
    chunker = Chunker(cfg["chunking"], token_counter(cfg["embedding"]), cfg["corpus"]["base_url"])
    return chunker.chunk(read_jsonl(ROOT / cfg["corpus"]["blocks"]))


def build_index(cfg: dict, log=print) -> VectorIndex:
    start = time.perf_counter()
    chunks = rebuild_chunks(cfg)
    data = to_jsonl(chunks)
    digest = sha256(data)
    if digest != cfg["corpus"]["chunks_sha256"]:
        raise RuntimeError("Chunking gave a different result from chunks_sha256 in config.toml. "
                           f"If you changed the corpus or chunk settings on purpose, set that value to {digest}.")
    (ROOT / cfg["corpus"]["chunks"]).write_bytes(data)
    log(f"Chunked: {len(chunks)} chunks, checksum matches ({time.perf_counter() - start:.1f} s)")
    embedder, texts, parts = Embedder(cfg["embedding"]), [c["text"] for c in chunks], []
    for i in range(0, len(texts), 96):
        parts.append(embedder.passages(texts[i:i + 96]))
        log(f"Embedded {min(i + 96, len(texts))}/{len(texts)} ({time.perf_counter() - start:.0f} s)")
    vectors = np.vstack(parts)
    index = VectorIndex(vectors, make_meta(vectors, digest, cfg["embedding"]), cfg["index"]["backend"])
    index.save(ROOT / cfg["index"]["dir"])
    log(f"Saved {index.backend} index: {len(vectors)} vectors of {vectors.shape[1]} dimensions")
    return index


class StandardRAG:
    def __init__(self, cfg: dict, chunks: list[dict], index: VectorIndex, embedder, provider: Provider | None = None):
        self.cfg, self.chunks, self.index, self.embedder, self.provider = cfg, chunks, index, embedder, provider

    @classmethod
    def load(cls, cfg: dict, provider: Provider | None = None, backend: str | None = None) -> "StandardRAG":
        chunks, digest = load_chunks(cfg)
        index = load_index(ROOT / cfg["index"]["dir"], digest, cfg["embedding"], backend or cfg["index"]["backend"])
        return cls(cfg, chunks, index, Embedder(cfg["embedding"]), provider)

    def retrieve(self, question: str) -> Result:
        t0 = time.perf_counter()
        vector = self.embedder.query(question)
        t1 = time.perf_counter()
        found = self.index.search(vector, self.cfg["retrieval"]["top_k"])
        t2 = time.perf_counter()
        hits = [Hit(rank, score, self.chunks[i]) for rank, (i, score) in enumerate(found, 1)]
        messages = build_messages(question, [h.chunk for h in hits])
        return Result(question, hits, messages, (t1 - t0) * 1000, (t2 - t1) * 1000, vector)

    def ask(self, question: str) -> Result:
        result = self.retrieve(question)
        if self.provider:
            result.generation = self.provider.generate(result.messages)
        return result
