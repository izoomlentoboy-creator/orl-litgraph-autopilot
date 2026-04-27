"""Простое выявление трендов: сравнение долей тем по годам."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable


def papers_per_year(papers: Iterable) -> dict[int, int]:
    out: dict[int, int] = defaultdict(int)
    for p in papers:
        if getattr(p, "year", None):
            out[int(p.year)] += 1
    return dict(sorted(out.items()))


def keywords_per_year(papers: Iterable, top_n: int = 20) -> dict[int, list[tuple[str, int]]]:
    by_year: dict[int, Counter] = defaultdict(Counter)
    for p in papers:
        year = getattr(p, "year", None)
        if not year:
            continue
        keywords = getattr(p, "keywords", None) or []
        mesh = getattr(p, "mesh_terms", None) or []
        for kw in list(keywords) + list(mesh):
            kw = (kw or "").strip().lower()
            if not kw:
                continue
            by_year[int(year)][kw] += 1
    return {year: counter.most_common(top_n) for year, counter in sorted(by_year.items())}


def detect_emerging_topics(
    papers: Iterable,
    last_n_years: int = 3,
    min_count_recent: int = 3,
    min_growth: float = 1.5,
) -> list[dict]:
    by_year = keywords_per_year(papers, top_n=200)
    if not by_year:
        return []
    years = sorted(by_year.keys())
    if len(years) < 2:
        return []
    recent_years = years[-last_n_years:]
    older_years = years[:-last_n_years] or years[:1]

    recent: Counter = Counter()
    older: Counter = Counter()
    for y in recent_years:
        for kw, c in by_year[y]:
            recent[kw] += c
    for y in older_years:
        for kw, c in by_year[y]:
            older[kw] += c

    emerging = []
    for kw, c_recent in recent.most_common():
        if c_recent < min_count_recent:
            continue
        c_old = older.get(kw, 0)
        # growth: чем больше recent относительно older, тем выше
        ratio = (c_recent / max(1, c_old))
        if ratio >= min_growth:
            emerging.append({
                "keyword": kw,
                "recent_count": int(c_recent),
                "older_count": int(c_old),
                "growth_ratio": round(ratio, 2),
            })
    emerging.sort(key=lambda x: (-x["growth_ratio"], -x["recent_count"]))
    return emerging[:30]


def detect_gaps(
    papers_pubmed: Iterable,
    papers_elibrary: Iterable,
    top_n: int = 30,
) -> dict[str, list[tuple[str, int]]]:
    """Сравнивает темы PubMed/PMC и eLibrary."""
    pm = Counter()
    el = Counter()

    def feed(target: Counter, papers):
        for p in papers:
            for kw in (p.keywords or []):
                kw_norm = (kw or "").strip().lower()
                if kw_norm:
                    target[kw_norm] += 1
            for kw in (p.mesh_terms or []):
                kw_norm = (kw or "").strip().lower()
                if kw_norm:
                    target[kw_norm] += 1

    feed(pm, papers_pubmed)
    feed(el, papers_elibrary)
    only_pm = [(k, c) for k, c in pm.most_common() if k not in el][:top_n]
    only_el = [(k, c) for k, c in el.most_common() if k not in pm][:top_n]
    overlap = [(k, c) for k, c in pm.most_common() if k in el][:top_n]
    return {
        "pubmed_only": only_pm,
        "elibrary_only": only_el,
        "overlap": overlap,
    }
