"""Translated entity error and config-flow label tests."""

from __future__ import annotations

import ast
import json
from pathlib import Path
import re
from typing import Any

import pytest

from homeassistant.exceptions import HomeAssistantError

from custom_components.yeelight_pro.climate import YeelightProClimate
from custom_components.yeelight_pro.device_filter_options import (
    filter_dimension_choices,
    filter_dimension_schema,
)
from custom_components.yeelight_pro.entity_errors import raise_service_error

from .test_climate_entity import _climate_payload

PACKAGE = Path(__file__).parents[1]
CJK = re.compile(r"[\u4e00-\u9fff]")

# key -> (placeholder names, today's Chinese wording that zh-Hans must keep)
EXPECTED_ERRORS: dict[str, tuple[set[str], str | None]] = {
    "service_failed": ({"action", "summary"}, None),
    "climate_projection_unavailable": (set(), "无法解析温控投影"),
    "climate_target_unavailable": (set(), "设备未声明可写目标温度"),
    "climate_power_unavailable": (set(), "设备未声明可写温控开关"),
    "climate_mode_unavailable": (set(), "设备未声明可写空调模式"),
    "climate_fan_mode_unavailable": (set(), "设备未声明可写空调风速"),
    "cover_projection_unavailable": (set(), "无法解析窗帘投影"),
    "fan_projection_unavailable": (set(), "无法解析新风投影"),
    "fan_speed_projection_unavailable": (set(), "无法解析新风风量投影"),
    "fan_mode_projection_unavailable": (set(), "无法解析新风模式投影"),
    "fan_direction_projection_unavailable": (set(), "无法解析新风方向投影"),
    "switch_projection_unavailable": (set(), "无法解析 switch 投影"),
    "select_projection_unavailable": (set(), "无法解析 select 投影"),
    "select_unknown_room_option": (set(), "未知房间选项"),
    "select_unknown_group_option": (set(), "未知灯组选项"),
    "select_unknown_scene_option": (set(), "未知场景选项"),
    "select_unknown_device_option": (set(), "未知设备选项"),
    "select_no_options": (set(), "没有可选择的选项"),
}
# 面向用户的 Home Assistant 异常；ConnectionError 等内置异常只在 config flow 内部映射为错误码。
HA_ERROR_NAMES = {"HomeAssistantError", "ServiceValidationError"}
FILES = ("strings.json", "translations/en.json", "translations/zh-Hans.json")
CATEGORY_KEYS = {
    "light", "switch", "curtain", "climate", "sensor", "cover", "fan",
    "binary_sensor", "event", "number", "select", "button",
}


def _load(name: str) -> dict[str, Any]:
    return json.loads((PACKAGE / name).read_text(encoding="utf-8"))


def _placeholders(text: str) -> set[str]:
    return set(re.findall(r"{([^{}]+)}", text))


@pytest.mark.parametrize("file_name", FILES)
@pytest.mark.parametrize("key", sorted(EXPECTED_ERRORS))
def test_error_key_exists_with_matching_placeholders(file_name: str, key: str) -> None:
    """Every converted error has a message in all three files with its placeholders."""
    names, chinese = EXPECTED_ERRORS[key]
    message = _load(file_name)["exceptions"][key]["message"]

    assert _placeholders(message) == names
    if file_name.endswith("zh-Hans.json"):
        assert CJK.search(message)
        if chinese is not None:
            assert message == chinese
    else:
        assert not CJK.search(message)


def test_exceptions_section_has_no_unexpected_keys() -> None:
    """The exceptions section holds exactly the converted errors."""
    for file_name in FILES:
        assert set(_load(file_name)["exceptions"]) == set(EXPECTED_ERRORS)


@pytest.mark.asyncio
async def test_unsupported_climate_fan_mode_raises_translated_error(
    mock_coordinator,
) -> None:
    """An unsupported fan mode reports a translated error and sends nothing."""
    mock_coordinator.get_device.return_value = _climate_payload()
    climate = YeelightProClimate(mock_coordinator, "12345")

    with pytest.raises(HomeAssistantError) as exc_info:
        await climate.async_set_fan_mode("not-a-fan-mode")

    assert exc_info.value.translation_domain == "yeelight_pro"
    assert exc_info.value.translation_key == "climate_fan_mode_unavailable"
    assert not exc_info.value.translation_placeholders
    mock_coordinator.async_control_device.assert_not_awaited()


def test_raise_service_error_carries_action_and_summary_placeholders() -> None:
    """Service failures keep the action and a sanitized summary as placeholders."""
    with pytest.raises(HomeAssistantError) as exc_info:
        raise_service_error("fan.turn_on", ValueError("secret"))

    assert exc_info.value.translation_domain == "yeelight_pro"
    assert exc_info.value.translation_key == "service_failed"
    assert set(exc_info.value.translation_placeholders or {}) == {"action", "summary"}
    assert (exc_info.value.translation_placeholders or {})["action"] == "fan.turn_on"


def _cjk_module_constants(tree: ast.Module) -> set[str]:
    names: set[str] = set()
    for node in tree.body:
        if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant):
            if isinstance(node.value.value, str) and CJK.search(node.value.value):
                names.update(t.id for t in node.targets if isinstance(t, ast.Name))
    return names


def test_no_runtime_error_carries_a_chinese_literal() -> None:
    """Raised HomeAssistantError subclasses never take a Chinese message."""
    offenders: list[str] = []
    for path in sorted(PACKAGE.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        cjk_names = _cjk_module_constants(tree)
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call)):
                continue
            func = node.exc.func
            name = func.id if isinstance(func, ast.Name) else getattr(func, "attr", "")
            if name not in HA_ERROR_NAMES:
                continue
            for arg in ast.walk(node.exc):
                is_literal = isinstance(arg, ast.Constant) and isinstance(
                    arg.value, str
                ) and CJK.search(arg.value)
                if is_literal or (isinstance(arg, ast.Name) and arg.id in cjk_names):
                    offenders.append(f"{path.name}:{node.lineno}")
    assert offenders == []


@pytest.mark.parametrize("file_name", FILES)
def test_device_filter_category_selector_translates_known_categories(
    file_name: str,
) -> None:
    """Category choices are labelled through selector translations."""
    options = _load(file_name)["selector"]["device_filter_category"]["options"]

    assert set(options) == CATEGORY_KEYS
    assert bool(CJK.search("".join(options.values()))) is file_name.endswith(
        "zh-Hans.json"
    )


def test_category_filter_choices_keep_values_and_use_translation_key() -> None:
    """Category labels are the raw values; the selector translates them."""
    devices = [{"device_id": "1", "category": "light"}]
    choices = filter_dimension_choices(devices, "categories")
    assert choices == [("light", "light")]

    schema = filter_dimension_schema(choices, dimension="categories")
    field = next(iter(schema.schema.values()))
    assert field.config["translation_key"] == "device_filter_category"


def test_room_filter_choices_stay_user_data() -> None:
    """Room choices come from user data and get no selector translation."""
    devices = [{"device_id": "1", "roomId": "r1", "roomName": "客厅"}]
    choices = filter_dimension_choices(devices, "rooms")
    assert choices == [("r1", "客厅 (r1)")]

    field = next(iter(filter_dimension_schema(choices, dimension="rooms").schema.values()))
    assert "translation_key" not in field.config
