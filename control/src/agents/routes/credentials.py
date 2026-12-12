"""Credentials family: the write-only credential commands and linked accounts (lane P10).

| Tauri command | Route |
| --- | --- |
| ``settings_list_credential_fields`` | ``GET /ca/settings/credentials/fields`` |
| ``settings_get_credential_status(field_id)`` | ``GET /ca/settings/credentials/status?field_id=`` |
| ``settings_set_credential(field_id, value)`` | ``POST /ca/settings/credentials/set`` |
| ``settings_clear_credential(field_id)`` | ``POST /ca/settings/credentials/clear`` |
| ``hub_list_linked_accounts`` | ``GET /ca/settings/credentials/accounts`` |
| ``hub_link_account_cli(provider, external_label?)`` | ``POST /ca/settings/credentials/accounts/link-cli`` |
| ``hub_unlink_account(provider)`` | ``POST /ca/settings/credentials/accounts/unlink`` |

Every row is OVERSEER, the reads too. A status is ``{key, source, isSet, updatedAt}``
(``source``: ``keychain``, ``file``, ``env_var`` or ``none``); a stored value is never
returned. An unknown field id is 404; a configuration field, a blank value or a bad provider
or label is 400; a locked keychain is 503.
"""

from __future__ import annotations

from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.settings import credentials, credentials_accounts
from src.shared.errors import JobError
from src.shared.request import Request


def _field_id_query(request: Request) -> str:
    value = b.query_text(request, "field_id")
    if value is None:
        raise JobError("field_id must be a string")
    return value


def settings_list_credential_fields(_request: Request) -> list[dict]:
    return credentials.list_credential_fields()


def settings_get_credential_status(request: Request) -> dict:
    return credentials.credential_status(_field_id_query(request))


def settings_set_credential(request: Request) -> dict:
    data = b.body(request)
    return credentials.set_credential(b.text(data, "field_id"), b.text(data, "value"))


def settings_clear_credential(request: Request) -> dict:
    return credentials.clear_credential(b.text(b.body(request), "field_id"))


def hub_list_linked_accounts(_request: Request) -> list[dict]:
    return b.with_hub(credentials_accounts.linked_account_statuses)


def hub_link_account_cli(request: Request) -> dict:
    data = b.body(request)
    return credentials_accounts.link_account_cli(b.text(data, "provider"), b.opt_text(data, "external_label"))


def hub_unlink_account(request: Request) -> bool:
    return credentials_accounts.unlink_account_cmd(b.text(b.body(request), "provider"))


ROUTES: tuple[Route, ...] = (
    Route("GET", "/ca/settings/credentials/fields", OVERSEER, settings_list_credential_fields),
    Route("GET", "/ca/settings/credentials/status", OVERSEER, settings_get_credential_status),
    Route("POST", "/ca/settings/credentials/set", OVERSEER, settings_set_credential),
    Route("POST", "/ca/settings/credentials/clear", OVERSEER, settings_clear_credential),
    Route("GET", "/ca/settings/credentials/accounts", OVERSEER, hub_list_linked_accounts),
    Route("POST", "/ca/settings/credentials/accounts/link-cli", OVERSEER, hub_link_account_cli),
    Route("POST", "/ca/settings/credentials/accounts/unlink", OVERSEER, hub_unlink_account),
)
