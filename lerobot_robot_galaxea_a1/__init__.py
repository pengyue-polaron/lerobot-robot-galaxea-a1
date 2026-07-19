"""Auto-discovered LeRobot Robot plugin for Galaxea A1."""

from .config_galaxea_a1 import GalaxeaA1Config
from .galaxea_a1 import GalaxeaA1
from .processor import (
    GalaxeaA1RelativeAnchorProcessorStep,
    GalaxeaA1TeleopMapping,
    make_galaxea_a1_processors,
)

__all__ = [
    "GalaxeaA1",
    "GalaxeaA1Config",
    "GalaxeaA1RelativeAnchorProcessorStep",
    "GalaxeaA1TeleopMapping",
    "make_galaxea_a1_processors",
]
