"""Tests of the setup, the reloads and the stored values."""

from __future__ import annotations

from typing import Any

from homeassistant.components.frontend import DATA_EXTRA_MODULE_URL
from homeassistant.config_entries import ConfigEntryState, ConfigSubentry
from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.setup import async_setup_component

from custom_components.tabula.const import DATA_FILL, DOMAIN
from custom_components.tabula.runtime import DatasetRuntime, get_runtime

from .conftest import ENABLED, FIELDS, NOTE, QUANTITY, START, make_entry, setup_entry


async def test_setup_and_unload(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    entry = runtime.entry
    assert entry.state is ConfigEntryState.LOADED
    assert runtime.order == ["id_breakfast", "id_dinner"]
    assert runtime.platforms == ["number", "sensor", "time"]
    assert get_runtime(hass, entry.entry_id) is runtime
    assert hass.states.get("time.feeder_breakfast").state == "08:00:00"
    assert hass.states.get("number.feeder_dinner_quantity").state == "30"
    assert await hass.config_entries.async_unload(entry.entry_id)
    assert entry.state is ConfigEntryState.NOT_LOADED
    assert get_runtime(hass, entry.entry_id) is None


async def test_card_is_loaded(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    urls = hass.data[DATA_EXTRA_MODULE_URL].urls
    assert any(url.startswith("/tabula/tabula-card.js?v=") for url in urls)


async def test_values_survive_a_restart(
    hass: HomeAssistant, hass_storage: dict[str, Any]
) -> None:
    entry = make_entry(records=["Breakfast", "Dinner"])
    hass_storage[f"{DOMAIN}.{entry.entry_id}"] = {
        "version": 1,
        "key": f"{DOMAIN}.{entry.entry_id}",
        "data": {
            "order": ["id_dinner", "id_gone"],
            "records": {
                "id_dinner": {"start": "19:00:00", "quantity": 900, "color": "red"},
                "id_gone": {"start": "10:00:00"},
            },
        },
    }
    runtime = await setup_entry(hass, entry)
    assert runtime.order == ["id_dinner", "id_breakfast"]
    assert runtime.values("id_dinner")["start"] == "19:00:00"
    assert runtime.values("id_dinner")["quantity"] == 500
    assert "color" not in runtime.values("id_dinner")
    assert runtime.values("id_breakfast")["quantity"] == 30
    assert runtime.adjusted == 1
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"values_adjusted_{entry.entry_id}"
    )
    assert issue.translation_placeholders == {"dataset": "Feeder", "count": "1"}
    stored = hass_storage[f"{DOMAIN}.{entry.entry_id}"]["data"]
    assert "id_gone" not in stored["records"]


async def test_changes_are_saved(
    hass: HomeAssistant, runtime: DatasetRuntime, hass_storage: dict[str, Any], freezer
) -> None:
    runtime.async_set_values("id_breakfast", {"quantity": 45})
    await hass.config_entries.async_reload(runtime.entry.entry_id)
    await hass.async_block_till_done()
    reloaded = runtime.entry.runtime_data
    assert reloaded is not runtime
    assert reloaded.values("id_breakfast")["quantity"] == 45


async def test_remove_entry_deletes_the_values(
    hass: HomeAssistant, runtime: DatasetRuntime, hass_storage: dict[str, Any]
) -> None:
    key = f"{DOMAIN}.{runtime.entry_id}"
    assert key in hass_storage
    assert await hass.config_entries.async_remove(runtime.entry_id)
    await hass.async_block_till_done()
    assert key not in hass_storage


async def test_new_subentry_is_followed(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    subentry = ConfigSubentry(
        data={}, subentry_type="record", title="Lunch", unique_id="lunch"
    )
    hass.config_entries.async_add_subentry(runtime.entry, subentry)
    await hass.async_block_till_done()
    assert runtime.entry.runtime_data is runtime
    assert runtime.order[-1] == subentry.subentry_id
    assert hass.states.get("time.feeder_lunch").state == "08:00:00"
    hass.config_entries.async_update_subentry(runtime.entry, subentry, title="Brunch")
    await hass.async_block_till_done()
    assert runtime.record_name(subentry.subentry_id) == "Brunch"
    assert hass.states.get("time.feeder_lunch").name == "Brunch"
    hass.config_entries.async_remove_subentry(runtime.entry, subentry.subentry_id)
    await hass.async_block_till_done()
    assert hass.states.get("time.feeder_lunch") is None
    assert not runtime.has_record(subentry.subentry_id)


async def test_schema_change_reloads(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    registry = er.async_get(hass)
    assert registry.async_get("number.feeder_breakfast_quantity")
    fields = [START, {**QUANTITY, "expose_as_entity": False}, ENABLED, NOTE]
    hass.config_entries.async_update_entry(
        runtime.entry, options={**runtime.entry.options, "fields": fields}
    )
    await hass.async_block_till_done()
    reloaded = runtime.entry.runtime_data
    assert reloaded is not runtime
    assert reloaded.platforms == ["sensor", "time"]
    assert registry.async_get("number.feeder_breakfast_quantity") is None
    assert "level" not in reloaded.values("id_breakfast")


async def test_new_field_gets_the_fill_value(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    field = {"key": "bowl", "label": "Bowl", "type": "text", "required": True}
    hass.data[DATA_FILL] = {runtime.entry_id: {"bowl": "left"}}
    hass.config_entries.async_update_entry(
        runtime.entry,
        options={**runtime.entry.options, "fields": [*FIELDS, field]},
    )
    await hass.async_block_till_done()
    assert runtime.entry.runtime_data.values("id_dinner")["bowl"] == "left"


async def test_primary_change_moves_the_entities(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Feed",
                "triggers": {"trigger": "state", "entity_id": "time.feeder_breakfast"},
                "actions": [],
            }
        },
    )
    await hass.async_block_till_done()
    fields = [
        {**START, "is_primary": False},
        {**QUANTITY, "expose_as_entity": False, "is_primary": True},
    ]
    hass.config_entries.async_update_entry(
        runtime.entry, options={**runtime.entry.options, "fields": fields}
    )
    await hass.async_block_till_done()
    registry = er.async_get(hass)
    assert registry.async_get("time.feeder_breakfast") is None
    assert hass.states.get("number.feeder_breakfast").state == "30"
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"primary_changed_{runtime.entry_id}"
    )
    placeholders = issue.translation_placeholders
    assert (
        "`time.feeder_breakfast` → `number.feeder_breakfast`"
        in placeholders["entities"]
    )
    assert placeholders["users"] == "- `automation.feed`"
    assert await hass.config_entries.async_remove(runtime.entry_id)
    assert not ir.async_get(hass).async_get_issue(
        DOMAIN, f"primary_changed_{runtime.entry_id}"
    )


async def test_primary_removed_without_automations(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    assert await async_setup_component(hass, "script", {})
    fields = [{**START, "is_primary": False}, ENABLED]
    hass.config_entries.async_update_entry(
        runtime.entry, options={**runtime.entry.options, "fields": fields}
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.feeder_breakfast").state == "Breakfast"
    issue = ir.async_get(hass).async_get_issue(
        DOMAIN, f"primary_changed_{runtime.entry_id}"
    )
    assert issue.translation_placeholders["users"] == "-"


async def test_rename_dataset_reloads(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> None:
    hass.config_entries.async_update_entry(runtime.entry, title="Pet feeder")
    await hass.async_block_till_done()
    assert runtime.entry.runtime_data.name == "Pet feeder"
