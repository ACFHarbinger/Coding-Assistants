"""Settle a tiny CONFIGURE_DEPENDS Ninja tree for the sanitizer baseline test.

Offline tests under game/tests/tools do not invoke ninja. The cmake-native-tests
job installs ninja-build for its build steps, and this helper is what uses it:
dry-run cannot restat the glob, so the fixture has to be a real Ninja build.

Exit 77 when ninja or a C compiler is missing. Writes ninja-bin.txt (directory
to put on PATH) and dry-run.out (the dry-run transcript) under the given root.
"""

import os
from pathlib import Path
import shutil
import subprocess
import sys


def find_ninja():
    found = shutil.which("ninja")
    if found:
        return found
    cache = Path.home() / ".cache" / "uv"
    if not cache.is_dir():
        return None
    for path in sorted(cache.glob("archive-v0/*/ninja-*.data/scripts/ninja")):
        if os.access(path, os.X_OK):
            return str(path)
    return None


def main():
    if len(sys.argv) != 2:
        print("usage: settle_ninja_glob_fixture.py ROOT", file=sys.stderr)
        return 2
    ninja = find_ninja()
    if ninja is None:
        print("ninja is not installed", file=sys.stderr)
        return 77
    compiler = shutil.which("gcc") or shutil.which("cc")
    if compiler is None:
        print("a C compiler is not installed", file=sys.stderr)
        return 77
    root = Path(sys.argv[1])
    source = root / "fixture"
    (source / "src").mkdir(parents=True)
    (source / "CMakeLists.txt").write_text(
        "\n".join(
            [
                "cmake_minimum_required(VERSION 3.16)",
                "project(globcheck C)",
                "file(GLOB sources CONFIGURE_DEPENDS",
                '  "${CMAKE_CURRENT_SOURCE_DIR}/src/*.c")',
                "add_executable(rp_sim ${sources})",
                "set_target_properties(rp_sim PROPERTIES",
                '  RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")',
                "",
            ]
        ),
        encoding="utf-8",
    )
    (source / "src" / "main.c").write_text("int main(void) { return 0; }\n", encoding="utf-8")
    build = root / "game" / "build"
    env = os.environ.copy()
    env["PATH"] = str(Path(ninja).parent) + os.pathsep + env.get("PATH", "")
    configure = subprocess.run(
        [
            "cmake",
            "-S",
            str(source),
            "-B",
            str(build),
            "-G",
            "Ninja",
            f"-DCMAKE_MAKE_PROGRAM={ninja}",
            f"-DCMAKE_C_COMPILER={compiler}",
            "-DCMAKE_BUILD_TYPE=Release",
        ],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    if configure.returncode != 0:
        sys.stderr.write(configure.stdout + configure.stderr)
        return configure.returncode
    built = subprocess.run(
        ["nice", "-n", "19", ninja, "-C", str(build), "-j", "2", "rp_sim"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    if built.returncode != 0:
        sys.stderr.write(built.stdout + built.stderr)
        return built.returncode
    dry = subprocess.run(
        [ninja, "-C", str(build), "-n", "rp_sim"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )
    transcript = dry.stdout + dry.stderr
    (root / "dry-run.out").write_text(transcript, encoding="utf-8")
    if dry.returncode != 0:
        sys.stderr.write(transcript)
        return dry.returncode
    library = build / "bin" / "libgodot-cpp.a"
    library.parent.mkdir()
    library.write_bytes(b"archive")
    (root / "ninja-bin.txt").write_text(str(Path(ninja).parent), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
