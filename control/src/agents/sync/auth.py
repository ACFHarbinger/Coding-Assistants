"""Provider identity helpers (``*_auth.rs``): credential names, token parsing, refresh forms.

No network. Tokens come from ``credentials.resolve`` and are wrapped in ``Secret``; a raw
token-endpoint body is never returned or put in an error. ``TrustedAccount`` is presence only:
provider, label, source; never an email, uid or token.
"""

from __future__ import annotations

import json

from src.agents.store.text import trim
from src.agents.sync import credentials
from src.agents.sync.credentials import Secret
from src.agents.sync.errors import invalid

# Google Drive
REFRESH_TOKEN_KEY = "GOOGLE_DRIVE_REFRESH_TOKEN"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DRIVE_APPDATA_SCOPE = "https://www.googleapis.com/auth/drive.appdata"
# Firebase
FIREBASE_REFRESH_TOKEN_KEY = "FIREBASE_REFRESH_TOKEN"
FIREBASE_API_KEY = "FIREBASE_API_KEY"
FIREBASE_STORAGE_BUCKET_KEY = "FIREBASE_STORAGE_BUCKET"
SECURE_TOKEN_URL = "https://securetoken.googleapis.com/v1/token"
# Supabase
SUPABASE_ACCESS_TOKEN_KEY = "SUPABASE_ACCESS_TOKEN"
SUPABASE_URL_KEY = "SUPABASE_URL"
SUPABASE_STORAGE_BUCKET_KEY = "SUPABASE_STORAGE_BUCKET"
# OneDrive
ONEDRIVE_REFRESH_TOKEN_KEY = "ONEDRIVE_REFRESH_TOKEN"
ONEDRIVE_CLIENT_ID_KEY = "ONEDRIVE_CLIENT_ID"
ONEDRIVE_TOKEN_URL = "https://login.microsoftonline.com/common/oauth2/v2.0/token"
ONEDRIVE_APP_FOLDER_SCOPE = "offline_access Files.ReadWrite.AppFolder"
# Dropbox
DROPBOX_ACCESS_TOKEN_KEY = "DROPBOX_ACCESS_TOKEN"

# Every credential name a provider can be connected by (for test hygiene and the plan).
PROVIDER_TOKEN_KEYS = (REFRESH_TOKEN_KEY, FIREBASE_REFRESH_TOKEN_KEY, SUPABASE_ACCESS_TOKEN_KEY,
                       ONEDRIVE_REFRESH_TOKEN_KEY, DROPBOX_ACCESS_TOKEN_KEY)


def form_encode(value: str) -> str:
    """``application/x-www-form-urlencoded`` byte by byte, as the Rust helpers do."""
    out = []
    for byte in value.encode("utf-8"):
        char = chr(byte)
        if char.isascii() and (char.isalnum() or char in "-_.~"):
            out.append(char)
        elif char == " ":
            out.append("+")
        else:
            out.append(f"%{byte:02X}")
    return "".join(out)


def _token_from(body: str, keys: tuple[str, ...], not_json: str, missing: str) -> Secret:
    """The first of ``keys`` that holds a string, trimmed; empty counts as missing."""
    try:
        value = json.loads(body)
    except (ValueError, RecursionError) as error:
        raise invalid(not_json) from error
    token = None
    if isinstance(value, dict):
        for key in keys:
            item = value.get(key)
            if isinstance(item, str):
                token = item
                break
    token = trim(token) if token is not None else ""
    if not token:
        raise invalid(missing)
    return Secret(token)


def account(provider: str, token_key: str) -> dict | None:
    """``TrustedAccount`` when the provider's credential is present."""
    if credentials.resolve(token_key) is None:
        return None
    return {"provider": provider, "label": "owner", "source": "auth"}


# ---------------------------------------------------------------------------- Google Drive


def google_resolve_refresh_token() -> Secret | None:
    return credentials.resolve(REFRESH_TOKEN_KEY)


def google_parse_access_token(body: str) -> Secret:
    return _token_from(body, ("access_token",), "google token response is not json",
                       "google token response missing access_token")


