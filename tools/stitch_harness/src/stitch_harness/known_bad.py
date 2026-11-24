"""Placeholder catalogue for the old stitcher's known-bad pictures.

The real failures (a duplicated torso, a torn face) live with the old
stitcher's outputs, on the owner's machine, not in this repository. Nothing
here is copied from that tree. Until those files are dropped into the frozen
set, CI reproduces the same *classes* with synthetic mutations and marks
every row ``synthetic_stand_in``.

A known-bad picture fails its structural veto even when the camera poses are
perfect. That is the check the old metric missed.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .cases import Box, SyntheticCase
from .generator import generate
from .image import Image, read_png
from .mutations import duplicate_torso, tear_face

SOURCE_SYNTHETIC = "synthetic_stand_in"
SOURCE_OWNER = "owner_frozen"


@dataclass(frozen=True)
class KnownBadSpec:
    case_id: str
    title: str
    failure: str
    expects_veto: str
    synthetic_case: str
    frozen_dirname: str

    def to_dict(self) -> dict[str, str]:
        return {
            "case_id": self.case_id,
            "title": self.title,
            "failure": self.failure,
            "expects_veto": self.expects_veto,
            "synthetic_case": self.synthetic_case,
            "frozen_dirname": self.frozen_dirname,
            "source": SOURCE_SYNTHETIC,
        }


KNOWN_BAD: tuple[KnownBadSpec, ...] = (
    KnownBadSpec(
        case_id="duplicated_torso",
        title="Duplicated torso",
        failure="A second copy of the torso sits beside the body.",
        expects_veto="duplication",
        synthetic_case="moving_foreground",
        frozen_dirname="duplicated-torso",
    ),
    KnownBadSpec(
        case_id="torn_face",
        title="Torn face",
        failure="The lower half of the face is shifted off the upper half.",
        expects_veto="torn_region",
        synthetic_case="moving_foreground",
        frozen_dirname="torn-face",
    ),
)


def spec_by_id(case_id: str) -> KnownBadSpec:
    for spec in KNOWN_BAD:
        if spec.case_id == case_id:
            return spec
    known = ", ".join(spec.case_id for spec in KNOWN_BAD)
    raise KeyError(f"unknown known-bad case {case_id!r}; expected one of: {known}")


@dataclass(frozen=True)
class KnownBadImage:
    spec: KnownBadSpec
    image: Image
    face_box: Box | None
    torso_box: Box | None
    source: str
    path: Path | None
    synthetic: SyntheticCase

    @property
    def using_owner_clip(self) -> bool:
        return self.source == SOURCE_OWNER


def _synthetic_image(spec: KnownBadSpec, synthetic: SyntheticCase) -> Image:
    clean = synthetic.frames[0].image
    if spec.case_id == "duplicated_torso":
        if synthetic.torso_box is None:
            raise RuntimeError("moving_foreground is expected to have a torso box")
        return duplicate_torso(clean, synthetic.torso_box)
    if spec.case_id == "torn_face":
        if synthetic.face_box is None:
            raise RuntimeError("moving_foreground is expected to have a face box")
        return tear_face(clean, synthetic.face_box)
    raise KeyError(spec.case_id)


def materialize(spec: KnownBadSpec, *, owner_root: Path | None = None, seed: int = 137) -> KnownBadImage:
    """Build the synthetic stand-in, or load the owner's file when it is there.

    ``owner_root`` is the frozen known-bad directory (the parent of
    ``duplicated-torso/`` and ``torn-face/``). A missing file is the normal
    CI state and returns the synthetic stand-in.
    """
    synthetic = generate(spec.synthetic_case, seed=seed)
    owner_path = _owner_png(owner_root, spec) if owner_root is not None else None
    if owner_path is not None:
        # The synthetic face and torso boxes are for the stand-in figure only.
        # An owner clip needs its own boxes before a region veto can run.
        image = read_png(owner_path.read_bytes())
        return KnownBadImage(
            spec=spec,
            image=image,
            face_box=None,
            torso_box=None,
            source=SOURCE_OWNER,
            path=owner_path,
            synthetic=synthetic,
        )
    return KnownBadImage(
        spec=spec,
        image=_synthetic_image(spec, synthetic),
        face_box=synthetic.face_box,
        torso_box=synthetic.torso_box,
        source=SOURCE_SYNTHETIC,
        path=None,
        synthetic=synthetic,
    )


def _owner_png(owner_root: Path, spec: KnownBadSpec) -> Path | None:
    directory = owner_root / spec.frozen_dirname
    if directory.is_file() and directory.suffix.lower() == ".png":
        return directory
    if not directory.is_dir():
        direct = owner_root / f"{spec.frozen_dirname}.png"
        return direct if direct.is_file() else None
    pngs = sorted(directory.glob("*.png"))
    return pngs[0] if pngs else None


def materialize_all(*, owner_root: Path | None = None, seed: int = 137) -> tuple[KnownBadImage, ...]:
    return tuple(materialize(spec, owner_root=owner_root, seed=seed) for spec in KNOWN_BAD)
