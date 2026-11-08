#!/usr/bin/env python3
"""Cut a character out of a plain-background render and composite it on a separate scene (RP-36).

Why: when figure and room are rendered together (or the room is repainted around the figure
and the result is resampled), colour bleeds across the silhouette and the edge goes soft. Here
the figure is rendered alone on a neutral grey backdrop, matted with BiRefNet, and placed over a
room that was rendered without her. The cutout is also saved as an RGBA asset.

Steps per image:
  1. ComfyUI job: BiRefNet matte (soft alpha) for the input render.
  2. ComfyUI job: scene render with no figure (once per --seed/--scene), scaled to the figure size.
  3. Local (Pillow + numpy): clean the alpha (1 px erode, small feather), soften the room's
     saturation, add a soft contact shadow, composite, and write PNG + RGBA cutout.
It also prints objective numbers only (saturation, and the colour gap across the silhouette).

Run (Pillow, numpy and scipy are needed; use uv, never pip):
  uv run --no-project --with pillow --with numpy --with scipy python compose_asset.py \\
      --scene hall --out-dir game/build/art_samples/work/compose in1.png in2.png
"""

import argparse
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage

import run_batch as rb
from bg_pass import NEGATIVE, REPO, SAMPLES, SCENES


def fetch(base_url, image):
    query = urllib.parse.urlencode({"filename": image["filename"], "subfolder": image.get("subfolder", ""),
                                    "type": image.get("type", "output")})
    with urllib.request.urlopen(f"{base_url}/view?{query}", timeout=120) as response:
        return response.read()


def run_graph(base_url, graph, save_id):
    _pid, outputs = rb.run_job(base_url, graph)
    return fetch(base_url, outputs[save_id]["images"][0])


def matte_graph(image_name):
    return {
        "img": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "bgm": {"class_type": "LoadBackgroundRemovalModel", "inputs": {"bg_removal_name": "birefnet.safetensors"}},
        "fg": {"class_type": "RemoveBackground", "inputs": {"bg_removal_model": ["bgm", 0], "image": ["img", 0]}},
        "m": {"class_type": "MaskToImage", "inputs": {"mask": ["fg", 0]}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["m", 0], "filename_prefix": "rp36_matte"}},
    }


def scene_graph(scene, seed, width, height, out_w, out_h):
    return {
        "ckpt": {"class_type": "CheckpointLoaderSimple", "inputs": {"ckpt_name": "Illustrious-XL-v2.0.safetensors"}},
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "sdxl_vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": SCENES[scene], "clip": ["ckpt", 1]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {
            "text": NEGATIVE + ", oversaturated, neon, vivid colors, high saturation", "clip": ["ckpt", 1]}},
        "lat": {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}},
        "ks": {"class_type": "KSampler", "inputs": {
            "model": ["ckpt", 0], "positive": ["pos", 0], "negative": ["neg", 0], "latent_image": ["lat", 0],
            "seed": seed, "steps": 30, "cfg": 5.5, "sampler_name": "dpmpp_2m", "scheduler": "karras", "denoise": 1.0}},
        "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}},
        "up": {"class_type": "ImageScale", "inputs": {
            "image": ["dec", 0], "upscale_method": "lanczos", "width": out_w, "height": out_h, "crop": "disabled"}},
        "save": {"class_type": "SaveImage", "inputs": {"images": ["up", 0], "filename_prefix": "rp36_scene"}},
    }


def keep_figure(a, margin=0.04, min_area=0.004):
    """Zero a border margin (render frames/lines live there) and drop small stray components."""
    h, w = a.shape
    my, mx = int(h * margin), int(w * margin)
    a = a.copy()
    a[:my, :] = 0
    a[h - my:, :] = 0
    a[:, :mx] = 0
    a[:, w - mx:] = 0
    labels, n = ndimage.label(a > 0.5)
    if n:
        areas = ndimage.sum(np.ones_like(a), labels, index=range(1, n + 1))
        for i, area in enumerate(areas, 1):
            if area < min_area * h * w:
                a[labels == i] = 0
    return a


def clean_alpha(matte, erode_px, feather):
    a = keep_figure(np.asarray(matte.convert("L")).astype(np.float32) / 255.0)
    a = np.clip((a - 0.08) / 0.84, 0, 1)
    img = Image.fromarray((a * 255).astype(np.uint8))
    if erode_px > 0:
        img = img.filter(ImageFilter.MinFilter(2 * erode_px + 1))
    if feather > 0:
        img = img.filter(ImageFilter.GaussianBlur(feather))
    return np.asarray(img).astype(np.float32) / 255.0


