"""Tests of the diagnostics."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.tabula.diagnostics import async_get_config_entry_diagnostics
from custom_components.tabula.runtime import DatasetRuntime


async def test_diagnostics(hass: HomeAssistant, runtime: DatasetRuntime) -> None:
    result = await async_get_config_entry_diagnostics(hass, runtime.entry)
    assert result["record_platform"] == "time"
    assert result["platforms"] == ["number", "sensor", "time"]
    assert len(result["records"]) == 2
    assert result["options"]["fields"][0]["key"] == "start"
