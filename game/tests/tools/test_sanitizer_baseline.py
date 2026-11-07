"""Unsanitized rp_sim baseline for the sanitizer replay compare (#33, #38).

The real-tree build is opt-in. Offline discovery does not run it:

    RP_SANITIZER_INTEGRATION=1 python3 -m unittest game.tests.tools.test_sanitizer_baseline
"""

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "game" / "tools" / "ci" / "sanitizer_run.sh"


def run_baseline(root, log_path, extra_env=None):
    env = os.environ.copy()
    if extra_env:
        env.update(extra_env)
    env["RP_SANITIZER_ROOT"] = str(root)
    env["RP_SANITIZER_LOG"] = str(log_path)
    env["RP_SANITIZER_CELLS"] = str(log_path.parent / "cells")
    return subprocess.run(
        ["bash", str(SCRIPT), "--baseline-only"],
        check=False,
        capture_output=True,
        text=True,
        env=env,
    )


def write_makefile_tree(root, depends, cmake_lists_mtime, extra_files=()):
    build = root / "game" / "build"
    listed = build / "CMakeFiles"
    listed.mkdir(parents=True)
    (build / "CMakeCache.txt").write_text(
        "CMAKE_GENERATOR:INTERNAL=Unix Makefiles\n",
        encoding="utf-8",
    )
    makefile = build / "Makefile"
    makefile.write_text("all:\n", encoding="utf-8")
    cmake_lists = root / "game" / "CMakeLists.txt"
    cmake_lists.parent.mkdir(parents=True, exist_ok=True)
    cmake_lists.write_text("cmake_minimum_required(VERSION 3.16)\n", encoding="utf-8")
    lines = ['set(CMAKE_MAKEFILE_DEPENDS']
    lines.extend(f'  "{item}"' for item in depends)
    lines.append("  )")
    (listed / "Makefile.cmake").write_text("\n".join(lines) + "\n", encoding="utf-8")
    old = 1_000_000_000
    for path in (makefile, build / "CMakeCache.txt", listed / "Makefile.cmake", *extra_files):
        os.utime(path, (old, old))
    os.utime(cmake_lists, (cmake_lists_mtime, cmake_lists_mtime))
    return build, cmake_lists


def write_ninja_tree(root, edge, mtimes):
    build = root / "game" / "build"
    build.mkdir(parents=True)
    (build / "CMakeCache.txt").write_text(
        "CMAKE_GENERATOR:INTERNAL=Ninja\n",
        encoding="utf-8",
    )
    (build / "build.ninja").write_text(edge, encoding="utf-8")
    for path, mtime in mtimes.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            path.write_text("x\n", encoding="utf-8")
        os.utime(path, (mtime, mtime))
    return build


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


