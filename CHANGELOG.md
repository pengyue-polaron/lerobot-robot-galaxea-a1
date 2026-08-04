# Changelog

## 0.4.0

- Depend on the lightweight `galaxea-a1-runtime-protocol` distribution for the
  versioned wire contract and thin client.
- Move the gRPC server, leases, watchdog, and socket security into Galaxea A1
  Runtime, where ROS and physical safety are owned.
- Move SO-Leader-to-A1 pairing processors into the Runtime composition root;
  this package now contains only the LeRobot Robot adapter.

## 0.3.0

- Make the local Runtime transport explicitly Galaxea A1-specific.
- Remove the generic `embodied-ops` hardware-protocol dependency.
- Keep observation, action, health, exclusive command lease, heartbeat, sequence,
  and command-deadman behavior inside the Robot plugin's private Runtime package.
- Stop the service if command cleanup fails, and enforce private ownership and
  permissions on the local Runtime socket.
- Remove unused remote calibration and reset capabilities; A1 calibration and reset
  remain owned by the supervised Runtime workflows.

## 0.2.0

- Replace in-process backend discovery with a versioned embodied-ops gRPC client over
  an absolute Unix socket.
- Remove all A1 Runtime and System config knowledge from the plugin.
- Use exclusive fail-closed command leases while preserving the canonical A1 feature
  and processor contracts.
- Export the processor-owned leader and gripper input keys for composition roots that
  validate pair-specific reset actions.

## 0.1.1

- Remove the repository-local SDK source override so downstream workspaces can
  select PyPI, Git, or submodule sources without a resolver conflict.

## 0.1.0

- Add the auto-discovered `galaxea_a1` LeRobot Robot adapter.
- Add strict embodied-ops backend translation.
- Add the verified A1 SO-Leader relative-anchor processor.
