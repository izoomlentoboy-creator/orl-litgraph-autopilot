"""Построение графа знаний на NetworkX."""

from __future__ import annotations

import networkx as nx

from orl_litgraph.models.entities import KnowledgeEdge
from orl_litgraph.models.extraction import Extraction
from orl_litgraph.models.paper import Paper


def build_knowledge_graph(
    papers: list[Paper],
    extractions: dict[int, Extraction],
) -> tuple[nx.MultiDiGraph, list[KnowledgeEdge]]:
    g = nx.MultiDiGraph()
    edges: list[KnowledgeEdge] = []

    for paper in papers:
        if not paper.id:
            continue
        node_id = f"paper:{paper.id}"
        g.add_node(node_id, type="paper", title=paper.title, year=paper.year,
                   source=paper.source, pmid=paper.pmid, pmcid=paper.pmcid, doi=paper.doi)

        ext = extractions.get(paper.id)
        if ext:
            if ext.ent_subfield:
                sub = f"subfield:{ext.ent_subfield}"
                g.add_node(sub, type="subfield")
                g.add_edge(node_id, sub, relation="belongs_to_subfield")
                edges.append(KnowledgeEdge(
                    source_node=node_id, source_type="paper",
                    relation="belongs_to_subfield",
                    target_node=sub, target_type="subfield",
                    paper_id=paper.id, confidence=0.7,
                ))
            if ext.study_type:
                st = f"study_type:{ext.study_type}"
                g.add_node(st, type="study_type")
                g.add_edge(node_id, st, relation="study_type_is")
                edges.append(KnowledgeEdge(
                    source_node=node_id, source_type="paper",
                    relation="study_type_is",
                    target_node=st, target_type="study_type",
                    paper_id=paper.id, confidence=0.7,
                ))
            if ext.ai_method:
                for method in [m.strip() for m in ext.ai_method.split(",") if m.strip()]:
                    method_node = f"method:{method}"
                    g.add_node(method_node, type="method")
                    g.add_edge(node_id, method_node, relation="uses_method")
                    edges.append(KnowledgeEdge(
                        source_node=node_id, source_type="paper",
                        relation="uses_method",
                        target_node=method_node, target_type="method",
                        paper_id=paper.id, confidence=0.6,
                    ))

        for kw in (paper.keywords or [])[:10]:
            kw = kw.strip().lower()
            if not kw:
                continue
            kw_node = f"keyword:{kw}"
            g.add_node(kw_node, type="keyword")
            g.add_edge(node_id, kw_node, relation="has_keyword")
            edges.append(KnowledgeEdge(
                source_node=node_id, source_type="paper",
                relation="has_keyword",
                target_node=kw_node, target_type="keyword",
                paper_id=paper.id, confidence=0.5,
            ))

        for term in (paper.mesh_terms or [])[:10]:
            t = term.strip().lower()
            if not t:
                continue
            mesh_node = f"mesh:{t}"
            g.add_node(mesh_node, type="mesh")
            g.add_edge(node_id, mesh_node, relation="has_mesh")
            edges.append(KnowledgeEdge(
                source_node=node_id, source_type="paper",
                relation="has_mesh",
                target_node=mesh_node, target_type="mesh",
                paper_id=paper.id, confidence=0.5,
            ))

    return g, edges
