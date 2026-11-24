"""Offline tooling tests may only execute tools the cmake-native-tests job provides.

`.github/workflows/godot-game.yml` installs cmake, ninja-build, g++, git,
and ffmpeg, then runs `python3 -m unittest discover -s game/test/tools`.
`just` and `uv`
are not installed. `ninja` is installed for the build steps; a test file still
does not invoke it (the settled glob fixture lives in game/tools/ci).
"""

import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[3]
TOOLS = ROOT / "game" / "test" / "tools"

# Bare command name -> why the cmake-native-tests runner has it.
ALLOW = {
    "python3": "The offline step is `python3 -m unittest discover -s game/test/tools`.",
    "python": "`sys.executable` is that same runner Python.",
    "bash": "The job uses `shell: bash` and tests drive repository shell scripts.",
    "sh": "Repository scripts use a POSIX sh shebang, which ubuntu-latest provides.",
    "cmake": "Install build tools runs `apt-get install cmake`.",
    "g++": "Install build tools runs `apt-get install g++`.",
    "c++": "The g++ package provides the `c++` driver.",
    "gcc": "The g++ package provides gcc.",
    "cc": "The g++ package provides the `cc` alternative.",
    "git": "Install build tools runs `apt-get install git`.",
    "ffmpeg": "Install build tools runs `apt-get install ffmpeg`; the clip tools tests need it (they skip without it).",
    "ffprobe": "The ffmpeg package provides ffprobe; test_clip_metrics.py and test_clip_compare.py probe clips with it.",
}

# Named in RP-29A. Each stays off ALLOW on purpose.
EXCLUDED = {
    "just": "The workflow does not install just. Card recipes call python3 on the script.",
    "uv": "The workflow does not install uv.",
    "ninja": "ninja-build is for the job's build steps. Offline tests do not invoke ninja.",
}

SUBPROCESS_FUNCS = {"run", "Popen", "call", "check_call", "check_output"}
OS_EXEC = {"system", "popen", "execl", "execle", "execlp", "execlpe", "execv", "execve", "execvp", "execvpe"}


