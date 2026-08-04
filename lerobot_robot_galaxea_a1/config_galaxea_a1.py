"""LeRobot configuration for the Galaxea A1 runtime adapter."""

from __future__ import annotations

import math
from dataclasses import dataclass

from galaxea_a1_protocol.endpoint import unix_socket_path
from lerobot.robots.config import RobotConfig


@RobotConfig.register_subclass("galaxea_a1")
@dataclass
class GalaxeaA1Config(RobotConfig):
    """Connect LeRobot to a separately supervised A1 runtime service."""

    endpoint: str = ""
    connect_timeout_s: float = 5.0
    rpc_timeout_s: float = 1.0

    def __post_init__(self) -> None:
        super().__post_init__()
        unix_socket_path(self.endpoint)
        if not math.isfinite(self.connect_timeout_s) or self.connect_timeout_s <= 0:
            raise ValueError("connect_timeout_s must be finite and positive")
        if not math.isfinite(self.rpc_timeout_s) or self.rpc_timeout_s <= 0:
            raise ValueError("rpc_timeout_s must be finite and positive")
