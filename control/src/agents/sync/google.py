"""Google Drive ``drive.appdata`` adapter over a ``Transport`` (``google.rs``).

File names are blob ids only; folders are mapped from remote prefixes to Drive folder ids.
``repr`` and errors never carry credentials.
"""

from __future__ import annotations

from dataclasses import dataclass

from src.agents.store.jsontext import to_compact
from src.agents.sync.drive import DriveClient, RemoteObject
from src.agents.sync.errors import NOT_FOUND, SyncError, invalid, not_found, precondition
from src.agents.sync.transport import (
    BadPayload, Transport, list_of_objects, load_object, opt_str, parse_u64, status_check, url_encode,
)
from src.agents.sync.types import parse_blob_id

FILES_URL = "https://www.googleapis.com/drive/v3/files"
UPLOAD_URL = "https://www.googleapis.com/upload/drive/v3/files"
_FAILED = "google drive request failed"


@dataclass(frozen=True)
class DriveFile:
    google_id: str
    object: RemoteObject


def _file_payload(row: dict) -> tuple[str, str, str | None, str | None]:
    if not isinstance(row.get("id"), str) or not isinstance(row.get("name"), str):
        raise BadPayload
    return row["id"], row["name"], opt_str(row, "size", None), opt_str(row, "etag", None)


def parse_file_list(body: bytes) -> list[DriveFile]:
    """Files whose name is a blob id; any other name is skipped."""
    try:
        payload = load_object(body)
        rows = [_file_payload(row) for row in list_of_objects(payload["files"])] if "files" in payload else []
    except BadPayload as error:
        raise invalid("google drive list is not json") from error
    out = []
    for google_id, name, size, etag in rows:
        try:
            blob_id = parse_blob_id(name)
        except SyncError:
            continue
        parsed = parse_u64(size) if size is not None else None
        out.append(DriveFile(google_id, RemoteObject(blob_id, etag or "", parsed or 0)))
    return out


def list_query(folder_id: str, name: str | None = None) -> str:
    query = f"'{folder_id}' in parents and trashed = false"
    if name is not None:
        query += f" and name = '{name}'"
    return url_encode(query)


class GoogleDrive(DriveClient):
    def __init__(self, transport: Transport, folders: dict[str, str]) -> None:
        self.transport = transport
        self.folders = dict(folders)

    def __repr__(self) -> str:
        return "GoogleDrive(***)"

    def _send(self, method: str, url: str, headers: list[tuple[str, str]] | None = None,
              body: bytes | None = None):
        response = self.transport.send(method, url, headers or [], body)
        status_check(response.status, _FAILED, conflict_is_precondition=False)
        return response

    def _folder_id(self, prefix: str) -> str:
        folder = self.folders.get(prefix)
        if folder is None:
            raise invalid("unknown drive folder prefix")
        return folder

    def _search(self, query: str) -> list[DriveFile]:
        url = f"{FILES_URL}?spaces=appDataFolder&fields=files(id,name,size,etag)&q={query}"
        return parse_file_list(self._send("GET", url).body)

    def _by_name(self, blob_id: str) -> DriveFile:
        files = self._search(url_encode(f"name = '{blob_id}' and trashed = false"))
        if not files:
            raise not_found()
        return files[0]

    def _lookup(self, prefix: str, blob_id: str) -> DriveFile:
        files = self._search(list_query(self._folder_id(prefix), blob_id))
        if not files:
            raise not_found()
        return files[0]

    def list(self, prefix: str) -> list[RemoteObject]:
        return [item.object for item in self._search(list_query(self._folder_id(prefix)))]

    def get(self, blob_id: str) -> bytes:
        found = self._by_name(blob_id)
        return self._send("GET", f"{FILES_URL}/{found.google_id}?alt=media").body

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        try:
            existing = self._lookup(prefix, blob_id)
        except SyncError as error:
            if error.kind != NOT_FOUND:
                raise
            existing = None
        if existing is None and expected is None:
            return self._create(prefix, blob_id, data)
        if existing is not None and expected is not None and existing.object.etag == expected:
            return self._replace(existing.google_id, expected, data)
        raise precondition()

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        found = self._by_name(blob_id)
        if found.object.etag != etag:
            raise precondition()
        self._send("DELETE", f"{FILES_URL}/{found.google_id}", [("If-Match", found.object.etag)])

    def _create(self, prefix: str, blob_id: str, data: bytes) -> str:
        metadata = to_compact({"name": blob_id, "parents": [self._folder_id(prefix)]})
        response = self._send("POST", f"{UPLOAD_URL}?uploadType=multipart&spaces=appDataFolder",
                              [("Content-Type", "application/json")], metadata.encode("utf-8"))
        try:
            google_id = _file_payload(load_object(response.body))[0]
        except BadPayload as error:
            raise invalid("google drive create is not json") from error
        return self._replace(google_id, "", data)

    def _replace(self, google_id: str, etag: str, data: bytes) -> str:
        headers = [("Content-Type", "application/octet-stream")]
        if etag:
            headers.append(("If-Match", etag))
        response = self._send("PATCH", f"{UPLOAD_URL}/{google_id}?uploadType=media", headers, data)
        return response.etag or ""
