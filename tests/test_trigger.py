"""Tests of the triggers."""

from __future__ import annotations

from datetime import timedelta

from homeassistant.components import automation
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
import pytest
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from custom_components.tabula.runtime import DatasetRuntime

from .conftest import NOTE, make_entry, setup_entry


# Create an automation that records the trigger variables
async def automate(
    hass: HomeAssistant, trigger: str, options: dict
) -> list[ServiceCall]:
    calls: list[ServiceCall] = []
    hass.services.async_register("test", "record", calls.append)
    assert await async_setup_component(
        hass,
        automation.DOMAIN,
        {
            automation.DOMAIN: {
                "mode": "queued",
                "triggers": {"trigger": f"tabula.{trigger}", "options": options},
                "actions": {
                    "action": "test.record",
                    "data": {"trigger": "{{ trigger }}"},
                },
            }
        },
    )
    await hass.async_block_till_done()
    return calls


# Move the clock and run the timers
async def move_to(hass: HomeAssistant, freezer, moment: str) -> None:
    freezer.move_to(moment)
    async_fire_time_changed(hass, dt_util.parse_datetime(moment))
    await hass.async_block_till_done()


@pytest.fixture(autouse=True)
async def time_zone(hass: HomeAssistant, freezer) -> None:
    await hass.config.async_set_time_zone("Europe/Rome")
    freezer.move_to("2026-06-01 05:00:00+00:00")


async def test_time_reached(hass: HomeAssistant, freezer) -> None:
    runtime = await setup_entry(hass, make_entry(records=["Breakfast", "Dinner"]))
    runtime.async_set_values("id_dinner", {"start": "19:00"})
    calls = await automate(
        hass, "time_reached", {"dataset": runtime.entry_id, "field": "start"}
    )
    await move_to(hass, freezer, "2026-06-01 06:00:00+00:00")
    assert len(calls) == 1
    trigger = calls[0].data["trigger"]
    assert trigger["platform"] == "tabula.time_reached"
    assert trigger["type"] == "time_reached"
    assert trigger["record_id"] == "id_breakfast"
    assert trigger["record_name"] == "Breakfast"
    assert trigger["dataset_name"] == "Feeder"
    assert trigger["field"] == "start"
    assert trigger["values"]["quantity"] == 30
    assert trigger["entity_id"] == "time.feeder_breakfast"
    assert trigger["description"] == "Breakfast Start"
    # A changed time is scheduled again
    runtime.async_set_values("id_dinner", {"start": "09:00"})
    await move_to(hass, freezer, "2026-06-01 07:00:00+00:00")
    assert [call.data["trigger"]["record_id"] for call in calls] == [
        "id_breakfast",
        "id_dinner",
    ]
    # Disabled records do not fire
    runtime.async_set_values("id_breakfast", {"enabled": False})
    await move_to(hass, freezer, "2026-06-02 06:00:00+00:00")
    assert len(calls) == 2


async def test_time_reached_options(hass: HomeAssistant, freezer) -> None:
    runtime = await setup_entry(hass, make_entry(records=["Breakfast", "Dinner"]))
    runtime.async_set_values("id_breakfast", {"enabled": False})
    calls = await automate(
        hass,
        "time_reached",
        {
            "dataset": runtime.entry_id,
            "field": "start",
            "records": ["Breakfast"],
            "offset": "-00:05:00",
            "respect_enabled": False,
        },
    )
    await move_to(hass, freezer, "2026-06-01 05:55:00+00:00")
    assert [call.data["trigger"]["record_id"] for call in calls] == ["id_breakfast"]


async def test_new_and_removed_records(hass: HomeAssistant, freezer) -> None:
    runtime = await setup_entry(hass, make_entry(records=["Breakfast"]))
    calls = await automate(
        hass, "time_reached", {"dataset": runtime.entry_id, "field": "start"}
    )
    record_id = runtime.async_add_record("Lunch", {"start": "07:30"})
    runtime.async_remove_record("id_breakfast")
    await hass.async_block_till_done()
    await move_to(hass, freezer, "2026-06-01 06:30:00+00:00")
    assert [call.data["trigger"]["record_id"] for call in calls] == [record_id]


