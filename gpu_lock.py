"""One ``flock`` protocol for the GPUs of this machine.

A lock file stands for one CUDA device, numbered as in ``CUDA_VISIBLE_DEVICES``, never for a
position in a list of render slots: ``<hot folder>/gpu/gpu-<device>.lock``. A render host
elsewhere locks under the name ``remote-<name>``. The lock is the ``flock``; the lock file is
never removed. While it is held, ``<lock file>.holder.json`` beside it says who holds it.

Usage::

    from common import gpu_lock

    with gpu_lock.acquire(0, purpose="render"):          # waits for device 0
        ...
    with gpu_lock.acquire([1, 0], purpose="serve"):      # both, taken in device order
        ...
    with gpu_lock.acquire_first([0, 1]) as held:         # whichever is free first
        use(held.devices[0])

- A thread that asks again for a device it holds gets it at once; the lock is released when
  the outermost hold ends. Another thread or process waits. A lent lock (below) is the
  exception.
- Several devices are always taken in the same order. Waiting for a device below one that is
  already held raises :class:`LockOrderError`, because two holders could wait on each other.
- ``wait=False`` raises :class:`LockHeld` instead of waiting; ``cancelled`` (a callable
  polled while waiting) raises :class:`LockCancelled` once it returns true.
- A child process works under its parent's hold when it is started with
  :meth:`Hold.child_env`, which sets ``ROGUE_PLAY_GPU_LOCK_HELD=1``, names the held devices
  in ``ROGUE_PLAY_GPU_LOCK_DEVICES`` and sets ``CUDA_VISIBLE_DEVICES``. The child skips the
  lock for those devices only and takes any other one itself.
- :func:`release_inherited` refuses while any hold in the child, in any thread, still uses the
  parent's lock.
- ``child_env(child_may_release=True)`` lends the lock: the child can give it back at any
  moment (:func:`release_inherited`), so the parent counts nothing on it from then on, whether
  or not that has happened yet. Asking for the device again in the same thread raises
  :class:`LockHeld` and the hold gives no further ``child_env``. :meth:`Hold.release` and
  :meth:`Hold.filenos` work as before; after the release, :func:`acquire` locks afresh. Only a
  lock with one hold and no earlier ``child_env`` can be lent.
- A ``flock <lock file> <command>`` wrapper around a command that takes the same lock here
  waits for ever: the wrapper holds the lock the command is waiting for. For a command that
  does not lock for itself (a server, say) use ``common/gpu_exec.py``.
- :func:`torch_card` and :func:`visible_devices` turn ``CUDA_VISIBLE_DEVICES`` (numbers or
  GPU UUIDs) into the numbers to lock; :func:`torch_device` goes the other way.
"""

from __future__ import annotations

import collections
import contextlib
import fcntl
import json
import os
import re
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import IO, Any

from . import fsio, paths

HELD_ENV = "ROGUE_PLAY_GPU_LOCK_HELD"
DEVICES_ENV = "ROGUE_PLAY_GPU_LOCK_DEVICES"
FD_ENV = "ROGUE_PLAY_GPU_LOCK_FD"
BUS_LOG_ENV = "ROGUE_PLAY_BUS_LOG"
BUS_CLAIMS_ENV = "ROGUE_PLAY_BUS_GPU_CLAIMS"
_CUDA_ENV = "CUDA_VISIBLE_DEVICES"
_REMOTE = re.compile(r"remote-[A-Za-z0-9_-]+")

Device = int | str
Info = Mapping[str, Any] | Callable[[str], Mapping[str, Any]] | None


class LockHeld(RuntimeError):
    """The lock is taken and the caller asked not to wait, or this thread has lent it to a
    child (waiting would not help)."""


class LockCancelled(RuntimeError):
    """The ``cancelled`` callable returned true before the lock was taken."""


class LockOrderError(RuntimeError):
    """Waiting here would take devices out of order."""


class RemoteBudgetError(ValueError):
    """A remote (paid) card may not be used: no positive budget is set. It lives here, not in
    ``gpu_slot.py``, because that file is loaded under several module names and a caller must
    be able to catch this one type. It is a setup error: a retry fails the same way."""


@dataclass
class _Entry:
    device: str
    handle: IO[str]
    record: dict[str, Any]
    count: int = 0
    vouched: bool = False  # a child_env has named it
    lent: bool = False  # a child may unlock it at any moment: nothing new rests on it
    bus_claim_id: str | None = None  # event id emitted to .agent/bus/events.jsonl


