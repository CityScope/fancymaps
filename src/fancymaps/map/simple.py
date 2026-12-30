"""``Map``: layers and panels in one self-contained HTML page."""
from __future__ import annotations

import html
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

from ..basemap import ATTRIBUTION, BASEMAP_STYLES, DEFAULT_BASEMAP
from ..i18n import LANGUAGES, script, t, tables
from ..layers.vector import Buildings, Layer
from ..panels import Controls, Legend
from ..panels.shared import PAGE_FILES, shared_parts
from ..style.colorby import ColorBy
from ..templates import _js_file

#: default centre ``(lon, lat)``: Cambridge, Massachusetts
CAMBRIDGE = (-71.11, 42.375)
MAPLIBRE = "https://unpkg.com/maplibre-gl@4.7.1/dist/maplibre-gl"
FRONTEND = Path(__file__).resolve().parents[1] / "frontend"
BASEMAP_TEXTS = {"positron": "basemap.positron", "bright": "basemap.bright", "liberty": "basemap.liberty", "dark": "basemap.dark"}


def _json(value: Any) -> str:
    """JSON safe inside a ``<script>``."""
    return json.dumps(value, separators=(",", ":"), default=str).replace("</", "<\\/")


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
        basemap: ``positron``, ``bright``, ``liberty``, ``dark`` or a style URL.
        zoom: Start zoom.
        title: Page title.
        three_d: Start tilted with buildings extruded.
        texts: Translations of the map's own texts (layer names, labels, categories): ``{"es": {"Schools": "Escuelas"}}``.
            A language is offered only when it has all of them.
    """

    def __init__(self, center: Optional[tuple] = None, basemap: str = DEFAULT_BASEMAP, zoom: float = 12,
                 title: Optional[str] = None, three_d: bool = False, texts: Optional[Dict[str, Dict[str, str]]] = None) -> None:
        self.center, self.basemap, self.zoom = center, basemap, zoom
        self.title, self.three_d = title or t("map.title"), three_d
        self.texts = texts or {}
        self.layers: List[Layer] = []
        self.panels: List[Any] = []

    def add(self, *items: Any) -> "Map":
        """Adds layers or panels (anything with ``name``, ``payload()``, ``scripts()``).

        Args:
            *items: Layers and panels.

        Returns:
            ``self``.

        Raises:
            TypeError: Neither a layer nor a panel.
            ValueError: Two layers with one name.
        """
        for item in items:
            if isinstance(item, Layer):
                if any(layer.name == item.name for layer in self.layers):
                    raise ValueError(f"two layers named {item.name!r}")
                self.layers.append(item)
            elif hasattr(item, "payload") and hasattr(item, "scripts"):
                self.panels.append(item)
            else:
                raise TypeError(f"not a layer or panel: {type(item).__name__}")
        return self

    def controls(self, color_columns: Sequence[Union[str, ColorBy]] = ()) -> "Map":
        """Adds the standard controls: one shape per layer, "Colour by" and basemap.

        Args:
            color_columns: Columns of the first layer offered in "Colour by".

        Returns:
            ``self``.
        """
        specs = []
        for column in color_columns:
            scale = column if isinstance(column, ColorBy) else ColorBy(column)
            first = self.layers[0]
            first.columns = list(dict.fromkeys([*first.columns, scale.column]))
            specs.append(scale.fit(first.table[scale.column]).spec())
        entries, extrude = [], []
        for layer in self.layers:
            ids = [f"fm:{layer.name}"]
            if isinstance(layer, Buildings):
                extrude += ids
                ids += [f"{ids[0]}-3d"] if self.three_d else []
            entries.append({"key": layer.name, "label": layer.name, "layers": ids})
        basemaps = {key: BASEMAP_TEXTS[key] for key in BASEMAP_STYLES}
        button = {"extrude": extrude, "height": "_height"} if extrude and not self.three_d else None
        # "Colour by" paints the first layer; the others are switches
        return self.add(Controls(basemaps=basemaps, basemap=self.basemap, color_columns=specs, shapes=entries[:1],
                                 overlays=[{**e, "on": True} for e in entries[1:]], three_d=button))

    def _panels(self) -> List[Any]:
        """The panels, plus the legend of every layer unless one was added."""
        if any(p.name == "legend" for p in self.panels):
            return self.panels
        chosen = {c["key"] for p in self.panels if p.name == "controls" for c in getattr(p, "color_columns", None) or ()}
        items: List[Dict[str, Any]] = []
        for item in (i for layer in self.layers for i in layer.legend_items()):
            column = item.pop("column", None)
            painted = column in chosen and self.layers and any(i in item["layers"] for i in self._painted())
            same = next((o for o in items if {**o, "layers": 0} == {**item, "layers": 0}), None)
            if same:
                same["layers"] += item["layers"]
            elif not painted:   # the controls tell the scale of the layers they paint
                items.append(item)
        return [Legend(items, follow=bool(chosen)), *self.panels] if items or chosen else self.panels

    def _painted(self) -> List[str]:
        """Ids of the layers painted by "Colour by"."""
        return [i for p in self.panels if p.name == "controls" for s in getattr(p, "shapes", None) or () for i in s["layers"]]

    def own_texts(self) -> List[str]:
        """The texts of this map that no table translates: layer names, popup columns, labels, titles and categories.

        Returns:
            Texts as shown in English.
        """
        found = [layer.name for layer in self.layers]
        found += [c.replace("_", " ") for layer in self.layers if not layer.popup_js for c in layer.popup]

        def walk(node: Any) -> None:
            if isinstance(node, dict):
                for key, value in node.items():
                    if key in ("label", "title") and isinstance(value, str):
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

        for panel in self._panels():
            walk(panel.options())
        known = tables()
        return [text for text in dict.fromkeys(found) if text and text not in known]

    def languages(self) -> List[str]:
        """Languages with every text of the map.

        Returns:
            Codes, English first.
        """
        own = self.own_texts()
        return ["en", *(code for code in LANGUAGES if code != "en" and all(self.texts.get(code, {}).get(text) for text in own))]

    def _config(self, panels: List[Any]) -> Dict[str, Any]:
        """The data of the page."""
        bounds = None
        if self.center is None and self.layers:
            boxes = [layer.table.total_bounds for layer in self.layers if len(layer.table)]
            if boxes:
                bounds = [[float(min(b[0] for b in boxes)), float(min(b[1] for b in boxes))],
                          [float(max(b[2] for b in boxes)), float(max(b[3] for b in boxes))]]
        specs = [{**layer.spec(), "extrude": isinstance(layer, Buildings)} for layer in self.layers]
        return {"style": BASEMAP_STYLES.get(self.basemap, self.basemap), "basemaps": BASEMAP_STYLES,
                "center": list(self.center or CAMBRIDGE), "zoom": self.zoom, "bounds": bounds,
                "pitch": 55 if self.three_d else 0, "layers": specs, "panels": [p.payload() for p in panels],
                "attribution": ATTRIBUTION, "texts": self.texts}

    def to_html(self) -> str:
        """The page as one self-contained document (library and basemap from the web).

        Returns:
            HTML.
        """
        panels = self._panels()
        files = list(dict.fromkeys([*(f for p in panels for f in p.scripts()), "core.js", *PAGE_FILES]))
        scripts = [script(languages=self.languages())] + [(FRONTEND / f).read_text(encoding="utf-8") for f in files] + [_js_file("simple_map.js")]
        custom = "".join(f"window.__popups[{_json(layer.name)}]={layer.popup_js};" for layer in self.layers if layer.popup_js)
        if custom:
            scripts.insert(1, "".join((FRONTEND / f).read_text(encoding="utf-8") for f in ("core.js", "i18n.js"))
                           + "".join(shared_parts("popup")) + "window.__popups={};" + custom)
        body = "".join("<script>" + s.replace("</script", "<\\/script") + "</script>\n" for s in scripts[:-1])
        return (
            f'<!DOCTYPE html>\n<html><head><meta charset="utf-8">\n'
            f'<meta name="viewport" content="width=device-width,initial-scale=1">\n<title>{html.escape(self.title)}</title>\n'
            f'<link rel="stylesheet" href="{MAPLIBRE}.css"><script src="{MAPLIBRE}.js"></script>\n'
            "<style>html,body,#map{margin:0;width:100%;height:100%}.maplibregl-popup-content td{padding-right:8px}</style>\n"
            f'</head><body><div id="map"></div>\n{body}'
            f"<script>window.__fancymap={_json(self._config(panels))};</script>\n"
            f"<script>{scripts[-1]}</script>\n</body></html>\n"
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
