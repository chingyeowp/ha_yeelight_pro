"""The Home Assistant device each group, room, area and home control sits on.

A group and a room are each their own device, placed in the area named like
the Yeelight room. Area and whole-home controls stay on the shared house device,
because neither belongs to one room.
"""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN
from .core.home_layout import find_row, room_name, row_id, rows
from .entity_candidate_topology import group_row_name
from .house_metadata import house_device_fields
from .identity import coordinator_identity_scope, scoped_node_identifier
from .localization import Localizer
from .node_metadata import topology_node_name

_MODEL_KEYS = {"group": "model_light_group", "room": "model_room"}


def node_device_fields(
    coordinator: Any, kind: str, node_id: str, *, localizer: Localizer
) -> dict[str, Any]:
    """Return the identity and labels of the device a node's controls sit on."""
    if kind not in _MODEL_KEYS:
        return house_device_fields(coordinator, localizer=localizer)
    row = find_row(coordinator, kind, node_id) or {}
    fields: dict[str, Any] = {
        "identifiers": {_identifier(coordinator, kind, node_id)},
        "manufacturer": "Yeelight",
        "model": localizer.text(_MODEL_KEYS[kind]),
        "name": (
            group_row_name(row, node_id, localizer=localizer)
            if kind == "group"
            else topology_node_name(row, kind, node_id, localizer=localizer)
        ),
    }
    if area := room_name(coordinator, kind, node_id):
        fields["suggested_area"] = area
    return fields


def node_device_info(
    coordinator: Any, kind: str, node_id: str, *, localizer: Localizer
) -> DeviceInfo:
    """Return the ``device_info`` a group, room, area or home entity hands to HA."""
    return DeviceInfo(**node_device_fields(coordinator, kind, node_id, localizer=localizer))


def node_device_identifiers(coordinator: Any) -> set[tuple[str, str]]:
    """Return the identifiers of every current group and room device."""
    return {
        _identifier(coordinator, kind, node_id)
        for kind in _MODEL_KEYS
        for row in rows(coordinator, kind)
        if (node_id := row_id(row, kind)) is not None
    }


def _identifier(coordinator: Any, kind: str, node_id: str) -> tuple[str, str]:
    scope = coordinator_identity_scope(coordinator)
    return (DOMAIN, scoped_node_identifier(scope, kind, node_id))


__all__ = ["node_device_fields", "node_device_identifiers", "node_device_info"]
