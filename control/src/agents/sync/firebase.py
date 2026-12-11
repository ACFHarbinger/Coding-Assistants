"""Firebase Storage adapter over a ``Transport`` (``firebase.rs``).

Object names are ``<prefix><blob id>``; the etag is the object generation and writes use
``x-goog-if-generation-match``. The key-envelope recovery path stays unused.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.text import trim
from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import NOT_FOUND, SyncError, invalid, not_found, precondition
from src.agents.sync.transport import (
    BadPayload, Transport, json_size, list_of_objects, load_object, status_check, url_encode,
)
from src.agents.sync.types import parse_blob_id

STORAGE_URL = "https://firebasestorage.googleapis.com/v0"
_FAILED = "firebase storage request failed"


@dataclass(frozen=True)
class StorageObject:
    name: str
    object: RemoteObject


def parse_bucket(bucket: str) -> str:
    bucket = trim(bucket)
    if (not bucket or ".." in bucket or "/" in bucket or "\\" in bucket
            or not all(char.isascii() and (char.isalnum() or char in ".-") for char in bucket)):
        raise invalid("firebase storage bucket is invalid")
    return bucket


def _json_token(value: object) -> str:
    """A generation given as a string or a JSON number (serde's number text); else empty."""
    if isinstance(value, str):
        return value
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return repr(value)
    return ""


def _item(row: dict) -> StorageObject | None:
    if not isinstance(row.get("name"), str):
        raise BadPayload
    name = row["name"]
    try:
        blob_id = parse_blob_id(name.rsplit("/", 1)[-1])
    except SyncError:
        return None
    return StorageObject(name, RemoteObject(blob_id, _json_token(row.get("generation")), json_size(row.get("size"))))


def parse_object_list(body: bytes) -> list[StorageObject]:
    try:
        payload = load_object(body)
        items = [_item(row) for row in list_of_objects(payload["items"])] if "items" in payload else []
    except BadPayload as error:
        raise invalid("firebase storage list is not json") from error
    return [item for item in items if item is not None]


def parse_object(body: bytes) -> StorageObject:
    try:
        item = _item(load_object(body))
    except BadPayload as error:
        raise invalid("firebase storage object is not json") from error
    if item is None:
        raise invalid("firebase storage object name")
    return item


class FirebaseStorage(DriveClient):
    def __init__(self, transport: Transport, bucket: str) -> None:
        self.transport = transport
        self.bucket = parse_bucket(bucket)

    def __repr__(self) -> str:
        return "FirebaseStorage(***)"

    def _send(self, method: str, url: str, headers: list[tuple[str, str]] | None = None,
              body: bytes | None = None):
        response = self.transport.send(method, url, headers or [], body)
        status_check(response.status, _FAILED, conflict_is_precondition=False)
        return response

    def _object_url(self, name: str, alt_media: bool = False) -> str:
        url = f"{STORAGE_URL}/b/{self.bucket}/o/{url_encode(name)}"
        return url + "?alt=media" if alt_media else url

    def _list_objects(self, prefix: str) -> list[StorageObject]:
        return parse_object_list(self._send("GET", f"{STORAGE_URL}/b/{self.bucket}/o?prefix={url_encode(prefix)}").body)

    def _find(self, blob_id: str) -> StorageObject:
        for item in self._list_objects(""):
            if item.object.blob_id == blob_id:
                return item
        raise not_found()

    def _upload(self, name: str, data: bytes, generation: str) -> str:
        response = self._send("POST", f"{STORAGE_URL}/b/{self.bucket}/o?name={url_encode(name)}",
                              [("Content-Type", "application/octet-stream"),
                               ("x-goog-if-generation-match", generation)], data)
        return parse_object(response.body).object.etag

    def list(self, prefix: str) -> list[RemoteObject]:
        return [item.object for item in self._list_objects(prefix)]

    def get(self, blob_id: str) -> bytes:
        return self._send("GET", self._object_url(self._find(blob_id).name, True)).body

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        name = f"{prefix}{blob_id}"
        try:
            existing = parse_object(self._send("GET", self._object_url(name)).body)
        except SyncError as error:
            if error.kind != NOT_FOUND:
                raise
            existing = None
        if existing is None and expected is None:
            return self._upload(name, data, "0")
        if existing is not None and expected is not None and existing.object.etag == expected:
            return self._upload(name, data, expected)
        raise precondition()

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        found = self._find(blob_id)
        if found.object.etag != etag:
            raise precondition()
        self._send("DELETE", self._object_url(found.name), [("x-goog-if-generation-match", etag)])
