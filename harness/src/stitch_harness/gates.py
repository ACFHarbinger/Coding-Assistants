"""Provisional gates for a stitch report and an extractor report.

Mistral owns calibration of this file (issue #137). The numbers below are
starting points so CI can tell a correct synthetic report from a broken one.
They are not fitted to owner ratings. When an owner score is present it is
the pass/fail decision; automated gates stay on the result as advisory
flags. With no owner score, geometric gates and structural vetoes decide.

A structural veto is how a duplicated torso fails even when the camera pose
matches. That is the old stitcher's failure mode: a metric that liked the
pixels and never saw the second body.
"""

from __future__ import annotations

import math

from .cases import (
    QUALITY_FLAGS,
    Box,
    CaseScore,
    ExtractorReport,
    Gate,
    HarnessError,
    StitchReport,
    SyntheticCase,
)
from .image import Image

# Provisional. Mistral calibrated these on 2026-11-24 (#162) against clean and
# mutated frames *and* stitcher panoramas: clean values are 0.0 for the seam
# detector and <= 0.421 for the ghost detector, mutated values are >= 42 and
# >= 0.582 respectively, so the bars below sit mid-gap.
TRANSLATION_RMSE_MAX_PX = 0.75
SCALE_ABS_ERROR_MAX = 0.02
DUPLICATION_NCC_MIN = 0.90
TORN_SHIFT_MIN_PX = 2.0
SEAM_LEVEL_MIN = 18.0
# Seam detector: per-row median of (right window mean - left window mean) with
# windows of SEAM_WIN columns separated by a SEAM_GAP-column guard band; a cut
# fires when >= SEAM_ROW_FRAC of the rows agree on a step of SEAM_LEVEL_MIN+.
# Wide windows keep narrow full-height structures (a pole) under the bar while
# a real level cut scores ~48.
SEAM_WIN = 32
SEAM_GAP = 4
SEAM_ROW_FRAC = 0.8
GHOST_CORR_MIN = 0.55
GHOST_SHIFT_MIN = 20
GHOST_SHIFT_MAX = 36
LABEL_ACCURACY_MIN = 1.0
POSE_CHANGE_RECALL_MIN = 1.0
FLAG_RECALL_MIN = 1.0
HUMAN_PASS_AT = 3

_NEAR_SHIFT = 4


def _luma_map(image: Image) -> list[int]:
    out = [0] * (image.width * image.height)
    for y in range(image.height):
        for x in range(image.width):
            out[y * image.width + x] = image.luma_at(x, y)
    return out


def translation_rmse(case: SyntheticCase, report: StitchReport) -> float:
    if len(report.poses) != len(case.frames):
        raise HarnessError(
            f"{case.case_id}: pose count {len(report.poses)} != {len(case.frames)} frames"
        )
    total = 0.0
    for frame, pose in zip(case.frames, report.poses, strict=True):
        dx = pose.tx - frame.truth.camera.tx
        dy = pose.ty - frame.truth.camera.ty
        total += dx * dx + dy * dy
    return math.sqrt(total / len(case.frames))


def scale_abs_error(case: SyntheticCase, report: StitchReport) -> float:
    if len(report.poses) != len(case.frames):
        raise HarnessError(
            f"{case.case_id}: pose count {len(report.poses)} != {len(case.frames)} frames"
        )
    return max(
        abs(pose.scale - frame.truth.camera.scale)
        for frame, pose in zip(case.frames, report.poses, strict=True)
    )


def _ncc_at(luma: list[int], width: int, box: Box, dx: int, dy: int) -> float | None:
    n = box.w * box.h
    if n < 8:
        return None
    xs: list[int] = []
    ys: list[int] = []
    for row in range(box.h):
        y0 = box.y + row
        y1 = y0 + dy
        if not (0 <= y0 < len(luma) // width and 0 <= y1 < len(luma) // width):
            return None
        for col in range(box.w):
            x0 = box.x + col
            x1 = x0 + dx
            if not (0 <= x0 < width and 0 <= x1 < width):
                return None
            xs.append(luma[y0 * width + x0])
            ys.append(luma[y1 * width + x1])
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    var_x = sum((v - mean_x) ** 2 for v in xs)
    var_y = sum((v - mean_y) ** 2 for v in ys)
    if var_x < n * 4 or var_y < n * 4:
        return None
    cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys, strict=True))
    return cov / math.sqrt(var_x * var_y)


