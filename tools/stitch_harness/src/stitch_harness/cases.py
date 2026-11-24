"""Shared records for synthetic cases, stitch reports and extractor reports.

Camera sampling, used by the generator and by every geometric gate::

    src_x = cx + (frame_x - cx) / scale + tx
    src_y = cy + (frame_y - cy) / scale + ty
    cx = (width - 1) / 2
    cy = (height - 1) / 2

Frame 0 is the anchor and is identity ``(tx=0, ty=0, scale=1)``. Increasing
``tx`` samples further to the right on the plate, so painted content shifts
left. A foreground sprite is drawn afterwards in frame coordinates and does
not follow ``tx``; that is the screen-fixed character.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .image import Image

SCHEMA_CASE = "rp-synth-case@1"
SCHEMA_STITCH = "rp-stitch-report@1"
SCHEMA_EXTRACTOR = "rp-extractor-report@1"
SCHEMA_SCORE = "rp-stitch-score@1"

LABELS = ("hold", "pan_static", "pose_change", "ambiguous")
QUALITY_FLAGS = ("blur", "border", "subtitle")


class HarnessError(ValueError):
    """A case, report, rating file or frozen manifest is not usable."""


@dataclass(frozen=True)
class Pose:
    tx: float
    ty: float
    scale: float = 1.0

    def to_dict(self) -> dict[str, float]:
        return {"tx": self.tx, "ty": self.ty, "scale": self.scale}

    @classmethod
    def from_dict(cls, raw: object) -> Pose:
        if not isinstance(raw, dict):
            raise HarnessError("pose must be an object")
        try:
            scale = float(raw.get("scale", 1.0))
            return cls(tx=float(raw["tx"]), ty=float(raw["ty"]), scale=scale)
        except (KeyError, TypeError, ValueError) as exc:
            raise HarnessError(f"bad pose: {exc}") from exc


@dataclass(frozen=True)
class Box:
    x: int
    y: int
    w: int
    h: int

    def to_dict(self) -> dict[str, int]:
        return {"x": self.x, "y": self.y, "w": self.w, "h": self.h}

    @classmethod
    def from_dict(cls, raw: object) -> Box:
        if not isinstance(raw, dict):
            raise HarnessError("box must be an object")
        try:
            box = cls(int(raw["x"]), int(raw["y"]), int(raw["w"]), int(raw["h"]))
        except (KeyError, TypeError, ValueError) as exc:
            raise HarnessError(f"bad box: {exc}") from exc
        if box.w < 1 or box.h < 1:
            raise HarnessError("box dimensions must be positive")
        return box


@dataclass(frozen=True)
class FrameTruth:
    index: int
    t_start: float
    t_end: float
    camera: Pose
    drawing: int
    label: str
    hold_id: int
    flags: tuple[str, ...] = ()
    foreground_box: Box | None = None

    def to_dict(self) -> dict[str, object]:
        payload: dict[str, object] = {
            "index": self.index,
            "t_start": self.t_start,
            "t_end": self.t_end,
            "camera": self.camera.to_dict(),
            "drawing": self.drawing,
            "label": self.label,
            "hold_id": self.hold_id,
            "flags": list(self.flags),
        }
        if self.foreground_box is not None:
            payload["foreground_box"] = self.foreground_box.to_dict()
        return payload


@dataclass(frozen=True)
class SyntheticFrame:
    truth: FrameTruth
    image: Image


@dataclass(frozen=True)
class SyntheticCase:
    """One generated sequence plus the ground truth a scorer compares against."""

    case_id: str
    seed: int
    width: int
    height: int
    fps: int
    anchor: int
    parent_video_id: str
    description: str
    sampling: str
    frames: tuple[SyntheticFrame, ...]
    face_box: Box | None = None
    torso_box: Box | None = None
    degraded: tuple[str, ...] = ()
    notes: tuple[str, ...] = ()

    def truths(self) -> tuple[FrameTruth, ...]:
        return tuple(frame.truth for frame in self.frames)

    def to_gt_dict(self) -> dict[str, object]:
        return {
            "schema": SCHEMA_CASE,
            "case_id": self.case_id,
            "seed": self.seed,
            "width": self.width,
            "height": self.height,
            "fps": self.fps,
            "anchor": self.anchor,
            "parent_video_id": self.parent_video_id,
            "description": self.description,
            "sampling": self.sampling,
            "degraded": list(self.degraded),
            "notes": list(self.notes),
            "face_box": None if self.face_box is None else self.face_box.to_dict(),
            "torso_box": None if self.torso_box is None else self.torso_box.to_dict(),
            "frames": [frame.truth.to_dict() for frame in self.frames],
        }


@dataclass(frozen=True)
class StitchReport:
    """Poses a stitcher claims, in the anchor gauge of :mod:`stitch_harness.cases`."""

    case_id: str
    method: str
    anchor: int
    poses: tuple[Pose, ...]
    schema: str = SCHEMA_STITCH

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "case_id": self.case_id,
            "method": self.method,
            "anchor": self.anchor,
            "poses": [pose.to_dict() for pose in self.poses],
        }

    @classmethod
    def from_dict(cls, raw: object) -> StitchReport:
        if not isinstance(raw, dict):
            raise HarnessError("stitch report must be an object")
        schema = raw.get("schema", SCHEMA_STITCH)
        if schema != SCHEMA_STITCH:
            raise HarnessError(f"stitch report schema must be {SCHEMA_STITCH}")
        poses_raw = raw.get("poses")
        if not isinstance(poses_raw, list) or not poses_raw:
            raise HarnessError("stitch report needs a non-empty poses list")
        try:
            anchor = int(raw.get("anchor", 0))
            case_id = str(raw["case_id"])
            method = str(raw["method"])
        except (KeyError, TypeError, ValueError) as exc:
            raise HarnessError(f"bad stitch report: {exc}") from exc
        return cls(
            case_id=case_id,
            method=method,
            anchor=anchor,
            poses=tuple(Pose.from_dict(item) for item in poses_raw),
        )


@dataclass(frozen=True)
class ExtractorFrameReport:
    index: int
    t_start: float
    t_end: float
    label: str
    hold_id: int
    flags: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "index": self.index,
            "t_start": self.t_start,
            "t_end": self.t_end,
            "label": self.label,
            "hold_id": self.hold_id,
            "flags": list(self.flags),
        }


@dataclass(frozen=True)
class ExtractorReport:
    """What an extractor must emit before the catalog row exists.

    ``parent_video_id``, ``t_start`` and ``t_end`` are required. They match the
    catalog fields the extractor contract already uses. This harness does not
    write catalog rows.
    """

    case_id: str
    method: str
    parent_video_id: str
    frames: tuple[ExtractorFrameReport, ...]
    schema: str = SCHEMA_EXTRACTOR

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": self.schema,
            "case_id": self.case_id,
            "method": self.method,
            "parent_video_id": self.parent_video_id,
            "frames": [frame.to_dict() for frame in self.frames],
        }

    @classmethod
    def from_dict(cls, raw: object) -> ExtractorReport:
        if not isinstance(raw, dict):
            raise HarnessError("extractor report must be an object")
        if raw.get("schema", SCHEMA_EXTRACTOR) != SCHEMA_EXTRACTOR:
            raise HarnessError(f"extractor report schema must be {SCHEMA_EXTRACTOR}")
        frames_raw = raw.get("frames")
        if not isinstance(frames_raw, list) or not frames_raw:
            raise HarnessError("extractor report needs a non-empty frames list")
        try:
            parent = str(raw["parent_video_id"])
            case_id = str(raw["case_id"])
            method = str(raw["method"])
        except (KeyError, TypeError, ValueError) as exc:
            raise HarnessError(f"bad extractor report: {exc}") from exc
        if not parent:
            raise HarnessError("parent_video_id is required")
        frames: list[ExtractorFrameReport] = []
        for item in frames_raw:
            if not isinstance(item, dict):
                raise HarnessError("extractor frame must be an object")
            try:
                label = str(item["label"])
                t_start = float(item["t_start"])
                t_end = float(item["t_end"])
                index = int(item["index"])
                hold_id = int(item["hold_id"])
            except (KeyError, TypeError, ValueError) as exc:
                raise HarnessError(f"bad extractor frame: {exc}") from exc
            if label not in LABELS:
                raise HarnessError(f"unknown extractor label {label!r}")
            if not t_start < t_end:
                raise HarnessError("t_start must be < t_end")
            flags_raw = item.get("flags", [])
            if not isinstance(flags_raw, list) or not all(isinstance(flag, str) for flag in flags_raw):
                raise HarnessError("flags must be a list of strings")
            unknown = [flag for flag in flags_raw if flag not in QUALITY_FLAGS]
            if unknown:
                raise HarnessError(f"unknown quality flags: {unknown}")
            frames.append(
                ExtractorFrameReport(
                    index=index,
                    t_start=t_start,
                    t_end=t_end,
                    label=label,
                    hold_id=hold_id,
                    flags=tuple(flags_raw),
                )
            )
        return cls(case_id=case_id, method=method, parent_video_id=parent, frames=tuple(frames))


@dataclass
class Gate:
    name: str
    passed: bool
    kind: str
    value: float | None = None
    threshold: float | None = None
    detail: str = ""
    advisory: bool = False

    def to_dict(self) -> dict[str, object]:
        return {
            "name": self.name,
            "passed": self.passed,
            "kind": self.kind,
            "value": self.value,
            "threshold": self.threshold,
            "detail": self.detail,
            "advisory": self.advisory,
        }


@dataclass
class CaseScore:
    case_id: str
    method: str
    passed: bool
    gates: list[Gate] = field(default_factory=list)
    human_score: int | None = None
    translation_rmse: float | None = None
    scale_error: float | None = None
    failed_vetoes: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "schema": SCHEMA_SCORE,
            "case_id": self.case_id,
            "method": self.method,
            "passed": self.passed,
            "human_score": self.human_score,
            "translation_rmse": self.translation_rmse,
            "scale_error": self.scale_error,
            "failed_vetoes": list(self.failed_vetoes),
            "notes": list(self.notes),
            "gates": [gate.to_dict() for gate in self.gates],
        }
