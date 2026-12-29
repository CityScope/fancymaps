"""Map texts: one ``i18n/texts.csv`` per package (``key,en,es,...``), merged here."""
from .table import LANGUAGES, NAMES, load, payload, script, t, tables, write

__all__ = ["LANGUAGES", "NAMES", "load", "payload", "script", "t", "tables", "write"]
