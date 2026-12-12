"""Tests of the record entities and of the entities of the fields."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
import pytest

from custom_components.tabula.const import DOMAIN
from custom_components.tabula.entity import without_history
from custom_components.tabula.number import TabulaNumber
from custom_components.tabula.runtime import DatasetRuntime
from custom_components.tabula.time import TabulaTime

from .conftest import (
    DAY,
    ENABLED,
    LEVEL,
    NOTE,
    QUANTITY,
    START,
    make_entry,
    setup_entry,
)

EXPOSED = [
    {**ENABLED, "required": True, "is_primary": True},
    {**START, "is_primary": False, "expose_as_entity": True},
    QUANTITY,
    {**LEVEL, "expose_as_entity": True},
    {**NOTE, "expose_as_entity": True, "default": "hi"},
    {**DAY, "expose_as_entity": True, "default": "2026-12-24"},
]


@pytest.fixture
async def exposed(hass: HomeAssistant) -> DatasetRuntime:
    return await setup_entry(hass, make_entry(EXPOSED, records=["Bowl"]))


async def test_record_entity(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    state = hass.states.get("time.feeder_breakfast")
    assert state.name == "Breakfast"
    assert state.attributes["dataset"] == "Feeder"
    assert state.attributes["dataset_id"] == runtime.entry_id
    assert state.attributes["record_id"] == "id_breakfast"
    assert state.attributes["position"] == 0
    assert state.attributes["enabled"] is True
    assert state.attributes["values"]["quantity"] == 30
    entity = er.async_get(hass).async_get("time.feeder_breakfast")
    assert entity.unique_id == f"{runtime.entry_id}_id_breakfast"
    assert entity.config_subentry_id == "id_breakfast"
    device = dr.async_get(hass).async_get(entity.device_id)
    assert device.name == "Breakfast"
    assert device.model == "Feeder"
    assert device.entry_type is dr.DeviceEntryType.SERVICE
    field = er.async_get(hass).async_get("number.feeder_breakfast_quantity")
    assert field.device_id == entity.device_id
    assert (
        hass.states.get("number.feeder_breakfast_quantity").name == "Breakfast Quantity"
    )


async def test_values_follow_changes(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    runtime.async_set_values("id_dinner", {"start": "19:30", "quantity": 50})
    await hass.async_block_till_done()
    assert hass.states.get("time.feeder_dinner").state == "19:30:00"
    assert hass.states.get("time.feeder_dinner").attributes["values"]["quantity"] == 50
    assert hass.states.get("number.feeder_dinner_quantity").state == "50"
    runtime.async_reorder(["id_dinner", "id_breakfast"])
    await hass.async_block_till_done()
    assert hass.states.get("time.feeder_dinner").attributes["position"] == 0


async def test_native_time_and_number(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    await hass.services.async_call(
        "time",
        "set_value",
        {"entity_id": "time.feeder_breakfast", "time": "07:45:00"},
        blocking=True,
    )
    await hass.services.async_call(
        "number",
        "set_value",
        {"entity_id": "number.feeder_breakfast_quantity", "value": 120},
        blocking=True,
    )
    assert runtime.values("id_breakfast")["start"] == "07:45:00"
    assert runtime.values("id_breakfast")["quantity"] == 120
    state = hass.states.get("number.feeder_breakfast_quantity")
    assert state.attributes["min"] == 0
    assert state.attributes["max"] == 500
    assert state.attributes["step"] == 1
    assert state.attributes["unit_of_measurement"] == "g"
    assert state.attributes["mode"] == "box"


async def test_exposed_platforms(hass: HomeAssistant, exposed: DatasetRuntime) -> None:
    assert exposed.platforms == [
        "date",
        "number",
        "select",
        "sensor",
        "switch",
        "text",
        "time",
    ]
    assert hass.states.get("switch.feeder_bowl").state == "on"
    assert hass.states.get("time.feeder_bowl_start").state == "08:00:00"
    assert hass.states.get("select.feeder_bowl_level").state == "medium"
    assert hass.states.get("text.feeder_bowl_note").state == "hi"
    assert hass.states.get("date.feeder_bowl_day").state == "2026-12-24"
    calls = [
        ("switch", "turn_off", {"entity_id": "switch.feeder_bowl"}),
        (
            "select",
            "select_option",
            {"entity_id": "select.feeder_bowl_level", "option": "high"},
        ),
        ("text", "set_value", {"entity_id": "text.feeder_bowl_note", "value": "full"}),
        (
            "date",
            "set_value",
            {"entity_id": "date.feeder_bowl_day", "date": "2027-01-01"},
        ),
    ]
    for domain, service, data in calls:
        await hass.services.async_call(domain, service, data, blocking=True)
    values = exposed.values("id_bowl")
    assert values["enabled"] is False
    assert values["level"] == "high"
    assert values["note"] == "full"
    assert values["day"] == "2027-01-01"
    assert hass.states.get("switch.feeder_bowl").attributes["enabled"] is False
    await hass.services.async_call(
        "switch", "turn_on", {"entity_id": "switch.feeder_bowl"}, blocking=True
    )
    assert exposed.is_enabled("id_bowl")
    text = hass.states.get("text.feeder_bowl_note")
    assert text.attributes["max"] == 20
    assert text.attributes["min"] == 0
    assert text.attributes["pattern"] is None
    assert hass.states.get("select.feeder_bowl_level").attributes["options"] == [
        "low",
        "medium",
        "high",
    ]


@pytest.mark.parametrize(
    ("field", "entity_id", "state"),
    [
        (
            {**LEVEL, "required": True, "is_primary": True},
            "select.feeder_bowl",
            "medium",
        ),
        (
            {**NOTE, "required": True, "is_primary": True, "default": "x"},
            "text.feeder_bowl",
            "x",
        ),
        (
            {**DAY, "required": True, "is_primary": True, "default": "2026-01-01"},
            "date.feeder_bowl",
            "2026-01-01",
        ),
        (
            {**QUANTITY, "expose_as_entity": False, "is_primary": True},
            "number.feeder_bowl",
            "30",
        ),
        (NOTE, "sensor.feeder_bowl", "Bowl"),
    ],
)
async def test_primary_types(
    hass: HomeAssistant, field: dict, entity_id: str, state: str
) -> None:
    await setup_entry(hass, make_entry([field], records=["Bowl"]))
    assert hass.states.get(entity_id).state == state
    assert hass.states.get(entity_id).attributes["record_id"] == "id_bowl"


async def test_number_without_limits(hass: HomeAssistant) -> None:
    field = {
        "key": "n",
        "label": "N",
        "type": "number",
        "required": True,
        "default": -5,
        "is_primary": True,
    }
    await setup_entry(hass, make_entry([field], records=["Bowl"]))
    state = hass.states.get("number.feeder_bowl")
    assert state.state == "-5"
    assert state.attributes["min"] == -1_000_000_000


async def test_invalid_value(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    entity = TabulaNumber(runtime, "id_breakfast", runtime.field("quantity"))
    with pytest.raises(ServiceValidationError) as err:
        await entity._async_write_value(900)
    assert err.value.translation_key == "invalid_value"
    assert err.value.translation_placeholders == {
        "field": "Quantity",
        "error": "above_max",
    }


async def test_no_history(hass: HomeAssistant) -> None:
    await setup_entry(hass, make_entry(records=["Bowl"], no_history=True))
    cls = without_history(TabulaTime)
    assert cls is without_history(TabulaTime)
    assert cls._unrecorded_attributes == frozenset({"position", "values"})
    assert (
        hass.states.get("time.feeder_bowl").attributes["values"]["start"] == "08:00:00"
    )


async def test_items_sensor(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    state = hass.states.get("sensor.feeder_items")
    assert state.state == "2"
    assert state.attributes["enabled_count"] == 2
    assert [item["name"] for item in state.attributes["items"]] == [
        "Breakfast",
        "Dinner",
    ]
    runtime.async_set_values("id_dinner", {"enabled": False})
    await hass.async_block_till_done()
    state = hass.states.get("sensor.feeder_items")
    assert state.attributes["enabled_count"] == 1
    assert state.attributes["items"][1]["enabled"] is False
    device = dr.async_get(hass).async_get(
        er.async_get(hass).async_get("sensor.feeder_items").device_id
    )
    assert (DOMAIN, runtime.entry_id) in device.identifiers
