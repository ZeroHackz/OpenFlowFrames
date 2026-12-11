"""Render with Anima through the running ComfyUI (127.0.0.1:8188).

Uses the proven Anima keyframe recipe from ZeroMovesLayered/txt/KEYFRAME_RECIPE.md:

    unet      anima-turbo-v1.1.safetensors
    clip      qwen_3_06b_base.safetensors   (type: stable_diffusion)
    vae       Wan2_1_VAE_fp32.safetensors
    latent    EmptyLatentImage
    sampler   euler / simple
    steps     10
    cfg       1.0

Style line (the thing that matters):
    GOOD  "flat cel shading, clean bold lineart, 1990s anime key animation style"
    BAD   "high-detail anime key visual, painterly rendering, soft gradient shading"

Usage:
    python tools/comfy_anima.py --prompt "..." --seed 1
    python tools/comfy_anima.py --prompt-file tools/prompts/icon.txt --seeds 1,2,3
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.request

COMFY = "http://127.0.0.1:8188"
STYLE = ("flat cel shading, clean bold lineart, 1990s anime key animation style")
NEGATIVE = ("3d, cgi, render, photograph, photorealistic, portrait, comic book inking, "
            "crosshatching, sketch lines, soft focus, painterly, smooth gradient shading, "
            "text, letters, watermark, signature, logo, blurry, low quality, deformed")


def build(prompt, neg, seed, steps, cfg, w, h, prefix, image=None, denoise=1.0):
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": "anima-turbo-v1.1.safetensors", "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "qwen_3_06b_base.safetensors",
            "type": "stable_diffusion", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {
            "vae_name": "Wan2_1_VAE_fp32.safetensors"}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": prompt}},
        "6": {"class_type": "CLIPTextEncode", "inputs": {"clip": ["2", 0], "text": neg}},
        "8": {"class_type": "KSampler", "inputs": {
            "model": ["1", 0], "positive": ["5", 0], "negative": ["6", 0],
            "latent_image": ["7", 0], "seed": seed, "steps": steps, "cfg": cfg,
            "sampler_name": "euler", "scheduler": "simple", "denoise": denoise}},
        "9": {"class_type": "VAEDecode",
              "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage",
               "inputs": {"images": ["9", 0], "filename_prefix": prefix}},
    }
    if image:
        wf["4"] = {"class_type": "LoadImage", "inputs": {"image": image}}
        wf["7"] = {"class_type": "VAEEncode",
                   "inputs": {"pixels": ["4", 0], "vae": ["3", 0]}}
    else:
        wf["7"] = {"class_type": "EmptyLatentImage",
                   "inputs": {"width": w, "height": h, "batch_size": 1}}
    return wf


def queue(wf):
    payload = json.dumps({"prompt": wf}).encode("utf-8")
    req = urllib.request.Request(f"{COMFY}/prompt", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode("utf-8", "replace")[:2500])
        raise SystemExit(2)


def wait(pid, timeout=900):
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(2)
        with urllib.request.urlopen(f"{COMFY}/history/{pid}", timeout=30) as r:
            h = json.loads(r.read())
        if pid in h:
            st = h[pid].get("status", {})
            if st.get("status_str") == "error":
                print("ERROR", json.dumps(st, indent=2)[:2500])
                return []
            out = []
            for o in h[pid].get("outputs", {}).values():
                for img in o.get("images", []):
                    out.append(img.get("filename"))
            return out
    print("timed out")
    return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prompt", default=None)
    ap.add_argument("--prompt-file", default=None)
    ap.add_argument("--image", default=None, help="img2img input (name in ComfyUI/input)")
    ap.add_argument("--denoise", type=float, default=0.55)
    ap.add_argument("--negative", default=NEGATIVE)
    ap.add_argument("--append-style", action="store_true", default=True)
    ap.add_argument("--seeds", default="1")
    ap.add_argument("--steps", type=int, default=10)
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--prefix", default="off_anima")
    ap.add_argument("--wait", action="store_true")
    args = ap.parse_args()

    if args.prompt_file:
        base = open(args.prompt_file, encoding="utf-8").read().strip()
    elif args.prompt:
        base = args.prompt
    else:
        raise SystemExit("need --prompt or --prompt-file")

    prompt = base if STYLE.lower() in base.lower() else f"{base}, {STYLE}"

    for seed in [int(s) for s in args.seeds.split(",")]:
        wf = build(prompt, args.negative, seed, args.steps, args.cfg,
                   args.width, args.height, f"{args.prefix}_s{seed}",
                   image=args.image, denoise=args.denoise)
        res = queue(wf)
        if "error" in res:
            print("ERROR", json.dumps(res["error"], indent=2)[:2000])
            return 2
        pid = res["prompt_id"]
        print(f"seed {seed}: queued {pid}")
        if args.wait:
            for f in wait(pid):
                print(f"  saved {f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
