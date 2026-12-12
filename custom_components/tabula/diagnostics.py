"""Diagnostics of a dataset."""

from __future__ import annotations

from typing import Any

from homeassistant.core import HomeAssistant

from .runtime import TabulaConfigEntry


# Return the schema, the settings and the records of a dataset
async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: TabulaConfigEntry
) -> dict[str, Any]:
    runtime = entry.runtime_data
    return {
        "options": dict(entry.options),
        "record_platform": runtime.record_platform,
        "platforms": runtime.platforms,
        "records": runtime.items(),
    }
