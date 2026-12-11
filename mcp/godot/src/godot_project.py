"""Godot pure-Python project inspection and safe headless validation."""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any

from runtime import error_response

from project_constants import MAX_LIST_ITEMS
from toolchain import cap_text, find_godot_binary, resolve_path

_RES_PATH_RE = re.compile(r'"(res://[^"\s]+)"')
_EXT_RES_RE = re.compile(
    r'^\[ext_resource\s+[^\]]*path="(res://[^"]+)"[^\]]*\]', re.MULTILINE
)
_TSCN_NODE_RE = re.compile(
    r'^\[node\s+name="([^"]+)"(?:\s+type="([^"]+)")?(?:\s+parent="([^"]+)")?',
    re.MULTILINE,
)


def snapshot_import_files(project_dir: Path) -> dict[str, tuple[int, int]]:
    snap: dict[str, tuple[int, int]] = {}
    for root, dirs, files in os.walk(project_dir):
        dirs[:] = [d for d in dirs if d not in (".git", ".godot")]
        for fname in files:
            if fname.endswith(".import"):
                fpath = Path(root) / fname
                try:
                    st = fpath.stat()
                    rel = str(fpath.relative_to(project_dir))
                    snap[rel] = (st.st_mtime_ns, st.st_size)
                except OSError:
                    pass
    return snap


def parse_project_godot(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    section = ""
    config_version: int | None = None
    project_name: str | None = None
    main_scene: str | None = None
    features: list[str] = []
    autoloads: dict[str, str] = {}
    res_refs: list[str] = []

    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1].strip()
            continue
        if "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()

        if section == "" and key == "config_version":
            try:
                config_version = int(val)
            except ValueError:
                pass
        elif section == "application":
            if key == "config/name":
                project_name = val.strip('"')
            elif key == "run/main_scene":
                main_scene = val.strip('"')
            elif key == "config/features":
                features = re.findall(r'"([^"]+)"', val)
        elif section == "autoload":
            autoloads[key] = val.strip('"').lstrip("*")

        for m in _RES_PATH_RE.finditer(val):
            ref = m.group(1)
            if ref.startswith("*res://"):
                ref = ref[1:]
            res_refs.append(ref)

    return {
        "config_version": config_version,
        "project_name": project_name,
        "main_scene": main_scene,
        "features": features,
        "autoloads": autoloads,
        "res_refs": res_refs,
    }


