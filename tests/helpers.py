"""Helpers to drive the config and options flows like the frontend does."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.smart_offset_thermostat.const import DOMAIN

from .conftest import CLIMATE, ROOM


async def async_create_entry(hass: HomeAssistant, room_target: float = 21.0) -> ConfigEntry:
    """Create one thermostat through the user config flow."""
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    if result["type"] is FlowResultType.MENU:
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {"next_step_id": "setup_new"}
        )
    assert result["type"] is FlowResultType.FORM, result
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"climate_entity": CLIMATE, "room_sensor_entity": ROOM},
    )
    assert result["type"] is FlowResultType.FORM, result
    assert result["step_id"] == "comfort"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"room_target": room_target, "hvac_mode": "heat"}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY, result
    await hass.async_block_till_done()
    return result["result"]


async def async_options(hass: HomeAssistant, entry: ConfigEntry, steps: list[dict[str, Any]]) -> Any:
    """Run an options flow through the given steps and return the last result."""
    result = await hass.config_entries.options.async_init(entry.entry_id)
    for step in steps:
        result = await hass.config_entries.options.async_configure(result["flow_id"], step)
    await hass.async_block_till_done()
    return result


def climate_entity_id(hass: HomeAssistant, entry: ConfigEntry) -> str:
    """Return the virtual climate entity of an entry."""
    from homeassistant.helpers import entity_registry as er

    entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
    return next(e.entity_id for e in entities if e.domain == "climate")


def stored_presets(entry: ConfigEntry) -> dict[str, float]:
    """Return the persisted preset targets."""
    presets = entry.options.get("presets", entry.data.get("presets", []))
    return {preset["id"]: float(preset["target"]) for preset in presets}
