from __future__ import annotations

from dataclasses import dataclass
from typing import Iterator, Mapping

import pytest
from embodied_ops import (
    Capability,
    DeviceManifest,
    FeatureSpec,
    HealthReport,
    HealthStatus,
)
from embodied_ops.rpc import DeviceRpcServer
from lerobot.robots.config import RobotConfig
from lerobot.robots.utils import make_robot_from_config

from lerobot_robot_galaxea_a1 import (
    DEFAULT_GRIPPER_INPUT_KEY,
    DEFAULT_LEADER_JOINT_KEYS,
    GalaxeaA1,
    GalaxeaA1Config,
    GalaxeaA1TeleopMapping,
    make_galaxea_a1_processors,
)

JOINT_KEYS = tuple(f"joint_{index}_rad" for index in range(1, 7))
ACTION_FEATURES = tuple(
    FeatureSpec(name, unit="rad", minimum=-3.0, maximum=3.0) for name in JOINT_KEYS
) + (FeatureSpec("gripper_normalized", minimum=0.0, maximum=1.0),)


@dataclass
class FakeA1RuntimeDevice:
    connected: bool = False
    disconnect_count: int = 0
    command_count: int = 0

    @property
    def manifest(self) -> DeviceManifest:
        return DeviceManifest(
            identifier="fake-a1",
            capabilities=(Capability.OBSERVE, Capability.COMMAND, Capability.HEALTH),
            observation_features=ACTION_FEATURES,
            action_features=ACTION_FEATURES,
        )

    @property
    def is_connected(self) -> bool:
        return self.connected

    def connect(self) -> None:
        self.connected = True

    def health(self) -> HealthReport:
        return HealthReport(HealthStatus.HEALTHY, "ready")

    def observe(self) -> Mapping[str, object]:
        return {name: 0.0 for name in (*JOINT_KEYS, "gripper_normalized")}

    def command(self, action: Mapping[str, object]) -> Mapping[str, object]:
        self.command_count += 1
        return dict(action)

    def disconnect(self) -> None:
        self.connected = False
        self.disconnect_count += 1


@pytest.fixture
def fake_runtime(tmp_path) -> Iterator[tuple[str, list[FakeA1RuntimeDevice]]]:
    devices: list[FakeA1RuntimeDevice] = []
    endpoint = f"unix://{tmp_path / 'a1.sock'}"
    device = FakeA1RuntimeDevice()
    devices.append(device)
    server = DeviceRpcServer(device, endpoint=endpoint, lease_timeout_s=1.0)
    server.start()
    try:
        yield endpoint, devices
    finally:
        server.stop()


def test_plugin_is_registered_and_has_no_construction_motion(fake_runtime) -> None:
    endpoint, devices = fake_runtime
    assert "galaxea_a1" in RobotConfig.get_known_choices()
    robot = make_robot_from_config(GalaxeaA1Config(id="test", endpoint=endpoint))

    assert isinstance(robot, GalaxeaA1)
    assert robot.is_connected is False
    assert devices[0].command_count == 0
    assert devices[0].connected is False
    assert robot.action_features == {name: float for name in (*JOINT_KEYS, "gripper_normalized")}


def test_robot_validates_actions_and_disconnects_without_motion(fake_runtime) -> None:
    endpoint, devices = fake_runtime
    robot = GalaxeaA1(GalaxeaA1Config(id="test", endpoint=endpoint))
    robot.connect()
    robot.calibrate()

    observation = robot.get_observation()
    action = dict(observation)
    action["gripper_normalized"] = 0.5
    assert robot.send_action(action) == action
    with pytest.raises(ValueError, match="finite"):
        robot.send_action({**action, "joint_1_rad": float("nan")})

    robot.disconnect()
    assert devices[0].disconnect_count == 1
    assert devices[0].command_count == 1


def test_relative_anchor_processor_preserves_verified_a1_mapping() -> None:
    assert DEFAULT_LEADER_JOINT_KEYS == tuple(f"joint{i}.pos" for i in range(6))
    assert DEFAULT_GRIPPER_INPUT_KEY == "gripper.pos"
    mapping = GalaxeaA1TeleopMapping(
        sign=(-1.0, 1.0, 1.0, -1.0, 1.0, -1.0),
        scale=(1.0,) * 6,
        bias_rad=(0.0,) * 6,
        lower_limits_rad=(-3.0,) * 6,
        upper_limits_rad=(3.0,) * 6,
    )
    teleop_processor, _, _ = make_galaxea_a1_processors(mapping)
    observation = {
        **{name: float(index) / 10 for index, name in enumerate(JOINT_KEYS)},
        "gripper_normalized": 0.0,
    }
    leader_start = {**{f"joint{i}.pos": 0.0 for i in range(6)}, "gripper.pos": 0.0}
    assert teleop_processor((leader_start, observation)) == observation

    leader_now = {**{f"joint{i}.pos": 10.0 for i in range(6)}, "gripper.pos": 26.58}
    mapped = teleop_processor((leader_now, observation))

    assert mapped["joint_1_rad"] == pytest.approx(-0.1745329)
    assert mapped["joint_2_rad"] == pytest.approx(0.1 + 0.1745329)
    assert mapped["gripper_normalized"] == pytest.approx(0.5)
