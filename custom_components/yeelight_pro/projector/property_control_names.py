"""Names and option labels of writable property helper entities."""

from __future__ import annotations

from collections.abc import Mapping
import re
from typing import Any

from ..canonical.models import ComponentInstanceModel, PropertyModel, ValueItemModel
from ..capabilities.registry import property_spec
from ..device_display import channel_name_label
from ..localization import SIMPLIFIED_CHINESE, Localizer, option_key, property_key
from ..utils import to_str
from .common import component_display_label, component_index

# Component names Yeelight sends, in English or Chinese, that add nothing in
# front of a property label.
GENERIC_COMPONENT_LABELS = frozenset({
    "other",
    "custom",
    "component",
    "device",
    "light",
    "relay switch",
    "relay_switch",
    "switch",
    "temp control",
    "开关",
    "其他",
    "其他组件",
    "自定义",
    "组件",
    "设备",
    "继电器开关",
})
ASCII_WORD_RE = re.compile(r"[A-Za-z]{2,}")


def control_name(
    component: ComponentInstanceModel,
    prop: PropertyModel,
    *,
    device_payload: Mapping[str, Any] | None = None,
    localizer: Localizer,
) -> str | None:
    """Return a helper entity name: the component label, then the property label.

    Whether the component label is shown is decided on the Chinese labels, so
    an entity is built from the same parts in every language.
    """
    shown = _shows_component_label(
        component,
        prop,
        device_payload,
        localizer.in_language(SIMPLIFIED_CHINESE),
    )
    component_name = (
        _component_label(component, device_payload, localizer) if shown else None
    )
    prop_name = property_label(prop, localizer)
    if component_name and prop_name:
        return f"{component_name} {prop_name}"
    return prop_name or component_name


def property_label(prop: PropertyModel, localizer: Localizer) -> str:
    """Return a property's label in the localizer's language."""
    return localizer.label(
        prop.label_key or property_key(prop.prop_id),
        identifier=prop.prop_id,
        source_text=_yeelight_property_text(prop),
    )


def select_options(
    prop_id: str,
    items: list[ValueItemModel],
    option_cls: Any,
    *,
    localizer: Localizer,
) -> list[Any]:
    """Return unique select options using the provided projection option class.

    An option without Yeelight's own label uses the catalog's option name.
    """
    options: list[Any] = []
    seen_labels: set[str] = set()
    for item in items:
        if not item.code:
            continue
        label = (
            to_str(item.desc)
            or localizer.get(option_key(prop_id, item.code))
            or item.code
        )
        if label in seen_labels:
            label = f"{label} ({item.code})"
        seen_labels.add(label)
        options.append(option_cls(value=item.code, label=label))
    return options


def _component_label(
    component: ComponentInstanceModel,
    device_payload: Mapping[str, Any] | None,
    localizer: Localizer,
) -> str | None:
    """Return the channel label, or the component's own label."""
    channel_name = channel_name_label(
        index=component_index(component.component_id),
        component=component,
        device_payload=device_payload,
        localizer=localizer,
    )
    return channel_name or component_display_label(component, localizer=localizer)


def _shows_component_label(
    component: ComponentInstanceModel,
    prop: PropertyModel,
    device_payload: Mapping[str, Any] | None,
    chinese: Localizer,
) -> bool:
    """Return whether the component label adds meaning to the property label."""
    component_name = _component_label(component, device_payload, chinese)
    if component_name is None:
        return False
    if _same_label(component_name, device_payload):
        return False
    if _is_generic_component_label(component_name):
        return False
    return not _component_label_redundant(component_name, property_label(prop, chinese))


def _yeelight_property_text(prop: PropertyModel) -> str | None:
    """Return Yeelight's own label, unless it is the English or raw identifier."""
    spec = property_spec(prop.prop_id)
    for value in (prop.name, prop.desc):
        if text := to_str(value):
            if spec is not None and (
                text == spec.full_name
                or _looks_like_raw_property_label(text, prop.prop_id)
            ):
                return None
            return text
    return None


def _looks_like_raw_property_label(text: str, prop_id: str) -> bool:
    """Return true for mixed OpenAPI labels that should use the catalog label."""
    normalized = text.strip()
    if normalized == prop_id:
        return True
    if "," in normalized and ASCII_WORD_RE.search(normalized):
        return True
    return False


def _is_generic_component_label(value: str) -> bool:
    """Return true for component labels that add no user-facing meaning."""
    normalized = " ".join(value.strip().lower().replace("_", " ").split())
    return normalized in GENERIC_COMPONENT_LABELS


def _component_label_redundant(component_name: str, prop_name: str) -> bool:
    """Return true when the property label already includes the component label."""
    component_text = _normalize_label(component_name)
    prop_text = _normalize_label(prop_name)
    return bool(component_text and prop_text.startswith(component_text))


def _same_label(value: str, payload: Mapping[str, Any] | None) -> bool:
    """Return whether component label duplicates the device label."""
    if payload is None:
        return False
    names = (
        payload.get("name"),
        payload.get("deviceName"),
        payload.get("device_name"),
        payload.get("n"),
    )
    normalized = _normalize_label(value)
    return any(normalized == _normalize_label(item) for item in names)


def _normalize_label(value: Any) -> str:
    text = to_str(value)
    return "".join((text or "").split())


__all__ = ("control_name", "property_label", "select_options")
