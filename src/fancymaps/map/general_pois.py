"""Points of interest of :func:`~fancymaps.map.general.general_map`: pins, cards and their legend."""
from __future__ import annotations

from typing import Any, Dict, List, Optional

import folium
import geopandas as gpd
import numpy as np

from .general_style import format_value, split_geoms


def tooltip_html(row: Any, poi_icon_column: Optional[str], poi_column: Optional[str]) -> str:
    """Card for a POI: emoji + name as the title, its type below, then the other values.

    Args:
        row: One row of a POI table.
        poi_icon_column: Column with the emoji of the POI.
        poi_column: Column with the type of the POI.

    Returns:
        The HTML of the card.
    """
    import html as _html

    icon = row.get(poi_icon_column) if poi_icon_column else None
    name = row.get("name")
    name = "" if name is None or (isinstance(name, float) and np.isnan(name)) else str(name).strip()
    kind = row.get(poi_column) if poi_column else None
    kind = "" if kind is None else str(kind)
    skip = {"geometry", poi_icon_column, "name", poi_column}

    title = _html.escape(name or kind or "Point of interest")
    card = (
        "<div style=\"font-family:system-ui,-apple-system,'Segoe UI',sans-serif;min-width:170px;\">"
            f"<div style='font-size:15px;font-weight:600;line-height:1.3'>{icon + ' ' if icon else ''}{title}</div>"
    )
    if name and kind:
        card += f"<div style='color:#777;font-size:12px;margin-bottom:4px'>{_html.escape(kind)}</div>"
    rows = ""
    for k, v in row.items():
        if k in skip:
            continue
        text = format_value(v)
        if text:
            rows += (
                f"<tr><td style='color:#777;padding-right:10px'>{_html.escape(str(k))}</td>"
                    f"<td style='font-weight:600'>{text}</td></tr>"
            )
    if rows:
        card += f"<table style='font-size:13px;margin-top:2px'>{rows}</table>"
    return card + "</div>"


def _pin_html(icon_value: Any, bg: str) -> str:
    """The teardrop pin of one POI with its emoji."""
    html = f"""
            <div style="position:relative;width:34px;height:34px;">
                <div style="
                    position:absolute;
                    width:34px;height:34px;
                    background:{bg};
                    border:2px solid #555;box-shadow:0 2px 6px rgba(0,0,0,.35);
                    border-radius:50% 50% 50% 0;
                    transform:rotate(-45deg);
                "></div>

                <div style="
                    position:absolute;
                    top:50%;left:50%;
                    transform:translate(-50%,-50%);
                    font-size:18px;
                ">
                    {icon_value if icon_value else ""}
                </div>
            </div>
            """

    return html


def _add_pin(layer: Any, point: Any, row: Any, fill: str, style: Dict[str, Any]) -> None:
    """One POI marker with its card, added to ``layer``; its label and emoji are noted in ``style['legend']``."""
    poi_column, poi_icon_column = style["poi_column"], style["poi_icon_column"]
    icon_value = row.get(poi_icon_column) if poi_icon_column else None
    label_value = row.get(poi_column, "POI")
    bg = "white" if icon_value else fill
    folium.Marker(
        location=[point.y, point.x],
        icon=folium.DivIcon(html=_pin_html(icon_value, bg), icon_size=(34, 34), icon_anchor=(17, 34)),
        tooltip=tooltip_html(row, poi_icon_column, poi_column),
        popup=folium.Popup(tooltip_html(row, poi_icon_column, poi_column), max_width=300),
    ).add_to(layer)

    if icon_value:
        style["legend"][str(label_value)] = icon_value


def add_pois(
    m: folium.Map,
    pois: List[gpd.GeoDataFrame],
    color: str,
    poi_color: Optional[str],
    poi_column: Optional[str],
    poi_icon_column: Optional[str],
    cluster_pois: bool,
) -> Dict[str, str]:
    """Draws every POI table (polygons, lines and points).

    Args:
        m: The map.
        pois: POI tables in EPSG:4326.
        color: Colour of POI lines.
        poi_color: Fixed POI colour.
        poi_column: Column with the type of the POI.
        poi_icon_column: Column with the emoji of the POI.
        cluster_pois: Cluster nearby POIs into one marker.

    Returns:
        ``{label: emoji}`` of the drawn pins, for the legend.
    """
    # Many pins would hide the map: group nearby POIs (they expand when zooming in).
    from folium.plugins import MarkerCluster

    style: Dict[str, Any] = {"poi_column": poi_column, "poi_icon_column": poi_icon_column, "legend": {}}
    poi_layer = m
    if cluster_pois and len(pois):
        poi_layer = MarkerCluster(
            name="Points of interest",
            options={"maxClusterRadius": 45, "showCoverageOnHover": False, "disableClusteringAtZoom": 16},
        ).add_to(m)

    for p in pois:
        polys, lines, points = split_geoms(p)
        # polygons as one layer, then one emoji marker per polygon
        if len(polys):
            folium.GeoJson(
                polys[["geometry"]].to_json(),
                style_function=lambda _f, c=poi_color or "#4c9f50": {
                    "color": c, "fillColor": c, "fillOpacity": 0.3, "weight": 1.5,
                },
            ).add_to(m)

        for _, row in polys.iterrows():
            _add_pin(poi_layer, row.geometry.centroid, row, poi_color or "#4c9f50", style)

        for _, row in lines.iterrows():
            gpd.GeoDataFrame([row], geometry=[row.geometry], crs=4326).explore(
                m=m,
                color=color,
                style_kwds={"weight": 2},
            )

        for _, row in points.iterrows():
            _add_pin(poi_layer, row.geometry, row, poi_color or "blue", style)
    return style["legend"]


def add_poi_legend(m: folium.Map, legend_map: Dict[str, str]) -> None:
    """The legend of the POI emojis.

    Args:
        m: The map.
        legend_map: ``{label: emoji}``.
    """
    if legend_map:

        legend_html = """
        <div style="position:fixed;bottom:40px;left:40px;
        background:white;padding:10px;z-index:9999;">
        <b>POI Legend</b><br>
        """

        for label, icon in legend_map.items():
            legend_html += f"<div>{label}: {icon}</div>"

        legend_html += "</div>"

        m.get_root().html.add_child(folium.Element(legend_html))
