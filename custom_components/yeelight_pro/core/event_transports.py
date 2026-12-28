"""Recognise one press that the cloud and the gateway both report."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from time import monotonic
from typing import Any

from ..const import ATTR_COMPONENT_ID, ATTR_EVENT_TYPE, ATTR_SOURCE_DEVICE_ID
from ..event_support import (
    event_component_index,
    is_fallback_component_id,
    normalize_event_type,
)

# The slower report of a press must arrive within this many seconds. A wider
# window drops a second press that only the other transport delivered; a
# narrower one fires twice when the slower transport lags. Not measured.
_SAME_PRESS_SECONDS = 2.0


@dataclass(slots=True)
class _Report:
    """What both transports say about a press; None where one does not say."""

    device_id: str
    event_type: str
    index: int | None
    component_id: str | None

    def same_press(self, other: _Report) -> bool:
        """Compare buttons for reports of the same event on the same device.

        A report that names no button matches only another that names none: it
        may be any button, so pairing it with a named one could drop a press.
        """
        if self.index is not None and other.index is not None:
            return self.index == other.index
        if self.component_id is not None or other.component_id is not None:
            return self.component_id == other.component_id
        return self.index is None and other.index is None


class EventTransportMatcher:
    """Pass the first report of each press and drop its match from the other transport.

    The transports share no message id. A report therefore cancels at most one
    earlier report, so two quick presses reported twice each stay two presses.

    Two cases stay wrong, because dropping a real press is worse than firing
    twice. A press that one transport reports with its button and the other
    without fires once for each. Two presses of one button inside the window
    fire once when each transport delivers a different one of them.
    """

    def __init__(self) -> None:
        """Start with no report waiting for its match."""
        self._unmatched: list[tuple[float, str, _Report]] = []

    def is_first_report(self, transport: str, payload: Mapping[str, Any]) -> bool:
        """Match an already resolved report against the other transport's recent presses."""
        report = _report(payload)
        now = monotonic()
        self._unmatched = [
            entry for entry in self._unmatched if now - entry[0] <= _SAME_PRESS_SECONDS
        ]
        for entry in self._unmatched:
            earlier = entry[2]
            if (
                entry[1] != transport
                and (earlier.device_id, earlier.event_type) == (report.device_id, report.event_type)
                and earlier.same_press(report)
            ):
                self._unmatched.remove(entry)
                return False
        self._unmatched.append((now, transport, report))
        return True


def _report(payload: Mapping[str, Any]) -> _Report:
    component_id = str(payload.get(ATTR_COMPONENT_ID) or "")
    event_type = payload.get(ATTR_EVENT_TYPE)
    return _Report(
        device_id=str(payload.get(ATTR_SOURCE_DEVICE_ID)),
        event_type=str(normalize_event_type(event_type) or event_type),
        index=event_component_index(payload),
        component_id=None if not component_id or is_fallback_component_id(component_id) else component_id,
    )


__all__ = ["EventTransportMatcher"]
