"""Allowlisted local Windows actions. No shell or caller-provided commands."""
from __future__ import annotations

import platform
import subprocess
import webbrowser
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

APP_ALLOWLIST = {"notepad": ("notepad.exe",), "calculator": ("calc.exe",), "explorer": ("explorer.exe",)}


def launch_app(alias: str) -> dict:
    if platform.system() != "Windows":
        raise RuntimeError("Application launch is supported only on Windows.")
    if alias == "chatgpt":
        if not webbrowser.open("https://chatgpt.com/", new=2):
            raise RuntimeError("ChatGPT could not be opened in the default browser.")
        return {"alias": alias, "started": True, "detail": "Opened ChatGPT in the default browser."}
    if alias == "browser":
        if not webbrowser.open("about:blank", new=2):
            raise RuntimeError("Default browser could not be opened.")
        return {"alias": alias, "started": True, "detail": "Opened default browser."}
    command = APP_ALLOWLIST.get(alias)
    if command is None:
        raise ValueError("Unsupported application alias.")
    subprocess.Popen(list(command), shell=False, close_fds=True)
    return {"alias": alias, "started": True, "detail": f"Started {alias}."}


def capture_screenshot(output_dir: Path) -> dict:
    if platform.system() != "Windows":
        raise RuntimeError("Screenshot capture is supported only on Windows.")
    from mss import mss
    from mss.tools import to_png

    output_dir.mkdir(parents=True, exist_ok=True)
    with mss() as capture:
        monitor = capture.monitors[1]
        shot = capture.grab(monitor)
        width, height = shot.size

    filename = f"screen-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid4().hex[:8]}.png"
    destination = output_dir / filename
    destination.write_bytes(to_png(shot.rgb, shot.size))
    return {
        "filename": filename,
        "width": width,
        "height": height,
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "local_path": str(destination),
    }
