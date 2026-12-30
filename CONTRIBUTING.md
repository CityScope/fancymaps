# Contributing to fancymaps

## 1. What goes here

| In | Out |
|---|---|
| layers, colour by, legend, panels, popups, basemaps, tiles, sampling, area picker, translations machinery | anything about transit, census or a country; computing statistics (pass results in) |

* An independent package on top of `geohierarchy`; its code and docs name no other package of ours.
* Search the dependencies before writing a function: shared code goes in the lowest package that needs it.
* Check `pyproject.toml` before adding a dependency.

## 2. Structure

Design: [docs/DESIGN.md](docs/DESIGN.md).

| Folder or file | What |
|---|---|
| `src/fancymaps/map/` | `Map` (`simple.py`, `controls_build.py`, `encode.py`), `Popup`, hierarchy and MapLibre pages |
| `views.py`, `widgets.py` | `View`; notebook widgets |
| `layers/` | `Polygons`, `Hexagons`, `Circles`, `Points`, `Lines`, `Buildings`, `Surface3D`, `Raster`, `Arrows` |
| `panels/` | panel options and payloads |
| `frontend/`, `frontend/shared/` | browser code; `shared/` is also used by other packages' pages |
| `templates/` | page templates and their JavaScript |
| `style/`, `basemap/`, `tiles/`, `sampling/` | colour, OpenFreeMap, PMTiles, samples |
| `i18n/` | `texts.csv` and its checks |
| `aoi.py`, `export.py` | area picker, download |
| `tests/` | pytest |
| `examples/` | one folder per example, with its notebook, script and `data/`. Downloads and results go to `data/`, which git ignores. A private example has its own `.gitignore` with `*` |
| `docs/` | guides, theory, `gen_api.py` (API pages) |
| `tools/check_large_files.py` | large-file check |
| `tools/docs_outputs.py` | outputs of the notebooks and result pages, kept in the release `docs-outputs` |
| `.github/workflows/` | `docs.yml` (Pages from `main`), `large_files.yml` |

## 3. Set up and test

```bash
uv sync --extra test --extra notebook
uv run playwright install chromium    # else browser tests are skipped
uv run pytest
uv run python -m fancymaps.i18n check fancymaps
uv run --no-project --with-requirements docs/requirements.txt mkdocs build --strict
python3 tools/check_large_files.py --untracked   # over 10 MB refused once, over 49 MB always
python3 tools/check_large_files.py --install     # as git pre-commit hook
```

## 4. Standards

### Only in this package

- Python prepares data and options; `frontend/` draws. A script in `frontend/shared/` has no texts and knows nothing of the page around it.
- No explanatory sentences on maps; every graph has values or ticks; every colour has a legend.
- OpenFreeMap basemaps by default. `fancymaps.Map` shows other backgrounds only when the caller asks for them.

<!-- shared standards: the same text in every repository -->

### Organising modules

- One folder per topic, one purpose per file. A name says what is inside: `h3_convolution.py`, not `helpers2.py`.
- Folders inside a package are layers too: general modules never import the specific ones, and no two modules import each other.
- `__init__.py` is the facade: a docstring that lists the modules, the public imports and `__all__`. No logic.
- Public functions first in the file, private helpers (`_name`) next to the function that uses them. Another module never imports a `_name`: make it public or move it.
- Keep apart: reading and downloading, computing, drawing, writing. Computing functions take tables and return tables.
- Country, city or source differences are data (a schema, a table, a settings object), not `if country == ...` in general code.
- A file near 1,000 lines becomes a folder with one file per topic and the same public names.
- New module: code file, its line in the facade, its test file, its docs. Then its row in *Structure* above.

### Code

| Topic | Practice |
|---|---|
| Size | files under about 1,000 lines, functions under about 100; a function does one thing |
| Names | full words in `snake_case`, classes in `CamelCase`, constants in `UPPER_CASE`; the unit at the end: `radius_m`, `headway_min`, `area_km2` |
| Types | on every argument and return value |
| Arguments | explicit, with safe defaults; more than about 6: a dataclass; never a mutable default |
| State | no global that changes; no environment variable, file or network read at import |
| Errors | fail early with a message that names the value and what was expected; never `except: pass`; catch only the error you expect |
| Missing data | absent or null, never 0 and never invented |
| Tables | Polars first, lazy or by columns; pandas only where a library needs it (GeoDataFrames); no Python loop over rows |
| Geometry | the coordinate system is explicit; distances and areas in a metric one, never in degrees |
| Buffers on cells | convolution on H3 (`geohierarchy.h3_convolution`), not geometric buffers |
| Speed | measure before optimising; GPU and compiled code optional, with a CPU path that gives the same numbers |
| Memory | process by chunks; write a table to a temporary name and rename it, so an interrupted run leaves no broken file |
| Randomness | a fixed seed as an argument |
| Messages | `logging` or `warnings` in library code; `print` only in scripts |
| Reuse | search this package and the ones below first; one implementation of each thing |
| Refactors | same results before and after; change every caller, leave no alias, wrapper or commented-out code |
| Paths and cache | `pathlib`; cache folder from an argument, an environment variable or a temporary folder; nothing hard-coded |
| Web | at least 0.5 s between calls, cached, with retries; stop when a site refuses |
| Dependencies | in `pyproject.toml`, heavy or rare ones as an extra imported inside the function; `uv.lock` updated |

Check: `uvx ruff check --select E9,F <changed files>` gives no new error.

### Docstrings and comments

Every module, class and public function has a Google docstring; private ones, one line.

