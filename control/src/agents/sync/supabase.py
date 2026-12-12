"""Private Supabase Storage adapter over a ``Transport`` (``supabase.rs``).

Object names are approved prefixes plus blob ids. Never sends the replica key, makes public
URLs or implements recovery.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from src.agents.store.jsontext import to_compact
from src.agents.store.text import trim
from src.agents.sync.auth import parse_project_url
from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import NOT_FOUND, SyncError, invalid, not_found, precondition
from src.agents.sync.transport import (
    BadPayload, Transport, encode_object_path, json_size, list_of_objects, opt_str, status_check,
)
from src.agents.sync.types import parse_blob_id

_FAILED = "supabase storage request failed"


@dataclass(frozen=True)
class StorageObject:
    name: str
    object: RemoteObject


def parse_bucket(bucket: str) -> str:
    bucket = trim(bucket)
    if (not bucket or ".." in bucket or "/" in bucket or "\\" in bucket
            or not all(char.isascii() and (char.isalnum() or char in "-_") for char in bucket)):
        raise invalid("supabase storage bucket is invalid")
    return bucket


def _item(row: dict) -> StorageObject | None:
    if not isinstance(row.get("name"), str):
        raise BadPayload
    metadata = row.get("metadata", {})
    if not isinstance(metadata, dict):
        raise BadPayload
    etag = opt_str(metadata, "eTag")
    try:
        blob_id = parse_blob_id(row["name"].rsplit("/", 1)[-1])
    except SyncError:
        return None
    if not etag:
        return None
    return StorageObject(row["name"], RemoteObject(blob_id, etag, json_size(metadata.get("size"))))


def parse_object_list(body: bytes) -> list[StorageObject]:
    """The list endpoint answers a top-level JSON array."""
    try:
        value = json.loads(body)
        items = [_item(row) for row in list_of_objects(value)]
    except (ValueError, RecursionError, BadPayload) as error:
        raise invalid("supabase storage list is not json") from error
    return [item for item in items if item is not None]


class SupabaseStorage(DriveClient):
    def __init__(self, transport: Transport, origin: str, bucket: str) -> None:
        self.transport = transport
        self.origin = parse_project_url(origin)
        self.bucket = parse_bucket(bucket)

    def __repr__(self) -> str:
        return "SupabaseStorage(***)"

    def _send(self, method: str, url: str, headers: list[tuple[str, str]] | None = None,
              body: bytes | None = None):
        response = self.transport.send(method, url, headers or [], body)
        status_check(response.status, _FAILED)
        return response

    def _object_url(self, name: str) -> str:
        return f"{self.origin}/storage/v1/object/{self.bucket}/{encode_object_path(name)}"

    def _list_objects(self, prefix: str) -> list[StorageObject]:
        body = to_compact({"prefix": prefix}).encode("utf-8")
        response = self._send("POST", f"{self.origin}/storage/v1/object/list/{self.bucket}",
                              [("Content-Type", "application/json")], body)
        return parse_object_list(response.body)

    def _find_name(self, name: str) -> StorageObject:
        for item in self._list_objects(name):
            if item.name == name:
                return item
        raise not_found()

    def _find(self, blob_id: str) -> StorageObject:
        for item in self._list_objects(""):
            if item.object.blob_id == blob_id:
                return item
        raise not_found()

    def _upload(self, name: str, data: bytes, expected: str | None) -> str:
        headers = [("Content-Type", "application/octet-stream"),
                   ("x-upsert", "true" if expected is not None else "false")]
        if expected is not None:
            headers.append(("If-Match", expected))
        self._send("POST", self._object_url(name), headers, data)
        # The object endpoint does not promise an ETag header: re-list the exact name.
        return self._find_name(name).object.etag

    def list(self, prefix: str) -> list[RemoteObject]:
        return [item.object for item in self._list_objects(prefix)]

    def get(self, blob_id: str) -> bytes:
        return self._send("GET", self._object_url(self._find(blob_id).name)).body

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        name = f"{prefix}{blob_id}"
        try:
            existing = self._find_name(name)
        except SyncError as error:
            if error.kind != NOT_FOUND:
                raise
            existing = None
        if existing is None and expected is None:
            return self._upload(name, data, None)
        if existing is not None and expected is not None and existing.object.etag == expected:
            return self._upload(name, data, expected)
        raise precondition()

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        found = self._find(blob_id)
        if found.object.etag != etag:
            raise precondition()
        self._send("DELETE", self._object_url(found.name), [("If-Match", etag)])
