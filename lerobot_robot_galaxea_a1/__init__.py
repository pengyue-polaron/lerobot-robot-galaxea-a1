"""Auto-discovered LeRobot Robot plugin for Galaxea A1."""

from ._version import __version__
from .config_galaxea_a1 import GalaxeaA1Config
from .galaxea_a1 import GalaxeaA1
from .processor import (
    DEFAULT_GRIPPER_INPUT_KEY,
    DEFAULT_LEADER_JOINT_KEYS,
    GalaxeaA1RelativeAnchorProcessorStep,
    GalaxeaA1TeleopMapping,
    make_galaxea_a1_processors,
)

__all__ = [
    "DEFAULT_GRIPPER_INPUT_KEY",
    "DEFAULT_LEADER_JOINT_KEYS",
    "GalaxeaA1",
    "GalaxeaA1Config",
    "GalaxeaA1RelativeAnchorProcessorStep",
    "GalaxeaA1TeleopMapping",
    "make_galaxea_a1_processors",
    "__version__",
]
