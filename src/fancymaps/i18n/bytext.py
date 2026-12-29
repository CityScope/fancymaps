"""A text table keyed by the English text (``text,where,same_as,<languages>``): for pages translated by what they show.

    table = ByText(package_dir / "i18n" / "texts.csv", package_dir, ["map/**/*.js"], skip={"i18n.js"})
    table.problems()   # {"new": [...], "empty": [...], "holes": [...], "lost": [...]}
"""
from __future__ import annotations

import csv
import re
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Sequence

from .scan import NUMBER, _key, covers, texts_of
from .table import LANGUAGES as ALL

LANGUAGES = tuple(lang for lang in ALL if lang != "en")
COLUMNS = ("text", "where", "same_as", *LANGUAGES)


class ByText:
    """One table and the code it must cover.

    Args:
        file: The CSV.
        root: Folder the source patterns start at.
        sources: Glob patterns of the code.
        skip: File or folder names left out.
        patterns: Regexes of texts that are the same in every language (codes, sources).
        literals: Texts already translated elsewhere (census names).
        folders: Folders of shared page code always scanned.
        base: Rows of another table, read here and never written (texts both share).
    """

    def __init__(self, file: Path, root: Path, sources: Sequence[str], skip: Iterable[str] = (), patterns: Sequence[str] = (),
                 literals: Callable[[], Iterable[str]] = lambda: (),
                 folders: Sequence[Path] = (), base: Callable[[], Iterable[Dict[str, str]]] = lambda: ()) -> None:
        self.base = base
        self.file, self.root, self.sources, self.skip = Path(file), Path(root), list(sources), set(skip)
        self.folders = list(folders)
        self.patterns, self.literals = [re.compile(p) for p in patterns], literals

    def rows(self) -> List[Dict[str, str]]:
        """The rows of the table and of the shared one."""
        own = self.own_rows()
        have = {r["text"] for r in own}
        return own + [r for r in self.base() if r["text"] not in have]

    def own_rows(self) -> List[Dict[str, str]]:
        """The rows written in this table."""
        with open(self.file, encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def save(self, table: Iterable[Dict[str, str]], path: Path | None = None) -> None:
        """Writes a table, sorted by text.

        Args:
            table: Rows.
            path: File; the table's own by default.
        """
        path = Path(path or self.file)
        tmp = path.with_suffix(".part")
        with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, COLUMNS, extrasaction="ignore", restval="", lineterminator="\n")
            w.writeheader()
            w.writerows(sorted(table, key=lambda r: (r["text"].casefold(), r["text"])))
        tmp.replace(path)

    def words(self, lang: str) -> Dict[str, str]:
        """``{text: translation}``.

        Args:
            lang: Language code.
        """
        return {r["text"]: r[lang] for r in self.rows() if not r["same_as"] and r[lang]}

    def same(self) -> Dict[str, str]:
        """``{text: the text whose translation it shares}``."""
        return {r["text"]: r["same_as"] for r in self.rows() if r["same_as"] not in ("", "=")}

    def names(self) -> List[str]:
        """The texts that are the same in every language."""
        return [r["text"] for r in self.rows() if r["same_as"] == "="]

    def is_name(self) -> Callable[[str], bool]:
        """Whether a text stays the same in every language."""
        known = set(self.names())
        return lambda t: t in known or any(p.search(t) for p in self.patterns)

    def scan(self, folders: Iterable[Path] = ()) -> Dict[str, set]:
        """``{text: files}`` the code can show.

        Args:
            folders: More folders of page code.
        """
        files = [f for g in self.sources for f in self.root.glob(g)] + [f for d in [*self.folders, *folders] for g in ("*.js", "*.py", "*.html") for f in Path(d).glob(g)]
        out: Dict[str, set] = {}
        for f in sorted(set(files)):
            if not self.skip & {f.name, f.parent.name}:
                for t in texts_of(f.read_text(encoding="utf-8"), f.suffix == ".py"):
                    out.setdefault(t, set()).add(f.name)
        return out

    def problems(self, folders: Iterable[Path] = ()) -> Dict[str, list]:
        """What the table lacks: ``new`` texts, ``empty`` translations, ``holes`` (lost values) and ``lost`` ``same_as``.

        Args:
            folders: More folders of page code.
        """
        table, name = self.rows(), self.is_name()
        covered = covers({r["text"] for r in table} | set(self.literals()))
        found = {t: sorted(f) for t, f in self.scan(folders).items() if not name(t) and not covered(t)}
        holes = lambda t: sorted(h for h in re.findall(r"\{\w*\}", t) if h != "{any}")
        return {
            "new": sorted(found.items()),
            "empty": [(r["text"], [lg for lg in LANGUAGES if not r[lg]]) for r in table if not r["same_as"] and not all(r[lg] for lg in LANGUAGES)],
            "holes": [(r["text"], [lg for lg in LANGUAGES if r[lg] and holes(r[lg]) != holes(r["text"])]) for r in table
                      if "{}" in r["text"] and NUMBER.search(r["text"]) or not r["same_as"] and any(r[lg] and holes(r[lg]) != holes(r["text"]) for lg in LANGUAGES)],
            "lost": [(r["text"], r["same_as"]) for r in table if r["same_as"] not in ("", "=") and not covered(r["same_as"])],
        }

    def update(self, folders: Iterable[Path] = ()) -> int:
        """Adds a row per new text and rewrites ``where``.

        Args:
            folders: More folders of page code.

        Returns:
            Rows added.
        """
        table, found, new = self.own_rows(), self.scan(folders), self.problems(folders)["new"]
        places: Dict[str, set] = {}
        for t, files in found.items():
            places.setdefault(_key(t), set()).update(files)
        for r in table:
            r["where"] = " ".join(sorted(places.get(_key(r["text"]), ()))) or r["where"]
        self.save([*table, *({"text": t, "where": " ".join(f)} for t, f in new)])
        return len(new)
