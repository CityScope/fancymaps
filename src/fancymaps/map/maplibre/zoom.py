"""Zoom levels of the hierarchy levels."""
from __future__ import annotations

from typing import Any, TYPE_CHECKING

import math

if TYPE_CHECKING:
    from ...map.hierarchy import HierarchyMap






def _coarsest_level_zoom(hmap: "HierarchyMap", fallback: int = 12) -> int:
    """Last zoom showing only the coarsest level (``hmap.levels[0]``)."""
    if not hmap.levels:
        return fallback
    band = hmap._manual_resolutions.get(hmap.levels[0])
    if not band:
        return fallback
    # One zoom level below the coarsest level's own upper bound (explicit
    # follow-up request: "activate the lowest census level on one lower
    # zoom level") -- a safety margin so the initial view sits solidly
    # inside the coarsest-only band rather than right on its edge, where a
    # sub-pixel zoom/rounding difference could pull in the next-finer
    # level's tiles too.
    return max(band[1] - 1, band[0])


def _bbox_fit_zoom(
    bounds: tuple[float, float, float, float],
    viewport_width: float = 1024,
    viewport_height: float = 768,
    max_zoom: int = 18,
    min_zoom: int = 0,
    pad_factor: float = 1.0,
) -> int:
    """Highest whole zoom at which a lon/lat box fits the viewport (Web Mercator fit bounds).

    Args:
        bounds: ``(minx, miny, maxx, maxy)`` in EPSG:4326 degrees. viewport_width/height: Assumed map size in pixels, kept small so the box is never cut.
        max_zoom: Never return a zoom finer than this real tile ceiling (see `MAX_NATIVE_TILE_ZOOM`).
        pad_factor: Above 1 zooms further out.
    """
    minx, miny, maxx, maxy = bounds
    if pad_factor != 1.0:
        cx, cy = (minx + maxx) / 2, (miny + maxy) / 2
        hw, hh = (maxx - minx) / 2 * pad_factor, (maxy - miny) / 2 * pad_factor
        minx, maxx = cx - hw, cx + hw
        miny, maxy = max(cy - hh, -85.0), min(cy + hh, 85.0)

    def lat_rad(lat: float) -> float:
        """Mercator latitude in radians."""
        s = max(min(math.sin(math.radians(lat)), 0.9999), -0.9999)
        rad_x2 = math.log((1 + s) / (1 - s)) / 2
        return max(min(rad_x2, math.pi), -math.pi) / 2

    def zoom_for(map_px: float, world_px: float, fraction: float) -> float:
        """Zoom at which a span fills the pixels."""
        if fraction <= 0:
            return float(max_zoom)
        return math.log2(map_px / world_px / fraction)

    lat_fraction = (lat_rad(maxy) - lat_rad(miny)) / math.pi
    lng_fraction = (maxx - minx) / 360 if maxx > minx else 1.0

    lat_zoom = zoom_for(viewport_height, 256, lat_fraction)
    lng_zoom = zoom_for(viewport_width, 256, lng_fraction)
    return int(max(min_zoom, min(math.floor(lat_zoom), math.floor(lng_zoom), max_zoom)))


def _finest_level_zoom(hmap: "HierarchyMap", fallback: int = 12) -> int:
    """First zoom showing the finest level (``hmap.levels[-1]``)."""
    if not hmap.levels:
        return fallback
    band = hmap._manual_resolutions.get(hmap.levels[-1])
    if not band:
        return fallback
    return band[0]
