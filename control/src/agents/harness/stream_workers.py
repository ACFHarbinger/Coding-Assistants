"""Cursor and Gemini (``agy``) managed workers (``crates/hub/src/bridge/{cursor,gemini}.rs``, lane
WIRE-SEAMS): ``start_cursor_managed_harness``, ``deliver_cursor_task`` and
``start_gemini_managed_harness``.

Both CLIs run headlessly with ``--output-format stream-json`` and report their own chat or
conversation id in the stream, so a run's stdout is read line by line and the id is registered.
``runner`` is the injection point tests use to avoid a CLI. Errors of a start are ``JobError``
with Rust's ``String`` texts; a delivery's store errors are ``StoreError`` (``?`` in Rust).
``seam_wiring`` installs the functions behind ``bridges``.

Gemini's delivery is Rust's ``relaunch_and_deliver_gemini_task`` (``bridge/channels/gemini/relaunch.rs``):
kill the registered ``agy``, resume its conversation in a fresh headless turn, re-register the pid
and conversation, and post the worker's own output back into the originating work session.
"""

from __future__ import annotations

import os
import subprocess
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field

from src.agents.harness import managed, processes
from src.agents.harness.cursor_spawn import cursor_managed_spawn_args
from src.agents.harness.discovery import latest_gemini_session_id
from src.agents.harness.session_discovery import is_pid_running, kill_managed_agy_process
from src.agents.harness.spawn import gemini_managed_spawn_args
from src.agents.providers import values as v
from src.agents.providers.values import io_error_text
from src.agents.serde_json import loads
from src.agents.settings.harness_ids import cursor_executable
from src.agents.store import harness_sessions as hs
from src.agents.store import messages
from src.agents.store.errors import StoreError, invalid
from src.agents.store.hub import Hub
from src.agents.store.text import is_absolute, trim
from src.shared.errors import JobError

CURSOR_START_WRITER = "cursor-managed-start"
CURSOR_PENDING = "pending"
# A text an Antigravity line carries that is bookkeeping, not an answer.
AGY_SKIPPED_PREFIXES = ("Created At:", "Completed At:", "File Path:", "<USER_REQUEST>", "{{ CHECKPOINT", "```json")
AGY_TOOL_STEPS = frozenset((
    "VIEW_FILE", "LIST_DIR", "RUN_COMMAND", "REPLACE_FILE_CONTENT", "WRITE_TO_FILE", "MULTI_REPLACE_FILE_CONTENT",
    "READ_URL_CONTENT", "SEARCH_WEB", "ASK_QUESTION", "DEFINE_SUBAGENT", "INVOKE_SUBAGENT", "MANAGE_SUBAGENTS",
    "MANAGE_TASK", "SCHEDULE", "SEND_MESSAGE", "GENERATE_IMAGE", "GREP_SEARCH"))


@dataclass
class StreamOutput:
    """``CursorStreamOutput`` / ``AgyStreamOutput``: the id the CLI reported and its assistant texts."""

    session_id: str | None = None
    assistant_texts: list[str] = field(default_factory=list)


CursorRunner = Callable[[str, str, "str | None", "str | None"], "tuple[int | None, StreamOutput]"]
AgyRunner = Callable[[str, str, "str | None"], "tuple[int | None, StreamOutput]"]


class WorkerFailed(Exception):
    """``Err(String)`` of a worker."""


def _parse(line: str) -> object | None:
    line = trim(line)
    if not line:
        return None
    try:
        return loads(line)
    except ValueError:
        return None


def assistant_text(value: object) -> str | None:
    content = v.get(v.get(value, "message"), "content")
    if not isinstance(content, list):
        return None
    parts = []
    for item in content:
        text = v.as_str(v.get(item, "text")) if v.get(item, "type") == "text" else None
        if text is not None and trim(text):
            parts.append(trim(text))
    return "\n".join(parts) if parts else None


def parse_cursor_stream_line(line: str) -> StreamOutput | None:
    value = _parse(line)
    if value is None:
        return None
    out = StreamOutput(session_id=v.as_str(v.get(value, "session_id")))
    if v.get(value, "type") == "assistant" and (text := assistant_text(value)) is not None:
        out.assistant_texts.append(text)
    return out if out.session_id is not None or out.assistant_texts else None


def _agy_text(text: str, strict: bool) -> str | None:
    trimmed = trim(text)
    if not trimmed or trimmed.startswith(AGY_SKIPPED_PREFIXES):
        return None
    if strict and "The following code has been modified" in trimmed:
        return None
    return trimmed


