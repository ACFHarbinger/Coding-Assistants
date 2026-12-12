"""Cloud-sync routes, ``/ca/sync`` (``src-tauri/src/commands/hub/sync.rs``, 17 commands).

| Tauri command | Route | Role |
| --- | --- | --- |
| ``hub_sync_preview`` | ``GET /ca/sync/preview`` | any |
| ``hub_sync_status`` | ``GET /ca/sync/status``: ``{plan, lock}`` | any |
| ``hub_sync_start`` | ``POST /ca/sync/start`` ``{action}`` | overseer |
| ``hub_sync_retry`` | ``POST /ca/sync/retry`` | overseer |
| ``hub_sync_cancel`` | ``POST /ca/sync/cancel`` | overseer |
| ``hub_sync_conflicts`` | ``GET /ca/sync/conflicts`` | any |
| ``hub_sync_resolve`` | ``POST /ca/sync/conflicts/resolve`` ``{slug, choice}`` | overseer |
| ``hub_sync_tombstones`` | ``GET /ca/sync/tombstones`` | any |
| ``hub_sync_expired`` | ``GET /ca/sync/expired`` | any |
| ``hub_sync_purge_expired`` | ``POST /ca/sync/purge-expired`` ``{confirm}`` | overseer |
| ``hub_sync_devices`` | ``GET /ca/sync/devices`` | any |
| ``hub_sync_register`` | ``POST /ca/sync/devices/register`` ``{id}`` | overseer |
| ``hub_sync_trust`` | ``POST /ca/sync/devices/trust`` ``{id}`` | overseer |
| ``hub_sync_revoke`` | ``POST /ca/sync/devices/revoke`` ``{id}`` | overseer |
| ``hub_sync_history`` | ``GET /ca/sync/history`` | any |
| ``hub_sync_diagnostics`` | ``GET /ca/sync/diagnostics`` | any |
| ``hub_sync_limits`` | ``GET /ca/sync/limits`` | any |

Start and retry run the transfer inside the request and leave the hub lock held, even after a
failure, until cancel, as the desktop did. They use ``FsDrive`` (``CA_SYNC_FAKE_ROOT``, else
``<data dir>/sync/remote``); no cloud provider is reached. A refusal is ``SyncError``'s text:
400, 404 or 409 by kind. No events are emitted (Rust emits none).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from src.agents.routes import ANY, OVERSEER, Route
from src.agents.store import StoreError, open_hub, sync_lock
from src.agents.store.hub import Hub, hub_schema_version
from src.agents.sync import history, ops, plan, review, tombstone, trust
from src.agents.sync.errors import SyncError
from src.agents.sync.types import parse_device_id
from src.shared.errors import JobError
from src.shared.request import Request


def _with_hub(work: Callable[[Hub], object]) -> object:
    """``open_store()`` then ``work``; store and sync errors become ``JobError``."""
    try:
        with open_hub() as hub:
            return work(hub)
    except StoreError as err:
        raise err.job_error() from err
    except SyncError as err:
        raise err.job_error() from err


def _home(hub: Hub) -> Path:
    return Path(hub.data_dir)


def _schema(hub: Hub) -> int:
    return hub_schema_version(hub.conn)


def _text(request: Request, key: str) -> str:
    value = request.body.get(key)
    if not isinstance(value, str):
        raise JobError(f"{key} must be a string")
    return value


def hub_sync_preview(_request: Request) -> dict:
    return _with_hub(lambda hub: plan.build_plan(_home(hub), _schema(hub), "preview"))


def hub_sync_status(_request: Request) -> dict:
    def work(hub: Hub) -> dict:
        built = plan.build_plan(_home(hub), _schema(hub), "status")
        return {"plan": built, "lock": sync_lock.read(_home(hub))}
    return _with_hub(work)


def hub_sync_start(request: Request) -> dict:
    action = _text(request, "action")
    return _with_hub(lambda hub: plan.start_persisted(_home(hub), _schema(hub), action))


def hub_sync_retry(_request: Request) -> dict:
    return _with_hub(lambda hub: plan.start_persisted(_home(hub), _schema(hub), "retry"))


def hub_sync_cancel(_request: Request) -> None:
    _with_hub(lambda hub: sync_lock.release(_home(hub)))
    return None


def hub_sync_conflicts(_request: Request) -> list[dict]:
    return _with_hub(lambda hub: review.list_conflicts(_home(hub)))


def hub_sync_resolve(request: Request) -> dict:
    slug, choice = _text(request, "slug"), _text(request, "choice")

    def work(hub: Hub) -> dict:
        return review.apply_choice(hub, slug, review.parse_choice(choice))
    return _with_hub(work)


def hub_sync_tombstones(_request: Request) -> list[dict]:
    return _with_hub(lambda hub: tombstone.list_tombstones(_home(hub)))


def hub_sync_expired(_request: Request) -> list[dict]:
    return _with_hub(lambda hub: tombstone.expired_cleanup_candidates(_home(hub)))


def hub_sync_purge_expired(request: Request) -> dict:
    confirm = request.body.get("confirm")
    if not isinstance(confirm, bool):
        raise JobError("confirm must be a boolean")
    if not confirm:
        raise JobError("purge-expired requires confirm")
    return _with_hub(lambda hub: tombstone.purge_expired(hub, [], True))


def hub_sync_devices(_request: Request) -> dict:
    return _with_hub(lambda hub: trust.list_trust(_home(hub)))


def _device_route(change: Callable[[Path, str], dict]) -> Callable[[Request], dict]:
    def handler(request: Request) -> dict:
        raw = _text(request, "id")
        return _with_hub(lambda hub: change(_home(hub), parse_device_id(raw)))
    return handler


hub_sync_register = _device_route(trust.register)
hub_sync_trust = _device_route(trust.retrust)
hub_sync_revoke = _device_route(trust.revoke)


def hub_sync_history(_request: Request) -> list[dict]:
    return _with_hub(lambda hub: history.list_history(_home(hub)))


def hub_sync_diagnostics(_request: Request) -> dict:
    return _with_hub(lambda hub: history.export_diagnostics(_home(hub)))


def hub_sync_limits(_request: Request) -> dict:
    return _with_hub(lambda hub: ops.ensure_limits(_home(hub)))


ROUTES = (
    Route("GET", "/ca/sync/preview", ANY, hub_sync_preview),
    Route("GET", "/ca/sync/status", ANY, hub_sync_status),
    Route("POST", "/ca/sync/start", OVERSEER, hub_sync_start),
    Route("POST", "/ca/sync/retry", OVERSEER, hub_sync_retry),
    Route("POST", "/ca/sync/cancel", OVERSEER, hub_sync_cancel),
    Route("GET", "/ca/sync/conflicts", ANY, hub_sync_conflicts),
    Route("POST", "/ca/sync/conflicts/resolve", OVERSEER, hub_sync_resolve),
    Route("GET", "/ca/sync/tombstones", ANY, hub_sync_tombstones),
    Route("GET", "/ca/sync/expired", ANY, hub_sync_expired),
    Route("POST", "/ca/sync/purge-expired", OVERSEER, hub_sync_purge_expired),
    Route("GET", "/ca/sync/devices", ANY, hub_sync_devices),
    Route("POST", "/ca/sync/devices/register", OVERSEER, hub_sync_register),
    Route("POST", "/ca/sync/devices/trust", OVERSEER, hub_sync_trust),
    Route("POST", "/ca/sync/devices/revoke", OVERSEER, hub_sync_revoke),
    Route("GET", "/ca/sync/history", ANY, hub_sync_history),
    Route("GET", "/ca/sync/diagnostics", ANY, hub_sync_diagnostics),
    Route("GET", "/ca/sync/limits", ANY, hub_sync_limits),
)
