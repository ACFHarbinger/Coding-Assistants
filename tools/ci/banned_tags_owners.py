#!/usr/bin/env python3
"""Pre-commit enforcement: banned-tag paths may only be committed by Kimi or Mistral.

Installed as a local pre-commit hook (see .pre-commit-config.yaml). Exits 1
with a message when a commit touching the deny file, the module, or the guard
test is authored by anyone else. The repository owner is allowed on the deny
file's content (the owner writes the list) — agents other than Kimi/Mistral
are never allowed.
"""

from __future__ import annotations

import re
import subprocess
import sys

ALLOWED = re.compile(r"kimi|mistral|afonso|acfharbinger", re.IGNORECASE)


def main(argv: list[str]) -> int:
    protected = [a for a in argv if a]
    if not protected:
        return 0
    try:
        ident = subprocess.run(
            ["git", "var", "GIT_AUTHOR_IDENT"],
            capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"banned_tags_owners: cannot identify author: {exc}", file=sys.stderr)
        return 1
    if ALLOWED.search(ident):
        return 0
    print(
        "banned_tags_owners: only Kimi or Mistral may commit the banned-tag files:\n  "
        + "\n  ".join(protected),
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
