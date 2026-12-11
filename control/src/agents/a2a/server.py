"""The A2A HTTP listener (``src-tauri/src/server/a2a.rs``, P11b / #335).

One request per connection, answered with exactly the bytes ``http_reply`` builds and
``Connection: close``. Each connection opens the hub. The pairing token is read once, when
the listener starts; the push notifier starts and stops with it.

Security posture, as in Rust: default off, loopback by default, every JSON-RPC call needs the
bearer, and the public card carries only agent names, descriptions and skill tags.
"""

from __future__ import annotations

import socket
import threading
from collections.abc import Callable
from pathlib import Path

from src.agents import paths, secret
from src.agents.a2a import get, get_str, rpc_error, rpc_ok, task_result
from src.agents.a2a.notifier import DEFAULT_NOTIFY_POLL, PushNotifier
from src.agents.a2a.rpc import handle_push_rpc
from src.agents.listeners import sockets, tcp_auth
from src.agents.providers.values import io_error_text
from src.agents.serde_json import loads as serde_loads
from src.agents.store import open_hub
from src.agents.store.agents import agent_card, list_agents
from src.agents.store.errors import StoreError
from src.agents.store.hub import Hub
from src.agents.store.jsontext import to_compact
from src.agents.store.tasks import advance_task, cancel_task, create_task, get_task
from src.agents.store.tasks_steps import parse_step
from src.agents.store.text import rust_lines, split_whitespace, trim
from src.shared.errors import JobError

DEFAULT_A2A_PORT = 8766
DEFAULT_BIND = "127.0.0.1"
CARD_PATH = "/.well-known/agent-card.json"
VERSION = "1.0.0"  # the release version (`just release::bump`); Rust reported src-tauri's CARGO_PKG_VERSION
READ_TIMEOUT = 10.0
MAX_HEAD = 65536
MAX_BODY = 8 * 1024 * 1024
ACCEPT_POLL = 0.05
JSON = "application/json"


# ---------------------------------------------------------------------------- the card


def build_agent_card(version: str, agents: list[dict]) -> dict:
    """The public card: team members only, and never a path, workspace or host name."""
    skills = []
    for agent in agents:
        if not agent["team_member"]:
            continue
        card = None
        if agent["card_json"] is not None:
            try:
                card = agent_card(serde_loads(agent["card_json"]))
            except (ValueError, StoreError):
                card = None
        description = card["description"] if card is not None and trim(card["description"]) else agent["display_name"]
        skills.append({"id": agent["id"], "name": agent["display_name"], "description": description,
                       "tags": list(card["specializations"]) if card is not None else []})
    return {
        "name": "Coding Assistants",
        "description": "Coding Assistants Hub: multi-agent orchestration over A2A.",
        "version": version,
        "capabilities": {"streaming": False, "pushNotifications": True},
        "defaultInputModes": ["text"],
        "defaultOutputModes": ["text"],
        "authentication": {"schemes": ["bearer"]},
        "skills": skills,
    }


# ---------------------------------------------------------------------------- auth


def bearer_token(headers: dict[str, str]) -> str | None:
    value = headers.get("authorization")
    if value is None:
        return None
    for prefix in ("Bearer ", "bearer "):
        if value.startswith(prefix):
            return value[len(prefix):]
    return None


def check_bearer(headers: dict[str, str], expected: str | None) -> bool:
    """The port 5555 comparison: fail closed on a missing or empty token."""
    return tcp_auth.authorize(expected, bearer_token(headers)) is None


# ---------------------------------------------------------------------------- JSON-RPC


def handle_rpc(hub: Hub, method: str, params: object, id_: object) -> dict:
    """One JSON-RPC call against the store."""
    response = handle_push_rpc(hub, method, params, id_)
    if response is not None:
        return response
    if method == "message/send":
        return _message_send(hub, params, id_)
    if method in ("tasks/get", "tasks/cancel"):
        task_id = trim(get_str(params, "id") or "")
        if not task_id:
            return rpc_error(id_, -32602, f"{method} needs params.id")
        try:
            if method == "tasks/cancel":
                task = cancel_task(hub, task_id)
                return rpc_ok(id_, task_result(hub, task, task["id"]))
            task = get_task(hub, task_id)
        except (StoreError, JobError) as err:
            return rpc_error(id_, -32000, str(err))
        if task is None:
            return rpc_error(id_, -32001, "task not found")
        context = get_str(params, "contextId")
        return rpc_ok(id_, task_result(hub, task, context if context is not None else task["id"]))
    return rpc_error(id_, -32601, "method not found")


