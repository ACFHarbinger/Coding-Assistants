#!/usr/bin/env python3
"""RP-35 background pass: keep the figure, regenerate only the room around her.

BiRefNet (ComfyUI's RemoveBackground) gives a person mask. The mask is grown a few
pixels, inverted, and used as a latent noise mask so only the background is resampled
from a "no humans" scene prompt. The original figure pixels are then composited back
over the result, so the character is unchanged. Outputs go under
game/build/art_samples/ only; provenance.jsonl is never touched.

    bg_pass.py --variant gothic --seed 2026110801 --out-dir DIR --base-url URL IMG...
"""

import argparse
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[4]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from pipeline.src.assets import _paths  # noqa: E402
from pipeline.src.assets.images import run_batch as rb  # noqa: E402

REPO = _paths.REPO_ROOT
SAMPLES = (REPO / "game" / "build" / "art_samples").resolve()

SCENES = {
    "boudoir": (
        "masterpiece, best quality, no humans, scenery, empty luxurious dark purple gothic "
        "boudoir, heavy velvet drapes, ornate gold candelabras with warm candlelight, "
        "polished dark marble floor with soft reflections, a few rose petals on the floor, "
        "soft purple and warm amber lighting, "
        "depth of field, blurry background, bokeh, painterly, muted colors"
    ),
    "hall": (
        "masterpiece, best quality, no humans, scenery, empty grand gothic hall interior, "
        "tall stone arches, tall stained glass windows with soft light, dark grey flagstone "
        "floor with clear square tiles in "
        "perspective, matte stone, no reflections, dim warm candlelight, muted desaturated colors, "
        "grey-violet stone, depth of field, blurry background, bokeh"
    ),
    "gothic": (
        "masterpiece, best quality, no humans, scenery, empty gothic dungeon hall interior, "
        "tall dark purple stone arches, black and white checkered marble floor, "
        "glowing purple crystal lanterns, iron chains hanging from the ceiling, "
        "deep red velvet drapes, a few drifting crimson rose petals, volumetric purple light, "
        "dark moody atmosphere, detailed background, depth of field"
    ),
}
NEGATIVE = (
    "1girl, 2girls, person, people, woman, human, character, figure, face, hands, body, "
    "text, watermark, signature, frame, border, card frame, cluttered, lowres, bad quality, "
    "worst quality, jpeg artifacts, blurry, pipe, cylinder, glass cup, goblet, jar, bottle, table"
)


