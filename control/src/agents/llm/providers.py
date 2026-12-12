"""OpenCode and Mistral Vibe argv, model listing and availability, and the Muse Spark Model
API contract (``src-tauri/src/client/providers.rs``). DeepSeek's official ``dsh`` harness lives
in ``llm.deepseek`` / ``harness.deepseek_spawn``.

Nothing here reads a secret file or builds a shell string: callers pass the argv lists to
``subprocess`` as they are. Auth checks look at presence only.

``VIBE_FALLBACK_MODELS``, ``MUSE_FALLBACK_MODELS``, ``parse_opencode_models`` and
``vibe_programmatic_supported`` were already ported by the workspace lane for ``/ca/models``
(``workspace/models.py``); they are re-exported from there so there is one copy.

Errors that Rust returned as ``Err(String)`` raise ``JobError`` with the same text: 400 for a
bad argument, 502 for a Model API reply that does not read.
"""

from __future__ import annotations

from pathlib import Path

from src.agents import serde_json
from src.agents.llm import _shape
from src.agents.store.text import is_absolute, trim
from src.agents.workspace.models import (  # noqa: F401  (one copy, re-exported)
    MUSE_FALLBACK_MODELS,
    VIBE_FALLBACK_MODELS,
    parse_opencode_models,
    vibe_programmatic_supported,
)
from src.shared.errors import JobError

VIBE_HELP_FLAGS = ("-p", "--workdir", "--output", "--trust")


def opencode_model_spec(provider: str, model: str) -> str:
    return f"{trim(provider)}/{trim(model)}"


def opencode_run_args(provider: str, model: str, prompt: str, work_dir: str | None) -> list[str]:
    """``opencode run <prompt> -m provider/model [--dir <abs>]``."""
    if not trim(prompt):
        raise JobError("OpenCode run requires a prompt", 400)
    if not trim(provider) or not trim(model):
        raise JobError("OpenCode run requires provider/model", 400)
    args = ["run", prompt, "-m", opencode_model_spec(provider, model)]
    directory = trim(work_dir) if work_dir is not None else ""
    if directory:
        if not is_absolute(directory):
            raise JobError("OpenCode --dir must be an absolute path", 400)
        args += ["--dir", directory]
    return args


def vibe_is_authenticated(model: str, vibe_home: Path, mistral_api_key: str | None) -> bool:
    """Presence only: a non-blank ``MISTRAL_API_KEY`` or a ``<vibe home>/.env`` file (never
    read). ``local`` (llama.cpp) needs no key."""
    if trim(model) == "local":
        return True
    if mistral_api_key is not None and trim(mistral_api_key):
        return True
    return (Path(vibe_home) / ".env").is_file()


def vibe_home_from_env(vibe_home: str | None, user_home: str | None) -> Path:
    directory = trim(vibe_home) if vibe_home is not None else ""
    if directory:
        return Path(directory)
    return Path(user_home if user_home is not None else ".") / ".vibe"


def vibe_run_args(prompt: str, work_dir: str | None) -> list[str]:
    """``vibe -p <prompt> --trust --output text --auto-approve [--workdir <abs>]``."""
    if not trim(prompt):
        raise JobError("Mistral Vibe run requires a prompt", 400)
    args = ["-p", prompt, "--trust", "--output", "text", "--auto-approve"]
    directory = trim(work_dir) if work_dir is not None else ""
    if directory:
        if not is_absolute(directory):
            raise JobError("Mistral Vibe --workdir must be an absolute path", 400)
        args += ["--workdir", directory]
    return args


def vibe_unavailable_not_installed(error: object) -> str:
    return ("Mistral (vibe) unavailable: vibe CLI is not installed or not on PATH "
            f"({error}). Install Mistral Vibe and retry.")


def vibe_unavailable_unsupported() -> str:
    return ("Mistral (vibe) unavailable: this vibe build does not advertise programmatic "
            "-p/--workdir/--output/--trust. Upgrade vibe and retry.")


def vibe_unavailable_unauthenticated() -> str:
    return ("Mistral (vibe) unavailable: not authenticated. Run `vibe --setup` to configure an "
            "API key (no key is stored by Agent Assistants).")


def deepseek_unavailable_opencode(error: object) -> str:
    """Kept for callers that still import the OpenCode-era name; DeepSeek now uses ``dsh``."""
    from src.agents.llm.deepseek import deepseek_unavailable
    return deepseek_unavailable(error)


# ---------------------------------------------------------------------------- Muse Spark

# Meta Muse Spark is served by the Meta Model API, not the ``muse`` CLI (that is a harness).
# OpenAI-compatible chat completions with a Bearer ``MODEL_API_KEY``.
MUSE_MODEL_API_BASE_URL = "https://api.meta.ai/v1"
MUSE_DEFAULT_MODEL = "muse-spark-1.3"
MUSE_REQUEST_TIMEOUT_SECS = 120


def is_muse_provider(provider: str) -> bool:
    return trim(provider) in ("muse", "meta")


def canonical_rate_limit_key(provider: str) -> str:
    """``muse`` and ``meta`` share one bucket; every other provider keys on itself, untouched."""
    return "muse" if is_muse_provider(provider) else provider


def muse_is_authenticated(model_api_key: str | None) -> bool:
    """Presence only: a non-blank ``MODEL_API_KEY``."""
    return model_api_key is not None and bool(trim(model_api_key))


def muse_chat_completions_url() -> str:
    return f"{MUSE_MODEL_API_BASE_URL}/chat/completions"


def muse_request_body(model: str, prompt: str) -> dict:
    """The chat-completions body. The prompt is JSON data, never argv."""
    return {"model": model, "messages": [{"role": "user", "content": prompt}], "stream": False}


def muse_response_text(body: str) -> str:
    """``choices[0].message.content`` of a chat-completions reply."""
    try:
        payload = serde_json.loads(body)
    except ValueError as exc:
        raise JobError(f"Muse response was not JSON: {exc}", 502) from None
    content = _shape.pointer(payload, "choices", "0", "message", "content")
    if not isinstance(content, str):
        raise JobError("Muse response had no choices[0].message.content text", 502)
    return content


def muse_unavailable_unauthenticated() -> str:
    return ("Muse (meta) unavailable: not authenticated. Add MODEL_API_KEY in Settings → "
            "Credentials or export it in the environment.")


def muse_unavailable_request(error: object) -> str:
    return (f"Muse (meta) unavailable: Model API request failed ({error}). Check connectivity "
            "and retry.")
