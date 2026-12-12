"""Base entities of the records and their fields."""

from __future__ import annotations

from collections.abc import Callable
from functools import cache
from typing import Any

from homeassistant.core import callback
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import slugify

from .const import CONF_NO_HISTORY, DOMAIN
from .models import FieldDef, ValuesError
from .runtime import DatasetRuntime, Event, TabulaConfigEntry

type EntityFactory = Callable[[DatasetRuntime, str, FieldDef | None], Entity]


# Return the unique ID of a record entity, or of the entity of one of its fields
def record_unique_id(entry_id: str, record_id: str, key: str | None = None) -> str:
    return f"{entry_id}_{record_id}" + (f"_{key}" if key else "")


class TabulaEntity(Entity):
    """Entity that shows a field of a record, or the whole record."""

    _attr_should_poll = False
    _attr_has_entity_name = True
    entity_domain: str

    def __init__(
        self, runtime: DatasetRuntime, record_id: str, field: FieldDef | None
    ) -> None:
        self.runtime = runtime
        self.record_id = record_id
        self.field_def = field
        self.is_record = field is None or field.is_primary
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, record_id)},
            name=runtime.record_name(record_id),
            entry_type=DeviceEntryType.SERVICE,
            model=runtime.name,
        )
        object_id = runtime.object_ids.get(record_id) or slugify(
            f"{runtime.name}_{runtime.record_name(record_id)}"
        )
        if self.is_record:
            self._attr_name = None
            self._attr_unique_id = record_unique_id(runtime.entry_id, record_id)
        else:
            assert field is not None
            self._attr_name = field.label
            self._attr_unique_id = record_unique_id(
                runtime.entry_id, record_id, field.key
            )
            object_id = f"{object_id}_{field.key}"
        self.entity_id = f"{self.entity_domain}.{object_id}"

    @property
    def value(self) -> Any:
        """Return the stored value of the field."""
        assert self.field_def is not None
        return self.runtime.values(self.record_id).get(self.field_def.key)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        """Return the whole record on the record entity."""
        if not self.is_record:
            return None
        return {
            "dataset": self.runtime.name,
            "dataset_id": self.runtime.entry_id,
            "record_id": self.record_id,
            "position": self.runtime.position(self.record_id),
            "enabled": self.runtime.is_enabled(self.record_id),
            "values": self.runtime.values(self.record_id),
        }

    async def async_added_to_hass(self) -> None:
        """Follow the changes of the record."""
        self.async_on_remove(self.runtime.async_listen(self._handle_event))

    # Write the state again when the record changes
    @callback
    def _handle_event(self, event: Event) -> None:
        mine = event.get("record_id") == self.record_id and event["type"] == "updated"
        if mine or (event["type"] == "reordered" and self.is_record):
            self.async_write_ha_state()

    # Save a new value of the field
    async def _async_write_value(self, value: Any) -> None:
        assert self.field_def is not None
        try:
            self.runtime.async_set_values(self.record_id, {self.field_def.key: value})
        except ValuesError as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="invalid_value",
                translation_placeholders={
                    "field": self.field_def.label,
                    "error": next(iter(err.errors.values())),
                },
            ) from err


# Return a copy of a record entity class that keeps the values out of the history
@cache
def without_history[T: type[Entity]](cls: T) -> T:
    return type(
        f"{cls.__name__}WithoutHistory",
        (cls,),
        {"_unrecorded_attributes": frozenset({"position", "values"})},
    )


# Add the entities of a platform for every record, now and when records are added
@callback
def async_setup_records(
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
    platform: str,
    entity_class: type[TabulaEntity],
) -> None:
    runtime = entry.runtime_data
    record_class = (
        without_history(entity_class)
        if entry.options.get(CONF_NO_HISTORY)
        else entity_class
    )

    exposed = [
        field
        for field in runtime.fields
        if field.expose_as_entity
        and not field.is_primary
        and field.platform == platform
    ]

    # Build the entities of a record
    def build(record_id: str) -> list[Entity]:
        entities: list[Entity] = [
            entity_class(runtime, record_id, field) for field in exposed
        ]
        if runtime.record_platform == platform:
            entities.insert(0, record_class(runtime, record_id, runtime.primary))
        return entities

    for record_id in runtime.order:
        if entities := build(record_id):
            async_add_entities(entities, config_subentry_id=record_id)

    # Add the entities of a new record
    @callback
    def on_event(event: Event) -> None:
        if event["type"] == "added" and (entities := build(event["record_id"])):
            async_add_entities(entities, config_subentry_id=event["record_id"])

    entry.async_on_unload(runtime.async_listen(on_event))
