"""Daily report: краткая сводка за прогон."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from orl_litgraph.models.paper import Paper


def generate_daily_report(
    out_dir: Path,
    papers_added: list[Paper],
    stats: dict,
) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = out_dir / f"daily_{date_str}.md"

    lines: list[str] = [f"# Daily report — {date_str}\n"]
    lines.append("## Статистика прогона")
    for k, v in stats.items():
        lines.append(f"- {k}: {v}")
    lines.append("")

    if papers_added:
        lines.append("## Новые публикации в локальной базе")
        for p in papers_added[:50]:
            ref = (
                f"PMID:{p.pmid}" if p.pmid
                else f"PMCID:{p.pmcid}" if p.pmcid
                else f"DOI:{p.doi}" if p.doi
                else f"local:{p.id}"
            )
            lines.append(f"- **{p.title}** ({p.year or '—'}, {p.source}; {ref})")
    else:
        lines.append("Новых публикаций нет.")

    lines.append("\n> Черновик. Требует экспертной проверки врачом/исследователем.")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
