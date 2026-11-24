"""GPU-free self-check. This is what CI runs after the unit tests.

It does not download models, call a GPU, or read the owner's frozen clips.
A missing frozen set is the expected result here.
"""

from __future__ import annotations

from pathlib import Path

from .frozen import load_frozen
from .gates import beats_baseline, score_extractor, score_stitch
from .generator import CASE_IDS, generate_suite
from .image import write_png
from .known_bad import KNOWN_BAD, materialize
from .reference import adjacent_sad, naive_hold_extractor, oracle_extractor, oracle_stitch, zero_stitch


def run_self_check() -> list[str]:
    """Return a list of problems. An empty list means the harness held."""
    errors: list[str] = []
    first = generate_suite()
    second = generate_suite()
    if [case.case_id for case in first] != list(CASE_IDS):
        errors.append("suite case ids drifted from CASE_IDS")
    for left, right in zip(first, second, strict=True):
        for a, b in zip(left.frames, right.frames, strict=True):
            if write_png(a.image) != write_png(b.image):
                errors.append(f"{left.case_id}: generation is not deterministic")
                break
            if a.truth.camera != b.truth.camera:
                errors.append(f"{left.case_id}: camera truth is not deterministic")
                break

    by_id = {case.case_id: case for case in first}
    for case_id in CASE_IDS:
        case = by_id[case_id]
        # Clean-anchor self-check (#162): the oracle with the raw anchor frame
        # must pass with zero vetoes on every case, including block-quantized
        # ones (the ghost veto excludes block-multiple lags there).
        oracle = score_stitch(case, oracle_stitch(case), case.frames[0].image)
        if not oracle.passed:
            failed = [gate.name for gate in oracle.gates if not gate.passed]
            errors.append(f"{case_id}: oracle did not pass ({', '.join(failed)})")
        elif oracle.failed_vetoes:
            errors.append(f"{case_id}: clean anchor tripped vetoes {oracle.failed_vetoes}")
        zero = score_stitch(case, zero_stitch(case))
        if zero.passed:
            errors.append(f"{case_id}: identity poses passed the geometric gates")
        baseline = adjacent_sad(case)
        if len(baseline.poses) != len(case.frames):
            errors.append(f"{case_id}: adjacent baseline pose count mismatch")

    zoom = by_id["zoom"]
    zoom_base = score_stitch(zoom, adjacent_sad(zoom))
    zoom_oracle = score_stitch(zoom, oracle_stitch(zoom))
    if not beats_baseline(zoom_oracle, zoom_base):
        errors.append("zoom: oracle did not beat the adjacent-translation baseline")

    moving = by_id["moving_foreground"]
    pose_changes = [frame.truth.index for frame in moving.frames if frame.truth.label == "pose_change"]
    if pose_changes != [3, 6]:
        errors.append(f"moving_foreground pose changes were {pose_changes}, expected [3, 6]")
    if not score_extractor(moving, oracle_extractor(moving)).passed:
        errors.append("moving_foreground: extractor oracle failed")
    if score_extractor(moving, naive_hold_extractor(moving)).passed:
        errors.append("moving_foreground: all-hold extractor was accepted")

    quality = by_id["extractor_quality"]
    if not score_extractor(quality, oracle_extractor(quality)).passed:
        errors.append("extractor_quality: oracle failed")
    if score_extractor(quality, naive_hold_extractor(quality)).passed:
        errors.append("extractor_quality: extractor with no flags was accepted")

    noisy = by_id["compression_noise"]
    if noisy.frames[0].image.rgb == noisy.frames[3].image.rgb:
        errors.append("compression_noise frames did not change across the pan")
    if noisy.frames[0].truth.camera.tx != 0.0 or noisy.frames[3].truth.camera.tx != 3.0:
        errors.append("compression_noise camera truth is not the pre-quantization pan")
    if noisy.degraded != ("block_quantize_8",):
        errors.append("compression_noise did not record the block-quantize stand-in")

    for spec in KNOWN_BAD:
        item = materialize(spec)
        if item.using_owner_clip:
            errors.append(f"{spec.case_id}: self-check unexpectedly loaded an owner clip")
            continue
        scored = score_stitch(
            item.synthetic,
            oracle_stitch(item.synthetic),
            item.image,
            face_box=item.face_box,
            torso_box=item.torso_box,
        )
        if spec.expects_veto not in scored.failed_vetoes:
            errors.append(
                f"{spec.case_id}: expected veto {spec.expects_veto} "
                f"but got {scored.failed_vetoes or 'none'}"
            )
        if scored.passed:
            errors.append(f"{spec.case_id}: known-bad picture passed with perfect poses")

    frozen = load_frozen(Path("/nonexistent/rogue-play-stitch-frozen"))
    if frozen.available:
        errors.append("a missing frozen root was reported as available")
    return errors
