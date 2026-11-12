#!/usr/bin/env python3
"""Positive-prompt checks for a generation round.

The positive prompt must say the figure is an original, clearly adult character.
Minor-coded words are rejected in the positive prompt. Put them in the negative
prompt if a local model needs them, which is what prompts/_style.json already
does. This is not a filter bypass. A blocked hosted prompt is reworded as a
garment and a pose, or the round moves to the local ComfyUI stack.
"""

import re

ADULT_MARK = "clearly adult"
ORIGINAL_MARK = "original character"

# Word-boundary tokens. "minor" is included because this project treats it as
# a minor-coded tag in the LoRA deny list and the shared negative block.
DENY_RE = re.compile(
    r"\b(loli|shota|underage|childlike|chibi|schoolgirl|schoolboy|"
    r"teenager|teen|minor|juvenile|preteen|pre-teen)\b",
    re.IGNORECASE,
)

SECRET_RE = re.compile(r"(?:sk-|xai-|Bearer\s+)[A-Za-z0-9_\-]{12,}")


def check_positive_prompt(prompt):
    """Return a list of problems. Empty means the prompt may be logged."""
    problems = []
    if not isinstance(prompt, str) or not prompt.strip():
        return ["prompt is empty"]
    if SECRET_RE.search(prompt):
        problems.append("prompt looks like it contains an API key; refuse to log it")
    lowered = prompt.lower()
    if ADULT_MARK not in lowered:
        problems.append(f'positive prompt must include "{ADULT_MARK}"')
    if ORIGINAL_MARK not in lowered:
        problems.append(f'positive prompt must include "{ORIGINAL_MARK}"')
    denied = sorted({match.group(0).lower() for match in DENY_RE.finditer(prompt)})
    if denied:
        problems.append(
            "positive prompt contains minor-coded words: " + ", ".join(denied)
        )
    return problems
