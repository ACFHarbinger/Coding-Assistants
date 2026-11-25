"""Shot boundary detection with optional PySceneDetect 0.7 hook and stdlib fallback.

The stdlib fallback implements an AdaptiveDetector-style rolling local baseline
over RGB histograms and 4x4 spatial cell means, plus a 1-3 frame white/black
impact-flash bridge so anime sakuga flash frames do not fragment a shot.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from .image_ops import RgbFrame

try:  # optional accelerator; the stdlib scalar paths are the fallback
    import numpy as _np
except ImportError:  # pragma: no cover
    _np = None


@dataclass(frozen=True)
class ShotSegment:
    shot_id: int
    start_index: int
    end_index: int  # exclusive
    method: str
    cut_score: float = 0.0


def _frame_signature(frame: RgbFrame) -> tuple[list[float], list[float], float]:
    """Return (48-bin normalized RGB histogram, 4x4 spatial luma means, mean_luma)."""
    w, h = frame.width, frame.height
    rgb = frame.rgb
    luma = frame.luma
    n = w * h
    if _np is not None:
        px = _np.frombuffer(rgb, dtype=_np.uint8).reshape(-1, 3) >> 4
        hist = [
            int(v)
            for ch in range(3)
            for v in _np.bincount(px[:, ch], minlength=16)
        ]
    else:
        hist = [0] * 48  # 16 bins per channel
        for i in range(0, len(rgb), 3):
            hist[rgb[i] >> 4] += 1
            hist[16 + (rgb[i + 1] >> 4)] += 1
            hist[32 + (rgb[i + 2] >> 4)] += 1
    inv_n = 1.0 / float(max(n, 1))
    hist_f = [c * inv_n for c in hist]

    grid: list[float] = []
    if _np is not None:
        la = _np.asarray(luma, dtype=_np.int64).reshape(h, w)
        for gy in range(4):
            y0 = gy * h // 4
            y1 = max((gy + 1) * h // 4, y0 + 1)
            for gx in range(4):
                x0 = gx * w // 4
                x1 = max((gx + 1) * w // 4, x0 + 1)
                blk = la[y0 : min(y1, h), x0 : min(x1, w)]
                grid.append(int(blk.sum()) / float(max(blk.size, 1)))
        mean_luma = sum(grid) / float(len(grid))
        return hist_f, grid, mean_luma
    for gy in range(4):
        y0 = gy * h // 4
        y1 = max((gy + 1) * h // 4, y0 + 1)
        for gx in range(4):
            x0 = gx * w // 4
            x1 = max((gx + 1) * w // 4, x0 + 1)
            total = count = 0
            for y in range(y0, min(y1, h)):
                base = y * w
                for x in range(x0, min(x1, w)):
                    total += luma[base + x]
                    count += 1
            grid.append(total / float(max(count, 1)))
    mean_luma = sum(grid) / float(len(grid))
    return hist_f, grid, mean_luma


def _sig_distance(
    a: tuple[list[float], list[float], float],
    b: tuple[list[float], list[float], float],
) -> float:
    """Combined histogram L1 (0..3) and spatial cell MAD (scaled to 0..1)."""
    hist_l1 = sum(abs(x - y) for x, y in zip(a[0], b[0], strict=True)) / 3.0
    grid_mad = sum(abs(x - y) for x, y in zip(a[1], b[1], strict=True)) / (16.0 * 255.0)
    return 0.65 * hist_l1 + 0.35 * grid_mad


def _is_flash_frame(sig: tuple[list[float], list[float], float]) -> bool:
    mean_luma = sig[2]
    return mean_luma >= 235.0 or mean_luma <= 14.0


def _try_pyscenedetect(
    video_path: Path, total_frames: int
) -> list[ShotSegment] | None:
    """Optional PySceneDetect 0.7 AdaptiveDetector hook when installed."""
    try:
        from scenedetect import SceneManager, open_video  # type: ignore[import-not-found]
        from scenedetect.detectors import AdaptiveDetector  # type: ignore[import-not-found]
    except ImportError:
        return None
    try:
        video = open_video(str(video_path))
        manager = SceneManager()
        manager.add_detector(AdaptiveDetector(adaptive_threshold=3.0, min_scene_len=6))
        manager.detect_scenes(video, show_progress=False)
        scenes = manager.get_scene_list()
    except Exception:
        return None
    if not scenes:
        return [ShotSegment(0, 0, total_frames, "pyscenedetect-adaptive", 0.0)]
    out: list[ShotSegment] = []
    for sid, (start_tc, end_tc) in enumerate(scenes):
        s = max(0, min(total_frames, int(start_tc.get_frames())))
        e = max(s, min(total_frames, int(end_tc.get_frames())))
        if e > s:
            out.append(ShotSegment(sid, s, e, "pyscenedetect-adaptive", 0.0))
    return out or [ShotSegment(0, 0, total_frames, "pyscenedetect-adaptive", 0.0)]


def detect_shots(
    frames: Sequence[RgbFrame],
    *,
    video_path: Path | str | None = None,
    prefer_scenedetect: bool = True,
    min_shot_len: int = 4,
    abs_threshold: float = 0.28,
    adaptive_ratio: float = 2.6,
    max_flash_frames: int = 3,
) -> list[ShotSegment]:
    """Partition ``frames`` into contiguous shots, bridging 1-3 frame impact flashes."""
    n = len(frames)
    if n == 0:
        return []
    if n == 1:
        return [ShotSegment(0, 0, 1, "stdlib-hist-mad", 0.0)]

    if prefer_scenedetect and video_path is not None:
        psd = _try_pyscenedetect(Path(video_path), n)
        if psd is not None:
            return psd

    sigs = [_frame_signature(f) for f in frames]
    diffs = [0.0] + [_sig_distance(sigs[i - 1], sigs[i]) for i in range(1, n)]

    cuts: list[tuple[int, float]] = []
    last_cut = 0
    i = 1
    while i < n:
        score = diffs[i]
        # Rolling local baseline over up to 5 neighbors on each side (excluding i).
        neigh = [
            diffs[j]
            for j in range(max(1, i - 5), min(n, i + 6))
            if j != i
        ]
        baseline = sorted(neigh)[len(neigh) // 2] if neigh else 0.0
        # Require both an absolute content jump and a spike above local pan baseline.
        is_cut = score >= abs_threshold and score >= max(abs_threshold, baseline * adaptive_ratio)
        if is_cut:
            # Impact-flash bridge: if 1..max_flash_frames later returns close to frame i-1,
            # treat the spike as an anime flash frame rather than a shot boundary.
            bridged = False
            for k in range(1, max_flash_frames + 1):
                if i + k < n:
                    bridge_dist = _sig_distance(sigs[i - 1], sigs[i + k])
                    mid_flash = all(
                        _is_flash_frame(sigs[m]) or diffs[m] >= abs_threshold
                        for m in range(i, i + k)
                    )
                    if mid_flash and bridge_dist < abs_threshold * 0.65:
                        i += k + 1
                        bridged = True
                        break
            if bridged:
                continue
            if i - last_cut >= min_shot_len and (n - i) >= min_shot_len:
                cuts.append((i, score))
                last_cut = i
        i += 1

    segments: list[ShotSegment] = []
    starts = [0] + [c[0] for c in cuts]
    scores = [0.0] + [c[1] for c in cuts]
    ends = [c[0] for c in cuts] + [n]
    for sid, (s, e, sc) in enumerate(zip(starts, ends, scores, strict=True)):
        segments.append(
            ShotSegment(
                shot_id=sid,
                start_index=s,
                end_index=e,
                method="stdlib-hist-mad",
                cut_score=sc,
            )
        )
    return segments
