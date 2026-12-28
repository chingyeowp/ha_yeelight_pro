"""A refused sign-in must not take an entry off the gateway its user turned on."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import AsyncMock

import pytest

from homeassistant.config_entries import SOURCE_REAUTH, ConfigEntryState
from homeassistant.core import HomeAssistant

from custom_components.yeelight_pro.const import DOMAIN
from custom_components.yeelight_pro.core.exceptions import (
    AuthenticationError,
    ConnectionError as CloudUnavailable,
    TokenExpiredError,
)
from custom_components.yeelight_pro.registry_freeze import is_entry_degraded

from .degraded_helpers import (
    FakeGateway,
    fast_background_checks,
    gateway_runtime,
    make_private_entry,
    make_whole_home_client,
    turn_control_on,
    until,
)
from .node_device_helpers import cloud_client

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


@asynccontextmanager
async def _started(
    hass: HomeAssistant, client: AsyncMock, gateway: FakeGateway, *, control: bool = True
) -> AsyncIterator[Any]:
    """Set a Private entry up once and keep its cloud and gateway for the block."""
    entry = make_private_entry(hass)
    if control:
        turn_control_on(hass, entry)
    with cloud_client(client), gateway_runtime(gateway), fast_background_checks():
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry
        if entry.state is ConfigEntryState.LOADED:
            await hass.config_entries.async_unload(entry.entry_id)


def _sign_in_prompts(hass: HomeAssistant, entry: Any) -> list[Any]:
    return list(entry.async_get_active_flows(hass, {SOURCE_REAUTH}))


def _on_gateway(hass: HomeAssistant, entry: Any) -> bool:
    """Return whether the entry is loaded and its gateway is connected."""
    loaded = hass.data[DOMAIN].get(entry.entry_id)
    return (
        entry.state is ConfigEntryState.LOADED
        and loaded is not None
        and is_entry_degraded(hass, entry.entry_id)
        and loaded["lan_runtime"].health.connected
    )


def _refused_once_reloading(gateway: FakeGateway, result: Any) -> Callable[..., Awaitable[Any]]:
    """Answer until the reload has stopped the gateway, then refuse the sign-in."""

    async def request(*_args: Any, **_kwargs: Any) -> Any:
        if gateway.stops:
            raise TokenExpiredError("expired")
        return result

    return request


@pytest.mark.parametrize("request_name", ["check_health", "get_devices", "get_gateways"])
@pytest.mark.parametrize(
    "error", [TokenExpiredError("expired"), AuthenticationError("forbidden")], ids=["401", "403"]
)
async def test_sign_in_refused_at_start_runs_from_the_gateway_and_asks(
    hass: HomeAssistant, request_name: str, error: Exception
) -> None:
    client = make_whole_home_client()
    getattr(client, request_name).side_effect = error

    async with _started(hass, client, FakeGateway()) as entry:
        assert _on_gateway(hass, entry)
        assert len(_sign_in_prompts(hass, entry)) == 1


@pytest.mark.parametrize(
    ("control", "gateway"),
    [(False, FakeGateway()), (True, FakeGateway(nodes=None))],
    ids=["control off", "gateway without devices"],
)
async def test_sign_in_refused_at_start_without_a_gateway_only_asks(
    hass: HomeAssistant, control: bool, gateway: FakeGateway
) -> None:
    """Home Assistant retries a start that is not ready; a sign-in needs the user instead."""
    client = make_whole_home_client()
    client.check_health.side_effect = TokenExpiredError("expired")

    async with _started(hass, client, gateway, control=control) as entry:
        assert entry.state is ConfigEntryState.SETUP_ERROR
        assert len(_sign_in_prompts(hass, entry)) == 1
        assert not gateway.health.connected


async def test_cloud_check_that_meets_a_refused_gateway_list_stays_on_the_gateway(
    hass: HomeAssistant,
) -> None:
    """The check passed without the gateway list, and the reload it started lost the gateway."""
    client, gateway = make_whole_home_client(), FakeGateway()
    client.check_health.side_effect = CloudUnavailable("down")

    async with _started(hass, client, gateway) as entry:
        client.get_gateways.side_effect = TokenExpiredError("expired")
        client.check_health.side_effect = None
        await until(lambda: bool(_sign_in_prompts(hass, entry)))
        await hass.async_block_till_done()

        assert _on_gateway(hass, entry)
        assert len(_sign_in_prompts(hass, entry)) == 1
        assert gateway.stops == 0


@pytest.mark.parametrize("request_name", ["get_devices", "get_gateways"])
async def test_sign_in_refused_during_the_reload_returns_to_the_gateway(
    hass: HomeAssistant, request_name: str
) -> None:
    """No check can promise the reload: the sign-in may expire between the two."""
    client, gateway = make_whole_home_client(), FakeGateway()
    client.check_health.side_effect = CloudUnavailable("down")

    async with _started(hass, client, gateway) as entry:
        request = getattr(client, request_name)
        request.side_effect = _refused_once_reloading(gateway, request.return_value)
        client.check_health.side_effect = None
        await until(lambda: bool(_sign_in_prompts(hass, entry)))
        await hass.async_block_till_done()

        assert _on_gateway(hass, entry)
        assert gateway.starts == 2
        await asyncio.sleep(0.05)
        assert _on_gateway(hass, entry)
        assert (gateway.starts, len(_sign_in_prompts(hass, entry))) == (2, 1)
