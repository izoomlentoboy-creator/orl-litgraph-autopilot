from __future__ import annotations

from orl_litgraph.models.claim import ClaimStatus
from orl_litgraph.rag.claim_ledger import ClaimLedger


def test_unsupported_claim():
    ledger = ClaimLedger()
    entry = ledger.add_unsupported("Это утверждение без источников.")
    assert entry.claim.status == ClaimStatus.INSUFFICIENT_EVIDENCE
    assert entry.sources == []


def test_single_source_claim_is_weak():
    ledger = ClaimLedger()
    entry = ledger.add("CRS лечится биологиками", paper_ids=[1])
    assert entry.claim.status == ClaimStatus.WEAKLY_SUPPORTED


def test_uncertain_marker_pushes_to_hypothesis():
    ledger = ClaimLedger()
    entry = ledger.add("X may improve Y", paper_ids=[1, 2], uncertain=True)
    assert entry.claim.status in (ClaimStatus.HYPOTHESIS, ClaimStatus.WEAKLY_SUPPORTED)


def test_many_sources_strong_support():
    ledger = ClaimLedger()
    entry = ledger.add("CRS чаще встречается у взрослых",
                       paper_ids=[1, 2, 3, 4, 5])
    assert entry.claim.status == ClaimStatus.SUPPORTED
    assert entry.claim.evidence_strength >= 0.5
    assert len(entry.sources) == 5


def test_summary_counts():
    ledger = ClaimLedger()
    ledger.add("ok", paper_ids=[1, 2, 3, 4])
    ledger.add_unsupported("nope")
    summary = ledger.summary()
    assert summary["total"] == 2
    assert summary["insufficient_evidence"] == 1
    assert summary["supported"] == 1