def parse_agy_stream_line(line: str) -> StreamOutput | None:
    value = _parse(line)
    if value is None:
        return None
    conversation = v.get(value, "conversation_id")
    if conversation is None:
        conversation = v.get(value, "conversationId")
    out = StreamOutput(session_id=v.as_str(conversation))
    source, kind = v.as_str(v.get(value, "source")), v.as_str(v.get(value, "type"))
    calls = v.get(value, "tool_calls")
    has_calls = isinstance(calls, list) and len(calls) > 0
    if (source == "MODEL" or kind == "PLANNER_RESPONSE") and kind not in AGY_TOOL_STEPS and not has_calls:
        content = v.as_str(v.get(value, "content"))
        if content is not None and (text := _agy_text(content, True)) is not None:
            out.assistant_texts.append(text)
    elif (raw := v.as_str(v.get(value, "text"))) is not None and (text := _agy_text(raw, False)) is not None:
        out.assistant_texts.append(text)
    return out if out.session_id is not None or out.assistant_texts else None


def _run_stream(program: str, args: list[str], workspace: str, parse: Callable[[str], StreamOutput | None],
                label: str) -> tuple[int | None, StreamOutput]:
    """One headless run with stdout read as stream-json lines, waited for; ``(pid, output)``."""
    try:
        popen = subprocess.Popen([program, *args], cwd=workspace, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    except OSError as err:
        raise WorkerFailed(f"failed to spawn {label}: {io_error_text(err)}") from None
    child = processes.track(popen, "harness")
    out = StreamOutput()
    assert popen.stdout is not None
    for raw in popen.stdout:  # Rust stops at the first line that is not UTF-8 (`map_while(Result::ok)`)
        try:
            event = parse(raw.decode("utf-8"))
        except UnicodeDecodeError:
            break
        if event is not None:
            if event.session_id is not None:
                out.session_id = event.session_id
            out.assistant_texts.extend(event.assistant_texts)
    popen.stdout.close()
    code = child.wait_exit(None)  # type: ignore[arg-type]
    if code == 0:
        return child.pid, out
    shown = f"Some({code})" if code is not None and code >= 0 else "None"
    raise WorkerFailed(f"{label} exited with code {shown}")


def run_cursor_worker(workspace: str, prompt: str, chat_id: str | None,
                      model: str | None) -> tuple[int | None, StreamOutput]:
    try:
        args = cursor_managed_spawn_args(workspace, prompt, chat_id, model, None)
    except StoreError as err:
        raise WorkerFailed(f"invalid spawn args: {err}") from None
    program = cursor_executable()
    return _run_stream(program, args, workspace, parse_cursor_stream_line, program)


def run_agy_worker(workspace: str, prompt: str, conversation_id: str | None) -> tuple[int | None, StreamOutput]:
    try:
        args = gemini_managed_spawn_args(workspace, prompt, conversation_id, None, None)
    except StoreError as err:
        raise WorkerFailed(f"invalid spawn args: {err}") from None
    return _run_stream("agy", args, workspace, parse_agy_stream_line, "agy")


def persisted_cursor_chat_id(registration: dict | None) -> str | None:
    """The registered chat id, unless it is empty or one of the Hub's ``managed-*`` / ``pending``
    placeholders, which must never reach ``--resume``."""
    if registration is None:
        return None
    ident = trim(registration["disk_session_id"])
    return None if not ident or ident.startswith("managed-") or ident == CURSOR_PENDING else ident


def _fail(err: Exception) -> JobError:
    return managed._fail(err)  # noqa: SLF001


def start_cursor_managed_harness(hub: Hub, workspace: str, prompt: str,
                                 runner: CursorRunner | None = None) -> tuple[dict, dict]:
    """Run one fresh turn under a ``pending`` registration and a start lease, then register the chat
    id the stream reported. A failed run leaves ``pending`` and ``queued``."""
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    workspace = managed.canonical(workspace)
    try:
        existing = hs.get_harness_session(hub, "cursor", workspace)
        if existing is not None and existing["managed_pid"] is not None:
            processes.kill_pid(existing["managed_pid"])
        if not (existing is not None and existing["mode"] == "managed"):
            hs.register_managed_harness_session_with_state(hub, "cursor", workspace, CURSOR_PENDING, None, "queued")
        try:
            hs.acquire_harness_writer(hub, "cursor", workspace, CURSOR_START_WRITER)
        except StoreError as err:
            raise JobError(f"Cursor managed start is busy: {err}") from None
    except StoreError as err:
        raise _fail(err) from None

    started: dict | None = None
    failure: JobError | None = None
    try:
        hs.update_managed_harness_disk_session_id(hub, "cursor", workspace, CURSOR_PENDING)
        try:
            _pid, output = (runner or run_cursor_worker)(workspace, prompt, None, None)
        except WorkerFailed as err:
            raise JobError(str(err)) from None
        if output.session_id is None:
            raise JobError("Cursor managed start completed but stream-json did not include a session_id; "
                           "cannot register this workspace")
        hs.update_managed_harness_disk_session_id(hub, "cursor", workspace, output.session_id)
        started = {"harness": "cursor", "pid": None, "status": "started",
                   "detail": f"Cursor managed session registered (chat id: {output.session_id}); awaiting its "
                             "first task before capture starts."}
    except StoreError as err:
        failure = _fail(err)
    except JobError as err:
        failure = err
    release: str | None = None
    try:
        hs.release_harness_writer(hub, "cursor", workspace, CURSOR_START_WRITER, "queued")
    except StoreError as err:
        release = str(err)
    if failure is not None:
        if release is not None:
            raise JobError(f"{failure}; additionally failed to release Cursor managed-start writer: {release}")
        raise failure
    if release is not None:
        raise JobError(f"Cursor managed start completed but failed to release its writer: {release}")
    try:
        registration = hs.get_harness_session(hub, "cursor", workspace)
    except StoreError as err:
        raise _fail(err) from None
    if registration is None:
        raise JobError("Cursor managed registration disappeared")
    return started, registration  # type: ignore[return-value]


def deliver_cursor_task(hub: Hub, request: dict, runner: CursorRunner | None = None) -> dict:
    """``deliver_cursor_task``: one headless turn resuming the registered chat, under the writer
    lease. ``request["session_id"]`` is the Hub work-session id and never a chat id."""
    def result(status: str, detail: str) -> dict:
        return {"harness": "cursor", "pid": None, "status": status, "detail": detail}

    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if not is_absolute(request["workspace"]):
        raise invalid("Cursor active-session delivery requires an absolute workspace")
    workspace = managed.canonical(request["workspace"])
    registration = hs.get_harness_session(hub, "cursor", workspace)
    if registration is None or registration["mode"] != "managed":
        return result("unavailable", "Cursor active session delivery requires an app-owned managed session. Register "
                      "one with hub_register_managed_harness_session. Task stays queued.")
    chat_id = persisted_cursor_chat_id(registration)
    if chat_id is None:
        return result("unavailable", "Cursor managed session has no persisted chat id yet; use Start managed so "
                      "stream-json can register one.")
    owner = f"cursor-worker:{request.get('message_id') or 'untracked'}"
    try:
        hs.acquire_harness_writer(hub, "cursor", workspace, owner)
    except StoreError as err:
        return result("queued", f"Cursor managed worker in workspace {workspace} is busy; task stays queued for "
                      f"retry: {err}")
    try:
        _pid, output = (runner or run_cursor_worker)(workspace, request["body"], chat_id, request.get("model"))
        if output.session_id is not None:
            # Persist a new chat id before the task counts as delivered, or the next delivery would
            # resume the old chat and split the session.
            try:
                hs.update_managed_harness_disk_session_id(hub, "cursor", workspace, output.session_id)
            except StoreError as err:
                raise WorkerFailed(f"failed to persist Cursor chat id: {err}") from None
    except WorkerFailed as err:
        next_state, answer = "queued", result("errored", f"Cursor worker failed: {err}")
    else:
        detail = ("Cursor worker completed successfully" if output.session_id is None
                  else f"Cursor worker completed successfully (session: {output.session_id})")
        next_state, answer = "ready", result("ok", detail)
    hs.release_harness_writer(hub, "cursor", workspace, owner, next_state)
    return answer


def start_gemini_managed_harness(hub: Hub, workspace: str, prompt: str,
                                 runner: AgyRunner | None = None) -> tuple[dict, dict]:
    """One headless ``agy`` turn with no ``--conversation``, then register the conversation id its
    stream reported (``agy`` never adopts a caller-chosen id)."""
    if not is_absolute(workspace):
        raise JobError("workspace must be an absolute path")
    workspace = managed.canonical(workspace)
    try:
        existing = hs.get_harness_session(hub, "gemini", workspace)
    except StoreError:
        existing = None
    if existing is not None and existing["managed_pid"] is not None:
        kill_managed_agy_process(existing["managed_pid"])
    try:
        pid, output = (runner or run_agy_worker)(workspace, prompt, None)
    except WorkerFailed as err:
        raise JobError(str(err)) from None
    conversation = output.session_id
    if conversation is None or not trim(conversation):
        raise JobError("agy started but reported no conversation id in its stream-json output; managed session "
                       "not registered")
    try:
        registration = hs.register_managed_harness_session_with_state(
            hub, "gemini", workspace, conversation, pid if pid is not None else os.getpid(), "ready")
    except StoreError as err:
        raise _fail(err) from None
    return ({"harness": "gemini", "pid": pid, "status": "started",
             "detail": f"Gemini managed session started (agy conversation {conversation})"}, registration)


def resolve_gemini_continuation_id(workspace: str, registration: dict | None, request_session_id: str | None,
                                   captured_id: str | None) -> str | None:
    """The conversation to resume: the captured id, the request's, the registered one, else the newest."""
    for candidate in (captured_id, request_session_id, None if registration is None else registration["disk_session_id"]):
        if candidate is not None and trim(candidate):
            return trim(candidate)
    return latest_gemini_session_id(workspace)


def hub_session_and_sender(hub: Hub, message_id: str | None) -> tuple[str, str] | None:
    """The work session a task message belongs to (``channel:session:<id>:...``) and its sender."""
    if message_id is None:
        return None
    try:
        message = messages.get_message(hub, message_id)
    except StoreError:
        return None
    if message is None or message["subject"] is None or not message["subject"].startswith("channel:session:"):
        return None
    session_id = message["subject"][len("channel:session:"):].split(":")[0]
    return (session_id, message["from_agent"]) if session_id else None


def record_gemini_worker_reply(hub: Hub, message_id: str | None, body: str) -> dict | None:
    """Post a worker's own output back into the originating work session as a ``gemini`` message.
    None when the body is empty or the task message names no session."""
    body = trim(body)
    if not body:
        return None
    found = hub_session_and_sender(hub, message_id)
    if found is None:
        return None
    session_id, recipient = found
    sent = messages.send_session_message(hub, "gemini", session_id, [recipient], body,
                                         f"channel:session:{session_id}:reply:{uuid.uuid4()}", None, None)
    return sent[0] if sent else None


def deliver_gemini_task(hub: Hub, request: dict, runner: AgyRunner | None = None) -> dict:
    """``relaunch_and_deliver_gemini_task``; ``request["session_id"]`` is tried as the conversation id,
    as in Rust."""
    def result(status: str, detail: str, pid: int | None = None) -> dict:
        return {"harness": "gemini", "pid": pid, "status": status, "detail": detail}

    if not trim(request["body"]):
        raise invalid("inject body must not be empty")
    if not is_absolute(request["workspace"]):
        raise invalid("Gemini active-session delivery requires an absolute workspace")
    workspace = managed.canonical(request["workspace"])
    registration = hs.get_harness_session(hub, "gemini", workspace)
    if registration is None:
        try:
            registration = hs.get_harness_session(hub, "agy", workspace)
        except StoreError:
            registration = None
    if registration is not None and registration["managed_pid"] is not None:
        if is_pid_running(registration["managed_pid"]):
            kill_managed_agy_process(registration["managed_pid"])
    conversation = resolve_gemini_continuation_id(workspace, registration, request.get("session_id"), None)
    if registration is None or registration["mode"] != "managed":
        return result("unavailable", "Gemini/Antigravity active session delivery requires an app-owned managed "
                      "session. Register one with hub_register_managed_harness_session. Task stays queued.")
    owner = f"gemini-worker:{request.get('message_id') or 'untracked'}"
    try:
        hs.acquire_harness_writer(hub, "gemini", workspace, owner)
    except StoreError as err:
        return result("queued", f"Gemini managed worker in workspace {workspace} is busy; task stays queued for "
                      f"retry: {err}")
    try:
        pid, output = (runner or run_agy_worker)(workspace, request["body"], conversation)
    except WorkerFailed as err:
        next_state, answer = "queued", result("errored", f"Gemini worker failed: {err}")
    else:
        new_pid = pid if pid is not None else os.getpid()
        final = output.session_id if output.session_id is not None else (conversation if conversation is not None else "general")
        try:
            hs.register_managed_harness_session(hub, "gemini", workspace, final, new_pid)
        except StoreError:
            pass  # `let _ =` in Rust
        try:
            record_gemini_worker_reply(hub, request.get("message_id"), "\n\n".join(output.assistant_texts))
        except StoreError:
            pass
        next_state = "ready"
        answer = result("ok", f"Gemini managed session relaunched and delivered successfully (conversation: {final})",
                        new_pid)
    try:
        hs.release_harness_writer(hub, "gemini", workspace, owner, next_state)
    except StoreError:
        pass
    return answer


NAMES = ("start_cursor_managed_harness", "deliver_cursor_task", "start_gemini_managed_harness",
         "deliver_gemini_task")