# Re-entrancy: lock file path -> entry, per thread.
_local = threading.local()

# Open holds that rest on a parent's lock: device key -> how many. Process-wide, because
# release_inherited ends the lock for every thread.
_borrowed: collections.Counter[str] = collections.Counter()
_borrow_guard = threading.RLock()


def _stop_borrowing(keys: Iterable[str]) -> None:
    with _borrow_guard:
        _borrowed.subtract(keys)


def _mine() -> dict[str, _Entry]:
    if not hasattr(_local, "held"):
        _local.held = {}
    return _local.held


def _announce(message: str) -> None:
    print(message, flush=True)


# --- names and state ---------------------------------------------------------------------

def device_key(device: Device) -> str:
    """``device`` as it appears in the lock file name: a CUDA number or ``remote-<name>``."""
    if isinstance(device, bool) or not isinstance(device, (int, str)):
        raise TypeError(f"a GPU device is a CUDA number or 'remote-<name>', got {device!r}")
    text = str(device).strip()
    if text.isascii() and text.isdigit():
        return str(int(text))
    if _REMOTE.fullmatch(text):
        return text
    raise ValueError(f"a GPU device is a CUDA number or 'remote-<name>', got {device!r}")


def _order(key: str) -> tuple[int, int, str]:
    return (0, int(key), "") if key.isdigit() else (1, 0, key)


def _keys(devices: Device | Iterable[Device]) -> list[str]:
    if isinstance(devices, (int, str)):
        devices = [devices]
    keys = list(dict.fromkeys(device_key(d) for d in devices))
    if not keys:
        raise ValueError("no GPU device given")
    return keys


def lock_dir() -> Path:
    return paths.hot_root() / "gpu"


def lock_path(device: Device) -> Path:
    return lock_dir() / f"gpu-{device_key(device)}.lock"


def holder_path(device: Device) -> Path:
    return Path(f"{lock_path(device)}.holder.json")


def _alive(pid: Any) -> bool:
    try:
        number = int(pid)
        if number <= 0:
            return False
        os.kill(number, 0)
    except (ProcessLookupError, ValueError, TypeError, OverflowError):
        return False
    except OSError:  # it exists but belongs to someone else
        return True
    return True


def _read_record(path: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def read_holder(device: Device) -> dict[str, Any] | None:
    """The holder record of a device, or ``None``. A record whose process is gone (killed
    before it could remove the file) is ignored."""
    data = _read_record(holder_path(device))
    return data if data is not None and _alive(data.get("pid")) else None


def is_held(device: Device) -> bool:
    """Whether anyone holds the device's lock now. Creates nothing."""
    try:
        fd = os.open(lock_path(device), os.O_RDONLY)
    except FileNotFoundError:
        return False
    try:
        # Shared, so that two readers do not take each other for a holder.
        fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)  # closing releases the probe
    return False


def inherited_devices(env: Mapping[str, str] | None = None) -> frozenset[str]:
    """The devices a parent holds for this process; empty without ``ROGUE_PLAY_GPU_LOCK_HELD=1``.

    They are those in ``ROGUE_PLAY_GPU_LOCK_DEVICES``, else those in
    ``CUDA_VISIBLE_DEVICES``, else device 0."""
    env = os.environ if env is None else env
    if env.get(HELD_ENV) != "1":
        return frozenset()
    raw = env.get(DEVICES_ENV, "").strip() or env.get(_CUDA_ENV, "0")
    keys = set()
    for item in raw.split(","):
        with contextlib.suppress(ValueError):  # empty, -1 or a UUID: covers nothing
            keys.add(device_key(item))
    return frozenset(keys)


def held_devices() -> frozenset[str]:
    """The devices this thread can use without waiting: those it holds (not one it has lent
    to a child) and those a parent holds for this process."""
    mine = {entry.device for entry in _mine().values() if not entry.lent}
    return frozenset(mine) | inherited_devices()


# --- which cards -------------------------------------------------------------------------

def _cards() -> dict[str, str]:
    """``{number: UUID}`` of the cards ``nvidia-smi`` lists; empty when it cannot say."""
    try:
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=index,uuid", "--format=csv,noheader"],
            capture_output=True, text=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return {}
    rows = (line.split(",", 1) for line in out.splitlines() if "," in line)
    return {number.strip(): uuid.strip() for number, uuid in rows}


