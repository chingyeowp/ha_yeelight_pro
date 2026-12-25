"""Record a room, area or home command on the lights and groups it switched."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ..utils import to_int
from .coordinator_controls import _store_device_runtime_update
from .runtime_bridge_types import RuntimeUpdateContext
from .runtime_state import merge_runtime_state_into_group_payloads


@dataclass(slots=True)
class MemberPowerWrites:
    """The power properties a command set, per device id and per group id."""

    devices: dict[int | str, dict[str, bool]] = field(default_factory=dict)
    groups: dict[str, dict[str, bool]] = field(default_factory=dict)


class MemberCommandFeedbackMixin:
    """Store member values the way a direct command to each member does."""

    def record_member_power(self: Any, writes: MemberPowerWrites) -> None:
        """Show the commanded power now and hold it against older cloud polls."""
        changed: set[RuntimeUpdateContext] = set()
        for device_id, params in _by_numeric_id(writes.devices):
            if _store_device_runtime_update(self, device_id, params):
                changed.add(("device", str(device_id)))
        for group_id, params in _by_numeric_id(writes.groups):
            self._group_write_hold.remember(group_id, params)
            if merge_runtime_state_into_group_payloads(
                self.groups, group_id=group_id, params=params
            ):
                changed.add(("group", str(group_id)))
        if changed:
            self.async_update_listeners(changed)


def _by_numeric_id(writes: Mapping[Any, dict[str, bool]]) -> list[tuple[int, dict[str, bool]]]:
    """Return writes keyed the way the runtime stores key nodes."""
    return [
        (node_id, params)
        for raw_id, params in writes.items()
        if (node_id := to_int(raw_id)) is not None
    ]


__all__ = ["MemberCommandFeedbackMixin", "MemberPowerWrites"]
