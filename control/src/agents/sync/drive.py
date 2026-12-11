"""The provider-neutral storage contract, ``FakeDrive`` and ``FsDrive`` (``client.rs``, ``fs_drive.rs``).

Every provider implements ``DriveClient``: list, get, a conditional put, a conditional delete
and ``advance_replica``. Remote names are blob ids only. No merge, no keys. The sync commands
use ``FsDrive`` on ``CA_SYNC_FAKE_ROOT`` (else ``<home>/sync/remote``), as Rust does; the cloud
adapters (``google``, ``firebase``, ``supabase``, ``onedrive``, ``dropbox``) take an injected
``transport.Transport``.
"""

from __future__ import annotations

import copy
import os
from dataclasses import dataclass, field
from pathlib import Path

from src.agents.store.text import trim
from src.agents.sync.errors import NOT_FOUND, SyncError, io_error, not_found, precondition
from src.agents.sync.types import parse_blob_id, sha256_hex


@dataclass(frozen=True)
class RemoteObject:
    blob_id: str
    etag: str
    size: int


@dataclass
class ReplicaPut:
    prefix: str
    blob_id: str
    data: bytes
    expected_etag: str | None = None


@dataclass
class ReplicaAdvance:
    puts: list[ReplicaPut] = field(default_factory=list)
    prune_prefix: str | None = None


class DriveClient:
    """Storage operations every provider implements."""

    def list(self, prefix: str) -> list[RemoteObject]:
        raise NotImplementedError

    def get(self, blob_id: str) -> bytes:
        raise NotImplementedError

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        """Create when ``expected`` is None and nothing is there; replace when the etag matches."""
        raise NotImplementedError

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        raise NotImplementedError

    def advance_replica(self, plan: ReplicaAdvance) -> None:
        """Every put, then (only if they all succeeded) prune ``prune_prefix``."""
        for put in plan.puts:
            self.put_if_unmodified(put.prefix, put.blob_id, put.data, put.expected_etag)
        if plan.prune_prefix is not None:
            for item in self.list(plan.prune_prefix):
                self.delete_if_match(item.blob_id, item.etag)


@dataclass
class _Stored:
    data: bytes
    etag: str
    prefix: str


