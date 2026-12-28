"""Leave the registries alone while an entry runs from its gateway only.

The gateway knows fewer devices, rooms and names than the cloud. An entry that
started from it because the cloud was unreachable must not treat that partial
view as the home.

Home Assistant copies the name and the device of every entity it adds into the
registries. So an entity added from the gateway reports what its registry row
already holds, and Home Assistant finds nothing to change.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import new_class
from typing import Any, TypeVar, cast

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.helpers.entity import Entity

from .const import DOMAIN

_EntityT = TypeVar("_EntityT", bound=Entity)


def is_cloud_degraded(coordinator: Any) -> bool:
    """Return whether a cloud entry started from its gateway only.

    Only a real ``True`` counts, so a coordinator without the flag is healthy.
    """
    return getattr(coordinator, "cloud_degraded", False) is True


def is_entry_degraded(hass: HomeAssistant, entry_id: str) -> bool:
    """Return whether the loaded entry runs from its gateway only."""
    entries = hass.data.get(DOMAIN)
    loaded = entries.get(entry_id) if isinstance(entries, Mapping) else None
    return isinstance(loaded, Mapping) and is_cloud_degraded(loaded.get("coordinator"))


def is_registered_and_enabled(row: er.RegistryEntry | None, entry: ConfigEntry) -> bool:
    """Return whether adding the entity changes nothing the user sees in the registry."""
    return row is not None and row.config_entry_id == entry.entry_id and row.disabled_by is None


class _AsRegistered(Entity):
    """Report the name and the device of the registry row in place of the entity's own."""

    _registered_name: str | None
    _registered_device: dr.DeviceInfo | None

    @property
    def name(self) -> Any:
        """Return the registered name; a row without one gets none while it is written.

        Once Home Assistant has written the row, an entity without a registered
        name shows its own again, such as one that Home Assistant translates.
        """
        if self._registered_name is not None or self.registry_entry is None:
            return self._registered_name
        return super().name

    @property
    def device_info(self) -> dr.DeviceInfo | None:
        return self._registered_device


_AS_REGISTERED: dict[type[Entity], type[Entity]] = {}


def _as_registered(kind: type[Entity]) -> type[Entity]:
    """Return the entity class with the registered name and device in place of its own."""
    if kind not in _AS_REGISTERED:
        _AS_REGISTERED[kind] = cast(
            type[Entity], new_class(kind.__name__, (_AsRegistered, kind))
        )
    return _AS_REGISTERED[kind]


def _device_link(device: object) -> dr.DeviceInfo | None:
    """Point at the device and describe nothing, so Home Assistant updates no field."""
    identifiers = set(getattr(device, "identifiers", ()))
    connections = set(getattr(device, "connections", ()))
    if not (identifiers or connections):
        return None
    return dr.DeviceInfo(identifiers=identifiers, connections=connections)


def keep_registered(
    hass: HomeAssistant, entry: ConfigEntry, entity: Entity, row: er.RegistryEntry | None
) -> bool:
    """Return whether a degraded entry may add the entity, and freeze its registry row.

    The entity keeps the registered name and device until the entry reloads.
    """
    if row is None or not is_registered_and_enabled(row, entry):
        return False
    device = dr.async_get(hass).async_get(row.device_id) if row.device_id else None
    vars(entity).update(
        _registered_name=row.original_name, _registered_device=_device_link(device)
    )
    entity.__class__ = _as_registered(type(entity))
    return True


def addable_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    coordinator: Any,
    domain: str,
    entities: Iterable[_EntityT],
) -> list[_EntityT]:
    """Return the entities a platform may add: while degraded, only registered ones."""
    if not is_cloud_degraded(coordinator):
        return list(entities)
    registry = er.async_get(hass)

    def row(entity: Entity) -> er.RegistryEntry | None:
        entity_id = registry.async_get_entity_id(domain, DOMAIN, entity.unique_id or "")
        return registry.async_get(entity_id) if entity_id else None

    return [entity for entity in entities if keep_registered(hass, entry, entity, row(entity))]


__all__ = [
    "addable_entities",
    "is_cloud_degraded",
    "is_entry_degraded",
    "is_registered_and_enabled",
    "keep_registered",
]