def device_numbers(names: Iterable[str]) -> list[str]:
    """CUDA numbers for cards named as ``CUDA_VISIBLE_DEVICES`` names them: a number, or a
    GPU UUID (a unique start of one is enough).

    Raises :class:`ValueError` for a name that is neither, so that nobody runs unlocked."""
    numbers: list[str] = []
    cards: dict[str, str] | None = None
    for name in (str(item).strip() for item in names):
        if name.isascii() and name.isdigit():
            numbers.append(str(int(name)))
            continue
        cards = _cards() if cards is None else cards
        found = [n for n, uuid in cards.items() if name.startswith("GPU-") and uuid.startswith(name)]
        if len(found) != 1:
            raise ValueError(f"cannot tell which GPU {name!r} is, so cannot lock it")
        numbers.append(found[0])
    return numbers


def visible_devices(env: Mapping[str, str] | None = None) -> tuple[str, ...]:
    """The numbers of the cards a process with ``env`` can compute on, in CUDA's order.

    Without ``CUDA_VISIBLE_DEVICES`` that is every card (card 0 when ``nvidia-smi`` cannot
    say). As in CUDA, an empty or negative entry hides itself and everything after it."""
    env = os.environ if env is None else env
    raw = env.get(_CUDA_ENV)
    if raw is None:
        return tuple(sorted(_cards(), key=_order)) or ("0",)
    names: list[str] = []
    for item in (part.strip() for part in raw.split(",")):
        if not item or item.startswith("-"):
            break
        names.append(item)
    return tuple(device_numbers(names))


def torch_card(device: str = "cuda", env: Mapping[str, str] | None = None) -> str | None:
    """The card number behind a torch device (``cuda`` or ``cuda:N``), to lock it.

    ``None`` for any other device, and when ``CUDA_VISIBLE_DEVICES`` leaves no such card."""
    env = os.environ if env is None else env
    kind, _, ordinal = str(device).partition(":")
    if kind != "cuda" or (ordinal and not ordinal.isdigit()):
        return None
    index = int(ordinal or 0)
    if env.get(_CUDA_ENV) is None:
        return str(index)
    seen = visible_devices(env)
    return seen[index] if index < len(seen) else None


def torch_device(card: Device, env: Mapping[str, str] | None = None) -> str | None:
    """The torch device that is card ``card`` in a process with ``env``, to compute on a card
    already locked. ``None`` when ``CUDA_VISIBLE_DEVICES`` leaves that card out."""
    env = os.environ if env is None else env
    key = device_key(card)
    if env.get(_CUDA_ENV) is None:
        return f"cuda:{key}"
    seen = visible_devices(env)
    return f"cuda:{seen.index(key)}" if key in seen else None


# --- holding -----------------------------------------------------------------------------

class Hold:
    """Devices held until :meth:`release`, or the end of the ``with`` block.

    ``devices`` are their keys in lock order."""

    def __init__(self, devices: Sequence[str], held: dict[str, _Entry], counted: list[str],
                 borrowed: Sequence[str] = ()):
        self.devices = tuple(devices)
        self._borrowed = tuple(borrowed)  # devices this hold uses under a parent's lock
        self._held = held  # the acquiring thread's, even if another thread releases
        self._counted = counted  # lock files this hold counts on (none for a parent's)
        self._released = False

    def filenos(self) -> tuple[int, ...]:
        """Descriptors of the locks this process took, for ``subprocess``'s ``pass_fds``.

        A child that inherits them keeps the lock held if this process dies first."""
        if self._released:
            return ()
        return tuple(self._held[p].handle.fileno() for p in self._counted)

    def child_env(self, base: Mapping[str, str] | None = None, *,
                  child_may_release: bool = False) -> dict[str, str]:
        """Environment for a child that runs under this hold.

        With ``child_may_release`` the lock is lent: the child can give it back early
        (:func:`release_inherited`); start it with ``pass_fds=hold.filenos()``.

        Raises :class:`RuntimeError` when the lock is no longer this process's to vouch for:
        the hold is released or the lock is lent."""
        if self._released:
            raise RuntimeError("this hold has been released")
        entries = [self._held[path] for path in self._counted]
        if any(entry.lent for entry in entries):
            raise RuntimeError("this lock has been lent to a child that may release it")
        env = dict(os.environ if base is None else base)
        env[HELD_ENV] = "1"
        env[DEVICES_ENV] = ",".join(self.devices)
        cuda = [key for key in self.devices if key.isdigit()]
        if cuda:
            env[_CUDA_ENV] = ",".join(cuda)
        else:
            env.pop(_CUDA_ENV, None)
        env.pop(FD_ENV, None)
        if child_may_release:
            if len(self.devices) != 1 or len(entries) != 1:
                raise ValueError("only one lock taken by this process can be handed to a child")
            if entries[0].count != 1 or entries[0].vouched:
                raise ValueError("another hold or an earlier child_env rests on this lock")
            env[FD_ENV] = str(self.filenos()[0])
            entries[0].lent = True
        for entry in entries:
            entry.vouched = True
        return env

    def release(self) -> None:
        """Give the devices back, highest first. Safe to call twice."""
        if self._released:
            return
        self._released = True
        for path in reversed(self._counted):
            entry = self._held[path]
            entry.count -= 1
            if entry.count == 0:
                _unlock(self._held, path)
        _stop_borrowing(self._borrowed)

    def __enter__(self) -> Hold:
        return self

    def __exit__(self, *exc: object) -> None:
        self.release()