class FakeDrive(DriveClient):
    """In-memory ``DriveClient`` for tests. ``advance_replica`` is all or nothing."""

    def __init__(self) -> None:
        self.objects: dict[str, _Stored] = {}
        self.by_prefix: dict[str, set[str]] = {}

    def ciphertext_blobs(self) -> list[bytes]:
        """Ciphertexts currently stored. Leak tests scan these; do not log them."""
        return [stored.data for _, stored in sorted(self.objects.items())]

    def _put(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        stored = self.objects.get(blob_id)
        if not ((stored is not None and expected is not None and stored.etag == expected)
                or (stored is None and expected is None)):
            raise precondition()
        etag = sha256_hex(data)
        old = self.objects.pop(blob_id, None)
        if old is not None:
            self.by_prefix.get(old.prefix, set()).discard(blob_id)
        self.by_prefix.setdefault(prefix, set()).add(blob_id)
        self.objects[blob_id] = _Stored(bytes(data), etag, prefix)
        return etag

    def _delete(self, blob_id: str, etag: str) -> None:
        stored = self.objects.get(blob_id)
        if stored is None:
            raise not_found()
        if stored.etag != etag:
            raise precondition()
        del self.objects[blob_id]
        self.by_prefix.get(stored.prefix, set()).discard(blob_id)

    def list(self, prefix: str) -> list[RemoteObject]:
        return [RemoteObject(blob_id, self.objects[blob_id].etag, len(self.objects[blob_id].data))
                for blob_id in sorted(self.by_prefix.get(prefix, ())) if blob_id in self.objects]

    def get(self, blob_id: str) -> bytes:
        stored = self.objects.get(blob_id)
        if stored is None:
            raise not_found()
        return stored.data

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        return self._put(prefix, blob_id, data, expected)

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        self._delete(blob_id, etag)

    def advance_replica(self, plan: ReplicaAdvance) -> None:
        trial = copy.deepcopy(self)
        for put in plan.puts:
            trial._put(put.prefix, put.blob_id, put.data, put.expected_etag)
        if plan.prune_prefix is not None:
            for blob_id in sorted(trial.by_prefix.get(plan.prune_prefix, ())):
                stored = trial.objects.get(blob_id)
                if stored is None:
                    raise not_found()
                trial._delete(blob_id, stored.etag)
        self.objects, self.by_prefix = trial.objects, trial.by_prefix


def _etag_path(blob: Path) -> Path:
    return blob.with_name(blob.name + ".etag")


def _read_etag(blob: Path) -> str:
    """``read_etag``: the trimmed ``.etag`` text; a missing or non-UTF-8 file is NotFound."""
    try:
        return trim(_etag_path(blob).read_bytes().decode("utf-8"))
    except (OSError, UnicodeDecodeError) as error:
        raise not_found() from error


class FsDrive(DriveClient):
    """File-backed ``DriveClient`` for local two-profile rehearsal. Not a live account.

    ``<root>/<prefix>/<blob id>`` holds the bytes and ``<blob id>.etag`` the SHA-256 hex of them.
    """

    def __init__(self, root: Path) -> None:
        self.root = Path(root)
        try:
            self.root.mkdir(parents=True, exist_ok=True)
        except OSError as error:
            raise io_error(error) from error

    @classmethod
    def open_local(cls, home: Path) -> FsDrive:
        """Shared rehearsal root: ``CA_SYNC_FAKE_ROOT``, else ``<home>/sync/remote``."""
        explicit = os.environ.get("CA_SYNC_FAKE_ROOT", "")
        return cls(Path(explicit) if explicit else Path(home) / "sync" / "remote")

    def _dir_for(self, prefix: str) -> Path:
        return self.root / prefix.rstrip("/")

    def _find(self, blob_id: str) -> tuple[Path, str]:
        try:
            entries = list(os.scandir(self.root))
        except OSError as error:
            raise not_found() from error
        for entry in entries:
            path = Path(entry.path) / blob_id
            if path.is_file():
                return path, _read_etag(path)
        raise not_found()

    def list(self, prefix: str) -> list[RemoteObject]:
        try:
            entries = list(os.scandir(self._dir_for(prefix)))
        except OSError:
            return []
        out = []
        for entry in entries:
            name = entry.name
            if name.endswith(".etag"):
                continue
            try:
                blob_id = parse_blob_id(name)
            except SyncError:
                continue
            path = Path(entry.path)
            try:
                size = path.stat().st_size
            except OSError as error:
                raise io_error(error) from error
            out.append(RemoteObject(blob_id, _read_etag(path), size))
        return out

    def get(self, blob_id: str) -> bytes:
        path, _ = self._find(blob_id)
        try:
            return path.read_bytes()
        except OSError as error:
            raise io_error(error) from error

    def put_if_unmodified(self, prefix: str, blob_id: str, data: bytes, expected: str | None) -> str:
        path = self._dir_for(prefix) / blob_id
        exists = path.is_file()
        if not ((exists and expected is not None and _read_etag(path) == expected)
                or (not exists and expected is None)):
            raise precondition()
        etag = sha256_hex(data)
        try:
            self._dir_for(prefix).mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            _etag_path(path).write_bytes(etag.encode("ascii"))
        except OSError as error:
            raise io_error(error) from error
        return etag

    def delete_if_match(self, blob_id: str, etag: str) -> None:
        path, stored = self._find(blob_id)
        if stored != etag:
            raise precondition()
        try:
            _etag_path(path).unlink()
        except OSError:
            pass
        try:
            path.unlink()
        except OSError as error:
            raise io_error(error) from error


def is_not_found(error: SyncError) -> bool:
    return error.kind == NOT_FOUND
