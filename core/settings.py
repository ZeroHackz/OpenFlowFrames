"""Persisted GUI state, so the app reopens with the last inputs still filled in.

A small JSON file holds the last used input path, output folder, model, factor,
output mode, input FPS and CRF. Values are validated on load, so a hand-edited
or stale file can never inject a bad value into the UI.

Location:
  * frozen (portable build) -> next to the exe, if that folder is writable
  * otherwise               -> the repository root

Writes are atomic (temp file + replace) so a crash mid-save cannot truncate the
file and lose the settings.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

FILENAME = "settings.json"

DEFAULTS = {
    "input": "",
    "output_dir": "",
    "model": "",
    "factor": 2,
    "out_mode": "mp4",
    "fps": "30",
    "crf": 17,
    "theme": "dark",
}

FACTORS = (2, 3, 4, 8)
OUT_MODES = ("mp4", "png")
THEMES = ("light", "dark")


def settings_path() -> Path:
    """Where the settings file lives (see module docstring)."""
    if getattr(sys, "frozen", False):
        exe_dir = Path(sys.executable).resolve().parent
        if os.access(exe_dir, os.W_OK):
            return exe_dir / FILENAME
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata) / "OpenFlowFrames" / FILENAME
        return Path.home() / ".openflowframes" / FILENAME
    return Path(__file__).resolve().parents[1] / FILENAME


def _clean(raw: dict) -> dict:
    """Coerce/validate stored values, falling back to defaults per key."""
    out = dict(DEFAULTS)

    def _str(key):
        v = raw.get(key)
        if isinstance(v, str) and v.strip():
            out[key] = v
        elif isinstance(v, str):
            out[key] = ""

    for key in ("input", "output_dir"):
        _str(key)

    model = raw.get("model")
    if isinstance(model, str):
        out["model"] = model

    factor = raw.get("factor")
    if isinstance(factor, int) and factor in FACTORS:
        out["factor"] = factor
    elif isinstance(factor, str) and factor.isdigit() and int(factor) in FACTORS:
        out["factor"] = int(factor)

    mode = raw.get("out_mode")
    if mode in OUT_MODES:
        out["out_mode"] = mode

    fps = raw.get("fps")
    if isinstance(fps, str) and fps.strip():
        out["fps"] = fps
    elif isinstance(fps, (int, float)) and fps > 0:
        out["fps"] = str(fps)

    crf = raw.get("crf")
    if isinstance(crf, (int, float)) and 10 <= int(crf) <= 30:
        out["crf"] = int(crf)

    theme = raw.get("theme")
    if isinstance(theme, str) and theme in THEMES:
        out["theme"] = theme

    return out


def load() -> dict:
    """Read settings, tolerating a missing/corrupt file."""
    path = settings_path()
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return dict(DEFAULTS)
    if not isinstance(data, dict):
        return dict(DEFAULTS)
    return _clean(data)


def save(state: dict) -> None:
    """Atomically write settings; never raises into the UI."""
    path = settings_path()
    data = _clean(state)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2)
                fh.write("\n")
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
    except OSError:
        pass  # read-only location (e.g. Program Files): running is more important
