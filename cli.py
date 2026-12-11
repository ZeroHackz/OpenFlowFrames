"""Headless CLI for OpenFlowFrames.

Drives the same core engine as the GUI, so interpolation can run without a
display — from scripts, CI, or agent plugins (e.g. the DeepSeek Harness
`dsh-openflowframes` bundle).

Usage:
    python cli.py --probe --input C:\\path\\to\\video.mp4
    python cli.py --input C:\\path\\to\\video.mp4 --factor 2 --model "RIFE 4.9" --output out.mp4
    python cli.py --input C:\\path\\to\\frames --fps 24 --factor 4 --out-mode png --output out_frames
"""

import argparse
import json
import sys
from pathlib import Path

from core import engine
from core.version import __version__


def _probe_json(src: Path, fps: float) -> str:
    if src.is_dir():
        info = engine.probe_image_dir(src, fps)
    else:
        info = engine.probe(src)
    return json.dumps({
        "path": str(info.path),
        "width": info.width,
        "height": info.height,
        "fps": info.fps_float,
        "frame_count": info.frame_count,
        "has_audio": info.has_audio,
        "is_frames": info.is_frames,
    })


def _pick_model(name: str | None):
    models = engine.load_models()
    if name:
        for m in models:
            if name.lower() in m["name"].lower():
                return m
        sys.exit(f"Model '{name}' not found. Available: "
                 f"{', '.join(m['name'] for m in models)}")
    return engine.default_model(models)


def main():
    ap = argparse.ArgumentParser(prog="openflowframes",
                                 description="Headless RIFE interpolation")
    ap.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    ap.add_argument("--input", required=True,
                    help="Video file or directory of PNG/JPG/WebP frames")
    ap.add_argument("--output", default=None,
                    help="Output file (mp4) or folder (png). Default: next to the input")
    ap.add_argument("--factor", type=int, default=2, help="Interpolation factor (default 2)")
    ap.add_argument("--model", default=None, help="Model name or substring (default: repo default)")
    ap.add_argument("--crf", type=int, default=17, help="H.264 quality (default 17)")
    ap.add_argument("--fps", type=float, default=24.0,
                    help="Input framerate when --input is a frame directory")
    ap.add_argument("--out-mode", choices=["mp4", "png"], default="mp4",
                    help="mp4 video or png frame sequence (default mp4)")
    ap.add_argument("--probe", action="store_true",
                    help="Print input metadata as JSON and exit")
    args = ap.parse_args()

    src = Path(args.input)
    if not src.exists():
        sys.exit(f"Input not found: {src}")

    if args.probe:
        print(_probe_json(src, args.fps))
        return

    if src.is_dir():
        video = engine.probe_image_dir(src, args.fps)
    else:
        video = engine.probe(src)
    model = _pick_model(args.model)
    out = (Path(args.output) if args.output
           else engine.make_out_path(video, args.factor, args.out_mode))

    def report(ev: engine.Progress):
        if ev.message:
            print(f"[{ev.stage} {ev.fraction * 100:.0f}%] {ev.message}", flush=True)

    job = engine.InterpolationJob(video, model, args.factor, out,
                                  crf=args.crf, out_mode=args.out_mode)
    job.run(report)
    print(f"Saved: {out}", flush=True)


if __name__ == "__main__":
    main()
