"""``Map``: layers and panels in one self-contained HTML page."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

from ..basemap import ATTRIBUTION, BASEMAP_STYLES, DEFAULT_BASEMAP
from ..basemap.extra import TileBasemap
from ..i18n import LANGUAGES, script, t, tables
from ..layers.raster import Raster
from ..layers.vector import Buildings, Layer
from ..panels import Legend
from ..panels.controls import SECTIONS
from ..panels.shared import PAGE_FILES, shared_parts
from ..templates import _js_file
from ..views import View
from .backgrounds import backgrounds
from .controls_build import TERRARIUM, build_controls, colour_choices, is_fixed_color, share_scales, view_states

#: default centre ``(lon, lat)``: Cambridge, Massachusetts
CAMBRIDGE = (-71.11, 42.375)
MAPLIBRE = "https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl"
FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
DECK = "https://unpkg.com/deck.gl@9.0.38/dist.min.js"


def _json(value: Any) -> str:
    """JSON safe inside a ``<script>``."""
    return json.dumps(value, separators=(",", ":"), default=str).replace("</", "<\\/")


def _as_list(code: Union[str, Sequence[str], None]) -> List[str]:
    """One string or a list of strings."""
    return [] if code is None else [code] if isinstance(code, str) else list(code)


class _ControlsRequest:
    """Where :meth:`Map.controls` puts the controls among the panels; built when the page is written."""

    name = "controls"
    title = "controls.title"

    def __init__(self) -> None:
        self.requests: List[tuple] = []
        self.sections: Optional[Sequence[str]] = None
        self.open = False

    def scripts(self) -> List[str]:
        """Not used before the controls are built."""
        return []

    def payload(self) -> dict:
        """Not used before the controls are built."""
        return {"name": self.name}


def _for_srcdoc(page: str) -> str:
    """The page for an ``srcdoc`` frame (notebooks).

    MapLibre ignores its worker there, as their origins differ; a ``data:`` worker has the same ``null`` origin.
    """
    worker = f'data:text/javascript,importScripts("{MAPLIBRE}-csp-worker.js")'
    return page.replace(f'<script src="{MAPLIBRE}.js"></script>',
                        f'<script src="{MAPLIBRE}-csp.js"></script><script>maplibregl.setWorkerUrl({_json(worker)});</script>')


class Map:
    """An interactive map.

    Args:
        center: ``(lon, lat)``; default fits the layers, else Cambridge MA.
        basemap: ``positron``, ``bright``, ``liberty``, ``dark``, ``satellite`` (Esri imagery), ``bw``
            (black and white), a :class:`~fancymaps.basemap.extra.TileBasemap` or a style URL.
        zoom: Start zoom.
        title: Page title.
        three_d: Start in 3D: tilted, with buildings extruded.
        texts: Translations of the map's own texts (layer names, labels, categories): ``{"es": {"Schools": "Escuelas"}}``.
            A language is offered only when it has all of them.
        bounds: ``(west, south, east, north)`` of the first view, instead of ``center`` and ``zoom``.
        terrain: Raise the ground from public elevation tiles in 3D.
        exaggeration: Vertical exaggeration of the terrain at start.
        ground_transparency: 0 to 1, how much of what is below the ground shows through it.
        extra_js: Scripts run after the map is made (they use ``window.fancymap``).
        extra_css: Style added to the page.
        hillshade: Shade the relief from the same elevation tiles, in 2D and 3D, with a switch in the controls.
            ``"off"`` offers the switch and starts without the shading.
        basemaps: Backgrounds offered besides the four OpenFreeMap styles: ``"satellite"``, ``"bw"``
            or :class:`~fancymaps.basemap.extra.TileBasemap` objects.

    Raises:
        ValueError: A transparency or exaggeration out of range, an unknown ``hillshade`` or background.
    """

    def __init__(self, center: Optional[tuple] = None, basemap: Union[str, TileBasemap] = DEFAULT_BASEMAP, zoom: float = 12,
                 title: Optional[str] = None, three_d: bool = False, texts: Optional[Dict[str, Dict[str, str]]] = None,
                 bounds: Optional[Sequence[float]] = None, terrain: bool = False, exaggeration: float = 1.0,
                 ground_transparency: float = 0.6, extra_js: Union[str, Sequence[str], None] = None,
                 extra_css: Union[str, Sequence[str], None] = None, hillshade: Union[bool, str] = False,
                 basemaps: Sequence[Union[str, TileBasemap]] = ()) -> None:
        if not 0 <= ground_transparency <= 1 or exaggeration <= 0:
            raise ValueError("ground_transparency is between 0 and 1 and exaggeration is positive")
        if hillshade not in (True, False, "off"):
            raise ValueError(f"hillshade is True, False or 'off', got {hillshade!r}")
        self.center, self.zoom, self.hillshade = center, zoom, hillshade
        self.basemap, self.backgrounds = backgrounds(basemap, basemaps)
        self.title, self.three_d = title or t("map.title"), three_d
        self.texts = texts or {}
        self.bounds, self.terrain, self.exaggeration = bounds, terrain, exaggeration
        self.ground_transparency = ground_transparency
        self.extra_js, self.extra_css = _as_list(extra_js), _as_list(extra_css)
        self.layers: List[Layer] = []
        self.panels: List[Any] = []
        self.views: List[View] = []

    def add(self, *items: Any) -> "Map":
        """Adds layers, views or panels (anything with ``name``, ``payload()``, ``scripts()``).

        Args:
            *items: Layers, :class:`~fancymaps.views.View` objects and panels.

        Returns:
            ``self``.

        Raises:
            TypeError: Neither a layer, a view nor a panel.
            ValueError: Two layers or two views with one name.
        """
        for item in items:
            if isinstance(item, (Layer, View)):
                into = self.layers if isinstance(item, Layer) else self.views
                if any(other.name == item.name for other in into):
                    raise ValueError(f"two layers or views named {item.name!r}")
                into.append(item)
            elif hasattr(item, "payload") and hasattr(item, "scripts"):
                self.panels.append(item)
            else:
                raise TypeError(f"not a layer, view or panel: {type(item).__name__}")
        return self

    def controls(self, color_columns: Union[Sequence, Mapping] = (), layer: Optional[str] = None,
                 sections: Optional[Sequence[str]] = None, open: bool = False) -> "Map":
        """Adds the standard controls: one shape per layer, "Colour by" and basemap.

        Args:
            color_columns: Columns (names or :class:`~fancymaps.style.colorby.ColorBy`) offered in "Colour by",
                or ``{layer name: columns}``.
            layer: Layer of a list of columns; default the first.
            sections: Blocks of the panel to show, from :data:`fancymaps.panels.controls.SECTIONS`. Default all.
            open: Start with the panel open. On a phone it starts closed.

        Returns:
            ``self``.

        Raises:
            ValueError: Unknown layer, column or section.
        """
        unknown = set(sections or ()) - set(SECTIONS)
        if unknown:
            raise ValueError(f"unknown sections {sorted(unknown)}; there are {list(SECTIONS)}")
        request = next((p for p in self.panels if isinstance(p, _ControlsRequest)), None)
        if request is None:
            request = _ControlsRequest()
            self.panels.append(request)
        groups = color_columns.items() if isinstance(color_columns, Mapping) else [(layer, color_columns)]
        new = [(name, column) for name, columns in groups for column in columns]
        colour_choices(self.layers, new)   # fails here for unknown names
        request.requests += new
        request.open = request.open or open
        if sections is not None:
            request.sections = list(sections)
        return self

    def _controls_panel(self, request: Optional[_ControlsRequest]) -> Any:
        """The controls of this map as it is now."""
        colors = colour_choices(self.layers, request.requests if request else ())
        views = view_states(self.views, self.layers)
        for state in views:
            for name, column in state["color"].items():
                columns = colors.setdefault(name, [])
                if column not in columns and not is_fixed_color(column):
                    columns.append(column)
        panel = build_controls(self.layers, colors, views, self.basemap, self.three_d,
                               self.exaggeration if self.terrain else None, self.hillshade, self.backgrounds)
        if request:
            panel.sections, panel.open = request.sections, request.open
        return panel

    def _panels(self) -> List[Any]:
        """The panels as written: controls built (added when views, depth or terrain need them) and a legend."""
        share_scales(self.layers)
        panels = [self._controls_panel(p) if isinstance(p, _ControlsRequest) else p for p in self.panels]
        needed = self.views or self.terrain or self.hillshade or self.backgrounds or any(
            la.deep or la.info or not la.visible or (isinstance(la, Raster) and la.opacity_slider) for la in self.layers)
        if needed and not any(p.name == "controls" for p in panels):
            panels.append(self._controls_panel(None))
        if any(p.name == "legend" for p in panels):
            return panels
        controls = [p for p in panels if p.name == "controls"]
        chosen = {c["key"] for p in controls for c in getattr(p, "color_columns", None) or ()}
        painted = [i for p in controls for s in getattr(p, "shapes", None) or () for i in s["layers"]]
        items: List[Dict[str, Any]] = []
        for item in (i for layer in self.layers for i in layer.legend_items()):
            column = item.pop("column", None)
            replaced = column in chosen and any(i in item["layers"] for i in painted)
            same = next((o for o in items if {**o, "layers": 0} == {**item, "layers": 0}), None)
            if same:
                same["layers"] += item["layers"]
            elif not replaced:   # the controls tell the scale of the layers they paint
                items.append(item)
        follow = bool(chosen) or any(getattr(p, "color_groups", None) or getattr(p, "views", None) for p in controls)  # listens too when items exist
        return [Legend(items, follow=True), *panels] if items or follow else panels

    def own_texts(self, panels: Optional[List[Any]] = None) -> List[str]:
        """The texts of this map that no table translates: layer names, popup columns, labels, titles and categories.

        Args:
            panels: Panels already built, to read them once.

        Returns:
            Texts as shown in English.
        """
        found = [layer.name for layer in self.layers]
        found += [c.replace("_", " ") for layer in self.layers if not layer.popup_js for c in [*layer.popup, *layer.rest()]]
        found += [v for layer in self.layers for scale in layer.scales.values() for v in scale.formats().get("labels", {}).values()]

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in ("label", "title", "info") and isinstance(value, str):
                        found.append(value)
                    elif key == "labels" and isinstance(value, dict):
                        found.extend(map(str, value.values()))
                    elif key == "categories" and isinstance(value, dict):
                        found.extend(str(k) for k, color in value.items() if k != color)
                    else:
                        walk(value)
            elif isinstance(node, (list, tuple)):
                for value in node:
                    walk(value)

        for panel in panels if panels is not None else self._panels():
            walk(panel.options())
        known = tables()
        return [text for text in dict.fromkeys(found) if text and text not in known]

    def languages(self, panels: Optional[List[Any]] = None) -> List[str]:
        """Languages with every text of the map.

        Args:
            panels: Panels already built.

        Returns:
            Codes, English first.
        """
        own = self.own_texts(panels)
        return ["en", *(code for code in LANGUAGES if code != "en" and all(self.texts.get(code, {}).get(text) for text in own))]

    def _config(self, panels: List[Any]) -> Dict[str, Any]:
        """The data of the page."""
        bounds = None
        if self.bounds is not None:
            west, south, east, north = (float(v) for v in self.bounds)
            bounds = [[west, south], [east, north]]
        elif self.center is None and self.layers:
            boxes = [layer.table.total_bounds for layer in self.layers if len(layer.table)]
            if boxes:
                bounds = [[float(min(b[0] for b in boxes)), float(min(b[1] for b in boxes))],
                          [float(max(b[2] for b in boxes)), float(max(b[3] for b in boxes))]]
        specs = [{**layer.spec(), "extrude": isinstance(layer, Buildings)} for layer in self.layers]
        styles = {**BASEMAP_STYLES, **{key: style for key, (_, style) in self.backgrounds.items()}}
        out = {"style": styles.get(self.basemap, self.basemap), "basemaps": styles,
               "center": list(self.center or CAMBRIDGE), "zoom": self.zoom, "bounds": bounds,
               "pitch": 55 if self.three_d else 0, "layers": specs, "panels": [p.payload() for p in panels],
               "attribution": ATTRIBUTION, "texts": self.texts}
        if self.terrain:
            out["terrain"] = {"terrain": TERRARIUM, "exaggeration": self.exaggeration}
        if self.hillshade:
            out["hillshade"] = TERRARIUM
            if self.hillshade == "off":
                out["hillshadeOff"] = True
        if self.basemap in self.backgrounds:
            out["basemapKey"] = self.basemap
        if any(la.deep for la in self.layers):
            out["ground"] = self.ground_transparency
        return out

    def to_html(self) -> str:
        """The page as one self-contained document (library and basemap from the web).

        Returns:
            HTML.
        """
        panels = self._panels()
        config = self._config(panels)
        deep = any(la.deep for la in self.layers)
        extra = ["decode.js"] if any("packed" in s["data"] for s in config["layers"] if "data" in s) else []
        extra += ["below.js"] if deep else []
        symbols = any(s.get("symbol") for s in config["layers"])
        extra += ["relief.js"] if self.hillshade or symbols or self.backgrounds else []
        files = list(dict.fromkeys([*(f for p in panels for f in p.scripts()), "shared/num.js", "core.js", "i18n.js", *PAGE_FILES, "window.js", "view3d.js", *extra, "page.js"]))
        scripts = [script(languages=self.languages(panels))] + [(FRONTEND / f).read_text(encoding="utf-8") for f in files] + [_js_file("simple_map.js")]
        custom = "".join(f"window.__popups[{_json(layer.name)}]={layer.popup_js};" for layer in self.layers if layer.popup_js)
        if custom:
            scripts.insert(1, "".join((FRONTEND / f).read_text(encoding="utf-8") for f in ("core.js", "i18n.js"))
                           + "".join(shared_parts("popup")) + "window.__popups={};" + custom)
        scripts += self.extra_js
        head_js = f'<script src="{DECK}"></script>' if deep else ""
        body = "".join("<script>" + s.replace("</script", "<\\/script") + "</script>\n" for s in scripts[:len(scripts) - 1 - len(self.extra_js)])
        tail = "".join("<script>" + s.replace("</script", "<\\/script") + "</script>\n" for s in scripts[len(scripts) - 1 - len(self.extra_js):])
        css = "".join("<style>" + c.replace("</style", "<\\/style") + "</style>\n" for c in self.extra_css)
        return (
            f'<!DOCTYPE html>\n<html><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>{html.escape(self.title)}</title>\n'
            f'<link rel="stylesheet" href="{MAPLIBRE}.css"><script src="{MAPLIBRE}.js"></script>{head_js}\n'
            "<style>html,body,#map{margin:0;width:100%;height:100%}.maplibregl-popup-content td{padding-right:8px}"
            ".fm-pop{overflow-wrap:anywhere}.fm-pop table{width:100%}.fm-pop td{vertical-align:top}</style>\n"
            f'{css}</head><body><div id="map"></div>\n{body}'
            f"<script>window.__fancymap={_json(config)};</script>\n"
            f"{tail}</body></html>\n"
        )

    def save(self, path: Union[str, Path]) -> Path:
        """Writes the page.

        Args:
            path: HTML file.

        Returns:
            The path.
        """
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.to_html(), encoding="utf-8")
        return out

    def _repr_html_(self) -> str:
        """The map inside a notebook cell."""
        return (f'<iframe srcdoc="{html.escape(_for_srcdoc(self.to_html()), quote=True)}" '
                'style="width:100%;height:520px;border:0"></iframe>')