def _active_bus_log_path() -> Path | None:
    """Return the active JSONL bus log path for GPU claim bridging, or ``None``."""
    if os.environ.get(BUS_CLAIMS_ENV, "").strip() == "0":
        return None
    raw = os.environ.get(BUS_LOG_ENV, "").strip()
    if raw:
        return Path(raw).expanduser()
    candidate = _default_bus_log()
    return candidate if candidate is not None and candidate.is_file() else None


def _default_bus_log() -> Path | None:
    """The bus log of the main checkout, found without running anything.

    A lock must not start a process: tests stand in for ``subprocess.run`` and would see the
    call. In a linked worktree ``.git`` is a file naming ``<main>/.git/worktrees/<name>``.
    """
    try:
        root = paths.repo_root()
        marker = root / ".git"
        if marker.is_file():
            line = marker.read_text(encoding="utf-8").strip()
            if line.startswith("gitdir:"):
                gitdir = Path(line.removeprefix("gitdir:").strip())
                if gitdir.parent.name == "worktrees":
                    root = gitdir.parent.parent.parent
        return root / ".agent" / "bus" / "events.jsonl"
    except (OSError, ValueError):
        return None


def _load_bus_log() -> Any | None:
    try:
        from ci.agent import bus_log
    except ImportError:
        return None
    return bus_log


def _bus_claim_gpu(key: str, record: dict[str, Any]) -> str | None:
    """Emit a GPU claim event to ``events.jsonl`` if the app-backed bus is active.

    If the same agent already holds an open bus claim on this slot, adopt it
    (return ``None`` so ``_unlock`` does not release the caller's wider claim).
    If a different agent holds an open bus claim on this slot, raise
    :class:`LockHeld`.
    """
    if not key.isdigit():
        return None
    log_path = _active_bus_log_path()
    if log_path is None:
        return None
    bus_log = _load_bus_log()
    if bus_log is None:
        return None
    slot = int(key)
    holder = str(record.get("holder") or "unknown")
    holder_key = bus_log.canonical_agent(holder)
    if log_path.is_file():
        try:
            state = bus_log.analyze_log_file(log_path)
        except (OSError, ValueError, bus_log.BusLogError):
            state = None
        if isinstance(state, dict):
            for claim in state.get("open_claims", []):
                if slot not in (claim.get("gpu_slot_ids") or []):
                    continue
                if bus_log.canonical_agent(str(claim.get("agent") or "")) == holder_key:
                    return None
                other = claim.get("agent_label") or claim.get("agent") or "another agent"
                raise LockHeld(
                    f"GPU {key} is claimed on the agent bus by {other} ({claim.get('id', '?')})"
                )
    purpose = str(record.get("purpose") or "").strip()
    ev = bus_log.make_event(
        sender=holder,
        ev_type="claim",
        title=purpose or f"GPU {key} lock",
        refs={"gpu_slot": [slot]},
        body=f"Acquired GPU {key} lock (pid {record.get('pid')}, cmd {record.get('command')}).",
    )
    try:
        saved = bus_log.append_event(log_path, ev)
    except bus_log.ClaimConflictError as exc:
        raise LockHeld(f"GPU {key} is claimed on the agent bus: {exc}") from exc
    except (OSError, ValueError, bus_log.BusLogError):
        return None
    return str(saved["id"])


