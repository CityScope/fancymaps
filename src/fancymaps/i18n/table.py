"""Loads, merges and writes the text tables."""
from __future__ import annotations

import csv
import json
from functools import lru_cache
from importlib.util import find_spec
from pathlib import Path
from typing import Dict, Iterable, Optional, Sequence

LANGUAGES = ("en", "es", "ca", "eu", "de", "fr", "pt", "tr", "ru", "vi", "zh", "ja", "ar", "he")
NAMES = {"en": "English", "es": "Español", "ca": "Català", "eu": "Euskara", "de": "Deutsch", "fr": "Français", "pt": "Português",
         "tr": "Türkçe", "ru": "Русский", "vi": "Tiếng Việt", "zh": "中文", "ja": "日本語", "ar": "العربية", "he": "עברית"}

Table = Dict[str, Dict[str, str]]


def folder(package: str) -> Path:
    """The folder of an installed package.

    Args:
        package: Package name or folder path.

    Raises:
        ModuleNotFoundError: Unknown package.
    """
    if not package.isidentifier() and Path(package).is_dir():
        return Path(package)
    spec = find_spec(package)
    if spec is None or not spec.submodule_search_locations:
        raise ModuleNotFoundError(f"no package {package!r}")
    return Path(next(iter(spec.submodule_search_locations)))


def load(path: Path) -> Table:
    """Reads one table.

    Args:
        path: A ``texts.csv``.

    Raises:
        ValueError: A key appears twice.
    """
    out: Table = {}
    with open(path, encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            key = row.pop("key")
            if key in out:
                raise ValueError(f"key {key!r} twice in {path}")
            out[key] = {lang: text for lang, text in row.items() if text}
    return out


@lru_cache(maxsize=None)
def _merged(packages: tuple) -> Table:
    out: Table = {}
    for package in packages:
        out.update(load(folder(package) / "i18n" / "texts.csv"))
    return out


def tables(packages: Iterable[str] = ()) -> Table:
    """The tables of fancymaps and ``packages``; later ones win.

    Args:
        packages: Other packages in use.
    """
    return _merged(tuple(dict.fromkeys(("fancymaps", *packages))))


def t(key: str, lang: str = "en", packages: Sequence[str] = (), **values: object) -> str:
    """A text by key (the key itself when unknown).

    Args:
        key: Text key.
        lang: Language code; English when missing.
        packages: Other packages in use.
        **values: Fill the ``{name}`` places.
    """
    row = tables(packages).get(key, {})
    text = row.get(lang) or row.get("en") or key
    for name, value in values.items():
        text = text.replace("{" + name + "}", str(value))
    return text


def payload(packages: Sequence[str] = (), languages: Optional[Sequence[str]] = None) -> dict:
    """What a page needs.

    Args:
        packages: Other packages in use.
        languages: Languages offered; all by default.

    Returns:
        ``{"langs": {code: name}, "texts": {code: {key: text}}}``.
    """
    langs = list(dict.fromkeys(("en", *(languages or LANGUAGES))))
    table = tables(packages)
    return {"langs": {code: NAMES.get(code, code) for code in langs},
            "texts": {code: {k: row[code] for k, row in table.items() if code in row} for code in langs}}


def script(packages: Sequence[str] = (), languages: Optional[Sequence[str]] = None) -> str:
    """The page's table as a script to put before ``i18n.js``.

    Args:
        packages: See :func:`payload`.
        languages: See :func:`payload`.
    """
    data = json.dumps(payload(packages, languages), ensure_ascii=False, separators=(",", ":"))
    return "window.FM_TEXTS=" + data.replace("</", "<\\/") + ";"


def write(out_dir: Path, packages: Sequence[str] = (), languages: Optional[Sequence[str]] = None) -> Path:
    """Writes the script to ``<out_dir>/texts.js``.

    Args:
        out_dir: Folder of the map.
        packages: See :func:`payload`.
        languages: See :func:`payload`.
    """
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "texts.js"
    path.write_text(script(packages, languages), encoding="utf-8")
    return path
