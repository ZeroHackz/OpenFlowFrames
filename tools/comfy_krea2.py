"""Render Krea2 images through the running ComfyUI (127.0.0.1:8188).

Supports text-to-image (t2i) and image-to-image (i2i) with the local Krea2
Turbo stack: krea2_turbo_fp8_scaled + krea2 turbo LoRA + qwen3vl_4b_bf16
(type krea2) + Wan2.1 VAE. Krea2 runs at CFG 1.0, so the negative prompt has
no effect -- do not rely on it.

Usage:
    python tools/comfy_krea2.py --mode t2i --prompt "..." --seed 1
    python tools/comfy_krea2.py --mode i2i --image off_icon_input.png \
        --prompt "..." --denoise 0.55 --seed 7
"""

import argparse
import json
import sys
import time
import urllib.request

COMFY = "http://127.0.0.1:8188"


def build(args):
    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": args.unet,
            "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": "qwen3vl_4b_bf16.safetensors",
            "type": "krea2", "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {
            "vae_name": "Wan2_1_VAE_fp32.safetensors"}},
        "4": {"class_type": "LoraLoaderModelOnly", "inputs": {
            "model": ["1", 0],
            "lora_name": "krea 2\\krea2_turbo_lora_rank_64_bf16.safetensors",
            "strength_model": 1.0}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {
            "text": args.prompt, "clip": ["2", 0]}},
        "8": {"class_type": "CLIPTextEncode", "inputs": {
            "text": args.negative, "clip": ["2", 0]}},
        "10": {"class_type": "VAEDecode", "inputs": {
            "samples": ["9", 0], "vae": ["3", 0]}},
        "11": {"class_type": "SaveImage", "inputs": {
            "images": ["10", 0], "filename_prefix": args.prefix}},
        "9": {"class_type": "KSampler", "inputs": {
            "model": ["4", 0],
            "seed": args.seed, "steps": args.steps, "cfg": args.cfg,
            "sampler_name": args.sampler, "scheduler": args.scheduler,
            "positive": ["7", 0], "negative": ["8", 0],
            "latent_image": ["6", 0], "denoise": args.denoise}},
    }
    if args.mode == "i2i":
        wf["5"] = {"class_type": "LoadImage",
                   "inputs": {"image": args.image}}
        wf["6"] = {"class_type": "VAEEncode",
                   "inputs": {"pixels": ["5", 0], "vae": ["3", 0]}}
    else:
        wf["6"] = {"class_type": "EmptySD3LatentImage", "inputs": {
            "width": args.width, "height": args.height, "batch_size": 1}}
    return wf


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["t2i", "i2i"], default="t2i")
    ap.add_argument("--unet", default="krea2_turbo_fp8_scaled.safetensors",
                    help="krea2_turbo_fp8_scaled or krea2_raw_fp8_scaled")
    ap.add_argument("--sampler", default="res_multistep")
    ap.add_argument("--scheduler", default="simple")
    ap.add_argument("--image", default="off_icon_input.png")
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--negative", default="text, letters, words, watermark, "
                                            "signature, logo, blurry, low quality")
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--steps", type=int, default=4)
    ap.add_argument("--cfg", type=float, default=1.0,
                    help="Krea2 turbo wants 1.0; raw wants ~3.5")
    ap.add_argument("--denoise", type=float, default=0.55)
    ap.add_argument("--width", type=int, default=1024)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--prefix", default="off_krea2")
    ap.add_argument("--wait", action="store_true")
    args = ap.parse_args()

    payload = json.dumps({"prompt": build(args)}).encode("utf-8")
    req = urllib.request.Request(f"{COMFY}/prompt", data=payload,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            res = json.loads(r.read())
    except urllib.error.HTTPError as e:
        print("HTTP", e.code)
        print(e.read().decode("utf-8", "replace")[:3000])
        return 2

    if "error" in res:
        print("ERROR:", json.dumps(res["error"], indent=2)[:2000])
        return 2
    pid = res.get("prompt_id")
    print(f"queued {pid}")

    if not args.wait:
        return 0

    deadline = time.time() + 900
    while time.time() < deadline:
        time.sleep(2)
        with urllib.request.urlopen(f"{COMFY}/history/{pid}", timeout=30) as r:
            h = json.loads(r.read())
        if pid in h:
            rec = h[pid]
            st = rec.get("status", {})
            print("status:", st.get("status_str"), "completed:", st.get("completed"))
            if st.get("status_str") == "error":
                print(json.dumps(st, indent=2)[:3000])
                return 1
            for out in rec.get("outputs", {}).values():
                for img in out.get("images", []):
                    print("saved:", img.get("filename"))
            return 0
    print("timed out")
    return 1


if __name__ == "__main__":
    sys.exit(main())
