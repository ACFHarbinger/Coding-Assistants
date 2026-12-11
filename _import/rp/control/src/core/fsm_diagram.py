"""Mermaid ``stateDiagram-v2`` generated from a :class:`~src.core.fsm.Machine` table.

A doc embeds the block between ``<!-- fsm-diagram:begin NAME -->`` and
``<!-- fsm-diagram:end -->``; ``--check`` fails when it differs from the generated one and
``--write`` regenerates it. Run from ``control/``::

    python -m src.core.fsm_diagram --check ../docs/planning/state-machines.md
    python -m src.core.fsm_diagram --write ../docs/planning/state-machines.md
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

from src.core.fsm import Machine

FENCE = "```"
_BLOCK = re.compile(
    r"(?P<head><!-- fsm-diagram:begin (?P<name>[A-Za-z0-9_]+) -->\n)"
    r"(?P<body>.*?)"
    r"(?P<tail><!-- fsm-diagram:end -->)",
    re.DOTALL,
)


def mermaid(machine: Machine) -> str:
    """Deterministic diagram: initial arrow, edges sorted by (from, to), terminal exits sorted."""
    lines = ["stateDiagram-v2", f"    [*] --> {machine.initial}"]
    lines += [f"    {s} --> {t}" for s, t in machine.edges()]
    lines += [f"    {s} --> [*]" for s in sorted(machine.terminal)]
    return "\n".join(lines)


def render_block(machine: Machine) -> str:
    return f"{FENCE}mermaid\n{mermaid(machine)}\n{FENCE}\n"


def machines() -> Mapping[str, Machine]:
    """Machines a doc may name; the name is the module-level constant's name."""
    from src.core.fsm import WORKBENCH_RUN_MACHINE
    from src.core.run_attempts import RUN_ATTEMPT_MACHINE
    from src.dashboard.overseer.tasks import TASK_MACHINE
    from src.dashboard.research.runs import LAUNCHER_FSM

    return {"TASK_MACHINE": TASK_MACHINE, "LAUNCHER_FSM": LAUNCHER_FSM,
            "WORKBENCH_RUN_MACHINE": WORKBENCH_RUN_MACHINE,
            "RUN_ATTEMPT_MACHINE": RUN_ATTEMPT_MACHINE}


def regenerate(text: str, known: Mapping[str, Machine] | None = None) -> str:
    """``text`` with every marked block replaced by its generated diagram."""
    table = known if known is not None else machines()

    def sub(m: re.Match) -> str:
        name = m.group("name")
        if name not in table:
            raise KeyError(f"fsm-diagram: unknown machine {name!r}")
        return m.group("head") + render_block(table[name]) + m.group("tail")

    return _BLOCK.sub(sub, text)


def stale_blocks(text: str, known: Mapping[str, Machine] | None = None) -> list[str]:
    """Names of marked blocks whose body differs from the generated one (none marked = error)."""
    table = known if known is not None else machines()
    found = list(_BLOCK.finditer(text))
    if not found:
        raise ValueError("fsm-diagram: no marked block in the document")
    return [m.group("name") for m in found
            if m.group("name") not in table or m.group("body") != render_block(table[m.group("name")])]


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m src.core.fsm_diagram", description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", metavar="DOC", help="exit 1 if a marked block is stale")
    mode.add_argument("--write", metavar="DOC", help="regenerate the marked blocks in place")
    args = parser.parse_args(argv)
    path = Path(args.check or args.write)
    text = path.read_text(encoding="utf-8")
    try:
        if args.check:
            stale = stale_blocks(text)
            if stale:
                print(f"stale diagram block(s) in {path}: {', '.join(stale)}; run --write", file=sys.stderr)
                return 1
            print(f"{path}: diagram blocks are current")
            return 0
        path.write_text(regenerate(text), encoding="utf-8")
    except (KeyError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 2
    print(f"{path}: regenerated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
