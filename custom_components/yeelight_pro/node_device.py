"""The Home Assistant device each group, room, area and home control sits on.

A group and a room are each their own device, placed in the area named like
the Yeelight room. Area and whole-home controls stay on the shared house device,
because neither belongs to one room.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.device_registry import DeviceInfo

from .const import DOMAIN
from .core.home_layout import find_row, room_name, row_id, rows
from .entity_candidate_topology import group_row_name
from .house_metadata import house_device_fields
from .identity import coordinator_identity_scope, scoped_node_identifier
from .localization import Localizer
from .node_metadata import topology_node_name
from .registry_freeze import is_cloud_degraded, registered_device_info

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
    coordinator: Any,
    kind: str,
    node_id: str,
    *,
    localizer: Localizer,
    domain: str,
    unique_id: str,
) -> DeviceInfo | None:
    """Return the device a node control belongs to, preserving its link while degraded."""
    if is_cloud_degraded(coordinator):
        return registered_device_info(coordinator.hass, domain, unique_id)
    fields = node_device_fields(coordinator, kind, node_id, localizer=localizer)
    identifiers = fields["identifiers"]
    name = fields["name"]
    model = fields["model"]
    manufacturer = fields["manufacturer"]
    if area := fields.get("suggested_area"):
        return DeviceInfo(
            identifiers=identifiers,
            name=name,
            model=model,
            manufacturer=manufacturer,
            suggested_area=area,
        )
    return DeviceInfo(identifiers=identifiers, name=name, model=model, manufacturer=manufacturer)


def node_device_identifiers(coordinator: Any) -> set[tuple[str, str]]:
    """Return the identifiers of every current group and room device."""
    return {
        _identifier(coordinator, kind, node_id) for kind, node_id in _device_nodes(coordinator)
    }


def sync_node_device_names(
    device_registry: dr.DeviceRegistry, entry: ConfigEntry, coordinator: Any
) -> None:
    """Give registered group and room devices the names their nodes have now.

    Entities create these devices, so a node without one is left alone, and so
    is the device's area.
    """
    names = {
        _identifier(coordinator, kind, node_id): node_device_fields(
            coordinator, kind, node_id, localizer=coordinator.localizer
        )["name"]
        for kind, node_id in _device_nodes(coordinator)
    }
    for device in dr.async_entries_for_config_entry(device_registry, entry.entry_id):
        name = next((names[item] for item in device.identifiers if item in names), None)
        if name is not None and device.name != name:
            device_registry.async_update_device(device.id, name=name)


def _device_nodes(coordinator: Any) -> Iterator[tuple[str, str]]:
    """Yield the kind and id of every current group and room."""
    for kind in _MODEL_KEYS:
        for row in rows(coordinator, kind):
            if (node_id := row_id(row, kind)) is not None:
                yield kind, node_id


def _identifier(coordinator: Any, kind: str, node_id: str) -> tuple[str, str]:
    scope = coordinator_identity_scope(coordinator)
    return (DOMAIN, scoped_node_identifier(scope, kind, node_id))


__all__ = [
    "node_device_fields",
    "node_device_identifiers",
    "node_device_info",
    "sync_node_device_names",
]
