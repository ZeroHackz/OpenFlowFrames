"""Composite the VHS tape into the sink from the Anima render.

Base:  assets/renders/anima-s11.png   (cel-shaded sink + faucet)
Tape:  assets/renders/vhs-s22.png     (cel-shaded VHS cassette, blank label)

Produces a white-background and a blue-background version of the icon.
Usage: python tools/compose_vhs_icon.py
"""

import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
RENDERS = ROOT / "assets" / "renders"
BASE = RENDERS / "anima-s11.png"
TAPE = RENDERS / "vhs-s22.png"

OUT_WHITE = RENDERS / "icon-vhs-white.png"
OUT_BLUE = RENDERS / "icon-vhs-blue.png"
OUT_PNG = ROOT / "assets" / "icon-preview.png"
OUT_ICO = ROOT / "assets" / "icon.ico"

BG_TOP = (18, 74, 143)
BG_BOT = (8, 32, 66)

# where the tape lies in the sink (base image is 1024x1024)
TAPE_CX, TAPE_CY = 470, 700
TAPE_W = 390
TAPE_SQUASH = 0.52
TAPE_ROT = -8


def cutout(img, thresh=238):
    """Flood in from the border over flat near-white pixels -> transparent."""
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    nw = lambda p: p[0] > thresh and p[1] > thresh and p[2] > thresh

    seen = bytearray(w * h)
    stack = [(x, y) for x in range(w) for y in (0, h - 1) if nw(px[x, y])]
    stack += [(x, y) for y in range(h) for x in (0, w - 1) if nw(px[x, y])]

    while stack:
        x, y = stack.pop()
        i = y * w + x
        if seen[i] or not nw(px[x, y]):
            continue
        seen[i] = 1
        px[x, y] = (0, 0, 0, 0)
        if x:
            stack.append((x - 1, y))
        if x < w - 1:
            stack.append((x + 1, y))
        if y:
            stack.append((x, y - 1))
        if y < h - 1:
            stack.append((x, y + 1))
    return img


def trim(img):
    bb = img.split()[3].getbbox()
    return img.crop(bb) if bb else img


def bg_canvas(w, h):
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / (h - 1)
        c = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c + (255,))
    return img


def build_tape():
    t = trim(cutout(Image.open(TAPE)))
    # foreshorten so it reads as lying flat in the bowl
    t = t.resize((t.width, int(t.height * TAPE_SQUASH)), Image.LANCZOS)
    t = t.rotate(TAPE_ROT, expand=True, resample=Image.BICUBIC)
    scale = TAPE_W / t.width
    t = t.resize((TAPE_W, int(t.height * scale)), Image.LANCZOS)
    return t


def place(base, tape):
    """Paste the tape with a soft contact shadow, then put the water in front."""
    out = base.copy()

    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    sd.ellipse([TAPE_CX - tape.width * 0.48, TAPE_CY + tape.height * 0.18,
                TAPE_CX + tape.width * 0.48, TAPE_CY + tape.height * 0.76],
               fill=(20, 32, 48, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    out = Image.alpha_composite(out, sh)

    out.alpha_composite(tape, (TAPE_CX - tape.width // 2,
                              TAPE_CY - tape.height // 2))

    # the falling water must pass IN FRONT of the tape, or the tape looks pasted on
    top = TAPE_CY - tape.height // 2 + 2
    bottom = TAPE_CY + tape.height // 2 - 2
    draw_falling_water(out, top, bottom)
    return out


def draw_falling_water(img, y0, y1):
    """Re-draw the water column in front of the tape, matching the cel artwork:
    white body, pale blue-grey shading strip, thin dark edges. Tapered slightly."""
    d = ImageDraw.Draw(img)
    WHITE = (255, 255, 255, 255)
    SHADE = (172, 194, 208, 255)
    INK = (16, 22, 32, 255)

    steps = max(1, y1 - y0)
    for i in range(steps):
        y = y0 + i
        t = i / steps
        cx = 416 + t * 4            # drifts very slightly right going down
        half = 13 + t * 3           # widens slightly
        d.line([(cx - half, y), (cx + half, y)], fill=WHITE)
        d.line([(cx + 2, y), (cx + half - 5, y)], fill=SHADE)
        d.line([(cx - half - 2, y), (cx - half - 1, y)], fill=INK)
        d.line([(cx + half + 1, y), (cx + half + 2, y)], fill=INK)


def main():
    base = Image.open(BASE).convert("RGBA")
    taper = build_tape()
    comp = place(base, taper)

    RENDERS.mkdir(parents=True, exist_ok=True)
    comp.convert("RGB").save(OUT_WHITE)
    print("wrote", OUT_WHITE)

    # blue version: cut the white backdrop off the whole scene first
    scene = cutout(comp)
    blue = bg_canvas(*comp.size)
    blue.alpha_composite(scene)
    blue.convert("RGB").save(OUT_BLUE)
    print("wrote", OUT_BLUE)

    # main icon = blue, square, filled
    blue.convert("RGB").save(OUT_PNG)
    sizes = [(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)]
    blue.save(OUT_ICO, sizes=sizes,
              append_images=[blue.resize(sz, Image.LANCZOS) for sz in sizes[1:]])
    print("wrote", OUT_PNG)
    print("wrote", OUT_ICO)
    return 0


if __name__ == "__main__":
    sys.exit(main())
