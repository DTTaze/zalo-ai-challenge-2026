"""Persistent browser profile used by both interactive login and prediction."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


def browser_executable(channel: str) -> Path:
    if channel not in {"chrome", "msedge"}:
        raise ValueError(f"Unsupported browser channel: {channel}")
    if sys.platform == "win32":
        roots = [Path(os.environ.get(name, fallback)) for name, fallback in (
            ("PROGRAMFILES", r"C:\Program Files"),
            ("PROGRAMFILES(X86)", r"C:\Program Files (x86)"),
            ("LOCALAPPDATA", ""),
        )]
        suffix = (Path("Google/Chrome/Application/chrome.exe") if channel == "chrome"
                  else Path("Microsoft/Edge/Application/msedge.exe"))
        for root in roots:
            candidate = root / suffix
            if candidate.is_file():
                return candidate
    binary = shutil.which("google-chrome" if channel == "chrome" else "microsoft-edge")
    if binary:
        return Path(binary)
    raise FileNotFoundError(f"Could not find installed {channel}; choose another --browser-channel.")


@dataclass(frozen=True)
class BrowserProfile:
    path: Path
    channel: str

    def open_login(self, url: str) -> None:
        executable = browser_executable(self.channel)
        self.path.mkdir(parents=True, exist_ok=True)
        subprocess.Popen([str(executable), f"--user-data-dir={self.path.resolve()}", url])
