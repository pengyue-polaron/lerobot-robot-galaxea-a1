"""LeRobot configuration for the Galaxea A1 runtime adapter."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from lerobot.robots.config import RobotConfig


@RobotConfig.register_subclass("galaxea_a1")
@dataclass
class GalaxeaA1Config(RobotConfig):
    """Select an installed embodied-ops backend and its tracked System config."""

    backend: str = "galaxea_a1_runtime"
    system_config: Path = Path("configs/system/a1.toml")
    connect_timeout_s: float = 30.0

    def __post_init__(self) -> None:
        super().__post_init__()
        if not self.backend or self.backend.strip() != self.backend or any(
            character.isspace() for character in self.backend
        ):
            raise ValueError(f"invalid embodied-ops backend name: {self.backend!r}")
        if self.connect_timeout_s <= 0:
            raise ValueError("connect_timeout_s must be positive")
