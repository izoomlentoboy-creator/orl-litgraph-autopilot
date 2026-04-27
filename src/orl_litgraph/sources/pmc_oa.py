"""Клиент PMC Open Access. Использует efetch через NCBI E-utilities."""

from __future__ import annotations

import logging

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from orl_litgraph.config import Settings
from orl_litgraph.parsing.xml_parser import parse_pmc_xml
from orl_litgraph.utils.rate_limit import RateLimiter

log = logging.getLogger(__name__)

EFETCH_URL = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/efetch.fcgi"

OPEN_LICENSE_KEYWORDS = ("creativecommons", "by", "by-nc", "by-sa", "cc0", "open access")


class PMCClient:
    def __init__(self, settings: Settings, transport: httpx.BaseTransport | None = None) -> None:
        self.settings = settings
        self.cfg = settings.pmc
        self.pubmed_cfg = settings.pubmed
        rps = 2.0 if not self.pubmed_cfg.api_key else 8.0
        self.rate_limiter = RateLimiter(rps)
        self._client = httpx.Client(timeout=self.pubmed_cfg.timeout_sec, transport=transport)

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> PMCClient:
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        self.close()

    def _common_params(self) -> dict[str, str]:
        params: dict[str, str] = {"tool": self.pubmed_cfg.tool}
        if self.pubmed_cfg.email:
            params["email"] = self.pubmed_cfg.email
        if self.pubmed_cfg.api_key:
            params["api_key"] = self.pubmed_cfg.api_key
        return params

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(min=1, max=10),
        retry=retry_if_exception_type((httpx.HTTPError,)),
        reraise=True,
    )
    def _request(self, url: str, params: dict[str, str]) -> httpx.Response:
        self.rate_limiter.wait()
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp

    def fetch_full_text(self, pmcid: str) -> tuple[str | None, str | None]:
        """Возвращает (full_text, license)."""
        clean = pmcid.upper().replace("PMC", "")
        params = self._common_params()
        params.update({
            "db": "pmc",
            "id": clean,
            "retmode": "xml",
        })
        try:
            resp = self._request(EFETCH_URL, params)
        except httpx.HTTPError as exc:
            log.warning("PMC efetch failed for %s: %s", pmcid, exc)
            return None, None
        return parse_pmc_xml(resp.content)

    def is_license_safe(self, license_text: str | None) -> bool:
        if not license_text:
            return False
        s = license_text.lower()
        return any(k in s for k in OPEN_LICENSE_KEYWORDS)
