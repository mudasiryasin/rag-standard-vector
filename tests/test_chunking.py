import pytest

from rag_standard.chunking import Chunker, sha256, to_jsonl
from rag_standard.config import ROOT, load_config
from rag_standard.embedding import is_downloaded
from rag_standard.pipeline import load_chunks, rebuild_chunks

CFG = {"target": 40, "overlap": 8, "piece": 30, "hard_max": 70, "new_section_min": 12, "new_entry_min": 20}


def words(text):
    return len(text.split())


def block(text, kind="text", anchor="intro", page="library/x"):
    return {"page": page, "kind": kind, "anchor": anchor, "path": ["X module", anchor], "text": text}


def sentences(n, word="alpha"):
    return " ".join(f"{word}{i} one two three four." for i in range(n))


@pytest.fixture
def chunker():
    return Chunker(CFG, words, "https://example.org/")


def test_short_page_is_one_chunk_with_metadata(chunker):
    [c] = chunker.chunk([block("# X module", "heading"), block("Some text here.")])
    assert c["id"] == "library/x#000"
    assert c["sections"] == ["intro"]
    assert c["url"] == "https://example.org/library/x.html#intro"
    assert c["text"].startswith("X module > intro\n\n")


def test_long_text_is_split_without_losing_words(chunker):
    text = sentences(40)
    chunks = chunker.chunk([block(text)])
    assert len(chunks) > 1
    assert all(c["tokens"] <= CFG["hard_max"] for c in chunks)
    joined = " ".join(c["text"] for c in chunks)
    assert all(w in joined for w in text.split())


def test_split_sections_overlap(chunker):
    first, second = chunker.chunk([block(sentences(14))])[:2]
    last_sentence = first["text"].split(". ")[-1]
    assert last_sentence in second["text"]


def test_new_section_starts_a_new_chunk(chunker):
    chunks = chunker.chunk([
        block(sentences(5, "a"), anchor="one"),
        block("## Two", "heading", anchor="two"), block(sentences(5, "b"), anchor="two")])
    assert [c["sections"] for c in chunks] == [["one"], ["two"]]
    assert "a0" not in chunks[1]["text"]


def test_chunk_never_ends_with_a_heading(chunker):
    blocks = []
    for i in range(6):
        blocks += [block(f"## H{i}", "heading", anchor=f"s{i}"), block(sentences(3, f"t{i}x"), anchor=f"s{i}")]
    for c in chunker.chunk(blocks):
        assert not c["text"].splitlines()[-1].startswith("#")


def test_split_code_keeps_fences(chunker):
    code = "\n".join(f"x{i} = {i}" for i in range(40))
    for c in chunker.chunk([block(code, "code")]):
        assert c["text"].count("```") % 2 == 0


def test_hard_limit_is_enforced():
    with pytest.raises(ValueError, match="over the limit"):
        Chunker({**CFG, "hard_max": 10}, words).chunk([block(sentences(5))])


def test_shipped_files_match_their_checksums():
    chunks, digest = load_chunks(load_config())
    assert len(chunks) == 874 and max(c["tokens"] for c in chunks) <= 512
    assert digest.startswith("9785e5d9")
    frozen = (ROOT / "eval/questions.sha256").read_text().split()[0]
    assert sha256((ROOT / "eval/questions.json").read_bytes()) == frozen
    assert frozen.startswith("216bf7c1")


@pytest.mark.model
def test_rechunking_the_corpus_gives_the_shipped_chunks():
    cfg = load_config()
    if not is_downloaded(cfg["embedding"]):
        pytest.skip("embedding model not downloaded")
    assert sha256(to_jsonl(rebuild_chunks(cfg))) == cfg["corpus"]["chunks_sha256"]
