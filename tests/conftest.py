"""Shared fixtures for Smart Offset Thermostat tests."""

from __future__ import annotations

import pytest
from homeassistant.components.climate import ClimateEntityFeature
from homeassistant.core import HomeAssistant, ServiceCall

CLIMATE = "climate.heatpump"
ROOM = "sensor.room_temperature"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    """Load custom_components/ in every test."""
    yield


@pytest.fixture
async def sources(hass: HomeAssistant) -> list[ServiceCall]:
    """Provide a physical thermostat and a room sensor as plain states.

    climate.set_temperature / set_hvac_mode are answered like a real device so
    the controller's writes are reflected in the physical state.
    """
    calls: list[ServiceCall] = []
    features = int(
        ClimateEntityFeature.TARGET_TEMPERATURE
        | ClimateEntityFeature.TURN_OFF
        | ClimateEntityFeature.TURN_ON
    )
    attributes = {
        "hvac_modes": ["off", "heat"],
        "min_temp": 5.0,
        "max_temp": 30.0,
        "target_temp_step": 0.5,
        "current_temperature": 19.0,
        "temperature": 20.0,
        "supported_features": features,
        "unit_of_measurement": "°C",
    }
    hass.states.async_set(CLIMATE, "heat", attributes)
    hass.states.async_set(
        ROOM,
        "19.0",
        {"unit_of_measurement": "°C", "device_class": "temperature"},
    )

    async def _set_temperature(call: ServiceCall) -> None:
        calls.append(call)
        state = hass.states.get(CLIMATE)
        attrs = dict(state.attributes)
        if "temperature" in call.data:
            attrs["temperature"] = float(call.data["temperature"])
        hass.states.async_set(CLIMATE, call.data.get("hvac_mode", state.state), attrs)

    async def _set_hvac_mode(call: ServiceCall) -> None:
        calls.append(call)
        state = hass.states.get(CLIMATE)
        hass.states.async_set(CLIMATE, call.data["hvac_mode"], state.attributes)

    hass.services.async_register("climate", "set_temperature", _set_temperature)
    hass.services.async_register("climate", "set_hvac_mode", _set_hvac_mode)
    for service in ("turn_on", "turn_off"):
        hass.services.async_register("climate", service, calls.append)
    return calls
