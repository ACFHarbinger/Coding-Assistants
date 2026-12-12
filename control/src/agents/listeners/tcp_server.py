"""The port 5555 line listener for the Android app (``src-tauri/src/server/tcp_server.rs``).

A connection starts unauthenticated. ``Authenticate`` checks the pairing token
(``tcp_auth``); any rejection writes an audit row, answers
``{"type":"Error","message":"authentication required"}`` and closes the connection. After
authentication every request gets one reply line, and ``agent-event`` events from the control
event stream reach the connection as ``TaskEvent`` lines.

Where this differs from Rust, on purpose:

* ``StartTask`` runs the orchestrator (``agent.commands.run_agent_task``) on its own thread, so
  the connection keeps reading while the task runs: ``CancelTask`` and ``SubmitInput`` reach
  the orchestrator (in Rust they only emitted the ``android-cancel-request`` and
  ``android-input`` Tauri events, which no code listened to, and the connection was blocked
  until the task ended). Those events, and ``android-task-request``, are still published.
  ``TaskComplete`` or ``Error`` comes when the task ends, so replies are no longer strictly in
  request order.
* ``CancelTask`` cancels every task this listener started that is still running; one the
  orchestrator has not registered yet is cancelled as soon as it is (``CANCEL_WAIT``).
  ``SubmitInput`` goes to the newest of them. Both keep Rust's reply line whatever the
  orchestrator says; with no task running the input is dropped, as Rust dropped every one.
* A line longer than ``MAX_LINE`` bytes closes the connection (Rust had no limit).
"""

from __future__ import annotations

import errno
import os
import socket
import struct
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import replace

from src.agents import events, secret
from src.agents.agent.types import AgentConfig, parse_agent_config
from src.agents.listeners import sockets, tcp_auth, wire
from src.agents.listeners.wire import SerdeError
from src.agents.settings import SettingsStore
from src.agents.store import open_hub
from src.agents.store.agents import list_agents
from src.agents.store.text import trim
from src.agents.store.wakes import list_wakes, set_wake_status
from src.agents.providers.values import io_error_text
from src.agents.workspace.files import list_agent_resources
from src.shared.errors import JobError

DEFAULT_BIND = "0.0.0.0"  # plan D5: port 5555 stays open to the LAN, as today
DEFAULT_PORT = 5555
MAX_LINE = 16 * 1024 * 1024
ACCEPT_POLL = 0.1
SEND_TIMEOUT = 10.0
TOPIC_AGENT_EVENT = "agent-event"
# Rust emitted these as Tauri events; they are published here under the same names.
TOPIC_TASK_REQUEST = "android-task-request"
TOPIC_CANCEL_REQUEST = "android-cancel-request"
TOPIC_INPUT = "android-input"
CANCEL_WAIT = 10.0  # how long a CancelTask waits for its task to reach the orchestrator
CANCEL_POLL = 0.02
LOCAL_IP_PROBE = ("8.8.8.8", 80)  # a UDP connect picks the outbound interface; nothing is sent

AUTH_REQUIRED = "authentication required"

Runner = Callable[[AgentConfig, str, str], dict]


# ---------------------------------------------------------------------------- seams' defaults


def run_agent_task(config: AgentConfig, task: str, task_id: str) -> dict:
    from src.agents.agent import commands

    return commands.run_agent_task(config, task, task_id)


def cancel_task(task_id: str) -> None:
    """Cancel ``task_id``. ``StartTask`` registers the task on its own thread, so a ``CancelTask``
    that comes first would find nothing; it waits (off the reader thread, at most
    ``CANCEL_WAIT``) for the task to register and cancels it then."""
    from src.agents.agent import commands

    if commands.TASKS.get(task_id) is not None:
        commands.cancel_task(task_id)
        return
    threading.Thread(target=_cancel_when_registered, args=(task_id, time.monotonic() + CANCEL_WAIT),
                     name="ca-tcp-cancel", daemon=True).start()


def _cancel_when_registered(task_id: str, deadline: float) -> None:
    from src.agents.agent import commands

    while time.monotonic() < deadline:
        if commands.TASKS.get(task_id) is not None:
            _quietly(commands.cancel_task, task_id)
            return
        time.sleep(CANCEL_POLL)


