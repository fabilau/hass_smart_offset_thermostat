# v2.0.8

This update fixes setup failures caused by other integrations and makes manual temperature changes temporary.

Adding a thermostat no longer fails with "500 Internal Server Error" when another integration, such as Met.no, left a malformed device identifier in the device registry (#20).

Changing the temperature of the virtual thermostat no longer overwrites the stored target of the active preset. The new temperature applies temporarily to the active preset until a preset is selected again; selecting a preset restores its configured temperature. Adopted manual changes on the physical thermostat behave the same way. Preset temperatures are changed permanently only in the integration options.

The temporary target survives a Home Assistant restart. The virtual thermostat shows the configured preset value as `preset_target` and the temporary value as `target_override`.

The integration is prepared for upcoming Home Assistant releases and no longer logs deprecation warnings on Home Assistant 2026.12 for the climate temperature properties or the device registry. Recovering a room after its config entry was lost keeps working on Home Assistant 2026.12 and newer.
