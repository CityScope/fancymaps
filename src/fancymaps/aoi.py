"""Choose an area in a notebook: draw it, upload it or search a place."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any, Optional, Sequence, Union

import geopandas as gpd
from shapely import to_geojson
from shapely.geometry import box

from .basemap import BASEMAP_STYLES
from .i18n import t
from .templates import _js_file
from .widgets import auto_accepted, enable_colab, uploaded_files

#: default area of every example
DEFAULT_PLACE = "Cambridge, Massachusetts, USA"
DEFAULT_CENTER = (42.375, -71.11)
DEFAULT_BOUNDS = (-71.161, 42.352, -71.064, 42.404)
#: a search result below this size (a street, a square) becomes a circle
SMALL_M2, CIRCLE_M = 250_000, 500


def _clean(gdf: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """One-row polygon area in EPSG:4326."""
    gdf = gdf.to_crs(4326) if gdf.crs is not None else gdf.set_crs(4326)
    polygons = gdf[gdf.geometry.geom_type.isin(["Polygon", "MultiPolygon"])]
    if polygons.empty:
        raise ValueError("the area needs a polygon")
    return gpd.GeoDataFrame(geometry=[polygons.geometry.union_all()], crs=4326)


def read_area(path: Union[str, Path]) -> gpd.GeoDataFrame:
    """Reads GeoJSON, GPKG or a zipped shapefile.

    Args:
        path: File.

    Returns:
        The area.

    Raises:
        ValueError: No polygon inside.
    """
    path = Path(path)
    source = f"zip://{path.resolve()}" if path.suffix.lower() == ".zip" else path
    return _clean(gpd.read_file(source))


def _widen(area: gpd.GeoDataFrame) -> gpd.GeoDataFrame:
    """A circle instead of a result too small to study."""
    metric = area.to_crs(area.estimate_utm_crs())
    if metric.area.sum() >= SMALL_M2:
        return area
    return gpd.GeoDataFrame(geometry=metric.centroid.buffer(CIRCLE_M), crs=metric.crs).to_crs(4326)


def place_area(query: str, cache_dir: Optional[Union[str, Path]] = None) -> gpd.GeoDataFrame:
    """Boundary of a municipality or neighbourhood.

    Args:
        query: Place name.
        cache_dir: Folder of cached boundaries.

    Returns:
        The area; a 500 m circle if the result is very small.

    Raises:
        ValueError: No boundary found.
    """
    from geohierarchy.geocoding import get_city_geometry

    cache = cache_dir or Path(tempfile.gettempdir()) / "fancymaps_places"
    return _widen(_clean(get_city_geometry(query, cache_dir=cache)))


class AreaPicker:
    """An area: drawn, uploaded or searched; editable and deletable, with undo.

    Args:
        area: Initial area; default Cambridge, MA.
        place: Initial place name, geocoded on first use.
    """

    def __init__(self, area: Optional[gpd.GeoDataFrame] = None, place: str = DEFAULT_PLACE) -> None:
        self._area = None if area is None else _clean(area)
        self._first = self._area
        self._place = place
        self._deleted = False
        self._map: Any = None
        self._history: list = []
        self._drawing = False

    @classmethod
    def from_place(cls, query: str, cache_dir: Optional[Union[str, Path]] = None) -> "AreaPicker":
        """From a place search.

        Args:
            query: Place name.
            cache_dir: Cache folder.

        Returns:
            The picker.
        """
        return cls(place_area(query, cache_dir))

    @classmethod
    def from_file(cls, path: Union[str, Path]) -> "AreaPicker":
        """From a file.

        Args:
            path: GeoJSON, GPKG or zipped shapefile.

        Returns:
            The picker.
        """
        return cls(read_area(path))

    @classmethod
    def from_bounds(cls, west: float, south: float, east: float, north: float) -> "AreaPicker":
        """From a rectangle in degrees.

        Args:
            west: Longitude.
            south: Latitude.
            east: Longitude.
            north: Latitude.

        Returns:
            The picker.

        Raises:
            ValueError: Empty rectangle.
        """
        if not (west < east and south < north):
            raise ValueError("bounds are west < east and south < north")
        return cls(gpd.GeoDataFrame(geometry=[box(west, south, east, north)], crs=4326))

    @property
    def area(self) -> gpd.GeoDataFrame:
        """The area in EPSG:4326.

        Raises:
            ValueError: It was deleted.
        """
        if self._deleted:
            raise ValueError("no area: draw, upload or search one")
        if self._area is None:
            try:
                self._area = place_area(self._place)
            except Exception:  # geocoder unreachable: a fixed rectangle keeps the example running
                self._area = gpd.GeoDataFrame(geometry=[box(*DEFAULT_BOUNDS)], crs=4326)
            self._first = self._area
        return self._area

    @classmethod
    def choose(cls, file: Optional[Union[str, Path]] = None, place: Optional[str] = None,
               bbox: Optional[Sequence[float]] = None, auto_accept: Optional[bool] = None) -> "AreaPicker":
        """A picker from a file, a place or a box, shown unless accepted automatically.

        Args:
            file: GeoJSON, GPKG or zipped shapefile.
            place: Place name.
            bbox: ``(west, south, east, north)``.
            auto_accept: Do not show the widget; default the environment variable ``FANCYMAPS_AUTO_ACCEPT``.

        Returns:
            The picker; read ``area``.

        Raises:
            ValueError: More than one source.
        """
        if sum(x is not None for x in (file, place, bbox)) > 1:
            raise ValueError("give only one of file, place and bbox")
        if file is not None:
            picker = cls.from_file(file)
        elif bbox is not None:
            picker = cls.from_bounds(*bbox)
        else:
            picker = cls.from_place(place) if place is not None else cls()
        if not auto_accepted(auto_accept):
            from IPython.display import display

            display(picker.widget())
        return picker

    def _remember(self) -> None:
        """Keeps the state before a change."""
        self._history.append((self._area, self._deleted))

    def undo(self) -> None:
        """Goes back one change; does nothing without one."""
        if self._history:
            self._area, self._deleted = self._history.pop()
            self._redraw()

    def reset(self) -> None:
        """Goes back to the area the picker started with."""
        self._remember()
        self._area, self._deleted = self._first, False
        self._redraw()

    def set(self, area: gpd.GeoDataFrame) -> None:
        """Replaces the area.

        Args:
            area: Polygons.
        """
        area = _clean(area)
        self._remember()
        self._area, self._deleted = area, False
        self._redraw()

    def delete(self) -> None:
        """Removes the area."""
        self._remember()
        self._area, self._deleted = None, True
        self._redraw()

    def upload(self, name: str, content: bytes) -> None:
        """Takes an uploaded file.

        Args:
            name: File name (its ending chooses the reader).
            content: File bytes.
        """
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / ("area" + Path(name).suffix.lower())
            path.write_bytes(content)
            self.set(read_area(path))

    def _redraw(self) -> None:
        """Shows the current area on the widget map."""
        if self._map is None:
            return
        if self._area is None and not self._deleted:
            _ = self.area  # an undo can reach the default before it was loaded
        shapes = [] if self._area is None else self._area.geometry.iloc[0]
        parts = getattr(shapes, "geoms", [shapes]) if self._area is not None else []
        self._drawing = True  # the widget reports this change too; it is not one of the user's
        try:
            self._map.features = [{"type": "Feature", "properties": {}, "geometry": json.loads(to_geojson(p))} for p in parts]
        finally:
            self._drawing = False
        self._map.shown += 1

    def _drawn(self, change: Any) -> None:
        """Takes the polygons after a draw, edit or delete."""
        if self._drawing:
            return
        features = change["new"]
        self._remember()
        if features:
            self._area = _clean(gpd.GeoDataFrame.from_features(features, crs=4326))
            self._deleted = False
        else:
            self._area, self._deleted = None, True

    def _drawing_map(self) -> Any:
        """The MapLibre widget with draw tools."""
        import anywidget
        import traitlets

        class DrawingMap(anywidget.AnyWidget):
            _esm = _js_file("aoi_widget.js")
            style = traitlets.Unicode(BASEMAP_STYLES["positron"]).tag(sync=True)
            center = traitlets.List([DEFAULT_CENTER[1], DEFAULT_CENTER[0]]).tag(sync=True)
            features = traitlets.List([]).tag(sync=True)
            shown = traitlets.Int(0).tag(sync=True)

        return DrawingMap()

    def widget(self) -> Any:
        """Search box, upload button and a map with draw, edit and delete tools.

        Returns:
            An ipywidgets box.

        Raises:
            ImportError: Without ``fancymaps[notebook]``.
        """
        import ipywidgets as w

        enable_colab()
        search = w.Text(placeholder=t("aoi.search"), continuous_update=False)
        upload = w.FileUpload(accept=".geojson,.json,.gpkg,.zip", multiple=False, description=t("aoi.upload"))
        status = w.Label()

        def run(action: Any) -> None:
            """Runs an action and shows its error."""
            try:
                action()
                status.value = ""
            except Exception as error:  # shown beside the box instead of a silent widget callback
                status.value = str(error)

        search.observe(lambda c: c["new"] and run(lambda: self.set(place_area(c["new"]))), names="value")

        def uploaded(change: Any) -> None:
            """Takes the uploaded file."""
            for name, content in uploaded_files(change["new"]).items():
                run(lambda: self.upload(name, content))

        upload.observe(uploaded, names="value")
        _ = self.area  # load the default before drawing it
        self._map = self._drawing_map()
        self._redraw()
        self._map.observe(self._drawn, names="features")
        reset = w.Button(description=t("aoi.reset"))
        reset.on_click(lambda _: run(self.reset))
        undo = w.Button(description=t("aoi.undo"))
        undo.on_click(lambda _: run(self.undo))
        return w.VBox([w.HBox([search, upload, undo, reset, status]), self._map])
