"""Power of a room, area or the whole home, taken from the lights it contains."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from typing import Any

from .const import DOMAIN
from .core.home_layout import find_row, groups_in, lights_in
from .core.member_command_feedback import MemberPowerWrites
from .projector.light import HALightProjection, project_lights
from .utils import to_bool


def node_is_on(coordinator: Any, kind: str, node_id: str) -> bool | None:
    """Return whether any available light in the node is on; None when it has none.

    Cloud rows place every light, so groups add nothing and can be stale. The
    gateway lists grouped lights without a room; there the group stands for them.
    """
    known = False
    for is_on in _powers(coordinator, kind, node_id):
        if is_on:
            return True
        known = True
    return False if known else None


def member_power_writes(
    coordinator: Any, kind: str, node_id: str, *, on: bool
) -> MemberPowerWrites:
    """Return the power a command to the node sets on each light and group in it."""
    writes = MemberPowerWrites(
        groups={group_id: {"p": on} for group_id in groups_in(coordinator, kind, node_id)}
    )
    for device_id, light in _member_lights(coordinator, kind, node_id):
        writes.devices.setdefault(device_id, {})[light.power_key] = on
    return writes


def _powers(coordinator: Any, kind: str, node_id: str) -> Iterator[bool]:
    """Yield the power of everything that counts towards the node's own."""
    for _, light in _member_lights(coordinator, kind, node_id):
        if light.available:
            yield light.is_on
    if coordinator.rows_from_gateway is True and kind != "house":
        yield from _group_powers(coordinator, kind, node_id)


def _member_lights(
    coordinator: Any, kind: str, node_id: str
) -> Iterator[tuple[int | str, HALightProjection]]:
    """Yield each light in the node as its own entity shows it, with its device id."""
    for device_id in lights_in(coordinator, kind, node_id):
        payload = coordinator.get_device(device_id)
        if payload:
            for light in project_lights(payload, domain=DOMAIN, localizer=coordinator.localizer):
                yield device_id, light


def _group_powers(coordinator: Any, kind: str, node_id: str) -> Iterator[bool]:
    """Yield the power each available group in the node reports."""
    for group_id in groups_in(coordinator, kind, node_id):
        group = find_row(coordinator, "group", group_id) or {}
        params = group.get("params")
        if group.get("online", True) and isinstance(params, Mapping) and "p" in params:
            yield to_bool(params["p"])


__all__ = ["member_power_writes", "node_is_on"]
