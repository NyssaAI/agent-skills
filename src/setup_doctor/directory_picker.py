"""Responsibility: Native topmost OS folder picker dialog and headless directory listing fallback for the Local Web Console.
Public interface:
+-- list_local_directories(raw_path)
`-- pick_local_directory(initial_dir)
"""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys

_TK_PICKER_SNIPPET = """
import ctypes, json, sys
from pathlib import Path
try:
    if sys.platform == "win32":
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
except Exception:
    pass
try:
    import tkinter as tk
    from tkinter import filedialog
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    root.lift()
    root.focus_force()
    chosen = filedialog.askdirectory(
        parent=root,
        initialdir=sys.argv[1],
        mustexist=False,
        title="Select Directory",
    )
    root.destroy()
    norm = str(Path(chosen).resolve()) if chosen else ""
    print(json.dumps({"ok": True, "path": norm}))
except Exception as exc:
    print(json.dumps({"ok": False, "error": str(exc)}))
"""


def _resolve_start_dir(initial_dir: str | None) -> Path:
    if initial_dir and initial_dir.strip():
        candidate = Path(initial_dir.strip()).expanduser()
        if candidate.is_dir():
            return candidate.resolve()
        if candidate.parent.is_dir():
            return candidate.parent.resolve()
    return Path.home().resolve()


def pick_local_directory(initial_dir: str | None = None) -> dict[str, object]:
    """Open the native OS folder selection dialog on top of the browser and return the chosen path."""
    start = _resolve_start_dir(initial_dir)
    try:
        proc = subprocess.run(
            [sys.executable, "-c", _TK_PICKER_SNIPPET, str(start)],
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"passed": False, "cancelled": False, "path": None, "fallback_modal": True, "error": str(exc)}

    raw_out = proc.stdout.strip().splitlines()
    if not raw_out:
        return {"passed": False, "cancelled": False, "path": None, "fallback_modal": True, "error": "No picker output."}
    try:
        parsed: object = json.loads(raw_out[-1])
    except json.JSONDecodeError:
        return {"passed": False, "cancelled": False, "path": None, "fallback_modal": True, "error": "Invalid picker JSON."}
    if not isinstance(parsed, dict) or not parsed.get("ok"):
        err = str(parsed.get("error", "GUI unavailable")) if isinstance(parsed, dict) else "GUI unavailable"
        return {"passed": False, "cancelled": False, "path": None, "fallback_modal": True, "error": err}

    chosen_str = str(parsed.get("path") or "").strip()
    if not chosen_str:
        return {"passed": True, "cancelled": True, "path": None, "fallback_modal": False}
    return {"passed": True, "cancelled": False, "path": chosen_str, "fallback_modal": False}


def list_local_directories(raw_path: str | None = None) -> dict[str, object]:
    """Return child directories for the in-page folder browser fallback modal."""
    base = _resolve_start_dir(raw_path)
    parent = str(base.parent.resolve()) if base.parent != base else None
    children: list[dict[str, str]] = []
    try:
        for entry in sorted(base.iterdir(), key=lambda p: p.name.lower()):
            if entry.is_dir() and not entry.name.startswith("."):
                children.append({"name": entry.name, "path": str(entry.resolve())})
    except OSError:
        pass
    return {
        "passed": True,
        "current": str(base),
        "parent": parent,
        "directories": children[:200],
    }
