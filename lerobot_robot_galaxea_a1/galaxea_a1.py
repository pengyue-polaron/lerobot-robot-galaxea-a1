"""LeRobot Robot adapter backed by an embodied-ops runtime."""

from __future__ import annotations

from typing import Any

from embodied_ops import (
    Capability,
    FeatureKind,
)
from embodied_ops.rpc import RemoteDevice, SessionMode
from lerobot.robots.robot import Robot
from lerobot.types import RobotAction, RobotObservation
from lerobot.utils.decorators import check_if_already_connected, check_if_not_connected

from .config_galaxea_a1 import GalaxeaA1Config


class GalaxeaA1(Robot):
    """A framework adapter; all hardware ownership remains in the runtime service."""

    config_class = GalaxeaA1Config
    name = "galaxea_a1"

    def __init__(self, config: GalaxeaA1Config):
        super().__init__(config)
        self.config = config
        self._device = RemoteDevice(
            endpoint=config.endpoint,
            mode=SessionMode.COMMAND,
            client_name="lerobot-galaxea-a1",
            connect_timeout_s=config.connect_timeout_s,
            rpc_timeout_s=config.rpc_timeout_s,
        )
        # LeRobot's recorder checks this attribute to size camera writers. A1 camera
        # ownership remains with the runtime and is intentionally not duplicated here.
        self.cameras: dict[str, object] = {}

    @property
    def observation_features(self) -> dict[str, type | tuple[int, ...]]:
        return _lerobot_features(self._device.manifest.observation_features)

    @property
    def action_features(self) -> dict[str, type | tuple[int, ...]]:
        return _lerobot_features(self._device.manifest.action_features)

    @property
    def is_connected(self) -> bool:
        return self._device.is_connected

    @check_if_already_connected
    def connect(self, calibrate: bool = True) -> None:
        self._device.connect()
        if calibrate and not self.is_calibrated:
            self.calibrate()

    @property
    def is_calibrated(self) -> bool:
        return self._device.is_calibrated

    def calibrate(self) -> None:
        if Capability.CALIBRATE in self._device.manifest.capabilities:
            self._device.calibrate()

    def configure(self) -> None:
        """The runtime backend owns configuration and validates it before connect."""

    @check_if_not_connected
    def get_observation(self) -> RobotObservation:
        return dict(self._device.observe())

    @check_if_not_connected
    def send_action(self, action: RobotAction) -> RobotAction:
        return dict(self._device.command(action))

    @check_if_not_connected
    def disconnect(self) -> None:
        self._device.disconnect()


def _lerobot_features(features: tuple[Any, ...]) -> dict[str, type | tuple[int, ...]]:
    translated: dict[str, type | tuple[int, ...]] = {}
    for feature in features:
        translated[feature.name] = float if feature.kind is FeatureKind.SCALAR else feature.shape
    return translated
