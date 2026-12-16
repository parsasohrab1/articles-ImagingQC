"""Scalar image features and a one-class Mahalanobis score.

Features are computed on a grey image scaled to [0, 1]. Brightness and
contrast are left in the image: values are not min-max normalised per image.
"""

from __future__ import annotations

import numpy as np

LAP = np.array([[0.0, 1.0, 0.0], [1.0, -4.0, 1.0], [0.0, 1.0, 0.0]])
AERATED_THRESHOLD = 0.40
FEATURE_NAMES = (
    "mean",
    "std",
    "percentile_range",
    "log_laplacian_variance",
    "log_laplacian_mad",
    "entropy",
    "aerated_fraction",
    "left_right_asymmetry",
)


def _conv3(img: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    padded = np.pad(img, 1, mode="reflect")
    out = np.zeros(img.shape, dtype=float)
    height, width = img.shape
    for i in range(3):
        for j in range(3):
            out += kernel[i, j] * padded[i : i + height, j : j + width]
    return out


def features(img: np.ndarray) -> np.ndarray:
    """Eight quality features. ``img`` is a 2-D array on [0, 1]."""
    x = np.asarray(img, dtype=float)
    lap = _conv3(x, LAP)
    hist, _ = np.histogram(x, bins=32, range=(0.0, 1.0))
    p = hist / max(int(hist.sum()), 1)
    entropy = -np.sum(p[p > 0] * np.log2(p[p > 0]))
    q1, q99 = np.percentile(x, [1, 99])
    mad = 1.4826 * np.median(np.abs(lap - np.median(lap)))
    mid = x.shape[1] // 2
    asymmetry = abs(float(x[:, :mid].mean()) - float(x[:, mid:].mean()))
    return np.array(
        [
            x.mean(),
            x.std(),
            q99 - q1,
            np.log(lap.var() + 1e-9),
            np.log(mad + 1e-6),
            entropy,
            float((x < AERATED_THRESHOLD).mean()),
            asymmetry,
        ]
    )


class MahalanobisQC:
    """One-class score. Higher means further from the reference class."""

    def fit(self, matrix: np.ndarray, ridge: float = 1e-3) -> "MahalanobisQC":
        self.mu = matrix.mean(axis=0)
        cov = np.cov(matrix.T) + ridge * np.eye(matrix.shape[1])
        self.precision = np.linalg.inv(cov)
        return self

    def score(self, matrix: np.ndarray) -> np.ndarray:
        delta = np.asarray(matrix, dtype=float) - self.mu
        return np.einsum("ij,jk,ik->i", delta, self.precision, delta)

    def calibrate(self, scores: np.ndarray, alpha: float = 0.05) -> "MahalanobisQC":
        ordered = np.sort(np.asarray(scores, dtype=float))
        n = len(ordered)
        k = int(np.ceil((n + 1) * (1 - alpha)))
        self.threshold = float(ordered[min(k, n) - 1])
        self.alpha = float(alpha)
        return self

    def flag(self, scores: np.ndarray) -> np.ndarray:
        return np.asarray(scores, dtype=float) > self.threshold


def gaussian_blur(img: np.ndarray, sigma: float) -> np.ndarray:
    radius = max(1, int(3 * sigma))
    axis = np.arange(-radius, radius + 1)
    kernel = np.exp(-(axis**2) / (2 * sigma**2))
    kernel /= kernel.sum()
    padded = np.pad(img, radius, mode="reflect")
    tmp = np.apply_along_axis(lambda row: np.convolve(row, kernel, mode="valid"), 1, padded)
    return np.apply_along_axis(lambda col: np.convolve(col, kernel, mode="valid"), 0, tmp)
