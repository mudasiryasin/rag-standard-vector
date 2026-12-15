"""Command line: build-index, check-index, ask, trace."""
import argparse
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from .chunking import read_jsonl
from .config import ROOT, load_config
from .index import load_index
from .llm import MissingKey, make_provider
from .pipeline import Result, StandardRAG, build_index, load_chunks

NO_ANSWER = "No answer was generated (retrieve-only mode)."


def show_hits(r: Result) -> str:
    return "\n".join(f"  {h.rank}. {h.score:.4f}  {h.chunk['id']:<40} {', '.join(h.chunk['sections'])}" for h in r.hits)


def show_answer(r: Result) -> str:
    if not r.generation:
        return NO_ANSWER
    lines = [r.generation.text, ""]
    if r.insufficient:
        lines.append("Sources: none (the context was insufficient)")
    elif r.cited:
        lines.append("Sources cited:")
        lines += [f"  [{h.rank}] {' > '.join(h.chunk['section_path'])}\n      {h.chunk['url']}" for h in r.cited]
    else:
        lines.append("Sources cited: none. Treat this answer with caution.")
    if r.bad_citations:
        lines.append(f"Warning: the answer cites passages that do not exist: {r.bad_citations}")
    return "\n".join(lines)


def trace_text(rag: StandardRAG, r: Result) -> str:
    cfg, chunks, index = rag.cfg, rag.chunks, rag.index
    blocks = read_jsonl(ROOT / cfg["corpus"]["blocks"])
    tokens = [c["tokens"] for c in chunks]
    page = r.hits[0].chunk["page"]
    kinds = Counter(b["kind"] for b in blocks if b["page"] == page)
    q, g, gen = r.query_vector, r.generation, cfg["generation"]
    out = [
        "# Pipeline trace: RAG A, Standard Vector", "",
        f"Question: **{r.question}**", "",
        "## 1. Processing", "", "```text",
        f"{len({b['page'] for b in blocks})} pages -> {len(blocks)} clean blocks -> {len(chunks)} chunks",
        f"chunk tokens: min {min(tokens)}, mean {sum(tokens) / len(tokens):.1f}, max {max(tokens)}",
        f"example, {page}: {sum(kinds.values())} blocks {dict(kinds)} -> {sum(c['page'] == page for c in chunks)} chunks",
        f"chunks sha256: {cfg['corpus']['chunks_sha256']}", "```", "",
        "## 2. Indexing", "", "```text",
        f"embedding model: {cfg['embedding']['model']} @ {cfg['embedding']['revision'][:8]}",
        f"index: {index.backend}, {len(index.vectors)} vectors x {index.vectors.shape[1]}, {index.meta['metric']}",
        "index matches the corpus checksum: yes", "```", "",
        "## 3. Retrieval", "", "```text",
        f"question embedding: {len(q)} dimensions, length {float((q @ q) ** 0.5):.4f}, "
        f"first values {[round(float(x), 4) for x in q[:5]]}",
        f"embed {r.embed_ms:.0f} ms, search {r.search_ms:.2f} ms", "",
        "rank, cosine similarity, chunk, sections", show_hits(r), "```", "",
        "## 4. Prompt", "", "~~~~text"]
    for m in r.messages:
        out += [f"--- {m['role']} ---", m["content"], ""]
    out += ["~~~~", "", "## 5. Answer", "", "~~~~text", show_answer(r), "~~~~"]
    if g:
        out += ["", "```text",
                f"model {g.model}, temperature {gen['temperature']}, seed {gen['seed']}, "
                f"reasoning effort {gen['reasoning_effort']}",
                f"latency {g.latency_s:.2f} s, requests {g.requests}, tokens {g.usage['prompt_tokens']} in / "
                f"{g.usage['completion_tokens']} out, finish: {g.usage['finish_reason']}",
                f"requests left today: {g.limits.get('x-ratelimit-remaining-requests', 'unknown')}", "```"]
    return "\n".join(out) + "\n"


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="rag-standard", description="Standard vector RAG over the Python 3.13 docs.")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("build-index", help="chunk and embed the corpus (slow; a prebuilt index is included)")
    sub.add_parser("check-index", help="check that the saved index matches the corpus")
    for name, text in (("ask", "answer a question with sources"), ("trace", "show every pipeline stage")):
        s = sub.add_parser(name, help=text)
        s.add_argument("question")
        s.add_argument("--retrieve-only", action="store_true", help="do not call the language model")
        s.add_argument("--backend", choices=["auto", "faiss", "numpy"], help="vector search backend")
        if name == "trace":
            s.add_argument("--save", type=Path, help="also write the trace to this Markdown file")
    return p.parse_args(argv)


def answer(cfg: dict, a: argparse.Namespace) -> None:
    provider = None
    if not a.retrieve_only:
        try:
            provider = make_provider(cfg)
        except MissingKey as e:
            print(f"Note: {e}\nContinuing in retrieve-only mode.\n", file=sys.stderr)
    rag = StandardRAG.load(cfg, provider, a.backend)
    result = rag.ask(a.question)
    if a.command == "ask":
        print(f"Retrieved passages:\n{show_hits(result)}\n\n{show_answer(result)}")
        return
    text = trace_text(rag, result)
    print(text)
    if a.save:
        a.save.parent.mkdir(parents=True, exist_ok=True)
        a.save.write_text(f"<!-- Output of a real run, {datetime.now():%Y-%m-%d %H:%M} -->\n{text}",
                          encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    a, cfg = parse_args(argv), load_config()
    try:
        if a.command == "build-index":
            build_index(cfg)
        elif a.command == "check-index":
            chunks, digest = load_chunks(cfg)
            index = load_index(ROOT / cfg["index"]["dir"], digest, cfg["embedding"], cfg["index"]["backend"])
            print(f"OK: {len(index.vectors)} vectors match {len(chunks)} chunks, checksum {digest}")
        else:
            answer(cfg, a)
    except RuntimeError as e:  # includes IndexMismatch and GenerationError
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
