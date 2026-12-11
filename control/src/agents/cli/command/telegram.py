"""``ca telegram`` (``command/telegram.rs``) over ``src.agents.remote`` (lane P15)."""

from __future__ import annotations

from src.agents.cli.command._remote import bound_users, expose, field, load
from src.agents.cli.errors import CliError
from src.agents.cli.output import println


def run(hub, _home, action, io) -> None:
    remote = load("src.agents.remote")
    bindings = remote.BindingStore.open(hub.data_dir)
    name, m = action
    if name == "pair":
        code = bindings.issue_pairing()
        println(io.stdout, f"pairing code {code} (10 minutes). DM the bot: /start {code}")
    elif name == "status":
        println(io.stdout, f"token: {'set' if remote.resolve_bot_token() is not None else 'missing'}")
        users = bound_users(bindings)
        if not users:
            println(io.stdout, "bound: none")
        for user in users:
            username = field(user, "username")
            println(io.stdout, f"bound: {field(user, 'user_id')} chat {field(user, 'chat_id')} "
                               f"{username if username is not None else '-'}")
    elif name == "unbind":
        println(io.stdout, f"unbound {bindings.unbind(m.get('user_id'))}")
    elif name == "run":
        run_loop(remote, hub, bindings, io)


def run_loop(remote, hub, bindings, io, rounds: int | None = None) -> None:
    """Long-poll Telegram until interrupted (``rounds`` bounds it for tests)."""
    token = remote.resolve_bot_token()
    if token is None:
        raise CliError("TELEGRAM_BOT_TOKEN is not set")
    token = expose(token)
    if not bound_users(bindings):
        println(io.stderr, "no bound users yet; run `ca telegram pair` and /start the code")
    offset = bindings.update_offset()
    done = 0
    while rounds is None or done < rounds:
        done += 1
        try:
            next_offset, inbound = remote.get_updates(token, offset)
            remote.process_updates(hub, bindings, token, inbound)
        except Exception as err:  # noqa: BLE001 - Rust maps the bot error to anyhow and stops
            if isinstance(err, CliError):
                raise
            raise CliError(str(err)) from None
        if next_offset > 0:
            bindings.advance_update_offset(next_offset)
            offset = next_offset
