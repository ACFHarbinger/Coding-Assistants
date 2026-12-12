"""Official DeepSeek Harness (``dsh``) argv.

DeepSeek is not an OpenCode model. The interactive surface is ``dsh --profile web`` (a local
web app). One-shot task delivery is ``dsh --profile headless``, which prints the final answer
and exits. Headless accepts a task and an optional ``--session-id``; it has no ``--model``
flag — model choice lives in the web app's own settings (``DEEPSEEK_API_KEY``, default
``deepseek-flash``).
"""

from __future__ import annotations

import os
from pathlib import Path

from src import REPO_ROOT
from src.agents import secret
from src.agents.harness.spawn import check_spawn
from src.agents.providers.deps import path_which
from src.agents.store.text import trim

DSH_EXECUTABLE = "dsh"
DSH_WEB_HOST = "127.0.0.1"
DEFAULT_DEEPSEEK_MODEL = "deepseek-flash"
DSH_CHECKOUT_BIN = Path("vendor") / "deepseek-harness" / "apps" / "cli" / "lib" / "bin.js"


def dsh_checkout_bin() -> Path:
    """``vendor/deepseek-harness/apps/cli/lib/bin.js`` in this checkout, when the submodule is built."""
    return REPO_ROOT / DSH_CHECKOUT_BIN


def dsh_command() -> tuple[str, list[str]]:
    """``(program, prefix argv)``: ``dsh`` on PATH, else ``node`` plus the vendored ``bin.js``."""
    if path_which(os.environ)(DSH_EXECUTABLE) is not None:
        return DSH_EXECUTABLE, []
    checkout = dsh_checkout_bin()
    if checkout.is_file():
        return "node", [str(checkout)]
    return DSH_EXECUTABLE, []


def dsh_installed() -> bool:
    """True when ``dsh`` is on PATH or the vendored CLI entry exists."""
    return path_which(os.environ)(DSH_EXECUTABLE) is not None or dsh_checkout_bin().is_file()


def child_env() -> dict[str, str] | None:
    """``DEEPSEEK_API_KEY`` for the child only. Never put the value on argv. None when unset."""
    found = secret.resolve("DEEPSEEK_API_KEY")
    if found is None:
        return None
    return {"DEEPSEEK_API_KEY": found.expose()}


def deepseek_web_spawn_args(port: int) -> list[str]:
    """``dsh --profile web --no-open --host 127.0.0.1 --port <port>``.

    The working directory is the workspace; this argv does not repeat it. ``--no-open`` keeps
    the desktop shell as the only browser: startup prints ``dsh web: <tokenized url>``.
    ``port`` 0 lets ``dsh`` ask the OS for a free port.
    """
    return ["--profile", "web", "--no-open", "--host", DSH_WEB_HOST, "--port", str(port)]


def deepseek_headless_args(prompt: str, session_id: str | None) -> list[str]:
    """``dsh --profile headless [--session-id <id>] <task>``. No workspace check (the LLM path)."""
    if not trim(prompt):
        raise ValueError("DeepSeek harness requires a prompt")
    args = ["--profile", "headless"]
    if session_id is not None and (ident := trim(session_id)):
        args += ["--session-id", ident]
    args.append(prompt)
    return args


def deepseek_headless_spawn_args(workspace: str, prompt: str, session_id: str | None) -> list[str]:
    """Headless argv for start/inject. Refuses a blank prompt and a relative workspace."""
    check_spawn("DeepSeek", workspace, prompt)
    return deepseek_headless_args(prompt, session_id)


def parse_dsh_web_url(text: str) -> str | None:
    """First ``dsh web: http(s)://…`` line. The token in that URL is the launch credential."""
    for line in text.splitlines():
        rest = line.strip()
        if not rest.startswith("dsh web:"):
            continue
        url = rest[len("dsh web:"):].split()
        if not url:
            continue
        found = url[0].strip()
        if found.startswith("http://") or found.startswith("https://"):
            return found
    return None


def parse_dsh_web_port(url: str) -> int | None:
    """Port advertised in a ``dsh web:`` URL. ``None`` when the URL has no port."""
    try:
        scheme_sep = url.index("://")
    except ValueError:
        return None
    authority = url[scheme_sep + 3:].split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
    hostport = authority.rsplit("@", 1)[-1]
    if hostport.startswith("["):
        end = hostport.find("]")
        if end < 0 or not hostport[end + 1:].startswith(":"):
            return None
        port = hostport[end + 2:]
    else:
        if ":" not in hostport:
            return None
        port = hostport.rsplit(":", 1)[1]
    try:
        value = int(port)
    except ValueError:
        return None
    return value if 0 <= value <= 65535 else None