def _message_send(hub: Hub, params: object, id_: object) -> dict:
    parts = get(get(params, "message"), "parts")
    texts = []
    if isinstance(parts, list):
        texts = [get_str(part, "text") for part in parts if get_str(part, "type") == "text"]
    text = "\n".join(t for t in texts if t is not None)
    if not trim(text):
        return rpc_error(id_, -32602, "message/send needs message.parts[] with text")
    agent = trim(get_str(get(params, "metadata"), "ca_agent") or "")
    if not agent:
        return rpc_error(id_, -32602, "message/send needs metadata.ca_agent")
    context = trim(get_str(params, "contextId") or "") or None
    lines = rust_lines(text)
    title = (lines[0] if lines else "a2a task")[:80]
    step = parse_step({"agent": agent, "instruction": text})
    try:
        task = create_task(hub, title, None, [step])
        task = advance_task(hub, task["id"], agent, None)
    except (StoreError, JobError) as err:
        return rpc_error(id_, -32000, str(err))
    return rpc_ok(id_, task_result(hub, task, context if context is not None else task["id"]))


# ---------------------------------------------------------------------------- HTTP


class HttpRequest:
    def __init__(self, method: str, path: str, headers: dict[str, str], body: str) -> None:
        self.method = method
        self.path = path
        self.headers = headers
        self.body = body


class BadRequest(Exception):
    """The connection's request could not be read; ``str()`` is Rust's text."""


def parse_http_request(head: str, body: str) -> HttpRequest:
    lines = head.split("\r\n")
    words = split_whitespace(lines[0])
    if len(words) < 2:
        raise BadRequest("bad request line")
    headers: dict[str, str] = {}
    for line in lines[1:]:
        if not trim(line):
            continue
        name, colon, value = line.partition(":")
        if not colon:
            raise BadRequest("bad header line")
        headers[trim(name).lower()] = trim(value)
    return HttpRequest(words[0], words[1], headers, body)


def http_reply(status: int, reason: str, content_type: str, body: str) -> bytes:
    data = body.encode("utf-8")
    head = (f"HTTP/1.1 {status} {reason}\r\nContent-Type: {content_type}\r\n"
            f"Content-Length: {len(data)}\r\nConnection: close\r\n\r\n")
    return head.encode("utf-8") + data


def route_request(hub: Hub, request: HttpRequest, expected_token: str | None) -> bytes:
    if request.method == "GET" and request.path == CARD_PATH:
        try:
            agents = list_agents(hub)
        except Exception:  # noqa: BLE001 — unwrap_or_default
            agents = []
        return http_reply(200, "OK", JSON, to_compact(build_agent_card(VERSION, agents)))
    if request.method == "POST" and request.path == "/":
        if not check_bearer(request.headers, expected_token):
            return http_reply(401, "Unauthorized", JSON, to_compact(rpc_error(None, -32001, "authentication required")))
        try:
            envelope = serde_loads(request.body)
        except ValueError:
            return http_reply(400, "Bad Request", JSON, to_compact(rpc_error(None, -32700, "parse error")))
        id_ = get(envelope, "id")
        method = get_str(envelope, "method") or ""
        response = handle_rpc(hub, method, get(envelope, "params"), id_)
        return http_reply(200, "OK", JSON, to_compact(response))
    return http_reply(404, "Not Found", JSON, '{"error":"not found"}')


def _plain_error(status: int, reason: str, message: str) -> bytes:
    """Rust's hand-built ``{"error":"..."}``: quotes become apostrophes, nothing escaped."""
    return http_reply(status, reason, JSON, '{"error":"' + message.replace('"', "'") + '"}')


def _read_exact(sock: socket.socket, count: int) -> bytes:
    out = bytearray()
    while len(out) < count:
        try:
            chunk = sock.recv(min(65536, count - len(out)))
        except TimeoutError:
            raise BadRequest("Resource temporarily unavailable (os error 11)") from None
        except OSError as err:
            raise BadRequest(io_error_text(err)) from None
        if not chunk:
            raise BadRequest("failed to fill whole buffer")
        out += chunk
    return bytes(out)


