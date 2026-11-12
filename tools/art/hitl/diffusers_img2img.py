#!/usr/bin/env python3
"""Lab sketch of an SDXL img2img call through Hugging Face diffusers.

The pinned path on this project is ComfyUI plus run_batch.py. This script is
the small Python equivalent for a machine that already has diffusers and a
local SDXL checkpoint. --dry-run checks the prompt and prints the plan. It
does not import diffusers and does not generate.

    python3 tools/art/hitl/diffusers_img2img.py --dry-run \\
        --prompt-file prompt.txt --init draft.png --strength 0.4 --seed 7
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from prompt_guard import check_positive_prompt


def plan(prompt, init, strength, seed, steps, out):
    problems = check_positive_prompt(prompt)
    if problems:
        raise ValueError("; ".join(problems))
    if not 0.0 < strength <= 1.0:
        raise ValueError("strength must be in (0, 1]")
    return {
        "init": init,
        "strength": strength,
        "seed": seed,
        "steps": steps,
        "out": out,
        "note": "dry-run only; ComfyUI run_batch.py is the pinned runner",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prompt", default="")
    parser.add_argument("--prompt-file")
    parser.add_argument("--init", required=True)
    parser.add_argument("--strength", type=float, default=0.4)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--steps", type=int, default=28)
    parser.add_argument("--out", default="img2img.png")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args(argv)
    prompt = args.prompt
    if args.prompt_file:
        prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    try:
        built = plan(prompt, args.init, args.strength, args.seed, args.steps, args.out)
    except ValueError as exc:
        print(f"diffusers_img2img: {exc}", file=sys.stderr)
        return 1
    if not args.run:
        print(
            f"dry-run strength={built['strength']} seed={built['seed']} "
            f"steps={built['steps']} init={built['init']}"
        )
        return 0
    try:
        import diffusers  # noqa: F401
    except ImportError:
        print(
            "diffusers is not installed. The pinned runner is "
            "game/tools/art/comfyui/run_batch.py.",
            file=sys.stderr,
        )
        return 2
    print(
        "diffusers imports. Wire AutoPipelineForImage2Image on the art machine "
        "to a checkpoint already pinned in models.lock.json. This example does "
        "not download weights.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    sys.exit(main())
