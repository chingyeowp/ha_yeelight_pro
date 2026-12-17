"""Build integration localizers for tests without a running Home Assistant."""

from __future__ import annotations

from functools import cache
import json
from pathlib import Path

from custom_components.yeelight_pro.localization import (
    ENGLISH,
    SIMPLIFIED_CHINESE,
    SUPPORTED_LANGUAGES,
    Localizer,
)

_TRANSLATIONS = Path(__file__).resolve().parents[1] / "translations"


@cache
def _common_catalogs() -> dict[str, dict[str, str]]:
    """Read the common section of each shipped translation file once."""
    catalogs: dict[str, dict[str, str]] = {}
    for language in SUPPORTED_LANGUAGES:
        payload = json.loads(
            (_TRANSLATIONS / f"{language}.json").read_text(encoding="utf-8")
        )
        catalogs[language] = dict(payload.get("common", {}))
    return catalogs


def make_localizer(language: str) -> Localizer:
    """Return a localizer that renders the shipped text in ``language``."""
    return Localizer(language=language, catalogs=_common_catalogs())


ENGLISH_LOCALIZER = make_localizer(ENGLISH)
CHINESE_LOCALIZER = make_localizer(SIMPLIFIED_CHINESE)
