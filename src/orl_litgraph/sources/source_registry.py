"""Реестр источников: таблица имён → метаданные."""

from __future__ import annotations

SOURCES = {
    "pubmed": {
        "label": "PubMed (NCBI E-utilities)",
        "kind": "remote_api",
    },
    "pmc": {
        "label": "PMC Open Access Subset",
        "kind": "remote_api",
    },
    "elibrary": {
        "label": "eLibrary (локальный импорт)",
        "kind": "local_import_only",
    },
    "manual_pdf": {
        "label": "Ручные PDF",
        "kind": "local_import_only",
    },
}
