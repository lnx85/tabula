"""Sensors of the records without a primary field, and of the whole dataset."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify

from .const import DOMAIN
from .entity import TabulaEntity, async_setup_records
from .runtime import DatasetRuntime, Event, TabulaConfigEntry


# Set up the sensors
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([TabulaItemsSensor(entry.runtime_data)])
    async_setup_records(entry, async_add_entities, "sensor", TabulaRecordSensor)


class TabulaRecordSensor(TabulaEntity, SensorEntity):
    """Record of a dataset without a primary field: its state is the name."""

    entity_domain = "sensor"

    @property
    def native_value(self) -> str:
        """Return the name of the record."""
        return self.runtime.record_name(self.record_id)


class TabulaItemsSensor(SensorEntity):
    """Number of records of a dataset, with all of them in an attribute."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    _attr_translation_key = "items"
    _attr_state_class = None
    _unrecorded_attributes = frozenset({"items"})

    def __init__(self, runtime: DatasetRuntime) -> None:
        self.runtime = runtime
        self._attr_unique_id = f"{runtime.entry_id}_items"
        self.entity_id = f"sensor.{slugify(runtime.name)}_items"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, runtime.entry_id)},
            name=runtime.name,
            entry_type=DeviceEntryType.SERVICE,
        )

    @property
    def native_value(self) -> int:
        """Return the number of records."""
        return len(self.runtime.order)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return the records in their order."""
        items = self.runtime.items()
        return {
            "dataset_id": self.runtime.entry_id,
            "enabled_count": sum(item["enabled"] for item in items),
            "items": items,
        }

    async def async_added_to_hass(self) -> None:
        """Follow the changes of the records."""
        self.async_on_remove(self.runtime.async_listen(self._handle_event))

    # Write the state again after any change
    @callback
    def _handle_event(self, event: Event) -> None:
        self.async_write_ha_state()
