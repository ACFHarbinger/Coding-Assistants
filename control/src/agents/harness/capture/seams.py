"""What capture and the channels need from code other lanes own, behind one injectable object.

Each field is a plain callable. A field whose owner has not been wired raises
``JobError("not ported yet: <name>", 501)``. Tests pass fakes. The owners exist; control's start
hook (``src.agents.seam_wiring``) installs them in ``WIRED`` while it serves, and the defaults
here are ``Late`` objects that call them, so ``Seams()`` is the stub set before control starts
(the tests that pin the 501s) and the real one while it runs.

| Field | Rust | Owner | Signature (Python) |
| --- | --- | --- | --- |
| ``get_harness_session`` | ``HubStore::get_harness_session`` | P8 part 1 (``store/harness_sessions.py``) | ``(hub, harness, workspace) -> dict | None`` |
| ``register_harness_session`` | ``HubStore::register_harness_session`` | P8 part 1 | ``(hub, harness, workspace, disk_session_id, leader_socket) -> dict`` |
| ``register_managed_harness_session`` | ``HubStore::register_managed_harness_session`` | P8 part 1 | ``(hub, harness, workspace, disk_session_id, managed_pid) -> dict`` |
| ``muse_disk_session_id`` | ``harness/spawn.rs`` | P8 part 1 | ``(session_id) -> str | None`` |
| ``qwen_disk_session_id`` | ``harness/qwen_spawn.rs`` | P8 part 1 | ``(session_id) -> str | None`` |
| ``vibe_disk_session_id`` | ``harness/vibe_spawn.rs`` | P8 part 1 | ``(session_id) -> str | None`` |
| ``list_process_lines`` | ``hub::proc::list_process_lines`` | unowned (P16 process detect?) | ``() -> list[tuple[int, str]]`` |

A registration dict has the ``HarnessSessionRegistration`` fields (``harness``, ``workspace``,
``disk_session_id``, ``leader_socket``, ``registered_at``, ``mode``, ``state``, ``managed_pid``,
``writer_owner``, ``writer_acquired_at``); ``mode`` and ``state`` are their serde strings.

``get_harness_session`` already works: it reads the rows through the owner's
``list_harness_sessions``. It does not fill ``pid_alive`` (capture never reads it).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from src.shared.errors import JobError


# The owner functions control's start hook installed, by field name. Empty outside a running control.
WIRED: dict[str, Callable[..., object]] = {}


class Late:
    """A field default that calls ``WIRED[name]`` when it is installed, else refuses with the 501.
    ``not_ported`` is read by ``require`` before work starts, so it follows ``WIRED`` too."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.__name__ = name

    @property
    def not_ported(self) -> bool:
        return self.name not in WIRED

    def __call__(self, *args: object, **kwargs: object) -> object:
        owner = WIRED.get(self.name)
        if owner is None:
            raise JobError(f"not ported yet: {self.name}", 501)
        return owner(*args, **kwargs)


def not_ported(name: str) -> Callable[..., object]:
    """A stand-in that refuses with 501 until the owning lane ports ``name``."""

    def refuse(*_args: object, **_kwargs: object) -> object:
        raise JobError(f"not ported yet: {name}", 501)

    refuse.__name__ = name
    refuse.not_ported = True  # type: ignore[attr-defined]
    return refuse


def require(seams: "Seams", *names: str) -> None:
    """Refuse with the 501 now, before a caller starts work it could not finish."""
    for name in names:
        if getattr(getattr(seams, name), "not_ported", False):
            getattr(seams, name)()


def get_harness_session(hub, harness: str, workspace: str) -> dict | None:  # noqa: ANN001
    """``get_harness_session`` through the owner's ``list_harness_sessions``."""
    from src.agents.store.harness_sessions import list_harness_sessions

    for row in list_harness_sessions(hub):
        if row["harness"] == harness and row["workspace"] == workspace:
            return row
    return None


@dataclass(frozen=True)
class Seams:
    get_harness_session: Callable[..., dict | None] = get_harness_session
    register_harness_session: Callable[..., dict] = field(
        default_factory=lambda: Late("register_harness_session"))
    register_managed_harness_session: Callable[..., dict] = field(
        default_factory=lambda: Late("register_managed_harness_session"))
    muse_disk_session_id: Callable[[str], str | None] = field(
        default_factory=lambda: Late("muse_disk_session_id"))
    qwen_disk_session_id: Callable[[str], str | None] = field(
        default_factory=lambda: Late("qwen_disk_session_id"))
    vibe_disk_session_id: Callable[[str], str | None] = field(
        default_factory=lambda: Late("vibe_disk_session_id"))
    list_process_lines: Callable[[], list[tuple[int, str]]] = field(
        default_factory=lambda: Late("list_process_lines"))
