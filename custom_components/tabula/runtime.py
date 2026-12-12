"""Runtime of a dataset: record values, change listeners and time scheduling."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from datetime import datetime, timedelta
from types import MappingProxyType
from typing import Any

from homeassistant.config_entries import ConfigEntry, ConfigSubentry
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers.event import async_track_point_in_utc_time
from homeassistant.util import dt as dt_util
from homeassistant.util.hass_dict import HassKey
from homeassistant.util.ulid import ulid_now

from .const import CONF_FIELDS, DOMAIN, SUBENTRY_TYPE
from .models import (
    FieldDef,
    ValuesError,
    as_time,
    default_value,
    enable_field,
    fit_value,
    parse_fields,
    primary_field,
    record_platform,
    validate_values,
)
from .scheduler import next_occurrence
from .store import DatasetStore, StoredData

type Event = dict[str, Any]
type TabulaConfigEntry = ConfigEntry[DatasetRuntime]

# Loaded datasets by entry ID, for actions, triggers and the card
DATA_RUNTIMES: HassKey[dict[str, DatasetRuntime]] = HassKey(f"{DOMAIN}_runtimes")


class UnknownRecord(KeyError):
    """A record ID that the dataset does not have."""


# Return the loaded runtime of a dataset
@callback
def get_runtime(hass: HomeAssistant, entry_id: str) -> DatasetRuntime | None:
    return hass.data.get(DATA_RUNTIMES, {}).get(entry_id)


# Check the name of a record
def _check_name(name: Any) -> str:
    if not isinstance(name, str) or not name.strip():
        raise ValuesError({"name": "required"})
    return name.strip()


class DatasetRuntime:
    """Values of the records of a dataset, the only source of truth for them."""

    def __init__(
        self, hass: HomeAssistant, entry: TabulaConfigEntry, store: DatasetStore
    ) -> None:
        self.hass = hass
        self.entry = entry
        self.fields: list[FieldDef] = parse_fields(entry.options.get(CONF_FIELDS, []))
        # Copies used to tell changes that need a reload from new records
        self.options = dict(entry.options)
        self.title = entry.title
        self.adjusted = 0
        self.object_ids: dict[str, str] = {}
        self._store = store
        self._data: StoredData = {"order": [], "records": {}}
        self._names: dict[str, str] = {}
        self._pending: dict[str, dict[str, Any]] = {}
        self._listeners: list[Callable[[Event], None]] = []

    @property
    def entry_id(self) -> str:
        """Return the ID of the dataset."""
        return self.entry.entry_id

    @property
    def name(self) -> str:
        """Return the name of the dataset."""
        return self.entry.title

    @property
    def order(self) -> list[str]:
        """Return the record IDs in their order."""
        return list(self._data["order"])

    @property
    def primary(self) -> FieldDef | None:
        """Return the field that gives the record entities their state."""
        return primary_field(self.fields)

    @property
    def enable(self) -> FieldDef | None:
        """Return the field that enables the records."""
        return enable_field(self.fields)

    @property
    def record_platform(self) -> str:
        """Return the platform of the record entities."""
        return record_platform(self.fields)

    @property
    def platforms(self) -> list[str]:
        """Return the platforms that have entities of this dataset."""
        exposed = {item.platform for item in self.fields if item.expose_as_entity}
        return sorted({self.record_platform, "sensor"} | exposed)

    # Return a field by key
    def field(self, key: str) -> FieldDef | None:
        return next((item for item in self.fields if item.key == key), None)

    # Tell whether a record exists
    def has_record(self, record_id: str) -> bool:
        return record_id in self._data["records"]

    # Return the name of a record
    def record_name(self, record_id: str) -> str:
        return self._names.get(record_id, record_id)

    # Return the values of a record
    def values(self, record_id: str) -> dict[str, Any]:
        return dict(self._data["records"].get(record_id, {}))

    # Return the position of a record in the order
    def position(self, record_id: str) -> int | None:
        order = self._data["order"]
        return order.index(record_id) if record_id in order else None

    # Tell whether a record is enabled
    def is_enabled(self, record_id: str) -> bool:
        item = self.enable
        return item is None or bool(
            self._data["records"].get(record_id, {}).get(item.key)
        )

    # Return a record as a dictionary
    def item(self, record_id: str) -> dict[str, Any]:
        return {
            "record_id": record_id,
            "name": self.record_name(record_id),
            "enabled": self.is_enabled(record_id),
            "position": self.position(record_id),
            "values": self.values(record_id),
        }

    # Return the records in their order
    def items(
        self, only_enabled: bool = False, record_ids: list[str] | None = None
    ) -> list[dict[str, Any]]:
        return [
            self.item(record_id)
            for record_id in self._data["order"]
            if (record_ids is None or record_id in record_ids)
            and (not only_enabled or self.is_enabled(record_id))
        ]

    # Return the schema in the form the card uses
    def schema(self) -> list[dict[str, Any]]:
        return [item.as_dict() for item in self.fields]

    # Return the record subentries with their names
    def _subentries(self) -> dict[str, str]:
        return {
            subentry_id: subentry.title
            for subentry_id, subentry in self.entry.subentries.items()
            if subentry.subentry_type == SUBENTRY_TYPE
        }

    # Fit stored values into the schema; missing fields get the fill or the default
    def _fit(
        self, current: Mapping[str, Any] | None, fill: Mapping[str, Any] | None = None
    ) -> tuple[dict[str, Any], bool]:
        result: dict[str, Any] = {}
        changed = False
        for item in self.fields:
            if current is None or item.key not in current:
                if fill and item.key in fill:
                    result[item.key] = fill[item.key]
                else:
                    result[item.key] = default_value(item)
                continue
            result[item.key] = fit_value(item, current[item.key])
            changed = changed or result[item.key] != current[item.key]
        return result, changed

    # Read the stored values and fit them to the records and the schema
    async def async_load(self, fill: Mapping[str, Any] | None = None) -> None:
        self._data = await self._store.async_load()
        records = self._data["records"]
        names = self._subentries()
        order = [key for key in self._data["order"] if key in names]
        order += [key for key in names if key not in order]
        for record_id in [key for key in records if key not in names]:
            records.pop(record_id)
        for record_id in order:
            records[record_id], changed = self._fit(records.get(record_id), fill)
            self.adjusted += changed
        self._data["order"] = order
        self._names = names
        await self._store.async_save(self._data)

    # Save the values and the order soon
    @callback
    def _save(self) -> None:
        self._store.async_delay_save(self._data)

    # Save now and drop the listeners
    async def async_shutdown(self) -> None:
        self._listeners.clear()
        await self._store.async_save(self._data)

    # Listen to the changes of the records
    @callback
    def async_listen(self, listener: Callable[[Event], None]) -> CALLBACK_TYPE:
        self._listeners.append(listener)

        @callback
        def remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return remove

    # Tell the listeners about a change
    @callback
    def _notify(self, event: Event) -> None:
        for listener in self._listeners.copy():
            listener(event)

    # Rename the device of a record
    @callback
    def _rename_device(self, record_id: str, name: str) -> None:
        registry = dr.async_get(self.hass)
        for device in dr.async_entries_for_config_entry(registry, self.entry_id):
            if (DOMAIN, record_id) in device.identifiers:
                registry.async_update_device(device.id, name=name)

    # Follow the records added, renamed or removed through their subentries
    @callback
    def async_sync(self) -> None:
        names = self._subentries()
        records = self._data["records"]
        for record_id in [key for key in self._names if key not in names]:
            self._names.pop(record_id)
            records.pop(record_id, None)
            if record_id in self._data["order"]:
                self._data["order"].remove(record_id)
            self._save()
            self._notify({"type": "removed", "record_id": record_id})
        for record_id, name in names.items():
            if record_id not in self._names:
                unique_id = self.entry.subentries[record_id].unique_id
                if record_id not in records:
                    pending = self._pending.pop(unique_id or "", None)
                    records[record_id] = pending or self._fit(None)[0]
                self._data["order"].append(record_id)
                self._names[record_id] = name
                self._save()
                self._notify({"type": "added", "record_id": record_id})
            elif self._names[record_id] != name:
                self._names[record_id] = name
                self._rename_device(record_id, name)
                self._notify({"type": "updated", "record_id": record_id, "changes": {}})

    # Keep the values of a record about to be created by its subentry flow
    @callback
    def async_stash(self, values: Mapping[str, Any]) -> str:
        unique_id = ulid_now()
        self._pending[unique_id] = validate_values(self.fields, values)
        return unique_id

    # Change some values of a record
    @callback
    def async_set_values(self, record_id: str, values: Mapping[str, Any]) -> None:
        if not self.has_record(record_id):
            raise UnknownRecord(record_id)
        current = self._data["records"][record_id]
        clean = validate_values(self.fields, values, current)
        changes = {
            key: (current.get(key), value)
            for key, value in clean.items()
            if current.get(key) != value
        }
        if not changes:
            return
        self._data["records"][record_id] = clean
        self._save()
        self._notify({"type": "updated", "record_id": record_id, "changes": changes})

    # Add a record and return its ID
    @callback
    def async_add_record(self, name: Any, values: Mapping[str, Any]) -> str:
        errors: dict[str, str] = {}
        try:
            name = _check_name(name)
        except ValuesError as err:
            errors.update(err.errors)
        try:
            clean = validate_values(self.fields, values)
        except ValuesError as err:
            errors.update(err.errors)
        if errors:
            raise ValuesError(errors)
        subentry = ConfigSubentry(
            data=MappingProxyType({}),
            subentry_type=SUBENTRY_TYPE,
            title=name,
            unique_id=ulid_now(),
        )
        self._data["records"][subentry.subentry_id] = clean
        self.hass.config_entries.async_add_subentry(self.entry, subentry)
        self.async_sync()
        return subentry.subentry_id

    # Rename a record or change its values
    @callback
    def async_update_record(
        self,
        record_id: str,
        name: Any = None,
        values: Mapping[str, Any] | None = None,
    ) -> None:
        if not self.has_record(record_id):
            raise UnknownRecord(record_id)
        errors: dict[str, str] = {}
        if name is not None:
            try:
                name = _check_name(name)
            except ValuesError as err:
                errors.update(err.errors)
        if values:
            try:
                validate_values(self.fields, values, self._data["records"][record_id])
            except ValuesError as err:
                errors.update(err.errors)
        if errors:
            raise ValuesError(errors)
        if values:
            self.async_set_values(record_id, values)
        if name is not None and name != self.record_name(record_id):
            self.hass.config_entries.async_update_subentry(
                self.entry, self.entry.subentries[record_id], title=name
            )
            self.async_sync()

    # Remove a record
    @callback
    def async_remove_record(self, record_id: str) -> None:
        if not self.has_record(record_id):
            raise UnknownRecord(record_id)
        self.hass.config_entries.async_remove_subentry(self.entry, record_id)
        self.async_sync()

    # Change the order of the records; the list must hold all of them
    @callback
    def async_reorder(self, order: list[str]) -> None:
        if len(set(order)) != len(order) or set(order) != set(self._data["order"]):
            raise ValuesError({"order": "invalid_order"})
        if order == self._data["order"]:
            return
        self._data["order"] = list(order)
        self._save()
        self._notify({"type": "reordered", "order": list(order)})

    # Call an action every day when the records reach the time in a field
    @callback
    def async_track_time_field(
        self,
        key: str,
        offset: timedelta,
        action: Callable[[str, datetime], None],
    ) -> CALLBACK_TYPE:
        timers: dict[str, CALLBACK_TYPE] = {}

        @callback
        def cancel(record_id: str) -> None:
            if (timer := timers.pop(record_id, None)) is not None:
                timer()

        @callback
        def schedule(record_id: str) -> None:
            cancel(record_id)
            at = as_time(self._data["records"].get(record_id, {}).get(key))
            if at is None:
                return
            moment = next_occurrence(at, offset, dt_util.utcnow())

            @callback
            def fire(_now: datetime) -> None:
                timers.pop(record_id, None)
                schedule(record_id)
                action(record_id, moment)

            timers[record_id] = async_track_point_in_utc_time(self.hass, fire, moment)

        @callback
        def on_event(event: Event) -> None:
            if event["type"] == "added" or (
                event["type"] == "updated" and key in event["changes"]
            ):
                schedule(event["record_id"])
            elif event["type"] == "removed":
                cancel(event["record_id"])

        for record_id in self._data["order"]:
            schedule(record_id)
        unlisten = self.async_listen(on_event)

        @callback
        def remove() -> None:
            unlisten()
            for timer in timers.values():
                timer()
            timers.clear()

        return remove
