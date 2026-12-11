"""Colab MCP server tests. No test rents a runtime or signs in."""

from __future__ import annotations

import json
import stat
import sys
import tomllib
from pathlib import Path

import limits
import pytest
import runner
import server

STUB = f"""#!{sys.executable}
import json, os, pathlib, sys
log = pathlib.Path(os.environ["STUB_LOG"])
script = ""
if "-f" in sys.argv:
    script = pathlib.Path(sys.argv[sys.argv.index("-f") + 1]).read_text()
with log.open("a") as handle:
    handle.write(json.dumps({{"args": sys.argv[1:], "stdin": sys.stdin.read(), "script": script}}) + "\\n")
print(os.environ.get("STUB_OUTPUT", "ok"))
"""


@pytest.fixture
def calls(tmp_path, monkeypatch):
    stub = tmp_path / "colab-stub"
    stub.write_text(STUB)
    stub.chmod(stub.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "calls.jsonl"
    monkeypatch.setenv("COLAB_MCP_CLI", str(stub))
    monkeypatch.setenv("STUB_LOG", str(log))
    monkeypatch.delenv("COLAB_MCP_AUTH", raising=False)
    return lambda: [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A throwaway git checkout standing in for the repository."""
    import subprocess

    repo = tmp_path / "repo"
    repo.mkdir()
    for relative in ("tool.py", "cards/anchor.json", "config/any.txt", "git/private/any.py", "pipeline/src/filter/any.py", "generation/benchmark/cast/anchors.json", "art/set-t2/x.png"):
        (repo / relative).parent.mkdir(parents=True, exist_ok=True)
        (repo / relative).write_text("x")
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    for relative in ("untracked.py", "generation/benchmark/keys/k.csv", "temp/colab/data.csv", "temp/colab/.env"):
        (repo / relative).parent.mkdir(parents=True, exist_ok=True)
        (repo / relative).write_text("x")
    (repo / "temp/colab/sneaky.csv").symlink_to(repo / "generation/benchmark/keys/k.csv")
    (tmp_path / "outside.py").write_text("x")
    monkeypatch.setattr(limits, "REPO", repo.resolve())
    monkeypatch.setattr(limits, "STAGING", repo.resolve() / "temp" / "colab")
    return repo


@pytest.mark.parametrize("path", ["tool.py", "temp/colab/data.csv", "cards/anchor.json"])
def test_tracked_and_staged_files_can_be_sent(checkout, calls, path):
    assert server.upload_file("s1", path, "content/f")["ok"]
    assert calls()[0]["args"][:4] == ["--auth", "oauth2", "upload", "-s"]


@pytest.mark.parametrize(
    "path",
    [
        "untracked.py",
        "config/any.txt",
        "git/private/any.py",
        "pipeline/src/filter/any.py",
        "generation/benchmark/cast/anchors.json",
        "generation/benchmark/keys/k.csv",
        "art/set-t2/x.png",
        "temp/colab/.env",
        "temp/colab/sneaky.csv",
        "../outside.py",
        "/etc/hostname",
    ],
)
def test_protected_secret_untracked_and_outside_files_are_never_sent(checkout, calls, path):
    for result in (server.upload_file("s1", path, "content/f"), server.run_file("s1", path), server.run_job(path)):
        assert result["ok"] is False
    assert calls() == []


def test_downloads_stay_in_the_staging_folder(checkout, calls):
    assert server.download_file("s1", "content/out", "tool.py", overwrite=True)["ok"] is False
    assert server.download_file("s1", "content/out", "temp/colab/data.csv")["ok"] is False
    assert calls() == []
    assert server.download_file("s1", "content/out", "temp/colab/new/out.bin")["ok"]


@pytest.mark.parametrize("accelerator", ["T4", "a100", "v6e1"])
def test_accelerators_need_an_explicit_spend_confirmation(calls, accelerator):
    assert "confirm_spend" in server.new_session("s1", accelerator)["error"]
    assert calls() == []
    assert server.new_session("s1", accelerator, confirm_spend=True)["ok"]


def test_unknown_accelerator_is_refused_instead_of_becoming_an_a100(calls):
    assert "Unknown accelerator" in server.new_session("s1", "T44", confirm_spend=True)["error"]
    assert calls() == []


def test_cpu_session_has_no_hardware_flags(calls):
    assert server.new_session("s1")["ok"]
    assert calls()[0]["args"] == ["--auth", "oauth2", "new", "-s", "s1"]


@pytest.mark.parametrize("name", ["--all", "-s", "a b", ""])
def test_option_like_session_names_are_refused(calls, name):
    assert server.stop_session(name)["ok"] is False
    assert calls() == []


@pytest.mark.parametrize("spec", ["-r", "--index-url=http://x", "git+https://x/y.git", "a b"])
def test_only_plain_package_names_are_installed(calls, spec):
    assert server.install_packages("s1", [spec])["ok"] is False
    assert calls() == []


def test_code_travels_in_a_file_and_stdin_stays_closed(calls):
    assert server.run_code("s1", "print(1)")["ok"]
    call = calls()[0]
    assert call["script"] == "print(1)"
    assert call["stdin"] == ""


def test_timed_out_job_releases_its_runtime(checkout, monkeypatch):
    seen = []

    def fake_run(args, timeout=0):
        seen.append(args)
        return {"ok": False, "timed_out": True} if args[0] == "run" else {"ok": True}

    monkeypatch.setattr(runner, "run", fake_run)
    result = server.run_job("tool.py")
    assert seen[1] == ["stop", "-s", result["session"]]


def test_sign_in_prompt_becomes_an_instruction_without_the_link(calls, monkeypatch):
    monkeypatch.setenv("STUB_OUTPUT", "visit https://example.invalid\nEnter the authorization code: ")
    result = server.list_sessions()
    assert result["error"] == "Not signed in to Google Colab."
    assert "example.invalid" not in json.dumps(result)


def test_real_cli_answers_version(monkeypatch):
    monkeypatch.delenv("COLAB_MCP_CLI", raising=False)
    assert "0.8.1" in server.health()["cli"]


def test_real_cli_without_a_sign_in_reports_it(tmp_path, monkeypatch):
    # Empty home and keyring so no token can be found; dead proxy so nothing leaves.
    monkeypatch.delenv("COLAB_MCP_CLI", raising=False)
    monkeypatch.delenv("COLAB_MCP_AUTH", raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PYTHON_KEYRING_BACKEND", "keyring.backends.null.Keyring")
    for variable in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
        monkeypatch.setenv(variable, "http://127.0.0.1:9")
    assert server.list_sessions()["error"] == "Not signed in to Google Colab."


def test_server_and_root_environment_pin_the_same_cli():
    here = Path(__file__).resolve().parents[1]

    def pin(path: Path, *keys: str) -> str | None:
        data = tomllib.loads(path.read_text())
        for key in keys:
            if key not in data:
                return None
            data = data[key]
        return next((d.split(";")[0].strip() for d in data if d.startswith("google-colab-cli")), None)

    server_pin = pin(here / "pyproject.toml", "project", "dependencies")
    assert server_pin is not None and server_pin.startswith("google-colab-cli==")
    # Rogue Play pinned the CLI in the repo root's dev group; Coding-Assistants has no such pin,
    # so the comparison only applies where a root pin exists.
    root_pin = pin(here.parents[1] / "pyproject.toml", "dependency-groups", "dev")
    if root_pin is None:
        pytest.skip("repo root pyproject.toml does not pin google-colab-cli")
    assert server_pin == root_pin
