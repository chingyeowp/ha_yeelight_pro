"""Chinese labels that still live in the integration's Python code.

These tables are the zh-Hans source for the translation files until the
integration reads its text from the files instead. When the tables are
deleted, delete this module and the two calls to it in
``build_translation_catalog``; the entries stay in the translation files,
which are then their only home.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from pathlib import Path
import re

from custom_components.yeelight_pro.capabilities import iot_registry
from custom_components.yeelight_pro.analytics_sensor import ANALYTICS_SENSOR_DESCRIPTIONS
from custom_components.yeelight_pro.const import DEFAULT_HOUSE_NAME
from custom_components.yeelight_pro.converter.runtime_model_labels import (
    _CAPABILITY_MODEL_LABELS,
)
from custom_components.yeelight_pro.converter.runtime_template_controls import (
    RUNTIME_CONTROL_TEMPLATES,
)
from custom_components.yeelight_pro.converter.runtime_template_hvac import (
    RUNTIME_HVAC_TEMPLATES,
)
from custom_components.yeelight_pro.converter.runtime_template_sensors import (
    RUNTIME_SENSOR_TEMPLATES,
)
from custom_components.yeelight_pro.core import device_classification
from custom_components.yeelight_pro.core import device_structural_models as structural
from custom_components.yeelight_pro.core.lan_topology_specs import LAN_TYPE_SPECS
from custom_components.yeelight_pro import device_channels, device_display
from custom_components.yeelight_pro.localization import (
    analytics_key,
    binary_sensor_key,
    node_key,
    runtime_property_key,
    sensor_key,
)
from custom_components.yeelight_pro.node_metadata import _NODE_LABELS
from custom_components.yeelight_pro.projector.binary_sensor import BINARY_SENSOR_SPECS
from custom_components.yeelight_pro.projector.light_name_helpers import (
    LIGHT_TECHNICAL_NAME_LABELS,
)
from custom_components.yeelight_pro.projector.sensor_metadata import SENSOR_LABELS

COMPONENT_ROOT = Path(__file__).resolve().parents[1] / "custom_components" / "yeelight_pro"
_PLACEHOLDER = re.compile(r"{[^{}]+}")

# Model and device-type labels, by the key each one gets. A label shared by
# several tables gets one key.
MODEL_KEYS: Mapping[str, str] = {
    "开关灯": "model_on_off_light",
    "亮度灯": "model_dimmable_light",
    "色温灯": "model_color_temperature_light",
    "彩光灯": "model_color_light",
    "灯具": "model_light",
    "窗帘": "model_curtain",
    "继电器开关": "model_relay_switch",
    "开关控制器": "model_switch_controller",
    "空调网关": "model_ac_gateway",
    "空调控制器": "model_ac_controller",
    "情景面板": "model_scene_panel",
    "人体传感器": "model_motion_sensor",
    "门磁传感器": "model_door_sensor",
    "旋钮开关": "model_knob_switch",
    "照度传感器": "model_light_sensor",
    "温湿度传感器": "model_temperature_humidity_sensor",
    "温度传感器": "model_temperature_sensor",
    "湿度传感器": "model_humidity_sensor",
    "浴霸加热器": "model_bath_heater",
    "TOF传感器": "model_tof_sensor",
    "温控设备": "model_climate_device",
    "温控器": "model_thermostat",
    "新风控制器": "model_fresh_air_controller",
    "地暖控制器": "model_floor_heating_controller",
    "HVAC网关": "model_hvac_gateway",
    "全面屏": "model_full_screen_panel",
    "全景屏": "model_panoramic_screen",
    "智慧屏": "model_smart_screen",
    "旋钮屏": "model_knob_screen",
    "复合控制器": "model_combo_controller",
    "网关": "model_gateway",
    "其他设备": "model_other_device",
    "二元传感器": "model_binary_sensor",
    "传感器": "model_sensor",
    "易来设备": "model_yeelight_device",
    "Yeelight Pro 家庭": "model_home",
}

_POSITIONAL_CHANNEL_KEYS = {
    "左键": "channel_left",
    "中键": "channel_middle",
    "右键": "channel_right",
}

# Labels written inline in code rather than in a table: key, text, and the
# file that writes the text's fixed part.
_INLINE_LABELS: tuple[tuple[str, str, str], ...] = (
    ("sensor_internal_temperature", "内部温度", "projector/sensor_metadata.py"),
    ("entity_climate", "温控", "projector/climate.py"),
    ("entity_fresh_air", "新风", "projector/fan.py"),
    ("entity_curtain", "窗帘", "projector/cover.py"),
    ("event_alarm", "报警事件", "projector/event_helpers.py"),
    ("event_knob", "旋钮事件", "projector/event_helpers.py"),
    ("event_panel", "面板事件", "projector/event_helpers.py"),
    ("event_device", "设备事件", "projector/event_helpers.py"),
    ("event_channel", "{channel}事件", "projector/event_helpers.py"),
    ("event_channel_numbered", "{channel} 事件", "projector/event_helpers.py"),
    ("event_channel_knob", "{channel}旋钮事件", "projector/event_helpers.py"),
    ("event_channel_knob_numbered", "{channel} 旋钮事件", "projector/event_helpers.py"),
    ("group_brightness", "亮度", "number.py"),
    ("group_color_temperature", "色温", "number.py"),
    ("placeholder_group", "灯组 {id}", "light_group.py"),
    ("placeholder_scene", "场景 {id}", "scene_helpers.py"),
    ("placeholder_scene_action", "情景 {id}", "entity_candidate_topology.py"),
    ("placeholder_fan_speed", "风速 {value}", "projector/climate_helpers.py"),
    ("placeholder_device", "Yeelight Pro 设备", "core/device_metadata.py"),
)
_INLINE_MODEL_LABELS: tuple[tuple[str, str], ...] = (
    ("温湿度传感器", "core/device_classification.py"),
    ("温度传感器", "core/device_classification.py"),
    ("湿度传感器", "core/device_classification.py"),
    ("复合控制器", "core/device_structural_models.py"),
    ("Yeelight Pro 家庭", "house_metadata.py"),
)


def python_table_labels() -> dict[str, str]:
    """Return zh-Hans text for every non-catalog label, by ``common`` key."""
    labels: dict[str, str] = {"placeholder_default_home": DEFAULT_HOUSE_NAME}
    _merge(labels, ((sensor_key(sid), text) for sid, text in SENSOR_LABELS.values()))
    _merge(labels, (
        (binary_sensor_key(str(spec["component_id"])), str(spec["label"]))
        for spec in BINARY_SENSOR_SPECS.values()
    ))
    _merge(labels, (
        (runtime_property_key(prop), str(template["name"]))
        for templates in (RUNTIME_SENSOR_TEMPLATES, RUNTIME_CONTROL_TEMPLATES, RUNTIME_HVAC_TEMPLATES)
        for group in templates.values()
        for prop, template in group.items()
    ))
    _merge(labels, ((node_key(kind), text) for kind, text in _NODE_LABELS.items()))
    _merge(labels, (
        (analytics_key(item.key), str(item.name)) for item in ANALYTICS_SENSOR_DESCRIPTIONS
    ))
    _merge(labels, _channel_labels())
    _merge(labels, _model_labels())
    for key, text, source in _INLINE_LABELS:
        _require_in_source(text, source)
        _merge(labels, ((key, text),))
    return labels


def python_option_labels() -> dict[tuple[str, str], str]:
    """Return the catalog's Chinese option names, by property and code."""
    return {
        (spec.prop, str(code)): str(text)
        for spec in iot_registry().properties
        for code, text in spec.value_list.items()
    }


