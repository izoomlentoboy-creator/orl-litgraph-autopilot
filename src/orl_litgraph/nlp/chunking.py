"""Нарезка текста на чанки."""

from __future__ import annotations

from orl_litgraph.models.paper import Paper, PaperChunk
from orl_litgraph.parsing.section_splitter import split_sections
from orl_litgraph.utils.text import collapse_whitespace, estimate_tokens, split_sentences


def chunk_text(
    text: str,
    section: str | None = None,
    max_chars: int = 1500,
    overlap_chars: int = 150,
) -> list[tuple[str, str | None]]:
    """Возвращает список (chunk_text, section)."""
    if not text:
        return []
    text = collapse_whitespace(text)
    if len(text) <= max_chars:
        return [(text, section)]

    sentences = split_sentences(text)
    chunks: list[tuple[str, str | None]] = []
    buf: list[str] = []
    buf_len = 0
    for sent in sentences:
        sent = sent.strip()
        if not sent:
            continue
        if buf_len + len(sent) + 1 > max_chars and buf:
            chunks.append((" ".join(buf).strip(), section))
            # overlap: оставляем хвост от предыдущего чанка
            if overlap_chars > 0:
                tail = " ".join(buf)[-overlap_chars:]
                buf = [tail]
                buf_len = len(tail)
            else:
                buf = []
                buf_len = 0
        buf.append(sent)
        buf_len += len(sent) + 1
    if buf:
        chunks.append((" ".join(buf).strip(), section))
    return chunks


def chunk_paper(paper: Paper, full_text: str | None = None,
                max_chars: int = 1500, overlap_chars: int = 150) -> list[PaperChunk]:
    chunks: list[PaperChunk] = []
    pieces: list[tuple[str, str | None]] = []
    if paper.title:
        pieces.append((paper.title, "title"))
    if paper.abstract:
        pieces.append((paper.abstract, "abstract"))
    if full_text:
        sections = split_sections(full_text)
        if sections:
            for section_name, body in sections:
                pieces.extend(chunk_text(body, section=section_name,
                                         max_chars=max_chars, overlap_chars=overlap_chars))
        else:
            pieces.extend(chunk_text(full_text, section="body",
                                     max_chars=max_chars, overlap_chars=overlap_chars))
    elif paper.abstract:
        pieces.extend(chunk_text(paper.abstract, section="abstract",
                                 max_chars=max_chars, overlap_chars=overlap_chars))

    seen: set[str] = set()
    idx = 0
    for txt, section in pieces:
        txt = txt.strip()
        if not txt or txt in seen:
            continue
        seen.add(txt)
        chunks.append(
            PaperChunk(
                paper_id=paper.id or 0,
                chunk_index=idx,
                section=section,
                text=txt,
                token_count=estimate_tokens(txt),
                char_count=len(txt),
            )
        )
        idx += 1
    return chunks
