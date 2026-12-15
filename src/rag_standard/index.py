"""Exact cosine search: inner product on normalised vectors, with FAISS or plain NumPy."""
import json
from pathlib import Path

import numpy as np

from .chunking import sha256


class IndexMismatch(RuntimeError):
    pass


class VectorIndex:
    def __init__(self, vectors: np.ndarray, meta: dict | None = None, backend: str = "auto", faiss_index=None):
        if backend not in ("auto", "faiss", "numpy"):
            raise ValueError(f"Unknown index backend '{backend}'. Use auto, faiss or numpy.")
        self.vectors, self.meta, self.backend, self.faiss_index = vectors, meta or {}, "numpy", None
        if backend != "numpy":
            try:
                import faiss
            except ImportError:
                if backend == "faiss":
                    raise
            else:
                self.backend = "faiss"
                if faiss_index is None:
                    faiss_index = faiss.IndexFlatIP(vectors.shape[1])
                    faiss_index.add(vectors)
                self.faiss_index = faiss_index

    def search(self, query: np.ndarray, k: int) -> list[tuple[int, float]]:
        """Return (position, cosine similarity) pairs, best first."""
        k = min(k, len(self.vectors))
        if self.backend == "faiss":
            scores, ids = self.faiss_index.search(query[None, :], k)
            return [(int(i), float(s)) for i, s in zip(ids[0], scores[0])]
        scores = self.vectors @ query
        return [(int(i), float(scores[i])) for i in np.argsort(-scores, kind="stable")[:k]]

    def save(self, folder: Path) -> None:
        folder.mkdir(parents=True, exist_ok=True)
        np.save(folder / "embeddings.npy", self.vectors)
        if self.backend == "faiss":
            import faiss
            # serialize + write_bytes also works for paths that contain non-ASCII characters
            (folder / "vectors.faiss").write_bytes(faiss.serialize_index(self.faiss_index).tobytes())
        (folder / "meta.json").write_text(json.dumps(self.meta, indent=1) + "\n", encoding="utf-8", newline="\n")


def make_meta(vectors: np.ndarray, chunks_sha256: str, embedding: dict) -> dict:
    return {"chunks_sha256": chunks_sha256, "model": embedding["model"], "revision": embedding["revision"],
            "count": len(vectors), "dim": int(vectors.shape[1]), "vectors_sha256": sha256(vectors.tobytes()),
            "metric": "inner product on normalised vectors (cosine)"}


def load_index(folder: Path, chunks_sha256: str, embedding: dict, backend: str = "auto") -> VectorIndex:
    """Load a saved index, refusing one that does not match the corpus or the embedding model."""
    if not (folder / "meta.json").exists():
        raise IndexMismatch(f"No index in {folder}. Run: rag-standard build-index")
    meta = json.loads((folder / "meta.json").read_text(encoding="utf-8"))
    vectors = np.load(folder / "embeddings.npy")
    problems = [name for name, ok in {
        "corpus checksum": meta["chunks_sha256"] == chunks_sha256,
        "embedding model": (meta["model"], meta["revision"]) == (embedding["model"], embedding["revision"]),
        "vector checksum": meta["vectors_sha256"] == sha256(vectors.tobytes()),
    }.items() if not ok]
    saved = None
    if backend != "numpy" and (folder / "vectors.faiss").exists():
        try:
            import faiss
        except ImportError:
            pass
        else:
            saved = faiss.deserialize_index(np.frombuffer((folder / "vectors.faiss").read_bytes(), dtype=np.uint8))
            if saved.ntotal != len(vectors) or not np.array_equal(saved.reconstruct_n(0, saved.ntotal), vectors):
                problems.append("FAISS file")
    if problems:
        raise IndexMismatch(f"The saved index does not match: {', '.join(problems)}. Run: rag-standard build-index")
    return VectorIndex(vectors, meta, backend, saved)
