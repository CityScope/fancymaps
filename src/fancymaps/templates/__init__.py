"""Reading the JavaScript and html files of the map."""
from __future__ import annotations

import re
from pathlib import Path

from ..i18n import t



_JS_DIR = Path(__file__).resolve().parent   # the JavaScript and html templates live next to this module


_TEXT = re.compile(r"""__T\("([\w.]+)"\)|__T:([\w.]+?)__""")


def _text(match: re.Match) -> str:
    """The text of a key: a JavaScript string for ``__T("key")``, bare for ``__T:key__`` in HTML."""
    if match.group(2):
        return t(match.group(2))
    return "'" + t(match.group(1)).replace("\\", "\\\\").replace("'", "\\'") + "'"


def _js_file(name: str) -> str:
    """Text of the JavaScript file ``name`` of the ``js`` folder."""
    return _TEXT.sub(_text, (_JS_DIR / name).read_text(encoding="utf-8"))


TILES_OLD = "maplibregl.addProtocol('pmtiles', protocol.tile);"
_TILES_A, _TILES_B = "/*tile-source*/", "/*end-tile-source*/"


def tile_source_js() -> str:
    """The reader of the map's tiles (``tile_source.js``), registered: goes after ``const protocol = new pmtiles.Protocol();``."""
    return _TILES_A + "\n" + _js_file("tile_source.js") + "    const tileReader = fastTiles(protocol); maplibregl.addProtocol('pmtiles', tileReader.tile);\n    " + _TILES_B


def refresh_tile_source(html: str) -> str:
    """A built page with the present tile reader."""
    import re

    if _TILES_A in html:
        return re.sub(re.escape(_TILES_A) + ".*?" + re.escape(_TILES_B), lambda m: tile_source_js(), html, count=1, flags=re.S)
    main = "window.__mainMap = map;"
    if TILES_OLD not in html or main not in html:
        return html
    return html.replace(TILES_OLD, tile_source_js(), 1).replace(main, main + " tileReader.watch(map);", 1)


def _js_template(name: str, values: list) -> str:
    """JavaScript file ``name`` with ``__PY_k__`` replaced by ``values[k]``."""
    text = _js_file(name).replace("__TILE_SOURCE__", tile_source_js())
    for k, v in enumerate(values):
        text = text.replace(f"__PY_{k}__", str(v))
    return text
