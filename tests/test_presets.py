"""A manual target change is temporary and never rewrites a preset."""

from __future__ import annotations

import logging

import pytest
from homeassistant.core import HomeAssistant

from .helpers import (
    async_create_entry,
    async_options,
    climate_entity_id,
    stored_presets,
)


async def _set_preset(hass: HomeAssistant, entity_id: str, preset: str) -> None:
    await hass.services.async_call(
        "climate", "set_preset_mode", {"entity_id": entity_id, "preset_mode": preset}, blocking=True
    )
    await hass.async_block_till_done()


async def _set_temperature(hass: HomeAssistant, entity_id: str, value: float) -> None:
    await hass.services.async_call(
        "climate", "set_temperature", {"entity_id": entity_id, "temperature": value}, blocking=True
    )
    await hass.async_block_till_done()


def _target(hass: HomeAssistant, entity_id: str) -> float:
    return float(hass.states.get(entity_id).attributes["temperature"])


async def test_manual_target_is_temporary(hass: HomeAssistant, sources) -> None:
    """Comfort 22 / away: +2 in away must not persist into any preset."""
    entry = await async_create_entry(hass)
    await async_options(
        hass,
        entry,
        [
            {"next_step_id": "presets"},
            {"next_step_id": "preset_new"},
            {"preset_id": "komfort", "room_target": 22.0, "hvac_mode": "heat"},
        ],
    )
    cid = climate_entity_id(hass, entry)
    before = stored_presets(entry)
    assert before["komfort"] == 22.0
    away = before["away"]

    await _set_preset(hass, cid, "away")
    assert _target(hass, cid) == away
    await _set_temperature(hass, cid, away + 2)
    assert stored_presets(entry) == before

    state = hass.states.get(cid)
    assert state.attributes["preset_mode"] == "away"
    assert _target(hass, cid) == away + 2
    assert state.attributes["preset_target"] == away
    assert state.attributes["target_override"] == away + 2

    await _set_preset(hass, cid, "komfort")
    assert _target(hass, cid) == 22.0
    await _set_temperature(hass, cid, 24.0)
    assert _target(hass, cid) == 24.0
    assert stored_presets(entry) == before

    # Selecting a preset again restores its stored value.
    await _set_preset(hass, cid, "away")
    assert _target(hass, cid) == away
    await _set_preset(hass, cid, "komfort")
    assert _target(hass, cid) == 22.0
    assert hass.states.get(cid).attributes["target_override"] is None
    assert stored_presets(entry) == before


async def test_options_edit_replaces_override(hass: HomeAssistant, sources) -> None:
    """Editing the active preset in the options supersedes a temporary target."""
    entry = await async_create_entry(hass)
    await async_options(
        hass,
        entry,
        [
            {"next_step_id": "presets"},
            {"next_step_id": "preset_new"},
            {"preset_id": "komfort", "room_target": 22.0, "hvac_mode": "heat"},
        ],
    )
    cid = climate_entity_id(hass, entry)
    await _set_preset(hass, cid, "komfort")
    await _set_temperature(hass, cid, 25.0)
    assert _target(hass, cid) == 25.0
    assert stored_presets(entry)["komfort"] == 22.0

    await async_options(
        hass,
        entry,
        [
            {"next_step_id": "presets"},
            {"next_step_id": "preset_select"},
            {"preset_id": "komfort"},
            {"preset_id": "komfort", "room_target": 22.5, "pause": False, "hvac_mode": "heat"},
        ],
    )
    await hass.async_block_till_done()
    assert stored_presets(entry)["komfort"] == 22.5
    assert _target(hass, cid) == 22.5
    assert hass.states.get(cid).attributes["target_override"] is None


async def test_no_deprecation_warnings(
    hass: HomeAssistant, sources, caplog: pytest.LogCaptureFixture
) -> None:
    """Setup, flows and climate state must not use deprecated HA APIs."""
    caplog.set_level(logging.WARNING)
    entry = await async_create_entry(hass)
    cid = climate_entity_id(hass, entry)
    await _set_temperature(hass, cid, 21.5)
    # Opening the setup flow again scans the registries for recoverable rooms.
    result = await hass.config_entries.flow.async_init(
        "smart_offset_thermostat", context={"source": "user"}
    )
    hass.config_entries.flow.async_abort(result["flow_id"])
    state = hass.states.get(cid)
    assert state.attributes["current_temperature"] == 19.0
    assert state.attributes["temperature"] == 21.5
    offending = [
        record.getMessage()
        for record in caplog.records
        if "deprecated" in record.getMessage().lower()
        and "smart_offset_thermostat" in record.getMessage()
    ]
    assert not offending, offending
