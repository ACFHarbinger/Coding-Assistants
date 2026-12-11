#!/usr/bin/env python3
"""Take GPU locks, then become the command, so the locks last exactly as long as it runs.

For a program that does not lock for itself, a model server for instance::

    python3 common/gpu_exec.py --purpose "llama-server" -- llama-server -m model.gguf

It locks every card in ``CUDA_VISIBLE_DEVICES`` (every card when that is unset, or with
``--all``), all together in device order, waiting while someone else holds one. The command
keeps this process id and the open lock files; the locks end when it exits.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from common import gpu_lock  # noqa: E402


def _say(message: str) -> None:
    print(message, file=sys.stderr, flush=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--all", action="store_true", help="lock every card, whatever is visible here")
    parser.add_argument("--purpose", default="", help="written to the holder record")
    parser.add_argument("command", nargs=argparse.REMAINDER, help="the command to run, after --")
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("no command given")
    env = dict(os.environ)
    devices = gpu_lock.visible_devices({} if args.all else None)
    if devices:
        hold = gpu_lock.acquire(devices, purpose=args.purpose,
                                info={"command": Path(command[0]).name}, announce=_say)
        for fd in hold.filenos():
            os.set_inheritable(fd, True)
        claim = hold.child_env()
        env[gpu_lock.HELD_ENV] = claim[gpu_lock.HELD_ENV]
        env[gpu_lock.DEVICES_ENV] = claim[gpu_lock.DEVICES_ENV]
        env.pop(gpu_lock.FD_ENV, None)
    sys.stdout.flush()
    os.execvpe(command[0], command, env)


if __name__ == "__main__":
    sys.exit(main())
