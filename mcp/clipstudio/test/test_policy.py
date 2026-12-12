"""Path policy, hashing and token cases ported from the Rust unit tests.

These need a hook between polls or a fake clock, so they call the modules
directly instead of going through a server process.
"""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import pytest

import files
from checked_file import CheckedFile
from policy import Config, PolicyError, Tokens, load_config
from server import ClipStudio


@pytest.fixture
def config(tmp_path: Path) -> Config:
    for name in ("input", "working", "exports"):
        (tmp_path / name).mkdir()
    (tmp_path / "config.json").write_text(
        '{"input":"%s","working":"%s","exports":"%s","commands":["document.save_as_dialog"]}'
        % (tmp_path / "input", tmp_path / "working", tmp_path / "exports"),
        encoding="utf-8",
    )
    return load_config(str(tmp_path / "config.json"))


def _poll_hook(on_poll: int, action):  # noqa: ANN001, ANN202
    polls = [0]

    def hook() -> None:
        polls[0] += 1
        if polls[0] == on_poll:
            action()

    return hook


def test_missing_output_can_appear_as_a_regular_file(config: Config) -> None:
    path = config.exports / "new.png"
    hook = _poll_hook(1, lambda: path.write_bytes(b"safe output"))
    result = files.wait_for_file(config, {"path": str(path), "timeout_ms": 500}, hook)
    assert result["stable"] is True
    assert result["sha256"] == hashlib.sha256(b"safe output").hexdigest()


def test_hard_link_created_after_initial_validation_is_rejected(config: Config, tmp_path: Path) -> None:
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"private")
    path = config.exports / "new.png"
    hook = _poll_hook(2, lambda: os.link(outside, path))
    with pytest.raises(PolicyError, match="hard link"):
        files.wait_for_file(config, {"path": str(path)}, hook)


def test_symlink_created_after_initial_validation_is_rejected(config: Config, tmp_path: Path) -> None:
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"private")
    path = config.exports / "new.png"
    hook = _poll_hook(2, lambda: os.symlink(outside, path))
    with pytest.raises(PolicyError, match="reparse"):
        files.wait_for_file(config, {"path": str(path)}, hook)


def test_parent_replaced_by_a_symlink_while_waiting_is_rejected(config: Config, tmp_path: Path) -> None:
    parent = config.exports / "pending"
    parent.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "page.png").write_bytes(b"private")

    def swap() -> None:
        parent.rmdir()
        os.symlink(outside, parent)

    with pytest.raises(PolicyError, match="reparse"):
        files.wait_for_file(config, {"path": str(parent / "page.png")}, _poll_hook(2, swap))


def test_replacing_an_open_file_cannot_redirect_the_hash_read(config: Config, tmp_path: Path) -> None:
    path = config.exports / "page.png"
    path.write_bytes(b"safe")
    kind, resolved, opened = CheckedFile.open(config, str(path), True)
    with opened:
        sample = files._sample(opened)
        outside = tmp_path / "outside.png"
        outside.write_bytes(b"private")
        path.unlink()
        os.symlink(outside, path)
        with pytest.raises(PolicyError):
            files._info_json(config, str(path), True, kind, resolved, opened, sample)
        assert os.read(opened.fd, 100) == b"safe"


def test_file_modified_after_the_stability_sample_is_rejected(config: Config) -> None:
    path = config.exports / "page.png"
    path.write_bytes(b"safe")
    kind, resolved, opened = CheckedFile.open(config, str(path), True)
    with opened:
        sample = files._sample(opened)
        os.utime(path, ns=(sample[1], sample[1] + 10_000_000))
        with pytest.raises(PolicyError, match="changed before hashing"):
            files._info_json(config, str(path), True, kind, resolved, opened, sample)


def test_hard_link_added_after_opening_is_rejected(config: Config, tmp_path: Path) -> None:
    path = config.exports / "page.png"
    path.write_bytes(b"safe")
    kind, resolved, opened = CheckedFile.open(config, str(path), True)
    with opened:
        sample = files._sample(opened)
        os.link(path, tmp_path / "another-link.png")
        with pytest.raises(PolicyError):
            files._info_json(config, str(path), True, kind, resolved, opened, sample)


def test_stability_sample_keeps_subsecond_mtime(config: Config) -> None:
    path = config.exports / "out.png"
    path.write_bytes(b"same-length")
    base = 1_700_000_000 * 1_000_000_000
    os.utime(path, ns=(base, base))
    kind, resolved, opened = CheckedFile.open(config, str(path), True)
    with opened:
        first = files._sample(opened)
        os.utime(path, ns=(base, base + 10_000_000))
        second = files._sample(opened)
    assert first[0] == second[0] and first[1] // 10**9 == second[1] // 10**9
    assert first != second


def test_tokens_expire_after_45_seconds() -> None:
    now = [100.0]
    tokens = Tokens(clock=lambda: now[0])
    token = tokens.issue("csp_click", {"x": 1})
    now[0] += 46
    with pytest.raises(PolicyError, match="expired"):
        tokens.take(token, "csp_click", {"x": 1})
    with pytest.raises(PolicyError, match="was not issued"):
        tokens.take(token, "csp_click", {"x": 1})


def test_unrecognised_name_is_a_tool_error_not_a_crash() -> None:
    assert ClipStudio(None).call("csp_nope", {}) == ("unknown tool csp_nope", True)
