"""Download of a process folder and its map as a zip."""
from __future__ import annotations

import html
import os
import zipfile
from pathlib import Path
from typing import Iterable, Union


def _link(target: Path) -> None:
    """Shows a download link in Jupyter."""
    try:
        from IPython import get_ipython
        from IPython.display import HTML, display
    except ImportError:
        return
    if get_ipython() is not None:
        href = html.escape(os.path.relpath(target))   # relative: saved outputs hold no local folders
        display(HTML(f'<a href="{href}" download="{html.escape(target.name)}">{html.escape(target.name)}</a>'))


def download(folder_or_files: Union[str, Path, Iterable[Union[str, Path]]], name: str) -> Path:
    """Zips files; starts the download in Colab, shows a link in Jupyter.

    Args:
        folder_or_files: A folder, a file or several of them.
        name: Zip name.

    Returns:
        The zip path.

    Raises:
        FileNotFoundError: A path does not exist.
    """
    if isinstance(folder_or_files, (str, Path)):
        folder_or_files = [folder_or_files]
    sources = [Path(p) for p in folder_or_files]
    missing = [str(p) for p in sources if not p.exists()]
    if missing:
        raise FileNotFoundError(f"not found: {missing}")
    target = Path(name if str(name).endswith(".zip") else f"{name}.zip").resolve()
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for source in sources:
            if source.is_dir():
                for path in sorted(source.rglob("*")):
                    if path.is_file() and path.resolve() != target:
                        archive.write(path, str(Path(source.name) / path.relative_to(source)))
            else:
                archive.write(source, source.name)
    try:
        from google.colab import files
    except ImportError:
        _link(target)
        return target
    files.download(str(target))
    return target
