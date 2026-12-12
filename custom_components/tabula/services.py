"""Actions of the integration."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
    callback,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
import voluptuous as vol

from .const import DOMAIN
from .models import ValuesError
from .runtime import DatasetRuntime, UnknownRecord, get_runtime

ATTR_ENTRY = "config_entry_id"
ATTR_RECORD = "record_id"
ATTR_RECORDS = "record_ids"
ATTR_VALUES = "values"
ATTR_NAME = "name"
ATTR_ORDER = "order"
ATTR_ONLY_ENABLED = "only_enabled"

ENTRY_SCHEMA = {vol.Required(ATTR_ENTRY): cv.string}
RECORD_SCHEMA = {**ENTRY_SCHEMA, vol.Required(ATTR_RECORD): cv.string}


# Return the runtime of the dataset named by an action
def runtime_for(hass: HomeAssistant, call: ServiceCall) -> DatasetRuntime:
    if (runtime := get_runtime(hass, call.data[ATTR_ENTRY])) is None:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="dataset_not_found",
            translation_placeholders={"dataset": call.data[ATTR_ENTRY]},
        )
    return runtime


# Run a change and turn its errors into messages for the user
def apply(action: Callable[[], Any], record_id: str | None = None) -> Any:
    try:
        return action()
    except UnknownRecord as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="record_not_found",
            translation_placeholders={"record": str(record_id)},
        ) from err
    except ValuesError as err:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="invalid_values",
            translation_placeholders={"errors": str(err)},
        ) from err


# Register the actions
@callback
def async_setup_services(hass: HomeAssistant) -> None:

    # Return the records of a dataset
    def get_items(call: ServiceCall) -> ServiceResponse:
        runtime = runtime_for(hass, call)
        items = runtime.items(call.data[ATTR_ONLY_ENABLED], call.data.get(ATTR_RECORDS))
        return {"dataset": runtime.name, "items": items}

    # Change values of a record
    def set_values(call: ServiceCall) -> None:
        runtime = runtime_for(hass, call)
        record_id = call.data[ATTR_RECORD]
        apply(
            lambda: runtime.async_set_values(record_id, call.data[ATTR_VALUES]),
            record_id,
        )

    # Add a record
    def add_record(call: ServiceCall) -> ServiceResponse:
        runtime = runtime_for(hass, call)
        values = call.data[ATTR_VALUES]
        record_id = apply(
            lambda: runtime.async_add_record(call.data[ATTR_NAME], values)
        )
        return {ATTR_RECORD: record_id}

    # Remove a record
    def remove_record(call: ServiceCall) -> None:
        runtime = runtime_for(hass, call)
        record_id = call.data[ATTR_RECORD]
        apply(lambda: runtime.async_remove_record(record_id), record_id)

    # Change the order of the records
    def reorder_records(call: ServiceCall) -> None:
        runtime = runtime_for(hass, call)
        apply(lambda: runtime.async_reorder(call.data[ATTR_ORDER]))

    hass.services.async_register(
        DOMAIN,
        "get_items",
        callback(get_items),
        vol.Schema(
            {
                **ENTRY_SCHEMA,
                vol.Optional(ATTR_ONLY_ENABLED, default=False): cv.boolean,
                vol.Optional(ATTR_RECORDS): vol.All(cv.ensure_list, [cv.string]),
            }
        ),
        supports_response=SupportsResponse.ONLY,
    )
    hass.services.async_register(
        DOMAIN,
        "set_values",
        callback(set_values),
        vol.Schema({**RECORD_SCHEMA, vol.Required(ATTR_VALUES): dict}),
    )
    hass.services.async_register(
        DOMAIN,
        "add_record",
        callback(add_record),
        vol.Schema(
            {
                **ENTRY_SCHEMA,
                vol.Required(ATTR_NAME): cv.string,
                vol.Optional(ATTR_VALUES, default={}): dict,
            }
        ),
        supports_response=SupportsResponse.OPTIONAL,
    )
    hass.services.async_register(
        DOMAIN, "remove_record", callback(remove_record), vol.Schema(RECORD_SCHEMA)
    )
    hass.services.async_register(
        DOMAIN,
        "reorder_records",
        callback(reorder_records),
        vol.Schema(
            {
                **ENTRY_SCHEMA,
                vol.Required(ATTR_ORDER): vol.All(cv.ensure_list, [cv.string]),
            }
        ),
    )
