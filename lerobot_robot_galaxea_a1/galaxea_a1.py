"""LeRobot Robot adapter backed by an embodied-ops runtime."""

from __future__ import annotations

from typing import Any

from embodied_ops import (
    CalibratableDevice,
    CommandDevice,
    FeatureKind,
    ObservableDevice,
    validate_feature_values,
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
        if calibrate and isinstance(self._device, CalibratableDevice) and not self.is_calibrated:
            self._device.calibrate()

    @property
    def is_calibrated(self) -> bool:
        if isinstance(self._device, CalibratableDevice):
            return self._device.is_calibrated
        return True

    def calibrate(self) -> None:
        if isinstance(self._device, CalibratableDevice):
            self._device.calibrate()

    def configure(self) -> None:
        """The runtime backend owns configuration and validates it before connect."""

    @check_if_not_connected
    def get_observation(self) -> RobotObservation:
        if not isinstance(self._device, ObservableDevice):
            raise TypeError(f"runtime at {self.config.endpoint!r} is not observable")
        observation = self._device.observe()
        return dict(
            validate_feature_values(
                observation,
                self._device.manifest.observation_features,
            )
        )

    @check_if_not_connected
    def send_action(self, action: RobotAction) -> RobotAction:
        if not isinstance(self._device, CommandDevice):
            raise TypeError(f"runtime at {self.config.endpoint!r} does not accept commands")
        requested = validate_feature_values(
            action,
            self._device.manifest.action_features,
        )
        sent = self._device.command(requested)
        return dict(
            validate_feature_values(
                sent,
                self._device.manifest.action_features,
            )
        )

    @check_if_not_connected
    def disconnect(self) -> None:
        self._device.disconnect()


def _lerobot_features(features: tuple[Any, ...]) -> dict[str, type | tuple[int, ...]]:
    translated: dict[str, type | tuple[int, ...]] = {}
    for feature in features:
        translated[feature.name] = float if feature.kind is FeatureKind.SCALAR else feature.shape
    return translated