async def test_trigger_follows_reloads(hass: HomeAssistant, freezer) -> None:
    entry = make_entry(records=["Breakfast"])
    entry.add_to_hass(hass)
    calls = await automate(
        hass, "time_reached", {"dataset": entry.entry_id, "field": "start"}
    )
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    await move_to(hass, freezer, "2026-06-01 06:00:00+00:00")
    assert len(calls) == 1
    await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    await move_to(hass, freezer, "2026-06-02 06:00:00+00:00")
    assert len(calls) == 1


async def test_wrong_field(hass: HomeAssistant, freezer, caplog) -> None:
    runtime = await setup_entry(hass, make_entry(records=["Breakfast"]))
    await automate(
        hass, "time_reached", {"dataset": runtime.entry_id, "field": "level"}
    )
    assert "has no time field level" in caplog.text


async def test_value_changed(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    calls = await automate(
        hass,
        "value_changed",
        {"dataset": runtime.entry_id, "field": "quantity", "to": "40"},
    )
    runtime.async_set_values("id_dinner", {"quantity": 35})
    runtime.async_set_values("id_dinner", {"quantity": 40})
    runtime.async_set_values("id_breakfast", {"level": "high"})
    runtime.async_reorder(["id_dinner", "id_breakfast"])
    await hass.async_block_till_done()
    assert len(calls) == 1
    trigger = calls[0].data["trigger"]
    assert trigger["from"] == 35
    assert trigger["to"] == 40
    assert trigger["record_id"] == "id_dinner"


async def test_value_changed_filters(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    calls = await automate(
        hass,
        "value_changed",
        {
            "dataset": runtime.entry_id,
            "field": "level",
            "records": ["id_breakfast"],
            "from": "medium",
        },
    )
    runtime.async_set_values("id_dinner", {"level": "high"})
    runtime.async_set_values("id_breakfast", {"level": "high"})
    runtime.async_set_values("id_breakfast", {"level": "low"})
    await hass.async_block_till_done()
    assert [call.data["trigger"]["to"] for call in calls] == ["high"]


async def test_value_changed_unknown_field(
    hass: HomeAssistant, runtime: DatasetRuntime, caplog
) -> None:
    await automate(
        hass, "value_changed", {"dataset": runtime.entry_id, "field": "nope"}
    )
    assert "Dataset Feeder has no" in caplog.text


async def test_value_changed_unparsable_option(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    calls = await automate(
        hass,
        "value_changed",
        {"dataset": runtime.entry_id, "field": "quantity", "to": "lots"},
    )
    runtime.async_set_values("id_dinner", {"quantity": 35})
    await hass.async_block_till_done()
    assert not calls


async def test_record_enabled_changed(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    calls = await automate(
        hass, "record_enabled_changed", {"dataset": runtime.entry_id, "to": False}
    )
    runtime.async_set_values("id_dinner", {"enabled": False})
    runtime.async_set_values("id_dinner", {"enabled": True})
    runtime.async_set_values("id_dinner", {"quantity": 1})
    await hass.async_block_till_done()
    assert len(calls) == 1
    trigger = calls[0].data["trigger"]
    assert trigger["enabled"] is False
    assert trigger["description"] == "Dinner disabled"


async def test_record_enabled_changed_any(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    calls = await automate(
        hass,
        "record_enabled_changed",
        {"dataset": runtime.entry_id, "records": ["Breakfast"]},
    )
    runtime.async_set_values("id_dinner", {"enabled": False})
    runtime.async_set_values("id_breakfast", {"enabled": False})
    runtime.async_set_values("id_breakfast", {"enabled": True})
    await hass.async_block_till_done()
    assert [call.data["trigger"]["description"] for call in calls] == [
        "Breakfast disabled",
        "Breakfast enabled",
    ]


async def test_record_enabled_without_field(hass: HomeAssistant, caplog) -> None:
    runtime = await setup_entry(hass, make_entry([NOTE], records=["Bowl"]))
    await automate(hass, "record_enabled_changed", {"dataset": runtime.entry_id})
    assert "has no enable field" in caplog.text


async def test_invalid_trigger(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    calls = await automate(hass, "time_reached", {"dataset": runtime.entry_id})
    assert hass.states.get("automation.unnamed_automation") is None or not calls
