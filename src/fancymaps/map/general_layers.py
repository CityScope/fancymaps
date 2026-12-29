"""The coloured layers of :func:`~fancymaps.map.general.general_map`: polygons, lines and sized points."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import folium
import geopandas as gpd
import numpy as np
import pandas as pd

from .general_style import TOOLTIP_KWDS, increase_legend_size, split_geoms


def _is_thematic(gdf: gpd.GeoDataFrame, column: Optional[str], cmap: Optional[str]) -> bool:
    """Whether the layer is coloured by a column."""
    return column is not None and cmap is not None and column in gdf.columns


def _compute_radius(series: pd.Series, max_radius: float = 12.0) -> Any:
    """Scales values from 0 -> p90 into 0 -> ``max_radius``."""
    p90 = series.quantile(0.9)
    clipped = series.clip(lower=0, upper=p90)
    return max_radius * clipped / p90 if p90 > 0 else max_radius


def _explore_column(m: folium.Map, gdf: gpd.GeoDataFrame, style: Dict[str, Any], **kwargs: Any) -> folium.Map:
    """Draws ``gdf`` coloured by the column; only the first such layer gets the legend."""
    m = gdf.explore(
        m=m,
        column=style["column"],
        cmap=style["cmap"],
        vmin=style["vmin"],
        vmax=style["vmax"],
        legend=style["legend"],
        **kwargs,
    )
    if style["legend"]:
        m = increase_legend_size(m)
    style["legend"] = False
    return m


def _add_size_legend(m: folium.Map, points: gpd.GeoDataFrame, size_column: str) -> None:
    """Five example circles of the size column, as an overlay."""
    size_values = np.linspace(points[size_column].min(), points[size_column].max(), 5)
    radius_values = _compute_radius(pd.Series(size_values))

    # Add legend as a separate HTML overlay
    legend_html = f"""
                    <div style="position: fixed; top: 40px; left: 40px; z-index:9999; 
                    background:white; padding:10px; border-radius:5px; 
                    box-shadow: 2px 2px 5px rgba(0,0,0,0.3);">
                    <b>{size_column} legend</b><br>
                """
    for val, r in zip(size_values, radius_values):
        # Small circle with text
        legend_html += f'<i style="background: black; border-radius:50%; width:{2*r}px; height:{2*r}px; display:inline-block; margin-right:5px;"></i>{val:.1f}<br>'
    legend_html += '</div>'
    m.get_root().html.add_child(folium.Element(legend_html))


def _add_points(m: folium.Map, points: gpd.GeoDataFrame, style: Dict[str, Any]) -> folium.Map:
    """Point features, their radius scaled by the size column."""
    size_column, color = style["size_column"], style["color"]
    if size_column is not None and size_column in points.columns:
        points = points.assign(__radius=_compute_radius(points[size_column]))
        _add_size_legend(m, points, size_column)
    else:
        points = points.assign(__radius=4)  # default radius

    style_fn = lambda feature: {
        "radius": feature["properties"]["__radius"],
        "color": None,        # no border
        "weight": 0,          # border thickness (0 = none)
        "fillOpacity": 1.0,   # full fill
        "opacity": 1.0,       # stroke opacity (irrelevant here)
    }

    if _is_thematic(points, style["column"], style["cmap"]):
        return _explore_column(m, points, style, marker_type="circle_marker",
                               style_kwds={"style_function": style_fn})

    points = points.assign(__color=color)
    style_fn_fixed = lambda feature: {
        "radius": feature["properties"]["__radius"],
        "fillColor": feature["properties"]["__color"],
        "color": None,
        "weight": 0,
        "fillOpacity": 1.0,
        "opacity": 1.0,
    }
    m = points.explore(
        m=m,
        marker_type="circle_marker",
        style_kwds={"style_function": style_fn_fixed},
    )
    return m


def add_layers(m: folium.Map, gdfs: List[gpd.GeoDataFrame], style: Dict[str, Any]) -> folium.Map:
    """Draws the layers.

    Args:
        m: The map.
        gdfs: Tables in EPSG:4326.
        style: ``column``, ``color``, ``cmap``, ``vmin``, ``vmax``, ``opacity``, ``size_column``, ``legend``.

    Returns:
        The map.
    """
    column, cmap, color, opacity = style["column"], style["cmap"], style["color"], style["opacity"]
    for g in gdfs:
        polys, lines, points = split_geoms(g)

        if not polys.empty:
            if _is_thematic(polys, column, cmap):
                m = _explore_column(
                    m, polys, style,
                    legend_kwds={"position": "topright", "caption": column},
                    style_kwds={"color": "white", "weight": 0.6, "fillOpacity": opacity},
                    tooltip_kwds=TOOLTIP_KWDS,
                )
            else:
                m = polys.explore(
                    m=m,
                    color=color,
                    style_kwds={"fillColor": color, "fillOpacity": opacity, "weight": 0},
                )

        if not lines.empty:
            if _is_thematic(lines, column, cmap):
                m = _explore_column(
                    m, lines, style,
                    legend_kwds={"caption": column},
                    style_kwds={"weight": 2.5, "opacity": 0.9},
                    tooltip_kwds=TOOLTIP_KWDS,
                )
            else:
                m = lines.explore(m=m, color=color, style_kwds={"weight": 2})

        if not points.empty:
            m = _add_points(m, points, style)
    return m