def submit_user_input(task_id: str, text: str) -> None:
    from src.agents.agent import commands

    commands.submit_user_input(task_id, text)


def list_models() -> list[str]:
    from src.agents.llm.llm import LLMClient

    return LLMClient.new().list_models()


def local_ip(probe: tuple[str, int] | None = None) -> str:
    """The address of the interface that routes to ``probe`` (``get_server_ip``). A UDP
    ``connect`` sends no packet. Raises ``OSError`` when there is no route."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
        udp.connect(probe or LOCAL_IP_PROBE)  # binds the routed source address implicitly
        return udp.getsockname()[0]


def resolve_desktop_workspace() -> str:
    """``core/agent_resources.rs`` ``resolve_desktop_workspace``: the default workspace
    setting, trimmed, else the process's working directory. Only port 5555 calls it."""
    configured = SettingsStore.open().snapshot.default_workspace
    if configured is not None and trim(configured):
        return trim(configured)
    try:
        return os.getcwd()
    except OSError:
        return "."


def peer_text(address: tuple) -> str:
    """``SocketAddr``'s Display: ``1.2.3.4:5``, or ``[::1]:5``."""
    host, port = address[0], address[1]
    return f"[{host}]:{port}" if ":" in host else f"{host}:{port}"


def models_map(lines: list[str]) -> dict[str, list[str]]:
    """``provider/model`` lines grouped by lowercased provider; no ``/`` means opencode."""
    out: dict[str, list[str]] = {}
    for line in lines:
        provider, sep, model = line.partition("/")
        if sep:
            out.setdefault(provider.lower(), []).append(model)
        else:
            out.setdefault("opencode", []).append(line)
    return out


# ---------------------------------------------------------------------------- connection


class Connection:
    """One client: its socket, its auth state, and a lock so replies and broadcasts never
    interleave."""

    def __init__(self, sock: socket.socket, peer: str) -> None:
        self.sock = sock
        self.peer = peer
        self.authenticated = False
        self._write = threading.Lock()
        self.closed = threading.Event()

    def send(self, line: str) -> bool:
        with self._write:
            if self.closed.is_set():
                return False
            try:
                self.sock.sendall((line + "\n").encode("utf-8"))
                return True
            except OSError:
                self.close()
                return False

    def close(self) -> None:
        if self.closed.is_set():
            return
        self.closed.set()
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.sock.close()


# ---------------------------------------------------------------------------- server


