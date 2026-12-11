"""Design tokens, adapted for Tk/CustomTkinter.

Source: the Apple analysis in VoltAgent/awesome-design-md
(design-md/apple/DESIGN.md). The tokens keep its naming so the mapping back to
the spec stays obvious, and drop the parts Tk cannot express (CSS gradients,
backdrop blur, letter-spacing, box-shadow).

Every colour is a ``(light, dark)`` pair. CustomTkinter resolves the pair
against the active appearance mode, so ``ctk.set_appearance_mode()`` repaints
the whole UI live instead of requiring a rebuild.

Dark values follow Apple's own dark surfaces (`surface-tile-*`) and its
dark-mode accent, Sky Link Blue (#2997ff).
"""

import customtkinter as ctk

# ---------------------------------------------------------------- colours
# Actions
PRIMARY = ("#0066cc", "#2997ff")          # links, outlines, progress, icons
PRIMARY_SOLID = ("#0066cc", "#0a84ff")    # filled primary button
PRIMARY_HOVER = ("#0071e3", "#3395ff")

# Text
INK = ("#1d1d1f", "#f5f5f7")              # headlines + body
INK_MUTED_80 = ("#333333", "#d2d2d7")     # section labels
INK_MUTED_48 = ("#7a7a7a", "#a1a1a6")     # captions, placeholders, disabled
BODY_ON_ACCENT = "#ffffff"                # always white on an accent fill

# Surfaces
CANVAS = ("#ffffff", "#2a2a2c")           # cards
CANVAS_PARCHMENT = ("#f5f5f7", "#1c1c1e")  # page canvas
SURFACE_PEARL = ("#fafafc", "#232325")

# Lines and fills
HAIRLINE = ("#e0e0e0", "#3d3d3f")
DIVIDER_SOFT = ("#f0f0f0", "#3a3a3c")
DISABLED_FILL = ("#e8e8ed", "#3f3f41")

DANGER = ("#c0392b", "#ff6961")

# ---------------------------------------------------------------- spacing
XXS, XS, SM, MD, LG, XL, XXL, SECTION = 4, 8, 12, 17, 24, 32, 48, 80

# ----------------------------------------------------------------- radius
R_SM = 8
R_MD = 11
R_LG = 18
R_PILL = 999

# ------------------------------------------------------------ typography
# SF Pro is proprietary; Segoe UI Variable is the closest face shipped with
# Windows 11, so the stack degrades to it and then to Tk's default.
DISPLAY_FAMILY = "Segoe UI Variable Display"
TEXT_FAMILY = "Segoe UI Variable Text"
MONO_FAMILY = "Cascadia Mono"


def _pick_family(*candidates: str) -> str:
    """First family Tk can actually resolve."""
    import tkinter.font as tkfont
    try:
        available = set(tkfont.families())
    except Exception:
        return candidates[0]
    for name in candidates:
        if name in available:
            return name
    return candidates[-1]


def display(size: int, weight: str = "bold") -> ctk.CTkFont:
    return ctk.CTkFont(family=_pick_family(DISPLAY_FAMILY, TEXT_FAMILY, "Segoe UI"),
                       size=size, weight=weight)


def text(size: int, weight: str = "normal") -> ctk.CTkFont:
    return ctk.CTkFont(family=_pick_family(TEXT_FAMILY, DISPLAY_FAMILY, "Segoe UI"),
                       size=size, weight=weight)


def mono(size: int) -> ctk.CTkFont:
    return ctk.CTkFont(family=_pick_family(MONO_FAMILY, "Consolas", "Courier New"),
                       size=size)


# Type scale, mapped down from the web sizes to desktop UI proportions.
F_HERO = 30       # hero-display 56 -> window title
F_DISPLAY = 20    # display-lg
F_TAGLINE = 15    # tagline 21
F_BODY = 13       # body 17
F_CAPTION = 12    # caption 14
F_FINE = 11       # fine-print 12

# ------------------------------------------------------------ component sizes
CONTROL_H = 36      # inputs / buttons
PRIMARY_H = 38
ICON_BTN = 34       # circular icon button (theme toggle)
