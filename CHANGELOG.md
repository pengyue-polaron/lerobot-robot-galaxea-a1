# Changelog

## 0.2.0

- Replace in-process backend discovery with a versioned embodied-ops gRPC client over
  an absolute Unix socket.
- Remove all A1 Runtime and System config knowledge from the plugin.
- Use exclusive fail-closed command leases while preserving the canonical A1 feature
  and processor contracts.

## 0.1.1

- Remove the repository-local SDK source override so downstream workspaces can
  select PyPI, Git, or submodule sources without a resolver conflict.

## 0.1.0

- Add the auto-discovered `galaxea_a1` LeRobot Robot adapter.
- Add strict embodied-ops backend translation.
- Add the verified A1 SO-Leader relative-anchor processor.
