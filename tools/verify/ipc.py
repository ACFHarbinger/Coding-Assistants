"""Frontend invoke() names must be registered Tauri commands.

Known misses live in ipc_baseline.txt, one command name per line. A name
that is registered again must be removed from the baseline. A new miss fails.
"""

from __future__ import annotations

import re
from pathlib import Path

HANDLER = re.compile(r"tauri::generate_handler!\[(.*?)\]", re.S)
IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
NAME = re.compile(r"""\s*["']([A-Za-z_][A-Za-z0-9_]*)["']""")


def registered_commands(invoke_rs: str) -> set[str]:
    match = HANDLER.search(invoke_rs)
    if match is None:
        raise RuntimeError("tauri::generate_handler! not found in src-tauri/src/invoke.rs")
    body = re.sub(r"//.*?$", "", match.group(1), flags=re.M)
    names: set[str] = set()
    for raw in body.split(","):
        token = raw.strip()
        if not token:
            continue
        names.add(token.split("::")[-1])
    return names


def invoke_names(text: str) -> set[str]:
    """Command names passed to invoke(), including a type argument that spans lines.

    `invoke<{ ... }>\\n("name")` is a real call. A pattern that stops at the
    first newline inside `<>` never sees it, so an unregistered command
    written that way would pass the check.
    """
    names: set[str] = set()
    index = 0
    while True:
        found = text.find("invoke", index)
        if found < 0:
            break
        cursor = found + len("invoke")
        if cursor < len(text) and (text[cursor].isalnum() or text[cursor] == "_"):
            index = cursor
            continue
        if cursor < len(text) and text[cursor] == "<":
            depth = 0
            while cursor < len(text):
                if text[cursor] == "<":
                    depth += 1
                elif text[cursor] == ">":
                    depth -= 1
                    if depth == 0:
                        cursor += 1
                        break
                cursor += 1
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        if cursor >= len(text) or text[cursor] != "(":
            index = found + len("invoke")
            continue
        match = NAME.match(text, cursor + 1)
        if match:
            names.add(match.group(1))
        index = cursor + 1
    return names


def frontend_invokes(src: Path) -> set[str]:
    names: set[str] = set()
    for path in src.rglob("*"):
        if path.suffix not in {".ts", ".tsx"}:
            continue
        names.update(invoke_names(path.read_text(encoding="utf-8", errors="replace")))
    return names


def self_test() -> list[str]:
    sample = """
      const outcome = await invoke<{
        sessionId?: string;
        baseUrl?: string;
      }>("launch_llamacpp_server", { sessionId });
      await invoke("not_a_command");
    """
    found = invoke_names(sample)
    errors: list[str] = []
    if "launch_llamacpp_server" not in found:
        errors.append("multiline generic invoke was not seen")
    if "not_a_command" not in found:
        errors.append("plain invoke was not seen")
    missing = sorted(found - {"launch_llamacpp_server"})
    if missing != ["not_a_command"]:
        errors.append(f"unregistered invoke filter returned {missing}")
    return errors


def load_baseline(path: Path) -> list[str]:
    if not path.exists():
        return []
    names = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            names.append(line)
    return names


def check(root: Path) -> list[str]:
    registered = registered_commands((root / "src-tauri/src/invoke.rs").read_text(encoding="utf-8"))
    invoked = frontend_invokes(root / "src")
    baseline_path = root / "tools/verify/ipc_baseline.txt"
    baseline = load_baseline(baseline_path)
    errors: list[str] = list(self_test())
    for name in baseline:
        if not IDENT.match(name):
            errors.append(f"ipc baseline has a bad name: {name}")
        elif name in registered:
            errors.append(f"ipc baseline is stale, `{name}` is registered; remove it")
        elif name not in invoked:
            errors.append(f"ipc baseline is stale, `{name}` is not invoked from src/; remove it")
    allowed = set(baseline)
    missing = sorted(invoked - registered - allowed)
    for name in missing:
        errors.append(f"src/ invokes `{name}`, which is not a registered Tauri command")
    return errors
