#!/usr/bin/env python3
"""Commit-msg enforcement: who may commit the protected filter files.

Installed as a local pre-commit hook at the ``commit-msg`` stage (see
.pre-commit-config.yaml), so it sees both the staged files and the commit
message. The protected files are listed in AGENTS.md: the deny file, the
banned-tag module, its guard test, and this hook.

A commit that touches a protected file passes only when BOTH hold:

1. the git author ident is Kimi, Mistral, Rogue Play, or the owner
   (Afonso / ACFHarbinger); and
2. the commit message carries the trailer ``Approved-by: Afonso``.

The owner's identity alone is not enough; the trailer is always required, so
an agent committing under the owner's identity without it is refused.
Commits that touch no protected file always pass.

Limits: the hook cannot verify that the owner really wrote the trailer, and
``git commit --no-verify`` skips it. CODEOWNERS review on GitHub is the
second check.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

# The deny file's path comes from the module, which is the only code that
# names it (enforced by the guard test).
from pipeline.src.filter import banned_tags  # noqa: E402

PROTECTED = (
    Path(banned_tags.DENY_FILE).resolve().relative_to(REPO_ROOT).as_posix(),
    "pipeline/src/filter/banned_tags.py",
    "pipeline/tests/test_banned_tags.py",
    "tools/ci/banned_tags_owners.py",
)
ALLOWED_AUTHOR = re.compile(r"kimi|mistral|rogue[-_ ]play|afonso|acfharbinger", re.IGNORECASE)
APPROVAL = re.compile(r"^approved-by:\s*afonso\b", re.IGNORECASE)


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=True).stdout


def staged_protected() -> list[str]:
    names = _git("diff", "--cached", "--name-only", "--no-renames", "-z").split("\0")
    return [name for name in names if name in PROTECTED]


def has_approval(message: str) -> bool:
    """True when the message's trailer block has ``Approved-by: Afonso``."""
    body = "\n".join(line for line in message.splitlines() if not line.startswith("#"))
    try:
        trailers = subprocess.run(
            ["git", "interpret-trailers", "--parse"],
            input=body, capture_output=True, text=True, check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        return False
    return any(APPROVAL.match(line.strip()) for line in trailers.splitlines())


def main(argv: list[str]) -> int:
    try:
        protected = staged_protected()
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"banned_tags_owners: cannot list staged files: {exc}", file=sys.stderr)
        return 1
    if not protected:
        return 0
    if not argv:
        print("banned_tags_owners: no commit message file given", file=sys.stderr)
        return 1
    try:
        with open(argv[0], encoding="utf-8") as handle:
            message = handle.read()
        ident = _git("var", "GIT_AUTHOR_IDENT")
    except (OSError, subprocess.CalledProcessError) as exc:
        print(f"banned_tags_owners: cannot read author or message: {exc}", file=sys.stderr)
        return 1
    if ALLOWED_AUTHOR.search(ident) and has_approval(message):
        return 0
    print(
        "banned_tags_owners: the protected filter files (see AGENTS.md) may only be "
        "committed by Kimi, Mistral, Rogue Play or the owner, and the commit message "
        "must carry the trailer 'Approved-by: Afonso':\n  " + "\n  ".join(protected),
        file=sys.stderr,
    )
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