def _usize(text: str) -> int:
    """``str::parse::<usize>().unwrap_or(0)``: an optional ``+`` and ASCII digits."""
    digits = text[1:] if text.startswith("+") else text
    if not digits or not digits.isascii() or not digits.isdigit():
        return 0
    value = int(digits)
    return value if value < 2**64 else 0


def read_request(sock: socket.socket) -> HttpRequest:
    """One request head (up to ``\\r\\n\\r\\n``) and a ``Content-Length`` body."""
    sock.settimeout(READ_TIMEOUT)
    head = bytearray()
    while not head.endswith(b"\r\n\r\n"):
        head += _read_exact(sock, 1)
        if len(head) > MAX_HEAD:
            raise BadRequest("request head too large")
    try:
        head_text = head.decode("utf-8")
    except UnicodeDecodeError:
        raise BadRequest("request head is not UTF-8") from None
    length = 0
    for line in head_text.split("\r\n"):
        name, colon, value = line.partition(":")
        if colon and trim(name).lower() == "content-length":
            length = _usize(trim(value))
            break
    body = _read_exact(sock, min(length, MAX_BODY))
    try:
        body_text = body.decode("utf-8")
    except UnicodeDecodeError:
        raise BadRequest("body is not UTF-8") from None
    return parse_http_request(head_text.split("\r\n\r\n")[0], body_text)


def serve_connection(sock: socket.socket, expected_token: str | None, data_dir: Path) -> None:
    try:
        try:
            request = read_request(sock)
        except BadRequest as err:
            reply = _plain_error(400, "Bad Request", str(err))
        else:
            try:
                with open_hub(data_dir) as hub:
                    reply = route_request(hub, request, expected_token)
            except StoreError as err:
                reply = _plain_error(500, "Error", str(err))
        try:
            sock.sendall(reply)
        except OSError:
            pass
    finally:
        sock.close()


# ---------------------------------------------------------------------------- the listener


class A2aServer:
    """One accept thread (polling, so ``stop`` is prompt); a thread per connection."""

    def __init__(self, listener: socket.socket, expected_token: str | None, data_dir: Path,
                 notifier: PushNotifier | None) -> None:
        self._listener = listener
        self._expected = expected_token
        self._data_dir = data_dir
        self._notifier = notifier
        self._stop = threading.Event()
        host, port = listener.getsockname()[:2]
        self.address = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
        self._thread = threading.Thread(target=self._accept_loop, name="ca-a2a-accept", daemon=True)

    @classmethod
    def start(cls, bind: str = DEFAULT_BIND, port: int = DEFAULT_A2A_PORT, *,
              notify_poll: float | None = DEFAULT_NOTIFY_POLL,
              token: Callable[[], str | None] | None = None) -> A2aServer:
        """Bind and serve. ``notify_poll=None`` runs without the push notifier (tests)."""
        try:
            listener = sockets.listen(bind, port)
        except OSError as err:
            raise JobError(f"cannot bind A2A listener on {bind}:{port}: {io_error_text(err)}", 409) from None
        listener.settimeout(ACCEPT_POLL)
        if token is None:
            resolved = secret.resolve(tcp_auth.TOKEN_VAULT_KEY)
            expected = resolved.expose() if resolved is not None else None
        else:
            expected = token()
        data_dir = paths.data_root()
        notifier = PushNotifier.start(data_dir, notify_poll) if notify_poll is not None else None
        server = cls(listener, expected, data_dir, notifier)
        server._thread.start()
        return server

    def _accept_loop(self) -> None:
        while not self._stop.is_set():
            try:
                sock, _address = self._listener.accept()
            except TimeoutError:
                continue
            except OSError:
                if self._stop.is_set():
                    return
                continue
            threading.Thread(target=serve_connection, args=(sock, self._expected, self._data_dir),
                             name="ca-a2a-conn", daemon=True).start()

    def stop(self) -> None:
        if self._notifier is not None:
            self._notifier.stop()
        self._stop.set()
        if self._thread.is_alive() and self._thread is not threading.current_thread():
            self._thread.join(5)
        self._listener.close()
