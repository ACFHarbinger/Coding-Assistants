"""Robust sparse pose-graph solver with hard anchor-frame gauge elimination (#143).

Decouples isotropic log-scale and 2D translation into exact linear least-squares
problems over the ``(N - 1)`` non-anchor frames, solved via Huber -> GNC-GM
(Graduated Non-Convexity Geman-McClure) IRLS.
"""

from __future__ import annotations

import dataclasses
import math

import numpy as np

from .fft_align import PairAlignment


@dataclasses.dataclass(frozen=True)
class SolvedPose:
    tx: float
    ty: float
    scale: float


@dataclasses.dataclass(frozen=True)
class EdgeDiagnostic:
    src_index: int
    dst_index: int
    span: int
    source: str
    valid: bool
    inlier: bool
    residual_px: float | None
    weight_x: float
    weight_y: float


@dataclasses.dataclass(frozen=True)
class PoseGraphResult:
    poses: tuple[SolvedPose, ...]
    anchor: int
    used_edges: int
    inlier_edges: int
    mean_residual_px: float
    edge_diagnostics: tuple[EdgeDiagnostic, ...] = ()


def _solve_scalar_graph_irls(
    n_frames: int,
    anchor: int,
    edges: list[tuple[int, int, float, float]],
    *,
    huber_delta: float,
    gnc_c: float,
    n_huber_iters: int = 6,
    n_gnc_stages: int = 5,
) -> tuple[np.ndarray, np.ndarray]:
    """Solve ``x[j] - x[i] = obs`` with hard gauge ``x[anchor] = 0`` via Huber -> GNC-GM."""
    if n_frames <= 1 or not edges:
        return np.zeros(n_frames, dtype=np.float64), np.ones(len(edges), dtype=np.float64)

    var_index = {}
    col = 0
    for idx in range(n_frames):
        if idx != anchor:
            var_index[idx] = col
            col += 1
    m = n_frames - 1

    # Build dense incidence matrix A (E x m) and observation vector b (E,).
    e_count = len(edges)
    A = np.zeros((e_count, m), dtype=np.float64)
    b = np.zeros(e_count, dtype=np.float64)
    prior_w = np.zeros(e_count, dtype=np.float64)
    for k, (i, j, obs, w_k) in enumerate(edges):
        if i != anchor:
            A[k, var_index[i]] = -1.0
        if j != anchor:
            A[k, var_index[j]] = 1.0
        b[k] = obs
        prior_w[k] = max(w_k, 1e-4)

    def _wls(weights: np.ndarray) -> np.ndarray:
        aw = A * weights[:, None]
        H = aw.T @ A + 1e-9 * np.eye(m, dtype=np.float64)
        rhs = aw.T @ b
        try:
            sol = np.linalg.solve(H, rhs)
        except np.linalg.LinAlgError:
            sol = np.linalg.lstsq(H, rhs, rcond=None)[0]
        full = np.zeros(n_frames, dtype=np.float64)
        for idx, c_idx in var_index.items():
            full[idx] = sol[c_idx]
        return full

    weights = prior_w.copy()
    x = _wls(weights)

    # Phase 1: Huber IRLS.
    for _ in range(n_huber_iters):
        resid = np.array([x[j] - x[i] - obs for i, j, obs, _ in edges], dtype=np.float64)
        abs_r = np.abs(resid)
        rob_w = np.where(abs_r <= huber_delta, 1.0, huber_delta / np.maximum(abs_r, 1e-9))
        weights = prior_w * rob_w
        x = _wls(weights)

    # Phase 2: Graduated Non-Convexity Geman-McClure (redescending outlier rejection).
    resid = np.array([x[j] - x[i] - obs for i, j, obs, _ in edges], dtype=np.float64)
    mu = max(16.0, float(np.max(resid * resid)) / max(gnc_c * gnc_c, 1e-9))
    for _ in range(n_gnc_stages):
        resid = np.array([x[j] - x[i] - obs for i, j, obs, _ in edges], dtype=np.float64)
        c2 = mu * gnc_c * gnc_c
        denom = resid * resid + c2
        rob_w = (c2 / np.maximum(denom, 1e-12)) ** 2
        # Never zero out all edges connected to a frame; keep a tiny floor for connectivity.
        weights = prior_w * np.maximum(rob_w, 1e-4)
        x = _wls(weights)
        mu = max(1.0, mu / 2.2)

    return x, weights / np.maximum(prior_w, 1e-9)


