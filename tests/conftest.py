"""Common fixtures."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant
import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.tabula.const import DOMAIN, SUBENTRY_TYPE
from custom_components.tabula.runtime import DatasetRuntime

START = {
    "key": "start",
    "label": "Start",
    "type": "time",
    "required": True,
    "default": "08:00:00",
    "is_primary": True,
}
QUANTITY = {
    "key": "quantity",
    "label": "Quantity",
    "type": "number",
    "required": True,
    "default": 30,
    "expose_as_entity": True,
    "number": {"min": 0, "max": 500, "step": 1, "unit": "g", "mode": "box"},
}
ENABLED = {
    "key": "enabled",
    "label": "Enabled",
    "type": "bool",
    "default": True,
    "is_enable_field": True,
}
LEVEL = {
    "key": "level",
    "label": "Level",
    "type": "select",
    "default": "medium",
    "select": {"options": ["low", "medium", "high"]},
}
NOTE = {
    "key": "note",
    "label": "Note",
    "type": "text",
    "text": {"min": None, "max": 20, "pattern": None},
}
DAY = {"key": "day", "label": "Day", "type": "date"}
FIELDS = [START, QUANTITY, ENABLED, LEVEL, NOTE, DAY]


# Load the integration from this repository
@pytest.fixture(autouse=True)
def enable_integration(enable_custom_integrations: None) -> None:
    return


# Create a dataset entry, with records named in subentries
def make_entry(
    fields: list[dict[str, Any]] | None = None,
    title: str = "Feeder",
    records: list[str] | None = None,
    **options: Any,
) -> MockConfigEntry:
    return MockConfigEntry(
        domain=DOMAIN,
        title=title,
        data={"name": title},
        options={"fields": FIELDS if fields is None else fields, **options},
        subentries_data=[
            {
                "data": {},
                "subentry_type": SUBENTRY_TYPE,
                "title": name,
                "unique_id": f"unique_{name}",
                "subentry_id": f"id_{name.lower()}",
            }
            for name in records or []
        ],
    )


# Add an entry to Home Assistant and set it up
async def setup_entry(hass: HomeAssistant, entry: MockConfigEntry) -> DatasetRuntime:
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry.runtime_data


# A loaded dataset with two records
@pytest.fixture
async def runtime(hass: HomeAssistant) -> DatasetRuntime:
    return await setup_entry(hass, make_entry(records=["Breakfast", "Dinner"]))
