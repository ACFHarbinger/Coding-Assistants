"""The remote clients as control-owned background threads (the run loops of
``crates/cli/src/command/{telegram,discord}.rs``).

One runner per platform per process. ``start_telegram`` / ``start_discord`` start it once;
``stop`` and ``stop_all`` (also run at exit) stop it. As in Rust, the first error ends the
loop; the runner then reports ``running: false`` and the error text, which never holds the
token. A Telegram long poll in flight (up to 40 s) finishes before its thread sees the stop;
the thread is a daemon, so it never holds the process open.

The Telegram store has no file lock (as in Rust), so while a Telegram runner is up, the routes
change its bindings through ``telegram_bindings``, under the runner's lock, never through a
second copy that the runner's next save would overwrite. The Discord store locks and reloads
on every change, so any copy is safe.
"""

from __future__ import annotations

import atexit
import threading
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

from src.agents import paths
from src.agents.remote import binding, discord, discord_binding, process_updates, telegram
from src.agents.secret import SecretString
from src.agents.store import open_hub
from src.agents.store.clock import now_rfc3339

T = TypeVar("T")

TELEGRAM = "telegram"
DISCORD = "discord"
PLATFORMS = (TELEGRAM, DISCORD)
MIN_POLL_SECS = 5  # Discord rate limits channel-history polls
STOP_JOIN_SECS = 2.0


