"""Notebook widgets: a file picker and a matcher of clusters to classes.

Both accept preset values and ``auto_accept`` (or the environment variable
``FANCYMAPS_AUTO_ACCEPT=1``), so that a notebook also runs unattended.
"""
from __future__ import annotations

import html
import os
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Union

from .i18n import t
from .style.colorby import SAFE_COLORS

AUTO_ACCEPT = "FANCYMAPS_AUTO_ACCEPT"


def auto_accepted(auto_accept: Optional[bool] = None) -> bool:
    """The argument, else the environment variable ``FANCYMAPS_AUTO_ACCEPT``.

    Args:
        auto_accept: Explicit choice.

    Returns:
        Whether widgets accept their preset values without waiting.
    """
    if auto_accept is not None:
        return bool(auto_accept)
    return os.environ.get(AUTO_ACCEPT, "").strip().lower() in ("1", "true", "yes")


def enable_colab() -> None:
    """Lets Colab show third-party widgets; does nothing elsewhere."""
    try:
        from google.colab import output
    except ImportError:
        return
    output.enable_custom_widget_manager()


def _show(widget: Any) -> None:
    """Displays a widget in the notebook."""
    from IPython.display import display

    display(widget)


def _raster_values(path: Union[str, Path]) -> Any:
    """The known values of the first band of a raster file."""
    import rasterio

    with rasterio.open(path) as src:
        return src.read(1, masked=True).compressed()


def uploaded_files(value: Any) -> Dict[str, bytes]:
    """``{name: content}`` of a ``FileUpload`` value (ipywidgets 7 or 8).

    Args:
        value: The widget's ``value``.

    Returns:
        The files.
    """
    items = value.values() if isinstance(value, dict) else value
    return {item.get("name") or item["metadata"]["name"]: bytes(item["content"]) for item in items}


class FilePicker:
    """A file uploaded or typed; ``path`` is the local file.

    Args:
        label: Text above the chooser.
        types: Accepted endings, e.g. ``[".gpkg", ".geojson"]``.
        preset: Local path chosen at start.

    Raises:
        FileNotFoundError: The preset does not exist.
    """

    def __init__(self, label: str = "", types: Sequence[str] = (), preset: Union[str, Path, None] = None) -> None:
        self.label, self.types = label, list(types)
        self.path: Optional[Path] = None
        self._status: Any = None
        if preset is not None:
            self.set(preset)

    def set(self, path: Union[str, Path]) -> Path:
        """Chooses a local file.

        Args:
            path: The file.

        Returns:
            The path.

        Raises:
            FileNotFoundError: No such file.
            ValueError: An ending not accepted.
        """
        chosen = Path(path).expanduser()
        if not chosen.is_file():
            raise FileNotFoundError(f"no file {chosen}")
        if self.types and chosen.suffix.lower() not in [s.lower() for s in self.types]:
            raise ValueError(f"expected {', '.join(self.types)}, got {chosen.name}")
        self.path = chosen
        if self._status is not None:
            self._status.value = chosen.name
        return chosen

    def upload(self, name: str, content: bytes) -> Path:
        """Stores an uploaded file in a temporary folder and chooses it.

        Args:
            name: File name.
            content: File bytes.

        Returns:
            The path of the copy.
        """
        target = Path(tempfile.mkdtemp(prefix="fancymaps_file_")) / Path(name).name
        target.write_bytes(content)
        return self.set(target)

    def widget(self) -> Any:
        """Upload button and path box.

        Returns:
            An ipywidgets box.

        Raises:
            ImportError: Without ``fancymaps[notebook]``.
        """
        import ipywidgets as w

        enable_colab()
        upload = w.FileUpload(accept=",".join(self.types), multiple=False, description=t("aoi.upload"))
        text = w.Text(placeholder=t("widget.path"), continuous_update=False)
        self._status = w.Label(self.path.name if self.path else "")

        def run(action: Any) -> None:
            """Runs an action and shows its error."""
            try:
                action()
            except (OSError, ValueError) as error:
                self._status.value = str(error)

        def uploaded(change: Any) -> None:
            """Takes the uploaded file."""
            for name, content in uploaded_files(change["new"]).items():
                run(lambda: self.upload(name, content))

        upload.observe(uploaded, names="value")
        text.observe(lambda c: c["new"] and run(lambda: self.set(c["new"])), names="value")
        return w.VBox([w.HTML(f"<b>{self.label}</b>"), w.HBox([upload, text]), self._status])


