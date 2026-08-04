from __future__ import annotations

from collections.abc import Mapping

import pytest
from galaxea_a1_protocol.contracts import (
    A1_CONTROL_FEATURE_NAMES,
    FeatureSpec,
    RuntimeContractError,
    RuntimeManifest,
)
from lerobot.robots.config import RobotConfig
from lerobot.robots.utils import make_robot_from_config

import lerobot_robot_galaxea_a1 as package
import lerobot_robot_galaxea_a1.galaxea_a1 as robot_module
from lerobot_robot_galaxea_a1 import GalaxeaA1, GalaxeaA1Config


def _manifest(*, missing_gripper: bool = False) -> RuntimeManifest:
    names = A1_CONTROL_FEATURE_NAMES[:-1] if missing_gripper else A1_CONTROL_FEATURE_NAMES
    features = tuple(FeatureSpec(name) for name in names)
    return RuntimeManifest(
        identifier="galaxea-a1",
        observation_features=features,
        action_features=features,
    )


class FakeClient:
    def __init__(self, *, manifest: RuntimeManifest | None = None, **kwargs) -> None:
        self.kwargs = kwargs
        self._manifest = manifest or _manifest()
        self.is_connected = False
        self.connect_count = 0
        self.disconnect_count = 0
        self.commands: list[dict[str, object]] = []

    @property
    def manifest(self) -> RuntimeManifest:
        return self._manifest

    def connect(self) -> None:
        self.is_connected = True
        self.connect_count += 1

    def observe(self) -> Mapping[str, object]:
        return {name: 0.25 for name in A1_CONTROL_FEATURE_NAMES}

    def command(self, action: Mapping[str, object]) -> Mapping[str, object]:
        self.commands.append(dict(action))
        return action

    def disconnect(self) -> None:
        self.is_connected = False
        self.disconnect_count += 1


@pytest.fixture
def fake_clients(monkeypatch: pytest.MonkeyPatch) -> list[FakeClient]:
    clients: list[FakeClient] = []

    def factory(**kwargs) -> FakeClient:
        client = FakeClient(**kwargs)
        clients.append(client)
        return client

    monkeypatch.setattr(robot_module, "A1RuntimeClient", factory)
    return clients


def test_plugin_is_registered_and_construction_has_no_connection(fake_clients) -> None:
    assert "galaxea_a1" in RobotConfig.get_known_choices()
    config = GalaxeaA1Config(id="test", endpoint="unix:///tmp/a1-test.sock")

    robot = make_robot_from_config(config)

    assert isinstance(robot, GalaxeaA1)
    assert robot.is_connected is False
    assert fake_clients[0].connect_count == 0
    assert robot.action_features == {name: float for name in A1_CONTROL_FEATURE_NAMES}


def test_connect_send_and_disconnect_are_thin_client_calls(fake_clients) -> None:
    robot = GalaxeaA1(
        GalaxeaA1Config(
            id="test",
            endpoint="unix:///tmp/a1-test.sock",
            connect_timeout_s=7.0,
            rpc_timeout_s=0.5,
        )
    )

    robot.connect()
    observation = robot.get_observation()
    action = {**observation, "gripper_normalized": 0.8}

    assert robot.send_action(action) == action
    robot.disconnect()
    assert fake_clients[0].kwargs["connect_timeout_s"] == 7.0
    assert fake_clients[0].commands == [action]
    assert fake_clients[0].disconnect_count == 1


def test_connect_rejects_mismatched_runtime_manifest(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = FakeClient(manifest=_manifest(missing_gripper=True))
    monkeypatch.setattr(robot_module, "A1RuntimeClient", lambda **_kwargs: client)
    robot = GalaxeaA1(GalaxeaA1Config(id="mismatch", endpoint="unix:///tmp/a1-mismatch.sock"))

    with pytest.raises(RuntimeContractError, match="do not match"):
        robot.connect()

    assert robot.is_connected is False
    assert client.disconnect_count == 1


def test_config_requires_absolute_unix_endpoint() -> None:
    with pytest.raises(RuntimeContractError, match="absolute unix"):
        GalaxeaA1Config(id="bad", endpoint="localhost:50051")


def test_package_exports_only_robot_adapter_surface() -> None:
    assert package.__all__ == ["GalaxeaA1", "GalaxeaA1Config", "__version__"]
    assert not hasattr(package, "make_galaxea_a1_processors")