def scale_saturation(rgb, factor):
    hsv = np.asarray(Image.fromarray(rgb.astype(np.uint8)).convert("HSV")).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * factor, 0, 255)
    return np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB")).astype(np.float32)


def contact_shadow(alpha, strength, drop, blur):
    h, w = alpha.shape
    shifted = np.zeros_like(alpha)
    shifted[drop:, :] = alpha[: h - drop, :]
    img = Image.fromarray((shifted * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(blur))
    return np.asarray(img).astype(np.float32) / 255.0 * strength


def sat_stats(rgb_u8):
    arr = np.asarray(Image.fromarray(rgb_u8).convert("HSV")).astype(np.float32) / 255.0
    s, v = arr[..., 1], arr[..., 2]
    keep = v > 0.15
    return float(s[keep].mean()), float((s[keep] > 0.8).mean())


def edge_gap(rgb, alpha, band=4):
    """Mean colour distance (0-255 scale) between a ring inside and a ring outside the silhouette."""
    mask = Image.fromarray(((alpha > 0.5) * 255).astype(np.uint8))
    inner = np.asarray(mask.filter(ImageFilter.MinFilter(2 * band + 1))) > 0
    outer = np.asarray(mask.filter(ImageFilter.MaxFilter(2 * band + 1))) > 0
    ring_in = (np.asarray(mask) > 0) & ~inner
    ring_out = outer & ~(np.asarray(mask) > 0)
    if ring_in.sum() == 0 or ring_out.sum() == 0:
        return 0.0
    return float(np.linalg.norm(rgb[ring_in].mean(0) - rgb[ring_out].mean(0)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--scene", choices=sorted(SCENES), default="hall")
    ap.add_argument("--seed", type=int, default=2026111001, help="scene seed")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8188")
    ap.add_argument("--erode", type=int, default=1, help="matte erode in px to drop the grey fringe")
    ap.add_argument("--feather", type=float, default=0.8)
    ap.add_argument("--bg-sat", type=float, default=0.8, help="saturation multiplier for the room")
    ap.add_argument("--shadow", type=float, default=0.35)
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    if out != SAMPLES and SAMPLES not in out.parents:
        sys.exit("compose_asset: --out-dir must be under game/build/art_samples/")
    out.mkdir(parents=True, exist_ok=True)

    scenes = {}
    for src in args.images:
        src = Path(src)
        fg = Image.open(src).convert("RGB")
        w, h = fg.size
        started = time.time()
        matte = Image.open(__import__("io").BytesIO(
            run_graph(args.base_url, matte_graph(rb.comfy_upload_image(args.base_url, src)), "save")))
        if matte.size != fg.size:
            matte = matte.resize(fg.size, Image.LANCZOS)
        if (w, h) not in scenes:
            scenes[(w, h)] = Image.open(__import__("io").BytesIO(run_graph(
                args.base_url, scene_graph(args.scene, args.seed, 832, 1344, w, h), "save"))).convert("RGB")
        bg = np.asarray(scenes[(w, h)]).astype(np.float32)
        alpha = clean_alpha(matte, args.erode, args.feather)
        bg = scale_saturation(bg, args.bg_sat)
        shadow = contact_shadow(alpha, args.shadow, drop=max(8, h // 160), blur=max(6, h // 120))
        bg = bg * (1 - shadow[..., None] * (1 - alpha[..., None]))
        fgf = np.asarray(fg).astype(np.float32)
        comp = fgf * alpha[..., None] + bg * (1 - alpha[..., None])
        comp_u8 = np.clip(comp, 0, 255).astype(np.uint8)
        stem = src.stem
        Image.fromarray(comp_u8).save(out / f"{stem}__composed.png")
        rgba = np.dstack([fgf, alpha * 255]).astype(np.uint8)
        Image.fromarray(rgba, "RGBA").save(out / f"{stem}__cutout.png")
        s_mean, s_hi = sat_stats(comp_u8)
        gap_before = edge_gap(fgf, keep_figure(np.asarray(matte.convert("L")).astype(np.float32) / 255.0))
        gap_after = edge_gap(comp, alpha)
        print(f"{(out / (stem + '__composed.png')).relative_to(REPO)}  S_mean={s_mean:.3f} sat>0.8={s_hi:.3f} "
              f"edge_gap {gap_before:.1f} -> {gap_after:.1f} ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