def inspect_tscn_file(path: Path, project_dir: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8", errors="replace")
    nodes = _TSCN_NODE_RE.findall(text)
    root_name = nodes[0][0] if nodes else None
    root_type = nodes[0][1] if nodes else None
    ext_refs = _EXT_RES_RE.findall(text)
    all_refs = list(dict.fromkeys(ext_refs + _RES_PATH_RE.findall(text)))
    return {
        "file": str(path.relative_to(project_dir)),
        "root_name": root_name,
        "root_type": root_type,
        "node_count": len(nodes),
        "ext_resource_count": len(ext_refs),
        "res_refs": all_refs,
    }


def godot_inspect_project_impl(
    project_dir: str,
    include_addons: bool = False,
    max_files: int = 500,
) -> dict[str, Any]:
    """Inspect a Godot project purely in Python (project.godot, .tscn/.tres, broken refs)."""
    proj = resolve_path(project_dir)
    if not proj.is_dir():
        return error_response(f"Project directory not found: {proj}")
    proj_file = proj / "project.godot"
    if not proj_file.is_file():
        return error_response(f"project.godot not found in: {proj}")

    parsed_proj = parse_project_godot(proj_file)

    tscn_files: list[Path] = []
    tres_files: list[Path] = []
    skip_dirs = {".git", ".godot", ".import"}
    if not include_addons:
        skip_dirs.add("addons")

    for root, dirs, files in os.walk(proj):
        dirs[:] = sorted(d for d in dirs if d not in skip_dirs)
        for fname in sorted(files):
            if fname.endswith(".tscn"):
                tscn_files.append(Path(root) / fname)
            elif fname.endswith(".tres"):
                tres_files.append(Path(root) / fname)

    scanned_limit = max(1, max_files)
    scenes_summary: list[dict[str, Any]] = []
    broken_refs: list[dict[str, str]] = []
    total_refs_checked = 0

    def _check_refs(source_rel: str, refs: list[str]) -> None:
        nonlocal total_refs_checked
        for ref in refs:
            if not ref.startswith("res://"):
                continue
            rel_target = ref[len("res://") :]
            if not rel_target or rel_target.startswith(".godot/"):
                continue
            rel_target = rel_target.split("::", 1)[0]
            total_refs_checked += 1
            expected = proj / rel_target
            if not expected.exists():
                broken_refs.append(
                    {
                        "source_file": source_rel,
                        "res_path": ref,
                        "expected_file": str(expected),
                    }
                )

    _check_refs("project.godot", parsed_proj["res_refs"])
    for autoload_name, autoload_path in parsed_proj["autoloads"].items():
        if autoload_path.startswith("res://"):
            _check_refs(f"project.godot[autoload:{autoload_name}]", [autoload_path])

    for tscn in tscn_files[:scanned_limit]:
        info = inspect_tscn_file(tscn, proj)
        _check_refs(info["file"], info["res_refs"])
        scenes_summary.append(
            {
                "file": info["file"],
                "root_name": info["root_name"],
                "root_type": info["root_type"],
                "node_count": info["node_count"],
                "ext_resource_count": info["ext_resource_count"],
            }
        )

    for tres in tres_files[:scanned_limit]:
        text = tres.read_text(encoding="utf-8", errors="replace")
        refs = list(
            dict.fromkeys(_EXT_RES_RE.findall(text) + _RES_PATH_RE.findall(text))
        )
        _check_refs(str(tres.relative_to(proj)), refs)

    return {
        "ok": True,
        "project_dir": str(proj),
        "project_name": parsed_proj["project_name"],
        "config_version": parsed_proj["config_version"],
        "features": parsed_proj["features"],
        "main_scene": parsed_proj["main_scene"],
        "autoloads": parsed_proj["autoloads"],
        "scene_count": len(tscn_files),
        "resource_count": len(tres_files),
        "scenes": scenes_summary[:MAX_LIST_ITEMS],
        "scenes_truncated": len(scenes_summary) > MAX_LIST_ITEMS,
        "total_references_checked": total_refs_checked,
        "broken_reference_count": len(broken_refs),
        "broken_references": broken_refs[:MAX_LIST_ITEMS],
        "broken_references_truncated": len(broken_refs) > MAX_LIST_ITEMS,
    }


def godot_headless_check_impl(
    project_dir: str,
    script_path: str | None = None,
    timeout: int = 30,
    check_imports: bool = True,
) -> dict[str, Any]:
    """Run Godot --headless --check-only validation safely without --import."""
    proj = resolve_path(project_dir)
    if not proj.is_dir() or not (proj / "project.godot").is_file():
        return error_response(
            f"Valid Godot project (with project.godot) not found at: {proj}"
        )

    godot_bin = find_godot_binary()
    if not godot_bin:
        return error_response(
            "Godot binary not found (checked GODOT_BIN, GODOT, ~/Downloads/Apps/Godot_v*-stable_linux.x86_64, PATH)."
        )

    cmd = [godot_bin, "--headless", "--path", str(proj)]
    if script_path:
        if script_path.startswith("res://"):
            cmd.extend(["--script", script_path])
        else:
            sp = resolve_path(script_path)
            if not sp.is_file():
                return error_response(f"Script file not found: {sp}")
            cmd.extend(["--script", str(sp)])
    cmd.extend(["--check-only", "--quit"])

    before_imports = snapshot_import_files(proj) if check_imports else {}

    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
        timed_out = False
        returncode = proc.returncode
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        returncode = -1
        stdout = (
            exc.stdout.decode("utf-8", errors="replace")
            if isinstance(exc.stdout, bytes)
            else (exc.stdout or "")
        )
        stderr = (
            exc.stderr.decode("utf-8", errors="replace")
            if isinstance(exc.stderr, bytes)
            else (exc.stderr or "")
        )
    except OSError as exc:
        return error_response(f"Failed to execute Godot: {exc}", godot_binary=godot_bin)

    dirty_imports: list[str] = []
    if check_imports:
        after_imports = snapshot_import_files(proj)
        for rel, meta in after_imports.items():
            if before_imports.get(rel) != meta:
                dirty_imports.append(rel)

    combined_lines = (stdout + "\n" + stderr).splitlines()
    errors = [
        ln.strip()
        for ln in combined_lines
        if "ERROR:" in ln or "SCRIPT ERROR:" in ln or "Parse Error:" in ln
    ]
    warnings = [ln.strip() for ln in combined_lines if "WARNING:" in ln]

    ok = (not timed_out) and (returncode == 0) and (len(errors) == 0)
    result: dict[str, Any] = {
        "ok": ok,
        "godot_binary": godot_bin,
        "command": cmd,
        "returncode": returncode,
        "timed_out": timed_out,
        "error_count": len(errors),
        "errors": errors[:50],
        "warning_count": len(warnings),
        "warnings": warnings[:50],
        "dirty_import_files": dirty_imports[:50],
        "stdout": cap_text(stdout),
        "stderr": cap_text(stderr),
    }
    if not ok:
        if timed_out:
            result["error"] = f"Godot headless check timed out after {timeout}s."
        elif errors:
            result["error"] = errors[0]
        else:
            result["error"] = f"Godot exited with code {returncode}."
    return result
