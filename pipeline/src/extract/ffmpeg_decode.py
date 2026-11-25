"""FFmpeg subprocess decode, stream probing, 4-signal LGPL IVTC pre-gate, and zscale color conversion.

Design constraints from Round 1 synthesis:
- Subprocess ``ffmpeg`` / ``ffprobe`` only (no PyAV/OpenCV install required).
- Drain ``stderr`` to a temp file rather than a small pipe to avoid deadlocks.
- Color conversion uses the verified planar-RGB ``zscale`` chain
  (``zscale=...:matrix=gbr:range=full:dither=error_diffusion,format=gbrp,format=rgb24``)
  for 8-bit PNGs compatible with ``pipeline.src.datasets.import_folder._png_gray``,
  with automatic ``scale`` fallback if ``zscale`` is not built into the host binary.
- IVTC is strictly LGPL (``fieldmatch`` + ``bwdif`` + ``decimate`` — never GPL
  ``pullup`` / ``yadif``) and is ONLY enabled after the 4-signal cadence pre-gate
  confirms CFR hard 3:2 telecine. Clean progressive 23.976p/24p/25p/30p is bypassed,
  and VFR/hybrid sources pass through with ``-fps_mode passthrough``.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .image_ops import RgbFrame


class DecodeError(RuntimeError):
    """Raised when ``ffprobe`` or ``ffmpeg`` is missing or fails."""


@dataclass(frozen=True)
class VideoProbe:
    path: Path
    width: int
    height: int
    r_frame_rate: float
    avg_frame_rate: float
    duration: float | None
    pix_fmt: str
    color_space: str
    color_range: str
    field_order: str
    repeat_pict_ratio: float
    interlaced_frame_ratio: float
    tff_ratio: float
    nb_frames: int | None
    codec_name: str | None = None
    profile: str | None = None
    bit_depth: int | None = None


@dataclass(frozen=True)
class CadenceDecision:
    """Result of the 4-signal IVTC cadence pre-gate."""

    mode: str  # "bypass" | "ivtc_lgpl" | "vfr_passthrough"
    filter_chain: str | None
    fps_mode: str  # "passthrough" | "vfr"
    reason: str
    vfr_score: float | None = None
    idet_interlaced_ratio: float | None = None
    field_order: str = "tff"


@dataclass(frozen=True)
class DecodedFrameMeta:
    index: int
    t_start: float
    t_end: float
    png_path: Path
    analysis_frame: RgbFrame


_SHOWINFO_PTS_RE = re.compile(r"pts_time:([0-9eE.+-]+)")
_VFRDET_RE = re.compile(
    r"VFR:([0-9.]+)(?:.*?min:\s*(\d+)\s+max:\s*(\d+))?"
)
_IDET_MULTI_RE = re.compile(
    r"Multi frame detection:\s*TFF:\s*(\d+)\s+BFF:\s*(\d+)\s+Progressive:\s*(\d+)\s+Undetermined:\s*(\d+)"
)


def _require_bin(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise DecodeError(f"{name!r} binary not found on PATH")
    return found


def _parse_rate(raw: str | None) -> float:
    if not raw or raw == "0/0":
        return 0.0
    if "/" in raw:
        num, den = raw.split("/", 1)
        try:
            d = float(den)
            return float(num) / d if d != 0.0 else 0.0
        except ValueError:
            return 0.0
    try:
        return float(raw)
    except ValueError:
        return 0.0


def _run_capture_stderr(cmd: list[str], *, check: bool = True) -> tuple[int, bytes, str]:
    """Run subprocess while draining stderr to a temp file to avoid pipe deadlocks."""
    with tempfile.NamedTemporaryFile(mode="w+b", prefix="rp_ff_", suffix=".log") as errf:
        proc = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=errf, check=False)
        errf.seek(0)
        stderr_text = errf.read().decode("utf-8", errors="replace")
    if check and proc.returncode != 0:
        tail = "\n".join(stderr_text.splitlines()[-12:])
        raise DecodeError(f"command failed ({proc.returncode}): {' '.join(cmd[:6])}\n{tail}")
    return proc.returncode, proc.stdout, stderr_text


def ffmpeg_has_filter(filter_name: str, *, ffmpeg_bin: str | None = None) -> bool:
    """Return True if the host ffmpeg binary advertises ``filter_name``."""
    binary = ffmpeg_bin or _require_bin("ffmpeg")
    rc, stdout, _ = _run_capture_stderr([binary, "-hide_banner", "-filters"], check=False)
    if rc != 0:
        return False
    text = stdout.decode("utf-8", errors="replace")
    pattern = re.compile(rf"\s{re.escape(filter_name)}\s")
    return bool(pattern.search(text))


def probe_video(video_path: Path | str, *, sample_frames: int = 24) -> VideoProbe:
    """Inspect stream metadata and a short window of frame flags via ``ffprobe``."""
    path = Path(video_path)
    if not path.is_file():
        raise DecodeError(f"video not found: {path}")
    ffprobe = _require_bin("ffprobe")
    rc, stdout, _ = _run_capture_stderr(
        [
            ffprobe,
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            (
                "stream=width,height,r_frame_rate,avg_frame_rate,pix_fmt,"
                "codec_name,profile,bits_per_raw_sample,"
                "color_space,color_range,field_order,nb_frames,duration:"
                "format=duration"
            ),
            "-of",
            "json",
            str(path),
        ]
    )
    _ = rc
    data = json.loads(stdout.decode("utf-8", errors="replace"))
    streams = data.get("streams") or []
    if not streams:
        raise DecodeError(f"no video stream in {path}")
    st = streams[0]
    fmt = data.get("format") or {}

    width = int(st.get("width") or 0)
    height = int(st.get("height") or 0)
    if width < 1 or height < 1:
        raise DecodeError(f"invalid video dimensions in {path}: {width}x{height}")
    r_fps = _parse_rate(st.get("r_frame_rate"))
    avg_fps = _parse_rate(st.get("avg_frame_rate"))
    dur_raw = st.get("duration") or fmt.get("duration")
    try:
        duration = float(dur_raw) if dur_raw is not None else None
    except (TypeError, ValueError):
        duration = None
    try:
        nb_frames = int(st["nb_frames"]) if st.get("nb_frames") not in (None, "N/A") else None
    except (TypeError, ValueError):
        nb_frames = None

    # Sample first N frames for repeat_pict and interlaced_frame flags.
    repeat_ratio = 0.0
    interlaced_ratio = 0.0
    tff_ratio = 0.5
    if sample_frames > 0:
        rc2, stdout2, _ = _run_capture_stderr(
            [
                ffprobe,
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-read_intervals",
                f"%+#{sample_frames}",
                "-show_entries",
                "frame=repeat_pict,interlaced_frame,top_field_first",
                "-of",
                "json",
                str(path),
            ],
            check=False,
        )
        if rc2 == 0 and stdout2:
            try:
                frames = json.loads(stdout2.decode("utf-8", errors="replace")).get("frames") or []
            except json.JSONDecodeError:
                frames = []
            if frames:
                n = len(frames)
                repeat_ratio = sum(1 for f in frames if int(f.get("repeat_pict") or 0) > 0) / n
                interlaced = [f for f in frames if int(f.get("interlaced_frame") or 0) > 0]
                interlaced_ratio = len(interlaced) / n
                if interlaced:
                    tff_ratio = (
                        sum(1 for f in interlaced if int(f.get("top_field_first") or 0) > 0)
                        / len(interlaced)
                    )

    pix_fmt = str(st.get("pix_fmt") or "yuv420p")
    return VideoProbe(
        path=path,
        width=width,
        height=height,
        r_frame_rate=r_fps,
        avg_frame_rate=avg_fps,
        duration=duration,
        pix_fmt=str(st.get("pix_fmt") or "yuv420p"),
        color_space=str(st.get("color_space") or "unknown"),
        color_range=str(st.get("color_range") or "unknown"),
        field_order=str(st.get("field_order") or "progressive"),
        repeat_pict_ratio=repeat_ratio,
        interlaced_frame_ratio=interlaced_ratio,
        tff_ratio=tff_ratio,
        nb_frames=nb_frames,
        codec_name=str(st["codec_name"]) if st.get("codec_name") else None,
        profile=str(st["profile"]) if st.get("profile") else None,
        bit_depth=_bit_depth(st.get("bits_per_raw_sample"), pix_fmt),
    )


def _bit_depth(raw: object, pix_fmt: str) -> int | None:
    """Bit depth from ffprobe ``bits_per_raw_sample``, else from the pix_fmt name."""
    try:
        if raw not in (None, "N/A", ""):
            return int(str(raw))
    except ValueError:
        pass
    m = re.search(r"(?:p|le|be|^)(9|10|12|14|16)(?:le|be)?$", pix_fmt.lower())
    if m:
        return int(m.group(1))
    return 8 if pix_fmt else None


def decide_cadence_from_signals(
    probe: VideoProbe,
    *,
    vfr_score: float | None = None,
    idet_counts: tuple[int, int, int, int] | None = None,
) -> CadenceDecision:
    """Pure 4-signal IVTC cadence pre-gate (unit-testable without running ffmpeg).

    Signals:
      1. ``probe`` frame rates, ``field_order``, ``repeat_pict_ratio``
      2. ``vfr_score`` from ``vfrdet`` (0.0 = CFR, > 0.15 = VFR/hybrid)
      3. ``idet_counts`` = ``(tff, bff, progressive, undetermined)`` from ``idet``
      4. Policy gate: bypass clean progressive; VFR passthrough on hybrid/VFR;
         LGPL ``fieldmatch+bwdif+decimate`` only on confirmed CFR hard 3:2 telecine.
    """
    fps = probe.avg_frame_rate or probe.r_frame_rate or 24.0
    rate_mismatch = (
        probe.r_frame_rate > 0
        and probe.avg_frame_rate > 0
        and abs(probe.r_frame_rate - probe.avg_frame_rate) / max(probe.r_frame_rate, 1.0) > 0.08
    )

    # Signal 1a: soft telecine (repeat_pict flags on 23.976/29.97 stream) -> bypass
    if probe.repeat_pict_ratio >= 0.15:
        return CadenceDecision(
            mode="vfr_passthrough",
            filter_chain=None,
            fps_mode="passthrough",
            reason=f"soft telecine detected (repeat_pict_ratio={probe.repeat_pict_ratio:.2f}); passthrough",
            vfr_score=vfr_score,
        )

    # Signal 2: VFR / hybrid stream -> never force CFR decimation
    if (vfr_score is not None and vfr_score > 0.15) or rate_mismatch:
        return CadenceDecision(
            mode="vfr_passthrough",
            filter_chain=None,
            fps_mode="passthrough",
            reason=(
                f"VFR/hybrid cadence (vfr_score={vfr_score}, r_fps={probe.r_frame_rate:.3f}, "
                f"avg_fps={probe.avg_frame_rate:.3f}); passthrough"
            ),
            vfr_score=vfr_score,
        )

    # Signal 3: idet interlaced ratio & field dominance
    idet_interlaced_ratio: float | None = None
    field_order = "bff" if probe.field_order.lower() in ("bb", "bt", "bff") else "tff"
    if idet_counts is not None:
        tff, bff, prog, _undet = idet_counts
        decided = tff + bff + prog
        if decided > 0:
            idet_interlaced_ratio = (tff + bff) / decided
            if bff > tff:
                field_order = "bff"
            elif tff > bff:
                field_order = "tff"
    elif probe.tff_ratio < 0.5:
        field_order = "bff"

    # Hard 3:2 telecine lives around 29.97/30 fps (~29.0..30.5) with substantial combing.
    is_ntsc_30 = 28.5 <= fps <= 30.6
    combed = (
        (idet_interlaced_ratio is not None and idet_interlaced_ratio >= 0.25)
        or (idet_interlaced_ratio is None and probe.interlaced_frame_ratio >= 0.25)
    )
    if is_ntsc_30 and combed:
        chain = (
            f"fieldmatch=order={field_order}:combmatch=full,"
            "bwdif=mode=0:deint=interlaced,"
            "decimate"
        )
        return CadenceDecision(
            mode="ivtc_lgpl",
            filter_chain=chain,
            fps_mode="passthrough",
            reason=(
                f"confirmed CFR ~30fps hard telecine ({field_order}, "
                f"idet_interlaced={idet_interlaced_ratio})"
            ),
            vfr_score=vfr_score,
            idet_interlaced_ratio=idet_interlaced_ratio,
            field_order=field_order,
        )

    return CadenceDecision(
        mode="bypass",
        filter_chain=None,
        fps_mode="passthrough",
        reason=f"progressive CFR stream ({fps:.3f} fps, field_order={probe.field_order}); IVTC bypassed",
        vfr_score=vfr_score,
        idet_interlaced_ratio=idet_interlaced_ratio,
        field_order=field_order,
    )


def detect_cadence(
    video_path: Path | str,
    probe: VideoProbe | None = None,
    *,
    probe_seconds: float = 4.0,
) -> CadenceDecision:
    """Run the 4-signal IVTC cadence pre-gate (ffprobe -> vfrdet -> idet -> policy)."""
    vp = probe or probe_video(video_path)
    fps = vp.avg_frame_rate or vp.r_frame_rate or 24.0

    # Fast path: clean progressive 23.976/24/25p without interlaced flags skips idet pass
    # unless rate mismatch indicates VFR.
    ffmpeg = _require_bin("ffmpeg")
    vf = "vfrdet,idet"
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-t",
        f"{probe_seconds:.2f}",
        "-i",
        str(vp.path),
        "-vf",
        vf,
        "-an",
        "-f",
        "null",
        "-",
    ]
    rc, _, stderr_text = _run_capture_stderr(cmd, check=False)
    vfr_score: float | None = None
    idet_counts: tuple[int, int, int, int] | None = None
    if rc == 0:
        m_vfr = _VFRDET_RE.search(stderr_text)
        if m_vfr:
            try:
                raw_vfr = float(m_vfr.group(1))
                # Matroska (1 ms ticks) rounds 23.976/24 fps to alternating 41/42 ms
                # frame deltas, making vfrdet report VFR ~0.33 on clean CFR MKVs.
                # Treat <= 2-tick (<= 6%) delta spread as container rounding jitter, not VFR.
                min_d = int(m_vfr.group(2)) if m_vfr.group(2) else None
                max_d = int(m_vfr.group(3)) if m_vfr.group(3) else None
                if (
                    min_d is not None
                    and max_d is not None
                    and min_d > 0
                    and (max_d - min_d) <= 2
                    and (max_d / float(min_d)) <= 1.06
                ):
                    vfr_score = 0.0
                else:
                    vfr_score = raw_vfr
            except ValueError:
                vfr_score = None
        m_idet = _IDET_MULTI_RE.search(stderr_text)
        if m_idet:
            idet_counts = tuple(int(m_idet.group(i)) for i in range(1, 5))  # type: ignore[assignment]
    _ = fps
    return decide_cadence_from_signals(vp, vfr_score=vfr_score, idet_counts=idet_counts)


def build_color_filter(
    probe: VideoProbe,
    *,
    bit_depth: int = 8,
    use_zscale: bool | None = None,
) -> str:
    """Build the verified planar-RGB ``zscale`` (or fallback ``scale``) color filtergraph.

    Default ``bit_depth=8`` emits dithered 8-bit ``rgb24`` PNGs so
    ``pipeline.src.datasets.import_folder.probe_image`` can decode and dHash them.
    """
    if bit_depth not in (8, 16):
        raise ValueError(f"bit_depth must be 8 or 16, got {bit_depth}")
    has_zscale = ffmpeg_has_filter("zscale") if use_zscale is None else use_zscale

    cs = probe.color_space.lower()
    if cs in ("bt709", "709"):
        matrix_in = "709"
    elif cs in ("bt470bg", "smpte170m", "601", "bt601"):
        matrix_in = "170m"
    elif cs in ("bt2020nc", "bt2020_ncl", "2020_ncl"):
        matrix_in = "2020_ncl"
    else:
        # HD (>= 720p) defaults to Rec.709; SD defaults to Rec.601.
        matrix_in = "709" if (probe.height >= 720 or probe.width >= 1280) else "170m"

    cr = probe.color_range.lower()
    range_in = "full" if cr in ("pc", "jpeg", "full") else "limited"

    pix = probe.pix_fmt.lower()
    already_rgb = pix.startswith(("rgb", "bgr", "gbr"))

    if already_rgb:
        return "format=rgb24" if bit_depth == 8 else "format=rgb48le"

    if has_zscale:
        if bit_depth == 8:
            return (
                f"zscale=matrixin={matrix_in}:rangein={range_in}:"
                "matrix=gbr:range=full:dither=error_diffusion,"
                "format=gbrp,format=rgb24"
            )
        return (
            f"zscale=matrixin={matrix_in}:rangein={range_in}:"
            "matrix=gbr:range=full,"
            "format=gbrp16le,format=rgb48le"
        )

    # Portable fallback if host ffmpeg was built without libzimg.
    in_mat = "bt709" if matrix_in == "709" else ("bt2020" if matrix_in == "2020_ncl" else "bt601")
    in_rng = "full" if range_in == "full" else "limited"
    fmt = "rgb24" if bit_depth == 8 else "rgb48le"
    return f"scale=in_color_matrix={in_mat}:in_range={in_rng}:out_range=full:flags=accurate_rnd+full_chroma_int,format={fmt}"


def _analysis_dimensions(width: int, height: int, max_width: int) -> tuple[int, int]:
    if width <= max_width:
        return width, height
    scale = max_width / float(width)
    aw = max(16, (int(round(width * scale)) // 2) * 2)
    ah = max(16, (int(round(height * scale)) // 2) * 2)
    return aw, ah


@dataclass(frozen=True)
class AnalysisFrame:
    """One decoded frame's timing plus its downscaled analysis raster (no PNG yet)."""

    index: int
    t_start: float
    t_end: float
    analysis_frame: RgbFrame


