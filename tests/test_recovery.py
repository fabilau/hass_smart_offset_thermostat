"""Registry compatibility helpers and entity-only tombstone recovery."""

from __future__ import annotations

from types import SimpleNamespace

from custom_components.smart_offset_thermostat.const import DOMAIN
from custom_components.smart_offset_thermostat.recovery import (
    RegistryRecoveryError,
    adopt_orphaned_registry_group,
    find_orphaned_registry_groups,
    identity_device_marker,
    registry_deleted_devices,
    registry_devices,
)

LOST = "lost_entry"
NEW = "new_entry"
IDENTITY = "ident123"


def _device(device_id: str, owner: str | None = NEW) -> SimpleNamespace:
    return SimpleNamespace(
        id=device_id,
        identifiers={(DOMAIN, IDENTITY)},
        config_entry_id=owner,
        area_id=None,
        name="Wohnzimmer",
        name_by_user=None,
        disabled_by=None,
    )


class _IteratingView:
    """Shape of DeviceRegistry.devices on Home Assistant 2026.12+."""

    def __init__(self, devices):
        self._devices = devices

    def __iter__(self):
        return iter(self._devices)

    def values(self):  # deprecated there; must not be used
        raise AssertionError("devices.values() used")


def test_registry_devices_modern_view() -> None:
    device = _device("d1")
    registry = SimpleNamespace(devices=_IteratingView([device]))
    assert registry_devices(registry) == [device]


def test_registry_devices_legacy_mapping() -> None:
    device = _device("d1")
    registry = SimpleNamespace(devices={"d1": device})
    assert registry_devices(registry) == [device]


def test_registry_deleted_devices_legacy_attribute() -> None:
    device = _device("d1", LOST)
    registry = SimpleNamespace(deleted_devices={"d1": device})
    assert registry_deleted_devices(registry) == [device]


def test_registry_deleted_devices_modern_property_not_touched() -> None:
    class ModernRegistry:
        @property
        def deleted_devices(self):
            raise AssertionError("deprecated deleted_devices accessed")

    assert registry_deleted_devices(ModernRegistry()) is None


def _deleted_entities() -> list[SimpleNamespace]:
    def entity(suffix: str, domain: str) -> SimpleNamespace:
        return SimpleNamespace(
            id=f"id_{suffix}",
            entity_id=f"{domain}.wohnzimmer_{suffix}",
            domain=domain,
            platform=DOMAIN,
            unique_id=f"{IDENTITY}_{suffix}",
            config_entry_id=LOST,
            config_subentry_id=None,
            orphaned_timestamp=None,
            area_id="wohnzimmer",
            name=None,
            original_name=None,
        )

    return [
        entity("virtual_thermostat", "climate"),
        entity("learned_offset", "sensor"),
    ]


def test_entity_only_tombstone_candidate() -> None:
    groups = find_orphaned_registry_groups(
        [],
        [],
        [],
        deleted_entity_entries=_deleted_entities(),
        deleted_device_entries=None,
        area_names={"wohnzimmer": "Wohnzimmer"},
    )
    assert len(groups) == 1
    group = groups[0]
    assert group.tombstoned
    assert group.registry_identity == IDENTITY
    assert group.device_id == identity_device_marker(IDENTITY)
    assert group.entity_count == 2
    assert "Wohnzimmer" in group.label


def test_entity_only_tombstone_ignored_when_identity_active() -> None:
    groups = find_orphaned_registry_groups(
        [],
        [_device("d1", "someone_else")],
        [],
        deleted_entity_entries=_deleted_entities(),
        deleted_device_entries=None,
    )
    assert groups == []


def test_entity_only_tombstone_ignores_user_deleted_rows() -> None:
    deleted = _deleted_entities()
    for entity in deleted:
        entity.orphaned_timestamp = 1.0
        entity.config_entry_id = None
    groups = find_orphaned_registry_groups(
        [], [], [], deleted_entity_entries=deleted, deleted_device_entries=None
    )
    assert groups == []


class _ModernDeviceRegistry:
    def __init__(self, devices=()):
        self.devices = _IteratingView(list(devices))
        self.cleared: list[tuple] = []

    @property
    def deleted_devices(self):
        raise AssertionError("deprecated deleted_devices accessed")

    def async_get(self, device_id):
        return next((d for d in self.devices if d.id == device_id), None)

    def async_get_device(self, identifiers):
        return next(
            (d for d in self.devices if set(d.identifiers) & set(identifiers)), None
        )

    def async_clear_config_entry(self, config_entry_id, domain=None):
        self.cleared.append((config_entry_id, domain))


def test_adopt_entity_only_tombstone_orphans_lost_device() -> None:
    entity_registry = SimpleNamespace(entities={}, deleted_entities={
        e.id: e for e in _deleted_entities()
    })
    device_registry = _ModernDeviceRegistry()
    group = find_orphaned_registry_groups(
        [], [], [], deleted_entity_entries=_deleted_entities(), deleted_device_entries=None
    )[0]
    result = adopt_orphaned_registry_group(
        entity_registry,
        device_registry,
        source_entry_id=LOST,
        new_entry_id=NEW,
        registry_identity=IDENTITY,
        device_id=group.device_id,
        fingerprint=group.fingerprint,
        configured_entry_ids=[NEW],
        claimed_registry_identities={IDENTITY: NEW},
    )
    assert result.tombstoned and result.entity_count == 2
    assert device_registry.cleared == [(LOST, DOMAIN)]


def test_adopt_entity_only_tombstone_rejects_changed_group() -> None:
    entity_registry = SimpleNamespace(entities={}, deleted_entities={
        e.id: e for e in _deleted_entities()[:1]
    })
    group = find_orphaned_registry_groups(
        [], [], [], deleted_entity_entries=_deleted_entities(), deleted_device_entries=None
    )[0]
    try:
        adopt_orphaned_registry_group(
            entity_registry,
            _ModernDeviceRegistry(),
            source_entry_id=LOST,
            new_entry_id=NEW,
            registry_identity=IDENTITY,
            device_id=group.device_id,
            fingerprint=group.fingerprint,
            configured_entry_ids=[NEW],
        )
    except RegistryRecoveryError as err:
        assert err.reason == "stale_group"
    else:
        raise AssertionError("changed group was adopted")


def test_identity_lookup_uses_async_get_devices_and_detects_conflicts() -> None:
    from custom_components.smart_offset_thermostat.recovery import _identity_device

    class Registry:
        def __init__(self, devices):
            self._devices = devices

        def async_get_devices(self, *, identifiers=None, connections=None, config_entry_id=None):
            return [d for d in self._devices if set(d.identifiers) & set(identifiers)]

        def async_get_device(self, identifiers=None, connections=None):
            raise AssertionError("deprecated async_get_device used")

    assert _identity_device(Registry([]), IDENTITY) is None
    device = _device("d1")
    assert _identity_device(Registry([device]), IDENTITY) is device
    try:
        _identity_device(Registry([device, _device("d2")]), IDENTITY)
    except RegistryRecoveryError as err:
        assert err.reason == "device_conflict"
    else:
        raise AssertionError("ambiguous identity accepted")
