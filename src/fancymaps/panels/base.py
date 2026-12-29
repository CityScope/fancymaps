"""What every panel is: a name, a JSON payload and the browser files that draw it."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Iterable, List, Mapping, Sequence

from .shared import PAGE_FILES

#: files every panel needs, in load order
CORE_SCRIPTS = ("shared/num.js", "core.js", "style.js", "i18n.js", "math.js", "sampledb.js", "sample.js", "compare.js", "colorby.js", "panel.js", *PAGE_FILES)


def merge_scripts(*groups: Iterable[str]) -> List[str]:
    """Joins script lists keeping the first place of every file.

    Args:
        *groups: Lists of file names.

    Returns:
        The files once each, in order.
    """
    out: dict[str, None] = {}
    for group in groups:
        out.update(dict.fromkeys(group))
    return list(out)


def require_keys(rows: Sequence[Mapping], keys: Sequence[str], what: str) -> None:
    """Checks that every row has the keys.

    Args:
        rows: Dictionaries to check.
        keys: Keys each must hold.
        what: Name used in the error.

    Raises:
        ValueError: A key is missing.
    """
    for i, row in enumerate(rows):
        missing = [k for k in keys if k not in row]
        if missing:
            raise ValueError(f"{what} {i} lacks {missing}")


class Panel(ABC):
    """A panel of the map page.

    Subclasses set ``name`` (also the key of the browser class registered under ``FancyMaps.panels``) and ``files``.
    """

    name: str = ""
    title: str = ""
    files: Sequence[str] = ()

    @abstractmethod
    def options(self) -> dict:
        """The data and options of this panel, JSON-serialisable."""

    def payload(self) -> dict:
        """What the browser gets.

        Returns:
            ``{"name", "title", ...options}``.
        """
        return {"name": self.name, "title": self.title, **self.options()}

    def scripts(self) -> List[str]:
        """File names in ``fancymaps/frontend`` to load, in order.

        Returns:
            The file names.
        """
        return merge_scripts(CORE_SCRIPTS, self.files)