def graph_for(image_name, scene, seed, denoise, grow, opening=0):
    g = {
        "ckpt": {
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "Illustrious-XL-v2.0.safetensors"},
        },
        "vae": {"class_type": "VAELoader", "inputs": {"vae_name": "sdxl_vae.safetensors"}},
        "pos": {"class_type": "CLIPTextEncode", "inputs": {"text": scene, "clip": ["ckpt", 1]}},
        "neg": {"class_type": "CLIPTextEncode", "inputs": {"text": NEGATIVE, "clip": ["ckpt", 1]}},
        "img": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "bgm": {
            "class_type": "LoadBackgroundRemovalModel",
            "inputs": {"bg_removal_name": "birefnet.safetensors"},
        },
        "fg": {
            "class_type": "RemoveBackground",
            "inputs": {"bg_removal_model": ["bgm", 0], "image": ["img", 0]},
        },
        "fg_grow": {
            "class_type": "GrowMask",
            "inputs": {"mask": ["fg", 0], "expand": grow, "tapered_corners": True},
        },
        "bg": {"class_type": "InvertMask", "inputs": {"mask": ["fg_grow", 0]}},
        "enc": {"class_type": "VAEEncode", "inputs": {"pixels": ["img", 0], "vae": ["vae", 0]}},
        "lat": {
            "class_type": "SetLatentNoiseMask",
            "inputs": {"samples": ["enc", 0], "mask": ["bg", 0]},
        },
        "ks": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["ckpt", 0],
                "positive": ["pos", 0],
                "negative": ["neg", 0],
                "latent_image": ["lat", 0],
                "seed": seed,
                "steps": 30,
                "cfg": 6.0,
                "sampler_name": "dpmpp_2m",
                "scheduler": "karras",
                "denoise": denoise,
            },
        },
        "dec": {"class_type": "VAEDecode", "inputs": {"samples": ["ks", 0], "vae": ["vae", 0]}},
        "fg_img": {"class_type": "MaskToImage", "inputs": {"mask": ["fg_grow", 0]}},
        "fg_blur": {
            "class_type": "ImageBlur",
            "inputs": {"image": ["fg_img", 0], "blur_radius": 7, "sigma": 3.5},
        },
        "fg_soft": {
            "class_type": "ImageToMask",
            "inputs": {"image": ["fg_blur", 0], "channel": "red"},
        },
        "comp": {
            "class_type": "ImageCompositeMasked",
            "inputs": {
                "destination": ["dec", 0],
                "source": ["img", 0],
                "x": 0,
                "y": 0,
                "resize_source": False,
                "mask": ["fg_soft", 0],
            },
        },
        "save": {
            "class_type": "SaveImage",
            "inputs": {"images": ["comp", 0], "filename_prefix": "rp35_bg"},
        },
        "mask_preview": {"class_type": "MaskToImage", "inputs": {"mask": ["bg", 0]}},
        "save_mask": {
            "class_type": "SaveImage",
            "inputs": {"images": ["mask_preview", 0], "filename_prefix": "rp35_bgmask"},
        },
    }
    if opening:
        # morphological opening: erode then grow, so thin structures (card-frame lines,
        # stray strands) drop out of the figure mask and get repainted with the room
        g["fg_erode"] = {
            "class_type": "GrowMask",
            "inputs": {"mask": ["fg", 0], "expand": -opening, "tapered_corners": True},
        }
        g["fg_grow"]["inputs"] = {
            "mask": ["fg_erode", 0],
            "expand": opening + grow,
            "tapered_corners": True,
        }
    return g


def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    ap.add_argument("images", nargs="+")
    ap.add_argument("--variant", choices=sorted(SCENES), default="boudoir")
    ap.add_argument("--seed", type=int, default=2026110801)
    ap.add_argument("--denoise", type=float, default=0.97)
    ap.add_argument("--grow", type=int, default=8)
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8188")
    ap.add_argument(
        "--opening",
        type=int,
        default=0,
        help="erode then grow by N px to drop thin lines such as frames",
    )
    ap.add_argument(
        "--save-mask", action="store_true", help="also save the background mask preview"
    )
    args = ap.parse_args()
    out = Path(args.out_dir).resolve()
    if out != SAMPLES and SAMPLES not in out.parents:
        sys.exit("bg_pass: --out-dir must be under game/build/art_samples/")
    out.mkdir(parents=True, exist_ok=True)
    for image_path in args.images:
        src = Path(image_path)
        name = rb.comfy_upload_image(args.base_url, src)
        graph = graph_for(
            name, SCENES[args.variant], args.seed, args.denoise, args.grow, args.opening
        )
        if not args.save_mask:
            del graph["save_mask"], graph["mask_preview"]
        started = time.time()
        _pid, outputs = rb.run_job(args.base_url, graph)
        for node_id, node in graph.items():
            if node["class_type"] != "SaveImage":
                continue
            for image in outputs.get(node_id, {}).get("images", []):
                import urllib.parse
                import urllib.request

                query = urllib.parse.urlencode(
                    {
                        "filename": image["filename"],
                        "subfolder": image.get("subfolder", ""),
                        "type": image.get("type", "output"),
                    }
                )
                with urllib.request.urlopen(
                    f"{args.base_url}/view?{query}", timeout=120
                ) as response:
                    data = response.read()
                suffix = "_mask" if node_id == "save_mask" else ""
                target = out / f"{src.stem}__bg-{args.variant}{suffix}.png"
                target.write_bytes(data)
                print(f"{target.relative_to(REPO)} ({time.time() - started:.0f}s)")


if __name__ == "__main__":
    main()
