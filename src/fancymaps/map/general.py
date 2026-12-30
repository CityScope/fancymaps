"""Interactive folium map of an area, points of interest and any GeoDataFrame / H3 / WKB table (one implementation for every package)."""
from __future__ import annotations

from typing import Any, List, Optional, Union

import folium
import geopandas as gpd
import pandas as pd
import polars as pl
import shapely
from geohierarchy import h3_table as h3_ops

from ..basemap import add_basemap
from .general_layers import add_layers
from .general_pois import add_poi_legend, add_pois
from .general_style import TOOLTIP_KWDS, TOOLTIP_STYLE, format_value  # noqa: F401

#: name under which other packages import the value formatter
_format_value = format_value


def _normalize_gdfs(objs: Any) -> List[gpd.GeoDataFrame]:
    """One table or a list of them as valid GeoDataFrames in EPSG:4326.

    Raises:
        ValueError: For a table that has no geometry, ``h3_cell`` or WKB column.
    """
    out = []
    for g in objs if isinstance(objs, list) else [objs]:
        if isinstance(g, gpd.GeoDataFrame):
            g = g.to_crs(4326)
        elif isinstance(g, pl.DataFrame) and "h3_cell" in g.columns:
            g = h3_ops.to_gdf(g).to_crs(4326)
        elif isinstance(g, pl.DataFrame) and "geometry" in g.columns and g.schema["geometry"] == pl.Binary:
            geom = shapely.from_wkb(g["geometry"].to_numpy())
            g = gpd.GeoDataFrame(g.drop("geometry").to_pandas(), geometry=geom, crs=4326).to_crs(4326)
        else:
            raise ValueError("Unsupported GeoDataFrame input")
        out.append(g[g.geometry.is_valid])
    return out


def _value_range(tables: List[gpd.GeoDataFrame], column: str, vmin: Optional[float], vmax: Optional[float]) -> tuple:
    """Fills missing colour limits from the values of ``column``."""
    values = [t[column].dropna() for t in tables if column in t.columns]
    if values:
        vmin = min(v.min() for v in values) if vmin is None else vmin
        vmax = max(v.max() for v in values) if vmax is None else vmax
    return vmin, vmax


def _new_map(all_geoms: List[gpd.GeoSeries], zoom_start: int) -> folium.Map:
    """A map with the vector basemap, centred on everything that will be drawn."""
    centroid = pd.concat(all_geoms).union_all().centroid
    m = folium.Map(location=[centroid.y, centroid.x], zoom_start=zoom_start, tiles=None, control_scale=True)
    add_basemap(m, "positron")
    return m


def _add_aoi(m: folium.Map, aoi: gpd.GeoDataFrame) -> None:
    """The dashed outline of the area of interest."""
    folium.GeoJson(
        aoi,
        name="AOI",
        style_function=lambda x: {
            "fillColor": "none",
            "color": "blue",
            "weight": 3,
            "dashArray": "5,5",
        },
    ).add_to(m)


def general_map(
    m: Optional[folium.Map] = None,
    aoi: Optional[gpd.GeoDataFrame] = None,
    pois: Optional[Union[gpd.GeoDataFrame, List[gpd.GeoDataFrame]]] = None,
    gdfs: Optional[
        Union[
            gpd.GeoDataFrame,
            pd.DataFrame,
            List[Union[gpd.GeoDataFrame, pd.DataFrame]],
        ]
    ] = None,
    poi_column: Optional[str] = None,
    poi_color: Optional[str] = None,
    poi_cmap: Optional[str] = None,
    poi_vmin: Optional[float] = None,
    poi_vmax: Optional[float] = None,
    poi_icon_column: Optional[str] = None,
    column: Optional[str] = None,
    color: str = "black",
    cmap: Optional[str] = None,
    vmin: Optional[float] = None,
    vmax: Optional[float] = None,
    opacity: float = 0.4,
    size_column: Optional[str] = None,
    zoom_start: int = 11,
    cluster_pois: bool = True,
) -> folium.Map:
    """One Folium map with an area of interest, points of interest and any number of layers, each coloured by a column or a fixed colour..

    Args:
        m: Existing map to draw on; ``None`` creates one.
        aoi: Area of interest, drawn as an outline.
        pois: Point layer(s) of interest.
        gdfs: Other layers: GeoDataFrames, Polars frames with ``h3_cell`` or WKB ``geometry``.
        poi_column: POI column used for colour.
        poi_color: Fixed POI colour.
        poi_cmap: Colour map for ``poi_column``.
        poi_vmin: Lower end of the POI colour scale.
        poi_vmax: Upper end of the POI colour scale.
        poi_icon_column: Column with an emoji drawn on each POI.
        column: Layer column used for colour.
        color: Fixed layer colour.
        cmap: Colour map for ``column``.
        vmin: Lower end of the layer colour scale.
        vmax: Upper end of the layer colour scale.
        opacity: Fill opacity of the layers.
        size_column: Column scaling the size of point features.
        zoom_start: Initial zoom.
        cluster_pois: Cluster nearby POIs into one marker.

    Returns:
        The Folium map.

    Raises:
        ValueError: If there is nothing to map or an input table is not supported.
    """
    if aoi is not None:
        aoi = aoi.to_crs(4326)
    gdfs = _normalize_gdfs([] if gdfs is None else gdfs)
    pois = _normalize_gdfs([] if pois is None else pois)
    if len(gdfs) == 0 and len(pois) == 0 and aoi is None:
        raise ValueError("Nothing to map")

    all_geoms = [] if aoi is None else [aoi.geometry]
    all_geoms += [g.geometry for g in gdfs] + [p.geometry for p in pois]
    if m is None:
        m = _new_map(all_geoms, zoom_start)

    poi_cmap = cmap if poi_cmap is None else poi_cmap
    poi_vmin = vmin if poi_vmin is None else poi_vmin
    poi_vmax = vmax if poi_vmax is None else poi_vmax
    if column:
        vmin, vmax = _value_range(gdfs, column, vmin, vmax)
    poi_column = column if poi_column is None else poi_column

    style = {"column": column, "color": color, "cmap": cmap, "vmin": vmin, "vmax": vmax,
             "opacity": opacity, "size_column": size_column, "legend": True}
    m = add_layers(m, gdfs, style)
    legend_map = add_pois(m, pois, color, poi_color, poi_column, poi_icon_column, cluster_pois)
    if legend_map:
        add_poi_legend(m, legend_map)
    if aoi is not None:
        _add_aoi(m, aoi)

    # zoom to the study area (or to everything drawn if there is none)
    bounds_geoms = [aoi.geometry] if aoi is not None else all_geoms
    minx, miny, maxx, maxy = pd.concat(bounds_geoms).total_bounds
    m.fit_bounds([[miny, minx], [maxy, maxx]])
    return m
