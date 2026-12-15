"""Local ONNX embeddings with bge-small-en-v1.5, pinned to one exact model revision."""
import hashlib
from pathlib import Path

import numpy as np

from .config import ROOT

FILES = ["config.json", "model_optimized.onnx", "special_tokens_map.json", "tokenizer.json", "tokenizer_config.json"]


def model_dir(cfg: dict) -> Path:
    return ROOT / "models" / f"{cfg['repo'].split('/')[-1]}-{cfg['revision'][:8]}"


def is_downloaded(cfg: dict) -> bool:
    return all((model_dir(cfg) / f).exists() for f in FILES)


def ensure_model(cfg: dict) -> Path:
    """Download the pinned revision once (about 67 MB) and check the weights."""
    folder = model_dir(cfg)
    if not is_downloaded(cfg):
        from huggingface_hub import snapshot_download
        print("Downloading the embedding model (first run only)...")
        # token=False: the model is public, and an expired saved token would make the download fail
        snapshot_download(cfg["repo"], revision=cfg["revision"], allow_patterns=FILES, local_dir=folder, token=False)
    digest = hashlib.sha256((folder / "model_optimized.onnx").read_bytes()).hexdigest()
    if digest != cfg["onnx_sha256"]:
        raise RuntimeError(f"Embedding model checksum mismatch in {folder}. Delete that folder and try again.")
    return folder


def token_counter(cfg: dict):
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(str(ensure_model(cfg) / "tokenizer.json"))
    tok.no_truncation()
    tok.no_padding()
    return lambda text: len(tok.encode(text, add_special_tokens=False).ids)


def normalise(vectors) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)


class Embedder:
    def __init__(self, cfg: dict):
        from fastembed import TextEmbedding
        self.cfg = cfg
        self.model = TextEmbedding(cfg["model"], specific_model_path=str(ensure_model(cfg)))

    def passages(self, texts: list[str]) -> np.ndarray:
        return normalise(list(self.model.embed(texts, batch_size=self.cfg["batch_size"])))

    def query(self, text: str) -> np.ndarray:
        return normalise(list(self.model.embed([self.cfg["query_prefix"] + text])))[0]