def solve_pose_graph(
    n_frames: int,
    alignments: list[PairAlignment],
    *,
    anchor: int = 0,
) -> PoseGraphResult:
    """Solve global ``(tx, ty, scale)`` poses for all frames from pairwise alignments."""
    if n_frames < 1:
        raise ValueError("n_frames must be >= 1")
    if not (0 <= anchor < n_frames):
        raise ValueError(f"anchor {anchor} out of range for {n_frames} frames")

    usable = [a for a in alignments if a.valid]
    if not usable:
        invalid_diags = tuple(
            EdgeDiagnostic(
                src_index=a.src_index,
                dst_index=a.dst_index,
                span=abs(a.dst_index - a.src_index),
                source="adjacent" if abs(a.dst_index - a.src_index) == 1 else "skip",
                valid=False,
                inlier=False,
                residual_px=None,
                weight_x=0.0,
                weight_y=0.0,
            )
            for a in alignments
        )
        return PoseGraphResult(
            poses=tuple(SolvedPose(0.0, 0.0, 1.0) for _ in range(n_frames)),
            anchor=anchor,
            used_edges=0,
            inlier_edges=0,
            mean_residual_px=0.0,
            edge_diagnostics=invalid_diags,
        )

    def _edge_weight(a: PairAlignment) -> float:
        span = max(1, abs(a.dst_index - a.src_index))
        # Quality weight combines NCC peak, PSR, and inverse Huber loss,
        # giving slightly higher weight to clean longer-baseline edges that cancel quantization.
        loss_factor = 1.0 / (1.0 + a.huber_loss / 4.0)
        psr_factor = min(max(a.psr, 0.5), 12.0) / 6.0
        ncc_factor = max(a.ncc_peak, 0.1) ** 2
        return ncc_factor * psr_factor * loss_factor * (1.0 + 0.15 * min(span - 1, 3))

    # Step 1: Log-scale graph: log(s_j) - log(s_i) = log(rel_scale_ij).
    any_zoom = any(a.used_zoom for a in usable)
    if any_zoom:
        scale_edges = [
            (a.src_index, a.dst_index, math.log(max(a.rel_scale, 0.25)), _edge_weight(a))
            for a in usable
        ]
        log_scales, _ = _solve_scalar_graph_irls(
            n_frames,
            anchor,
            scale_edges,
            huber_delta=0.015,
            gnc_c=0.02,
        )
        scales = np.exp(log_scales)
    else:
        scales = np.ones(n_frames, dtype=np.float64)

    # Step 2: Canvas-gauge translation graph:
    # Pairwise ux = s_i * (tx_j - tx_i) => tx_j - tx_i = ux / s_i.
    tx_edges = [
        (a.src_index, a.dst_index, a.ux / float(scales[a.src_index]), _edge_weight(a))
        for a in usable
    ]
    ty_edges = [
        (a.src_index, a.dst_index, a.uy / float(scales[a.src_index]), _edge_weight(a))
        for a in usable
    ]
    tx, wx = _solve_scalar_graph_irls(n_frames, anchor, tx_edges, huber_delta=0.4, gnc_c=0.5)
    ty, wy = _solve_scalar_graph_irls(n_frames, anchor, ty_edges, huber_delta=0.4, gnc_c=0.5)

    residuals = [
        math.hypot(
            (tx[a.dst_index] - tx[a.src_index]) - a.ux / float(scales[a.src_index]),
            (ty[a.dst_index] - ty[a.src_index]) - a.uy / float(scales[a.src_index]),
        )
        for a in usable
    ]
    inliers = sum(1 for k in range(len(usable)) if min(wx[k], wy[k]) >= 0.25)

    usable_pos = {id(a): k for k, a in enumerate(usable)}
    diagnostics: list[EdgeDiagnostic] = []
    for a in alignments:
        span = abs(a.dst_index - a.src_index)
        edge_src = "adjacent" if span == 1 else "skip"
        k = usable_pos.get(id(a))
        if k is None:
            diagnostics.append(
                EdgeDiagnostic(
                    src_index=a.src_index,
                    dst_index=a.dst_index,
                    span=span,
                    source=edge_src,
                    valid=False,
                    inlier=False,
                    residual_px=None,
                    weight_x=0.0,
                    weight_y=0.0,
                )
            )
        else:
            w_x = float(wx[k])
            w_y = float(wy[k])
            diagnostics.append(
                EdgeDiagnostic(
                    src_index=a.src_index,
                    dst_index=a.dst_index,
                    span=span,
                    source=edge_src,
                    valid=True,
                    inlier=min(w_x, w_y) >= 0.25,
                    residual_px=float(residuals[k]),
                    weight_x=w_x,
                    weight_y=w_y,
                )
            )

    poses = tuple(
        SolvedPose(
            tx=0.0 if i == anchor else float(tx[i]),
            ty=0.0 if i == anchor else float(ty[i]),
            scale=1.0 if i == anchor else float(scales[i]),
        )
        for i in range(n_frames)
    )
    return PoseGraphResult(
        poses=poses,
        anchor=anchor,
        used_edges=len(usable),
        inlier_edges=inliers,
        mean_residual_px=float(np.mean(residuals)) if residuals else 0.0,
        edge_diagnostics=tuple(diagnostics),
    )
