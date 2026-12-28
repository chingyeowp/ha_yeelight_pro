"""Start a cloud entry from its gateway when the cloud is unavailable.

A cloud or private entry needs the cloud to start: without it, setup raises
``ConfigEntryNotReady`` and nothing loads, even with a gateway on the LAN.
When the user has turned local gateway control on, the entry starts from the
gateway topology instead, and a background check reloads it once the cloud is
ready again. A sign-in the cloud refuses starts the entry the same way and
asks the user to sign in again.
"""

from __future__ import annotations

import asyncio
from enum import Enum, auto
import logging
from typing import Any

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady

from .core.exceptions import AuthenticationError, is_cloud_unavailable, safe_error_summary
from .core.lan_control import lan_runtime_connected
from .core.update_errors import CloudUnavailableUpdate
from .lan_runtime import LanGatewayRuntime
from .lan_runtime_start import async_start_lan_runtime, lan_runtime_options
from .oauth_refresh import async_refresh_entry_token

_LOGGER = logging.getLogger(__name__)

CLOUD_RECOVERY_POLL_SECONDS = 60.0
_SIGN_IN_REFUSED = "Yeelight Pro authentication failed"


class CloudStart(Enum):
    """What the cloud answered when an entry asked to start from it."""

    READY = auto()
    UNAVAILABLE = auto()
    SIGN_IN_REFUSED = auto()


def lan_fallback_configured(entry: ConfigEntry) -> bool:
    """Return whether the user explicitly opted in to LAN gateway control."""
    enabled, _host, _port = lan_runtime_options(entry)
    return enabled


async def _async_check_cloud(hass: HomeAssistant, entry: ConfigEntry, client: Any) -> None:
    """Raise unless the cloud accepts the sign-in, refreshed when it is due."""
    await async_refresh_entry_token(hass, entry, client)
    await client.check_health()


async def async_cloud_accepts_entry(
    hass: HomeAssistant, entry: ConfigEntry, client: Any
) -> CloudStart:
    """Return whether the entry starts from the cloud, or why it starts from its gateway.

    Raise when the cloud does not accept the entry and the user has no gateway to use.
    """
    try:
        await _async_check_cloud(hass, entry, client)
    except AuthenticationError:
        if not lan_fallback_configured(entry):
            raise ConfigEntryAuthFailed(_SIGN_IN_REFUSED) from None
        return CloudStart.SIGN_IN_REFUSED
    except Exception as err:
        if not is_cloud_unavailable(err):
            raise
        if not lan_fallback_configured(entry):
            raise ConfigEntryNotReady(
                f"Connection failed: {safe_error_summary(err)}"
            ) from None
        return CloudStart.UNAVAILABLE
    return CloudStart.READY


async def async_first_refresh_from_cloud(entry: ConfigEntry, coordinator: Any) -> CloudStart:
    """Fetch the home, or return why the entry must start from its gateway."""
    try:
        await coordinator.async_config_entry_first_refresh()
    except ConfigEntryAuthFailed:
        if not lan_fallback_configured(entry):
            raise
        return CloudStart.SIGN_IN_REFUSED
    except ConfigEntryNotReady as err:
        # Home Assistant raises its own error and keeps the update error as the cause.
        if isinstance(err.__cause__, CloudUnavailableUpdate) and lan_fallback_configured(entry):
            return CloudStart.UNAVAILABLE
        raise
    return CloudStart.READY


def mark_coordinator_lan_only(coordinator: Any) -> None:
    """Stop the coordinator from polling the cloud while it is unreachable.

    ``client=None`` is the contract the LAN-only entry already uses: the
    coordinator returns its LAN-populated devices instead of hitting the API
    every scan interval and logging a coordinator error each time. The cloud
    client stays reachable through ``runtime_data`` for the recovery check.

    The polling timer stops too: gateway pushes drive the state and the
    recovery check reloads the entry, so a timer tick would only make every
    entity recalculate its unchanged state.
    """
    coordinator.cloud_degraded = True
    coordinator.client = None
    coordinator.update_interval = None
    coordinator.last_update_success = True
    coordinator.last_exception = None


async def async_start_degraded_gateway(
    entry: ConfigEntry, coordinator: Any, cloud: CloudStart
) -> LanGatewayRuntime:
    """Return a connected gateway that delivered devices.

    Without one, raise what ``cloud`` calls for: a sign-in when the cloud
    refused it, because only the user can fix that; a retry otherwise.
    """
    try:
        runtime = await async_start_lan_runtime(entry, coordinator, wait_for_devices=True)
    except Exception as err:
        raise _no_gateway_error(cloud, f"did not start: {safe_error_summary(err)}") from None
    if runtime is None or not coordinator.devices or not lan_runtime_connected(runtime):
        if runtime is not None:
            await runtime.async_stop()
        raise _no_gateway_error(cloud, "delivered no devices")
    return runtime


def _no_gateway_error(cloud: CloudStart, reason: str) -> Exception:
    if cloud is CloudStart.SIGN_IN_REFUSED:
        return ConfigEntryAuthFailed(_SIGN_IN_REFUSED)
    return ConfigEntryNotReady(f"Yeelight Pro cloud is unavailable and the local gateway {reason}")


async def async_wait_for_cloud_recovery(
    hass: HomeAssistant,
    entry: ConfigEntry,
    client: Any,
    house_id: int,
) -> None:
    """Schedule a reload once the cloud can start the entry.

    The check makes the requests a start makes first, so a reload seldom fails.
    It cannot promise the reload: a start that then fails returns to the
    gateway. The reload runs outside this task, because unloading the entry
    cancels it. No check runs while the user is asked to sign in, so a reload
    cannot close that prompt; the checks go on after the prompt is dismissed.
    """
    while True:
        await asyncio.sleep(CLOUD_RECOVERY_POLL_SECONDS)
        if _sign_in_prompt_open(hass, entry):
            continue
        try:
            await _async_check_cloud(hass, entry, client)
            await client.get_devices(house_id)
            await _async_check_gateway_list(client, house_id)
        except AuthenticationError:
            entry.async_start_reauth(hass)
            continue
        except Exception as err:  # noqa: BLE001 - any failure means still offline
            _LOGGER.debug(
                "Yeelight Pro cloud still unavailable, keeping LAN control: %s",
                safe_error_summary(err),
            )
            continue
        if _sign_in_prompt_open(hass, entry):
            continue
        _LOGGER.info("Yeelight Pro cloud available again; reloading entry")
        hass.config_entries.async_schedule_reload(entry.entry_id)
        return


async def _async_check_gateway_list(client: Any, house_id: int) -> None:
    """Raise only for a refused sign-in: a start goes on without the gateway list."""
    try:
        await client.get_gateways(house_id)
    except AuthenticationError:
        raise
    except Exception as err:  # noqa: BLE001 - the coordinator tolerates the same failures
        _LOGGER.debug("Yeelight Pro gateway list unavailable: %s", safe_error_summary(err))


def _sign_in_prompt_open(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Return whether the user has an unfinished sign-in prompt for this entry."""
    return any(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


__all__ = [
    "CLOUD_RECOVERY_POLL_SECONDS",
    "CloudStart",
    "async_cloud_accepts_entry",
    "async_first_refresh_from_cloud",
    "async_start_degraded_gateway",
    "async_wait_for_cloud_recovery",
    "lan_fallback_configured",
    "mark_coordinator_lan_only",
]
