#!/usr/bin/env python3
"""Pre-commit enforcement: who may commit the protected filter files.

Installed as a local pre-commit hook (see .pre-commit-config.yaml). The
protected files are listed in AGENTS.md: the deny file, the banned-tag module,
its guard test, and this hook. Allowed commit authors, matched on the git
author ident: Kimi, Mistral and Rogue Play (each only with the owner's
explicit approval, which this hook cannot see), and the owner (Afonso /
ACFHarbinger). Any other author makes the hook exit 1.

Known limitation: the hook checks only the author ident, so any agent that
commits under the owner's identity passes.
"""

from __future__ import annotations

import re
import subprocess
import sys

ALLOWED = re.compile(r"kimi|mistral|rogue[-_ ]play|afonso|acfharbinger", re.IGNORECASE)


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
        "banned_tags_owners: only Kimi, Mistral, Rogue Play or the owner may commit "
        "the protected filter files (see AGENTS.md):\n  "
        + "\n  ".join(protected),
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
