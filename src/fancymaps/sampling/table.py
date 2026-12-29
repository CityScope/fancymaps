"""Packs the columns of a sample into a compact JSON payload, one typed array per column (read by ``frontend/sample.js``)."""
from __future__ import annotations

import base64
from typing import Mapping, Optional, Sequence

import numpy as np

from .area import area_sample

ROWS = 4000


def _encode(values: np.ndarray) -> str:
    """A column as base64 of little-endian float32 (NaN = missing)."""
    return base64.b64encode(np.ascontiguousarray(values, dtype="<f4").tobytes()).decode("ascii")


def decode(text: str) -> np.ndarray:
    """The column of :func:`sample_table` back as float32.

    Args:
        text: Base64 text.

    Returns:
        The values.
    """
    return np.frombuffer(base64.b64decode(text), dtype="<f4")


def _columns(data: Mapping[str, Sequence[float]], n: int) -> dict[str, np.ndarray]:
    """Every column as float64 of length ``n``.

    Raises:
        ValueError: A column has another length or holds text.
    """
    out = {}
    for name, values in data.items():
        arr = np.array([np.nan if v is None else v for v in values], dtype=np.float64)
        if arr.shape != (n,):
            raise ValueError(f"column {name!r} has {arr.shape[0]} rows, expected {n}")
        out[name] = arr
    return out


def sample_table(data: Mapping[str, Sequence[float]], weight: str, counts: Sequence[str] = (), lon: Optional[Sequence[float]] = None,
                 lat: Optional[Sequence[float]] = None, ids: Optional[Sequence[str]] = None, rows: int = ROWS) -> dict:
    """The stratified sample of a table of cells, packed by column.

    Every row is a real cell. The weight column of the result holds the amount each row stands for; the other count columns keep their totals, and
    every remaining column is the cell's own value.

    Args:
        data: ``column -> value per cell``; None or NaN is missing.
        weight: Name of the column that weighs the cells (people, area...).
        counts: Columns that are sums over cells.
        lon: Longitude of every cell (to filter by view).
        lat: Latitude of every cell.
        ids: Id of every cell (to filter by selection).
        rows: Size of the sample.

    Returns:
        ``{"n", "weight", "cells", "columns": {name: base64}, "lon", "lat", "ids"}``.

    Raises:
        KeyError: ``weight`` is not a column.
        ValueError: Columns of different lengths, or ``lon`` without ``lat``.
    """
    if weight not in data:
        raise KeyError(f"weight column {weight!r} is not in the data")
    if (lon is None) != (lat is None):
        raise ValueError("lon and lat go together")
    n = len(data[weight])
    cols = _columns(data, n)
    w = np.nan_to_num(cols[weight])
    if (w > 0).sum() <= rows:
        idx, wi = np.arange(n), w
    else:
        sums = {weight, *counts}
        idx, wi = area_sample({k: v for k, v in cols.items() if k not in sums}, w, rows)
    packed = {}
    for name, v in cols.items():
        x = v[idx]
        if name == weight:
            x = wi
        elif name in counts:
            grown = np.nan_to_num(x) * np.where(w[idx] > 0, wi / np.maximum(w[idx], 1e-12), 0.0)
            total = grown.sum()
            x = grown * (np.nansum(v) / total) if total > 0 else grown
        packed[name] = _encode(x)
    out = {"n": int(len(idx)), "cells": int(n), "weight": weight, "columns": packed}
    for key, extra in (("lon", lon), ("lat", lat)):
        if extra is not None:
            out[key] = _encode(np.asarray(extra, dtype=np.float64)[idx])
    if ids is not None:
        out["ids"] = [str(ids[i]) for i in idx]
    return out
