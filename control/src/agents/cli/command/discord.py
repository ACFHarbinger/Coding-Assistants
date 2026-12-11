"""``ca discord`` (``command/discord.rs``) over ``src.agents.remote.discord`` (lane P15)."""

from __future__ import annotations

import time

from src.agents.cli.command._remote import bound_users, expose, field, load
from src.agents.cli.errors import CliError
from src.agents.cli.output import println

MIN_POLL_SECS = 5  # Discord rate-limits channel-history polls


def run(hub, _home, action, io) -> None:
    discord = load("src.agents.remote.discord")
    bindings = discord.BindingStore.open(hub.data_dir)
    name, m = action
    if name == "pair":
        channel = m.get("channel")
        code = bindings.issue_pairing(channel)
        println(io.stdout, f"pairing code {code} (10 minutes). In channel {channel}, post: /start {code}")
    elif name == "status":
        println(io.stdout, f"token: {'set' if discord.resolve_bot_token() is not None else 'missing'}")
        users = bound_users(bindings)
        if not users:
            println(io.stdout, "bound: none")
        for user in users:
            username = field(user, "username")
            println(io.stdout, f"bound: {field(user, 'user_id')} channel {field(user, 'channel_id')} "
                               f"{username if username is not None else '-'}")
    elif name == "unbind":
        println(io.stdout, f"unbound {bindings.unbind(m.get('user_id'))}")
    elif name == "run":
        run_loop(discord, hub, bindings, max(m.get("interval_secs"), MIN_POLL_SECS), io)


def _rate_limit_wait(err: BaseException) -> float | None:
    """Seconds to wait for ``ApiError::RateLimited(wait)``; ``None`` for any other failure."""
    if type(err).__name__ != "RateLimited" and getattr(err, "kind", None) != "rate_limited":
        return None
    wait = getattr(err, "wait", None)
    if wait is None and err.args:
        wait = err.args[0]
    return float(getattr(wait, "total_seconds", lambda: wait)())


def run_loop(discord, hub, bindings, interval_secs: int, io, rounds: int | None = None, sleep=None) -> None:
    """Poll every bound channel until interrupted (``rounds`` bounds it for tests)."""
    sleep = sleep or time.sleep
    token = discord.resolve_bot_token()
    if token is None:
        raise CliError("DISCORD_BOT_TOKEN is not set")
    token = expose(token)
    if not bound_users(bindings):
        println(io.stderr, "no bound users yet; run `ca discord pair --channel <id>` and post /start <code> there")
    done = 0
    while rounds is None or done < rounds:
        done += 1
        try:
            bindings.reload()
            for channel in bindings.poll_channels():
                try:
                    inbound, max_seen = discord.fetch_messages(token, channel, bindings.cursor(channel))
                except Exception as err:  # noqa: BLE001 - RateLimited waits, Failed stops
                    wait = _rate_limit_wait(err)
                    if wait is None:
                        raise
                    sleep(wait)
                    continue
                discord.process_channel_messages(hub, bindings, token, inbound)
                if max_seen is not None:
                    bindings.advance_cursor(channel, max_seen)
            discord.push_new_wakes(hub, bindings, token)
        except CliError:
            raise
        except Exception as err:  # noqa: BLE001 - Rust maps every bot error to anyhow and stops
            raise CliError(str(err)) from None
        sleep(interval_secs)