def _bus_release_gpu(key: str, record: dict[str, Any], claim_id: str | None) -> None:
    """Emit a matching GPU release event for a bus claim created by :func:`_bus_claim_gpu`."""
    if not claim_id or not key.isdigit():
        return
    log_path = _active_bus_log_path()
    if log_path is None:
        return
    bus_log = _load_bus_log()
    if bus_log is None:
        return
    holder = str(record.get("holder") or "unknown")
    with contextlib.suppress(OSError, ValueError, bus_log.BusLogError):
        ev = bus_log.make_event(
            sender=holder,
            ev_type="release",
            title=f"Release GPU {key} lock",
            reply_to=claim_id,
            refs={"gpu_slot": [int(key)]},
            body=f"Released GPU {key} lock (pid {record.get('pid')}).",
        )
        bus_log.append_event(log_path, ev)


def _unlock(held: dict[str, _Entry], path: str) -> None:
    entry = held.pop(path)
    side = Path(f"{path}.holder.json")
    try:
        # Only our own record: after a child released early, someone else may hold it.
        if _read_record(side) == entry.record:
            with contextlib.suppress(OSError):
                side.unlink()
        fcntl.flock(entry.handle, fcntl.LOCK_UN)
    finally:
        entry.handle.close()
        _bus_release_gpu(entry.device, entry.record, entry.bus_claim_id)


def _describe(key: str) -> str:
    who = read_holder(key)
    if who:
        return f" (held by {who.get('holder')}, pid {who.get('pid')}: {who.get('purpose')})"
    return (" (no holder record: a bare flock. If your own `flock` wrapper around this command"
            " holds it, the wait never ends: drop the wrapper)")


def _flock_now(handle: IO[str]) -> bool:
    try:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return False
    return True


def _check_cancelled(cancelled: Callable[[], bool] | None) -> None:
    if cancelled is not None and cancelled():
        raise LockCancelled("cancelled while waiting for a GPU lock")


def _check_order(wanted: Sequence[str], held: dict[str, _Entry],
                 inherited: frozenset[str]) -> None:
    have = {entry.device for entry in held.values()} | inherited
    if have and min(map(_order, wanted)) < max(map(_order, have)):
        holding = ", ".join(sorted(have, key=_order))
        raise LockOrderError(
            f"waiting for GPU {', '.join(wanted)} while holding {holding} could deadlock:"
            " take them together in one acquire()")


def _lock(key: str, *, wait: bool, cancelled: Callable[[], bool] | None, poll: float,
          announce: Callable[[str], None]) -> IO[str]:
    path = lock_path(key)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(path, "a+")  # noqa: SIM115 — kept open for as long as the lock is held
    try:
        _check_cancelled(cancelled)
        if _flock_now(handle):
            return handle
        if not wait:
            raise LockHeld(f"GPU {key} is locked{_describe(key)}: {path}")
        announce(f"waiting for GPU {key}{_describe(key)}...")
        if cancelled is None:
            # Queue in the kernel: a poller would lose to blocked waiters at every hand-over.
            fcntl.flock(handle, fcntl.LOCK_EX)
            return handle
        while True:
            time.sleep(poll)
            _check_cancelled(cancelled)
            if _flock_now(handle):
                return handle
    except BaseException:
        handle.close()
        raise


def _record(key: str, purpose: str, holder: str | None, info: Info) -> dict[str, Any]:
    extra = info(key) if callable(info) else info
    name = holder or os.environ.get("AGENT") or os.environ.get("ROGUE_PLAY_AGENT")
    record = {
        "cuda": key if key.isdigit() else None,
        "holder": name or "unknown",
        "started": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "purpose": purpose,
        "command": Path(sys.argv[0]).name if sys.argv and sys.argv[0] else "python",
        **(extra or {}),
        "pid": os.getpid(),
    }
    return json.loads(json.dumps(record))  # as it will read back from the file


def _lent(held: dict[str, _Entry], path: str) -> bool:
    entry = held.get(path)
    return entry is not None and entry.lent


