"""Offline smoke tests for the ComfyUI MCP tools."""

import subprocess
from pathlib import Path
from zipfile import ZipFile

import server


def test_node_tools_use_real_cli(tmp_path):
    health = server.health()
    assert health["ok"], health
    node = tmp_path / "example-node"
    node.mkdir()
    subprocess.run(["git", "init", "-q", str(node)], check=True)
    created = server.init_node(str(node))
    assert created["ok"], created
    metadata = Path(created["path"])
    assert metadata == node / "pyproject.toml"
    assert not server.init_node(str(node))["ok"]
    validated = server.validate_node(str(node))
    assert validated["ok"], validated
    assert not server.pack_node(str(node))["ok"]

    (node / "local-only.txt").write_text("untracked", encoding="utf-8")
    subprocess.run(["git", "-C", str(node), "add", metadata.name], check=True)
    packed = server.pack_node(str(node))
    assert packed["ok"], packed
    with ZipFile(packed["path"]) as archive:
        assert archive.namelist() == [metadata.name]
    assert not server.pack_node(str(node))["ok"]


def test_build_commands_use_only_the_configured_workspace(tmp_path, monkeypatch):
    models = tmp_path / "models"
    models.mkdir()
    calls = []

    def run(*args, **kwargs):
        calls.append((args, kwargs))
        (tmp_path / "comfy-build.yaml").touch()
        return {"ok": True}

    monkeypatch.setattr(server, "_run", run)
    monkeypatch.delenv("ROGUE_PLAY_COMFY_BUILD_ROOT", raising=False)
    assert not server.init_build("example", "0.3.50")["ok"]
    monkeypatch.setenv("ROGUE_PLAY_COMFY_BUILD_ROOT", str(tmp_path))
    (models / "linked").symlink_to(tmp_path, target_is_directory=True)
    assert not server.init_build("example", "0.3.50")["ok"]
    assert not calls
    (models / "linked").unlink()

    initialized = server.init_build("example", "0.3.50")
    assert initialized["ok"], initialized
    assert Path(initialized["path"]) == tmp_path / "comfy-build.yaml"
    assert not server.init_build("example", "0.3.50")["ok"]
    assert server.validate_build()["ok"]
    fixed_args = (
        str(tmp_path),
        "--models-dir",
        str(models),
        "--custom-nodes-dir",
        str(tmp_path / "custom_nodes"),
    )
    assert [args for args, _ in calls] == [
        ("build", "init", *fixed_args, "--name=example", "--comfy-version=0.3.50"),
        ("build", "validate", *fixed_args),
    ]
