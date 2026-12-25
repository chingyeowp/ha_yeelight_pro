"""Recognise one press that the cloud and the gateway both report."""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from time import monotonic
from typing import Any

from ..const import ATTR_COMPONENT_ID, ATTR_EVENT_TYPE, ATTR_SOURCE_DEVICE_ID
from ..event_support import (
    event_component_index,
    infer_event_component_id,
    is_fallback_component_id,
    normalize_event_type,
)
from .runtime_bridge_nodes import coerce_device_id

# The slower report of a press must arrive within this many seconds.
_SAME_PRESS_SECONDS = 5.0

DeviceLookup = Callable[[int], Mapping[str, Any] | None]


@dataclass(frozen=True, slots=True)
class _Report:
    """What both transports say about a press; None where one does not say."""

    device_id: str
    event_type: str
    index: int | None
    component_id: str | None

    def same_press(self, other: _Report) -> bool:
        """Return whether nothing both reports state tells the presses apart."""
        if (self.device_id, self.event_type) != (other.device_id, other.event_type):
            return False
        if self.index is not None and other.index is not None:
            return self.index == other.index
        return None in (self.component_id, other.component_id) or (
            self.component_id == other.component_id
        )


class EventTransportMatcher:
    """Pass the first report of each press and drop its match from the other transport.

    The transports share no message id. A report therefore cancels at most one
    earlier report, so two quick presses reported twice each stay two presses.
    """

    def __init__(self) -> None:
        """Start with no report waiting for its match."""
        self._unmatched: list[tuple[float, str, _Report]] = []

    def first_reports(
        self,
        transport: str,
        payloads: Iterable[Mapping[str, Any]],
        get_device: DeviceLookup,
    ) -> list[Mapping[str, Any]]:
        """Return the payloads that the other transport has not reported yet."""
        return [
            payload
            for payload in payloads
            if not self._matches_other_transport(transport, _report(payload, get_device))
        ]

    def _matches_other_transport(self, transport: str, report: _Report) -> bool:
        now = monotonic()
        self._unmatched = [
            entry for entry in self._unmatched if now - entry[0] <= _SAME_PRESS_SECONDS
        ]
        for entry in self._unmatched:
            _, reported_by, earlier = entry
            if reported_by != transport and earlier.same_press(report):
                self._unmatched.remove(entry)
                return True
        self._unmatched.append((now, transport, report))
        return False


def _report(payload: Mapping[str, Any], get_device: DeviceLookup) -> _Report:
    device_id = coerce_device_id(payload.get(ATTR_SOURCE_DEVICE_ID))
    device = get_device(device_id) if device_id is not None else None
    component_id = str(infer_event_component_id(payload, device).get(ATTR_COMPONENT_ID, ""))
    event_type = payload.get(ATTR_EVENT_TYPE)
    return _Report(
        device_id=str(payload.get(ATTR_SOURCE_DEVICE_ID)),
        event_type=str(normalize_event_type(event_type) or event_type),
        index=event_component_index(payload),
        component_id=None if is_fallback_component_id(component_id) else component_id,
    )


__all__ = ["EventTransportMatcher"]