def _seek_args(start_s: float | None, duration_s: float | None) -> tuple[list[str], float]:
    # Input-side -ss/-t on every pass (identical frames); the decoder restarts
    # timestamps at 0, so start_s is added back to the PTS.
    seek: list[str] = []
    if start_s is not None and start_s > 0:
        seek += ["-ss", f"{start_s:.3f}"]
    if duration_s is not None and duration_s > 0:
        seek += ["-t", f"{duration_s:.3f}"]
    return seek, (float(start_s) if start_s and start_s > 0 else 0.0)


def _stream_rawvideo(cmd: list[str], frame_size: int) -> tuple[list[bytes], str]:
    """Run ``cmd`` and read its rawvideo stdout one frame at a time.

    Unlike ``subprocess.run(stdout=PIPE)`` this never holds the whole decode in
    one bytes object (plus its copy): each frame is read, wrapped, and the
    pipe drained as ffmpeg produces it, so ffmpeg never blocks on a full pipe
    and the child is killed if the caller is interrupted (desk cancel).
    """
    frames: list[bytes] = []
    with tempfile.NamedTemporaryFile(mode="w+b", prefix="rp_ff_", suffix=".log") as errf:
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=errf)
        try:
            assert proc.stdout is not None
            while True:
                buf = proc.stdout.read(frame_size)
                if len(buf) < frame_size:
                    break
                frames.append(buf)
            proc.stdout.close()
            rc = proc.wait()
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
        errf.seek(0)
        stderr_text = errf.read().decode("utf-8", errors="replace")
    if rc != 0 and not frames:
        tail = "\n".join(stderr_text.splitlines()[-12:])
        raise DecodeError(f"command failed ({rc}): {' '.join(cmd[:6])}\n{tail}")
    return frames, stderr_text