def duplication_score(image: Image, torso: Box) -> float:
    """Best off-origin normalised correlation of the torso box with the image."""
    luma = _luma_map(image)
    best = 0.0
    for dy in range(-8, 9):
        for dx in range(-48, 49):
            if abs(dx) <= _NEAR_SHIFT and abs(dy) <= _NEAR_SHIFT:
                continue
            score = _ncc_at(luma, image.width, torso, dx, dy)
            if score is not None and score > best:
                best = score
    return best


def _darkest_column(image: Image, box: Box, y0: int, y1: int) -> float | None:
    best_x: int | None = None
    best_mean: float | None = None
    means: list[float] = []
    rows = max(1, y1 - y0)
    for col in range(box.w):
        x = box.x + col
        if not 0 <= x < image.width:
            continue
        total = 0
        for y in range(y0, y1):
            if 0 <= y < image.height:
                total += image.luma_at(x, y)
        mean = total / rows
        means.append(mean)
        if best_mean is None or mean < best_mean:
            best_mean = mean
            best_x = x
    if best_x is None or best_mean is None or not means:
        return None
    ordered = sorted(means)
    median = ordered[len(ordered) // 2]
    # A real stroke is darker than the rest of the face. A flat face has no column.
    if median - best_mean < 12:
        return None
    return float(best_x)


def torn_shift_px(image: Image, face: Box) -> float:
    """Horizontal gap between the darkest stroke in the upper and lower face."""
    mid = face.y + face.h // 2
    upper = _darkest_column(image, face, face.y, mid)
    lower = _darkest_column(image, face, mid, face.y + face.h)
    if upper is None or lower is None:
        return 0.0
    return abs(upper - lower)


def seam_step_score(image: Image) -> float:
    """Median per-row level step across a candidate vertical cut.

    For each cut column, every row contributes the difference between the mean
    luma of a SEAM_WIN-column window to the right and one to the left, with a
    SEAM_GAP-column guard band around the cut. A cut fires when at least
    SEAM_ROW_FRAC of the rows agree on a step of at least SEAM_LEVEL_MIN; the
    score is the median step of the agreeing rows. Window means (instead of
    per-pixel stability) keep textured plates working, and the wide windows keep
    narrow full-height structures such as a pole under the bar, while a real
    one-sided level cut scores about the full delta (~48 for the mutation).
    Works on frames and on wider stitcher panoramas alike.
    """
    win = SEAM_WIN
    gap = SEAM_GAP
    height = image.height
    if image.width < 2 * (win + gap) + 1:
        return 0.0
    best = 0.0
    for cut in range(win + gap, image.width - win - gap):
        steps: list[float] = []
        for y in range(height):
            left = sum(image.luma_at(x, y) for x in range(cut - win - gap, cut - gap)) / win
            right = sum(image.luma_at(x, y) for x in range(cut + gap, cut + gap + win)) / win
            steps.append(right - left)
        strong = [s for s in steps if abs(s) >= SEAM_LEVEL_MIN]
        if len(strong) < SEAM_ROW_FRAC * height:
            continue
        sign = 1.0 if sum(strong) > 0 else -1.0
        agree = sum(1 for s in steps if sign * s >= SEAM_LEVEL_MIN)
        if agree >= SEAM_ROW_FRAC * height:
            strong.sort()
            best = max(best, abs(strong[len(strong) // 2]))
    return best


def _column_edge_profile(image: Image) -> list[float]:
    """Mean absolute horizontal luma step at each column. Flat sky contributes ~0."""
    profile: list[float] = []
    for x in range(1, image.width):
        total = 0.0
        for y in range(image.height):
            total += abs(image.luma_at(x, y) - image.luma_at(x - 1, y))
        profile.append(total / image.height)
    return profile


def _profile_corr(profile: list[float], shift: int) -> float | None:
    xs = profile[:-shift]
    ys = profile[shift:]
    n = len(xs)
    if n < 8:
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    var_x = sum((v - mean_x) ** 2 for v in xs)
    var_y = sum((v - mean_y) ** 2 for v in ys)
    if var_x < 1e-6 or var_y < 1e-6:
        return None
    cov = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys, strict=True))
    return cov / math.sqrt(var_x * var_y)


def ghost_correlation(image: Image, *, exclude_block: int = 0) -> float:
    """Peak autocorrelation of the column-edge profile over a short lag window.

    A periodic ghost repeats every vertical edge one lag later. A single pole
    or a figure does not, as long as the lag is outside the figure's own width.

    ``exclude_block`` (#162): a block-quantized image (codec stand-in) has a
    periodic edge profile at every multiple of the block size, which is not a
    ghost. When the caller knows the quantization block size, lags that are
    multiples of it are skipped.
    """
    profile = _column_edge_profile(image)
    best = 0.0
    for shift in range(GHOST_SHIFT_MIN, GHOST_SHIFT_MAX + 1):
        if exclude_block > 0 and shift % exclude_block == 0:
            continue
        score = _profile_corr(profile, shift)
        if score is not None and score > best:
            best = score
    return best


def _quantize_block(case: SyntheticCase) -> int:
    """Block size of a ``block_quantize_<n>`` degradation marker, else 0."""
    for marker in case.degraded:
        if marker.startswith("block_quantize_"):
            try:
                return int(marker.rsplit("_", 1)[1])
            except ValueError:
                return 0
    return 0


def _veto(name: str, fired: bool, value: float, threshold: float, detail: str, *, advisory: bool) -> Gate:
    return Gate(
        name=name,
        passed=not fired,
        kind="veto",
        value=value,
        threshold=threshold,
        detail=detail,
        advisory=advisory,
    )


def score_stitch(
    case: SyntheticCase,
    report: StitchReport,
    panorama: Image | None = None,
    *,
    human_score: int | None = None,
    face_box: Box | None = None,
    torso_box: Box | None = None,
) -> CaseScore:
    """Score one stitcher submission on one synthetic case.

    ``panorama`` is the single-pose picture the vetoes look at. Geometric
    gates use ``report`` and do not need it. Pass the anchor frame, or a
    mutated composite, when you want the structural checks.
    """
    if report.case_id != case.case_id:
        raise HarnessError(f"report case {report.case_id!r} != {case.case_id!r}")
    if human_score is not None and (isinstance(human_score, bool) or not 0 <= human_score <= 4):
        raise HarnessError("human_score must be an integer from 0 to 4")
    advisory = human_score is not None
    gates: list[Gate] = []
    notes: list[str] = []
    try:
        rmse = translation_rmse(case, report)
        scale_err = scale_abs_error(case, report)
        schema_ok = True
        schema_detail = f"{len(report.poses)} poses, anchor {report.anchor}"
    except HarnessError as exc:
        rmse = None
        scale_err = None
        schema_ok = False
        schema_detail = str(exc)
    gates.append(Gate("schema", schema_ok, "schema", detail=schema_detail, advisory=advisory))
    if rmse is not None:
        gates.append(
            Gate(
                "translation_rmse",
                rmse <= TRANSLATION_RMSE_MAX_PX,
                "geometric",
                value=rmse,
                threshold=TRANSLATION_RMSE_MAX_PX,
                detail="anchor-gauge RMSE of (tx, ty) in pixels",
                advisory=advisory,
            )
        )
    if scale_err is not None:
        gates.append(
            Gate(
                "scale_error",
                scale_err <= SCALE_ABS_ERROR_MAX,
                "geometric",
                value=scale_err,
                threshold=SCALE_ABS_ERROR_MAX,
                detail="max |reported scale - ground-truth scale|",
                advisory=advisory,
            )
        )
    face = face_box if face_box is not None else case.face_box
    torso = torso_box if torso_box is not None else case.torso_box
    failed: list[str] = []
    if panorama is None:
        notes.append("No panorama supplied; structural vetoes were not run.")
    else:
        if torso is not None:
            dup = duplication_score(panorama, torso)
            fired = dup >= DUPLICATION_NCC_MIN
            gates.append(
                _veto(
                    "duplication",
                    fired,
                    dup,
                    DUPLICATION_NCC_MIN,
                    "off-origin normalised correlation of the torso box",
                    advisory=advisory,
                )
            )
            if fired:
                failed.append("duplication")
        if face is not None:
            torn = torn_shift_px(panorama, face)
            fired = torn >= TORN_SHIFT_MIN_PX
            gates.append(
                _veto(
                    "torn_region",
                    fired,
                    torn,
                    TORN_SHIFT_MIN_PX,
                    "gap in pixels between the upper and lower face stroke",
                    advisory=advisory,
                )
            )
            if fired:
                failed.append("torn_region")
        seam = seam_step_score(panorama)
        seam_fired = seam >= SEAM_LEVEL_MIN
        gates.append(
            _veto(
                "seam_step",
                seam_fired,
                seam,
                SEAM_LEVEL_MIN,
                "median per-row level step across a vertical cut (windowed means)",
                advisory=advisory,
            )
        )
        if seam_fired:
            failed.append("seam_step")
        exclude_block = _quantize_block(case)
        ghost = ghost_correlation(panorama, exclude_block=exclude_block)
        ghost_fired = ghost >= GHOST_CORR_MIN
        ghost_detail = "autocorrelation of the column-edge profile over lags 20..36"
        if exclude_block:
            ghost_detail += f", block-multiple lags (multiples of {exclude_block}) excluded"
        gates.append(
            _veto(
                "periodic_ghost",
                ghost_fired,
                ghost,
                GHOST_CORR_MIN,
                ghost_detail,
                advisory=advisory,
            )
        )
        if ghost_fired:
            failed.append("periodic_ghost")
    if human_score is None:
        geometric_ok = schema_ok and all(
            gate.passed for gate in gates if gate.kind in ("schema", "geometric", "veto")
        )
        passed = geometric_ok
        notes.append(
            "No owner score for this case. Geometric gates and vetoes decide. "
            "Thresholds are provisional."
        )
    else:
        passed = human_score >= HUMAN_PASS_AT
        gates.append(
            Gate(
                "human_score",
                passed,
                "human",
                value=float(human_score),
                threshold=float(HUMAN_PASS_AT),
                detail="Inspect 0-4 score. 4 keepable, 0 incoherent. This decides the case.",
                advisory=False,
            )
        )
        notes.append(
            "An owner score is present, so it decides pass/fail. "
            "Automated gates above are advisory and do not override it."
        )
    return CaseScore(
        case_id=case.case_id,
        method=report.method,
        passed=passed,
        gates=gates,
        human_score=human_score,
        translation_rmse=rmse,
        scale_error=scale_err,
        failed_vetoes=failed,
        notes=notes,
    )


def _recall(expected: set[str], reported: set[str]) -> float:
    if not expected:
        return 1.0
    return len(expected & reported) / len(expected)


def score_extractor(case: SyntheticCase, report: ExtractorReport) -> CaseScore:
    """Score extractor labels, times and quality flags against the synthetic truth."""
    if report.case_id != case.case_id:
        raise HarnessError(f"report case {report.case_id!r} != {case.case_id!r}")
    gates: list[Gate] = []
    notes: list[str] = [
        "Extractor gates compare a report to synthetic truth. "
        "They do not decode video and they do not call a model."
    ]
    by_index = {frame.index: frame for frame in report.frames}
    schema_errors: list[str] = []
    if report.parent_video_id != case.parent_video_id:
        schema_errors.append(
            f"parent_video_id {report.parent_video_id!r} != {case.parent_video_id!r}"
        )
    for truth in case.truths():
        frame = by_index.get(truth.index)
        if frame is None:
            schema_errors.append(f"missing frame {truth.index}")
            continue
        if not math.isclose(frame.t_start, truth.t_start, abs_tol=1e-6):
            schema_errors.append(f"frame {truth.index} t_start {frame.t_start} != {truth.t_start}")
        if not math.isclose(frame.t_end, truth.t_end, abs_tol=1e-6):
            schema_errors.append(f"frame {truth.index} t_end {frame.t_end} != {truth.t_end}")
    gates.append(
        Gate(
            "extractor_schema",
            not schema_errors,
            "schema",
            detail="; ".join(schema_errors) if schema_errors else "parent_video_id, t_start, t_end match",
        )
    )
    comparable = [truth for truth in case.truths() if truth.index in by_index]
    if comparable:
        matches = sum(1 for truth in comparable if by_index[truth.index].label == truth.label)
        accuracy = matches / len(case.frames)
    else:
        accuracy = 0.0
    gates.append(
        Gate(
            "label_accuracy",
            accuracy >= LABEL_ACCURACY_MIN,
            "extractor",
            value=accuracy,
            threshold=LABEL_ACCURACY_MIN,
            detail="fraction of frames whose label matches ground truth",
        )
    )
    pose_frames = [truth for truth in case.truths() if truth.label == "pose_change"]
    if not pose_frames:
        recall = 1.0
        pose_detail = "no pose_change frames in this case"
    else:
        hit = sum(
            1
            for truth in pose_frames
            if truth.index in by_index and by_index[truth.index].label == "pose_change"
        )
        recall = hit / len(pose_frames)
        pose_detail = f"{hit}/{len(pose_frames)} pose changes kept"
    gates.append(
        Gate(
            "pose_change_recall",
            recall >= POSE_CHANGE_RECALL_MIN,
            "extractor",
            value=recall,
            threshold=POSE_CHANGE_RECALL_MIN,
            detail=pose_detail,
        )
    )
    expected_flags = {
        flag
        for truth in case.truths()
        for flag in truth.flags
    }
    reported_flags: set[str] = set()
    for truth in case.truths():
        frame = by_index.get(truth.index)
        if frame is None:
            continue
        for flag in truth.flags:
            if flag in frame.flags:
                reported_flags.add(flag)
    # Recall is over the planted flag types, not over unrelated extras.
    flag_recall = _recall(expected_flags, reported_flags)
    unknown = sorted({flag for frame in report.frames for flag in frame.flags if flag not in QUALITY_FLAGS})
    gates.append(
        Gate(
            "quality_flag_recall",
            flag_recall >= FLAG_RECALL_MIN and not unknown,
            "extractor",
            value=flag_recall,
            threshold=FLAG_RECALL_MIN,
            detail=(
                "no planted quality flags"
                if not expected_flags
                else f"recalled {sorted(reported_flags & expected_flags)} of {sorted(expected_flags)}"
            ),
        )
    )
    passed = all(gate.passed for gate in gates)
    return CaseScore(
        case_id=case.case_id,
        method=report.method,
        passed=passed,
        gates=gates,
        notes=notes,
    )


def beats_baseline(candidate: CaseScore, baseline: CaseScore) -> bool:
    """Whether ``candidate`` beats ``baseline`` on one case.

    Owner scores decide when both sides have one: a higher 0-4 score wins,
    and a tie does not. Otherwise a candidate with a structural veto does
    not beat a baseline that has none, and a lower camera error wins.
    """
    if candidate.case_id != baseline.case_id:
        raise HarnessError("cannot compare scores from different cases")
    if candidate.human_score is not None and baseline.human_score is not None:
        return candidate.human_score > baseline.human_score
    if candidate.failed_vetoes and not baseline.failed_vetoes:
        return False
    if candidate.translation_rmse is None or baseline.translation_rmse is None:
        return False
    cand_scale = candidate.scale_error if candidate.scale_error is not None else math.inf
    base_scale = baseline.scale_error if baseline.scale_error is not None else math.inf
    cand_key = (candidate.translation_rmse, cand_scale)
    base_key = (baseline.translation_rmse, base_scale)
    return cand_key < base_key