def acquire(devices: Device | Iterable[Device], *, purpose: str = "", holder: str | None = None,
            info: Info = None, wait: bool = True, cancelled: Callable[[], bool] | None = None,
            poll: float = 2.0, announce: Callable[[str], None] = _announce) -> Hold:
    """Take every device in ``devices`` (all or none) and return the :class:`Hold`.

    ``holder`` defaults to ``AGENT`` or ``ROGUE_PLAY_AGENT``. ``info`` (a mapping, or a
    callable given the device key) adds fields to the holder record or replaces them."""
    keys = sorted(_keys(devices), key=_order)
    held = _mine()
    files = {key: str(lock_path(key)) for key in keys}
    for key in keys:
        if _lent(held, files[key]):
            raise LockHeld(f"GPU {key} is lent to a child of this thread: release that hold first")
    with _borrow_guard:  # reading the claim and counting on it are one step
        inherited = inherited_devices()
        borrowed = [key for key in keys if key in inherited and files[key] not in held]
        _borrowed.update(borrowed)
    taken: list[str] = []
    try:
        wanted = [key for key in keys if files[key] not in held and key not in inherited]
        if wait and wanted:
            _check_order(wanted, held, inherited)
        for key in wanted:
            handle = _lock(key, wait=wait, cancelled=cancelled, poll=poll, announce=announce)
            try:
                record = _record(key, purpose, holder, info)
                bus_claim_id = _bus_claim_gpu(key, record)
            except BaseException:
                handle.close()
                raise
            held[files[key]] = _Entry(key, handle, record, bus_claim_id=bus_claim_id)
            taken.append(files[key])
            with contextlib.suppress(OSError):  # the record is advice; the flock is the lock
                fsio.atomic_write_text(f"{files[key]}.holder.json", json.dumps(record) + "\n")
    except BaseException:
        for path in reversed(taken):
            _unlock(held, path)
        _stop_borrowing(borrowed)
        raise
    counted = [files[key] for key in keys if files[key] in held]
    for path in counted:
        held[path].count += 1
    return Hold(keys, held, counted, borrowed)


def acquire_first(candidates: Iterable[Device], *, purpose: str = "", holder: str | None = None,
                  info: Info = None, wait: bool = True,
                  cancelled: Callable[[], bool] | None = None, poll: float = 2.0,
                  announce: Callable[[str], None] = _announce) -> Hold:
    """Take one of ``candidates``: the first free one, in the order given.

    A candidate this thread (or its parent) already holds is returned at once; one this
    thread has lent to a child is passed over."""
    keys = _keys(candidates)
    options: dict[str, Any] = {"purpose": purpose, "holder": holder, "info": info,
                               "poll": poll, "announce": announce}
    held = _mine()
    inherited = inherited_devices()
    for key in keys:
        path = str(lock_path(key))
        if key in inherited or (path in held and not held[path].lent):
            return acquire(key, wait=wait, cancelled=cancelled, **options)
    if len(keys) == 1:
        return acquire(keys[0], wait=wait, cancelled=cancelled, **options)
    keys = [key for key in keys if not _lent(held, str(lock_path(key)))]
    if not keys:
        raise LockHeld("every GPU asked for is lent to a child of this thread")
    announced = False
    while True:
        _check_cancelled(cancelled)
        for key in keys:
            with contextlib.suppress(LockHeld):
                return acquire(key, wait=False, **options)
        if not wait:
            raise LockHeld(f"every GPU of {', '.join(keys)} is locked")
        if not announced:
            _check_order(keys, held, inherited)
            announce(f"waiting for a free GPU ({', '.join(keys)})...")
            announced = True
        time.sleep(poll)


def release_inherited(device: Device) -> bool:
    """Give back the lock a parent holds for this process, before the process ends.

    Needs the parent's ``child_may_release``. Both share one open file, so this ends the
    parent's lock too; the parent stopped counting on it when it lent it. The claim is also
    dropped from ``os.environ``, so a later :func:`acquire` here locks for real; an environment
    copied earlier still carries it. Returns False, changing nothing, while a hold in this
    process still uses the lock, or when the inherited descriptor is not this device's."""
    key = device_key(device)
    with _borrow_guard:
        raw = os.environ.get(FD_ENV, "").strip()
        if _borrowed[key] > 0 or os.environ.get(HELD_ENV) != "1" or not raw.isdigit():
            return False
        try:
            mine, lock = os.fstat(int(raw)), os.stat(lock_path(key))
            if (mine.st_dev, mine.st_ino) != (lock.st_dev, lock.st_ino):
                return False
            fcntl.flock(int(raw), fcntl.LOCK_UN)
        except OSError:
            return False
        left = sorted(inherited_devices() - {key}, key=_order)
        os.environ.pop(FD_ENV, None)
        if left:
            os.environ[DEVICES_ENV] = ",".join(left)
        else:
            os.environ.pop(HELD_ENV, None)
            os.environ.pop(DEVICES_ENV, None)
    return True
