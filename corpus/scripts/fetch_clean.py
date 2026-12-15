"""Fetch 30 pages of the frozen Python 3.13.18 docs and turn them into clean text blocks.

Outputs: raw/*.html, clean/*.md (readable), blocks.jsonl (input to chunk.py), manifest.json
"""
import hashlib, json, re, time, urllib.request
from pathlib import Path
from bs4 import BeautifulSoup, NavigableString, Tag, Comment

VERSION = "3.13.18"
BASE = f"https://docs.python.org/release/{VERSION}/"
PAGES = {
    "tutorial": "interpreter introduction controlflow datastructures modules inputoutput errors classes stdlib stdlib2 venv floatingpoint".split(),
    "howto": "argparse descriptor enum functional logging regex sorting unicode a-conceptual-overview-of-asyncio".split(),
    "library": "json csv pathlib contextlib dataclasses functools itertools collections concurrent.futures".split(),
}
ROOT = Path(__file__).resolve().parent.parent
BLOCK_TAGS = {"p", "div", "section", "dl", "ul", "ol", "table", "pre", "blockquote", "aside", "figure",
              "h1", "h2", "h3", "h4", "h5", "h6", "nav", "hr", "details"}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


class Cleaner:
    def __init__(self, slug):
        self.slug, self.blocks = slug, []

    def emit(self, kind, text, anchor, path):
        if text.strip():
            self.blocks.append({"page": self.slug, "kind": kind, "anchor": anchor, "path": path, "text": text})

    def walk(self, node, anchor, path, prefix=""):
        """Emit blocks in document order. `anchor` is the innermost section or API entry."""
        inline = []

        def flush():
            nonlocal prefix
            text = squash("".join(inline))
            inline.clear()
            if text:
                self.emit("text", prefix + text, anchor, path)
                prefix = ""

        for c in node.children:
            if isinstance(c, Comment):
                continue
            if isinstance(c, NavigableString) or (isinstance(c, Tag) and c.name not in BLOCK_TAGS):
                inline.append(c if isinstance(c, NavigableString) else c.get_text())
                continue
            flush()
            cls = c.get("class") or []
            if c.name == "section":
                head = c.find(re.compile("^h[1-6]$"), recursive=False)
                title = squash(head.get_text()) if head else c["id"]
                self.walk(c, c["id"], path + [title])
            elif re.fullmatch("h[1-6]", c.name):
                self.emit("heading", "#" * int(c.name[1]) + " " + squash(c.get_text()), anchor, path)
            elif c.name == "p":
                self.emit("text", prefix + squash(c.get_text()), anchor, path)
                prefix = ""
            elif c.name == "pre":
                self.emit("code", c.get_text().strip("\n"), anchor, path)
            elif c.name in ("ul", "ol"):
                for n, li in enumerate(c.find_all("li", recursive=False), int(c.get("start", 1))):
                    self.walk(li, anchor, path, "- " if c.name == "ul" else f"{n}. ")
            elif c.name == "dl":
                cur, cur_path = anchor, path
                for d in c.find_all(["dt", "dd"], recursive=False):
                    if d.name == "dt":
                        is_api = "sig" in (d.get("class") or [])
                        if is_api and d.get("id"):
                            cur, cur_path = d["id"], path + [d["id"]]
                        self.emit("sig" if is_api else "term", squash(d.get_text()), cur, cur_path)
                    else:
                        self.walk(d, cur, cur_path)
            elif c.name == "table":
                rows = [" | ".join(squash(x.get_text(" ")) for x in r.find_all(["th", "td"])) for r in c.find_all("tr")]
                self.emit("table", "\n".join(rows), anchor, path)
            elif c.name in ("nav", "hr") or "toctree-wrapper" in cls:
                continue
            else:
                self.walk(c, anchor, path, prefix)
                prefix = ""
        flush()


def render(b):
    return f"```\n{b['text']}\n```" if b["kind"] == "code" else b["text"]


def main():
    for d in ("raw", "clean"):
        (ROOT / d).mkdir(exist_ok=True)
    manifest, all_blocks = [], []
    for group, names in PAGES.items():
        for name in names:
            slug, url = f"{group}/{name}", f"{BASE}{group}/{name}.html"
            raw = ROOT / "raw" / f"{group}__{name}.html"
            if not raw.exists():
                req = urllib.request.Request(url, headers={"User-Agent": "docs-corpus-fetch/1.0"})
                raw.write_bytes(urllib.request.urlopen(req, timeout=60).read())
                time.sleep(1)
            html = raw.read_bytes()
            soup = BeautifulSoup(html, "html.parser")
            full_title = squash(soup.title.get_text())
            assert f"Python {VERSION} documentation" in full_title, (slug, full_title)
            main_div = soup.find("div", role="main")
            dropped = len(main_div.find_all(["img", "object", "svg"]))
            for x in main_div.select("a.headerlink, script, style, img, object, svg"):
                x.decompose()
            cl = Cleaner(slug)
            cl.walk(main_div, "", [])
            assert cl.blocks, slug
            md = "\n\n".join(render(b) for b in cl.blocks) + "\n"
            clean = ROOT / "clean" / f"{group}__{name}.md"
            clean.write_text(md, encoding="utf-8", newline="\n")
            all_blocks += cl.blocks
            manifest.append({
                "page": slug, "title": cl.blocks[0]["path"][0], "url": url, "version": VERSION,
                "licence": "PSF-2.0 (code examples also 0BSD)",
                "raw_file": f"raw/{raw.name}", "raw_bytes": len(html), "raw_sha256": sha(html),
                "clean_file": f"clean/{clean.name}", "clean_chars": len(md), "clean_sha256": sha(md.encode()),
                "sections": len({b["anchor"] for b in cl.blocks}), "images_dropped": dropped})
    (ROOT / "blocks.jsonl").write_text("".join(json.dumps(b, ensure_ascii=False) + "\n" for b in all_blocks), encoding="utf-8", newline="\n")
    (ROOT / "manifest.json").write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(len(manifest), "pages,", len(all_blocks), "blocks")


if __name__ == "__main__":
    main()
