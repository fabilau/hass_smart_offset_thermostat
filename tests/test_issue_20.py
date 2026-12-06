"""Issue #20: malformed identifiers of other integrations must not break the flow."""

from __future__ import annotations

from types import SimpleNamespace

from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.smart_offset_thermostat.const import DOMAIN
from custom_components.smart_offset_thermostat.recovery import _domain_identities

from .helpers import async_create_entry


def test_domain_identities_skips_malformed_identifiers() -> None:
    device = SimpleNamespace(
        id="d1",
        identifiers={("met",), (DOMAIN, "abc"), ("other", "x"), ("a", "b", "c")},
    )
    assert _domain_identities(device) == {"abc"}


async def test_config_flow_with_malformed_met_device(hass: HomeAssistant, sources) -> None:
    """The setup flow opens and creates an entry next to a ("met",) device."""
    met_entry = MockConfigEntry(domain="met", title="Forecast")
    met_entry.add_to_hass(hass)
    registry = dr.async_get(hass)
    try:
        registry.async_get_or_create(
            config_entry_id=met_entry.entry_id,
            identifiers={("met",)},
            name="Forecast Home",
        )
    except Exception:  # newer HA may validate identifiers strictly
        device = registry.async_get_or_create(
            config_entry_id=met_entry.entry_id,
            identifiers={("met", "placeholder")},
            name="Forecast Home",
        )
        # Emulate a legacy registry row loaded from storage.
        object.__setattr__(
            registry.async_get(device.id), "identifiers", {("met",)}
        )

    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    assert result["type"] in (FlowResultType.FORM, FlowResultType.MENU)
    hass.config_entries.flow.async_abort(result["flow_id"])

    entry = await async_create_entry(hass)
    assert entry.state.name == "LOADED"