def decode_analysis_frames(
    video_path: Path | str,
    *,
    probe: VideoProbe | None = None,
    cadence: CadenceDecision | None = None,
    max_frames: int | None = None,
    analysis_max_width: int = 192,
    start_s: float | None = None,
    duration_s: float | None = None,
) -> list[AnalysisFrame]:
    """Stream-decode ``video_path`` to small analysis rasters + exact PTS spans.

    One ffmpeg pass; no full-resolution PNG is written. The only per-frame state
    kept is the ``analysis_max_width``-wide rgb24 raster (~62 KB at 192x108), so
    memory is independent of the source resolution.
    """
    vp = probe or probe_video(video_path)
    cad = cadence or detect_cadence(vp.path, vp)
    ffmpeg = _require_bin("ffmpeg")
    seek, t_offset = _seek_args(start_s, duration_s)
    # Analysis rasters are always 8-bit rgb24 regardless of the output PNG depth.
    color_vf = build_color_filter(vp, bit_depth=8)
    prefix = f"{cad.filter_chain}," if cad.filter_chain else ""
    aw, ah = _analysis_dimensions(vp.width, vp.height, analysis_max_width)
    scale_part = "" if (aw == vp.width and ah == vp.height) else f",scale={aw}:{ah}:flags=area"
    cmd = [
        ffmpeg, "-hide_banner", "-nostats", *seek, "-i", str(vp.path),
        "-map", "0:v:0", "-an", "-sn", "-dn",
        "-fps_mode", cad.fps_mode,
        "-vf", f"{prefix}showinfo,{color_vf}{scale_part},format=rgb24",
    ]
    if max_frames is not None and max_frames > 0:
        cmd += ["-frames:v", str(max_frames)]
    cmd += ["-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"]
    raws, stderr_text = _stream_rawvideo(cmd, aw * ah * 3)
    n = len(raws)
    if n == 0:
        raise DecodeError(f"analysis decode produced 0 frames for {vp.path}")
    pts_times = [t_offset + float(m.group(1)) for m in _SHOWINFO_PTS_RE.finditer(stderr_text)]

    nom_fps = vp.avg_frame_rate or vp.r_frame_rate or 24.0
    if cad.mode == "ivtc_lgpl":
        nom_fps = nom_fps * 0.8
    default_step = 1.0 / max(nom_fps, 1.0)
    # Reconcile PTS timestamps -> guaranteed strictly monotonic t_start < t_end.
    if len(pts_times) < n:
        base_t = pts_times[-1] if pts_times else 0.0
        for idx in range(len(pts_times), n):
            pts_times.append(base_t + (idx - len(pts_times) + 1) * default_step)

    out: list[AnalysisFrame] = []
    for idx in range(n):
        t_start = max(0.0, float(pts_times[idx]))
        if idx + 1 < n and pts_times[idx + 1] > t_start + 1e-6:
            t_end = float(pts_times[idx + 1])
        else:
            t_end = t_start + default_step
        out.append(
            AnalysisFrame(
                index=idx,
                t_start=t_start,
                t_end=t_end,
                analysis_frame=RgbFrame(width=aw, height=ah, rgb=raws[idx]),
            )
        )
    return out


