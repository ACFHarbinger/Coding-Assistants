"""Private OneDrive App Folder adapter over a ``Transport`` (``onedrive.rs``).

Graph ``special/approot`` only. Object names are approved prefixes plus blob ids. Never makes
sharing links or uploads the replica key. Graph's eTag is opaque and kept exactly (quotes too).
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import NOT_FOUND, SyncError, invalid, not_found, precondition
from src.agents.sync.transport import (
    BadPayload, Transport, encode_object_path, json_size, list_of_objects, load_object, opt_str,
    status_check,
)
from src.agents.sync.types import parse_blob_id

GRAPH = "https://graph.microsoft.com/v1.0"
_FAILED = "onedrive request failed"


@dataclass(frozen=True)
class StorageObject:
    item_id: str | None
    object: RemoteObject


@dataclass(frozen=True)
class _Item:
    id: str
    name: str
    etag: str
    size: object
    parent_path: str | None


def _payload(row: dict) -> _Item:
    parent = row.get("parentReference")
    if parent is not None and not isinstance(parent, dict):
        raise BadPayload
    return _Item(opt_str(row, "id"), opt_str(row, "name"), opt_str(row, "eTag"), row.get("size"),
                 opt_str(parent, "path") if parent is not None else None)


def _relative_parent(path: str) -> str | None:
    parts = path.split("/approot:")
    if len(parts) < 2:
        return None
    rest = parts[1].lstrip("/")
    return rest.rstrip("/") if rest else None


def _item_path(item: _Item, fallback: str | None) -> str | None:
    if fallback:
        return fallback
    try:
        blob_id = parse_blob_id(item.name.rsplit("/", 1)[-1])
    except SyncError:
        return None
    parent = _relative_parent(item.parent_path) if item.parent_path is not None else None
    return f"{parent}/{blob_id}" if parent is not None else blob_id


def _storage_object(item: _Item, fallback: str | None) -> StorageObject | None:
    name = _item_path(item, fallback)
    if name is None:
        return None
    try:
        blob_id = parse_blob_id(name.rsplit("/", 1)[-1])
    except SyncError:
        return None
    if not item.etag:
        return None
    return StorageObject(item.id or None, RemoteObject(blob_id, item.etag, json_size(item.size)))


def parse_object_list(body: bytes, prefix: str) -> list[StorageObject]:
    try:
        payload = load_object(body)
        items = [_payload(row) for row in list_of_objects(payload["value"])] if "value" in payload else []
    except BadPayload as error:
        raise invalid("onedrive list is not json") from error
    out = []
    for item in items:
        filename = item.name.rsplit("/", 1)[-1]
        found = _storage_object(item, f"{prefix}{filename}" if prefix else None)
        if found is not None:
            out.append(found)
    return out


def parse_object(body: bytes, name: str | None) -> StorageObject:
    try:
        item = _payload(load_object(body))
    except BadPayload as error:
        raise invalid("onedrive object is not json") from error
    found = _storage_object(item, name)
    if found is None:
        raise invalid("onedrive object name")
    return found


class OneDriveStorage(DriveClient):
    def __init__(self, transport: Transport) -> None:
        self.transport = transport

    def __repr__(self) -> str:
        return "OneDriveStorage(***)"

    def _send(self, method: str, url: str, headers: list[tuple[str, str]] | None = None,
              body: bytes | None = None):
        response = self.transport.send(method, url, headers or [], body)
        status_check(response.status, _FAILED)
        return response

    @staticmethod
    def _children_url(prefix: str) -> str:
        folder = prefix.rstrip("/")
        if not folder:
            return f"{GRAPH}/me/drive/special/approot/children"
        return f"{GRAPH}/me/drive/special/approot:/{encode_object_path(folder)}:/children"

    def _list_objects(self, prefix: str) -> list[StorageObject]:
        response = self.transport.send("GET", self._children_url(prefix), [], None)
        if response.status == 404:
            return []
        status_check(response.status, _FAILED)
        return parse_object_list(response.body, prefix)

    def _find(self, blob_id: str) -> StorageObject:
        response = self._send("GET", f"{GRAPH}/me/drive/special/approot/search(q='{blob_id}')")
        for item in parse_object_list(response.body, ""):
            if item.object.blob_id == blob_id:
                return item
        raise not_found()

    @staticmethod
    def _item_id(found: StorageObject) -> str:
        if found.item_id is None:
            raise invalid("onedrive search result missing item id")
        return found.item_id

    def list(self, prefix: str) -> list[RemoteObject]:
        return [item.object for item in self._list_objects(prefix)]

    def get(self, blob_id: str) -> bytes:
        item_id = self._item_id(self._find(blob_id))
        return self._send("GET", f"{GRAPH}/me/drive/items/{item_id}/content").body

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        name = f"{prefix}{blob_id}"
        path = encode_object_path(name)
        try:
            existing = parse_object(self._send("GET", f"{GRAPH}/me/drive/special/approot:/{path}:").body, name)
        except SyncError as error:
            if error.kind != NOT_FOUND:
                raise
            existing = None
        if existing is None and expected is None:
            condition = ("If-None-Match", "*")
        elif existing is not None and expected is not None and existing.object.etag == expected:
            condition = ("If-Match", expected)
        else:
            raise precondition()
        response = self._send("PUT", f"{GRAPH}/me/drive/special/approot:/{path}:/content",
                              [("Content-Type", "application/octet-stream"), condition], data)
        return parse_object(response.body, name).object.etag

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        found = self._find(blob_id)
        if found.object.etag != etag:
            raise precondition()
        self._send("DELETE", f"{GRAPH}/me/drive/items/{self._item_id(found)}", [("If-Match", etag)])
