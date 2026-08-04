"""LeRobot Robot adapter backed by the Galaxea A1 Runtime."""

from __future__ import annotations

from galaxea_a1_protocol.client import A1RuntimeClient
from galaxea_a1_protocol.contracts import (
    A1_CONTROL_FEATURE_NAMES,
    RuntimeContractError,
    RuntimeManifest,
)
from galaxea_a1_protocol.types import SessionMode
from lerobot.robots.robot import Robot
from lerobot.utils.decorators import check_if_already_connected, check_if_not_connected

try:  # LeRobot 0.6.0 source layout
    from lerobot.types import RobotAction, RobotObservation
except ModuleNotFoundError:  # LeRobot 0.6.1 wheel layout
    from lerobot.lerobot_types import RobotAction, RobotObservation

from .config_galaxea_a1 import GalaxeaA1Config


class GalaxeaA1(Robot):
    """A framework adapter; all hardware ownership remains in the runtime service."""

    config_class = GalaxeaA1Config
    name = "galaxea_a1"

    def __init__(self, config: GalaxeaA1Config):
        super().__init__(config)
        self.config = config
        self._device = A1RuntimeClient(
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
        return _lerobot_features()

    @property
    def action_features(self) -> dict[str, type | tuple[int, ...]]:
        return _lerobot_features()

    @property
    def is_connected(self) -> bool:
        return self._device.is_connected

    @check_if_already_connected
    def connect(self, calibrate: bool = True) -> None:
        self._device.connect()
        try:
            _validate_manifest_contract(self._device.manifest)
            if calibrate and not self.is_calibrated:
                self.calibrate()
        except BaseException as connect_error:
            try:
                self._device.disconnect()
            except BaseException as cleanup_error:  # noqa: BLE001
                raise BaseExceptionGroup(
                    "A1 Runtime connection validation and cleanup both failed",
                    [connect_error, cleanup_error],
                ) from None
            raise

    @property
    def is_calibrated(self) -> bool:
        return True

    def calibrate(self) -> None:
        """A1 calibration is owned by the separately supervised Runtime."""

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


def _lerobot_features() -> dict[str, type]:
    return {name: float for name in A1_CONTROL_FEATURE_NAMES}


def _validate_manifest_contract(manifest: RuntimeManifest) -> None:
    expected = A1_CONTROL_FEATURE_NAMES
    observations = tuple(feature.name for feature in manifest.observation_features)
    actions = tuple(feature.name for feature in manifest.action_features)
    if observations != expected or actions != expected:
        raise RuntimeContractError(
            "A1 Runtime feature names do not match the installed Robot plugin: "
            f"expected={expected}, observations={observations}, actions={actions}"
        )
