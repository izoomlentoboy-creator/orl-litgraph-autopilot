"""Weekly report: сводка по последним 7 дням."""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

from orl_litgraph.models.paper import Paper


def generate_weekly_report(
    out_dir: Path,
    papers: list[Paper],
    days: int = 7,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = out_dir / f"weekly_{date_str}.md"

    cutoff = datetime.now().date() - timedelta(days=days)
    recent = [
        p for p in papers
        if p.publication_date and p.publication_date >= cutoff.isoformat()
    ]

    sources = Counter(p.source for p in papers)
    journals = Counter((p.journal or "—") for p in papers)
    years = Counter(p.year for p in papers if p.year)

    lines: list[str] = [f"# Weekly report — {date_str}\n"]
    lines.append(f"- Всего публикаций в локальной базе: {len(papers)}")
    lines.append(f"- За последние {days} дней (по publication_date): {len(recent)}\n")

    lines.append("## По источникам")
    for s, c in sources.most_common():
        lines.append(f"- {s}: {c}")

    lines.append("\n## Топ-10 журналов")
    for j, c in journals.most_common(10):
        lines.append(f"- {j}: {c}")

    lines.append("\n## По годам (топ-10)")
    for y, c in years.most_common(10):
        lines.append(f"- {y}: {c}")

    if recent:
        lines.append("\n## Свежие публикации")
        for p in recent[:30]:
            ref = (f"PMID:{p.pmid}" if p.pmid else
                   f"PMCID:{p.pmcid}" if p.pmcid else
                   f"DOI:{p.doi}" if p.doi else f"local:{p.id}")
            lines.append(f"- **{p.title}** ({p.year or '—'}, {p.source}; {ref})")

    lines.append("\n> Черновик. Требует экспертной проверки врачом/исследователем.")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
