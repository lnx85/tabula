"""Tests of the actions."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
import pytest

from custom_components.tabula.const import DOMAIN
from custom_components.tabula.runtime import DatasetRuntime
from custom_components.tabula.sensor import TabulaItemsSensor


# Call an action of the integration
async def call(hass: HomeAssistant, service: str, data: dict, response: bool = False):
    return await hass.services.async_call(
        DOMAIN, service, data, blocking=True, return_response=response
    )


async def test_get_items(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    runtime.async_set_values("id_dinner", {"enabled": False})
    result = await call(hass, "get_items", {"config_entry_id": runtime.entry_id}, True)
    assert result["dataset"] == "Feeder"
    assert [item["record_id"] for item in result["items"]] == [
        "id_breakfast",
        "id_dinner",
    ]
    assert result["items"][0] == {
        "record_id": "id_breakfast",
        "name": "Breakfast",
        "enabled": True,
        "position": 0,
        "values": runtime.values("id_breakfast"),
    }
    data = {"config_entry_id": runtime.entry_id, "only_enabled": True}
    result = await call(hass, "get_items", data, True)
    assert [item["record_id"] for item in result["items"]] == ["id_breakfast"]
    data = {"config_entry_id": runtime.entry_id, "record_ids": ["id_dinner"]}
    result = await call(hass, "get_items", data, True)
    assert [item["record_id"] for item in result["items"]] == ["id_dinner"]
    assert "items" in TabulaItemsSensor._unrecorded_attributes


async def test_set_values(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    data = {"config_entry_id": runtime.entry_id, "record_id": "id_dinner"}
    await call(
        hass, "set_values", {**data, "values": {"start": "18:00", "level": "low"}}
    )
    assert runtime.values("id_dinner")["start"] == "18:00:00"
    assert hass.states.get("time.feeder_dinner").state == "18:00:00"
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_values", {**data, "values": {"quantity": -1}})
    assert err.value.translation_key == "invalid_values"
    assert err.value.translation_placeholders == {"errors": "quantity: below_min"}
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "set_values", {**data, "record_id": "nope", "values": {}})
    assert err.value.translation_key == "record_not_found"


async def test_unknown_dataset(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    with pytest.raises(ServiceValidationError) as err:
        await call(hass, "get_items", {"config_entry_id": "nope"}, True)
    assert err.value.translation_key == "dataset_not_found"


async def test_add_remove_and_reorder(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    entry = {"config_entry_id": runtime.entry_id}
    result = await call(
        hass,
        "add_record",
        {**entry, "name": "Lunch", "values": {"start": "12:00"}},
        True,
    )
    record_id = result["record_id"]
    assert runtime.order == ["id_breakfast", "id_dinner", record_id]
    assert runtime.entry.subentries[record_id].title == "Lunch"
    await hass.async_block_till_done()
    assert hass.states.get("time.feeder_lunch").state == "12:00:00"
    assert hass.states.get("number.feeder_lunch_quantity").state == "30"
    order = [record_id, "id_dinner", "id_breakfast"]
    await call(hass, "reorder_records", {**entry, "order": order})
    assert runtime.order == order
    with pytest.raises(ServiceValidationError):
        await call(hass, "reorder_records", {**entry, "order": ["id_dinner"]})
    with pytest.raises(ServiceValidationError):
        await call(hass, "add_record", {**entry, "name": " ", "values": {"start": "x"}})
    await call(hass, "remove_record", {**entry, "record_id": record_id})
    await hass.async_block_till_done()
    assert record_id not in runtime.entry.subentries
    assert hass.states.get("time.feeder_lunch") is None
    with pytest.raises(ServiceValidationError):
        await call(hass, "remove_record", {**entry, "record_id": record_id})
