"""OpenFlowFrames - CustomTkinter GUI for RIFE video frame interpolation.

Visual language follows the Apple analysis in VoltAgent/awesome-design-md:
parchment canvas, white utility cards with hairline borders, one near-black
ink, and a single Action Blue for every interactive element. Tokens live in
theme.py; this module only composes them.
"""

import queue
import sys
import threading
from pathlib import Path
from tkinter import filedialog

import customtkinter as ctk

from . import engine, settings, theme
from .version import __version__

ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")

FACTORS = [2, 3, 4, 8]

PAD = theme.LG          # outer window padding
CARD_PAD = theme.LG     # inner card padding


def _icon_path() -> Path | None:
    """The window icon: bundled data when frozen, repo assets otherwise."""
    candidates = []
    if getattr(sys, "frozen", False):
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "assets" / "icon.ico")
        candidates.append(Path(sys.executable).resolve().parent / "assets" / "icon.ico")
    candidates.append(Path(__file__).resolve().parents[1] / "assets" / "icon.ico")
    for c in candidates:
        if c.is_file():
            return c
    return None


# ------------------------------------------------------------ component kit

def _card(parent) -> ctk.CTkFrame:
    """White utility card: 18px radius, 1px hairline, no shadow (per spec)."""
    return ctk.CTkFrame(parent, fg_color=theme.CANVAS,
                        corner_radius=theme.R_LG,
                        border_width=1, border_color=theme.HAIRLINE)


def _label(parent, text, *, size=None, weight="normal", color=None, anchor="w"):
    return ctk.CTkLabel(parent, text=text, anchor=anchor,
                        text_color=color or theme.INK_MUTED_48,
                        font=theme.text(size or theme.F_CAPTION, weight))


def _secondary_button(parent, text, command, width=100) -> ctk.CTkButton:
    """Ghost pill: white fill, Action Blue outline - the second CTA grammar."""
    return ctk.CTkButton(
        parent, text=text, command=command, width=width,
        height=theme.CONTROL_H, corner_radius=theme.R_PILL,
        fg_color=theme.CANVAS, hover_color=theme.CANVAS_PARCHMENT,
        text_color=theme.PRIMARY, border_width=1, border_color=theme.PRIMARY,
        font=theme.text(theme.F_BODY))


def _entry(parent, placeholder, width=None) -> ctk.CTkEntry:
    kw = dict(placeholder_text=placeholder, height=theme.CONTROL_H,
              corner_radius=theme.R_MD, border_width=1, border_color=theme.HAIRLINE,
              fg_color=theme.CANVAS, text_color=theme.INK,
              placeholder_text_color=theme.INK_MUTED_48,
              font=theme.text(theme.F_BODY))
    if width:
        kw["width"] = width
    return ctk.CTkEntry(parent, **kw)


