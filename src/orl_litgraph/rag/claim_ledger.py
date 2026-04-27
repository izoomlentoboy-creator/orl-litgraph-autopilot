"""Claim Ledger: связь утверждение → источники."""

from __future__ import annotations

from dataclasses import dataclass, field

from orl_litgraph.models.claim import Claim, ClaimSource, ClaimStatus


@dataclass
class LedgerEntry:
    claim: Claim
    sources: list[ClaimSource] = field(default_factory=list)


class ClaimLedger:
    """In-memory ledger, который потом сохраняется в БД."""

    def __init__(self) -> None:
        self.entries: list[LedgerEntry] = []

    def add(self, claim_text: str, paper_ids: list[int],
            chunk_ids: list[int] | None = None,
            uncertain: bool = False, claim_type: str = "general") -> LedgerEntry:
        unique_papers = list(dict.fromkeys(paper_ids))
        n = len(unique_papers)
        if n == 0:
            status = ClaimStatus.INSUFFICIENT_EVIDENCE
            strength = 0.0
        elif n == 1:
            status = ClaimStatus.WEAKLY_SUPPORTED if not uncertain else ClaimStatus.HYPOTHESIS
            strength = 0.3 if not uncertain else 0.2
        elif n < 3:
            status = ClaimStatus.WEAKLY_SUPPORTED if not uncertain else ClaimStatus.HYPOTHESIS
            strength = 0.5
        else:
            status = ClaimStatus.SUPPORTED if not uncertain else ClaimStatus.WEAKLY_SUPPORTED
            strength = min(1.0, 0.5 + 0.1 * (n - 3))

        claim = Claim(
            claim_text=claim_text,
            claim_type=claim_type,
            status=status,
            evidence_strength=strength,
        )
        entry = LedgerEntry(claim=claim)
        chunks = chunk_ids or [None] * len(unique_papers)
        for i, pid in enumerate(unique_papers):
            chunk_id = chunks[i] if i < len(chunks) else None
            entry.sources.append(ClaimSource(
                claim_id=0,
                paper_id=int(pid),
                chunk_id=int(chunk_id) if chunk_id else None,
                support_type="supports",
                confidence=strength,
            ))
        self.entries.append(entry)
        return entry

    def add_unsupported(self, claim_text: str, claim_type: str = "general") -> LedgerEntry:
        claim = Claim(
            claim_text=claim_text,
            claim_type=claim_type,
            status=ClaimStatus.INSUFFICIENT_EVIDENCE,
            evidence_strength=0.0,
        )
        entry = LedgerEntry(claim=claim)
        self.entries.append(entry)
        return entry

    def summary(self) -> dict:
        out = {
            "total": len(self.entries),
            "supported": 0,
            "weakly_supported": 0,
            "hypothesis": 0,
            "insufficient_evidence": 0,
            "needs_manual_review": 0,
        }
        for e in self.entries:
            out[e.claim.status.value] = out.get(e.claim.status.value, 0) + 1
        return out