def _select_expr(indices: Sequence[int]) -> str:
    """``select`` expression matching frame numbers ``indices`` (runs -> ``between``)."""
    runs: list[tuple[int, int]] = []
    for i in sorted(set(indices)):
        if runs and i == runs[-1][1] + 1:
            runs[-1] = (runs[-1][0], i)
        else:
            runs.append((i, i))
    terms = [f"eq(n\\,{a})" if a == b else f"between(n\\,{a}\\,{b})" for a, b in runs]
    return "+".join(terms)


_MAX_SELECT_CHARS = 60_000  # keep each argv element far below the 128 KiB limit


def write_selected_frames(
    video_path: Path | str,
    frames_dir: Path | str,
    indices: Sequence[int],
    *,
    probe: VideoProbe | None = None,
    cadence: CadenceDecision | None = None,
    bit_depth: int = 8,
    start_s: float | None = None,
    duration_s: float | None = None,
) -> dict[int, Path]:
    """Write full-resolution PNGs for ONLY the decoded-frame ``indices``.

    ``indices`` are positions in the same frame sequence
    :func:`decode_analysis_frames` returned for the same range/cadence. Files are
    named ``frame_{index + 1:06d}.png``. Returns ``{index: path}``.
    """
    wanted = sorted(set(int(i) for i in indices))
    out_dir = Path(frames_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    if not wanted:
        return {}
    vp = probe or probe_video(video_path)
    cad = cadence or detect_cadence(vp.path, vp)
    ffmpeg = _require_bin("ffmpeg")
    seek, _ = _seek_args(start_s, duration_s)
    color_vf = build_color_filter(vp, bit_depth=bit_depth)
    prefix = f"{cad.filter_chain}," if cad.filter_chain else ""

    # Split very long selections so one argv element stays small.
    batches: list[list[int]] = [[]]
    for i in wanted:
        batches[-1].append(i)
        if len(_select_expr(batches[-1])) > _MAX_SELECT_CHARS:
            batches.append([])
    if not batches[-1]:
        batches.pop()

    written: dict[int, Path] = {}
    tmp_dir = out_dir / ".select_tmp"
    for batch in batches:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        tmp_dir.mkdir(parents=True)
        vf = f"{prefix}select='{_select_expr(batch)}',{color_vf}"
        cmd = [
            ffmpeg, "-hide_banner", "-nostats", "-v", "error", "-y", *seek, "-i", str(vp.path),
            "-map", "0:v:0", "-an", "-sn", "-dn",
            "-fps_mode", "passthrough",
            "-vf", vf,
            "-frames:v", str(len(batch)),
            "-compression_level", "3",
            str(tmp_dir / "k_%06d.png"),
        ]
        _run_capture_stderr(cmd, check=True)
        produced = sorted(tmp_dir.glob("k_*.png"))
        if len(produced) != len(batch):
            raise DecodeError(
                f"selected-frame pass wrote {len(produced)} PNGs, expected {len(batch)} for {vp.path}"
            )
        for idx, src in zip(batch, produced, strict=True):
            dst = out_dir / f"frame_{idx + 1:06d}.png"
            src.replace(dst)
            written[idx] = dst
    shutil.rmtree(tmp_dir, ignore_errors=True)
    return written


def decode_video_frames(
    video_path: Path | str,
    frames_dir: Path | str,
    *,
    probe: VideoProbe | None = None,
    cadence: CadenceDecision | None = None,
    bit_depth: int = 8,
    max_frames: int | None = None,
    analysis_max_width: int = 192,
    start_s: float | None = None,
    duration_s: float | None = None,
) -> list[DecodedFrameMeta]:
    """Decode every frame to a full-resolution PNG plus an analysis raster.

    Compatibility wrapper (writes ALL frames). The extractor itself uses
    :func:`decode_analysis_frames` + :func:`write_selected_frames` so only kept
    frames are ever written.
    """
    vp = probe or probe_video(video_path)
    cad = cadence or detect_cadence(vp.path, vp)
    frames = decode_analysis_frames(
        video_path, probe=vp, cadence=cad, max_frames=max_frames,
        analysis_max_width=analysis_max_width, start_s=start_s, duration_s=duration_s,
    )
    paths = write_selected_frames(
        video_path, frames_dir, [f.index for f in frames], probe=vp, cadence=cad,
        bit_depth=bit_depth, start_s=start_s, duration_s=duration_s,
    )
    return [
        DecodedFrameMeta(
            index=f.index, t_start=f.t_start, t_end=f.t_end,
            png_path=paths[f.index], analysis_frame=f.analysis_frame,
        )
        for f in frames
    ]
