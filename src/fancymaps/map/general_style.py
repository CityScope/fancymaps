"""Look of :func:`~fancymaps.map.general.general_map`: hover cards, value text, legend size."""
from __future__ import annotations

from typing import Any, Tuple

import folium
import geopandas as gpd
import numpy as np

# Hover-card look for the colored layers (hexagons, streets): white rounded card.
TOOLTIP_STYLE = (
    "background-color: white; color: #222; border: none; border-radius: 10px; "
    "box-shadow: 0 2px 12px rgba(0,0,0,0.25); padding: 8px 12px; "
    "font-family: system-ui, -apple-system, 'Segoe UI', sans-serif; font-size: 13px;"
)


TOOLTIP_KWDS = {"style": TOOLTIP_STYLE, "sticky": True}


def format_value(v: Any) -> str:
    """Readable value: thousands separators for integers, one decimal for floats.

    Args:
        v: Any value of a table cell.

    Returns:
        HTML-safe text, empty for a missing value.
    """
    import html as _html

    if v is None or (isinstance(v, float) and np.isnan(v)):
        return ""
    if isinstance(v, (int, np.integer)):
        return f"{int(v):,}"
    if isinstance(v, (float, np.floating)):
        return f"{int(v):,}" if float(v).is_integer() else f"{v:,.1f}"
    return _html.escape(str(v))


def split_geoms(gdf: gpd.GeoDataFrame) -> Tuple[gpd.GeoDataFrame, gpd.GeoDataFrame, gpd.GeoDataFrame]:
    """The polygons, lines and points of a table.

    Args:
        gdf: Any GeoDataFrame.

    Returns:
        ``(polygons, lines, points)``.
    """
    return (
        gdf[gdf.geometry.type.isin(["Polygon", "MultiPolygon"])],
        gdf[gdf.geometry.type.isin(["LineString", "MultiLineString", "LinearRing"])],
        gdf[gdf.geometry.type.isin(["Point", "MultiPoint"])],
    )


def increase_legend_size(m: folium.Map) -> folium.Map:
    """Bigger white legend boxes.

    Args:
        m: The map.

    Returns:
        ``m``.
    """
    legend_css = """
        <style>

        /* Main legend container */
        .legend {
            font-size: 18px !important;
            background-color: white !important;
            padding: 12px !important;
            border-radius: 8px !important;
            border: 2px solid rgba(0,0,0,0.2) !important;
            box-shadow: 0 0 15px rgba(0,0,0,0.2) !important;
        }

        /* Legend title */
        .legend-title {
            font-size: 22px !important;
            font-weight: bold !important;
            background-color: white !important;
            padding-bottom: 8px !important;
        }

        /* Legend labels / bins */
        .legend-labels {
            font-size: 18px !important;
            background-color: white !important;
        }

        /* Ensure all list items also have white background */
        .legend ul,
        .legend li {
            background-color: white !important;
        }

        </style>
        """

    m.get_root().header.add_child(folium.Element(legend_css))
    return m
