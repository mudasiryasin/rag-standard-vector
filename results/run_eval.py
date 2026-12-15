"""Run the 12 frozen questions through one system and save one JSON file per question.

Run it with that system's own environment, so each system uses its own code, index and settings:
    uv run --project <path to rag-standard-vector>   python run_eval.py A
    uv run --project <path to rag-hybrid-reranking>  python run_eval.py B
Finished questions are skipped, so an interrupted run can be resumed.
"""
import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
QUESTIONS_SHA = "216bf7c14c28996ce8442bb57a208b954124978ad1b906c93425217e661f2fb5"
RUNS = 5              # timed retrievals per question, after one warm-up that is not counted
PAUSE_S = 22          # between answers, to stay under 8,000 tokens per minute


def load_system(name):
    if name == "A":
        from rag_standard.config import ROOT, load_config
        from rag_standard.llm import make_provider
        from rag_standard.pipeline import StandardRAG as System
    else:
        from rag_hybrid.config import ROOT, load_config
        from rag_hybrid.llm import make_provider
        from rag_hybrid.pipeline import HybridRAG as System
    cfg = load_config()
    return ROOT, cfg, System.load(cfg, make_provider(cfg))


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    tmp.replace(path)


def main(name):
    sys.stdout.reconfigure(encoding="utf-8")
    root, cfg, rag = load_system(name)
    raw = (root / "eval/questions.json").read_bytes()
    assert hashlib.sha256(raw).hexdigest() == QUESTIONS_SHA, "questions changed"
    questions = json.loads(raw)["questions"]
    rag.retrieve("warm up the models")
    last = 0.0
    for q in questions:
        path = HERE / "raw" / f"{name}_{q['id']}.json"
        if path.exists():
            print(name, q["id"], "already done")
            continue
        rag.retrieve(q["question"])
        times = []
        for _ in range(RUNS):
            start = time.perf_counter()
            r = rag.retrieve(q["question"])
            times.append(round((time.perf_counter() - start) * 1000, 2))
        time.sleep(max(0, PAUSE_S - (time.time() - last)))
        r.generation = rag.provider.generate(r.messages)
        last = time.time()
        g = r.generation
        data = {
            "system": name, "id": q["id"], "question": q["question"], "run_at": datetime.now().isoformat(timespec="seconds"),
            "chunks_sha256": cfg["corpus"]["chunks_sha256"],
            "hits": [{"rank": h.rank, "id": h.chunk["id"], "score": round(h.score, 5), "sections": h.chunk["sections"],
                      "url": h.chunk["url"]} for h in r.hits],
            "answer": g.text, "insufficient": r.insufficient, "cited_passages": [h.rank for h in r.cited],
            "cited_sources": [h.chunk["url"] for h in r.cited], "bad_citations": r.bad_citations,
            "retrieval_ms_runs": times, "generation_s": round(g.latency_s, 3), "groq_requests": g.requests,
            "model": g.model, "usage": g.usage, "settings": cfg["generation"], "limits": g.limits}
        if name == "B":
            s = r.stages
            data["stages"] = {k: [[rag.chunks[i]["id"], round(v, 5)] for i, v in getattr(s, k)]
                              for k in ("bm25", "dense", "fused", "reranked")}
            data["stage_ms_last_run"] = {k: round(v, 2) for k, v in s.ms.items()}
        save(path, data)
        print(name, q["id"], f"retrieval {sorted(times)[RUNS // 2]:.0f} ms, generation {g.latency_s:.2f} s, requests {g.requests}", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
