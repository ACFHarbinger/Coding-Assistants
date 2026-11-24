#!/usr/bin/env python3
"""Charlotte adapter evaluation harness, CPU part (#165, spike #146).

Never downloads anything and never touches a GPU. Heavy advisory backends
(DINOv2, SigLIP, LPIPS, RT-DETR) are optional: they run only when their weights
already exist under ``--weights`` and the Python packages import; otherwise the
report records ``null`` with a reason. A dependency-free baseline (HSV histogram
intersection) always runs, so the harness is testable here.

Mechanics-only spike: scores are advisory, the owner rates samples 0-4 in Inspect.

    eval_harness.py plan   --out plan.json
    eval_harness.py shared --a arm_a/held_out.json --b arm_b/held_out.json
    eval_harness.py score  --generated DIR --heldout held_out.json --out report.json [--weights DIR]

Generated file names: ``<arm>__<probe>__<seed>.png`` (arm is ``a``, ``b`` or ``base``).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

TRIGGER = "charlotte_rp"
REJECTED = "owner_rejected_as_unusable"
SEEDS = (11, 22, 33)

# Seven probes: prompts are tag-style, safe (T0/T1) wording; no minors, no explicit content.
PROBES: tuple[dict, ...] = (
    {"id": "p1-recall", "trigger": True, "tests": "identity recall on a trained pose",
     "prompt": f"{TRIGGER}, 1girl, solo, standing, officer overcoat, peaked cap, palace corridor"},
    {"id": "p2-unseen-outfit", "trigger": True, "tests": "identity with an unseen outfit",
     "prompt": f"{TRIGGER}, 1girl, solo, casual sweater, jeans, standing, simple background"},
    {"id": "p3-unseen-background", "trigger": True, "tests": "identity with an unseen background",
     "prompt": f"{TRIGGER}, 1girl, solo, uniform, on a snowy mountain road, daylight"},
    {"id": "p4-closeup", "trigger": True, "tests": "face and hair consistency in close-up",
     "prompt": f"{TRIGGER}, 1girl, solo, close-up, portrait, looking at viewer"},
    {"id": "p5-new-pose", "trigger": True, "tests": "pose diversity (asymmetric hair or accessories, no flip)",
     "prompt": f"{TRIGGER}, 1girl, solo, sitting, side view, from behind, full body"},
    {"id": "p6-bleed-control", "trigger": False, "tests": "no-trigger bleed control: the look must NOT appear",
     "prompt": "1girl, solo, standing, simple background"},
    {"id": "p7-multi-character", "trigger": True, "tests": "trigger with another named look in the prompt",
     "prompt": f"{TRIGGER}, 1girl, red hair, green eyes, blue dress, standing, indoor"},
)


def plan() -> dict:
    """The 7-probe grid for both arms plus the base model, three seeds each."""
    cells = [
        {"arm": arm, "probe": p["id"], "seed": s, "file": f"{arm}__{p['id']}__{s}.png"}
        for arm in ("base", "a", "b")
        for p in PROBES
        for s in SEEDS
    ]
    return {"format": "rp-charlotte-eval-plan@1", "trigger": TRIGGER, "seeds": list(SEEDS),
            "probes": list(PROBES), "cells": cells,
            "note": "mechanics-only spike, not a keeper adapter; generation needs the owner's go and a GPU lock"}


def shared_held_out(a_rows: list[dict], b_rows: list[dict]) -> list[str]:
    """Held-out files both arms reserve and neither treats as rejected (the A/B comparison set)."""
    bad = {r["file"] for r in a_rows + b_rows if r.get("owner_status") == REJECTED}
    in_b = {r["file"] for r in b_rows}
    return sorted(r["file"] for r in a_rows if r["file"] in in_b and r["file"] not in bad)


def hsv_hist(path: str | Path, bins: int = 16) -> np.ndarray:
    img = Image.open(path).convert("RGB").resize((128, 128))
    hsv = np.asarray(img.convert("HSV"), dtype=np.uint8)
    h = np.concatenate(
        [np.histogram(hsv[..., i], bins=bins, range=(0, 256))[0].astype(float) for i in range(3)]
    )
    return h / max(h.sum(), 1.0)


def hist_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Histogram intersection in [0, 1] over the concatenated HSV histograms (baseline only)."""
    return float(np.minimum(a, b).sum() / max(a.sum(), 1e-9))


def optional_backends(weights: Path | None) -> dict[str, str | None]:
    """Why each heavy backend is unavailable (None means ready). Never downloads."""
    out: dict[str, str | None] = {}
    for name, sub, mod in (("dinov2", "dinov2", "transformers"), ("siglip", "siglip", "transformers"),
                           ("lpips", "lpips", "lpips"), ("rtdetr", "rtdetr", "transformers")):
        if name == "lpips":  # heads ship in the pip package; the backbone is cached by torchvision
            try:
                __import__("lpips")
                out[name] = None
            except ImportError:
                out[name] = "python package lpips not importable"
            continue
        if weights is None or not (weights / sub).exists():
            out[name] = "weights not found (run fetch_eval_weights.sh after the owner's go)"
            continue
        try:
            __import__(mod)
            out[name] = None
        except ImportError:
            out[name] = f"python package {mod} not importable"
    return out


