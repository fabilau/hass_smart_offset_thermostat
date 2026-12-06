# v2.0.8

This update fixes a setup error caused by other integrations and makes manual temperature changes temporary instead of overwriting presets.

Adding a thermostat no longer fails with "500 Internal Server Error" when another integration, such as Met.no, left a malformed device entry in Home Assistant (#20). Such foreign entries are now ignored.

Changing the temperature of the virtual thermostat no longer overwrites the stored temperature of the active preset. The new temperature applies temporarily until a preset is selected again; selecting a preset, including the same one, restores its configured temperature. Adopted changes on the physical thermostat behave the same way. Preset temperatures are changed permanently only in the integration options.

The temporary temperature survives a Home Assistant restart. Editing the active preset in the options applies the new preset temperature immediately. The virtual thermostat shows the configured preset value as `preset_target` and the temporary value as `target_override`.

The integration is prepared for upcoming Home Assistant releases and no longer logs deprecation warnings on Home Assistant 2026.12. Restoring a room after its configuration entry was lost keeps working on Home Assistant 2026.12 and newer.

The legacy `boost_active` and `control_paused` sensors now show `True`/`False` instead of translated labels, because their invalid translations were removed. Their states and existing automations are unchanged; the binary sensors for Boost and control pause keep their translated states.

Learned offsets are preserved; this update does not add another automatic reset.