class TcpServer:
    """The listener: one accept thread, one thread per connection, one event forwarder."""

    def __init__(self, bind: str = DEFAULT_BIND, port: int = DEFAULT_PORT, *,
                 runner: Runner | None = None,
                 cancel: Callable[[str], None] | None = None,
                 submit: Callable[[str, str], None] | None = None,
                 models: Callable[[], list[str]] | None = None,
                 ip: Callable[[], str] | None = None) -> None:
        self.bind = bind
        self.port = port
        self._runner = runner or run_agent_task
        self._cancel = cancel or cancel_task
        self._submit = submit or submit_user_input
        self._models = models or list_models
        self._ip = ip or local_ip
        self._listener: socket.socket | None = None
        self._stopped = threading.Event()
        self._lock = threading.Lock()
        self._connections: set[Connection] = set()
        self._tasks: list[str] = []
        self._threads: list[threading.Thread] = []
        self._log: events.EventLog | None = None
        self._cursor = 0
        self.address: str | None = None
        self.bound: tuple[str, int] | None = None

    # -- lifecycle ---------------------------------------------------------------------

    def start(self) -> str:
        """Bind and start serving; returns ``<local ip>:<port>`` as Rust does."""
        try:
            listener = sockets.listen(self.bind, self.port)
        except OSError as err:
            raise JobError(f"Failed to bind TCP server: {io_error_text(err)}",
                           409 if err.errno == errno.EADDRINUSE else 500) from None
        listener.settimeout(ACCEPT_POLL)
        self._listener = listener
        self.bound = listener.getsockname()[:2]
        try:
            ip = self._ip()
        except OSError:
            ip = "127.0.0.1"
        self.address = f"{ip}:{self.bound[1]}"
        self._log = events.log()
        self._cursor = self._log.latest()
        for target, name in ((self._accept_loop, "ca-tcp-accept"), (self._forward_loop, "ca-tcp-events")):
            thread = threading.Thread(target=target, name=name, daemon=True)
            thread.start()
            self._threads.append(thread)
        return self.address

    def stop(self) -> None:
        self._stopped.set()
        with self._lock:
            connections = list(self._connections)
        for conn in connections:
            conn.close()
        for thread in self._threads:
            if thread is not threading.current_thread():
                thread.join(5)
        if self._listener is not None:
            self._listener.close()

    def running(self) -> bool:
        return self._listener is not None and not self._stopped.is_set()

    def connection_count(self) -> int:
        with self._lock:
            return sum(1 for conn in self._connections if not conn.closed.is_set())

    def running_tasks(self) -> list[str]:
        with self._lock:
            return list(self._tasks)

    # -- threads -----------------------------------------------------------------------

    def _accept_loop(self) -> None:
        assert self._listener is not None
        while not self._stopped.is_set():
            try:
                sock, address = self._listener.accept()
            except TimeoutError:
                continue
            except OSError:
                if self._stopped.is_set():
                    return
                continue
            sock.settimeout(None)
            # A client that stops reading must not stall replies or the event forwarder.
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDTIMEO, struct.pack("ll", int(SEND_TIMEOUT), 0))
            conn = Connection(sock, peer_text(address))
            with self._lock:
                self._connections.add(conn)
            threading.Thread(target=self._serve, args=(conn,), name="ca-tcp-client", daemon=True).start()

    def _serve(self, conn: Connection) -> None:
        try:
            reader = conn.sock.makefile("rb")
            while not conn.closed.is_set():
                try:
                    raw = reader.readline(MAX_LINE + 1)
                except OSError:
                    break
                if not raw:
                    break
                if len(raw) > MAX_LINE:
                    break
                try:
                    line = raw.decode("utf-8")
                except UnicodeDecodeError:
                    break  # Rust's read_line fails on invalid UTF-8 and the loop ends
                trimmed = trim(line)
                if not trimmed:
                    continue
                if not self._dispatch(conn, trimmed):
                    break
        finally:
            conn.close()
            with self._lock:
                self._connections.discard(conn)

    def _forward_loop(self) -> None:
        while not self._stopped.is_set():
            log = events.log()
            if log is not self._log:  # the log was replaced (events.reset): read it from its start
                self._log, self._cursor = log, 0
            try:
                batch = log.since(self._cursor, wait=0.2)
            except events.CursorGone:
                self._cursor = log.latest()
                continue
            for event in batch:
                self._cursor = event["seq"]
                line = task_event_line(event)
                if line is not None:
                    self.broadcast(line)

    def broadcast(self, line: str) -> None:
        """Write ``line`` to every authenticated connection."""
        with self._lock:
            targets = [conn for conn in self._connections if conn.authenticated]
        for conn in targets:
            conn.send(line)

    # -- dispatch ----------------------------------------------------------------------

    def _dispatch(self, conn: Connection, trimmed: str) -> bool:
        """Handle one line; False when the connection must close."""
        try:
            request = wire.decode_request(trimmed)
        except SerdeError as err:
            if not conn.authenticated:
                return self._reject(conn, tcp_auth.UNAUTHENTICATED_COMMAND)
            return conn.send(wire.error(f"Invalid request: {err}"))
        if request[wire.TAG] == "Authenticate":
            expected = secret.resolve(tcp_auth.TOKEN_VAULT_KEY)
            reason = tcp_auth.authorize(expected.expose() if expected is not None else None, request["token"])
            if reason is not None:
                return self._reject(conn, reason)
            conn.authenticated = True
            return conn.send(wire.status(True, "Authenticated"))
        if not conn.authenticated:
            return self._reject(conn, tcp_auth.UNAUTHENTICATED_COMMAND)
        reply = self.handle_request(conn, request)
        return True if reply is None else conn.send(reply)

    def _reject(self, conn: Connection, reason: str) -> bool:
        tcp_auth.record_reject(conn.peer, reason)
        conn.send(wire.error(AUTH_REQUIRED))
        return False

    def handle_request(self, conn: Connection, request: dict) -> str | None:
        """The reply line to an authenticated request; None when it comes later."""
        variant = request[wire.TAG]
        if variant == "GetStatus":
            return wire.status(True, "Connected")
        if variant == "GetModels":
            try:
                lines = self._models()
            except Exception as err:  # noqa: BLE001 — Rust's Err(String)
                return wire.error(f"Failed to get models: {_text(err)}")
            return wire.response_line("ModelsList", models=models_map(lines))
        if variant == "StartTask":
            events.publish(TOPIC_TASK_REQUEST, {"config": request["config"], "task": request["task"]})
            self._start_task(conn, request)
            return None
        if variant == "CancelTask":
            events.publish(TOPIC_CANCEL_REQUEST, None)
            for task_id in self.running_tasks():
                _quietly(self._cancel, task_id)
            return wire.status(False, "Cancel request sent")
        if variant == "SubmitInput":
            events.publish(TOPIC_INPUT, {"input": request["input"]})
            tasks = self.running_tasks()
            if tasks:
                # A full input channel blocks the sender; never block the reader on it.
                threading.Thread(target=_quietly, args=(self._submit, tasks[-1], request["input"]),
                                 name="ca-tcp-input", daemon=True).start()
            return wire.status(True, "Input submitted")
        if variant == "GetPendingWakes":
            return _store_reply(lambda hub: wire.response_line("PendingWakesList",
                                                               wakes=list_wakes(hub, None, True)))
        if variant == "ResolveWake":
            status = "delivered" if request["approve"] else "cancelled"

            def resolve(hub) -> str:
                set_wake_status(hub, request["wake_id"], status, "tcp")
                return wire.response_line("WakeResolved", wake_id=request["wake_id"])

            return _store_reply(resolve)
        if variant == "GetAgentCards":
            return _store_reply(lambda hub: wire.response_line("AgentCardsList", cards=list_agents(hub)))
        if variant == "GetAgentResources":
            work_dir = resolve_desktop_workspace()
            resources = list_agent_resources(work_dir)
            return wire.response_line("AgentResourcesList", work_dir=work_dir, **resources)
        return wire.error(AUTH_REQUIRED)  # Authenticate never gets here

    def _start_task(self, conn: Connection, request: dict) -> None:
        config = replace(parse_agent_config(request["config"]), work_dir=resolve_desktop_workspace())
        from src.agents.agent.task_state import next_task_id

        task_id = next_task_id()
        with self._lock:
            self._tasks.append(task_id)

        def run() -> None:
            try:
                outcome = self._runner(config, request["task"], task_id)
                line = wire.response_line("TaskComplete", result=outcome["result"])
            except Exception as err:  # noqa: BLE001 — run_agent_task's Err(String)
                line = wire.error(_text(err))
            finally:
                with self._lock:
                    if task_id in self._tasks:
                        self._tasks.remove(task_id)
            conn.send(line)

        threading.Thread(target=run, name="ca-tcp-task", daemon=True).start()


def task_event_line(event: dict) -> str | None:
    """A ``TaskEvent`` line for an ``agent-event`` whose payload is an ``AgentEvent``."""
    if event.get("topic") != TOPIC_AGENT_EVENT:
        return None
    payload = event.get("payload")
    if not isinstance(payload, dict):
        return None
    fields = [payload.get(key) for key in ("source", "event_type", "content")]
    if not all(isinstance(value, str) for value in fields):
        return None
    source, event_type, content = fields
    return wire.response_line("TaskEvent", source=source, event_type=event_type, content=content)


def _store_reply(work: Callable) -> str:
    try:
        with open_hub() as hub:
            return work(hub)
    except Exception as err:  # noqa: BLE001 — every store error is an Error line
        return wire.error(_text(err))


def _text(err: BaseException) -> str:
    return str(err) or type(err).__name__


def _quietly(call: Callable, *args: object) -> None:
    try:
        call(*args)
    except Exception as err:  # noqa: BLE001 — the reply line is Rust's whatever happens
        print(f"ca tcp listener: {_text(err)}", file=sys.stderr)
