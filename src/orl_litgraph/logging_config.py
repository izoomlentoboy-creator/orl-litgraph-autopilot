"""Конфигурация логирования."""

from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

_CONFIGURED = False


def configure_logging(logs_dir: Path | str, level: int = logging.INFO) -> None:
    global _CONFIGURED
    logs_path = Path(logs_dir)
    logs_path.mkdir(parents=True, exist_ok=True)

    root = logging.getLogger()
    root.setLevel(level)
    if _CONFIGURED:
        return

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    console = logging.StreamHandler()
    console.setLevel(level)
    console.setFormatter(formatter)
    root.addHandler(console)

    main_log = logs_path / "orl_litgraph.log"
    file_handler = logging.handlers.RotatingFileHandler(
        main_log, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)
    root.addHandler(file_handler)

    jobs_log = logs_path / "jobs.log"
    job_handler = logging.handlers.RotatingFileHandler(
        jobs_log, maxBytes=2_000_000, backupCount=3, encoding="utf-8"
    )
    job_handler.setFormatter(formatter)
    job_handler.addFilter(_JobsFilter())
    root.addHandler(job_handler)

    # Уменьшим шум от httpx/sentence_transformers
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)

    _CONFIGURED = True


class _JobsFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return record.name.startswith("orl_litgraph.automation") or record.name.startswith(
            "orl_litgraph.jobs"
        )


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
