"""English entity IDs for entities that register for the first time.

A new entity registers as the device name the user typed in the Yeelight app
plus its English entity name, whatever the system language is. A device's
primary entity has no name of its own, so it uses the device part alone. House
helpers use the house name. Home Assistant tags the registry entry when it
creates it, which also covers entities that are disabled by default, and the
startup entity_id migration never moves a tagged entry. Entries that already
exist keep the entity_id they have.
"""

from __future__ import annotations

from abc import abstractmethod
import asyncio
from collections.abc import Mapping
from typing import Any

from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import EntityPlatform
from homeassistant.util import slugify

from .const import DEFAULT_HIDE_UNKNOWN_ENTITIES, DOMAIN
from .device_display import entity_id_device_label
from .entity_candidates import iter_device_entity_candidates
from .house_metadata import house_device_fields
from .localization import ENGLISH, Localizer

ENGLISH_ENTITY_ID_OPTION = "english_entity_id"


def has_english_entity_id(registry_entry: Any) -> bool:
    """Return whether the integration gave this registry entry its English entity_id."""
    options = getattr(registry_entry, "options", None)
    own = options.get(DOMAIN) if isinstance(options, Mapping) else None
    return isinstance(own, Mapping) and own.get(ENGLISH_ENTITY_ID_OPTION) is True


def device_english_object_id(
    coordinator: Any,
    device_id: int | str,
    *,
    domain: str,
    unique_id: str | None,
) -> str | None:
    """Return a device entity's English object id, or None when it has no projection."""
    payload = coordinator.get_device(device_id)
    if not isinstance(payload, Mapping):
        return None
    localizer: Localizer = coordinator.localizer
    candidates = iter_device_entity_candidates(
        payload,
        localizer=localizer.in_language(ENGLISH),
        hide_unknown_entities=bool(
            getattr(coordinator, "hide_unknown_entities", DEFAULT_HIDE_UNKNOWN_ENTITIES)
        ),
    )
    candidate = next((item for item in candidates if item.key == (domain, unique_id)), None)
    if candidate is None:
        return None
    return _object_id(entity_id_device_label(payload, localizer=localizer), candidate.name)


def house_english_object_id(
    coordinator: Any,
    english_name: str | None,
    *,
    english: Localizer,
) -> str:
    """Return a house helper's English object id: the house name, then its name."""
    house_name = house_device_fields(coordinator, localizer=english)["name"]
    return _object_id(house_name, english_name)


def _object_id(device_part: str, entity_name: str | None) -> str:
    return f"{device_part} {entity_name}" if entity_name else device_part


class EnglishEntityId(Entity):
    """Register a first-time entity under its English entity ID, and tag it."""

    _english_entity_id_set = False

    @abstractmethod
    def english_object_id(self, domain: str) -> str | None:
        """Return the object id built from English names, or None to let HA choose."""

    @callback
    def add_to_platform_start(
        self,
        hass: HomeAssistant,
        platform: EntityPlatform,
        parallel_updates: asyncio.Semaphore | None,
    ) -> None:
        """Set the English entity_id when the registry has no entry for this entity."""
        super().add_to_platform_start(hass, platform, parallel_updates)
        if self.unique_id is None or er.async_get(hass).async_get_entity_id(
            platform.domain, platform.platform_name, self.unique_id
        ):
            return
        if object_id := self.english_object_id(platform.domain):
            self.entity_id = f"{platform.domain}.{slugify(object_id)}"
            self._english_entity_id_set = True

    def get_initial_entity_options(self) -> er.EntityOptionsType | None:
        """Tag the registry entry Home Assistant creates for an English entity_id."""
        options = super().get_initial_entity_options()
        if not self._english_entity_id_set:
            return options
        return {**(options or {}), DOMAIN: {ENGLISH_ENTITY_ID_OPTION: True}}


__all__ = [
    "ENGLISH_ENTITY_ID_OPTION",
    "EnglishEntityId",
    "device_english_object_id",
    "has_english_entity_id",
    "house_english_object_id",
]