def google_token_request_form(refresh: str, client_id: str, client_secret: str) -> str:
    return (f"grant_type=refresh_token&refresh_token={form_encode(refresh)}"
            f"&client_id={form_encode(client_id)}&client_secret={form_encode(client_secret)}")


# ---------------------------------------------------------------------------- Firebase


def firebase_resolve_refresh_token() -> Secret | None:
    return credentials.resolve(FIREBASE_REFRESH_TOKEN_KEY)


def firebase_resolve_api_key() -> Secret | None:
    return credentials.resolve(FIREBASE_API_KEY)


def firebase_resolve_bucket() -> str | None:
    value = credentials.resolve(FIREBASE_STORAGE_BUCKET_KEY)
    return value.expose() if value is not None else None


def firebase_parse_id_token(body: str) -> Secret:
    """``idToken``, else ``id_token`` (each only when it is a string)."""
    return _token_from(body, ("idToken", "id_token"), "firebase token response is not json",
                       "firebase token response missing id token")


def firebase_token_request_form(refresh: str) -> str:
    return f"grant_type=refresh_token&refresh_token={form_encode(refresh)}"


def firebase_account() -> dict | None:
    return account("firebase", FIREBASE_REFRESH_TOKEN_KEY)


# ---------------------------------------------------------------------------- Supabase


def supabase_resolve_access_token() -> Secret | None:
    return credentials.resolve(SUPABASE_ACCESS_TOKEN_KEY)


def supabase_resolve_url() -> str | None:
    value = credentials.resolve(SUPABASE_URL_KEY)
    if value is None:
        return None
    try:
        return parse_project_url(value.expose())
    except Exception:  # noqa: BLE001 — Rust's .ok()
        return None


def supabase_resolve_bucket() -> str | None:
    value = credentials.resolve(SUPABASE_STORAGE_BUCKET_KEY)
    return value.expose() if value is not None else None


def parse_project_url(value: str) -> str:
    """An ``https://<host>`` origin: no path, query, fragment, user info or whitespace."""
    value = trim(value)
    host = value[len("https://"):] if value.startswith("https://") else ""
    if not host:
        raise invalid("supabase project url must use https")
    if any(char in host for char in "/?#@\\") or any(char.isspace() for char in host):
        raise invalid("supabase project url is invalid")
    return f"https://{host}"


def supabase_parse_access_token(body: str) -> Secret:
    return _token_from(body, ("access_token", "accessToken"), "supabase auth response is not json",
                       "supabase auth response missing access token")


def supabase_account() -> dict | None:
    return account("supabase", SUPABASE_ACCESS_TOKEN_KEY)


# ---------------------------------------------------------------------------- OneDrive


def onedrive_resolve_refresh_token() -> Secret | None:
    return credentials.resolve(ONEDRIVE_REFRESH_TOKEN_KEY)


def onedrive_resolve_client_id() -> str | None:
    value = credentials.resolve(ONEDRIVE_CLIENT_ID_KEY)
    return trim(value.expose()) if value is not None else None


def onedrive_parse_access_token(body: str) -> Secret:
    return _token_from(body, ("access_token", "accessToken"), "onedrive token response is not json",
                       "onedrive token response missing access token")


def onedrive_token_request_form(refresh: str, client_id: str) -> str:
    return (f"grant_type=refresh_token&refresh_token={form_encode(refresh)}"
            f"&client_id={form_encode(client_id)}&scope={form_encode(ONEDRIVE_APP_FOLDER_SCOPE)}")


def onedrive_account() -> dict | None:
    return account("onedrive", ONEDRIVE_REFRESH_TOKEN_KEY)


# ---------------------------------------------------------------------------- Dropbox


def dropbox_resolve_access_token() -> Secret | None:
    return credentials.resolve(DROPBOX_ACCESS_TOKEN_KEY)


def dropbox_parse_access_token(body: str) -> Secret:
    return _token_from(body, ("access_token", "accessToken"), "dropbox token response is not json",
                       "dropbox token response missing access token")


def dropbox_account() -> dict | None:
    return account("dropbox", DROPBOX_ACCESS_TOKEN_KEY)
