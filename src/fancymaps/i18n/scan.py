"""The texts that JavaScript, Python and html code shows: for tables keyed by the English text (:mod:`.bytext`)."""
from __future__ import annotations

import ast
import html
import re
from typing import Callable, Iterable

NUMBER = re.compile(r"[-+\u2212]?\d(?:[\d.,]*\d)?")
WORD = re.compile(r"[^\W\d_]{2,}")
JS = re.compile(r"""//[^\n]*|/\*.*?\*/|(?<=[(,=:\[!&|?{};])\s*/(?![*/])(?:[^/\\\n\[]|\\.|\[(?:[^\]\\\n]|\\.)*\])+/[gimsuy]*|'((?:[^'\\\n]|\\.)*)'|"((?:[^"\\\n]|\\.)*)"|`((?:[^`\\]|\\.)*)`""", re.S)
HOLE = "\x00"      # a value the code puts into a text
INSIDE = re.compile(r"\$\{((?:[^{}]|\{[^{}]*\})*)\}")
JOINED = re.compile(r"\s*\+[^'\"`;\n]{1,160}\+\s*")
ATTRIBUTE = re.compile(r"""(?:title|placeholder|aria-label|data-tip|data-label)=(?:"([^"]+)"|'([^']+)')""")
SHOWN = re.compile(r"""(?:textContent|innerText|\.title|\.placeholder|\.label|ariaLabel)\s*\+?=\s*(?:[^;'"`]*\?\s*)?$|(?:label|title|name|text|tip)["']?:\s*$|(?:title|placeholder|aria-label)['"],\s*$""")
CODE = re.compile(r"[{}=;_\\#@|<>]|\w\(|\)\.|^\W*$|https?:|\.\w{2,4}$|^[a-z][\w-]*$|px\b|`|^[./]|^(?:Noto|Segoe) |^TypeError|' \+ |\bvar\b|\bnull\b")


def _plain(t: str) -> str:
    t = re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"\\(.)", r"\1", t))).strip()


def _pieces(t: str, shown: bool) -> Iterable[str]:
    """The texts a string of the code puts on the page. ``shown``: it is assigned to something that is read as text."""
    if "<" in t or ">" in t:
        for m in ATTRIBUTE.finditer(t):
            yield m[1] or m[2]
        if not re.search(r"</?(?:style|script)|\{[\w-]+:", t):
            yield from re.findall(r">([^<>]+)(?=<|$)", re.sub(r"=>", "", t))
            if (m := re.match(r"([^<>=\"';]+)</", t)):
                yield m[1]
    elif shown or (" " in t.strip() and re.match(r"[A-Z+][\w+]", t)):
        yield t


def texts_of(source: str, python: bool = False) -> set:
    """The texts the code of a page shows.

    Args:
        source: Code of a script, a page or a module.
        python: The code is Python.

    Returns:
        The texts, numbers as ``{}``.
    """
    found = []
    if python:
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef)) and node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant):
                node.body[0].value.value = None      # a docstring is not on the page
        for node in ast.walk(ast.parse(source)):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                t = node.value
                if "function" in t or "=>" in t or "addEventListener" in t:
                    found += texts_of(t)
                elif "<" in t:
                    found += _pieces(t, False)
    else:
        if source.lstrip().startswith("<"):         # a page: its elements, and apart from them its scripts
            found += _pieces(re.sub(r"<(script|style).*?</\1>", "", source, flags=re.S), False)
            source = "\n".join(re.findall(r"<script[^>]*>(.*?)</script>", source, re.S))
        whole, end, shown = "", None, False      # the text being put together from 'a ' + value + ' b'
        for m in [*JS.finditer(source), None]:
            t = m and next((g for g in m.groups() if g is not None), None)
            if m and t is None:
                continue
            if m and end is not None and JOINED.fullmatch(source, end, m.start()):
                whole += HOLE
            else:
                found += _pieces(whole, shown)
                whole, shown = "", bool(m and SHOWN.search(source[max(0, m.start() - 90):m.start()]))
            if m:
                for inner in INSIDE.findall(t):
                    found += texts_of(inner)
                whole, end = whole + INSIDE.sub(HOLE, t), m.end()
    out = set()
    for t in found:
        t = _plain(t).strip(HOLE + " ")
        if WORD.search(t) and not CODE.search(t) and len(t) < 400:
            out.add(NUMBER.sub("{}", t).replace(HOLE, "{}") if HOLE in t else t)     # the page looks a text up with all its numbers as {}, or none
    return out


def _key(t: str) -> str:
    return re.sub(r"\$?\{\}(?:,\{\})*", "{}", re.sub(r"\{\w*\}", "{}", NUMBER.sub("{}", t))).replace(":", "").strip(" .,\u00b7()|\u2192\u2014\u2013-+/%").casefold()


def covers(known: Iterable[str]) -> Callable[[str], bool]:
    """Whether a text, or every piece of it, is known, joined the way the page's translator does.

    Args:
        known: Texts of the tables.

    Returns:
        The test.
    """
    known = {_key(k) for k in known}

    def covered(t: str) -> bool:
        k = _key(t)
        if k in known or f"{k} {{}}" in known or not WORD.search(re.sub(r"\{\w*\}", "", t)):
            return True
        cuts = ([p for p in t.split(sep) if p.strip()] for sep in (": ", " (", " \u00b7 ", " \u2014 ", ", "))
        return any(len(parts) > 1 and all(covered(p) for p in parts) for parts in cuts)

    return covered


