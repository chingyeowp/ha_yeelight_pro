"""Registry sync behaviour that must hold on the oldest and newest supported Home Assistant."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.core import HomeAssistant
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.yeelight_pro.const import DOMAIN
from custom_components.yeelight_pro.ha_device_registry import async_sync_gateway_devices
from custom_components.yeelight_pro.ha_registry_compat import (
    added_identity_kwargs,
    device_config_entry_ids,
)

from .ha_device_registry_helpers import (
    DeviceRegistryCoordinator,
    device_payload,
    registry_device,
)


def _entry(hass: HomeAssistant) -> MockConfigEntry:
    """Add and return the config entry the registry devices belong to."""
    entry = MockConfigEntry(domain=DOMAIN, entry_id="entry-1")
    entry.add_to_hass(hass)
    return entry


async def test_sub_device_links_to_its_gateway_in_the_same_pass(hass: HomeAssistant) -> None:
    """A new sub-device points at its gateway device after one maintenance pass."""
    entry = _entry(hass)
    gateway = device_payload(identifier="gateway-1", name="网关")
    light = device_payload(identifier="light-1")
    light["ha_device_instance"]["device_info"]["via_device"] = [DOMAIN, "gateway-1"]
    coordinator = DeviceRegistryCoordinator({"light-1": light}, gateways={"gateway-1": gateway})

    await async_sync_gateway_devices(hass, entry, coordinator)

    gateway_device = registry_device(hass, entry.entry_id, (DOMAIN, "gateway-1"))
    light_device = registry_device(hass, entry.entry_id, (DOMAIN, "light-1"))
    assert gateway_device is not None
    assert light_device is not None
    assert light_device.via_device_id == gateway_device.id


async def test_added_identifiers_keep_the_ones_the_device_already_has(
    hass: HomeAssistant,
) -> None:
    """Adding an identifier through the registry keeps every identifier already on the device."""
    entry = _entry(hass)
    registry = dr.async_get(hass)
    device = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "light-1"), (DOMAIN, "legacy:light-1")},
    )

    kwargs = added_identity_kwargs(
        registry,
        device,
        identifiers={(DOMAIN, "light-1"), (DOMAIN, "device:light-1")},
        connections=set(),
    )
    updated = registry.async_update_device(device.id, **kwargs)

    assert updated is not None
    assert updated.identifiers == {
        (DOMAIN, "light-1"),
        (DOMAIN, "legacy:light-1"),
        (DOMAIN, "device:light-1"),
    }


async def test_added_connections_keep_the_ones_the_device_already_has(
    hass: HomeAssistant,
) -> None:
    """Adding a connection through the registry keeps every connection already on the device."""
    entry = _entry(hass)
    registry = dr.async_get(hass)
    device = registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, "light-1")},
        connections={(dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:01")},
    )

    kwargs = added_identity_kwargs(
        registry,
        device,
        identifiers=set(),
        connections={(dr.CONNECTION_ZIGBEE, "00:11:22:33:44:55:66:77")},
    )
    updated = registry.async_update_device(device.id, **kwargs)

    assert updated is not None
    assert updated.connections == {
        (dr.CONNECTION_NETWORK_MAC, "aa:bb:cc:dd:ee:01"),
        (dr.CONNECTION_ZIGBEE, "00:11:22:33:44:55:66:77"),
    }


def test_nothing_to_add_means_no_update() -> None:
    """A device that already has every identifier and connection gets no update kwargs."""
    device = SimpleNamespace(identifiers={(DOMAIN, "light-1")}, connections=set())

    kwargs = added_identity_kwargs(
        SimpleNamespace(async_update_device=lambda device_id, **_: None),
        device,
        identifiers={(DOMAIN, "light-1")},
        connections=set(),
    )

    assert kwargs == {}


def test_device_config_entry_ids_reads_single_entry_devices() -> None:
    """Current HA devices carry one config_entry_id and no config_entries set."""
    device = SimpleNamespace(config_entry_id="entry-1")

    assert device_config_entry_ids(device) == frozenset({"entry-1"})


def test_device_config_entry_ids_reads_older_multi_entry_devices() -> None:
    """Older HA devices only carry the config_entries set."""
    device = SimpleNamespace(config_entries={"entry-1", "entry-2"})

    assert device_config_entry_ids(device) == frozenset({"entry-1", "entry-2"})
