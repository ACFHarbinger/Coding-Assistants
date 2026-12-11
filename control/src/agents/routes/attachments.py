"""Attachment routes, ``/ca/attachments`` (plan §5 row "attachments", 3 commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_save_attachment`` | ``POST /ca/attachments`` ``{filename, mime, data_base64}`` | ANY |
| ``hub_get_attachment`` | ``GET /ca/attachments/{id}`` | ANY |
| ``hub_save_attachment_to_path`` | ``POST /ca/attachments/{id}/save-to-path`` ``{target_path}`` | OVERSEER |

Bytes travel as standard base64 text, as over Tauri (``SaveAttachmentArgs`` and
``AttachmentPayload``); the body keys are the Rust field names. A save answers with the
``AttachmentRecord``; a get answers ``{record, data_base64}``, or ``null`` for an unknown
id. Uploads are capped at 20 MiB of data, so the save row's body limit is the base64 size
of that plus 64 KiB for the rest of the body. Writing to a caller's path is OVERSEER
(plan §5).
"""

from __future__ import annotations

import base64

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.routes import _p6_body as b
from src.agents.store import attachments
from src.agents.store.journal import io_error
from src.shared.errors import JobError
from src.shared.request import Request

SAVE_PATH = "/ca/attachments"
SAVE_BODY_LIMIT = 4 * -(-attachments.MAX_ATTACHMENT_BYTES // 3) + 65_536
BODY_LIMITS = {("POST", SAVE_PATH): SAVE_BODY_LIMIT}


def hub_save_attachment(request: Request) -> dict:
    data = b.body(request)
    filename = b.text(data, "filename")
    mime = b.text(data, "mime")
    encoded = b.text(data, "data_base64")
    try:
        raw = attachments.decode_base64(encoded)
    except attachments.Base64Error as err:
        raise JobError(f"invalid base64 attachment data: {err}") from err
    return b.with_hub(lambda hub: attachments.save_attachment(hub, filename, mime, raw))


def hub_get_attachment(request: Request) -> dict | None:
    attachment_id = request.args[0]
    found = b.with_hub(lambda hub: attachments.read_attachment(hub, attachment_id))
    if found is None:
        return None
    record, raw = found
    return {"record": record, "data_base64": base64.b64encode(raw).decode("ascii")}


def hub_save_attachment_to_path(request: Request) -> None:
    attachment_id = request.args[0]
    target = b.text(b.body(request), "target_path")
    found = b.with_hub(lambda hub: attachments.read_attachment(hub, attachment_id))
    if found is None:
        raise JobError(f"Attachment not found: {attachment_id}", 404)
    try:
        with open(target, "wb") as handle:
            handle.write(found[1])
    except OSError as exc:
        raise JobError(f"Failed to write attachment to {target}: {io_error(exc).message}") from exc
    except ValueError as exc:  # an embedded NUL; Rust's io::Error text for it
        raise JobError(f"Failed to write attachment to {target}: "
                       "file name contained an unexpected NUL byte") from exc
    return None


ROUTES = (
    Route("POST", SAVE_PATH, ANY, hub_save_attachment),
    Route("GET", "/ca/attachments/{id}", ANY, hub_get_attachment),
    Route("POST", "/ca/attachments/{id}/save-to-path", OVERSEER, hub_save_attachment_to_path),
)
