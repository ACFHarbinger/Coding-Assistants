"""Reference submissions used to prove the gates, not a stitcher.

``oracle`` copies the ground truth. ``zero`` reports the identity pose.
``adjacent_sad`` is a pure-Python stand-in for an adjacent-frame translation
baseline: integer sum-of-absolute-differences on luma, foreground box masked
out, shifts chained from the anchor. It does not estimate zoom. It is not
OpenCV. Issue #143's "beat the OpenCV baseline" comparison should call
:func:`stitch_harness.gates.beats_baseline` with whatever baseline that
stitcher records; this one keeps CI free of that dependency.
"""

from __future__ import annotations

from .cases import ExtractorFrameReport, ExtractorReport, Pose, StitchReport, SyntheticCase

_SEARCH = 6


def oracle_stitch(case: SyntheticCase) -> StitchReport:
    return StitchReport(
        case_id=case.case_id,
        method="oracle",
        anchor=case.anchor,
        poses=tuple(frame.truth.camera for frame in case.frames),
    )


def zero_stitch(case: SyntheticCase) -> StitchReport:
    identity = Pose(0.0, 0.0, 1.0)
    return StitchReport(
        case_id=case.case_id,
        method="zero",
        anchor=case.anchor,
        poses=tuple(identity for _ in case.frames),
    )


def _sad(case: SyntheticCase, left: int, right: int, dx: int, dy: int) -> float | None:
    a = case.frames[left].image
    b = case.frames[right].image
    box = case.frames[left].truth.foreground_box
    total = 0
    count = 0
    for y in range(a.height):
        y2 = y + dy
        if not 0 <= y2 < b.height:
            continue
        for x in range(a.width):
            x2 = x + dx
            if not 0 <= x2 < b.width:
                continue
            if box is not None and box.x <= x < box.x + box.w and box.y <= y < box.y + box.h:
                continue
            total += abs(a.luma_at(x, y) - b.luma_at(x2, y2))
            count += 1
    if count < 16:
        return None
    return total / count


def adjacent_sad(case: SyntheticCase) -> StitchReport:
    """Chain integer translations from frame 0. Scale stays 1."""
    poses: list[Pose] = [Pose(0.0, 0.0, 1.0)]
    acc_x = 0
    acc_y = 0
    for index in range(len(case.frames) - 1):
        best: tuple[float, int, int] | None = None
        for dy in range(-_SEARCH, _SEARCH + 1):
            for dx in range(-_SEARCH, _SEARCH + 1):
                score = _sad(case, index, index + 1, dx, dy)
                if score is None:
                    continue
                if best is None or score < best[0]:
                    best = (score, dx, dy)
        if best is None:
            step_x, step_y = 0, 0
        else:
            # _sad compares frame i at (x, y) with frame i+1 at (x+dx, y+dy).
            # Content shifts left as tx grows, so the match is dx = -step.
            step_x, step_y = -best[1], -best[2]
        acc_x += step_x
        acc_y += step_y
        poses.append(Pose(float(acc_x), float(acc_y), 1.0))
    return StitchReport(
        case_id=case.case_id,
        method="adjacent_sad",
        anchor=0,
        poses=tuple(poses),
    )


def oracle_extractor(case: SyntheticCase) -> ExtractorReport:
    frames = tuple(
        ExtractorFrameReport(
            index=truth.index,
            t_start=truth.t_start,
            t_end=truth.t_end,
            label=truth.label,
            hold_id=truth.hold_id,
            flags=truth.flags,
        )
        for truth in case.truths()
    )
    return ExtractorReport(
        case_id=case.case_id,
        method="oracle",
        parent_video_id=case.parent_video_id,
        frames=frames,
    )


def naive_hold_extractor(case: SyntheticCase) -> ExtractorReport:
    """Labels every frame a hold and reports no quality flags."""
    frames = tuple(
        ExtractorFrameReport(
            index=truth.index,
            t_start=truth.t_start,
            t_end=truth.t_end,
            label="hold",
            hold_id=0,
            flags=(),
        )
        for truth in case.truths()
    )
    return ExtractorReport(
        case_id=case.case_id,
        method="naive_hold",
        parent_video_id=case.parent_video_id,
        frames=frames,
    )
