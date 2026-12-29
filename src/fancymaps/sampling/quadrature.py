"""The smallest weighted sample of a polygon's cells that keeps its means."""
from __future__ import annotations

from typing import Optional, Tuple

import numpy as np
from scipy.optimize import nnls

SUM_ROW = 10.0      # weight of the condition that the weights add up to 1, against columns in units of the tolerance
CANDIDATES = 240    # cells of a big polygon that are looked at (spread over its people along the first key)


def _spread(w: np.ndarray, key: np.ndarray, n: int) -> np.ndarray:
    """``n`` cells at equal weight steps along ``key``."""
    o = np.argsort(key, kind="stable")
    cum = np.cumsum(w[o])
    return np.unique(o[np.minimum(np.searchsorted(cum, cum[-1] * (np.arange(n) + 0.5) / n), len(o) - 1)])


def pick(values: np.ndarray, weight: np.ndarray, tol: float, have: Optional[np.ndarray] = None, key: Optional[np.ndarray] = None, min_rows: int = 1,
         max_rows: Optional[int] = None) -> Tuple[np.ndarray, np.ndarray, float]:
    """Cells and weight shares keeping every column mean within ``tol`` (Caratheodory).

    Args:
        values: ``(cells, columns)``.
        weight: Weight per cell, positive.
        tol: Largest error of a mean.
        have: Cells already chosen.
        key: Order to draw candidates from.
        min_rows: Fewest cells.
        max_rows: Most cells.

    Returns:
        ``(positions, shares, error)``.
    """
    v, w = np.asarray(values, np.float64), np.asarray(weight, np.float64)
    n, c = v.shape
    full = (w @ v) / w.sum()
    have = np.zeros(0, np.int64) if have is None else np.asarray(have, np.int64)
    if n > CANDIDATES:
        cand = np.unique(np.r_[have, _spread(w, v[:, 0] if key is None else np.asarray(key), CANDIDATES)])
    else:
        cand = np.arange(n)
    a = np.vstack([(v[cand] - full).T / tol, np.full(len(cand), SUM_ROW)])     # the target is the origin: (value - mean) / tol
    b = np.zeros(c + 1)
    b[-1] = SUM_ROW
    limit = min(len(cand), max(min_rows, max_rows or c + 1))
    act = np.searchsorted(cand, have) if len(have) else np.array([int(np.argmin((a[:-1] ** 2).sum(0)))])
    norm = np.sqrt((a ** 2).sum(0))
    used = np.zeros(len(cand), bool)
    used[act] = True
    n_new = 0 if len(have) else 1
    while True:
        x, _ = nnls(a[:, act], b)
        s = x.sum()
        r = b - a[:, act] @ x
        err = float(np.abs(a[:-1][:, act] @ x / s).max() * tol) if s > 0 else np.inf
        rows = int((x > 0).sum())
        if (err <= tol and rows >= min(min_rows, len(cand))) or used.all() or n_new >= limit:
            break
        g = np.where(used, -np.inf, (a.T @ r) / norm)     # the cell that takes most off what is left
        if err <= tol:     # within the tolerance but few cells: add the ones farthest from those taken
            d = ((a[:-1, :, None] - a[:-1][:, None, act]) ** 2).sum(0).min(1)
            g = np.where(used, -np.inf, d)
        j = int(np.argmax(g))
        act = np.r_[act, j]
        used[j] = True
        n_new += 1
        if err <= tol:     # spread the people over the cells taken instead of leaving the new ones without any: the nearest cell, then the smallest correction that restores the means
            near = act[((a[:-1, :, None] - a[:-1][:, None, act]) ** 2).sum(0).argmin(1)]
            x0 = np.bincount(near, weights=w[cand] / w[cand].sum(), minlength=len(cand))[act]
            x = _correct(a[:, act], b, x0)
            if len(act) >= min(min_rows, len(cand)):
                s = x.sum()
                e2 = float(np.abs(a[:-1][:, act] @ x / s).max() * tol)
                if e2 <= tol:
                    err = e2
                    break
    keep = x > 0
    return cand[act[keep]], x[keep] / x[keep].sum(), err


def _correct(a: np.ndarray, b: np.ndarray, x0: np.ndarray, strength: float = 0.05) -> np.ndarray:
    """Non-negative ``x`` solving ``a x = b`` near ``x0``."""
    k = strength * SUM_ROW
    return nnls(np.vstack([a, k * np.eye(len(x0))]), np.r_[b, k * x0])[0]
