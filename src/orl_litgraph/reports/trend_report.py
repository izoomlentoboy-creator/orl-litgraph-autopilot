"""Trend report: рост числа публикаций, развивающиеся темы."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from orl_litgraph.models.paper import Paper
from orl_litgraph.nlp.trend_detection import detect_emerging_topics, papers_per_year


def generate_trend_report(
    out_dir: Path,
    papers: list[Paper],
    min_sources: int = 8,
) -> Path | None:
    if len(papers) < min_sources:
        return None
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = out_dir / f"trends_{date_str}.md"

    by_year = papers_per_year(papers)
    emerging = detect_emerging_topics(papers)

    lines: list[str] = [f"# Trend report — {date_str}\n"]
    lines.append(f"- Всего публикаций: {len(papers)}\n")

    lines.append("## Публикации по годам")
    if by_year:
        for y, c in by_year.items():
            lines.append(f"- {y}: {c}")
    else:
        lines.append("Данных недостаточно.")

    lines.append("\n## Развивающиеся темы")
    if emerging:
        lines.append("| keyword | recent | older | growth |")
        lines.append("|---|---|---|---|")
        for e in emerging[:20]:
            lines.append(
                f"| {e['keyword']} | {e['recent_count']} | {e['older_count']} | {e['growth_ratio']} |"
            )
    else:
        lines.append("Данных недостаточно для определения трендов.")

    lines.append("\n> Черновик. Требует экспертной проверки врачом/исследователем.")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
