"""Headless Krita CLI export and directory batch export operations."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from runtime import error_response, ok_response, run_subprocess

from project_constants import MAX_OUTPUT_TAIL_CHARS, SUPPORTED_EXPORT_FORMATS
from discovery import (
    find_krita_binary,
    get_image_dimensions,
    is_locked_path,
    resolve_path,
    tail,
)


def export_image_impl(
    input_path: str,
    output_path: str,
    timeout_seconds: int = 120,
    allow_overwrite_locked: bool = False,
    *,
    find_binary: Callable[[], tuple[str | None, str]] = find_krita_binary,
) -> dict[str, Any]:
    src = resolve_path(input_path)
    dst = resolve_path(output_path)

    if not src.is_file():
        return error_response(f"Input file not found: {src}")
    if not allow_overwrite_locked and is_locked_path(dst):
        return error_response(
            f"Refusing to overwrite locked file '{dst.name}' (pass allow_overwrite_locked=True to override)."
        )

    ext = dst.suffix.lower()
    if ext not in SUPPORTED_EXPORT_FORMATS:
        return error_response(
            f"Unsupported output extension '{ext}'. Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}"
        )

    binary, _source = find_binary()
    if not binary:
        return error_response(
            "Krita binary not found. Set KRITA_BIN or place krita-*-x86_64.appimage in ~/Downloads/Apps/."
        )

    dst.parent.mkdir(parents=True, exist_ok=True)
    cmd = [binary, "--nosplash", "--export", "--export-filename", str(dst), str(src)]

    proc = run_subprocess(
        cmd,
        timeout=float(timeout_seconds),
        max_output_chars=MAX_OUTPUT_TAIL_CHARS,
    )
    if proc.get("timed_out"):
        return error_response(
            f"Krita export timed out after {timeout_seconds}s",
            command=cmd,
        )
    if "returncode" not in proc:
        return error_response(
            f"Failed to launch Krita: {proc.get('error', 'unknown error')}",
            command=cmd,
        )

    returncode = proc["returncode"]
    if returncode != 0 or not dst.is_file():
        return error_response(
            f"Krita export failed (exit code {returncode})",
            returncode=returncode,
            command=cmd,
            stdout=tail(proc.get("stdout")),
            stderr=tail(proc.get("stderr")),
        )

    dims = get_image_dimensions(dst)
    return ok_response(
        input_path=str(src),
        output_path=str(dst),
        returncode=returncode,
        file_size_bytes=dst.stat().st_size,
        width=dims[0] if dims else None,
        height=dims[1] if dims else None,
        stdout=tail(proc.get("stdout")),
        stderr=tail(proc.get("stderr")),
    )


def batch_export_impl(
    input_dir: str,
    output_dir: str,
    output_format: str = "png",
    recursive: bool = False,
    glob_pattern: str = "*.kra",
    prefer_zip_merged: bool = False,
    suffix: str = "",
    timeout_seconds: int = 120,
    allow_overwrite_locked: bool = False,
    *,
    merged_extractor: Callable[..., dict[str, Any]],
    cli_exporter: Callable[..., dict[str, Any]],
) -> dict[str, Any]:
    src_dir = resolve_path(input_dir)
    dst_dir = resolve_path(output_dir)

    if not src_dir.is_dir():
        return error_response(f"Input directory not found: {src_dir}")

    fmt = output_format.strip().lower().lstrip(".")
    ext = f".{fmt}"
    if ext not in SUPPORTED_EXPORT_FORMATS:
        return error_response(
            f"Unsupported output_format '{output_format}'. Supported: {', '.join(SUPPORTED_EXPORT_FORMATS)}"
        )

    iterator = src_dir.rglob(glob_pattern) if recursive else src_dir.glob(glob_pattern)
    files = sorted(p for p in iterator if p.is_file())

    dst_dir.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, Any]] = []
    succeeded = 0
    failed = 0

    for f in files:
        rel = f.relative_to(src_dir)
        out_name = f"{f.stem}{suffix}{ext}"
        out_file = dst_dir / rel.parent / out_name

        if prefer_zip_merged and ext == ".png" and f.suffix.lower() == ".kra":
            res = merged_extractor(
                kra_path=str(f),
                output_path=str(out_file),
                prefer_cli=False,
                allow_overwrite_locked=allow_overwrite_locked,
                timeout_seconds=timeout_seconds,
            )
        else:
            res = cli_exporter(
                input_path=str(f),
                output_path=str(out_file),
                timeout_seconds=timeout_seconds,
                allow_overwrite_locked=allow_overwrite_locked,
            )

        if res.get("ok"):
            succeeded += 1
        else:
            failed += 1
        results.append(
            {
                "input_path": str(f),
                "output_path": str(out_file),
                "ok": bool(res.get("ok")),
                "method": res.get("method", "krita_cli"),
                "error": res.get("error"),
                "file_size_bytes": res.get("file_size_bytes"),
            }
        )

    return {
        "ok": failed == 0,
        "input_dir": str(src_dir),
        "output_dir": str(dst_dir),
        "output_format": fmt,
        "glob_pattern": glob_pattern,
        "recursive": recursive,
        "total": len(files),
        "succeeded": succeeded,
        "failed": failed,
        "results": results,
    }
