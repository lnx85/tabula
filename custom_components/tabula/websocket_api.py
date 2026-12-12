"""WebSocket commands used by the card."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components import websocket_api
from homeassistant.core import CALLBACK_TYPE, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_connect
import voluptuous as vol

from .const import CONF_ADMIN_ONLY, DOMAIN, SIGNAL_RUNTIME
from .models import ValuesError
from .runtime import DATA_RUNTIMES, DatasetRuntime, Event, UnknownRecord, get_runtime

ENTRY = {vol.Required("entry_id"): str}
RECORD = {**ENTRY, vol.Required("record_id"): str}


# Register the commands
@callback
def async_setup_websocket_api(hass: HomeAssistant) -> None:
    for command in (
        list_datasets,
        get_schema,
        subscribe_records,
        add_record,
        update_record,
        delete_record,
        reorder_records,
    ):
        websocket_api.async_register_command(hass, command)


# Tell whether the user may change the records of a dataset
def can_edit(
    connection: websocket_api.ActiveConnection, runtime: DatasetRuntime
) -> bool:
    return connection.user.is_admin or not runtime.entry.options.get(CONF_ADMIN_ONLY)


# Return the dataset of a message, or send an error
def find_runtime(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    write: bool = False,
) -> DatasetRuntime | None:
    runtime = get_runtime(hass, msg["entry_id"])
    if runtime is None:
        connection.send_error(msg["id"], "not_found", "Dataset not found")
        return None
    if write and not can_edit(connection, runtime):
        connection.send_error(msg["id"], "unauthorized", "Only administrators can edit")
        return None
    return runtime


# Return everything the card shows about a dataset
def snapshot(
    connection: websocket_api.ActiveConnection, runtime: DatasetRuntime
) -> dict[str, Any]:
    return {
        "entry_id": runtime.entry_id,
        "name": runtime.name,
        "fields": runtime.schema(),
        "records": runtime.items(),
        "can_edit": can_edit(connection, runtime),
    }


# Run a change and send its result, with an error code for each wrong field
def apply(
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
    action: Callable[[], Any],
) -> None:
    try:
        result = action()
    except UnknownRecord:
        connection.send_error(msg["id"], "not_found", "Record not found")
        return
    except ValuesError as err:
        connection.send_result(msg["id"], {"errors": err.errors})
        return
    connection.send_result(msg["id"], {"errors": {}, **(result or {})})


# List the loaded datasets
@websocket_api.websocket_command({vol.Required("type"): f"{DOMAIN}/list_datasets"})
@callback
def list_datasets(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    datasets = [
        {"entry_id": runtime.entry_id, "name": runtime.name}
        for runtime in hass.data.get(DATA_RUNTIMES, {}).values()
    ]
    connection.send_result(msg["id"], sorted(datasets, key=lambda item: item["name"]))


# Return the fields of a dataset
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/get_schema", **ENTRY}
)
@callback
def get_schema(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if runtime := find_runtime(hass, connection, msg):
        connection.send_result(
            msg["id"], {"name": runtime.name, "fields": runtime.schema()}
        )


# Send the dataset now and after every change, until the card unsubscribes
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/subscribe_records", **ENTRY}
)
@callback
def subscribe_records(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    entry_id = msg["entry_id"]
    if (runtime := find_runtime(hass, connection, msg)) is None:
        return
    unlisten: dict[str, CALLBACK_TYPE | None] = {"runtime": None}

    # Send the dataset with the kind of change
    @callback
    def send(event_type: str, event: Event | None = None) -> None:
        current = get_runtime(hass, entry_id)
        data: dict[str, Any] = {"type": event_type, "event": event or {}}
        if current is not None:
            data["dataset"] = snapshot(connection, current)
        connection.send_message(websocket_api.event_message(msg["id"], data))

    # Follow a dataset, again after each reload
    @callback
    def bind(changed_id: str) -> None:
        if changed_id != entry_id:
            return
        if unlisten["runtime"]:
            unlisten["runtime"]()
            unlisten["runtime"] = None
        if (current := get_runtime(hass, entry_id)) is None:
            send("unavailable")
            return
        unlisten["runtime"] = current.async_listen(
            lambda event: send(event["type"], event)
        )
        send("schema_changed")

    unlisten["runtime"] = runtime.async_listen(lambda event: send(event["type"], event))
    unlisten_signal = async_dispatcher_connect(hass, SIGNAL_RUNTIME, bind)

    # Stop following the dataset
    @callback
    def unsubscribe() -> None:
        unlisten_signal()
        if unlisten["runtime"]:
            unlisten["runtime"]()

    connection.subscriptions[msg["id"]] = unsubscribe
    connection.send_result(msg["id"])
    send("snapshot")


# Add a record
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/add_record",
        **ENTRY,
        vol.Required("name"): str,
        vol.Optional("values", default={}): dict,
    }
)
@callback
def add_record(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if runtime := find_runtime(hass, connection, msg, write=True):
        apply(
            connection,
            msg,
            lambda: {"record_id": runtime.async_add_record(msg["name"], msg["values"])},
        )


# Rename a record or change its values
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/update_record",
        **RECORD,
        vol.Optional("name"): str,
        vol.Optional("values", default={}): dict,
    }
)
@callback
def update_record(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if runtime := find_runtime(hass, connection, msg, write=True):
        apply(
            connection,
            msg,
            lambda: runtime.async_update_record(
                msg["record_id"], msg.get("name"), msg["values"]
            ),
        )


# Remove a record
@websocket_api.websocket_command(
    {vol.Required("type"): f"{DOMAIN}/delete_record", **RECORD}
)
@callback
def delete_record(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if runtime := find_runtime(hass, connection, msg, write=True):
        apply(connection, msg, lambda: runtime.async_remove_record(msg["record_id"]))


# Change the order of the records
@websocket_api.websocket_command(
    {
        vol.Required("type"): f"{DOMAIN}/reorder_records",
        **ENTRY,
        vol.Required("order"): [str],
    }
)
@callback
def reorder_records(
    hass: HomeAssistant, connection: websocket_api.ActiveConnection, msg: dict[str, Any]
) -> None:
    if runtime := find_runtime(hass, connection, msg, write=True):
        apply(connection, msg, lambda: runtime.async_reorder(msg["order"]))
