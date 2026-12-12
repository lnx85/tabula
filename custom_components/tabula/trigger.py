"""Triggers on the fields of the records of a dataset."""

from __future__ import annotations

from datetime import datetime, timedelta
import logging
from typing import Any, override

from homeassistant.const import CONF_OPTIONS
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.trigger import (
    Trigger,
    TriggerActionRunner,
    TriggerConfig,
    TriggerNotTriggeredReporter,
)
from homeassistant.helpers.typing import ConfigType
import voluptuous as vol

from .const import DOMAIN, SIGNAL_RUNTIME, TYPE_TIME
from .entity import record_unique_id
from .models import FieldDef, FieldValueError, coerce_value
from .runtime import DatasetRuntime, Event, get_runtime

_LOGGER = logging.getLogger(__name__)

CONF_DATASET = "dataset"
CONF_FIELD = "field"
CONF_RECORDS = "records"
CONF_OFFSET = "offset"
CONF_RESPECT_ENABLED = "respect_enabled"
CONF_FROM = "from"
CONF_TO = "to"

BASE_OPTIONS = {
    vol.Required(CONF_DATASET): cv.string,
    vol.Optional(CONF_RECORDS, default=[]): vol.All(cv.ensure_list, [cv.string]),
}


class TabulaTrigger(Trigger):
    """Trigger bound to a dataset, again after each reload."""

    trigger_type: str
    options_schema: vol.Schema

    @classmethod
    @override
    async def async_validate_config(
        cls, hass: HomeAssistant, config: ConfigType
    ) -> ConfigType:
        """Validate the options."""
        return vol.Schema({vol.Required(CONF_OPTIONS): cls.options_schema})(config)

    def __init__(self, hass: HomeAssistant, config: TriggerConfig) -> None:
        """Keep the options."""
        super().__init__(hass, config)
        self.options: dict[str, Any] = dict(config.options or {})
        self.dataset: str = self.options[CONF_DATASET]

    @override
    async def async_attach_runner(
        self,
        run_action: TriggerActionRunner,
        did_not_trigger: TriggerNotTriggeredReporter | None = None,
    ) -> CALLBACK_TYPE:
        """Follow the dataset while it is loaded."""
        unbind: dict[str, CALLBACK_TYPE | None] = {"runtime": None}

        @callback
        def bind(entry_id: str) -> None:
            if entry_id != self.dataset:
                return
            if unbind["runtime"]:
                unbind["runtime"]()
                unbind["runtime"] = None
            if (runtime := get_runtime(self._hass, self.dataset)) is not None:
                unbind["runtime"] = self.async_bind(runtime, run_action)

        unlisten = async_dispatcher_connect(self._hass, SIGNAL_RUNTIME, bind)
        bind(self.dataset)

        @callback
        def remove() -> None:
            unlisten()
            if unbind["runtime"]:
                unbind["runtime"]()

        return remove

    def async_bind(
        self, runtime: DatasetRuntime, run_action: TriggerActionRunner
    ) -> CALLBACK_TYPE | None:
        """Start following a loaded dataset."""
        raise NotImplementedError

    # Return the field of the options, if the dataset has it
    def field(
        self, runtime: DatasetRuntime, kind: str | None = None
    ) -> FieldDef | None:
        field = runtime.field(self.options[CONF_FIELD])
        if field is None or (kind is not None and field.type != kind):
            _LOGGER.warning(
                "Dataset %s has no %s field %s",
                runtime.name,
                kind or "",
                self.options[CONF_FIELD],
            )
            return None
        return field

    # Tell whether the options include a record, by ID or by name
    def wanted(self, runtime: DatasetRuntime, record_id: str) -> bool:
        records = self.options[CONF_RECORDS]
        return not records or bool(
            {record_id, runtime.record_name(record_id)} & set(records)
        )

    # Return the variables of a run
    def payload(
        self, runtime: DatasetRuntime, record_id: str, **extra: Any
    ) -> dict[str, Any]:
        entity_id = er.async_get(self._hass).async_get_entity_id(
            runtime.record_platform,
            DOMAIN,
            record_unique_id(runtime.entry_id, record_id),
        )
        return {
            "type": self.trigger_type,
            "dataset": runtime.entry_id,
            "dataset_name": runtime.name,
            "record_id": record_id,
            "record_name": runtime.record_name(record_id),
            "field": self.options.get(CONF_FIELD),
            "values": runtime.values(record_id),
            "entity_id": entity_id,
            **extra,
        }


