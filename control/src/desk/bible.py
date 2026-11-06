"""The T0 rules the desk shows beside the style block. Read-only."""

from __future__ import annotations

import json

from src.artlab.jobs import repo_root
from src.desk.scope import deny_tags


def bible() -> dict:
    style_path = repo_root() / "game" / "tools" / "art" / "comfyui" / "prompts" / "_style.json"
    style = json.loads(style_path.read_text(encoding="utf-8"))
    return {
        "tier": "T0",
        "rules": [
            "Prototype assets are tier T0: no nudity and no sexual content.",
            "Every character is an adult.",
            "Generation is the owner's run. The desk records the batch command and does not start it.",
            "A local model may draft words. It does not keep, reject, or rate an image.",
            "Kept files stay under $ROGUE_PLAY_DATA. The desk does not write into game/.",
        ],
        "style_prefix": str(style.get("positive_prefix") or ""),
        "negative_block": str(style.get("negative_block") or ""),
        "deny_tags": deny_tags(),
    }
