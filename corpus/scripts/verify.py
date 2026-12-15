"""Check the corpus: page count, hashes, no text lost in cleaning or chunking, valid anchors, token limit."""
import hashlib, json, re
from collections import Counter, defaultdict
from pathlib import Path
from bs4 import BeautifulSoup
R = Path(__file__).resolve().parent.parent
load = lambda f: [json.loads(x) for x in (R / f).open(encoding="utf-8")]
words = lambda t: Counter(re.findall(r"\w+", t))
man, blocks, chunks = json.loads((R / "manifest.json").read_text(encoding="utf-8")), load("blocks.jsonl"), load("chunks.jsonl")
by_b, by_c = defaultdict(list), defaultdict(list)
for b in blocks: by_b[b["page"]].append(b)
for c in chunks: by_c[c["page"]].append(c)
bad = 0
for m in man:
    raw, clean = (R / m["raw_file"]).read_bytes(), (R / m["clean_file"]).read_bytes()
    ok = hashlib.sha256(raw).hexdigest() == m["raw_sha256"] and hashlib.sha256(clean).hexdigest() == m["clean_sha256"] and len(clean) > 0
    soup = BeautifulSoup(raw, "html.parser"); d = soup.find("div", role="main")
    ids = {x["id"] for x in d.find_all(id=True)}
    for x in d.select("a.headerlink, script, style, img, object, svg, nav"): x.decompose()
    bt = words("\n".join(b["text"] for b in by_b[m["page"]]))
    # get_text() can glue neighbouring blocks together ("statement" + "The"), so ignore words that
    # appear once the blocks are joined without spaces.
    joined = re.sub(r"\s+", "", "".join(b["text"] for b in by_b[m["page"]]))
    lost_clean = Counter({w: n for w, n in (words(d.get_text()) - bt).items() if w not in joined})
    lost_chunk = bt - words("\n".join(c["text"] for c in by_c[m["page"]]))
    bad_ids = {s for c in by_c[m["page"]] for s in c["sections"]} - ids
    if not ok or lost_clean or lost_chunk or bad_ids:
        bad += 1; print(m["page"], "hash ok:", ok, "| lost in clean:", dict(lost_clean.most_common(8)), "| lost in chunks:", dict(lost_chunk.most_common(8)), "| bad anchors:", list(bad_ids)[:5])
over = [c["id"] for c in chunks if c["tokens"] > 512]
assert len({c["id"] for c in chunks}) == len(chunks)
print(f"{len(man)} pages, {len(chunks)} chunks, {len(over)} over 512 tokens, {bad} pages with problems")
raise SystemExit(bool(bad or over or len(man) != 30))
