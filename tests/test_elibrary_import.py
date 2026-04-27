from __future__ import annotations

from pathlib import Path

from orl_litgraph.parsing.bibtex_parser import parse_bibtex_file
from orl_litgraph.parsing.csv_parser import parse_csv_file
from orl_litgraph.parsing.ris_parser import parse_ris_file
from orl_litgraph.sources.elibrary_import import import_elibrary_inbox


def test_parse_ris(fixtures_dir):
    papers = parse_ris_file(fixtures_dir / "sample.ris")
    assert len(papers) == 2
    titles = [p.title for p in papers]
    assert any("риносинусит" in t.lower() for t in titles)
    assert papers[0].doi and papers[0].doi.startswith("10.")
    assert papers[0].keywords


def test_parse_bibtex(fixtures_dir):
    papers = parse_bibtex_file(fixtures_dir / "sample.bib")
    assert len(papers) == 2
    assert any("rhinosinusitis" in p.title.lower() for p in papers)
    assert papers[0].authors


def test_parse_csv(fixtures_dir):
    papers = parse_csv_file(fixtures_dir / "sample.csv")
    assert len(papers) == 2
    assert papers[0].year in (2024, 2023)
    assert papers[0].keywords


def test_import_elibrary_inbox(tmp_path: Path, fixtures_dir):
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    for name in ("sample.ris", "sample.bib", "sample.csv", "sample.txt"):
        (inbox / name).write_bytes((fixtures_dir / name).read_bytes())

    items = import_elibrary_inbox(inbox)
    titles = {p.title for p, _ in items}
    # Должно быть как минимум по одной записи из каждого формата
    assert any("риносинусит" in t.lower() for t in titles)
    assert any("rhinosinusitis" in t.lower() for t in titles)
    assert any("voice" in t.lower() for t in titles)
    # txt дал хотя бы один paper
    assert any("sample" in t.lower() for t in titles)