def _channel_labels() -> Iterable[tuple[str, str]]:
    for key, template, table in (
        ("channel_button", "按键 {index}", device_channels._CHANNEL_LABELS),
        ("channel_output", "回路 {index}", device_channels._OUTPUT_CHANNEL_LABELS),
    ):
        for index, text in table.items():
            if text != template.format(index=index):
                raise SystemExit(f"{key}: {text!r} does not follow {template!r}")
        yield key, template
    for by_index in device_channels._POSITIONAL_CHANNEL_LABELS.values():
        for text in by_index.values():
            yield _POSITIONAL_CHANNEL_KEYS[text], text


def _model_labels() -> Iterable[tuple[str, str]]:
    seen: set[str] = set()
    for text in _table_model_texts():
        seen.add(text)
    for text, source in _INLINE_MODEL_LABELS:
        _require_in_source(text, source)
        seen.add(text)
    unknown = sorted(seen - set(MODEL_KEYS))
    unused = sorted(set(MODEL_KEYS) - seen)
    if unknown or unused:
        raise SystemExit(f"model labels without a key: {unknown}; keys without a label: {unused}")
    return ((MODEL_KEYS[text], text) for text in sorted(seen))


def _table_model_texts() -> Iterable[str]:
    yield from (str(spec["model"]) for spec in LAN_TYPE_SPECS.values())
    yield from _CAPABILITY_MODEL_LABELS.values()
    yield from device_display._CATEGORY_LABELS.values()
    yield from device_classification._CATEGORY_LABELS.values()
    yield from structural._STRUCTURAL_COMPONENT_MODEL_LABELS.values()
    yield from structural._DISPLAY_COMPONENT_LABELS.values()
    yield from structural._STRUCTURAL_COMPONENT_IDS.values()
    yield from (label for _, label in structural._DISPLAY_NAME_MODEL_LABELS)
    yield from LIGHT_TECHNICAL_NAME_LABELS.values()


def _merge(labels: dict[str, str], items: Iterable[tuple[str, str]]) -> None:
    """Add labels, refusing one key with two different texts."""
    for key, text in items:
        if labels.setdefault(key, text) != text:
            raise SystemExit(f"{key}: {labels[key]!r} and {text!r} share one key")


def _require_in_source(text: str, source: str) -> None:
    """Fail when an inline label's fixed text no longer appears in its file."""
    source_text = (COMPONENT_ROOT / source).read_text(encoding="utf-8")
    for part in _PLACEHOLDER.split(text):
        if part.strip() and part.strip() not in source_text:
            raise SystemExit(f"{source} no longer writes {text!r}")
