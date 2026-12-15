"""Compute every number in SUMMARY.md from raw/*.json and the answer-check notes. No results are typed in here."""
import json
import re
import statistics as st
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Both projects must sit side by side in one folder. This file also works from inside a project's results/ folder.
BASE = next((p for p in HERE.parents if (p / "rag-standard-vector").is_dir() and (p / "rag-hybrid-reranking").is_dir()), None)
if BASE is None:
    raise SystemExit("Put rag-standard-vector and rag-hybrid-reranking side by side in one folder, then run this again.")
REPOS = {"A": BASE / "rag-standard-vector", "B": BASE / "rag-hybrid-reranking"}
NAMES = {"A": "RAG A: Standard Vector", "B": "RAG B: Hybrid with Reranking"}


def squeeze(text):
    return re.sub(r"\s+", "", text)


def first_rank(flags):
    return next((i for i, f in enumerate(flags, 1) if f), None)


def main():
    questions = json.loads((REPOS["A"] / "eval/questions.json").read_text(encoding="utf-8"))["questions"]
    chunks = {c["id"]: c for c in map(json.loads, (REPOS["A"] / "corpus/chunks.jsonl").open(encoding="utf-8"))}
    check_file = HERE / "answer_check.json"
    checks = json.loads(check_file.read_text(encoding="utf-8")) if check_file.exists() else {}
    rows, summary = [], {}
    for name in REPOS:
        for q in questions:
            r = json.loads((HERE / "raw" / f"{name}_{q['id']}.json").read_text(encoding="utf-8"))
            expected = {(e["page"], e["section"]) for e in q["expected_sections"]}
            section, evidence = [], []
            for h in r["hits"]:
                c = chunks[h["id"]]
                s = any((c["page"], x) in expected for x in c["sections"])
                section.append(s)
                evidence.append(s and any(squeeze(e) in squeeze(c["text"]) for e in q["evidence"]))
            check = checks.get(f"{name}_{q['id']}", {})
            rows.append({"system": name, "id": q["id"], "type": q["type"], "answerable": q["answerable"],
                         "section_rank": first_rank(section), "evidence_rank": first_rank(evidence),
                         "insufficient": r["insufficient"], "bad_citations": r["bad_citations"],
                         "retrieval_ms": st.median(r["retrieval_ms_runs"]), "runs": r["retrieval_ms_runs"],
                         "generation_s": r["generation_s"], "groq_requests": r["groq_requests"],
                         "correct": check.get("correct"), "supported": check.get("supported"), "note": check.get("note", "")})
        mine = [x for x in rows if x["system"] == name]
        yes, no = [x for x in mine if x["answerable"]], [x for x in mine if not x["answerable"]]
        out = {"questions": len(mine)}
        for kind in ("section", "evidence"):
            ranks = [x[f"{kind}_rank"] for x in yes]
            for k in (1, 3, 5):
                out[f"{kind}_hit@{k}"] = sum(r is not None and r <= k for r in ranks) / len(yes)
            out[f"{kind}_MRR"] = sum(1 / r for r in ranks if r) / len(yes)
        out |= {"refused_correctly": f"{sum(x['insufficient'] for x in no)}/{len(no)}",
                "refused_wrongly": f"{sum(x['insufficient'] for x in yes)}/{len(yes)}",
                "answers_correct": f"{sum(x['correct'] is True for x in yes)}/{len(yes)}" if checks else "not checked",
                "answers_supported": f"{sum(x['supported'] is True for x in yes)}/{len(yes)}" if checks else "not checked",
                "retrieval_ms_median": st.median(t for x in mine for t in x["runs"]),
                "retrieval_ms_min": min(t for x in mine for t in x["runs"]), "retrieval_ms_max": max(t for x in mine for t in x["runs"]),
                "generation_s_median": st.median(x["generation_s"] for x in mine),
                "groq_requests": sum(x["groq_requests"] for x in mine)}
        summary[name] = out
    (HERE / "summary.json").write_text(json.dumps({"summary": summary, "per_question": rows}, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")

    a, b = summary["A"], summary["B"]
    pct = lambda v: f"{v:.0%}"
    ms = lambda v: f"{v / 1000:.2f} s" if v >= 1000 else f"{v:.0f} ms"
    table = [("Section hit@1", *(pct(x["section_hit@1"]) for x in (a, b))), ("Section hit@3", *(pct(x["section_hit@3"]) for x in (a, b))),
             ("Section hit@5", *(pct(x["section_hit@5"]) for x in (a, b))), ("Section MRR", *(f"{x['section_MRR']:.3f}" for x in (a, b))),
             ("Evidence hit@1", *(pct(x["evidence_hit@1"]) for x in (a, b))), ("Evidence hit@3", *(pct(x["evidence_hit@3"]) for x in (a, b))),
             ("Evidence hit@5", *(pct(x["evidence_hit@5"]) for x in (a, b))), ("Evidence MRR", *(f"{x['evidence_MRR']:.3f}" for x in (a, b))),
             ("Answers correct (AI-assisted check)", a["answers_correct"], b["answers_correct"]),
             ("Answers fully supported by the cited passages (AI-assisted check)", a["answers_supported"], b["answers_supported"]),
             ("Unanswerable questions declined", a["refused_correctly"], b["refused_correctly"]),
             ("Answerable questions wrongly declined", a["refused_wrongly"], b["refused_wrongly"]),
             ("Median retrieval time", ms(a["retrieval_ms_median"]), ms(b["retrieval_ms_median"])),
             ("Retrieval time range", *(f"{ms(x['retrieval_ms_min'])} to {ms(x['retrieval_ms_max'])}" for x in (a, b))),
             ("Median generation time", *(f"{x['generation_s_median']:.2f} s" for x in (a, b)))]
    lines = ["# Evaluation results", "", "Generated by `score.py` from the saved raw results.", "",
             f"| Measure | {NAMES['A']} | {NAMES['B']} |", "|---|---|---|", *(f"| {m} | {x} | {y} |" for m, x, y in table), "",
             "Hit and MRR figures use the 10 answerable questions. With so few, one question changes a hit rate by 10 points.", "",
             "## Per question", "", "Rank of the first relevant passage in the top 5 (section / evidence), and the answer check.", "",
             "| Question | Type | A rank | B rank | A answer | B answer |", "|---|---|---|---|---|---|"]
    by = {(x["system"], x["id"]): x for x in rows}

    def rank(x):
        return f"{x['section_rank'] or '-'} / {x['evidence_rank'] or '-'}" if x["answerable"] else "n/a"

    def verdict(x):
        if x["correct"] is None:
            return "not checked"
        return ("correct" if x["correct"] else "incorrect") + ("" if x["supported"] else ", not fully supported")

    for q in questions:
        x, y = by["A", q["id"]], by["B", q["id"]]
        lines.append(f"| {q['id']}: {q['question']} | {q['type']} | {rank(x)} | {rank(y)} | {verdict(x)} | {verdict(y)} |")
    if checks:
        lines += ["", "## Answer-check notes", ""]
        lines += [f"- **{x['id']}, {x['system']}:** {x['note']}" for x in sorted(rows, key=lambda x: (x["id"], x["system"])) if x["note"]]
    (HERE / "SUMMARY.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
