"""Tests of the WebSocket commands of the card."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.tabula.runtime import DatasetRuntime

from .conftest import make_entry, setup_entry


# Send a command and return its result
async def command(client, message: dict) -> dict:
    await client.send_json_auto_id(message)
    return await client.receive_json()


async def test_read_commands(
    hass: HomeAssistant, runtime: DatasetRuntime, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    result = await command(client, {"type": "tabula/list_datasets"})
    assert result["result"] == [{"entry_id": runtime.entry_id, "name": "Feeder"}]
    result = await command(
        client, {"type": "tabula/get_schema", "entry_id": runtime.entry_id}
    )
    assert result["result"]["name"] == "Feeder"
    assert [field["key"] for field in result["result"]["fields"]][:2] == [
        "start",
        "quantity",
    ]
    result = await command(client, {"type": "tabula/get_schema", "entry_id": "nope"})
    assert result["error"]["code"] == "not_found"


async def test_write_commands(
    hass: HomeAssistant, runtime: DatasetRuntime, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    entry = {"entry_id": runtime.entry_id}
    result = await command(
        client,
        {
            "type": "tabula/add_record",
            **entry,
            "name": "Lunch",
            "values": {"start": "12:00"},
        },
    )
    record_id = result["result"]["record_id"]
    assert result["result"]["errors"] == {}
    assert runtime.values(record_id)["start"] == "12:00:00"
    result = await command(
        client,
        {"type": "tabula/add_record", **entry, "name": "", "values": {"quantity": 900}},
    )
    assert result["result"]["errors"] == {"name": "required", "quantity": "above_max"}
    result = await command(
        client,
        {
            "type": "tabula/update_record",
            **entry,
            "record_id": record_id,
            "name": "Brunch",
            "values": {"quantity": 10},
        },
    )
    assert result["result"] == {"errors": {}}
    await hass.async_block_till_done()
    assert runtime.record_name(record_id) == "Brunch"
    assert runtime.values(record_id)["quantity"] == 10
    result = await command(
        client,
        {"type": "tabula/update_record", **entry, "record_id": record_id, "name": " "},
    )
    assert result["result"]["errors"] == {"name": "required"}
    result = await command(
        client,
        {
            "type": "tabula/update_record",
            **entry,
            "record_id": record_id,
            "values": {"day": "x"},
        },
    )
    assert result["result"]["errors"] == {"day": "invalid_date"}
    result = await command(
        client,
        {
            "type": "tabula/reorder_records",
            **entry,
            "order": [record_id, "id_dinner", "id_breakfast"],
        },
    )
    assert result["success"]
    assert runtime.order[0] == record_id
    result = await command(
        client, {"type": "tabula/reorder_records", **entry, "order": []}
    )
    assert result["result"]["errors"] == {"order": "invalid_order"}
    result = await command(
        client, {"type": "tabula/delete_record", **entry, "record_id": record_id}
    )
    assert result["success"]
    result = await command(
        client, {"type": "tabula/delete_record", **entry, "record_id": record_id}
    )
    assert result["error"]["code"] == "not_found"


async def test_admin_only(hass: HomeAssistant, hass_ws_client, hass_admin_user) -> None:
    runtime = await setup_entry(hass, make_entry(records=["Bowl"], admin_only=True))
    hass_admin_user.groups = []
    client = await hass_ws_client(hass)
    result = await command(
        client,
        {
            "type": "tabula/delete_record",
            "entry_id": runtime.entry_id,
            "record_id": "id_bowl",
        },
    )
    assert result["error"]["code"] == "unauthorized"
    await client.send_json_auto_id(
        {"type": "tabula/subscribe_records", "entry_id": runtime.entry_id}
    )
    assert (await client.receive_json())["success"]
    event = (await client.receive_json())["event"]
    assert event["dataset"]["can_edit"] is False


async def test_subscribe(
    hass: HomeAssistant, runtime: DatasetRuntime, hass_ws_client
) -> None:
    client = await hass_ws_client(hass)
    await client.send_json_auto_id(
        {"type": "tabula/subscribe_records", "entry_id": "nope"}
    )
    assert (await client.receive_json())["error"]["code"] == "not_found"
    await client.send_json_auto_id(
        {"type": "tabula/subscribe_records", "entry_id": runtime.entry_id}
    )
    subscription = (await client.receive_json())["id"]
    event = (await client.receive_json())["event"]
    assert event["type"] == "snapshot"
    assert event["dataset"]["can_edit"] is True
    assert [record["name"] for record in event["dataset"]["records"]] == [
        "Breakfast",
        "Dinner",
    ]
    runtime.async_set_values("id_dinner", {"quantity": 12})
    event = (await client.receive_json())["event"]
    assert event["type"] == "updated"
    assert event["event"]["record_id"] == "id_dinner"
    assert event["dataset"]["records"][1]["values"]["quantity"] == 12
    runtime.async_reorder(["id_dinner", "id_breakfast"])
    assert (await client.receive_json())["event"]["type"] == "reordered"
    await hass.config_entries.async_reload(runtime.entry_id)
    await hass.async_block_till_done()
    assert (await client.receive_json())["event"]["type"] == "unavailable"
    event = (await client.receive_json())["event"]
    assert event["type"] == "schema_changed"
    runtime.entry.runtime_data.async_set_values("id_dinner", {"quantity": 13})
    assert (await client.receive_json())["event"]["type"] == "updated"
    other = await setup_entry(hass, make_entry(title="Other", records=["Bowl"]))
    other.async_set_values("id_bowl", {"quantity": 1})
    result = await command(
        client, {"type": "unsubscribe_events", "subscription": subscription}
    )
    assert result["success"]
    runtime.entry.runtime_data.async_set_values("id_dinner", {"quantity": 14})
    await hass.async_block_till_done()
