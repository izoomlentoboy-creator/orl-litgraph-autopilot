"""Экспорт графа в GraphML / JSON / Markdown."""

from __future__ import annotations

import json
from pathlib import Path

import networkx as nx


def export_graphml(graph: nx.MultiDiGraph, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    nx.write_graphml(graph, path, named_key_ids=True)
    return path


def export_json(graph: nx.MultiDiGraph, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    data = nx.node_link_data(graph)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def export_markdown_summary(graph: nx.MultiDiGraph, path: Path, top_n: int = 30) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = ["# Граф знаний — сводка\n"]
    lines.append(f"- Узлов: {graph.number_of_nodes()}")
    lines.append(f"- Рёбер: {graph.number_of_edges()}\n")

    by_type: dict[str, int] = {}
    for _, attrs in graph.nodes(data=True):
        t = str(attrs.get("type") or "unknown")
        by_type[t] = by_type.get(t, 0) + 1
    lines.append("## Узлы по типам")
    for t, c in sorted(by_type.items(), key=lambda kv: -kv[1]):
        lines.append(f"- {t}: {c}")
    lines.append("")

    degree_sorted = sorted(graph.degree, key=lambda x: -x[1])[:top_n]
    lines.append("## Самые связанные узлы")
    for node, deg in degree_sorted:
        attrs = graph.nodes[node]
        title = attrs.get("title") or node
        lines.append(f"- `{node}` (deg={deg}) — {title}")
    path.write_text("\n".join(lines), encoding="utf-8")
    return path