class SanitizerBaselineTest(unittest.TestCase):
    def test_missing_configure_is_a_prerequisite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("no CMakeCache.txt", result.stdout)
            self.assertIn("will not configure game/build", result.stdout)

    def test_newer_cmake_inputs_refuse_reconfigure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _, cmake_lists = write_makefile_tree(
                root,
                ["CMakeCache.txt", str(root / "game" / "CMakeLists.txt")],
                1_700_000_000,
            )
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("would reconfigure game/build", result.stdout)
            self.assertIn(str(cmake_lists), result.stdout)

    def test_installed_cmake_module_is_a_regeneration_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            module = root / "share" / "cmake" / "Modules" / "CMakeCXXCompiler.cmake"
            module.parent.mkdir(parents=True)
            module.write_text("# module\n", encoding="utf-8")
            os.utime(module, (1_800_000_000, 1_800_000_000))
            write_makefile_tree(
                root,
                ["CMakeCache.txt", str(root / "game" / "CMakeLists.txt"), str(module)],
                1_000_000_000,
            )
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("would reconfigure game/build", result.stdout)
            self.assertIn(str(module), result.stdout)

    def test_glob_mismatch_refuses_without_a_newer_timestamp(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "game" / "build" / "_deps" / "godot-cpp-src" / "src" / "added.cpp"
            build, _ = write_makefile_tree(
                root,
                ["CMakeCache.txt", str(root / "game" / "CMakeLists.txt")],
                1_000_000_000,
            )
            source.parent.mkdir(parents=True)
            source.write_text("void added() {}\n", encoding="utf-8")
            os.utime(source, (1_000_000_000, 1_000_000_000))
            pattern = str(source.parent / "*.cpp")
            verify = build / "CMakeFiles" / "VerifyGlobs.cmake"
            verify.write_text(
                "\n".join(
                    [
                        f'file(GLOB_RECURSE NEW_GLOB LIST_DIRECTORIES false "{pattern}")',
                        "set(OLD_GLOB",
                        "  )",
                        "",
                    ]
                ),
                encoding="utf-8",
            )
            os.utime(verify, (1_000_000_000, 1_000_000_000))
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(f"glob mismatch {pattern}", result.stdout)

    def test_missing_regeneration_list_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build, _ = write_makefile_tree(
                root,
                ["CMakeCache.txt", str(root / "game" / "CMakeLists.txt")],
                1_000_000_000,
            )
            (build / "CMakeFiles" / "Makefile.cmake").unlink()
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("Makefile.cmake", result.stdout)
            self.assertIn("will not configure game/build", result.stdout)

    def test_ninja_multi_output_edge_uses_the_oldest_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = root / "game" / "build"
            install = build / "cmake_install.cmake"
            verify = build / "CMakeFiles" / "cmake.verify_globs"
            lists = root / "game" / "CMakeLists.txt"
            edge = (
                f"build build.ninja {install}: RERUN_CMAKE {verify} | {lists}\n"
                "  pool = console\n"
                f"build {lists} {verify}: phony\n"
            )
            write_ninja_tree(
                root,
                edge,
                {
                    build / "build.ninja": 2_000_000_000,
                    install: 1_000_000_000,
                    verify: 900_000_000,
                    lists: 1_500_000_000,
                },
            )
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(f"would reconfigure: {lists}", result.stdout)
            self.assertNotIn("missing ninja RERUN_CMAKE edge", result.stdout)
            self.assertNotIn("ninja would reconfigure", result.stdout)

    def test_ninja_single_output_edge_still_parses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = root / "game" / "build"
            lists = root / "game" / "CMakeLists.txt"
            edge = f"build build.ninja: RERUN_CMAKE $\n  {lists}\n"
            write_ninja_tree(
                root,
                edge,
                {
                    build / "build.ninja": 1_000_000_000,
                    lists: 1_500_000_000,
                },
            )
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn(f"would reconfigure: {lists}", result.stdout)
            self.assertNotIn("missing ninja RERUN_CMAKE edge", result.stdout)

    def test_ninja_unexpanded_regeneration_input_refuses(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = root / "game" / "build"
            edge = "build build.ninja: RERUN_CMAKE $cmake_lists\n"
            write_ninja_tree(root, edge, {build / "build.ninja": 1_000_000_000})
            result = run_baseline(root, root / "sanitizer.log")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("unexpanded ninja regeneration input $cmake_lists", result.stdout)

    def test_settled_ninja_glob_dry_run_is_not_regeneration(self):
        ninja = find_ninja()
        if ninja is None:
            self.skipTest("ninja is not installed")
        compiler = shutil.which("gcc") or shutil.which("cc")
        if compiler is None:
            self.skipTest("a C compiler is not installed")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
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
            (source / "src" / "main.c").write_text(
                "int main(void) { return 0; }\n",
                encoding="utf-8",
            )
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
            self.assertEqual(configure.returncode, 0, configure.stdout + configure.stderr)
            built = subprocess.run(
                ["nice", "-n", "19", ninja, "-C", str(build), "-j", "2", "rp_sim"],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(built.returncode, 0, built.stdout + built.stderr)
            dry = subprocess.run(
                [ninja, "-C", str(build), "-n", "rp_sim"],
                check=False,
                capture_output=True,
                text=True,
                env=env,
            )
            self.assertEqual(dry.returncode, 0, dry.stdout + dry.stderr)
            self.assertIn("Re-running CMake", dry.stdout + dry.stderr)
            library = build / "bin" / "libgodot-cpp.a"
            library.parent.mkdir()
            library.write_bytes(b"archive")
            binary = build / "rp_sim"
            self.assertTrue(binary.is_file() and os.access(binary, os.X_OK), built.stdout)
            ninja_file = build / "build.ninja"
            before = (ninja_file.stat().st_mtime_ns, ninja_file.stat().st_size)
            library_before = (library.stat().st_mtime_ns, library.stat().st_size)
            result = run_baseline(root, root / "sanitizer.log", extra_env={"PATH": env["PATH"]})
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn("built from the current sources", result.stdout)
            self.assertNotIn("would reconfigure", result.stdout)
            self.assertNotIn("ninja would reconfigure", result.stdout)
            self.assertNotIn("Re-running CMake", result.stdout)
            after = (ninja_file.stat().st_mtime_ns, ninja_file.stat().st_size)
            self.assertEqual(after, before)
            self.assertEqual(
                (library.stat().st_mtime_ns, library.stat().st_size),
                library_before,
            )


class SanitizerBaselineIntegration(unittest.TestCase):
    def test_current_tree_builds_rp_sim_without_touching_godot_cpp(self):
        libraries = sorted(Path(ROOT, "game/build/bin").glob("libgodot-cpp*.a"))
        if not libraries:
            self.fail("opt-in integration requires game/build/bin/libgodot-cpp*.a")
        library = libraries[0]
        before = (library.stat().st_mtime, library.stat().st_size)
        with tempfile.TemporaryDirectory() as tmp:
            result = run_baseline(ROOT, Path(tmp) / "sanitizer.log")
        after = (library.stat().st_mtime, library.stat().st_size)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("built from the current sources", result.stdout)
        self.assertEqual(after, before)


def _iter_cases(tests):
    if isinstance(tests, unittest.TestCase):
        yield tests
        return
    for item in tests:
        yield from _iter_cases(item)


def load_tests(loader, standard_tests, pattern):
    """Keep the real-tree build out of offline unittest discovery."""
    include_integration = os.environ.get("RP_SANITIZER_INTEGRATION") == "1"
    suite = unittest.TestSuite()
    for test in _iter_cases(standard_tests):
        if test.__class__.__name__ == "SanitizerBaselineIntegration" and not include_integration:
            continue
        suite.addTest(test)
    return suite


if __name__ == "__main__":
    unittest.main()
