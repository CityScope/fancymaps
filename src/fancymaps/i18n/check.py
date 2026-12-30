"""Finds texts a map could show untranslated."""
from __future__ import annotations

import ast
import re
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Set

from .table import LANGUAGES, folder, load, tables

#: browser files without texts
SKIP = {"style.js"}
CALL = re.compile(r"""(?<![\w.])(?:F\.)?t\(\s*['"]([\w.]+)['"]""")
STRING = re.compile(r"""//[^\n]*|/\*.*?\*/|(?<=[(,=:\[!&|?{};])\s*/(?![*/])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[gimsuy]*|'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`""", re.S)
ATTRIBUTE = re.compile(r"""(?:title|placeholder|aria-label)=\\?"([^"'<>]+)""")
BETWEEN = re.compile(r">([^<>]+)(?=<|$)")
WORD = re.compile(r"[^\W\d_]{2,}")
SENTENCE = re.compile(r"^[A-Z][a-z]+[.:…]?$|^[^\W\d_]{2,}[,:]?(?: [^\W\d_]{1,}[,:.…?]?)+$")
CODE = re.compile(r"[{}=;_\\#@|$]|\w\(|\)\.|https?:|^\.|px\b|^\d")
#: strings that are code, not text
ALLOWED = {"use strict", "Enter", "Escape", "English", "Point", "Polygon", "Feature", "Noto Sans Regular"}
#: a string handed to the console or an error is not on the map
UNSHOWN = re.compile(r"(?:console\.\w+|Error)\($")
MARKS = ("\u27e6", "\u27e7")


def _sources(root: Path, pattern: str) -> List[Path]:
    return sorted(p for p in root.rglob(pattern) if "node_modules" not in p.parts and "__pycache__" not in p.parts)


def literals(source: str) -> Set[str]:
    """The strings of a script that look like shown text.

    Args:
        source: JavaScript.
    """
    found: Set[str] = set()
    for match in STRING.finditer(source):
        text = next((g for g in match.groups() if g is not None), None)
        if not text or text.startswith("\n"):   # a comment, or a style sheet
            continue
        if UNSHOWN.search(source[max(0, match.start() - 20):match.start()]):
            continue
        pieces = ATTRIBUTE.findall(text) + BETWEEN.findall(text.replace("=>", ""))
        if "<" not in text and ">" not in text:
            pieces.append(text)
        for piece in pieces:
            piece = piece.strip()
            if WORD.search(piece) and piece not in ALLOWED and not CODE.search(piece) and SENTENCE.match(piece):
                found.add(piece)
    return found


def _strings(root: Path) -> tuple[Set[str], Set[str], Set[str]]:
    """``(keys called with t(), every quoted string, prefixes of built keys)`` of a package."""
    called: Set[str] = set()
    quoted: Set[str] = set()
    built: Set[str] = set()
    for path in _sources(root, "*.js"):
        source = path.read_text(encoding="utf-8")
        called.update(CALL.findall(source))
        quoted.update(g for m in STRING.finditer(source) for g in m.groups() if g)
    for path in _sources(root, "*.py"):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        quoted.update(n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str))
        built.update(n.values[0].value for n in ast.walk(tree) if isinstance(n, ast.JoinedStr) and n.values
                     and isinstance(n.values[0], ast.Constant) and re.fullmatch(r"[a-z][a-z0-9_]*\.", str(n.values[0].value)))
        called.update(n.args[0].value for n in ast.walk(tree) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "t"
                      and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str))
    return called, quoted, built


def check(package: str, others: Sequence[str] = ()) -> Dict[str, list]:
    """What a package's texts lack.

    Args:
        package: Package name or folder.
        others: Packages whose tables it also uses.

    Returns:
        ``missing`` keys, ``unused`` keys, ``languages`` (empty cells), ``holes`` (lost ``{name}``), ``literal`` texts in browser code.
    """
    root = folder(package)
    path = root / "i18n" / "texts.csv"
    own = load(path) if path.is_file() else {}
    known = {**tables(others), **own}
    called, quoted, built = _strings(root)
    prefixes = {k.split(".")[0] for k in known}
    shaped = {s for s in quoted if re.fullmatch(r"[a-z][a-z0-9]*\.[a-z0-9_]+", s) and s.split(".")[0] in prefixes
              and not s.endswith((".js", ".csv", ".json", ".py", ".html"))}
    holes = lambda text: sorted(re.findall(r"\{\w+\}", text))   # noqa: E731
    english = {row.get("en") for row in known.values()}
    literal = [(p.name, s) for p in _sources(root, "*.js") if p.name not in SKIP for s in sorted(literals(p.read_text(encoding="utf-8")))
               if not (p.parent.name == "shared" and s in english)]   # shared/ words are translated by their English text
    return {
        "missing": sorted((called | shaped) - set(known)),
        "unused": sorted(k for k in set(own) - quoted if not k.startswith((*built, "text."))),
        "languages": [(k, [c for c in LANGUAGES if c not in row]) for k, row in own.items() if len(row) < len(LANGUAGES)],
        "holes": [(k, c) for k, row in own.items() for c, text in row.items() if holes(text) != holes(row.get("en", ""))],
        "literal": literal,
    }


def rendered(page: str, others: Sequence[str] = (), keep: Iterable[str] = ()) -> List[str]:
    """Texts of a rendered page that did not come from the tables.

    Args:
        page: HTML file or address of a page using ``i18n.js``.
        others: Other packages in use.
        keep: Data texts (names, column labels).

    Returns:
        The untranslated pieces.
    """
    from playwright.sync_api import sync_playwright

    url = page if "://" in page else Path(page).resolve().as_uri()
    marked = {k: MARKS[0] + row.get("en", k) + MARKS[1] for k, row in tables(others).items()}
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        try:
            tab = browser.new_page(viewport={"width": 1400, "height": 900})
            tab.goto(url)
            tab.wait_for_timeout(500)
            tab.evaluate("(m) => FancyMaps.i18n.use('xx', m)", marked)
            tab.wait_for_timeout(300)
            texts = tab.evaluate("() => FancyMaps.i18n.shown(document.body)")
        finally:
            browser.close()
    return untranslated(texts, keep)


def untranslated(texts: Iterable[str], keep: Iterable[str] = ()) -> List[str]:
    """What is left of marked texts once translations and data are removed.

    Args:
        texts: Texts of a page.
        keep: Data texts.
    """
    inner = re.compile(f"{MARKS[0]}[^{MARKS[0]}{MARKS[1]}]*{MARKS[1]}")
    data = sorted(set(keep), key=len, reverse=True)
    out: Set[str] = set()
    for text in texts:
        while inner.search(text):
            text = inner.sub("\n", text)
        for name in data:
            text = text.replace(name, "\n")
        out.update(p.strip() for p in text.split("\n") if WORD.search(p) and p.strip() not in ("km", "3D"))
    return sorted(out)
