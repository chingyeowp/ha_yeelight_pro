"""Integration localizers for tests without a running Home Assistant."""

from __future__ import annotations

from custom_components.yeelight_pro.localization import ENGLISH, SIMPLIFIED_CHINESE
from scripts.shipped_localizer import shipped_localizer

ENGLISH_LOCALIZER = shipped_localizer(ENGLISH)
CHINESE_LOCALIZER = shipped_localizer(SIMPLIFIED_CHINESE)
