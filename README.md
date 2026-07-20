<h1 align="center">Galaxea A1 Robot for LeRobot</h1>

<p align="center">
  A third-party LeRobot Robot plugin for the Galaxea A1 Runtime.
</p>

<p align="center">
  <a href="https://github.com/pengyue-polaron/lerobot-robot-galaxea-a1/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/pengyue-polaron/lerobot-robot-galaxea-a1/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <a href="https://pypi.org/project/lerobot-robot-galaxea-a1/"><img alt="PyPI" src="https://img.shields.io/pypi/v/lerobot-robot-galaxea-a1"></a>
  <a href="https://pypi.org/project/lerobot-robot-galaxea-a1/"><img alt="Python" src="https://img.shields.io/pypi/pyversions/lerobot-robot-galaxea-a1"></a>
  <a href="https://huggingface.co/docs/lerobot/v0.6.0/en/integrate_hardware"><img alt="LeRobot 0.6" src="https://img.shields.io/badge/LeRobot-0.6-FFD21E"></a>
  <a href="LICENSE"><img alt="License" src="https://img.shields.io/pypi/l/lerobot-robot-galaxea-a1"></a>
</p>

This package registers the LeRobot Robot type `galaxea_a1`. It is a thin
client of an [embodied-ops](https://github.com/pengyue-polaron/embodied-ops)
service over a Unix socket; ROS, vendor drivers, cameras, process supervision,
and motor publication remain in the Runtime.

## Install

```bash
python -m pip install lerobot_robot_galaxea_a1
```

The [Galaxea A1 Runtime](https://github.com/pengyue-polaron/galaxea-a1-runtime)
must be installed and supervised separately.

## LeRobot integration

| Convention | Value |
| --- | --- |
| Distribution | `lerobot_robot_galaxea_a1` |
| Type | `galaxea_a1` |
| Config | `GalaxeaA1Config` |
| Robot | `GalaxeaA1` |
| Supported LeRobot | `>=0.6,<0.7` |

The distribution prefix, module layout, config registration, class names, and
package exports follow LeRobot's
[third-party hardware conventions](https://huggingface.co/docs/lerobot/v0.6.0/en/integrate_hardware).
LeRobot CLI entrypoints discover the plugin after installation.

`GalaxeaA1Config` requires an absolute `unix:///` Runtime endpoint. Creating
the config and Robot does not connect to the service.

## Device contract

The Runtime manifest is the source of truth for available features and limits.
The control contract is:

```text
joint_1_rad ... joint_6_rad  absolute radians
gripper_normalized           continuous 0..1
```

`connect()` opens a Runtime session without moving the arm. `send_action()`
validates and submits six named joint targets plus the gripper target, then
returns the action accepted by the Runtime. `disconnect()` releases the command
lease; it does not home the arm or open the gripper.

## Pairing with the A1 SO-Leader

The modified leader reports degrees; the A1 accepts radians. Do not connect
them through the identity processors used by the generic LeRobot 0.6
`lerobot-teleoperate` and `lerobot-record` commands.

Use `make_galaxea_a1_processors()` with LeRobot's programmatic APIs, or use the
tracked A1 Runtime workflow. The supplied processor anchors leader deltas to
the A1 startup pose and applies explicit degree conversion, sign, scale, bias,
joint limits, and gripper normalization.

## Recording boundary

This plugin exposes control observations: six measured joints and normalized
gripper state. It does not reopen Runtime-owned cameras or make joint control
depend on EEF tracking.

The A1 Runtime combines this control path with EEF feedback and paired cameras,
then commits the canonical LeRobotDataset v3.0 dataset. Synchronization,
provenance, atomic episode commit, and safety lifecycle belong there.

## Development

```bash
uv venv --python 3.12
uv pip install -e . pytest ruff build
uv run --no-project pytest
uv run --no-project ruff check .
uv run --no-project ruff format --check .
uv build
```

CI uses a fake Runtime service on a temporary Unix socket. It does not import
ROS or access hardware.