class ToolScan(ast.NodeVisitor):
    def __init__(self, filename):
        self.filename = filename
        self.problems = []
        self.stack = [({}, {})]
        self.subprocess_modules = {"subprocess"}
        self.subprocess_funcs = set()

    def push(self):
        lists, strings = self.stack[-1]
        self.stack.append((dict(lists), dict(strings)))

    def pop(self):
        self.stack.pop()

    def visit_FunctionDef(self, node):
        self.push()
        self.generic_visit(node)
        self.pop()

    visit_AsyncFunctionDef = visit_FunctionDef
    visit_ClassDef = visit_FunctionDef
    visit_Lambda = visit_FunctionDef

    def visit_Import(self, node):
        for alias in node.names:
            if alias.name == "subprocess":
                self.subprocess_modules.add(alias.asname or alias.name)
        self.generic_visit(node)

    def visit_ImportFrom(self, node):
        if node.module == "subprocess":
            for alias in node.names:
                if alias.name in SUBPROCESS_FUNCS:
                    self.subprocess_funcs.add(alias.asname or alias.name)
        self.generic_visit(node)

    def visit_Assign(self, node):
        if len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
            lists, strings = self.stack[-1]
            if isinstance(node.value, (ast.List, ast.Tuple)):
                lists[name] = node.value
            elif isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                strings[name] = node.value.value
        self.generic_visit(node)

    def visit_Call(self, node):
        if self._is_subprocess(node):
            self._check_subprocess(node)
        elif self._is_os_exec(node) and node.args:
            self._check_os_exec(node)
        elif self._is_which(node):
            self._check_which(node)
        self.generic_visit(node)

    def _fail(self, node, text):
        self.problems.append(f"{self.filename}:{node.lineno}: {text}")

    def _is_subprocess(self, node):
        func = node.func
        if isinstance(func, ast.Name):
            return func.id in self.subprocess_funcs
        return (
            isinstance(func, ast.Attribute)
            and func.attr in SUBPROCESS_FUNCS
            and isinstance(func.value, ast.Name)
            and func.value.id in self.subprocess_modules
        )

    def _is_os_exec(self, node):
        func = node.func
        return (
            isinstance(func, ast.Attribute)
            and func.attr in OS_EXEC
            and isinstance(func.value, ast.Name)
            and func.value.id == "os"
        )

    def _is_which(self, node):
        func = node.func
        return (
            isinstance(func, ast.Attribute)
            and func.attr == "which"
            and isinstance(func.value, ast.Name)
            and func.value.id == "shutil"
        )

    def _elements(self, expr):
        lists, _strings = self.stack[-1]
        if isinstance(expr, (ast.List, ast.Tuple)):
            return expr.elts
        if isinstance(expr, ast.Name) and expr.id in lists:
            return lists[expr.id].elts
        return None

    def _bare_name(self, expr):
        _lists, strings = self.stack[-1]
        if isinstance(expr, ast.Name) and expr.id in EXCLUDED:
            return expr.id
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            text = expr.value
            if "/" in text or text.startswith(".") or text.startswith("-"):
                return None
            return text
        if isinstance(expr, ast.Name) and expr.id in strings:
            return self._bare_name(ast.Constant(value=strings[expr.id]))
        if (
            isinstance(expr, ast.Attribute)
            and expr.attr == "executable"
            and isinstance(expr.value, ast.Name)
            and expr.value.id == "sys"
        ):
            return "python"
        return None

    def _is_path(self, expr):
        if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
            return "/" in expr.value or expr.value.startswith(".")
        if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Name) and expr.func.id == "str":
            return True
        if isinstance(expr, ast.Name) and expr.id not in EXCLUDED:
            _lists, strings = self.stack[-1]
            return expr.id not in strings
        return False

    def _check_tool(self, node, name):
        if name in EXCLUDED:
            self._fail(node, f"runs {name}. {EXCLUDED[name]}")
        elif name not in ALLOW:
            self._fail(node, f"runs {name}, which is outside the cmake-native-tests allow-list")

    def _check_elements(self, node, elements):
        if not elements:
            self._fail(node, "runs a command with no executable")
            return
        for element in elements:
            bare = self._bare_name(element)
            if bare in EXCLUDED:
                self._check_tool(node, bare)
        executable = elements[0]
        bare = self._bare_name(executable)
        if bare is not None:
            self._check_tool(node, bare)
            return
        if self._is_path(executable):
            return
        self._fail(node, "unresolved command; a hidden host tool would not be checked")

    def _check_subprocess(self, node):
        argv = None
        if node.args:
            argv = node.args[0]
        for keyword in node.keywords:
            if keyword.arg in {"args", "argv"}:
                argv = keyword.value
        if argv is None:
            self._fail(node, "unresolved command; a hidden host tool would not be checked")
            return
        if isinstance(argv, ast.Constant) and isinstance(argv.value, str):
            self._check_tool(node, argv.value.split()[0] if argv.value.split() else "")
            return
        elements = self._elements(argv)
        if elements is None:
            self._fail(node, "unresolved command; a hidden host tool would not be checked")
            return
        self._check_elements(node, elements)

    def _check_os_exec(self, node):
        arg = node.args[0]
        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
            token = arg.value.split()[0] if arg.value.split() else ""
            self._check_tool(node, Path(token).name if "/" in token else token)
            return
        elements = self._elements(arg)
        if elements is None:
            self._fail(node, "unresolved command; a hidden host tool would not be checked")
            return
        self._check_elements(node, elements)

    def _check_which(self, node):
        if not node.args:
            return
        bare = self._bare_name(node.args[0])
        if bare is not None:
            self._check_tool(node, bare)


def scan_source(filename, source):
    scanner = ToolScan(filename)
    scanner.visit(ast.parse(source, filename=filename))
    return scanner.problems


def scan_tree():
    problems = []
    for path in sorted(TOOLS.glob("test_*.py")):
        problems.extend(scan_source(str(path.relative_to(ROOT)), path.read_text(encoding="utf-8")))
    return problems


class CiToolAllowlistTest(unittest.TestCase):
    def test_offline_tests_only_run_workflow_tools(self):
        self.assertTrue(all(reason.strip() for reason in ALLOW.values()))
        self.assertTrue(all(reason.strip() for reason in EXCLUDED.values()))
        self.assertEqual(scan_tree(), [])
        samples = {
            'subprocess.run(["just", "card-check"])': "just",
            'subprocess.run(["uv", "run", "x"])': "uv",
            'ninja = "/usr/bin/ninja"\nsubprocess.run([ninja, "-C", "build"])': "ninja",
            'subprocess.run(["nice", "-n", "19", "ninja", "-C", "build"])': "ninja",
            'shutil.which("uv")': "uv",
        }
        for source, name in samples.items():
            found = scan_source("<sample>", "import subprocess, shutil\n" + source)
            self.assertTrue(any(name in item for item in found), found)
        self.assertEqual(
            scan_source("<ok>", 'import subprocess\nsubprocess.run(["python3", "card_check.py"])'),
            [],
        )


if __name__ == "__main__":
    unittest.main()
