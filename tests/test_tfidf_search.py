from __future__ import annotations

from orl_litgraph.nlp.tfidf_search import TfidfSearchBackend


def test_tfidf_search_basic(tmp_path):
    backend = TfidfSearchBackend()
    items = [
        (1, 100, "abstract", "Chronic rhinosinusitis treated with biologics for nasal polyps."),
        (2, 101, "abstract", "Machine learning model for hearing loss screening in children."),
        (3, 102, "abstract", "Endoscopic sinus surgery outcomes review and complications."),
        (4, 103, "abstract", "Voice disorder detection with deep learning audio models."),
    ]
    backend.build(items)

    hits = backend.query("nasal polyps biologics", top_k=2)
    assert hits, "ожидаются хиты"
    assert hits[0].chunk_id == 1

    hits2 = backend.query("hearing loss children", top_k=2)
    assert hits2 and hits2[0].chunk_id == 2

    # save/load
    backend.save(tmp_path)
    loaded = TfidfSearchBackend()
    assert loaded.load(tmp_path)
    hits3 = loaded.query("voice deep learning", top_k=1)
    assert hits3 and hits3[0].chunk_id == 4


def test_tfidf_empty_index_query():
    backend = TfidfSearchBackend()
    backend.build([])
    assert backend.query("anything") == []
