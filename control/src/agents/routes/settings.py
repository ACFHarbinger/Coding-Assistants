"""Settings family, read side: the Tauri settings commands that only read ``settings.toml``.

| Tauri command | Route |
| --- | --- |
| ``settings_get_effective(workspace?)`` | ``GET /ca/settings/effective?workspace=`` |
| ``settings_get_load_status`` | ``GET /ca/settings/load-status`` |
| ``settings_list_profiles`` | ``GET /ca/settings/profiles`` |
| ``settings_list_harnesses(workspace?)`` | ``GET /ca/settings/harnesses?workspace=`` |

Every read opens the file again, as the Tauri commands did. A missing or broken file
still answers with the defaults; only load-status says why, and never with the path.
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.settings import SettingsStore
from src.shared.request import Request


def _workspace(req: Request) -> str | None:
    return req.q("workspace", None)


def effective(req: Request) -> dict:
    return SettingsStore.open().effective(_workspace(req)).to_json()


def load_status(req: Request) -> dict:
    del req
    return SettingsStore.open().load.to_json()


def profiles(req: Request) -> list[dict]:
    del req
    return [profile.to_json() for profile in SettingsStore.open().list_profiles()]


def harnesses(req: Request) -> list[dict]:
    return [row.to_json() for row in SettingsStore.open().effective(_workspace(req)).harnesses]


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/settings/effective", OVERSEER, effective),
    Route("GET", "/ca/settings/load-status", OVERSEER, load_status),
    Route("GET", "/ca/settings/profiles", OVERSEER, profiles),
    Route("GET", "/ca/settings/harnesses", OVERSEER, harnesses),
)
