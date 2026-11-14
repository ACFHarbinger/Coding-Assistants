"""The T0 rules the desk shows. Read-only."""

from __future__ import annotations


def bible() -> dict:
    return {
        "tier": "T0",
        "rules": [
            "Prototype assets are tier T0: no nudity and no sexual content.",
            "Every character is an adult.",
            "Generation is the owner's run. The desk records the batch command and does not start it.",
            "A local model may draft words. It does not keep, reject, or rate an image.",
            "Kept files stay under $ROGUE_PLAY_DATA. The desk does not write into game/.",
        ],
    }
