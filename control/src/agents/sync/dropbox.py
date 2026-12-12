"""Private Dropbox app-folder adapter over a ``Transport`` (``dropbox.rs``).

Paths are ``/<prefix><blob id>`` under the app folder; the etag is the file ``rev``. Never
makes shared links or uploads the replica key. JSON bodies and ``Dropbox-API-Arg`` are compact
with sorted keys, as ``serde_json::json!`` writes them.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.jsontext import to_compact
from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import SyncError, invalid, not_found, precondition
from src.agents.sync.transport import (
    BadPayload, HttpResponse, Transport, json_size, list_of_objects, load_object, opt_str,
    status_check,
)
from src.agents.sync.types import parse_blob_id

API = "https://api.dropboxapi.com/2"
CONTENT = "https://content.dropboxapi.com/2"
_FAILED = "dropbox request failed"
_JSON = ("Content-Type", "application/json")


@dataclass(frozen=True)
class StorageObject:
    path: str
    object: RemoteObject


def _entry(row: dict) -> StorageObject | None:
    tag, name = opt_str(row, ".tag"), opt_str(row, "name")
    path_display, rev = opt_str(row, "path_display"), opt_str(row, "rev")
    if tag == "folder":
        return None
    if path_display.startswith("/"):
        path = path_display
    elif not path_display:
        path = f"/{name}"
    else:
        path = f"/{path_display}"
    try:
        blob_id = parse_blob_id(path.rsplit("/", 1)[-1])
    except SyncError:
        return None
    if not rev:
        return None
    return StorageObject(path, RemoteObject(blob_id, rev, json_size(row.get("size"))))


def parse_entry_list(body: bytes) -> list[StorageObject]:
    try:
        payload = load_object(body)
        entries = [_entry(row) for row in list_of_objects(payload["entries"])] if "entries" in payload else []
    except BadPayload as error:
        raise invalid("dropbox list is not json") from error
    return [entry for entry in entries if entry is not None]


def parse_entry(body: bytes) -> StorageObject:
    try:
        entry = _entry(load_object(body))
    except BadPayload as error:
        raise invalid("dropbox object is not json") from error
    if entry is None:
        raise invalid("dropbox object name")
    return entry


class DropboxStorage(DriveClient):
    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def __repr__(self) -> str:
        return "DropboxStorage(***)"

    def _post(self, url: str, headers: list[tuple[str, str]], body: bytes | None,
              missing_is_empty: bool = False) -> HttpResponse | None:
        response = self.transport.send("POST", url, headers, body)
        if missing_is_empty and response.status in (404, 409):
            return None
        status_check(response.status, _FAILED)
        return response

    def _list_objects(self, prefix: str) -> list[StorageObject]:
        folder = prefix.rstrip("/")
        body = to_compact({"path": f"/{folder}" if folder else "", "recursive": prefix == ""})
        response = self._post(f"{API}/files/list_folder", [_JSON], body.encode("utf-8"), missing_is_empty=True)
        return parse_entry_list(response.body) if response is not None else []

    def _find(self, blob_id: str) -> StorageObject:
        for item in self._list_objects(""):
            if item.object.blob_id == blob_id:
                return item
        raise not_found()

    def list(self, prefix: str) -> list[RemoteObject]:
        return [item.object for item in self._list_objects(prefix)]

    def get(self, blob_id: str) -> bytes:
        arg = to_compact({"path": self._find(blob_id).path})
        return self._post(f"{CONTENT}/files/download", [("Dropbox-API-Arg", arg)], None).body

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        path = f"/{prefix}{blob_id}"
        response = self._post(f"{API}/files/get_metadata", [_JSON], to_compact({"path": path}).encode("utf-8"),
                              missing_is_empty=True)
        existing = parse_entry(response.body) if response is not None else None
        if existing is None and expected is None:
            mode: object = "add"
        elif existing is not None and expected is not None and existing.object.etag == expected:
            mode = {".tag": "update", "update": expected}
        else:
            raise precondition()
        arg = to_compact({"path": path, "mode": mode, "autorename": False})
        response = self._post(f"{CONTENT}/files/upload",
                              [("Content-Type", "application/octet-stream"), ("Dropbox-API-Arg", arg)], data)
        return parse_entry(response.body).object.etag

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        found = self._find(blob_id)
        if found.object.etag != etag:
            raise precondition()
        body = to_compact({"path": found.path, "parent_rev": etag})
        self._post(f"{API}/files/delete_v2", [_JSON], body.encode("utf-8"))
