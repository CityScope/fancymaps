"""Zoom range (0 to 25) of each level, one level visible at a time; from feature size, or checked when given."""

from __future__ import annotations

import math
from typing import Any, Dict, Iterable, List, Optional, TYPE_CHECKING, Tuple

if TYPE_CHECKING:
    from geohierarchy.core import GeoHierarchy

MIN_ZOOM = 0
MAX_ZOOM = 25


def assign_resolutions(
    hierarchy: "GeoHierarchy",
    levels: Optional[Iterable[str]] = None,
    method: str = "area",
) -> Dict[str, Tuple[int, int]]:
    """Contiguous zoom ranges partitioning ``[0, 25]``, coarsest level first.

    Levels are sorted by median area or length; bounds are midpoints of ``log10(size)``, rescaled to the zooms.

    Args:
        hierarchy: GeoHierarchy.
        levels: Level names; default all.
        method: Unused, kept for compatibility.

    Returns:
        ``{level: (min_zoom, max_zoom)}``.

    Raises:
        ValueError: No levels, or a level without geometry.
    """
    level_names: List[str] = (
        list(levels) if levels is not None else list(hierarchy.geometries.keys())
    )
    if not level_names:
        raise ValueError("assign_resolutions requires at least one level")

    medians = _medians(hierarchy, level_names)
    return _bin_by_size(medians, MIN_ZOOM, MAX_ZOOM)


def _medians(hierarchy: "GeoHierarchy", level_names: List[str]) -> Dict[str, float]:
    """Median feature size per level."""
    medians: Dict[str, float] = {}
    for name in level_names:
        if name not in hierarchy.geometries:
            raise ValueError(f"Unknown level '{name}'")
        weight_col = hierarchy.geoweight_by[name]
        gdf = hierarchy.geometries[name]
        median = float(gdf[weight_col].median())
        medians[name] = median if median > 0 else 1e-12
    return medians


def _bin_by_size(
    medians: Dict[str, float], zoom_lo: int, zoom_hi: int
) -> Dict[str, Tuple[int, int]]:
    """Log-size binning of ``medians`` onto ``[zoom_lo, zoom_hi]``; the largest gets ``zoom_lo``."""
    ordered = sorted(medians, key=lambda n: medians[n], reverse=True)

    if len(ordered) == 1:
        return {ordered[0]: (zoom_lo, zoom_hi)}

    log_sizes = [math.log10(medians[n]) for n in ordered]

    # Bin edges: one before the first level, one between each consecutive
    # pair (at the midpoint), one after the last level.
    edges = [log_sizes[0] + (log_sizes[0] - log_sizes[1]) / 2]
    for i in range(len(log_sizes) - 1):
        edges.append((log_sizes[i] + log_sizes[i + 1]) / 2)
    edges.append(log_sizes[-1] - (log_sizes[-2] - log_sizes[-1]) / 2)

    # Rescale edges (descending, since size decreases as we go finer) onto
    # [zoom_lo, zoom_hi] ascending.
    lo, hi = edges[-1], edges[0]
    span = hi - lo
    if span <= 0:
        # Degenerate: all levels have (numerically) identical size. Split
        # the zoom range evenly instead of dividing by zero.
        n = len(ordered)
        result = {}
        bounds = [round(zoom_lo + (zoom_hi - zoom_lo) * i / n) for i in range(n + 1)]
        bounds[0], bounds[-1] = zoom_lo, zoom_hi
        for i, name in enumerate(ordered):
            result[name] = (
                bounds[i],
                bounds[i + 1] if i == n - 1 else bounds[i + 1] - 1,
            )
        result[ordered[-1]] = (result[ordered[-1]][0], zoom_hi)
        return result

    def to_zoom(edge_value: float) -> float:
        """Zoom for a feature size."""
        frac = (hi - edge_value) / span  # 0 at coarsest edge, 1 at finest edge
        return zoom_lo + frac * (zoom_hi - zoom_lo)

    raw_zooms = [to_zoom(e) for e in edges]
    raw_zooms[0] = zoom_lo
    raw_zooms[-1] = zoom_hi

    # Round to integers, then repair to guarantee strict contiguity:
    # boundary[i+1] (rounded) must equal boundary[i] (rounded) + 1 at the
    # min/max seams shared between adjacent levels.
    zoom_bounds = [round(z) for z in raw_zooms]
    for i in range(1, len(zoom_bounds)):
        if zoom_bounds[i] <= zoom_bounds[i - 1]:
            zoom_bounds[i] = zoom_bounds[i - 1] + 1
    zoom_bounds[-1] = max(zoom_bounds[-1], zoom_hi)
    zoom_bounds[0] = zoom_lo

    # Build contiguous ranges: level i covers [prev_end + 1, zoom_bounds[i+1]]
    result: Dict[str, Tuple[int, int]] = {}
    prev_end = zoom_lo - 1
    for i, name in enumerate(ordered):
        start = prev_end + 1 if i > 0 else zoom_lo
        end = zoom_bounds[i + 1] if i < len(ordered) - 1 else zoom_hi
        if end < start:
            end = start
        result[name] = (start, end)
        prev_end = end

    return result


