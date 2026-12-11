"""Build the app icon from the chosen Anima render.

Source: assets/source-art.png  (the cel-shaded sink with the VHS tape)
Output: assets/icon-preview.png (1024 preview) + assets/icon.ico (multi-size)

Usage:
    python tools/make_icon_from_render.py
"""

import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "assets" / "source-art.png"
OUT_PNG = ROOT / "assets" / "icon-preview.png"
OUT_ICO = ROOT / "assets" / "icon.ico"

SIZES = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]


def main():
    if not SRC.is_file():
        raise SystemExit(f"missing source art: {SRC}")

    img = Image.open(SRC).convert("RGB")
    if img.width != img.height:
        side = min(img.size)
        left = (img.width - side) // 2
        top = (img.height - side) // 2
        img = img.crop((left, top, left + side, top + side))

    img.save(OUT_PNG)
    print("wrote", OUT_PNG)

    # Pillow resizes the base image into every requested size; do NOT also pass
    # append_images or the directory gets duplicate/overlapping entries.
    img.save(OUT_ICO, format="ICO", sizes=SIZES)
    print("wrote", OUT_ICO)

    # verify from the raw directory, not Pillow's parsed view
    import struct
    data = OUT_ICO.read_bytes()
    _, _, count = struct.unpack_from("<HHH", data, 0)
    found = []
    for i in range(count):
        w, h = struct.unpack_from("<BB", data, 6 + i * 16)
        found.append(w or 256)
    print("ico sizes:", sorted(set(found)), f"({count} entries)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
