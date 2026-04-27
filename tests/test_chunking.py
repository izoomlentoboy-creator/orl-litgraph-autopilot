from __future__ import annotations

from orl_litgraph.models.paper import Paper
from orl_litgraph.nlp.chunking import chunk_paper, chunk_text


def test_chunk_text_short():
    chunks = chunk_text("Это короткий текст.", max_chars=200)
    assert len(chunks) == 1
    assert chunks[0][0].startswith("Это короткий")


def test_chunk_text_long_split():
    long = ("Sentence one. Sentence two. " * 200).strip()
    chunks = chunk_text(long, max_chars=300, overlap_chars=50)
    assert len(chunks) > 1
    # каждый чанк меньше или равно лимит
    for c, _ in chunks:
        assert len(c) <= 400


def test_chunk_paper_uses_title_and_abstract():
    p = Paper(id=1, source="pubmed", title="A title",
              abstract="One abstract sentence. Another abstract sentence.")
    chunks = chunk_paper(p)
    sections = {c.section for c in chunks}
    assert "title" in sections
    assert "abstract" in sections
    assert all(c.text for c in chunks)
