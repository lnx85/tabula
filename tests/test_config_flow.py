"""Tests of the config, options and record flows."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import SOURCE_RECONFIGURE, SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.tabula.const import DOMAIN
from custom_components.tabula.runtime import DatasetRuntime

from .conftest import ENABLED, START, make_entry, setup_entry

NO_FLAGS = {
    "required": False,
    "is_primary": False,
    "is_enable_field": False,
    "expose_as_entity": False,
}


# Choose an item of a menu
async def choose(flows, flow_id: str, step: str) -> dict[str, Any]:
    return await flows.async_configure(flow_id, {"next_step_id": step})


# Add a field through the menu and return the result of its type step
async def add_field(
    flows, flow_id: str, field: dict[str, Any], details: dict[str, Any]
) -> dict[str, Any]:
    result = await choose(flows, flow_id, "add_field")
    assert result["step_id"] == "add_field"
    result = await flows.async_configure(flow_id, {**NO_FLAGS, **field})
    assert result["step_id"] == f"field_{field['type']}"
    return await flows.async_configure(flow_id, details)


async def test_config_flow(hass: HomeAssistant) -> None:
    flows = hass.config_entries.flow
    result = await flows.async_init(DOMAIN, context={"source": SOURCE_USER})
    assert result["step_id"] == "user"
    result = await flows.async_configure(result["flow_id"], {"name": " Feeder "})
    flow_id = result["flow_id"]
    assert result["type"] is FlowResultType.MENU
    assert result["menu_options"] == ["add_field"]
    assert result["description_placeholders"]["fields"] == "-"

    result = await choose(flows, flow_id, "add_field")
    result = await flows.async_configure(
        flow_id, {**NO_FLAGS, "key": "Bad key", "label": "Start", "type": "time"}
    )
    assert result["errors"] == {"base": "invalid_key"}
    result = await flows.async_configure(
        flow_id,
        {
            **NO_FLAGS,
            "key": "start",
            "label": "Start",
            "type": "time",
            "is_primary": True,
        },
    )
    assert result["errors"] == {"base": "primary_not_required"}
    result = await flows.async_configure(
        flow_id,
        {
            **NO_FLAGS,
            "key": "start",
            "label": "Start",
            "type": "time",
            "is_primary": True,
            "required": True,
        },
    )
    assert result["step_id"] == "field_time"
    result = await flows.async_configure(flow_id, {"default": "08:00:00"})
    assert result["menu_options"] == [
        "add_field",
        "choose_field",
        "remove_field",
        "finish",
    ]

    result = await choose(flows, flow_id, "add_field")
    result = await flows.async_configure(
        flow_id, {**NO_FLAGS, "key": "quantity", "label": "Quantity", "type": "number"}
    )
    result = await flows.async_configure(
        flow_id, {"min": 5, "max": 1, "mode": "slider", "default": 3}
    )
    assert result["errors"] == {"base": "invalid_range"}
    result = await flows.async_configure(
        flow_id,
        {"min": 0, "max": 500, "step": 1, "unit": "g", "mode": "slider", "default": 30},
    )
    assert result["type"] is FlowResultType.MENU

    result = await add_field(
        flows,
        flow_id,
        {"key": "level", "label": "Level", "type": "select"},
        {"options": ["low", " high ", ""], "default": "low"},
    )
    assert result["type"] is FlowResultType.MENU
    result = await add_field(
        flows,
        flow_id,
        {"key": "note", "label": "Note", "type": "text"},
        {"min": 1, "max": 20, "pattern": "[a-z]+", "default": "hi"},
    )
    result = await add_field(
        flows,
        flow_id,
        {"key": "enabled", "label": "Enabled", "type": "bool", "is_enable_field": True},
        {"default": True},
    )
    result = await add_field(
        flows, flow_id, {"key": "day", "label": "Day", "type": "date"}, {}
    )
    result = await add_field(
        flows, flow_id, {"key": "at", "label": "At", "type": "time"}, {}
    )

    result = await choose(flows, flow_id, "choose_field")
    result = await flows.async_configure(flow_id, {"key": "note"})
    assert result["step_id"] == "edit_field"
    assert result["description_placeholders"] == {"key": "note", "type": "text"}
    result = await flows.async_configure(
        flow_id, {**NO_FLAGS, "label": "Note", "is_enable_field": True}
    )
    assert result["errors"] == {"base": "enable_not_bool"}
    result = await flows.async_configure(
        flow_id, {**NO_FLAGS, "label": "Memo", "expose_as_entity": True}
    )
    assert result["step_id"] == "field_text"
    result = await flows.async_configure(flow_id, {"max": 10})
    assert result["type"] is FlowResultType.MENU

    result = await choose(flows, flow_id, "remove_field")
    result = await flows.async_configure(flow_id, {"key": "at"})
    assert "`at`" not in result["description_placeholders"]["fields"]

    result = await choose(flows, flow_id, "finish")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["title"] == "Feeder"
    fields = {field["key"]: field for field in result["options"]["fields"]}
    assert list(fields) == ["start", "quantity", "level", "note", "enabled", "day"]
    assert fields["quantity"]["number"] == {
        "min": 0,
        "max": 500,
        "step": 1,
        "unit": "g",
        "mode": "slider",
    }
    assert fields["level"]["select"] == {"options": ["low", "high"]}
    assert fields["note"]["label"] == "Memo"
    assert fields["note"]["expose_as_entity"] is True
    assert fields["note"]["text"] == {"min": None, "max": 10, "pattern": None}
    assert fields["day"]["default"] is None
    await hass.async_block_till_done()

    result = await flows.async_init(DOMAIN, context={"source": SOURCE_USER})
    result = await flows.async_configure(result["flow_id"], {"name": "Feeder"})
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_select_without_options(hass: HomeAssistant) -> None:
    flows = hass.config_entries.flow
    result = await flows.async_init(DOMAIN, context={"source": SOURCE_USER})
    flow_id = (await flows.async_configure(result["flow_id"], {"name": "List"}))[
        "flow_id"
    ]
    result = await add_field(
        flows,
        flow_id,
        {"key": "level", "label": "Level", "type": "select"},
        {"options": []},
    )
    assert result["errors"] == {"base": "no_options"}


async def test_options_flow(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    flows = hass.config_entries.options
    result = await flows.async_init(runtime.entry_id)
    flow_id = result["flow_id"]
    assert result["menu_options"] == [
        "add_field",
        "choose_field",
        "remove_field",
        "settings",
        "save",
    ]
    result = await choose(flows, flow_id, "settings")
    result = await flows.async_configure(
        flow_id, {"no_history": True, "admin_only": True}
    )
    assert result["type"] is FlowResultType.MENU

    result = await add_field(
        flows,
        flow_id,
        {"key": "bowl", "label": "Bowl", "type": "text", "required": True},
        {"pattern": "[a-z]+"},
    )
    assert result["step_id"] == "fill_value"
    assert result["description_placeholders"] == {"label": "Bowl"}
    result = await flows.async_configure(flow_id, {"Bowl": "Left 1"})
    assert result["errors"] == {"Bowl": "pattern_mismatch"}
    result = await flows.async_configure(flow_id, {"Bowl": "left"})
    assert result["type"] is FlowResultType.MENU

    result = await choose(flows, flow_id, "remove_field")
    result = await flows.async_configure(flow_id, {"key": "day", "confirm": False})
    assert result["errors"] == {"base": "confirm_required"}
    result = await flows.async_configure(flow_id, {"key": "day", "confirm": True})
    assert result["type"] is FlowResultType.MENU

    result = await choose(flows, flow_id, "save")
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    reloaded = runtime.entry.runtime_data
    assert reloaded.entry.options["no_history"] is True
    assert reloaded.entry.options["admin_only"] is True
    assert reloaded.values("id_breakfast")["bowl"] == "left"
    assert "day" not in reloaded.values("id_breakfast")


async def test_options_flow_primary_change(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    flows = hass.config_entries.options
    flow_id = (await flows.async_init(runtime.entry_id))["flow_id"]
    await choose(flows, flow_id, "choose_field")
    await flows.async_configure(flow_id, {"key": "start"})
    await flows.async_configure(
        flow_id, {**NO_FLAGS, "label": "Start", "required": True}
    )
    result = await flows.async_configure(flow_id, {"default": "09:00:00"})
    result = await choose(flows, flow_id, "save")
    assert result["step_id"] == "confirm_primary"
    result = await flows.async_configure(flow_id, {})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    assert hass.states.get("sensor.feeder_breakfast").state == "Breakfast"


async def test_options_flow_new_field_without_records(hass: HomeAssistant) -> None:
    runtime = await setup_entry(hass, make_entry([START]))
    flows = hass.config_entries.options
    flow_id = (await flows.async_init(runtime.entry_id))["flow_id"]
    result = await add_field(
        flows,
        flow_id,
        {"key": "flag", "label": "Flag", "type": "bool", "required": True},
        {"default": False},
    )
    assert result["type"] is FlowResultType.MENU
    result = await choose(flows, flow_id, "save")
    assert result["type"] is FlowResultType.CREATE_ENTRY


async def test_record_flow(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    flows = hass.config_entries.subentries
    result = await flows.async_init(
        (runtime.entry_id, "record"), context={"source": SOURCE_USER}
    )
    assert result["step_id"] == "user"
    assert result["description_placeholders"] == {"dataset": "Feeder"}
    values = {"Start": "12:00:00", "Quantity": 40, "Enabled": True, "Level": "high"}
    result = await flows.async_configure(
        result["flow_id"], {"name": "Lunch", **values, "Note": "x" * 30}
    )
    assert result["errors"] == {"Note": "too_long"}
    result = await flows.async_configure(result["flow_id"], {"name": " ", **values})
    assert result["errors"] == {"name": "required"}
    result = await flows.async_configure(result["flow_id"], {"name": "Lunch", **values})
    assert result["type"] is FlowResultType.CREATE_ENTRY
    await hass.async_block_till_done()
    record_id = runtime.order[-1]
    assert runtime.record_name(record_id) == "Lunch"
    assert runtime.values(record_id)["quantity"] == 40
    assert runtime.values(record_id)["level"] == "high"
    assert hass.states.get("time.feeder_lunch").state == "12:00:00"


async def test_record_reconfigure(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    flows = hass.config_entries.subentries
    context = {"source": SOURCE_RECONFIGURE, "subentry_id": "id_dinner"}
    result = await flows.async_init((runtime.entry_id, "record"), context=context)
    assert result["step_id"] == "reconfigure"
    values = {"Start": "20:00:00", "Quantity": 15, "Enabled": False}
    result = await flows.async_configure(result["flow_id"], {"name": "", **values})
    assert result["errors"] == {"name": "required"}
    result = await flows.async_configure(
        result["flow_id"], {"name": "Supper", **values, "Note": "x" * 30}
    )
    assert result["errors"] == {"Note": "too_long"}
    result = await flows.async_configure(
        result["flow_id"], {"name": "Supper", **values}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    await hass.async_block_till_done()
    assert runtime.record_name("id_dinner") == "Supper"
    assert runtime.values("id_dinner")["start"] == "20:00:00"
    assert runtime.is_enabled("id_dinner") is False


async def test_record_flow_needs_a_loaded_dataset(hass: HomeAssistant) -> None:
    entry = make_entry([START, ENABLED], records=["Bowl"])
    entry.add_to_hass(hass)
    flows = hass.config_entries.subentries
    result = await flows.async_init(
        (entry.entry_id, "record"), context={"source": SOURCE_USER}
    )
    assert result["reason"] == "not_loaded"
    context = {"source": SOURCE_RECONFIGURE, "subentry_id": "id_bowl"}
    result = await flows.async_init((entry.entry_id, "record"), context=context)
    assert result["reason"] == "not_loaded"
