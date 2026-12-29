"""Nested samples: each level reuses the cells of the coarser ones."""
from __future__ import annotations

import multiprocessing
import os
from typing import Callable, Dict, Iterator, Mapping, Optional, Sequence, Tuple

import numpy as np

from .quadrature import pick

#: fewest rows by cells in a unit, so the sample also holds for other values
MIN_ROWS = ((2000, 24), (400, 12), (60, 6), (12, 3), (3, 2), (0, 1))


def h3_parent(ids: np.ndarray, res: int) -> np.ndarray:
    """H3 parents of uint64 cell ids.

    Args:
        ids: Cells.
        res: Parent resolution.
    """
    ids = np.asarray(ids, dtype=np.uint64)
    mask = np.uint64((1 << ((15 - res) * 3)) - 1)
    return (ids & ~np.uint64(0xF << 52)) | np.uint64(res << 52) | mask


def rank_key(scores: Sequence[np.ndarray]) -> np.ndarray:
    """Mean rank (0 to 1) of each cell over the scorings.

    Args:
        scores: Values per cell.
    """
    n = len(scores[0])
    out = np.zeros(n)
    for s in scores:
        s = np.nan_to_num(np.asarray(s, np.float64))
        order = np.argsort(s, kind="stable")
        r = np.empty(n)
        r[order] = np.arange(n) / max(n - 1, 1)
        out += r
    return out / max(len(scores), 1)


def min_rows(cells: int) -> int:
    """Fewest rows of a unit of ``cells`` cells.

    Args:
        cells: Cells in the unit.
    """
    return next(k for n, k in MIN_ROWS if cells > n)


_JOB: tuple = ()     # what the processes of a level read (inherited, not copied)


def _units(a: int, b: int) -> Tuple[np.ndarray, np.ndarray, float]:
    """Chosen cells, their weights and the worst error of units ``a`` to ``b``."""
    order, cut, sc, w, key, chosen, tol, rows = _JOB
    got, people, worst = [], [], 0.0
    for i in range(a, b):
        cells = order[cut[i]:cut[i + 1]]
        if len(cells) == 1:
            got.append(cells)
            people.append(w[cells])
            continue
        pos, share, err = pick(sc[cells], w[cells], tol, have=None if chosen is None else np.flatnonzero(chosen[cells]), key=key[cells], min_rows=rows(len(cells)))
        got.append(cells[pos])
        people.append(share * w[cells].sum())
        worst = max(worst, err)
    return (np.concatenate(got), np.concatenate(people), worst) if got else (np.zeros(0, np.int64), np.zeros(0), 0.0)


def _each(job: tuple, n: int, workers: int) -> Iterator[tuple]:
    """Runs :func:`_units` over all units, in processes when many."""
    global _JOB
    _JOB = job
    workers = workers or max(1, (os.cpu_count() or 2) // 2)
    try:
        if workers == 1 or n < 5000 or not hasattr(os, "fork"):
            yield _units(0, n)
            return
        at = np.linspace(0, n, workers * 8 + 1).astype(int)
        with multiprocessing.get_context("fork").Pool(workers) as pool:
            yield from pool.starmap(_units, list(zip(at[:-1], at[1:])))
    finally:
        _JOB = ()


def build_nested(weight: np.ndarray, key: np.ndarray, target: Optional[np.ndarray], levels: Sequence[Tuple[str, np.ndarray]], tol: float = 1.0,
                 scores: Optional[Mapping[str, np.ndarray]] = None, rows: Callable[[int], int] = min_rows, nested: bool = True, workers: int = 0) -> Dict[str, object]:
    """Nested sample of every unit of every level.

    Args:
        weight: Weight per cell.
        key: Cell order (:func:`rank_key`).
        target: ``(cells, columns)`` to keep when ``scores`` is None.
        levels: ``(name, unit per cell, -1 none)``, coarsest first.
        tol: Largest error of a unit mean.
        scores: ``name -> value per cell``.
        rows: Fewest rows by unit size.
        nested: Reuse coarser cells.
        workers: Processes (0: half the cores).

    Returns:
        ``{"row", "block", "weights", "error", "levels"}``.
    """
    w = np.asarray(weight, np.float64)
    n = len(w)
    sc = np.nan_to_num(np.column_stack([np.asarray(v, np.float64) for v in scores.values()]) if scores else np.asarray(target, np.float64))
    chosen = np.zeros(n, bool)
    block = np.full(n, -1, np.int64)
    weights: Dict[str, np.ndarray] = {}
    errors: Dict[str, float] = {}
    for j, (name, unit) in enumerate(levels):
        unit = np.where(w > 0, np.asarray(unit), -1)
        wl = np.zeros(n, np.float32)
        worst = 0.0
        idx = np.flatnonzero(unit >= 0)
        order = idx[np.argsort(unit[idx], kind="stable")]
        cut = np.r_[0, np.flatnonzero(np.diff(unit[order])) + 1, len(order)] if len(order) else np.zeros(1, np.int64)
        job = (order, cut, sc, w, key, chosen if nested else None, tol, rows)
        for got, people, err in _each(job, len(cut) - 1, workers):
            chosen[got] = True
            block[got[block[got] < 0]] = j
            wl[got] = people
            worst = max(worst, err)
        weights[name] = wl
        errors[name] = round(worst, 3)
    out = np.flatnonzero(chosen)
    return {"row": out, "block": block[out], "weights": {k: v[out] for k, v in weights.items()}, "error": errors, "levels": [nm for nm, _ in levels]}
