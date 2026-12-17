"""On an English system, the integration writes no Chinese of its own.

A fixture house is set up through Home Assistant with the system language set
to English. Every device and area name, model, entity id, entity name and
option is then read back from the registries and the state machine. Chinese
may appear only inside names the user typed in the Yeelight app.
"""

from __future__ import annotations

from collections.abc import Iterator
import re

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import area_registry as ar
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er

from .lan_fixture_house import (
    FIXTURE_DEVICE_COUNT,
    USER_TYPED_NAMES,
    async_setup_fixture_house,
)

CJK = re.compile(r"[\u3400-\u9fff\uff00-\uffef\u3000-\u303f]")
OPTION_ATTRIBUTES = (
    "options",
    "hvac_modes",
    "fan_modes",
    "preset_modes",
    "swing_modes",
    "event_types",
    "effect_list",
)
# Chinese the integration still shows on English systems. Each entry is display
# text that must move to the translation files; remove it once it is fixed.
KNOWN_LEAKS = {
    "开关": "pending: display text - Yeelight component name used as an event name",
    "背光指示灯组件": "pending: display text - Yeelight component name prefixes a switch name",
    "色温灯": "pending: display text - Yeelight component name prefixes helper names",
}


def _without_user_names(text: str) -> str:
    for name in sorted(USER_TYPED_NAMES, key=len, reverse=True):
        text = text.replace(name, "")
    return text


def _shown_texts(hass: HomeAssistant, entry: ConfigEntry) -> Iterator[tuple[str, str]]:
    """Yield (where, text) for everything the house shows the user."""
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    areas = ar.async_get(hass)
    for device in devices:
        for field in ("name", "model", "manufacturer"):
            if value := getattr(device, field):
                yield f"device {device.name} {field}", value
        if device.area_id and (area := areas.async_get_area(device.area_id)):
            yield f"device {device.name} area", area.name
    for entity in er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id):
        yield f"{entity.entity_id} id", entity.entity_id
        if entity.original_name:
            yield f"{entity.entity_id} name", entity.original_name
        for attribute in OPTION_ATTRIBUTES:
            for option in (entity.capabilities or {}).get(attribute) or ():
                yield f"{entity.entity_id} {attribute}", str(option)
        if (state := hass.states.get(entity.entity_id)) is None:
            continue
        yield f"{entity.entity_id} state", state.state
        if friendly_name := state.attributes.get("friendly_name"):
            yield f"{entity.entity_id} friendly_name", str(friendly_name)
        for attribute in OPTION_ATTRIBUTES:
            for option in state.attributes.get(attribute) or ():
                yield f"{entity.entity_id} {attribute}", str(option)


def _leftover_chinese(texts: list[tuple[str, str]], allowed: set[str]) -> dict[str, str]:
    leftovers: dict[str, str] = {}
    for where, text in texts:
        remaining = _without_user_names(text)
        for fragment in sorted(allowed, key=len, reverse=True):
            remaining = remaining.replace(fragment, "")
        if CJK.search(remaining):
            leftovers[where] = text
    return leftovers


async def test_english_house_shows_no_integration_chinese(
    hass: HomeAssistant,
    enable_custom_integrations: None,
) -> None:
    """Names, models and options are English apart from user-typed names."""
    hass.config.language = "en"
    entry = await async_setup_fixture_house(hass)

    texts = list(_shown_texts(hass, entry))
    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    models = {device.name: device.model for device in devices}
    entity_entries = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    house_device_ids = {
        device.id for device in devices if device.model == "Yeelight Pro home"
    }
    device_entities = [
        item
        for item in entity_entries
        if item.device_id is not None and item.device_id not in house_device_ids
    ]

    assert len(devices) == FIXTURE_DEVICE_COUNT + 1
    assert _leftover_chinese(texts, set(KNOWN_LEAKS)) == {}
    assert models["Color light 12"] == "Color light"
    assert models["Door sensor 17"] == "Door sensor"
    assert models["玄关灯"] == "On/off light"
    assert models["Yeelight device 27"] == "Other device"
    if device_entities:
        shown = " ".join(_without_user_names(text) for _, text in texts)
        assert [leak for leak in KNOWN_LEAKS if leak not in shown] == []

    await hass.config_entries.async_unload(entry.entry_id)


def test_leak_check_flags_chinese_outside_user_names() -> None:
    """The check reports integration Chinese next to a user name, not the name."""
    texts = [
        ("user name", "玄关灯"),
        ("user name with English", "玄关灯 Brightness"),
        ("integration text", "玄关灯 亮度"),
    ]

    assert _leftover_chinese(texts, set()) == {"integration text": "玄关灯 亮度"}