def parse_name(path: Path) -> tuple[str, str, int]:
    arm, probe, seed = path.stem.split("__")
    return arm, probe, int(seed)


def dinov2_embedder(weights: Path):
    """Returns embed(paths) -> L2-normalised CLS embeddings (numpy), CPU only."""
    import torch
    from transformers import AutoImageProcessor, AutoModel

    proc = AutoImageProcessor.from_pretrained(str(weights / "dinov2"))
    model = AutoModel.from_pretrained(str(weights / "dinov2")).eval()

    def embed(paths: list[str]) -> np.ndarray:
        out = []
        for path in paths:
            inputs = proc(images=Image.open(path).convert("RGB"), return_tensors="pt")
            with torch.no_grad():
                v = model(**inputs).last_hidden_state[:, 0, :][0].numpy()
            out.append(v / np.linalg.norm(v))
        return np.stack(out)

    return embed


def score(generated: Path, heldout: list[dict], weights: Path | None = None) -> dict:
    refs = [(r["file"], hsv_hist(r["file"])) for r in heldout if Path(r["file"]).exists()]
    rows = []
    for img in sorted(generated.glob("*.png")):
        try:
            arm, probe, seed = parse_name(img)
        except ValueError:
            continue
        h = hsv_hist(img)
        sims = sorted(((hist_similarity(h, rh), rf) for rf, rh in refs), reverse=True)
        best = sims[0] if sims else (None, None)
        rows.append({"file": str(img), "arm": arm, "probe": probe, "seed": seed,
                     "hsv_best": None if best[0] is None else round(best[0], 4),
                     "nearest_heldout": best[1]})
    backends = optional_backends(weights)
    if backends.get("dinov2") is None and weights is not None and rows and refs:
        embed = dinov2_embedder(weights)
        ref_e = embed([rf for rf, _ in refs])
        gen_e = embed([r["file"] for r in rows])
        sims = gen_e @ ref_e.T
        for r, row_sims in zip(rows, sims):
            r["dinov2_best"] = round(float(row_sims.max()), 4)
            r["dinov2_mean"] = round(float(row_sims.mean()), 4)
    by: dict[str, dict] = {}
    for r in rows:
        if r["hsv_best"] is not None:
            by.setdefault(f"{r['arm']}/{r['probe']}", {"n": 0, "sum": 0.0})
            by[f"{r['arm']}/{r['probe']}"]["n"] += 1
            by[f"{r['arm']}/{r['probe']}"]["sum"] += r["hsv_best"]
    summary = {k: round(v["sum"] / v["n"], 4) for k, v in sorted(by.items())}
    dino: dict[str, list[float]] = {}
    for r in rows:
        if "dinov2_best" in r:
            dino.setdefault(f"{r['arm']}/{r['probe']}", []).append(r["dinov2_best"])
    dino_summary = {k: round(sum(v) / len(v), 4) for k, v in sorted(dino.items())}
    return {"format": "rp-charlotte-eval-report@1", "advisory": True,
            "backends": backends, "heldout_refs": len(refs),
            "rows": rows, "mean_hsv_best_by_arm_probe": summary,
            "mean_dinov2_best_by_arm_probe": dino_summary,
            "inspect_pairs": [{"a": r["file"], "b": r["nearest_heldout"], "label": f"{r['arm']} {r['probe']} s{r['seed']}"}
                              for r in rows if r["nearest_heldout"]],
            "note": "baseline HSV histogram only unless backends are ready; rate samples 0-4 in Inspect"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("plan"); p.add_argument("--out", type=Path, required=True)
    s = sub.add_parser("shared"); s.add_argument("--a", type=Path, required=True); s.add_argument("--b", type=Path, required=True)
    c = sub.add_parser("score")
    c.add_argument("--generated", type=Path, required=True)
    c.add_argument("--heldout", type=Path, required=True)
    c.add_argument("--out", type=Path, required=True)
    c.add_argument("--weights", type=Path)
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        a.out.write_text(json.dumps(plan(), indent=2) + "\n", encoding="utf-8")
    elif a.cmd == "shared":
        files = shared_held_out(json.loads(a.a.read_text()), json.loads(a.b.read_text()))
        print(len(files)); print("\n".join(files))
    else:
        rep = score(a.generated, json.loads(a.heldout.read_text()), a.weights)
        a.out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        print(f"scored {len(rep['rows'])} images against {rep['heldout_refs']} held-out references")
    return 0


if __name__ == "__main__":
    sys.exit(main())
