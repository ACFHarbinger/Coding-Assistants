"""``ca`` entry point (``crates/cli/src/main.rs``): parse, run, print ``Error: ..`` on failure.

The hub home is ``--home``, else ``CA_HOME`` (clap reads it as the ``--home`` default), else
``paths.data_root()``. Rust's last fallback is ``~/.coding-assistants``; the Python side keeps
its data under ``$ROGUE_PLAY_DATA/ca`` (plan D6), so only that fallback differs.
"""

from __future__ import annotations

import contextlib
import os
import sys
from dataclasses import dataclass
from pathlib import Path, PurePath
from typing import Mapping, Sequence, TextIO

from src.agents import paths
from src.agents.cli import clap, spec
from src.agents.cli.errors import CliError, os_error_text, report
from src.agents.cli.output import lossy
from src.agents.store.errors import StoreError
from src.agents.sync.errors import SyncError
from src.shared.errors import JobError


@dataclass
class Io:
    """The process streams and environment a command sees (tests pass their own)."""

    stdin: TextIO
    stdout: TextIO
    stderr: TextIO
    env: Mapping[str, str]
    cwd: Path


_TREE: clap.Command | None = None


def tree() -> clap.Command:
    global _TREE
    if _TREE is None:
        _TREE = spec.build()
    return _TREE


class HomePath(type(Path())):  # type: ignore[misc]
    """The ``--home`` ``PathBuf``: used as given, so it prints as typed (``./h/``, `` ``) where
    ``Path`` would normalise it. Paths joined onto it are ordinary.

    ``str()`` is ``to_string_lossy`` (what Rust prints and stores); ``os.fspath()`` keeps the
    argv bytes for the filesystem. It compares and hashes as the normalised ``Path``
    (``HomePath.literal('./h/') == Path('h')``).
    """

    _raw: str | None = None

    @classmethod
    def literal(cls, raw: str) -> HomePath:
        home = cls(raw)
        home._raw = raw
        return home

    def __str__(self) -> str:
        return lossy(self._raw) if self._raw is not None else super().__str__()

    def __fspath__(self) -> str:
        return self._raw if self._raw is not None else super().__str__()

    def plain(self) -> Path:
        """The same path as an ordinary, normalised ``Path``."""
        return Path(super().__str__())

    def __eq__(self, other: object) -> bool:
        if isinstance(other, HomePath):
            other = other.plain()
        return self.plain() == other if isinstance(other, PurePath) else NotImplemented

    def __hash__(self) -> int:
        return hash(self.plain())

    def __lt__(self, other: object) -> bool:
        return self.plain() < (other.plain() if isinstance(other, HomePath) else other)

    def __le__(self, other: object) -> bool:
        return self.plain() <= (other.plain() if isinstance(other, HomePath) else other)

    def __gt__(self, other: object) -> bool:
        return self.plain() > (other.plain() if isinstance(other, HomePath) else other)

    def __ge__(self, other: object) -> bool:
        return self.plain() >= (other.plain() if isinstance(other, HomePath) else other)


def resolve_home(matches: clap.Matches) -> Path:
    """``cli.home.unwrap_or_else(default_home)``: ``--home`` / ``CA_HOME`` literally."""
    home = matches.get("home")
    if home is not None:
        return HomePath.literal(str(home))
    return paths.data_root()


def main(argv: Sequence[str] | None = None, *, stdin: TextIO | None = None, stdout: TextIO | None = None,
         stderr: TextIO | None = None, env: Mapping[str, str] | None = None, cwd: Path | None = None) -> int:
    """Run ``ca`` once; returns the exit code (0, 1 for a command error, 2 for a usage error)."""
    args = list(sys.argv[1:] if argv is None else argv)
    io = Io(stdin or sys.stdin, stdout or sys.stdout, stderr or sys.stderr,
            os.environ if env is None else env, cwd or Path.cwd())
    try:
        matches = clap.parse(tree(), args, env=io.env)
    except clap.ClapError as err:
        (io.stdout if err.to_stdout else io.stderr).write(err.text)
        io.stdout.flush()
        io.stderr.flush()
        return err.exit_code
    from src.agents.cli import command

    try:
        # Store code warns on sys.stderr (Rust's eprintln!); keep that on this run's stderr.
        with contextlib.redirect_stderr(io.stderr):
            command.run(matches, resolve_home(matches), io)
    except (CliError, StoreError, SyncError, JobError) as err:
        io.stdout.flush()
        io.stderr.write(lossy(report(err)))
        io.stderr.flush()
        return 1
    except OSError as err:
        io.stdout.flush()
        io.stderr.write(lossy(report(CliError(os_error_text(err)))))
        io.stderr.flush()
        return 1
    except KeyboardInterrupt:
        return 130
    io.stdout.flush()
    return 0
