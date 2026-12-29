"""MapLibre vector-tile background maps for Folium maps."""

from __future__ import annotations

import folium

from .leaflet import MAPLIBRE_CSS, MAPLIBRE_JS, MAPLIBRE_LEAFLET_JS, MapLibreBasemap  # noqa: F401  (one implementation)

BASEMAP_STYLES = {
    "positron": "https://tiles.openfreemap.org/styles/positron",  # light, minimal
    "bright": "https://tiles.openfreemap.org/styles/bright",
    "liberty": "https://tiles.openfreemap.org/styles/liberty",
    "dark": "https://tiles.openfreemap.org/styles/dark",
}
DEFAULT_BASEMAP = "positron"

ATTRIBUTION = (
    '&copy; <a href="https://openfreemap.org">OpenFreeMap</a> '
    '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
)


def add_basemap(m: folium.Map, style: str = DEFAULT_BASEMAP) -> folium.Map:
    """Use a MapLibre vector-tile style as the background of a Folium map.

    Args:
        m: The Folium map.
        style: A key of :data:`BASEMAP_STYLES`.

    Returns:
        ``m``, for chaining.
    """
    MapLibreBasemap(BASEMAP_STYLES.get(style, style), attribution=ATTRIBUTION).add_to(m)
    return m
