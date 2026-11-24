"""Grouped CV, cumulative-link ordinal baseline, and conformal abstention.

Pure NumPy (zero scipy/sklearn dependencies). Advisory only: outputs rank,
flag, prediction set, and abstention status; never auto-rejects media.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Sequence

import numpy as np

SCORE_CLASSES: tuple[int, ...] = (0, 1, 2, 3, 4)


def _sigmoid(z: np.ndarray) -> np.ndarray:
    clipped = np.clip(z, -30.0, 30.0)
    return 1.0 / (1.0 + np.exp(-clipped))


def _fit_binary_logistic_l2(
    x: np.ndarray,
    y_bin: np.ndarray,
    *,
    l2: float = 1.0,
    max_iter: int = 35,
    tol: float = 1e-6,
) -> tuple[np.ndarray, float]:
    """L2-regularized binary logistic regression via damped Newton-IRLS."""
    n, d = x.shape
    pos = float(y_bin.sum())
    if pos <= 0.0:
        return np.zeros(d, dtype=np.float64), -12.0
    if pos >= float(n):
        return np.zeros(d, dtype=np.float64), 12.0

    # Augment with intercept column at index 0 (unpenalized).
    xa = np.hstack([np.ones((n, 1), dtype=np.float64), x])
    w = np.zeros(d + 1, dtype=np.float64)
    p0 = min(max(pos / float(n), 1e-4), 1.0 - 1e-4)
    w[0] = math.log(p0 / (1.0 - p0))

    reg = np.eye(d + 1, dtype=np.float64) * float(l2)
    reg[0, 0] = 1e-6  # tiny numerical stabilizer on intercept

    for _ in range(max_iter):
        logits = xa @ w
        probs = _sigmoid(logits)
        weights = np.clip(probs * (1.0 - probs), 1e-6, 0.25)
        grad = xa.T @ (probs - y_bin)
        grad[1:] += l2 * w[1:]
        hess = (xa.T * weights) @ xa + reg
        try:
            step = np.linalg.solve(hess, grad)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(hess, grad, rcond=None)[0]
        w_new = w - step
        if float(np.max(np.abs(step))) < tol:
            w = w_new
            break
        w = w_new
    return w[1:].copy(), float(w[0])


def group_kfold_splits(groups: Sequence[str], *, n_splits: int = 5) -> list[tuple[np.ndarray, np.ndarray]]:
    """Deterministic GroupKFold packing distinct ``source_group``s across folds.

    Guarantees zero group overlap between training and validation indices.
    """
    by_group: dict[str, list[int]] = {}
    for idx, g in enumerate(groups):
        by_group.setdefault(str(g), []).append(idx)
    unique_groups = sorted(by_group.keys(), key=lambda g: (-len(by_group[g]), g))
    if len(unique_groups) < 2:
        raise ValueError(f"need at least 2 distinct source groups for grouped CV, got {len(unique_groups)}")
    k = min(max(2, int(n_splits)), len(unique_groups))
    fold_bins: list[list[int]] = [[] for _ in range(k)]
    for g in unique_groups:
        target = min(range(k), key=lambda f: (len(fold_bins[f]), f))
        fold_bins[target].extend(by_group[g])

    all_idx = set(range(len(groups)))
    splits: list[tuple[np.ndarray, np.ndarray]] = []
    for f in range(k):
        val_list = sorted(fold_bins[f])
        train_list = sorted(all_idx - set(val_list))
        splits.append((np.asarray(train_list, dtype=np.int64), np.asarray(val_list, dtype=np.int64)))
    return splits


@dataclass
class AdvisoryPrediction:
    predicted_score: int
    rank_score: float
    class_probs: list[float]
    prediction_set: list[int]
    abstain: bool
    abstain_reason: str
    advisory_flag: str
    max_abs_z: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "predicted_score": self.predicted_score,
            "rank_score": round(self.rank_score, 4),
            "class_probs": [round(p, 4) for p in self.class_probs],
            "prediction_set": list(self.prediction_set),
            "abstain": self.abstain,
            "abstain_reason": self.abstain_reason,
            "advisory_flag": self.advisory_flag,
            "max_abs_z": round(self.max_abs_z, 3),
        }


class OrdinalJudge:
    """Cumulative-link ordinal logistic regression for 0-4 coherence scores."""

    def __init__(self, *, l2: float = 2.0) -> None:
        self.l2 = float(l2)
        self.mean_: np.ndarray | None = None
        self.scale_: np.ndarray | None = None
        self.weights_: list[tuple[np.ndarray, float]] = []

    def _standardize(self, x: np.ndarray) -> np.ndarray:
        assert self.mean_ is not None and self.scale_ is not None
        return (x - self.mean_) / self.scale_

    def fit(self, x: np.ndarray, y: np.ndarray) -> OrdinalJudge:
        x_arr = np.asarray(x, dtype=np.float64)
        y_arr = np.asarray(y, dtype=np.int64)
        if x_arr.ndim != 2 or x_arr.shape[0] != y_arr.shape[0]:
            raise ValueError("x must be 2D matching length of y")
        self.mean_ = x_arr.mean(axis=0)
        std = x_arr.std(axis=0)
        self.scale_ = np.where(std > 1e-6, std, 1.0)
        xz = self._standardize(x_arr)

        # Fit K-1 cumulative binary thresholds: P(y > c | x) for c in 0, 1, 2, 3.
        self.weights_ = []
        for threshold in (0, 1, 2, 3):
            y_bin = (y_arr > threshold).astype(np.float64)
            w, b = _fit_binary_logistic_l2(xz, y_bin, l2=self.l2)
            self.weights_.append((w, b))
        return self

    def max_abs_z(self, x: np.ndarray) -> np.ndarray:
        xz = self._standardize(np.asarray(x, dtype=np.float64))
        return np.max(np.abs(xz), axis=1)

    def predict_proba(self, x: np.ndarray) -> np.ndarray:
        xz = self._standardize(np.asarray(x, dtype=np.float64))
        n = xz.shape[0]
        cum = np.zeros((n, 4), dtype=np.float64)
        for idx, (w, b) in enumerate(self.weights_):
            cum[:, idx] = _sigmoid(xz @ w + b)
        # Enforce non-increasing cumulative probabilities: P(y > 0) >= P(y > 1) >= ...
        for idx in range(1, 4):
            cum[:, idx] = np.minimum(cum[:, idx], cum[:, idx - 1])
        probs = np.zeros((n, 5), dtype=np.float64)
        probs[:, 0] = 1.0 - cum[:, 0]
        probs[:, 1] = cum[:, 0] - cum[:, 1]
        probs[:, 2] = cum[:, 1] - cum[:, 2]
        probs[:, 3] = cum[:, 2] - cum[:, 3]
        probs[:, 4] = cum[:, 3]
        probs = np.clip(probs, 1e-9, 1.0)
        probs /= probs.sum(axis=1, keepdims=True)
        return probs

    def predict_rank(self, x: np.ndarray) -> np.ndarray:
        probs = self.predict_proba(x)
        classes = np.asarray(SCORE_CLASSES, dtype=np.float64)
        return probs @ classes


class ConformalAbstainer:
    """Distribution-free split/grouped conformal abstention over 0-4 classes."""

    def __init__(
        self,
        *,
        alpha: float = 0.15,
        max_set_size: int = 2,
        ood_z_limit: float = 6.0,
    ) -> None:
        self.alpha = float(alpha)
        self.max_set_size = int(max_set_size)
        self.ood_z_limit = float(ood_z_limit)
        self.q_hat_: float = 1.0

    def calibrate(self, probs: np.ndarray, y_true: np.ndarray) -> ConformalAbstainer:
        p = np.asarray(probs, dtype=np.float64)
        y = np.asarray(y_true, dtype=np.int64)
        n = int(y.shape[0])
        if n == 0:
            self.q_hat_ = 1.0
            return self
        scores = np.asarray([1.0 - float(p[i, int(y[i])]) for i in range(n)], dtype=np.float64)
        order = np.sort(scores)
        level = min(n, max(1, int(math.ceil((n + 1) * (1.0 - self.alpha)))))
        self.q_hat_ = float(order[level - 1])
        return self

    def predict_one(self, probs_row: np.ndarray, *, max_abs_z: float) -> AdvisoryPrediction:
        probs = [float(v) for v in probs_row]
        rank_score = sum(k * probs[k] for k in SCORE_CLASSES)
        pred_score = int(round(rank_score))
        pred_set = [k for k in SCORE_CLASSES if (1.0 - probs[k]) <= self.q_hat_ + 1e-12]

        abstain = False
        reason = ""
        if max_abs_z > self.ood_z_limit:
            abstain = True
            reason = f"out_of_distribution (max |z|={max_abs_z:.2f} > {self.ood_z_limit:.1f})"
        elif len(pred_set) == 0:
            abstain = True
            reason = "empty_conformal_set"
        elif len(pred_set) > self.max_set_size:
            abstain = True
            reason = f"wide_conformal_set ({len(pred_set)} > {self.max_set_size})"

        if abstain:
            flag = "ABSTAIN_OWNER_EYES"
        elif rank_score < 2.0:
            flag = "FLAG_LOW"
        elif rank_score < 3.0:
            flag = "REVIEW_BORDERLINE"
        else:
            flag = "LIKELY_OK"

        return AdvisoryPrediction(
            predicted_score=pred_score,
            rank_score=rank_score,
            class_probs=probs,
            prediction_set=pred_set,
            abstain=abstain,
            abstain_reason=reason,
            advisory_flag=flag,
            max_abs_z=max_abs_z,
        )


def _rankdata(values: np.ndarray) -> np.ndarray:
    """Average-tie ranking in pure NumPy."""
    n = int(values.shape[0])
    order = np.argsort(values, kind="mergesort")
    sorted_vals = values[order]
    ranks = np.empty(n, dtype=np.float64)
    i = 0
    while i < n:
        j = i + 1
        while j < n and sorted_vals[j] == sorted_vals[i]:
            j += 1
        avg_rank = 0.5 * (i + j - 1) + 1.0
        ranks[order[i:j]] = avg_rank
        i = j
    return ranks


def spearman_corr(y_true: np.ndarray, y_score: np.ndarray) -> float:
    a = _rankdata(np.asarray(y_true, dtype=np.float64))
    b = _rankdata(np.asarray(y_score, dtype=np.float64))
    a0 = a - a.mean()
    b0 = b - b.mean()
    denom = float(np.sqrt(np.dot(a0, a0) * np.dot(b0, b0)))
    if denom < 1e-12:
        return 0.0
    return float(np.dot(a0, b0) / denom)


def pairwise_concordance(y_true: np.ndarray, y_score: np.ndarray) -> float:
    """Fraction of strictly ordered (y_i > y_j) pairs ranked in the right order."""
    yt = np.asarray(y_true, dtype=np.float64)
    ys = np.asarray(y_score, dtype=np.float64)
    n = int(yt.shape[0])
    concordant = 0.0
    total = 0
    for i in range(n):
        for j in range(i + 1, n):
            if yt[i] == yt[j]:
                continue
            total += 1
            diff = (ys[i] - ys[j]) * (1.0 if yt[i] > yt[j] else -1.0)
            if diff > 1e-9:
                concordant += 1.0
            elif abs(diff) <= 1e-9:
                concordant += 0.5
    return concordant / total if total > 0 else 0.0


@dataclass
class GroupedCVResult:
    n_samples: int
    n_groups: int
    n_folds: int
    mae: float
    spearman: float
    concordance: float
    within_one_acc: float
    conformal_coverage: float
    abstain_rate: float
    q_hat: float
    oof_ranks: list[float] = field(default_factory=list)
    oof_predictions: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "n_samples": self.n_samples,
            "n_groups": self.n_groups,
            "n_folds": self.n_folds,
            "mae": round(self.mae, 4),
            "spearman": round(self.spearman, 4),
            "concordance": round(self.concordance, 4),
            "within_one_acc": round(self.within_one_acc, 4),
            "conformal_coverage": round(self.conformal_coverage, 4),
            "abstain_rate": round(self.abstain_rate, 4),
            "q_hat": round(self.q_hat, 4),
        }


def run_grouped_cv(
    x: np.ndarray,
    y: np.ndarray,
    groups: Sequence[str],
    *,
    n_splits: int = 5,
    l2: float = 2.0,
    alpha: float = 0.15,
    max_set_size: int = 2,
    ood_z_limit: float = 6.0,
) -> GroupedCVResult:
    """Run leakage-free GroupKFold CV + out-of-fold conformal calibration."""
    x_arr = np.asarray(x, dtype=np.float64)
    y_arr = np.asarray(y, dtype=np.int64)
    splits = group_kfold_splits(groups, n_splits=n_splits)
    n = int(y_arr.shape[0])
    oof_probs = np.zeros((n, 5), dtype=np.float64)
    oof_z = np.zeros(n, dtype=np.float64)

    for train_idx, val_idx in splits:
        # Assert zero source-group leakage.
        train_groups = {groups[i] for i in train_idx}
        val_groups = {groups[i] for i in val_idx}
        assert train_groups.isdisjoint(val_groups), "source_group leaked across folds"
        model = OrdinalJudge(l2=l2).fit(x_arr[train_idx], y_arr[train_idx])
        oof_probs[val_idx] = model.predict_proba(x_arr[val_idx])
        oof_z[val_idx] = model.max_abs_z(x_arr[val_idx])

    # Cross-conformal evaluation: calibrate each fold strictly on the OTHER folds' OOF probs.
    oof_preds: list[AdvisoryPrediction | None] = [None] * n
    covered = 0
    abstained = 0
    for train_idx, val_idx in splits:
        abstainer = ConformalAbstainer(
            alpha=alpha, max_set_size=max_set_size, ood_z_limit=ood_z_limit
        ).calibrate(oof_probs[train_idx], y_arr[train_idx])
        for idx in val_idx:
            pred = abstainer.predict_one(oof_probs[idx], max_abs_z=float(oof_z[idx]))
            oof_preds[idx] = pred
            if int(y_arr[idx]) in pred.prediction_set:
                covered += 1
            if pred.abstain:
                abstained += 1

    # Global OOF q_hat for reporting.
    global_cal = ConformalAbstainer(
        alpha=alpha, max_set_size=max_set_size, ood_z_limit=ood_z_limit
    ).calibrate(oof_probs, y_arr)

    final_preds = [p for p in oof_preds if p is not None]
    ranks = np.asarray([p.rank_score for p in final_preds], dtype=np.float64)
    discrete = np.asarray([p.predicted_score for p in final_preds], dtype=np.int64)
    mae = float(np.mean(np.abs(ranks - y_arr)))
    within_one = float(np.mean(np.abs(discrete - y_arr) <= 1))

    return GroupedCVResult(
        n_samples=n,
        n_groups=len(set(groups)),
        n_folds=len(splits),
        mae=mae,
        spearman=spearman_corr(y_arr, ranks),
        concordance=pairwise_concordance(y_arr, ranks),
        within_one_acc=within_one,
        conformal_coverage=covered / float(n),
        abstain_rate=abstained / float(n),
        q_hat=global_cal.q_hat_,
        oof_ranks=[float(r) for r in ranks],
        oof_predictions=[p.to_dict() for p in final_preds],
    )