class TimeReachedTrigger(TabulaTrigger):
    """Fires when the time of a field is reached, for every record."""

    trigger_type = "time_reached"
    options_schema = vol.Schema(
        {
            **BASE_OPTIONS,
            vol.Required(CONF_FIELD): cv.string,
            vol.Optional(CONF_OFFSET, default=timedelta()): cv.time_period,
            vol.Optional(CONF_RESPECT_ENABLED, default=True): cv.boolean,
        }
    )

    @override
    def async_bind(
        self, runtime: DatasetRuntime, run_action: TriggerActionRunner
    ) -> CALLBACK_TYPE | None:
        """Schedule the times of the records."""
        if (field := self.field(runtime, TYPE_TIME)) is None:
            return None

        @callback
        def fire(record_id: str, moment: datetime) -> None:
            if not self.wanted(runtime, record_id):
                return
            if self.options[CONF_RESPECT_ENABLED] and not runtime.is_enabled(record_id):
                return
            run_action(
                self.payload(runtime, record_id, time=moment.isoformat()),
                f"{runtime.record_name(record_id)} {field.label}",
            )

        return runtime.async_track_time_field(
            field.key, self.options[CONF_OFFSET], fire
        )


class ValueChangedTrigger(TabulaTrigger):
    """Fires when the value of a field changes on a record."""

    trigger_type = "value_changed"
    options_schema = vol.Schema(
        {
            **BASE_OPTIONS,
            vol.Required(CONF_FIELD): cv.string,
            vol.Optional(CONF_FROM): vol.Any(None, str, int, float, bool),
            vol.Optional(CONF_TO): vol.Any(None, str, int, float, bool),
        }
    )

    # Tell whether a value matches an option, compared in its stored form
    def matches(self, field: FieldDef, option: str, value: Any) -> bool:
        if option not in self.options:
            return True
        expected = self.options[option]
        try:
            expected = coerce_value(field, expected)
        except FieldValueError:
            pass
        return expected == value

    @override
    def async_bind(
        self, runtime: DatasetRuntime, run_action: TriggerActionRunner
    ) -> CALLBACK_TYPE | None:
        """Follow the changes of the field."""
        if (field := self.field(runtime)) is None:
            return None

        @callback
        def on_event(event: Event) -> None:
            if event["type"] != "updated" or field.key not in event["changes"]:
                return
            old, new = event["changes"][field.key]
            record_id = event["record_id"]
            if not self.wanted(runtime, record_id):
                return
            if not self.matches(field, CONF_FROM, old) or not self.matches(
                field, CONF_TO, new
            ):
                return
            run_action(
                self.payload(runtime, record_id, **{"from": old, "to": new}),
                f"{runtime.record_name(record_id)} {field.label} changed",
            )

        return runtime.async_listen(on_event)


class RecordEnabledChangedTrigger(TabulaTrigger):
    """Fires when a record is enabled or disabled."""

    trigger_type = "record_enabled_changed"
    options_schema = vol.Schema({**BASE_OPTIONS, vol.Optional(CONF_TO): cv.boolean})

    @override
    def async_bind(
        self, runtime: DatasetRuntime, run_action: TriggerActionRunner
    ) -> CALLBACK_TYPE | None:
        """Follow the changes of the enable field."""
        if (field := runtime.enable) is None:
            _LOGGER.warning("Dataset %s has no enable field", runtime.name)
            return None

        @callback
        def on_event(event: Event) -> None:
            if event["type"] != "updated" or field.key not in event["changes"]:
                return
            old, new = event["changes"][field.key]
            record_id = event["record_id"]
            if not self.wanted(runtime, record_id):
                return
            if CONF_TO in self.options and self.options[CONF_TO] != bool(new):
                return
            run_action(
                self.payload(
                    runtime, record_id, enabled=bool(new), **{"from": old, "to": new}
                ),
                f"{runtime.record_name(record_id)} {'enabled' if new else 'disabled'}",
            )

        return runtime.async_listen(on_event)


TRIGGERS: dict[str, type[Trigger]] = {
    "time_reached": TimeReachedTrigger,
    "value_changed": ValueChangedTrigger,
    "record_enabled_changed": RecordEnabledChangedTrigger,
}


# Return the triggers of the integration
async def async_get_triggers(hass: HomeAssistant) -> dict[str, type[Trigger]]:
    return TRIGGERS