def fill_around_manual(
    hierarchy: "GeoHierarchy",
    all_levels: List[str],
    manual: Dict[str, Tuple[int, int]],
) -> Dict[str, Tuple[int, int]]:
    """Keeps the ``manual`` ranges; bins each run of other levels into the zooms left between them.

    Args:
        hierarchy: A :class:`~geohierarchy.core.GeoHierarchy`.
        all_levels: Every level name that needs a zoom range (manual + auto).
        manual: Manually pinned ``{level: (min_zoom, max_zoom)}`` subset.

    Returns:
        Mapping covering every name in ``all_levels`` (manual entries unchanged, others auto-filled).
    """
    auto_levels = [name for name in all_levels if name not in manual]
    if not auto_levels:
        return dict(manual)

    medians = _medians(hierarchy, all_levels)
    order = sorted(all_levels, key=lambda n: medians[n], reverse=True)

    result: Dict[str, Tuple[int, int]] = dict(manual)

    # Walk the size-ordered sequence, collecting maximal runs of consecutive
    # auto levels, bounded by whatever manual ranges (or the ends of
    # [MIN_ZOOM, MAX_ZOOM]) flank them.
    i = 0
    n = len(order)
    while i < n:
        if order[i] in manual:
            i += 1
            continue
        run_start = i
        while i < n and order[i] not in manual:
            i += 1
        run = order[run_start:i]

        zoom_lo = manual[order[run_start - 1]][1] + 1 if run_start > 0 else MIN_ZOOM
        zoom_hi = manual[order[i]][0] - 1 if i < n else MAX_ZOOM

        run_medians = {name: medians[name] for name in run}
        if zoom_hi < zoom_lo:
            zoom_hi = zoom_lo
        result.update(_bin_by_size(run_medians, zoom_lo, zoom_hi))

    return result


def validate_resolutions(resolutions: Dict[str, Tuple[int, int]]) -> None:
    """Validate a full set of manually-specified zoom ranges.

    Args:
        resolutions: Mapping of level name to ``(min_zoom, max_zoom)``.

    Raises:
        ValueError: If any range is invalid, ranges overlap, or ranges leave a gap anywhere inside ``[MIN_ZOOM, MAX_ZOOM]``.
    """
    if not resolutions:
        raise ValueError("No resolutions to validate")

    items = sorted(resolutions.items(), key=lambda kv: kv[1][0])

    for name, (lo, hi) in items:
        if lo > hi:
            raise ValueError(f"Level '{name}' has min_zoom > max_zoom ({lo} > {hi})")
        if lo < MIN_ZOOM or hi > MAX_ZOOM:
            raise ValueError(
                f"Level '{name}' zoom range ({lo}, {hi}) falls outside "
                f"[{MIN_ZOOM}, {MAX_ZOOM}]"
            )

    first_lo = items[0][1][0]
    if first_lo != MIN_ZOOM:
        raise ValueError(
            f"Zoom ranges leave a gap: coverage starts at {first_lo}, "
            f"expected {MIN_ZOOM}"
        )

    for (name_a, (lo_a, hi_a)), (name_b, (lo_b, hi_b)) in zip(items, items[1:]):
        if lo_b <= hi_a:
            raise ValueError(
                f"Zoom ranges for '{name_a}' ({lo_a}-{hi_a}) and '{name_b}' "
                f"({lo_b}-{hi_b}) overlap"
            )
        if lo_b != hi_a + 1:
            raise ValueError(
                f"Zoom ranges leave a gap between '{name_a}' (ends {hi_a}) "
                f"and '{name_b}' (starts {lo_b})"
            )

    last_hi = items[-1][1][1]
    if last_hi != MAX_ZOOM:
        raise ValueError(
            f"Zoom ranges leave a gap: coverage ends at {last_hi}, "
            f"expected {MAX_ZOOM}"
        )
