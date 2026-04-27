"""Генерация LaunchAgent plist для macOS launchd."""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

LABEL = "com.orl-litgraph.daily"


def plist_path() -> Path:
    return Path.home() / "Library" / "LaunchAgents" / f"{LABEL}.plist"


def render_plist(project_root: Path, hour: int = 3, minute: int = 0,
                 python_path: str | None = None) -> str:
    if python_path is None:
        python_path = sys.executable
    log_dir = project_root / "logs"
    stdout = log_dir / "launchd.out.log"
    stderr = log_dir / "launchd.err.log"
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>{LABEL}</string>
    <key>ProgramArguments</key>
    <array>
        <string>{python_path}</string>
        <string>-m</string>
        <string>orl_litgraph</string>
        <string>run</string>
        <string>--once</string>
    </array>
    <key>WorkingDirectory</key>
    <string>{project_root}</string>
    <key>EnvironmentVariables</key>
    <dict>
        <key>PYTHONPATH</key>
        <string>{project_root}/src</string>
    </dict>
    <key>StartCalendarInterval</key>
    <dict>
        <key>Hour</key>
        <integer>{hour}</integer>
        <key>Minute</key>
        <integer>{minute}</integer>
    </dict>
    <key>RunAtLoad</key>
    <false/>
    <key>StandardOutPath</key>
    <string>{stdout}</string>
    <key>StandardErrorPath</key>
    <string>{stderr}</string>
</dict>
</plist>
"""


def install_launchd_job(project_root: Path, hour: int, minute: int = 0) -> Path:
    if platform.system() != "Darwin":
        raise RuntimeError("launchd доступен только на macOS. Используйте cron на других ОС.")
    p = plist_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(render_plist(project_root, hour=hour, minute=minute), encoding="utf-8")

    if shutil.which("launchctl"):
        # Сначала выгружаем (если уже стояло), потом загружаем
        subprocess.run(["launchctl", "unload", str(p)], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["launchctl", "load", str(p)], check=False)
    return p


def uninstall_launchd_job() -> bool:
    p = plist_path()
    if not p.exists():
        return False
    if platform.system() == "Darwin" and shutil.which("launchctl"):
        subprocess.run(["launchctl", "unload", str(p)], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        os.remove(p)
        return True
    except OSError:
        return False
