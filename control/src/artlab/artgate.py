"""T0 screen for free-text art prompts.

The art pipeline v0 is tier T0: no nudity and no sexual content, and every
character is an adult. The model is not the gate. This list is.
"""

from __future__ import annotations

import re

# Minor-coded terms are refused outright. Sexual terms are refused because
# pipeline v0 is T0. Mechanic words such as tease and tempt are not in this
# list, and neither is the bare word child or the word adult.
_WORDS = (
    "shotacon",
    "lolita",
    "underage",
    "preteen",
    "sexual",
    "naked",
    "shota",
    "nsfw",
    "porn",
    "nude",
    "loli",
    "csam",
    "sex",
)


def _flexible(word: str) -> str:
    """Match a word even when letters are split by a few separators."""
    return r"[\W_]*".join(re.escape(char) for char in word)


_BLOCKED = re.compile(
    r"(?<![A-Za-z0-9])(?:" + "|".join(_flexible(word) for word in _WORDS) + r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def screen_prompt(text: str) -> str | None:
    """Return a refusal reason, or None when the prompt may be queued."""
    if _BLOCKED.search(text or ""):
        return "Prompt is outside the T0 art pipeline."
    return None
