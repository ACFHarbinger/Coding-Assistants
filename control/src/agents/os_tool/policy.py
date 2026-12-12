"""Which OS tools may run (``crates/hub/src/os_tool/policy.rs``, ``platform.md`` P5).

Never a shell. ``decide`` answers ``("allow", None)``, ``("deny", reason)`` or
``("needs_approval", reason)`` for a request under a sandbox strictness: ``strict``,
``standard`` (the default) or ``permissive``. A request is a dict with ``program``, ``args``
(a list of strings), ``cwd`` and ``workspace`` (a string or None).
"""

from __future__ import annotations

from src.agents.store.text import trim
from src.agents.workspace import rustpath

ALLOW, DENY, NEEDS_APPROVAL = "allow", "deny", "needs_approval"
STRICTNESSES = ("strict", "standard", "permissive")

HARD_DENY = (
    "sh", "bash", "zsh", "fish", "dash", "csh", "tcsh", "ksh", "cmd", "cmd.exe", "powershell", "pwsh",
    "sudo", "su", "doas", "shutdown", "reboot", "halt", "poweroff", "mkfs", "diskpart", "format",
)
STRICT_AUTO = ("true", "false", "pwd")
STANDARD_AUTO = (
    "true", "false", "pwd", "echo", "ls", "cat", "head", "tail", "wc", "date", "uname", "rg", "grep",
    "which", "basename", "dirname", "stat", "file", "sha256sum", "md5sum",
)
GIT_READ_ONLY = ("", "status", "log", "diff", "show", "rev-parse", "describe", "ls-files", "cat-file",
                 "version", "help", "branch")
GIT_MUTATING_FLAGS = ("-d", "-D", "-m", "--delete", "--force", "-f")

Decision = tuple[str, "str | None"]


def program_basename(program: str) -> str:
    """The text after the last ``/`` or ``\\``, trimmed."""
    last = max(program.rfind("/"), program.rfind("\\"))
    return trim(program[last + 1:])


def _ascii_lower(text: str) -> str:
    return text.encode("utf-8").lower().decode("utf-8")


def is_hard_deny(basename: str) -> bool:
    return _ascii_lower(basename) in HARD_DENY


def is_basename_only(program: str) -> bool:
    name = trim(program)
    return bool(name) and all((c.isascii() and c.isalnum()) or c in "._+-" for c in name)


def cwd_under_workspace(cwd: str, workspace: str) -> bool:
    """Both absolute, and ``workspace``'s components are a prefix of ``cwd``'s."""
    if not (cwd.startswith("/") and workspace.startswith("/")):
        return False
    return rustpath.starts_with(cwd, workspace)


def git_is_read_only(args: list[str]) -> bool:
    if any(arg in GIT_MUTATING_FLAGS for arg in args):
        return False
    sub = next((arg for arg in args if not arg.startswith("-")), "")
    return sub in GIT_READ_ONLY


def find_needs_approval(args: list[str]) -> bool:
    return any(arg in ("-delete", "-exec") for arg in args)


def decide(request: dict, strictness: str) -> Decision:
    """``decide``: the program, then the cwd, then the strictness rules, in Rust's order."""
    program = trim(request["program"])
    if not program:
        return DENY, "program must not be empty"
    if "\0" in program or program.startswith("-"):
        return DENY, "program must be an executable name, not a flag"
    basename = program_basename(program)
    if is_hard_deny(basename):
        return DENY, f"`{basename}` is blocked (shell or destructive system tool)"
    cwd = trim(request["cwd"])
    if not cwd or not cwd.startswith("/"):
        return DENY, "cwd must be an absolute path"
    if strictness == "permissive":
        if not is_basename_only(program) and not program.startswith("/"):
            return DENY, "program must be a PATH name or an absolute path"
        return ALLOW, None
    if not is_basename_only(program):
        return DENY, "sandbox requires a PATH program name (no path separators)"
    workspace = trim(request.get("workspace") or "")
    if not workspace:
        return DENY, "sandbox requires an absolute workspace"
    if not workspace.startswith("/") or not cwd_under_workspace(cwd, workspace):
        return DENY, "cwd must be inside the workspace"
    if strictness == "strict":
        if basename in STRICT_AUTO:
            return ALLOW, None
        return NEEDS_APPROVAL, f"strict sandbox requires approval to run `{basename}`"
    if basename == "git":
        if git_is_read_only(request["args"]):
            return ALLOW, None
        return NEEDS_APPROVAL, "mutating git subcommand requires approval"
    if basename == "find" and find_needs_approval(request["args"]):
        return NEEDS_APPROVAL, "find -delete/-exec requires approval"
    if basename in STANDARD_AUTO:
        return ALLOW, None
    return NEEDS_APPROVAL, f"`{basename}` is not on the standard auto-allow list"
