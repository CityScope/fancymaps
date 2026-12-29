"""Panels of a map: options and payloads in Python, drawing in the browser."""
from .base import CORE_SCRIPTS, Panel, merge_scripts
from .controls import Controls, Legend
from .correlation import Correlation
from .distribution import Distribution
from .ranking import Ranking
from .stats import StatsPanel

__all__ = ["CORE_SCRIPTS", "Panel", "merge_scripts", "Controls", "Legend", "Correlation", "Distribution", "Ranking", "StatsPanel"]
