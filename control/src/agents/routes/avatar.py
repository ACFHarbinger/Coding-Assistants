"""Agent avatar routes, ``/ca/agents/avatar`` (plan §5 row "avatar, vtuber"; the avatar half).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_set_agent_avatar`` | ``POST /ca/agents/avatar`` ``{agent_id, filename, mime, data_base64}`` | OVERSEER |
| ``hub_clear_agent_avatar`` | ``DELETE /ca/agents/avatar?agent_id`` | OVERSEER |
| ``hub_read_avatar_preview`` | ``GET /ca/agents/avatar/preview?path`` | OVERSEER |

The body keys are ``SetAgentAvatarArgs``'s fields in snake_case; agent ids travel in the body
or the query because they can hold ``/``. Set and clear answer the updated ``AgentRecord``.
When ``data_base64`` is empty, ``filename`` is read as a file path (the desktop picker's
fallback), and the preview reads a path too, so all three need the overseer (plan §5). The
preview answers ``{dataBase64, mime}`` as Tauri did. None of them emitted an event in Tauri.
Uploads are capped at 20 MiB, as attachments are.
"""

from __future__ import annotations

import base64
import os

from src.agents.providers.values import io_error_text
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.routes.attachments import SAVE_BODY_LIMIT
from src.agents.store import attachments, avatars
from src.agents.workspace import rustpath
from src.shared.errors import JobError
from src.shared.request import Request

PATH = "/ca/agents/avatar"
BODY_LIMITS = {("POST", PATH): SAVE_BODY_LIMIT}
IMAGE_MIMES = {"png": "image/png", "jpg": "image/jpeg", "jpeg": "image/jpeg", "gif": "image/gif",
               "webp": "image/webp"}


def _read_file(path: str) -> bytes:
    try:
        with open(path, "rb") as handle:
            return handle.read()
    except OSError as err:
        raise JobError(f"failed to read {path}: {io_error_text(err)}", 500) from err


def avatar_bytes(filename: str, data_base64: str) -> tuple[str, bytes]:
    """``avatar_bytes``: the decoded upload, else the file ``filename`` names."""
    if data_base64:
        try:
            return filename, attachments.decode_base64(data_base64)
        except attachments.Base64Error as err:
            raise JobError(f"invalid base64 avatar data: {err}") from err
    if "\0" in filename or not os.path.isfile(filename):
        raise JobError("avatar data is empty (provide dataBase64 or an existing file path)")
    return rustpath.file_name(filename) or "avatar", _read_file(filename)


def guess_image_mime(path: str) -> str:
    ext = rustpath.extension(path)
    return IMAGE_MIMES.get(ext.encode("utf-8").lower().decode("utf-8") if ext is not None else "",
                           "application/octet-stream")


def hub_set_agent_avatar(request: Request) -> dict:
    body = b.body(request)
    agent_id = b.text(body, "agent_id")
    mime = b.text(body, "mime")
    filename, data = avatar_bytes(b.text(body, "filename"), b.text(body, "data_base64"))
    return b.with_hub(lambda hub: avatars.set_agent_avatar(hub, agent_id, filename, mime, data))


def hub_clear_agent_avatar(request: Request) -> dict:
    agent_id = b.query_text(request, "agent_id") or ""
    return b.with_hub(lambda hub: avatars.clear_agent_avatar(hub, agent_id))


def hub_read_avatar_preview(request: Request) -> dict:
    path = b.query_text(request, "path") or ""
    if "\0" in path or not os.path.isfile(path):
        raise JobError(f"avatar preview file not found: {path}", 404)
    data = _read_file(path)
    return {"dataBase64": base64.b64encode(data).decode("ascii"), "mime": guess_image_mime(path)}


ROUTES = (
    Route("POST", PATH, OVERSEER, hub_set_agent_avatar),
    Route("DELETE", PATH, OVERSEER, hub_clear_agent_avatar),
    Route("GET", f"{PATH}/preview", OVERSEER, hub_read_avatar_preview),
)
