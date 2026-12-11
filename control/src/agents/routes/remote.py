"""Remote chat clients, ``/ca/remote/<platform>`` (plan Q2; ``ca telegram`` / ``ca discord`` in Rust).

| Rust | Route | Role |
| --- | --- | --- |
| ``ca telegram status`` | ``GET /ca/remote/telegram/status`` | OVERSEER |
| ``ca telegram run`` | ``POST /ca/remote/telegram/start`` (a control thread) | OVERSEER |
| (Ctrl-C) | ``POST /ca/remote/telegram/stop`` | OVERSEER |
| ``ca telegram pair`` | ``POST /ca/remote/telegram/pair`` | OVERSEER |
| ``ca telegram unbind [--user-id]`` | ``POST /ca/remote/telegram/unbind`` ``{user_id}`` | OVERSEER |
| ``ca discord status`` | ``GET /ca/remote/discord/status`` | OVERSEER |
| ``ca discord run [--interval-secs]`` | ``POST /ca/remote/discord/start`` ``{interval_secs}`` | OVERSEER |
| (Ctrl-C) | ``POST /ca/remote/discord/stop`` | OVERSEER |
| ``ca discord pair --channel`` | ``POST /ca/remote/discord/pair`` ``{channel}`` | OVERSEER |
| ``ca discord unbind [--user-id]`` | ``POST /ca/remote/discord/unbind`` ``{user_id}`` | OVERSEER |

All are OVERSEER: they start network clients and change who may approve wakes. Status
answers ``{token: "set"|"missing", bound: [...], running, started_at, stopped_at, error}``;
the token itself never leaves the secret store. Start answers the status, and does not start a
second loop when one runs. A missing token is a 400 with Rust's text
(``TELEGRAM_BOT_TOKEN is not set``); a runner still stopping is a 409.

Discord snowflakes go past 2^53, which a JSON double cannot hold, so Discord ids are strings in
answers and may be a string or a number in bodies. Telegram ids are numbers. Nothing here
publishes an event: the Rust runners did not either.

``TRANSPORTS`` is the seam tests use for scripted transports; ``None`` means the live one.
"""

from __future__ import annotations

from src.agents import paths
from src.agents.remote import discord, discord_binding, resolve_bot_token, runner
from src.agents.remote._typed import U64
from src.agents.routes import OVERSEER, Route
from src.agents.routes import _body as b
from src.agents.store import StoreError
from src.shared.errors import JobError
from src.shared.request import Request

TRANSPORTS: dict[str, object | None] = {runner.TELEGRAM: None, runner.DISCORD: None}


def _store(work):  # noqa: ANN001, ANN202
    try:
        return work()
    except StoreError as err:
        raise err.job_error() from err


def _u64(body: dict, key: str, optional: bool) -> int | None:
    """A snowflake from a number or a decimal string."""
    value = body.get(key)
    if value is None and optional:
        return None
    if isinstance(value, str) and value.isascii() and value.isdigit():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int) or not U64[0] <= value <= U64[1]:
        raise JobError(f"{key} must be an unsigned 64-bit integer or a decimal string"
                       + (" or null" if optional else ""))
    return value


def _runner_status(platform: str) -> dict:
    current = runner.runner(platform)
    if current is None:
        return {"running": False, "started_at": None, "stopped_at": None, "error": None}
    return current.status()


def _token_state(token: object) -> str:
    return "set" if token is not None else "missing"


# ---------------------------------------------------------------------------- telegram


def _telegram_status() -> dict:
    bound = _store(lambda: runner.telegram_bindings(lambda store: [u.to_json() for u in store.bound_users()]))
    return {"token": _token_state(resolve_bot_token()), "bound": bound, **_runner_status(runner.TELEGRAM)}


def telegram_status(_request: Request) -> dict:
    return _telegram_status()


def telegram_start(_request: Request) -> dict:
    token = resolve_bot_token()
    if token is None:
        raise JobError("TELEGRAM_BOT_TOKEN is not set")
    try:
        _store(lambda: runner.start_telegram(token, TRANSPORTS[runner.TELEGRAM]))
    except runner.StillStopping as err:
        raise JobError(str(err), 409) from err
    return _telegram_status()


def telegram_stop(_request: Request) -> dict:
    runner.stop(runner.TELEGRAM)
    return _telegram_status()


def telegram_pair(_request: Request) -> dict:
    code = _store(lambda: runner.telegram_bindings(lambda store: store.issue_pairing()))
    return {"code": code}


def telegram_unbind(request: Request) -> dict:
    user_id = b.opt_int(b.body(request), "user_id")
    removed = _store(lambda: runner.telegram_bindings(lambda store: store.unbind(user_id)))
    return {"removed": removed}


# ---------------------------------------------------------------------------- discord


def _discord_user(user: discord_binding.BoundUser) -> dict:
    return {"user_id": str(user.user_id), "channel_id": str(user.channel_id), "username": user.username,
            "bound_at": user.bound_at}


def _discord_bindings() -> discord.BindingStore:
    return _store(lambda: discord.BindingStore.open(paths.data_root()))


def _discord_status() -> dict:
    bound = [_discord_user(u) for u in _discord_bindings().bound_users()]
    return {"token": _token_state(discord.resolve_bot_token()), "bound": bound, **_runner_status(runner.DISCORD)}


def discord_status(_request: Request) -> dict:
    return _discord_status()


def discord_start(request: Request) -> dict:
    body = b.body(request)
    interval = body.get("interval_secs", runner.MIN_POLL_SECS)
    if interval is None:
        interval = runner.MIN_POLL_SECS
    if isinstance(interval, bool) or not isinstance(interval, int) or not U64[0] <= interval <= U64[1]:
        raise JobError("interval_secs must be an unsigned 64-bit integer or null")
    token = discord.resolve_bot_token()
    if token is None:
        raise JobError("DISCORD_BOT_TOKEN is not set")
    try:
        _store(lambda: runner.start_discord(token, interval, TRANSPORTS[runner.DISCORD]))
    except runner.StillStopping as err:
        raise JobError(str(err), 409) from err
    return _discord_status()


def discord_stop(_request: Request) -> dict:
    runner.stop(runner.DISCORD)
    return _discord_status()


def discord_pair(request: Request) -> dict:
    channel = _u64(b.body(request), "channel", optional=False)
    code = _store(lambda: _discord_bindings().issue_pairing(channel))
    return {"code": code, "channel": str(channel)}


def discord_unbind(request: Request) -> dict:
    user_id = _u64(b.body(request), "user_id", optional=True)
    return {"removed": _store(lambda: _discord_bindings().unbind(user_id))}


ROUTES = (
    Route("GET", "/ca/remote/telegram/status", OVERSEER, telegram_status),
    Route("POST", "/ca/remote/telegram/start", OVERSEER, telegram_start),
    Route("POST", "/ca/remote/telegram/stop", OVERSEER, telegram_stop),
    Route("POST", "/ca/remote/telegram/pair", OVERSEER, telegram_pair),
    Route("POST", "/ca/remote/telegram/unbind", OVERSEER, telegram_unbind),
    Route("GET", "/ca/remote/discord/status", OVERSEER, discord_status),
    Route("POST", "/ca/remote/discord/start", OVERSEER, discord_start),
    Route("POST", "/ca/remote/discord/stop", OVERSEER, discord_stop),
    Route("POST", "/ca/remote/discord/pair", OVERSEER, discord_pair),
    Route("POST", "/ca/remote/discord/unbind", OVERSEER, discord_unbind),
)
