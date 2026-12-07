"""What the server will send to Google, write locally, or ask Colab to rent."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
STAGING = REPO / "temp" / "colab"
MAX_UPLOAD_BYTES = 100 * 1024 * 1024

# The CLI silently turns an unknown GPU name into an A100, so names are checked here.
GPUS = ("T4", "L4", "G4", "H100", "A100")
TPUS = ("v5e1", "v6e1")

# Checked against the lower-cased path relative to the checkout.
_NEVER_UPLOAD = re.compile(
    r"""
      (^|/)(keys|anon|og|ref[-_]?frames)(/|$)
    | (^|/)anchors(\.json)?(/|$)
    | (^|[/_.-])t2([/_.-]|$)
    | (^|/)config/(banned|warning)_tags\.txt$
    | (^|/)pipeline/src/filter/
    | banned_tags
    | (^|/)(\.git|\.ssh|\.gnupg|\.config|\.netrc|\.env[^/]*)(/|$)
    | (^|/)[^/]*(credential|secret|token)[^/]*\.(json|txt|ya?ml)$
    | \.(pem|key|p12)$
    """,
    re.VERBOSE,
)
_SESSION = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,40}")
_PACKAGE = re.compile(
    r"[A-Za-z0-9][A-Za-z0-9._-]*(\[[A-Za-z0-9,._-]+\])?"
    r"((==|>=|<=|~=|!=|<|>)[A-Za-z0-9.*+!_-]+(,(==|>=|<=|~=|!=|<|>)[A-Za-z0-9.*+!_-]+)*)?"
)


def session_name(name: str) -> str:
    if not _SESSION.fullmatch(name):
        raise ValueError("Session names use letters, digits, '_', '.' and '-' (at most 41).")
    return name


def package_spec(spec: str) -> str:
    if not _PACKAGE.fullmatch(spec):
        raise ValueError(f"Not a plain package requirement: {spec!r}")
    return spec


def remote_path(path: str) -> str:
    if not path or path.startswith("-") or "\x00" in path:
        raise ValueError(f"Not a usable remote path: {path!r}")
    return path


def hardware_flags(accelerator: str, high_mem: bool, confirm_spend: bool) -> list[str]:
    name = accelerator.strip()
    if name.lower() == "cpu":
        flags = []
    elif name.upper() in GPUS:
        flags = ["--gpu", name.upper()]
    elif name.lower() in TPUS:
        flags = ["--tpu", name.lower()]
    else:
        raise ValueError(f"Unknown accelerator {name!r}. Use cpu, {', '.join(GPUS + TPUS)}.")
    if high_mem:
        flags.append("--high-mem")
    if flags and not confirm_spend:
        raise ValueError(
            "This runtime uses paid compute units. Pass confirm_spend=true only if the user asked for it."
        )
    return flags


def _inside_repo(raw: str) -> tuple[Path, str]:
    if not raw or "\x00" in raw:
        raise ValueError("Path must not be empty.")
    path = Path(raw).expanduser()
    path = (path if path.is_absolute() else REPO / path).resolve()
    if not path.is_relative_to(REPO):
        raise ValueError(f"Only files inside this checkout can be used: {path}")
    return path, path.relative_to(REPO).as_posix()


def upload_source(raw: str) -> Path:
    """A local file that may be sent to Google: tracked by git, or placed in temp/colab/."""
    path, relative = _inside_repo(raw)
    if _NEVER_UPLOAD.search(relative.lower()):
        raise ValueError(f"Refusing to send a protected or secret file to Google: {relative}")
    if not path.is_file():
        raise ValueError(f"Not a file: {relative}")
    if not path.is_relative_to(STAGING):
        tracked = subprocess.run(
            ["git", "-C", str(REPO), "ls-files", "--error-unmatch", "--", relative],
            capture_output=True,
            stdin=subprocess.DEVNULL,
            check=False,
        )
        if tracked.returncode != 0:
            raise ValueError(f"{relative} is not tracked by git. Copy it into temp/colab/ to send it.")
    if path.stat().st_size > MAX_UPLOAD_BYTES:
        raise ValueError(f"{relative} is over {MAX_UPLOAD_BYTES // (1024 * 1024)} MB.")
    return path


def download_target(raw: str, overwrite: bool) -> Path:
    """Where a downloaded file may be written: only under temp/colab/."""
    path, relative = _inside_repo(raw)
    if not path.is_relative_to(STAGING) or path == STAGING:
        raise ValueError(f"Downloads go under temp/colab/, not {relative}")
    if path.exists() and not overwrite:
        raise ValueError(f"{relative} exists. Pass overwrite=true to replace it.")
    path.parent.mkdir(parents=True, exist_ok=True)
    return path
