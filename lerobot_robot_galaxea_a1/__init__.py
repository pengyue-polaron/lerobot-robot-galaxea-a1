"""Auto-discovered LeRobot Robot plugin for Galaxea A1."""

from ._version import __version__
from .config_galaxea_a1 import GalaxeaA1Config
from .galaxea_a1 import GalaxeaA1

__all__ = [
    "GalaxeaA1",
    "GalaxeaA1Config",
    "__version__",
]
