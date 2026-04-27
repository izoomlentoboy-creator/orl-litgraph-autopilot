"""Парсер PubMed/PMC XML."""

from __future__ import annotations

from pathlib import Path

from lxml import etree

from orl_litgraph.models.paper import Paper
from orl_litgraph.utils.dates import parse_pubmed_date, parse_year
from orl_litgraph.utils.hashing import title_hash
from orl_litgraph.utils.ids import normalize_doi, normalize_pmcid, normalize_pmid


def _text_or_none(node) -> str | None:
    if node is None:
        return None
    text = "".join(node.itertext()).strip()
    return text or None


def parse_pubmed_xml(xml_bytes: bytes | str) -> list[Paper]:
    """Парсит efetch XML (PubmedArticleSet)."""
    if isinstance(xml_bytes, str):
        xml_bytes = xml_bytes.encode("utf-8")
    if not xml_bytes or not xml_bytes.strip():
        return []
    parser = etree.XMLParser(recover=True)
    try:
        root = etree.fromstring(xml_bytes, parser=parser)
    except etree.XMLSyntaxError:
        return []
    if root is None:
        return []

    papers: list[Paper] = []
    for article in root.iter("PubmedArticle"):
        pmid_node = article.find(".//MedlineCitation/PMID")
        pmid = normalize_pmid(_text_or_none(pmid_node))

        title_node = article.find(".//Article/ArticleTitle")
        title = _text_or_none(title_node)
        if not title:
            continue

        abstract_parts: list[str] = []
        for ab in article.findall(".//Abstract/AbstractText"):
            label = ab.get("Label")
            txt = "".join(ab.itertext()).strip()
            if not txt:
                continue
            if label:
                abstract_parts.append(f"{label}: {txt}")
            else:
                abstract_parts.append(txt)
        abstract = "\n".join(abstract_parts) or None

        journal_node = article.find(".//Journal/Title")
        if journal_node is None:
            journal_node = article.find(".//Journal/ISOAbbreviation")
        journal = _text_or_none(journal_node)

        # Дата
        pub_date_parts: dict[str, str | None] = {}
        pdn = article.find(".//Article/Journal/JournalIssue/PubDate")
        if pdn is not None:
            for tag in ("Year", "Month", "Day"):
                el = pdn.find(tag)
                if el is not None and el.text:
                    pub_date_parts[tag] = el.text
            if "Year" not in pub_date_parts:
                medline = pdn.find("MedlineDate")
                if medline is not None and medline.text:
                    yr = parse_year(medline.text)
                    if yr:
                        pub_date_parts["Year"] = str(yr)
        publication_date = parse_pubmed_date(pub_date_parts) if pub_date_parts else None
        year = parse_year(publication_date) or parse_year(pub_date_parts.get("Year"))

        # Авторы
        authors: list[str] = []
        for au in article.findall(".//AuthorList/Author"):
            last = _text_or_none(au.find("LastName")) or ""
            initials = _text_or_none(au.find("Initials")) or ""
            collective = _text_or_none(au.find("CollectiveName"))
            if collective:
                authors.append(collective)
            elif last:
                authors.append(f"{last} {initials}".strip())

        # MeSH
        mesh_terms: list[str] = []
        for mh in article.findall(".//MeshHeadingList/MeshHeading/DescriptorName"):
            t = _text_or_none(mh)
            if t:
                mesh_terms.append(t)

        # Keywords
        keywords: list[str] = []
        for kw in article.findall(".//KeywordList/Keyword"):
            t = _text_or_none(kw)
            if t:
                keywords.append(t)

        # ID
        doi = None
        pmcid = None
        for aid in article.findall(".//ArticleIdList/ArticleId"):
            id_type = aid.get("IdType")
            if id_type == "doi":
                doi = normalize_doi(_text_or_none(aid)) or doi
            elif id_type == "pmc":
                pmcid = normalize_pmcid(_text_or_none(aid)) or pmcid
            elif id_type == "pubmed" and not pmid:
                pmid = normalize_pmid(_text_or_none(aid))

        language = _text_or_none(article.find(".//Article/Language"))

        url = None
        if pmid:
            url = f"https://pubmed.ncbi.nlm.nih.gov/{pmid}/"

        paper = Paper(
            source="pubmed",
            pmid=pmid,
            pmcid=pmcid,
            doi=doi,
            title=title,
            abstract=abstract,
            language=language,
            journal=journal,
            publication_date=publication_date,
            year=year,
            authors=authors,
            mesh_terms=mesh_terms,
            keywords=keywords,
            url=url,
            title_hash=title_hash(title),
        )
        papers.append(paper)
    return papers


def parse_pmc_xml(xml_bytes: bytes | str) -> tuple[str | None, str | None]:
    """Возвращает (full_text, license) из PMC fulltext XML."""
    if isinstance(xml_bytes, str):
        xml_bytes = xml_bytes.encode("utf-8")
    if not xml_bytes or not xml_bytes.strip():
        return None, None
    parser = etree.XMLParser(recover=True)
    try:
        root = etree.fromstring(xml_bytes, parser=parser)
    except etree.XMLSyntaxError:
        return None, None
    if root is None:
        return None, None

    license_text: str | None = None
    license_node = root.find(".//permissions/license")
    if license_node is not None:
        license_text = license_node.get("{http://www.w3.org/1999/xlink}href") or "".join(
            license_node.itertext()
        ).strip()

    body = root.find(".//body")
    if body is None:
        # Иногда тело в article
        body = root

    parts: list[str] = []
    for sec in body.iter("sec"):
        title_el = sec.find("title")
        if title_el is not None and title_el.text:
            parts.append(f"\n## {title_el.text.strip()}\n")
        for p in sec.findall(".//p"):
            txt = "".join(p.itertext()).strip()
            if txt:
                parts.append(txt)
    if not parts:
        for p in body.findall(".//p"):
            txt = "".join(p.itertext()).strip()
            if txt:
                parts.append(txt)
    full_text = "\n\n".join(parts).strip() or None
    return full_text, license_text


def parse_pubmed_xml_file(path: Path) -> list[Paper]:
    return parse_pubmed_xml(Path(path).read_bytes())
