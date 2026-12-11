"""Persisted GUI state, so the app reopens with the last inputs still filled in.

A small JSON file holds the last used input path, output folder, model, factor,
output mode, input FPS, CRF and theme. Values are validated on load, so a
hand-edited or stale file can never inject a bad value into the UI.

Location:
  * frozen (portable build) -> next to the exe, if that folder is writable
  * otherwise               -> the repository root

Older builds wrote to `settings.json`; a file of that name is adopted once and
re-saved under the current name, so upgrading does not silently lose settings.

Writes are atomic (temp file + replace) so a crash mid-save cannot truncate the
file and lose the settings.
"""

import json
import os
import sys
import tempfile
from pathlib import Path

FILENAME = "openflowframe_gui_settings.json"

# An earlier release used this generic name; adopt it if it looks like ours.
LEGACY_FILENAMES = ("settings.json",)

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


def _read(path: Path) -> dict | None:
    """Parse a JSON object from path, or None if it is absent/not usable."""
    try:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _looks_like_ours(data: dict) -> bool:
    """Guard the legacy filename: do not adopt some unrelated settings.json.

    A generic name can belong to another app that happened to be installed in
    the same folder, so require at least one key we actually write.
    """
    return any(key in data for key in DEFAULTS)


def load() -> dict:
    """Read settings, tolerating a missing/corrupt file.

    Falls back to the old `settings.json` name once, then rewrites it under the
    current name so the migration happens only on the first run after upgrade.
    """
    path = settings_path()
    data = _read(path)

    if data is None:
        for legacy_name in LEGACY_FILENAMES:
            legacy = path.with_name(legacy_name)
            if legacy == path:
                continue
            old = _read(legacy)
            if old is None or not _looks_like_ours(old):
                continue
            cleaned = _clean(old)
            save(cleaned)          # re-save under the current name
            return cleaned

    if data is None:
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
