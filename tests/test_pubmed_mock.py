from __future__ import annotations

from orl_litgraph.parsing.xml_parser import parse_pubmed_xml


def test_parse_pubmed_efetch(fixtures_dir):
    xml = (fixtures_dir / "pubmed_efetch.xml").read_bytes()
    papers = parse_pubmed_xml(xml)
    assert len(papers) == 2

    first = papers[0]
    assert first.pmid == "11111111"
    assert first.doi == "10.1234/test.crs.2024"
    assert first.pmcid == "PMC9999991"
    assert "rhinosinusitis" in first.title.lower()
    assert first.year == 2024
    assert "BACKGROUND" in (first.abstract or "")
    assert "Ivanov A" in first.authors[0]
    assert "Sinusitis" in first.mesh_terms
    assert first.url and "pubmed" in first.url

    second = papers[1]
    assert second.pmid == "22222222"
    assert second.year == 2023


def test_parse_pubmed_handles_empty():
    papers = parse_pubmed_xml(b"")
    assert papers == []
