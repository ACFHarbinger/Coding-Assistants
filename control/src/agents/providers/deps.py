"""Everything a provider adapter reaches outside itself, in one injectable object.

Every quota, health and spend reader takes a ``Deps``: the environment (``HOME`` and the
harness home variables), HTTP, child processes, the credential lookup, ``PATH`` lookup, the
clock and the CA data root. ``Deps.live()`` is the real wiring the routes use;
``Deps.offline(home)`` refuses every HTTP call and process and reads nothing outside
``home``, so tests can never reach a provider or the real home directory.

Credentials: Rust's ``hub::secret::resolve`` asks the keyring first, then the environment.
The keyring belongs to lane P10, so ``Deps.live()`` reads the environment only until P10
supplies a lookup (pass it as ``secret``).
"""

from __future__ import annotations

import os
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path

from src.agents import paths
from src.agents.providers import values
from src.agents.store.text import trim


class TransportError(Exception):
    """The request never got an HTTP status (connect, TLS, timeout)."""


@dataclass(frozen=True)
class HttpRequest:
    method: str
    url: str
    headers: Mapping[str, str]
    body: bytes | None = None
    timeout: float = 10.0
    # reqwest's default policy (Claude, Grok): follow up to 10 redirects, dropping credentials
    # when the origin changes. False is ``Policy::none()``: a 3xx comes back as the response.
    follow_redirects: bool = False


@dataclass(frozen=True)
class HttpResponse:
    status: int
    body: bytes = b""

    @property
    def ok(self) -> bool:
        return 200 <= self.status < 300

    def json(self) -> object:
        return values.loads_bytes(self.body)

    def text(self) -> str:
        return self.body.decode("utf-8", errors="replace")


@dataclass(frozen=True)
class Ran:
    """What a child process wrote: stdout lines (newlines removed), stderr, exit code."""

    lines: list[str]
    returncode: int | None = None
    stderr: str = ""
    timed_out: bool = False


Transport = Callable[[HttpRequest], HttpResponse]
# run(argv, *, cwd, stdin_lines, timeout, max_lines, stop, capture_stderr) -> Ran;
# raises OSError when the program cannot be started.
Runner = Callable[..., Ran]


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: ANN002, ANN003
        return None  # a 3xx comes back as its own status, as reqwest with Policy::none()


MAX_REDIRECTS = 10  # reqwest's Policy::default() is Policy::limited(10)
# reqwest's remove_sensitive_headers, as urllib stores names (str.capitalize()).
_SENSITIVE = ("Authorization", "Cookie", "Cookie2", "Proxy-authorization", "Www-authenticate")


def _origin(url: str) -> tuple[str, str | None, int | None]:
    parts = urllib.parse.urlsplit(url)
    default = {"http": 80, "https": 443}.get(parts.scheme)
    return parts.scheme, parts.hostname, parts.port if parts.port is not None else default


class _FollowRedirect(urllib.request.HTTPRedirectHandler):
    """reqwest's default redirect policy: at most 10 hops (the 11th is an error), and the
    credential headers are dropped when scheme, host or port changes."""

    max_repeats = max_redirections = 1000  # urllib's own loop guard; the hop count below rules

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, ANN201
        hops = getattr(req, "ca_redirect_hops", 0) + 1
        if hops > MAX_REDIRECTS:
            fp.close()
            raise TransportError(f"error following redirect for url ({newurl})")  # reqwest Display
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is None:
            return None
        new.ca_redirect_hops = hops
        if _origin(req.full_url) != _origin(new.full_url):
            for name in _SENSITIVE:
                new.remove_header(name)
        return new


def http_transport(request: HttpRequest) -> HttpResponse:
    """The real transport: urllib; redirects are not followed unless the request asks."""
    opener = urllib.request.build_opener(_FollowRedirect() if request.follow_redirects else _NoRedirect())
    req = urllib.request.Request(request.url, data=request.body, method=request.method,
                                 headers=dict(request.headers))
    try:
        with opener.open(req, timeout=request.timeout) as response:
            return HttpResponse(response.status, response.read())
    except urllib.error.HTTPError as err:
        try:
            body = err.read()
        except OSError:
            body = b""
        finally:
            err.close()
        return HttpResponse(err.code, body)
    except (urllib.error.URLError, OSError, ValueError) as err:
        reason = getattr(err, "reason", err)
        raise TransportError(str(reason)) from err


