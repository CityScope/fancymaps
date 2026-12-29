"""A sample of an area's cells that keeps its means and distributions."""
from __future__ import annotations

from typing import Dict, Optional, Tuple

import numpy as np


def _split(x: np.ndarray, w: np.ndarray, n: int) -> np.ndarray:
    """Splits the cells into ``n`` similar groups of equal weight."""
    group = np.zeros(len(x), np.int64)
    todo, out = [(np.arange(len(x)), n)], 0
    while todo:
        i, k = todo.pop()
        if k <= 1 or len(i) <= 1:
            group[i] = out
            out += 1
            continue
        v = x[i]
        mu = np.average(v, axis=0, weights=w[i])
        col = int(np.argmax((w[i][:, None] * (v - mu) ** 2).sum(0)))
        o = np.argsort(v[:, col], kind="stable")
        cum = np.cumsum(w[i][o])
        a = k // 2
        cut = int(np.clip(np.searchsorted(cum, cum[-1] * a / k) + 1, 1, len(i) - 1))
        todo += [(i[o[:cut]], a), (i[o[cut:]], k - a)]
    return group


def calibrate(values: np.ndarray, weight: np.ndarray, target: np.ndarray, rounds: int = 25, bounds: tuple = (0.25, 4.0), ridge: float = 1e-6) -> np.ndarray:
    """Weights nearest to ``weight`` whose column means are ``target``.

    Args:
        values: ``(rows, columns)``.
        weight: Starting weights.
        target: Means wanted.
        rounds: Most iterations.
        bounds: Lowest and highest factor per weight.
        ridge: Regularisation.

    Returns:
        The new weights, same total.
    """
    w0 = np.asarray(weight, np.float64)
    x = np.asarray(values, np.float64) - target
    sd = np.sqrt((w0[:, None] * x ** 2).sum(0) / w0.sum())
    x = np.column_stack([x[:, sd > 1e-12] / sd[sd > 1e-12], np.ones(len(w0))])
    goal = np.zeros(x.shape[1])
    goal[-1] = w0.sum()
    w = w0.copy()
    lo, hi = (np.broadcast_to(np.asarray(b, np.float64), w0.shape) for b in bounds)
    for _ in range(rounds):
        free = (w > lo * w0 * 1.0001) & (w < hi * w0 * 0.9999)
        gap = goal - x.T @ w
        if np.abs(gap[:-1]).max(initial=0.0) < 1e-6 * w0.sum():
            break
        xf = x[free]
        lam = np.linalg.solve((xf * w0[free][:, None]).T @ xf + ridge * w0.sum() * np.eye(x.shape[1]), gap)
        w[free] = np.clip(w[free] + w0[free] * (xf @ lam), (lo * w0)[free], (hi * w0)[free])
    return w * (w0.sum() / w.sum())


def area_sample(values: Dict[str, np.ndarray], weight: np.ndarray, n: int = 4000, split_on: Optional[Dict[str, float]] = None) -> Tuple[np.ndarray, np.ndarray]:
    """At most ``n`` cells standing for all cells.

    Args:
        values: ``column -> value per cell``.
        weight: Weight per cell; zero is left out.
        n: Sample size.
        split_on: ``column -> importance`` of its distribution.

    Returns:
        ``(positions, weights)``.
    """
    w = np.nan_to_num(np.asarray(weight, np.float64))
    idx = np.flatnonzero(w > 0)
    if len(idx) <= n:
        return idx, w[idx]
    cols, imp = [], []
    for k, v in values.items():
        v = np.asarray(v, np.float64)[idx]
        ok = np.isfinite(v)
        if ok.mean() < 0.02 or np.std(v[ok]) <= 0:
            continue
        mean = np.average(v[ok], weights=w[idx][ok])
        cols.append(np.where(ok, v, mean))
        imp.append(1.0 if split_on is None else split_on.get(k, 0.15))
    if not cols:
        cols, imp = [w[idx]], [1.0]
    v, wi = np.column_stack(cols), w[idx]
    rank = np.argsort(np.argsort(v, axis=0, kind="stable"), axis=0) / max(len(v) - 1, 1)     # ranks: a long tail does not take all the groups
    x = rank * np.asarray(imp)
    sure = np.zeros(len(wi), bool)      # a cell with more people than a group would have is taken itself; the other cells share the rows left
    while True:
        more = ~sure & (wi > wi[~sure].sum() / max(n - sure.sum(), 1))
        if not more.any() or sure.sum() + more.sum() >= n:
            break
        sure |= more
    rest = np.flatnonzero(~sure)
    g = np.empty(len(wi), np.int64)
    part = _split(x[rest], wi[rest], n - int(sure.sum()))
    g[rest] = part
    g[sure] = part.max() + 1 + np.arange(sure.sum())
    m = int(g.max()) + 1
    wg = np.bincount(g, wi, m)
    mean = np.stack([np.bincount(g, wi * x[:, c], m) for c in range(x.shape[1])], 1) / wg[:, None]
    d = ((x - mean[g]) ** 2).sum(1)
    o = np.lexsort((d, g))
    first = o[np.r_[0, np.flatnonzero(np.diff(g[o])) + 1]]     # the cell nearest to its group's mean
    kept = sure[first]                 # these stand for themselves only: their weight is their people
    main = [c for c, i in enumerate(imp) if i >= max(imp)]
    steps = [(v[:, c] <= q).astype(np.float64) for c in main for q in np.unique(np.quantile(v[:, c], np.linspace(0.1, 0.95, 12)))]     # the distribution of the main columns, not only their mean
    bounds = (np.where(kept, 1.0, 0.25), np.where(kept, 1.0, 4.0))
    lead = np.column_stack([v[:, main], *steps]) if len(main) <= 4 else v[:, main]
    out = calibrate(np.column_stack([v, lead])[first], wg, np.r_[(wi @ v), (wi @ lead)] / wi.sum(), bounds=bounds)
    gap = lambda w: np.abs(w @ lead[first] / w.sum() - wi @ lead / wi.sum()) / np.maximum(lead.std(0), 1e-12)   # noqa: E731
    if gap(out).max() > 0.005:         # hundreds of columns of few cells each can pull the weights apart: the main columns come first
        out = calibrate(lead[first], wg, wi @ lead / wi.sum(), bounds=bounds)
    return idx[first], out
