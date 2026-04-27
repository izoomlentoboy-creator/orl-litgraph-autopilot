"""Высокоуровневая обёртка над launchd для CLI."""

from __future__ import annotations

import platform

from orl_litgraph.automation.launchd import (
    install_launchd_job,
    plist_path,
    uninstall_launchd_job,
)
from orl_litgraph.config import Settings


def install_schedule(settings: Settings) -> dict:
    if platform.system() != "Darwin":
        return {
            "ok": False,
            "platform": platform.system(),
            "error": "launchd доступен только на macOS. На Linux настройте cron вручную.",
        }
    hour = settings.automation.daily_run_hour
    path = install_launchd_job(settings.project_root, hour=hour, minute=0)
    return {"ok": True, "platform": "Darwin", "plist": str(path), "hour": hour}


def uninstall_schedule() -> dict:
    p = plist_path()
    existed = p.exists()
    removed = uninstall_launchd_job()
    return {"ok": removed or not existed, "plist_path": str(p), "existed": existed}