def _option_menu(parent, values, command=None) -> ctk.CTkOptionMenu:
    # CTkOptionMenu supports no border_* args, so it reads as Apple's soft
    # filled chip instead of a hairline-outlined control.
    return ctk.CTkOptionMenu(
        parent, values=values, command=command,
        height=theme.CONTROL_H, corner_radius=theme.R_MD,
        fg_color=theme.DIVIDER_SOFT, text_color=theme.INK,
        button_color=theme.DIVIDER_SOFT, button_hover_color=theme.DISABLED_FILL,
        dropdown_fg_color=theme.CANVAS, dropdown_text_color=theme.INK,
        dropdown_hover_color=theme.CANVAS_PARCHMENT,
        font=theme.text(theme.F_BODY))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        # Read the saved theme first: appearance mode must be set before any
        # widget is created, or every tuple colour resolves to the wrong side.
        saved = settings.load()
        ctk.set_appearance_mode(saved["theme"])

        self.title(f"OpenFlowFrames v{__version__}")
        # Set this before CustomTkinter's own after(200) default-icon hook runs,
        # otherwise CTk overwrites the titlebar icon with its own.
        icon = _icon_path()
        if icon is not None:
            try:
                self.iconbitmap(str(icon))
            except Exception:
                pass

        self.configure(fg_color=theme.CANVAS_PARCHMENT)
        # Sized for the content at 100% and 125% scaling. Tk is at 125% here and
        # reports ~1003 scaled units required, so keep the log box compact or the
        # window grows past a 1080p screen.
        self.geometry("1000x720")
        self.minsize(900, 660)

        self.video: engine.VideoInfo | None = None
        self.job: engine.InterpolationJob | None = None
        self.models = engine.load_models()
        self._events: queue.Queue = queue.Queue()

        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(4, weight=1)

        # ---------------------------------------------------------- header
        header = ctk.CTkFrame(self, fg_color="transparent")
        header.grid(row=0, column=0, sticky="ew", padx=PAD, pady=(PAD, theme.SM))
        header.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(header, text="OpenFlowFrames", text_color=theme.INK,
                     font=theme.display(theme.F_HERO)).grid(row=0, column=0, sticky="w")

        _label(header, f"Version {__version__}").grid(
            row=0, column=1, sticky="e", padx=(0, theme.SM))

        # circular icon button - Apple's button-icon-circular grammar
        self.theme_btn = ctk.CTkButton(
            header, text=self._theme_glyph(),
            width=theme.ICON_BTN, height=theme.ICON_BTN,
            corner_radius=theme.ICON_BTN // 2, command=self.toggle_theme,
            fg_color="transparent", hover_color=theme.DIVIDER_SOFT,
            text_color=theme.INK, border_width=1, border_color=theme.HAIRLINE,
            font=theme.text(19))
        self.theme_btn.grid(row=0, column=2, sticky="e")

        # ----------------------------------------------------- source card
        src = _card(self)
        src.grid(row=1, column=0, sticky="ew", padx=PAD, pady=(0, theme.SM))
        src.grid_columnconfigure(0, weight=1)

        _label(src, "Source", size=theme.F_CAPTION, weight="bold",
               color=theme.INK_MUTED_80).grid(
            row=0, column=0, columnspan=3, sticky="w",
            padx=CARD_PAD, pady=(CARD_PAD, theme.XS))

        self.path_entry = _entry(src, "Select a video file or a folder of frames…")
        self.path_entry.grid(row=1, column=0, sticky="ew",
                             padx=(CARD_PAD, theme.XS), pady=0)
        _secondary_button(src, "Video…", self.browse, width=90).grid(
            row=1, column=1, padx=(0, theme.XS))
        _secondary_button(src, "Frames…", self.browse_dir, width=100).grid(
            row=1, column=2, padx=(0, CARD_PAD))

        self.out_entry = _entry(src, "Output folder (optional — defaults next to the input)")
        self.out_entry.grid(row=2, column=0, sticky="ew",
                            padx=(CARD_PAD, theme.XS), pady=(theme.XS, 0))
        _secondary_button(src, "Output folder…", self.browse_out_dir, width=194).grid(
            row=2, column=1, columnspan=2, sticky="ew",
            padx=(0, CARD_PAD), pady=(theme.XS, 0))

        self.info_label = _label(src, "No video loaded", size=theme.F_CAPTION)
        self.info_label.grid(row=3, column=0, columnspan=3, sticky="ew",
                             padx=CARD_PAD, pady=(theme.SM, CARD_PAD))

        # --------------------------------------------------- settings card
        opt = _card(self)
        opt.grid(row=2, column=0, sticky="ew", padx=PAD, pady=(0, theme.SM))
        for c in range(5):
            opt.grid_columnconfigure(c, weight=1)

        _label(opt, "Output", size=theme.F_CAPTION, weight="bold",
               color=theme.INK_MUTED_80).grid(
            row=0, column=0, columnspan=5, sticky="w",
            padx=CARD_PAD, pady=(CARD_PAD, theme.XS))

        fields = ["AI Model", "Factor", "Format", "Input FPS", "Quality (CRF)"]
        for i, name in enumerate(fields):
            left = CARD_PAD if i == 0 else theme.SM
            right = CARD_PAD if i == len(fields) - 1 else theme.SM
            _label(opt, name).grid(row=1, column=i, sticky="w",
                                   padx=(left, right), pady=(0, theme.XXS))

        self.model_menu = _option_menu(opt, [m["name"] for m in self.models],
                                       command=lambda _: self._save_state())
        self.model_menu.set(engine.default_model(self.models)["name"])
        self.model_menu.grid(row=2, column=0, sticky="ew",
                             padx=(CARD_PAD, theme.SM), pady=(0, CARD_PAD))

        self.factor_menu = _option_menu(opt, [f"{f}x" for f in FACTORS],
                                        command=lambda _: (self.update_info(),
                                                           self._save_state()))
        self.factor_menu.set("2x")
        self.factor_menu.grid(row=2, column=1, sticky="ew",
                              padx=theme.SM, pady=(0, CARD_PAD))

        self.out_mode_menu = _option_menu(opt, ["MP4 (H.264)", "PNG Frames"],
                                          command=lambda _: self._save_state())
        self.out_mode_menu.set("MP4 (H.264)")
        self.out_mode_menu.grid(row=2, column=2, sticky="ew",
                                padx=theme.SM, pady=(0, CARD_PAD))

        self.fps_entry = _entry(opt, "30", width=80)
        self.fps_entry.delete(0, "end")
        self.fps_entry.insert(0, "30")
        self.fps_entry.configure(state="disabled")  # only used for frame-folder input
        self.fps_entry.grid(row=2, column=3, sticky="w",
                            padx=theme.SM, pady=(0, CARD_PAD))
        self.fps_entry.bind("<FocusOut>", lambda _: self._fps_changed())
        self.fps_entry.bind("<Return>", lambda _: self._fps_changed())

        crf_row = ctk.CTkFrame(opt, fg_color="transparent")
        crf_row.grid(row=2, column=4, sticky="ew",
                     padx=(theme.SM, CARD_PAD), pady=(0, CARD_PAD))
        crf_row.grid_columnconfigure(0, weight=1)
        self.crf_slider = ctk.CTkSlider(
            crf_row, from_=10, to=30, number_of_steps=20,
            command=self._crf_changed, height=18, corner_radius=theme.R_PILL,
            fg_color=theme.DIVIDER_SOFT, progress_color=theme.PRIMARY,
            button_color=theme.CANVAS, button_hover_color=theme.CANVAS_PARCHMENT,
            border_width=2, border_color=theme.HAIRLINE)
        self.crf_slider.set(17)
        self.crf_slider.grid(row=0, column=0, sticky="ew")
        self.crf_label = ctk.CTkLabel(crf_row, text="17", width=24,
                                      text_color=theme.INK,
                                      font=theme.text(theme.F_BODY))
        self.crf_label.grid(row=0, column=1, padx=(theme.XS, 0))

        # ----------------------------------------------------- action row
        act = ctk.CTkFrame(self, fg_color="transparent")
        act.grid(row=3, column=0, sticky="ew", padx=PAD, pady=(0, theme.SM))
        act.grid_columnconfigure(0, weight=1)

        self.progress = ctk.CTkProgressBar(act, height=6, corner_radius=theme.R_PILL,
                                           fg_color=theme.DIVIDER_SOFT,
                                           progress_color=theme.PRIMARY)
        self.progress.set(0)
        self.progress.grid(row=0, column=0, sticky="ew", padx=(0, theme.MD))

        self.run_btn = ctk.CTkButton(
            act, text="Interpolate", command=self.start, width=148,
            height=theme.PRIMARY_H, corner_radius=theme.R_PILL,
            fg_color=theme.PRIMARY_SOLID, hover_color=theme.PRIMARY_HOVER,
            text_color=theme.BODY_ON_ACCENT,
            font=theme.text(theme.F_BODY, "bold"))
        self.run_btn.grid(row=0, column=1, padx=(0, theme.XS))

        self.cancel_btn = ctk.CTkButton(
            act, text="Cancel", command=self.cancel, width=100,
            height=theme.PRIMARY_H, corner_radius=theme.R_PILL,
            fg_color=theme.CANVAS, hover_color=theme.CANVAS_PARCHMENT,
            text_color=theme.INK_MUTED_48, border_width=1,
            border_color=theme.HAIRLINE, state="disabled",
            font=theme.text(theme.F_BODY))
        self.cancel_btn.grid(row=0, column=2)

        # -------------------------------------------------------- log card
        log_card = _card(self)
        log_card.grid(row=4, column=0, sticky="nsew", padx=PAD, pady=(0, PAD))
        log_card.grid_columnconfigure(0, weight=1)
        log_card.grid_rowconfigure(1, weight=1)

        _label(log_card, "Activity", size=theme.F_CAPTION, weight="bold",
               color=theme.INK_MUTED_80).grid(
            row=0, column=0, sticky="w", padx=CARD_PAD, pady=(CARD_PAD, theme.XS))

        self.log_box = ctk.CTkTextbox(
            log_card, state="disabled", font=theme.mono(theme.F_CAPTION),
            fg_color=theme.CANVAS, text_color=theme.INK_MUTED_80,
            corner_radius=theme.R_MD, border_width=0, wrap="word", height=120)
        self.log_box.grid(row=1, column=0, sticky="nsew",
                          padx=theme.SM, pady=(0, theme.SM))

        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self._restore(saved)
        self.log("Ready — choose a video or a folder of frames to begin.")

        self._poll_id = self.after(100, self._poll_events)

    # ---------- theme ----------

    @staticmethod
    def _current_theme() -> str:
        return "dark" if ctk.get_appearance_mode().lower() == "dark" else "light"

    def _theme_glyph(self) -> str:
        """Moon while light (click for dark), sun while dark."""
        return "☾" if self._current_theme() == "light" else "☀"

    def toggle_theme(self):
        new = "light" if self._current_theme() == "dark" else "dark"
        ctk.set_appearance_mode(new)
        self.theme_btn.configure(text="☾" if new == "light" else "☀")
        self._save_state()

    # ---------- UI helpers ----------

    def log(self, msg: str):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", msg + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def _crf_changed(self, value):
        self.crf_label.configure(text=str(int(value)))
        self._save_state()

    def _fps_changed(self):
        if self.video and self.video.is_frames:
            self.load_input(self.video.path)
        self._save_state()

    def _get_fps(self) -> float:
        try:
            fps = float(self.fps_entry.get().replace(",", "."))
            return fps if fps > 0 else 30.0
        except ValueError:
            return 30.0

    def browse(self):
        path = filedialog.askopenfilename(filetypes=[
            ("Video files", "*.mp4 *.mkv *.mov *.avi *.webm *.gif"), ("All files", "*.*")])
        if path:
            self.path_entry.delete(0, "end")
            self.path_entry.insert(0, path)
            self.load_input(Path(path))
            self._save_state()

    def browse_dir(self):
        path = filedialog.askdirectory(title="Select a folder of frames (png/jpg/webp)")
        if path:
            self.path_entry.delete(0, "end")
            self.path_entry.insert(0, path)
            self.load_input(Path(path))
            self._save_state()

    def browse_out_dir(self):
        path = filedialog.askdirectory(title="Select the output folder")
        if path:
            self.out_entry.delete(0, "end")
            self.out_entry.insert(0, path)
            self._save_state()

    def load_input(self, path: Path):
        try:
            if path.is_dir():
                self.video = engine.probe_image_dir(path, self._get_fps())
            else:
                self.video = engine.probe(path)
        except Exception as e:
            self.video = None
            self.info_label.configure(text=f"Failed to read input: {e}",
                                      text_color=theme.DANGER)
            return
        self.fps_entry.configure(state="normal" if self.video.is_frames else "disabled")
        self.update_info()

    def update_info(self):
        if not self.video:
            return
        v = self.video
        factor = int(self.factor_menu.get().rstrip("x"))
        out_fps = v.fps_float * factor
        kind = "frames" if v.is_frames else "video"
        mixed = "  (frames will be normalized to 8-bit RGB)" if v.needs_norm else ""
        self.info_label.configure(
            text=f"{v.path.name} ({kind})  —  {v.width}x{v.height}, {v.frame_count} frames @ "
                 f"{v.fps_float:.3f} fps  →  {out_fps:.3f} fps{mixed}",
            text_color=theme.INK_MUTED_48)

    # ---------- persisted state ----------

    def _state(self) -> dict:
        """Snapshot of the current UI values."""
        return {
            "input": self.path_entry.get().strip(),
            "output_dir": self.out_entry.get().strip(),
            "model": self.model_menu.get(),
            "factor": int(self.factor_menu.get().rstrip("x")),
            "out_mode": "png" if self.out_mode_menu.get().startswith("PNG") else "mp4",
            "fps": self.fps_entry.get().strip() or "30",
            "crf": int(self.crf_slider.get()),
            "theme": self._current_theme(),
        }

    def _save_state(self):
        settings.save(self._state())

    def _restore(self, st: dict | None = None):
        """Apply the saved state to the widgets, then reopen the last input."""
        st = st or settings.load()

        if st["model"] and st["model"] in [m["name"] for m in self.models]:
            self.model_menu.set(st["model"])
        self.factor_menu.set(f"{st['factor']}x")
        self.out_mode_menu.set("PNG Frames" if st["out_mode"] == "png" else "MP4 (H.264)")
        # the entry is disabled unless a frame folder is loaded, and Tk ignores
        # edits on a disabled Entry - re-enable it while restoring the value
        self.fps_entry.configure(state="normal")
        self.fps_entry.delete(0, "end")
        self.fps_entry.insert(0, str(st["fps"]))
        self.crf_slider.set(st["crf"])
        self.crf_label.configure(text=str(int(st["crf"])))

        if st["output_dir"] and Path(st["output_dir"]).is_dir():
            self.out_entry.insert(0, st["output_dir"])

        last = st["input"]
        if last and Path(last).exists():
            self.path_entry.insert(0, last)
            self.load_input(Path(last))   # sets the fps entry state correctly
        else:
            self.fps_entry.configure(state="disabled")

    def _on_close(self):
        self._save_state()
        # the poll loop reschedules itself; cancel it or it fires after destroy
        # and Tk reports '"after" script' errors on shutdown
        if self._poll_id is not None:
            try:
                self.after_cancel(self._poll_id)
            except Exception:
                pass
            self._poll_id = None
        self.destroy()

    # ---------- pipeline ----------

    def start(self):
        if self.job:
            return
        if not self.video:
            self.log("Select a video first.")
            return
        model = next(m for m in self.models if m["name"] == self.model_menu.get())
        factor = int(self.factor_menu.get().rstrip("x"))
        out_mode = "png" if self.out_mode_menu.get().startswith("PNG") else "mp4"
        out_dir = self.out_entry.get().strip() or None
        if out_dir and not Path(out_dir).is_dir():
            self.log(f"Output folder does not exist: {out_dir}")
            return
        out_path = engine.make_out_path(self.video, factor, out_mode, out_dir)
        self.job = engine.InterpolationJob(self.video, model, factor, out_path,
                                           crf=int(self.crf_slider.get()), out_mode=out_mode)
        self.run_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self._save_state()
        self.log(f"Starting: {self.video.path.name} -> {out_path.name} "
                 f"({model['name']}, {factor}x, CRF {int(self.crf_slider.get())})")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self):
        try:
            self.job.run(self._events.put)
        except engine.Cancelled:
            self._events.put(engine.Progress("Cancelled", 0.0, "Cancelled."))
        except Exception as e:
            self._events.put(engine.Progress("Error", 0.0, f"Error: {e}"))
        finally:
            self._events.put(None)  # sentinel: job finished

    def _poll_events(self):
        try:
            while True:
                ev = self._events.get_nowait()
                if ev is None:
                    self.job = None
                    self.run_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
                else:
                    self.progress.set(ev.fraction)
                    if ev.message:
                        self.log(ev.message)
        except queue.Empty:
            pass
        self._poll_id = self.after(100, self._poll_events)

    def cancel(self):
        if self.job:
            self.job.cancel()
            self.log("Cancelling...")


def main():
    App().mainloop()


if __name__ == "__main__":
    main()
