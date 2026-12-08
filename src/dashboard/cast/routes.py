"""``/cast/*``: the character statistics service over HTTP, and the locked art it lists.

Every body but an image is the service's envelope. The numbers are computed by
:mod:`src.dashboard.cast.service` in a subprocess, under the repo's ``.venv`` when there is one,
because the interpreter that runs the server may lack jsonschema. This module is stdlib only.

``GET /cast/art`` serves a file only when the character's card names it in ``art.locks`` and it
resolves inside ``game/art/concepts``. Tiers follow :mod:`src.dashboard.lore.portraits`: they come
from the two asset manifests, never from a file name, and ``safe=1`` masks whatever is not
registered as T0. A T2 file is never served: T2 by either manifest, or by a card that locks it,
through the card's ``art.tier`` or the tier of the form the lock names.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

from src.artlab.jobs import repo_root
from src.dashboard.cast import health, service
from src.dashboard.lore import portraits
from src.dashboard.lore.index import LoreIndexError

CONTROL = Path(__file__).resolve().parents[3]
MODULE = "src.dashboard.cast.service"
TIMEOUT = 60

_JSON = "application/json; charset=utf-8"
_GET = {"/cast/meta": "meta", "/cast/view": "view", "/cast/profile": "profile",
        "/cast/health": "health", "/cast/composition": "composition"}
# path -> (op, the body keys that reach the service)
_POST = {"/cast/whatif": ("whatif", ("traits", "category", "forms")),
         "/cast/suggest": ("suggest", ("fixed", "count", "seed", "category", "forms")),
         "/cast/stub": ("stub", ("traits", "category")),
         "/cast/html": ("html", ())}
_STATUS = {"bad_request": 400, "not_found": 404, "invalid_cards": 422, "missing_dependency": 503}
_INDEX = re.compile(r"[0-9]{1,4}")
_IMAGE_TYPES = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                ".webp": "image/webp"}


def python_command() -> list[str]:
    venv = repo_root() / ".venv/bin/python"
    return [str(venv) if venv.exists() else sys.executable, "-m", MODULE]


def _failed(error: str, message: str) -> tuple[int, dict]:
    return _STATUS.get(error, 500), service.failure(error, message)


def run(request: dict, *, command: list[str] | None = None,
        timeout: float = TIMEOUT) -> tuple[int, dict]:
    """``(HTTP status, envelope)`` for one service request.

    ``command`` replaces the interpreter and module (tests); ``--repo`` is always appended.
    """
    cmd = [*(command or python_command()), "--repo", str(repo_root())]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONDONTWRITEBYTECODE": "1",
           "PYTHONPATH": str(CONTROL) + os.pathsep + os.environ.get("PYTHONPATH", "")}
    try:
        proc = subprocess.run(cmd, input=json.dumps(request), env=env, cwd=CONTROL,
                              capture_output=True, encoding="utf-8", timeout=timeout, check=False)
    except subprocess.TimeoutExpired:
        return _failed("timeout", f"the statistics service took more than {timeout} s")
    except (OSError, UnicodeError) as exc:
        print(f"cast: {exc}", file=sys.stderr)
        return _failed("internal", "the statistics service could not be run")
    try:
        answer = json.loads(proc.stdout)
    except json.JSONDecodeError:
        answer = None
    unknown = proc.returncode == service.UNKNOWN_CHARACTER_EXIT
    if not isinstance(answer, dict) or "ok" not in answer or not (proc.returncode == 0 or unknown):
        # The traceback names local paths: it goes to the server's own log only.
        print(f"cast: service exit {proc.returncode}\n{proc.stderr[-4000:]}", file=sys.stderr)
        return _failed("internal", "the statistics service failed")
    if answer["ok"] is True:
        return 200, answer
    return 404 if unknown else _STATUS.get(answer.get("error"), 500), answer


def _first(query: dict[str, list[str]], key: str) -> str | None:
    return (query.get(key) or [None])[0]


def _with_forms(request: dict) -> dict | None:
    """``forms`` as the service wants it (a bool); None when it is not 0 or 1."""
    if request.get("forms") is None:
        return request
    if request["forms"] not in (0, 1, "0", "1"):
        return None
    return {**request, "forms": request["forms"] in (1, "1")}


def _ask(op: str, params: dict) -> tuple[int, dict]:
    request = _with_forms(params)
    if request is None:
        return _failed("bad_request", "forms must be 0 or 1")
    return run({**request, "op": op})


def art(query: dict[str, list[str]]) -> tuple[int, dict | bytes, str]:
    """The n-th entry of a card's ``art.locks``, in the order the profile lists them."""
    cid, index = _first(query, "id"), _first(query, "index") or ""
    if not cid or not _INDEX.fullmatch(index):
        return (*_failed("bad_request", "id and a whole-number index are required"), _JSON)
    status, answer = run({"op": "art", "id": cid})
    if status != 200:
        return status, answer, _JSON
    locks = answer["data"]["locks"]
    if int(index) >= len(locks):
        return (*_failed("not_found", f"{cid!r} has no lock {int(index)}"), _JSON)
    lock = locks[int(index)]
    declared = lock["path"]
    repo = repo_root().resolve()
    target = (repo / declared).resolve()
    ctype = _IMAGE_TYPES.get(target.suffix.lower())
    if not (target.is_relative_to((repo / health.ART_REL).resolve()) and target.is_file() and ctype):
        return (*_failed("not_found", f"that lock names no image under {health.ART_REL}"), _JSON)
    try:
        rows = portraits._manifest_rows(repo)
    except LoreIndexError as exc:
        return (*_failed("internal", f"tiers are not readable: {exc}"), _JSON)
    # The file that holds the bytes decides, whatever name a manifest or a card gives it.
    t2_files = {(repo / "game" / key.removeprefix("res://")).resolve()
                for key, row in rows.items() if row.get("tier") == "T2" and key.startswith("res://")}
    tier = rows.get(portraits._res_path(target.relative_to(repo).as_posix()), {}).get("tier")
    if lock["t2"] or target in t2_files:
        return (*_failed("not_found", "that lock is not served: T2"), _JSON)
    if _first(query, "safe") in ("1", "true") and tier != "T0":
        return 200, portraits.mask_png(), "image/png"
    return 200, target.read_bytes(), ctype


def claims(method: str, path: str) -> bool:
    # Every /cast/ path, so that an unknown one also gets the envelope (404).
    return path.startswith("/cast/") and method in {"GET", "POST", "PUT", "PATCH", "DELETE"}


def handle(method: str, path: str, query: dict[str, list[str]], body: dict | None):
    if method == "GET" and path == "/cast/art":
        return art(query)
    if method == "GET" and path in _GET:
        keys = {"view": ("category", "forms"), "profile": ("id",)}.get(_GET[path], ())
        params = {key: _first(query, key) for key in keys if _first(query, key) is not None}
        if path == "/cast/profile" and "id" not in params:
            return (*_failed("bad_request", "id is required"), _JSON)
        return (*_ask(_GET[path], params), _JSON)
    if method == "POST" and path in _POST:
        op, keys = _POST[path]
        return (*_ask(op, {key: body[key] for key in keys if key in (body or {})}), _JSON)
    return (*_failed("not_found", f"no route {method} {path}"), _JSON)
