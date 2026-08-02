from __future__ import annotations

import math
import os
import stat
import time
from dataclasses import dataclass
from typing import Iterator, Mapping

import pytest
from lerobot.robots.config import RobotConfig
from lerobot.robots.utils import make_robot_from_config

from lerobot_robot_galaxea_a1.runtime.client import A1RuntimeClient
from lerobot_robot_galaxea_a1.runtime.contracts import (
    A1_CONTROL_FEATURE_NAMES,
    FeatureSpec,
    HealthReport,
    HealthStatus,
    RuntimeContractError,
    RuntimeLifecycleError,
    RuntimeManifest,
    RuntimeRpcError,
)
from lerobot_robot_galaxea_a1.runtime.server import A1RuntimeServer
from lerobot_robot_galaxea_a1.runtime.types import SessionMode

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
    command_release_count: int = 0
    command_lease_active: bool = False
    fail_command: bool = False
    fail_command_release: bool = False
    command_delay_s: float = 0.0
    manifest_override: RuntimeManifest | None = None

    @property
    def manifest(self) -> RuntimeManifest:
        if self.manifest_override is not None:
            return self.manifest_override
        return RuntimeManifest(
            identifier="galaxea-a1",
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

    def acquire_command_lease(self) -> None:
        if self.command_lease_active:
            raise RuntimeError("command lease is already active")
        self.command_lease_active = True

    def release_command_lease(self) -> None:
        if self.fail_command_release:
            raise RuntimeError("injected command release failure")
        self.command_lease_active = False
        self.command_release_count += 1

    def command(self, action: Mapping[str, object]) -> Mapping[str, object]:
        self.command_count += 1
        if self.command_delay_s:
            time.sleep(self.command_delay_s)
        if self.fail_command:
            raise RuntimeError("injected command failure")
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
    server = A1RuntimeServer(device, endpoint=endpoint, lease_timeout_s=1.0)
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


def test_feature_contract_is_available_without_a_runtime(tmp_path) -> None:
    robot = GalaxeaA1(
        GalaxeaA1Config(
            id="offline",
            calibration_dir=tmp_path,
            endpoint=f"unix://{tmp_path / 'missing.sock'}",
        )
    )

    expected = {name: float for name in A1_CONTROL_FEATURE_NAMES}
    assert robot.observation_features == expected
    assert robot.action_features == expected
    assert robot.is_connected is False


def test_connect_rejects_a_runtime_with_different_features(tmp_path) -> None:
    endpoint = f"unix://{tmp_path / 'mismatch.sock'}"
    device = FakeA1RuntimeDevice(
        manifest_override=RuntimeManifest(
            identifier="galaxea-a1",
            observation_features=ACTION_FEATURES[:-1],
            action_features=ACTION_FEATURES,
        )
    )
    server = A1RuntimeServer(device, endpoint=endpoint, lease_timeout_s=1.0)
    server.start()
    robot = GalaxeaA1(GalaxeaA1Config(id="mismatch", endpoint=endpoint))
    try:
        with pytest.raises(RuntimeContractError, match="do not match"):
            robot.connect()
        assert robot.is_connected is False
        assert device.command_lease_active is False
    finally:
        server.stop()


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


def test_first_command_uses_startup_timeout_then_restores_strict_rpc_timeout(
    tmp_path,
) -> None:
    endpoint = f"unix://{tmp_path / 'slow-first-command.sock'}"
    device = FakeA1RuntimeDevice(command_delay_s=0.06)
    server = A1RuntimeServer(
        device,
        endpoint=endpoint,
        lease_timeout_s=0.05,
        command_timeout_s=0.05,
    )
    server.start()
    client = A1RuntimeClient(
        endpoint=endpoint,
        connect_timeout_s=0.2,
        rpc_timeout_s=0.02,
    )
    try:
        client.connect()
        action = device.observe()
        assert client.command(action) == action
        assert client.health().status is HealthStatus.HEALTHY

        with pytest.raises(RuntimeRpcError, match="DEADLINE_EXCEEDED"):
            client.command(action)

        time.sleep(0.1)
    finally:
        client.disconnect()
        server.stop()


def test_runtime_command_lease_is_exclusive_and_idle_owner_expires(tmp_path) -> None:
    endpoint = f"unix://{tmp_path / 'leased.sock'}"
    device = FakeA1RuntimeDevice()
    server = A1RuntimeServer(
        device,
        endpoint=endpoint,
        lease_timeout_s=1.0,
        command_timeout_s=0.15,
    )
    server.start()
    owner = A1RuntimeClient(endpoint=endpoint, client_name="owner")
    contender = A1RuntimeClient(endpoint=endpoint, client_name="contender")
    observer = A1RuntimeClient(
        endpoint=endpoint,
        mode=SessionMode.OBSERVE,
        client_name="observer",
    )
    try:
        owner.connect()
        observer.connect()
        with pytest.raises(RuntimeRpcError, match="RESOURCE_EXHAUSTED"):
            contender.connect()

        deadline = time.monotonic() + 1.0
        while device.command_lease_active and time.monotonic() < deadline:
            time.sleep(0.01)

        assert device.command_lease_active is False
        assert device.is_connected is True
        assert observer.observe()["joint_1_rad"] == 0.0
        with pytest.raises(RuntimeRpcError, match="missing or expired"):
            owner.command(device.observe())
    finally:
        contender.disconnect()
        owner.disconnect()
        observer.disconnect()
        server.stop()


def test_runtime_command_failure_releases_motion_owner(tmp_path) -> None:
    endpoint = f"unix://{tmp_path / 'failure.sock'}"
    device = FakeA1RuntimeDevice(fail_command=True)
    server = A1RuntimeServer(device, endpoint=endpoint, lease_timeout_s=1.0)
    server.start()
    robot = GalaxeaA1(GalaxeaA1Config(id="failing-robot", endpoint=endpoint))
    try:
        robot.connect()
        with pytest.raises(RuntimeRpcError, match="session was closed"):
            robot.send_action(device.observe())

        assert device.command_lease_active is False
        assert device.is_connected is False
        assert device.command_release_count == 1
        assert robot.is_connected is True
        robot.disconnect()
        assert robot.is_connected is False
    finally:
        if robot.is_connected:
            robot.disconnect()
        server.stop()


def test_failed_command_release_stops_server_without_accepting_a_new_owner(
    tmp_path,
) -> None:
    endpoint = f"unix://{tmp_path / 'fatal-release' / 'a1.sock'}"
    device = FakeA1RuntimeDevice(fail_command_release=True)
    server = A1RuntimeServer(
        device,
        endpoint=endpoint,
        lease_timeout_s=1.0,
        command_timeout_s=0.05,
    )
    server.start()
    owner = A1RuntimeClient(endpoint=endpoint, client_name="owner")
    contender = A1RuntimeClient(endpoint=endpoint, client_name="contender")
    owner.connect()
    try:
        with pytest.raises(RuntimeLifecycleError, match="watchdog failed"):
            server.wait_for_termination(timeout=1.0)
        with pytest.raises(RuntimeRpcError):
            contender.connect()
        assert device.command_lease_active is True
        assert device.command_release_count == 0
    finally:
        try:
            owner.disconnect()
        except RuntimeRpcError:
            pass
        contender.disconnect()
        with pytest.raises(RuntimeLifecycleError, match="watchdog failed"):
            server.stop()


def test_runtime_socket_is_private_even_with_a_permissive_umask(tmp_path) -> None:
    socket_path = tmp_path / "private-runtime" / "a1.sock"
    endpoint = f"unix://{socket_path}"
    server = A1RuntimeServer(FakeA1RuntimeDevice(), endpoint=endpoint, lease_timeout_s=1.0)
    previous_umask = os.umask(0o022)
    try:
        server.start()
    finally:
        os.umask(previous_umask)
    try:
        assert stat.S_IMODE(socket_path.parent.stat().st_mode) == 0o700
        assert stat.S_IMODE(socket_path.stat().st_mode) == 0o600
    finally:
        server.stop()


def test_runtime_refuses_a_symlink_socket_directory(tmp_path) -> None:
    real_parent = tmp_path / "real"
    real_parent.mkdir()
    linked_parent = tmp_path / "linked"
    linked_parent.symlink_to(real_parent, target_is_directory=True)
    server = A1RuntimeServer(
        FakeA1RuntimeDevice(),
        endpoint=f"unix://{linked_parent / 'a1.sock'}",
        lease_timeout_s=1.0,
    )

    with pytest.raises(RuntimeLifecycleError, match="real directory"):
        server.start()


def test_relative_anchor_processor_preserves_verified_a1_mapping() -> None:
    assert DEFAULT_LEADER_JOINT_KEYS == tuple(f"joint{i}.pos" for i in range(6))
    assert DEFAULT_GRIPPER_INPUT_KEY == "gripper.pos"
    mapping = GalaxeaA1TeleopMapping(
        sign=(-1.0, 1.0, 1.0, -1.0, 1.0, -1.0),
        scale=(1.0,) * 6,
        bias_rad=(0.0,) * 6,
        lower_limits_rad=(-3.0,) * 6,
        upper_limits_rad=(3.0,) * 6,
        max_joint_action_step_rad=0.35,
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


def test_relative_anchor_processor_unwraps_leader_degree_boundary() -> None:
    mapping = GalaxeaA1TeleopMapping(
        sign=(1.0,) * 6,
        scale=(1.0,) * 6,
        bias_rad=(0.0,) * 6,
        lower_limits_rad=(-10.0,) * 6,
        upper_limits_rad=(10.0,) * 6,
        max_joint_action_step_rad=0.35,
    )
    teleop_processor, _, _ = make_galaxea_a1_processors(mapping)
    observation = {
        **{name: 0.0 for name in JOINT_KEYS},
        "gripper_normalized": 0.0,
    }

    start = {**{f"joint{i}.pos": 179.0 for i in range(6)}, "gripper.pos": 0.0}
    crossed = {**{f"joint{i}.pos": -179.0 for i in range(6)}, "gripper.pos": 0.0}
    returned = {**{f"joint{i}.pos": 179.0 for i in range(6)}, "gripper.pos": 0.0}

    assert teleop_processor((start, observation)) == observation
    assert tuple(
        teleop_processor((crossed, observation))[name] for name in JOINT_KEYS
    ) == pytest.approx((math.radians(2.0),) * 6)
    assert tuple(
        teleop_processor((returned, observation))[name] for name in JOINT_KEYS
    ) == pytest.approx((0.0,) * 6)


def test_relative_anchor_processor_rejects_a_live_joint_action_jump() -> None:
    mapping = GalaxeaA1TeleopMapping(
        sign=(1.0,) * 6,
        scale=(1.0,) * 6,
        bias_rad=(0.0,) * 6,
        lower_limits_rad=(-10.0,) * 6,
        upper_limits_rad=(10.0,) * 6,
        max_joint_action_step_rad=0.35,
    )
    teleop_processor, _, _ = make_galaxea_a1_processors(mapping)
    observation = {
        **{name: 0.0 for name in JOINT_KEYS},
        "gripper_normalized": 0.0,
    }
    start = {**{f"joint{i}.pos": 0.0 for i in range(6)}, "gripper.pos": 0.0}
    jumped = {**{f"joint{i}.pos": 30.0 for i in range(6)}, "gripper.pos": 0.0}

    teleop_processor((start, observation))
    with pytest.raises(ValueError, match="live joint action discontinuity for joint_1_rad"):
        teleop_processor((jumped, observation))