def pick_file(label: str = "", types: Sequence[str] = (), preset: Union[str, Path, None] = None,
              auto_accept: Optional[bool] = None) -> FilePicker:
    """A :class:`FilePicker`, shown unless a preset is accepted automatically.

    Args:
        label: Text above the chooser.
        types: Accepted endings.
        preset: Local path chosen at start.
        auto_accept: Do not show the widget when there is a preset.

    Returns:
        The picker; read ``path``.
    """
    picker = FilePicker(label, types, preset)
    if picker.path is None or not auto_accepted(auto_accept):
        _show(picker.widget())
    return picker


class ClassMatcher:
    """Matches the clusters of a map to classes, one dropdown per cluster.

    Args:
        clusters: A GeoDataFrame with the cluster number in ``column``, an array of cluster
            numbers (with ``bounds``), or the path of a raster file of them (needs ``fancymaps[raster]``).
        classes: Names to choose from.
        preset: ``{cluster: class}`` chosen at start.
        column: Cluster column.
        bounds: ``(west, south, east, north)`` of an array.
        unique: Each class at most once.
        title: Heading of the widget.
        on_confirm: Called with ``{cluster: class}`` by the confirm button, shown only with it.
        layers: Layers of :class:`fancymaps.Map` drawn below the clusters.
        basemap: Background of the map, e.g. ``"satellite"``; the map controls offer the others.

    Raises:
        ValueError: No clusters, or a preset that is not one of the classes.
    """

    def __init__(self, clusters: Any, classes: Sequence[str], preset: Optional[Mapping[int, str]] = None,
                 column: str = "cluster", bounds: Optional[Sequence[float]] = None, unique: bool = False,
                 title: str = "", on_confirm: Optional[Callable[[Dict[int, str]], Any]] = None,
                 layers: Sequence[Any] = (), basemap: Any = None) -> None:
        import numpy as np

        self.clusters, self.classes, self.column, self.bounds, self.unique = clusters, list(classes), column, bounds, unique
        self.title, self.on_confirm, self.layers, self.basemap = title, on_confirm, list(layers), basemap
        if isinstance(clusters, (str, Path)):
            values = _raster_values(clusters)
        else:
            values = clusters[column].dropna() if hasattr(clusters, "columns") else np.asarray(clusters, float).ravel()
        self.ids = sorted({int(v) for v in values if np.isfinite(v)})
        if not self.ids:
            raise ValueError("there are no clusters")
        self.choice: Dict[int, str] = {}
        for key, value in (preset or {}).items():
            self.set(int(key), value)
        self.colors = {i: SAFE_COLORS[n % len(SAFE_COLORS)] for n, i in enumerate(self.ids)}

    def set(self, cluster: int, name: Optional[str]) -> None:
        """Gives a cluster its class (None takes it away).

        Args:
            cluster: Cluster number.
            name: One of the classes.

        Raises:
            ValueError: Unknown cluster or class.
        """
        if cluster not in self.ids or (name and name not in self.classes):
            raise ValueError(f"cluster {cluster} of {self.ids}, class {name!r} of {self.classes}")
        if name:
            self.choice[cluster] = name
        else:
            self.choice.pop(cluster, None)

    @property
    def mapping(self) -> Optional[Dict[int, str]]:
        """``{cluster: class}`` once every cluster has a class (all different with ``unique``), else None."""
        complete = len(self.choice) == len(self.ids)
        if not complete or (self.unique and len(set(self.choice.values())) < len(self.ids)):
            return None
        return {i: self.choice[i] for i in self.ids}

    def confirm(self) -> Dict[int, str]:
        """Hands the complete mapping to ``on_confirm``.

        Returns:
            ``{cluster: class}``.

        Raises:
            ValueError: A cluster without a class, or a class used twice with ``unique``.
        """
        mapping = self.mapping
        if mapping is None:
            raise ValueError(t("widget.incomplete"))
        if self.on_confirm is not None:
            self.on_confirm(mapping)
        return mapping

    def map(self) -> Any:
        """The clusters in their colours, over ``layers``.

        Returns:
            A :class:`fancymaps.Map`.
        """
        from .layers.raster import Raster
        from .layers.vector import Polygons
        from .map.simple import Map
        from .style.colorby import ColorBy

        chosen = bool(self.layers) or self.basemap is not None
        if hasattr(self.clusters, "columns"):
            scale = ColorBy(self.column, categories=self.colors)
            top = Polygons(self.clusters, color=scale, name=self.column, popup=[self.column])
        else:
            top = Raster(self.clusters, bounds=self.bounds, name=self.column, classes=self.colors,
                         labels={i: str(i) for i in self.ids}, opacity=0.8, opacity_slider=chosen)
        options: Dict[str, Any] = {} if self.basemap is None else {"basemap": self.basemap}
        if self.layers:
            options["bounds"] = [float(v) for v in top.table.total_bounds]
        out = Map(**options).add(*self.layers, top)
        return out.controls() if chosen else out

    def widget(self) -> Any:
        """The map and one dropdown per cluster, with the title and the confirm button.

        Returns:
            An ipywidgets box.

        Raises:
            ImportError: Without ``fancymaps[notebook]``.
        """
        import ipywidgets as w

        enable_colab()
        rows = [w.HTML(f"<b>{html.escape(self.title)}</b>")] if self.title else []
        rows.append(w.HTML(self.map()._repr_html_()))
        for i in self.ids:
            drop = w.Dropdown(options=[("", None), *((c, c) for c in self.classes)], value=self.choice.get(i))
            drop.observe(lambda change, i=i: self.set(i, change["new"]), names="value")
            swatch = w.HTML(f"<span style='display:inline-block;width:14px;height:14px;background:{self.colors[i]}'></span> {i}",
                            layout=w.Layout(width="60px"))
            rows.append(w.HBox([swatch, drop]))
        if self.on_confirm is not None:
            button, status = w.Button(description=t("widget.confirm")), w.Label()

            def confirmed(_: Any) -> None:
                """Confirms, or says what is missing."""
                try:
                    self.confirm()
                    status.value = "✓"
                except ValueError as error:
                    status.value = str(error)

            button.on_click(confirmed)
            rows.append(w.HBox([button, status]))
        return w.VBox(rows)


def match_classes(clusters: Any, classes: Sequence[str], preset: Optional[Mapping[int, str]] = None,
                  auto_accept: Optional[bool] = None, **options: Any) -> ClassMatcher:
    """A :class:`ClassMatcher`, shown unless a complete preset is accepted automatically.

    Args:
        clusters: Clusters as in :class:`ClassMatcher`.
        classes: Names to choose from.
        preset: ``{cluster: class}``.
        auto_accept: Accept a complete preset without showing the widget.
        **options: ``column``, ``bounds``, ``unique``, ``title``, ``on_confirm``, ``layers`` and
            ``basemap`` of :class:`ClassMatcher`.

    Returns:
        The matcher; read ``mapping``.

    Raises:
        ValueError: ``auto_accept`` without a complete preset.
    """
    matcher = ClassMatcher(clusters, classes, preset, **options)
    if auto_accepted(auto_accept):
        if matcher.mapping is None:
            raise ValueError("auto_accept needs a preset class for every cluster")
        if matcher.on_confirm is not None:
            matcher.confirm()
    else:
        _show(matcher.widget())
    return matcher
