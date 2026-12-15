"""Split cleaned documentation blocks into heading-aware chunks with page and section metadata."""
import hashlib
import json
import re
from collections.abc import Callable, Iterable
from itertools import groupby
from pathlib import Path

LEADS = ("heading", "sig", "term")  # these introduce what follows, so a chunk never ends with one
SENTENCE = r"(?<=[.!?])\s+"
SPECIAL_TOKENS = 2  # added by the embedding model around every text
Count = Callable[[str], int]


def read_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def to_jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows).encode()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def fence(kind: str, text: str) -> str:
    return f"```\n{text}\n```" if kind == "code" else text


class Chunker:
    """`count` returns the number of tokens in a text, without special tokens."""

    def __init__(self, cfg: dict, count: Count, base_url: str = ""):
        self.cfg, self.count, self.base_url = cfg, count, base_url

    def split(self, block: dict) -> list[str]:
        """Split an oversized block on lines (code, tables), sentences (text) or words."""
        kind, text, limit = block["kind"], block["text"], self.cfg["piece"]
        if self.count(fence(kind, text)) <= limit:
            return [text]
        by_line = kind in ("code", "table")
        sep, parts = ("\n", text.split("\n")) if by_line else (" ", re.split(SENTENCE, text))
        if any(self.count(p) > limit - 10 for p in parts):
            sep, parts = " ", text.split(" ")
        out: list[str] = []
        cur: list[str] = []
        for part in parts:
            if cur and self.count(fence(kind, sep.join(cur + [part]))) > limit:
                out.append(sep.join(cur))
                cur = []
            cur.append(part)
        return out + [sep.join(cur)]

    def units(self, blocks: Iterable[dict]):
        for b in blocks:
            for piece in self.split(b):
                if piece.strip():
                    text = fence(b["kind"], piece)
                    yield {**b, "text": text, "n": self.count(text)}

    def tail(self, units: list[dict]) -> list[dict]:
        """The last sentences (or short block) of a chunk, repeated at the start of the next."""
        u, limit = units[-1], self.cfg["overlap"]
        if u["kind"] in LEADS:
            return []
        if u["n"] <= limit:
            return [{**u, "overlap": True}]
        if u["kind"] != "text":
            return []
        keep: list[str] = []
        for s in reversed(re.split(SENTENCE, u["text"])):
            if self.count(" ".join([s] + keep)) > limit:
                break
            keep.insert(0, s)
        text = " ".join(keep)
        return [{**u, "text": text, "n": self.count(text), "overlap": True}] if text else []

    def pack(self, units: Iterable[dict]) -> list[list[dict]]:
        target = self.cfg["target"]
        out: list[list[dict]] = []
        cur: list[dict] = []

        def size() -> int:
            return sum(u["n"] for u in cur)

        def has_new_text() -> bool:
            return any(not u.get("overlap") for u in cur)

        def close(overlap: bool) -> None:
            nonlocal cur
            held: list[dict] = []
            while len(cur) > 1 and cur[-1]["kind"] in LEADS:
                held.insert(0, cur.pop())
            if has_new_text():
                out.append(cur)
            cur = (self.tail(cur) if overlap and not held else []) + held

        for u in units:
            if cur:
                last = cur[-1]
                new_place = u["anchor"] != last["anchor"] and last["kind"] not in LEADS
                enough = self.cfg["new_section_min" if u["kind"] == "heading" else "new_entry_min"]
                if new_place and size() >= enough:
                    close(False)
                elif size() + u["n"] > target:
                    close(u["anchor"] == last["anchor"])
                    while cur and size() + u["n"] > target and cur[0].get("overlap"):
                        cur.pop(0)
            cur.append(u)
        if cur and has_new_text():
            out.append(cur)
        return out

    def chunk(self, blocks: list[dict]) -> list[dict]:
        chunks = []
        for page, group in groupby(blocks, key=lambda b: b["page"]):
            for i, us in enumerate(self.pack(self.units(group))):
                body = [u for u in us if not u.get("overlap")]
                content = [u for u in body if u["kind"] != "heading"] or body
                sections = list(dict.fromkeys(u["anchor"] for u in content))
                path = content[0]["path"]
                text = " > ".join(path) + "\n\n" + "\n\n".join(u["text"] for u in us)
                tokens = self.count(text) + SPECIAL_TOKENS
                if tokens > self.cfg["hard_max"]:
                    raise ValueError(f"{page}#{i:03d} has {tokens} tokens, over the limit of {self.cfg['hard_max']}")
                chunks.append({"id": f"{page}#{i:03d}", "page": page, "page_title": path[0], "section_path": path,
                               "sections": sections, "url": f"{self.base_url}{page}.html#{sections[0]}",
                               "tokens": tokens, "text": text})
        return chunks
