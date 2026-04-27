"""Клиент NCBI E-utilities (PubMed). Только официальный API, с rate limit и retry."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from orl_litgraph.config import Settings
from orl_litgraph.models.paper import Paper
from orl_litgraph.parsing.xml_parser import parse_pubmed_xml
from orl_litgraph.utils.rate_limit import RateLimiter

log = logging.getLogger(__name__)

ESEARCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"
ESUMMARY_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"


class PubMedClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self.settings = settings
        self.cfg = settings.pubmed
        rps_default = self.cfg.max_requests_per_second_without_key
        if self.cfg.api_key:
            rps_default = self.cfg.max_requests_per_second_with_key
        # Принудительно держим консервативный лимит — 2 rps, если выше не разрешено
        rps = min(rps_default, 2.0 if not self.cfg.api_key else 8.0)
        self.rate_limiter = RateLimiter(rps)
        self._client = httpx.Client(timeout=self.cfg.timeout_sec, transport=transport)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PubMedClient:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _common_params(self) -> dict[str, str]:
        params: dict[str, str] = {"tool": self.cfg.tool}
        if self.cfg.email:
            params["email"] = self.cfg.email
        if self.cfg.api_key:
            params["api_key"] = self.cfg.api_key
        return params

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=retry_if_exception_type((httpx.HTTPError,)),
        reraise=True,
    )
    def _request(self, url: str, params: dict[str, Any]) -> httpx.Response:
        self.rate_limiter.wait()
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp

    def esearch(self, query: str, retmax: int | None = None, days_back: int | None = None) -> list[str]:
        if not self.cfg.email:
            log.warning(
                "NCBI email не задан. PubMed просит указывать email в каждом запросе. "
                "Установите NCBI_EMAIL в .env."
            )
        params = self._common_params()
        params.update({
            "db": "pubmed",
            "term": query,
            "retmax": str(retmax or self.cfg.retmax_per_query),
            "retmode": "json",
        })
        if days_back is None:
            days_back = self.cfg.days_back
        if days_back and days_back > 0:
            params["reldate"] = str(days_back)
            params["datetype"] = "pdat"
        resp = self._request(ESEARCH_URL, params)
        data = resp.json()
        ids = data.get("esearchresult", {}).get("idlist", []) or []
        return [str(i) for i in ids]

    def efetch_xml(self, pmids: list[str]) -> bytes:
        if not pmids:
            return b""
        params = self._common_params()
        params.update({
            "db": "pubmed",
            "id": ",".join(pmids),
            "retmode": "xml",
            "rettype": "abstract",
        })
        resp = self._request(EFETCH_URL, params)
        return resp.content

    def fetch_papers(self, pmids: list[str]) -> list[Paper]:
        if not pmids:
            return []
        # Бьём на батчи по 100
        out: list[Paper] = []
        batch_size = 100
        for i in range(0, len(pmids), batch_size):
            batch = pmids[i:i + batch_size]
            xml = self.efetch_xml(batch)
            if xml:
                out.extend(parse_pubmed_xml(xml))
        return out

    def search_and_fetch(self, query: str, retmax: int | None = None,
                         days_back: int | None = None) -> list[Paper]:
        ids = self.esearch(query=query, retmax=retmax, days_back=days_back)
        return self.fetch_papers(ids)