def process_runner(argv: Sequence[str], *, cwd: str | Path | None = None,
                   stdin_lines: Sequence[str] | None = None, timeout: float | None = None,
                   max_lines: int = 200, stop: Callable[[str], bool] | None = None,
                   capture_stderr: bool = False) -> Ran:
    """The real runner. Reads stdout lines until EOF, ``max_lines``, ``stop(line)`` or the
    timeout, then kills the child. ``stdin_lines`` are written and stdin is left open (the
    Codex app-server answers only while it is); without them stdin is ``/dev/null``. A child
    that closes stdin before the lines are written raises ``BrokenPipeError``."""
    proc = subprocess.Popen(
        list(argv), cwd=cwd, text=True, encoding="utf-8", errors="replace",
        stdin=subprocess.PIPE if stdin_lines is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE if capture_stderr else subprocess.DEVNULL)
    lines: list[str] = []
    errors: list[str] = []

    def read() -> None:
        assert proc.stdout is not None
        for line in proc.stdout:
            line = line.rstrip("\n")
            lines.append(line)
            if len(lines) >= max_lines or (stop is not None and stop(line)):
                break

    def read_err() -> None:
        assert proc.stderr is not None
        errors.append(proc.stderr.read())

    try:
        if stdin_lines is not None:
            assert proc.stdin is not None
            for line in stdin_lines:
                proc.stdin.write(line + "\n")
            proc.stdin.flush()
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        err_reader = threading.Thread(target=read_err, daemon=True) if capture_stderr else None
        if err_reader is not None:
            err_reader.start()
        reader.join(timeout)
        timed_out = reader.is_alive()
        returncode = None
        if not timed_out and stop is None and len(lines) < max_lines:
            try:
                returncode = proc.wait(timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
        if err_reader is not None and not timed_out:
            err_reader.join(1.0)
        return Ran(list(lines), returncode, "".join(errors), timed_out)
    finally:
        if proc.poll() is None:
            proc.kill()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            pass
        for stream in (proc.stdin, proc.stdout, proc.stderr):
            if stream is not None:
                try:
                    stream.close()
                except OSError:
                    pass


def _refuse_http(request: HttpRequest) -> HttpResponse:
    raise TransportError(f"offline: no HTTP call to {request.url}")


def _refuse_run(argv: Sequence[str], **_kwargs: object) -> Ran:
    raise FileNotFoundError(2, "No such file or directory", str(argv[0]) if argv else "")


def _metered_from_settings() -> bool:
    """``orchestration.allow_metered_quota_probes``; a missing or bad file gives the default."""
    from src.agents.settings import SettingsStore

    return SettingsStore.open().effective().orchestration.allow_metered_quota_probes


@dataclass(frozen=True)
class Deps:
    env: Mapping[str, str]
    transport: Transport
    run: Runner
    secret: Callable[[str], str | None]
    which: Callable[[str], Path | None]
    clock: Callable[[], float] = time.time
    data_root: Callable[[], Path] = paths.data_root
    allow_metered: Callable[[], bool] = _metered_from_settings
    extra: Mapping[str, object] = field(default_factory=dict)

    # -- the real and the offline wiring ------------------------------------------------

    @classmethod
    def live(cls, secret: Callable[[str], str | None] | None = None) -> Deps:
        env = dict(os.environ)
        return cls(env=env, transport=http_transport, run=process_runner,
                   secret=secret or env_secret(env), which=path_which(env))

    @classmethod
    def offline(cls, home: Path, env: Mapping[str, str] | None = None, **changes: object) -> Deps:
        """No network, no processes, no keyring; ``HOME`` is ``home``, ``PATH`` is empty."""
        merged = {"HOME": str(home), "PATH": ""}
        merged.update(env or {})
        base = cls(env=merged, transport=_refuse_http, run=_refuse_run,
                   secret=env_secret(merged), which=path_which(merged),
                   data_root=lambda: home / "ca-data", allow_metered=lambda: True)
        return replace(base, **changes) if changes else base

    def with_(self, **changes: object) -> Deps:
        return replace(self, **changes)

    # -- reads --------------------------------------------------------------------------

    def var(self, name: str) -> str | None:
        return self.env.get(name)

    def home(self) -> Path:
        """``std::env::var("HOME").unwrap_or(".")``."""
        return Path(self.env.get("HOME", "."))

    def dir_var(self, name: str, default: Path) -> Path:
        """``$NAME`` (trimmed) when set and not blank, else ``default``."""
        raw = self.env.get(name)
        if raw is not None and trim(raw):
            return Path(trim(raw))
        return default

    def xdg_config(self) -> Path:
        """``$XDG_CONFIG_HOME`` (as set, even blank), else ``$HOME/.config``."""
        raw = self.env.get("XDG_CONFIG_HOME")
        return Path(raw) if raw is not None else Path(f"{self.env.get('HOME', '.')}/.config")

    def now(self) -> int:
        return int(self.clock())


def env_secret(env: Mapping[str, str]) -> Callable[[str], str | None]:
    """The environment half of ``hub::secret::resolve``: a non-empty variable."""

    def lookup(name: str) -> str | None:
        value = env.get(name)
        return value if value else None

    return lookup


def path_which(env: Mapping[str, str]) -> Callable[[str], Path | None]:
    """``resolve_binary``: the first ``PATH`` entry holding a regular file of that name.

    Rust also looks beside its own executable; CA control is a Python process, so only
    ``PATH`` is searched. Like Rust, the execute bit is not checked.
    """

    def which(name: str) -> Path | None:
        for entry in env.get("PATH", "").split(os.pathsep):
            if not entry:
                continue
            candidate = Path(entry) / name
            if candidate.is_file():
                return candidate
        return None

    return which