```python
def walk_time(distance_m: float, speed_kmh: float = 5.0) -> float:
    """Minutes to walk a distance.

    Args:
        distance_m: Distance along the street, in metres.
        speed_kmh: Walking speed, in km/h.

    Returns:
        Time in minutes.

    Raises:
        ValueError: ``speed_kmh`` is not positive.
    """
    if speed_kmh <= 0:
        raise ValueError(f"speed_kmh must be positive, got {speed_kmh}")
    return 60 * distance_m / (1000 * speed_kmh)
```

- First line: what it does, in one sentence. Then only what the name and the types do not say: units, columns of a table, files written, a method's reference.
- For tables: the required columns and the ones returned.
- Comments give the reason for something unexpected. No dates, authors, history, or repetition of the code.

### Files

| Kind | Where |
|---|---|
| code, docs, small settings, small test data | tracked |
| downloads | the cache, never the repository |
| results, maps, figures, logs | untracked output folders |
| keys, passwords, server names, local paths | never, not even in a notebook output |
| private notes | `*.local.md`, ignored by git |

UTF-8, LF line ends, lower-case names without spaces. Over 10 MB a commit is refused once, over 49 MB always.

### Documentation

Markdown in `docs/`, built with Material for MkDocs.

| Page | Content |
|---|---|
| `README.md` | one line of purpose, install, table of Colab examples, link to the docs |
| `docs/index.md` | what the package is for, where to start |
| `docs/getting-started/` | installation, first result in a few lines |
| `docs/guide/` | how to do one thing per page, with code that runs |
| `docs/theory/` | formulas, meaning of each symbol, assumptions, defaults, references (`references.md`) |
| API reference | written by `docs/gen_api.py` from the docstrings; never by hand |
| `examples/<name>/<name>.ipynb` | Colab badge, install cell, **Area**, **Parameters**, one short text per step with its table or plot, map, download; runs by default in Cambridge, Massachusetts; run it before the upload of its outputs |

Git keeps the notebooks without outputs; the outputs and result pages are in the release `docs-outputs`, which the docs are built from.

```bash
uv tool install nbstripout && nbstripout --install   # once per clone: outputs stay on your disk, not in git
python3 tools/docs_outputs.py fetch                  # outputs of the release, to build the docs
python3 tools/docs_outputs.py upload                 # after running a notebook (needs `gh auth login`), before the push
```

A new page goes in `nav` of `mkdocs.yml`.

- Plain words, short sentences, tables, one idea per line. What it does now, not how it came to be. No praise, no repetition.
- A change of behaviour, argument or column changes its docs in the same pull request.
- Every link, path and command in the docs has been tried. `mkdocs build --strict` passes without warnings.

### Tests

- One `tests/test_<module>.py` per module, on small synthetic data whose right answer you can work out by hand.
- No network and no untracked file. A test that needs the network is marked and skipped by default.
- A bug fix comes with the test that failed before it. Test the edges: empty table, one row, nulls, border of the area.
- Slow tests are split so that they can run in parallel. A skipped test says why.

### Git

- Branch from `main`, one subject per pull request, a title that says what changes for the user.
- Do not mix a refactor with a change of results.

<!-- end of the shared standards -->

## 5. How to add things

### A layer

Subclass `Layer` in `layers/vector.py`; add the name to `_LAZY` in `__init__.py`.

```python
class Paths(Layer):
    kind = "line"                       # MapLibre type
    def paint(self):                    # MapLibre paint properties
        return {...}
    def extra(self):                    # more fields for the page
        return {...}
```

* Page drawing: `templates/simple_map.js`. A style type for hierarchy maps: `register_layer_type(LayerTypeSpec(...))` in `layers/registry.py`.

### A panel

1. `panels/<name>.py`: subclass `Panel` (`name`, `title` = text key, `files`, `options()`).
2. `frontend/<name>.js`: register the class as `F.panels.<name>`, as in `frontend/distribution.js`; overridable parts, no copies.
3. Export in `panels/__init__.py`; test the payload in `tests/test_panel_payloads.py`.

### A popup section

* One map: `popup.section("note", "function(ctx, kit){ ... }")` ([docs/popups.md](docs/popups.md)). Test in `tests/test_popup.py`.
* A built-in part: `frontend/shared/popup.js` (`FancyMaps.popup.kit`, no texts of its own); options in `map/popup.py`.

### A script in the page

* One file per topic in `frontend/`, adding one name to `window.FancyMaps`; safe to load twice; header comment says what it is.

```js
(function (root) {
  'use strict';
  const F = root.FancyMaps = root.FancyMaps || {};
  F.thing = F.thing || {};
})(window);
```

* Load it through a panel's `files` (order matters; shared ones in `CORE_SCRIPTS`, `panels/base.py`). Computed columns: `FancyMaps.sample.register(...)`; events: `FancyMaps.on(...)`.

### A text

* Add one row to `i18n/texts.csv`: `key,en,es,ca,eu,de,fr,pt,tr,ru,vi,zh,ja,ar,he`, all filled (save as UTF-8).
* Python: `t("key")`; templates: `__T("key")` in JavaScript, `__T:key__` in HTML.
* A new language: a column plus `LANGUAGES` and `NAMES` in `i18n/table.py`.
* Run `python -m fancymaps.i18n check fancymaps [--page map.html]`.

A new module gets an API page by itself; list it under a topic in `mkdocs.yml` (`extra.api`).

## 6. Checklist before a pull request

- [ ] Code is in the lowest layer that needs it; no duplicate.
- [ ] `uv run pytest` passes and a test covers the change.
- [ ] Docstrings and docs updated; strict docs build passes.
- [ ] No missing or literal texts (`fancymaps.i18n check`).
- [ ] Pages opened in a browser, desktop and phone.
- [ ] A refactor gives the same results before and after.
- [ ] Large-file check passes; nothing private in `git status`.