class Runner:
    """One platform's poll loop on a daemon thread."""

    def __init__(self, platform: str, root: Path, token: SecretString) -> None:
        self.platform = platform
        self.root = root
        self._token = token
        self.stop_event = threading.Event()
        self.bindings_lock = threading.Lock()
        self.started_at = now_rfc3339()
        self.stopped_at: str | None = None
        self.error: str | None = None
        self._thread: threading.Thread | None = None

    def token(self) -> str:
        return self._token.expose()

    def cycle_loop(self) -> None:  # pragma: no cover - each platform overrides it
        raise NotImplementedError

    def _run(self) -> None:
        try:
            self.cycle_loop()
        except Exception as err:  # noqa: BLE001 — Rust's `?` ends the run loop with the error
            self.error = str(err) or type(err).__name__
        finally:
            self.stopped_at = now_rfc3339()

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name=f"ca-remote-{self.platform}", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = STOP_JOIN_SECS) -> None:
        self.stop_event.set()
        if self._thread is not None and self._thread is not threading.current_thread():
            self._thread.join(timeout)

    def join(self, timeout: float | None = None) -> None:
        if self._thread is not None:
            self._thread.join(timeout)

    @property
    def running(self) -> bool:
        return self._thread is not None and self._thread.is_alive() and not self.stop_event.is_set()

    @property
    def alive(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def status(self) -> dict:
        return {"running": self.running, "started_at": self.started_at, "stopped_at": self.stopped_at,
                "error": self.error}


class TelegramRunner(Runner):
    """``ca telegram run``: long-poll, apply the batch, advance the durable offset."""

    def __init__(self, root: Path, token: SecretString, transport: object | None = None) -> None:
        super().__init__(TELEGRAM, root, token)
        self.transport = transport or telegram.TelegramTransport()
        self.bindings = binding.BindingStore.open(root)

    def cycle_loop(self) -> None:
        with self.bindings_lock:
            offset = self.bindings.update_offset()
        while not self.stop_event.is_set():
            next_offset, inbound = self.transport.get_updates(self.token(), offset)
            if self.stop_event.is_set():
                break  # the offset is not advanced, so the batch is fetched again next start
            with self.bindings_lock, open_hub(self.root) as hub:
                process_updates(hub, self.bindings, self.token(), inbound, self.transport.send_message)
                if next_offset > 0:
                    self.bindings.advance_update_offset(next_offset)
                    offset = next_offset


class DiscordRunner(Runner):
    """``ca discord run``: poll every bound channel, apply, push wakes, sleep."""

    def __init__(self, root: Path, token: SecretString, interval_secs: int = MIN_POLL_SECS,
                 transport: object | None = None) -> None:
        super().__init__(DISCORD, root, token)
        # Rust's u64 seconds; Event.wait overflows long before, so a huge value waits a year.
        self.interval = min(max(interval_secs, MIN_POLL_SECS), discord.MAX_RETRY)
        self.transport = transport or discord.DiscordTransport(sleep=self.stop_event.wait)
        self.bindings = discord_binding.BindingStore.open(root)

    def cycle_loop(self) -> None:
        bindings = self.bindings
        while not self.stop_event.is_set():
            bindings.reload()
            for channel in bindings.poll_channels():
                if self.stop_event.is_set():
                    return
                try:
                    inbound, max_seen = self.transport.fetch_messages(self.token(), channel, bindings.cursor(channel))
                except discord.RateLimited as limited:
                    self.stop_event.wait(limited.wait)
                    continue
                with open_hub(self.root) as hub:
                    discord.process_channel_messages(hub, bindings, self.token(), inbound,
                                                     self.transport.send_message)
                if max_seen is not None:
                    bindings.advance_cursor(channel, max_seen)
            with open_hub(self.root) as hub:
                discord.push_new_wakes(hub, bindings, self.token(), self.transport.send_message)
            self.stop_event.wait(self.interval)


_LOCK = threading.Lock()
_RUNNERS: dict[str, Runner] = {}


class StillStopping(Exception):
    """The last runner was told to stop but its thread is still in a call."""


def _start(platform: str, make: Callable[[], Runner]) -> tuple[Runner, bool]:
    """The platform's live runner, or a new one started; True when this call started it.
    Raises ``StillStopping`` while the last one's thread has not ended, so two loops never
    share one binding file."""
    with _LOCK:
        current = _RUNNERS.get(platform)
        if current is not None and current.running:
            return current, False
        if current is not None and current.alive:
            raise StillStopping(f"the {platform} runner is still stopping; try again shortly")
        runner = make()
        _RUNNERS[platform] = runner
        runner.start()
        return runner, True


def start_telegram(token: SecretString, transport: object | None = None,
                   root: Path | None = None) -> tuple[Runner, bool]:
    root = root or paths.data_root()
    return _start(TELEGRAM, lambda: TelegramRunner(root, token, transport))


def start_discord(token: SecretString, interval_secs: int = MIN_POLL_SECS, transport: object | None = None,
                  root: Path | None = None) -> tuple[Runner, bool]:
    root = root or paths.data_root()
    return _start(DISCORD, lambda: DiscordRunner(root, token, interval_secs, transport))


def runner(platform: str) -> Runner | None:
    """The platform's last runner (running or not)."""
    with _LOCK:
        return _RUNNERS.get(platform)


def stop(platform: str, timeout: float = STOP_JOIN_SECS) -> Runner | None:
    """Stop the platform's runner; it stays listed with ``running: false``."""
    with _LOCK:
        current = _RUNNERS.get(platform)
    if current is not None:
        current.stop(timeout)
    return current


def stop_all(timeout: float = STOP_JOIN_SECS) -> None:
    """Stop every runner and forget them (at exit, and between tests)."""
    with _LOCK:
        runners = list(_RUNNERS.values())
        _RUNNERS.clear()
    for current in runners:
        current.stop(timeout)


def telegram_bindings(work: Callable[[binding.BindingStore], T], root: Path | None = None) -> T:
    """Run ``work`` on the Telegram bindings: the live runner's, under its lock, else a fresh copy."""
    root = root or paths.data_root()
    current = runner(TELEGRAM)
    if isinstance(current, TelegramRunner) and current.alive and current.root == root:
        with current.bindings_lock:
            return work(current.bindings)
    return work(binding.BindingStore.open(root))


atexit.register(stop_all)
