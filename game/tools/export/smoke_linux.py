"""Run the exported Linux game in isolation and check its imported resources."""

import argparse
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path


def run(command: list[str], concepts: Path) -> None:
    excluded = set()
    for sidecar in concepts.rglob("*.import"):
        excluded.update(re.findall(r'"res://\.godot/imported/([^"]+)"', sidecar.read_text()))
    if not excluded:
        raise ValueError(f"no concept import targets found under {concepts}")

    with tempfile.TemporaryDirectory(prefix="rp-packaged-smoke-") as scratch:
        result = subprocess.run(
            [*command, "--headless", "--", "--packaged-smoke"],
            cwd=scratch,
            env={
                **os.environ,
                "XDG_DATA_HOME": scratch,
                "XDG_CONFIG_HOME": scratch,
                "XDG_CACHE_HOME": scratch,
            },
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            timeout=60,
        )

    lines = result.stdout.splitlines()
    imports = {line.removeprefix("PACK_IMPORT ") for line in lines if line.startswith("PACK_IMPORT ")}
    for line in lines:
        if not line.startswith("PACK_IMPORT "):
            print(line)
    engine_error = any(line.startswith(("ERROR:", "SCRIPT ERROR:")) for line in lines)
    if result.returncode or engine_error or "playtest_smoke: PASS" not in lines or not imports:
        raise ValueError(f"packaged smoke did not finish successfully (exit {result.returncode})")
    leaked = imports & excluded
    if leaked:
        raise ValueError("packaged concept imports: " + ", ".join(sorted(leaked)))
    print(f"Checked {len(imports)} packaged imports against {len(excluded)} concept targets.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    args = parser.parse_args()
    try:
        run([str(args.binary.resolve())], Path(__file__).resolve().parents[2] / "art/concepts")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        sys.exit(str(error))
