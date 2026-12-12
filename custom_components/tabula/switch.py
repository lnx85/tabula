"""Switches of the records and of their boolean fields."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .runtime import TabulaConfigEntry


# Set up the switches
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "switch", TabulaSwitch)


class TabulaSwitch(TabulaEntity, SwitchEntity):
    """Boolean field of a record."""

    entity_domain = "switch"

    @property
    def is_on(self) -> bool:
        """Return the value of the field."""
        return bool(self.value)

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Set the field to true."""
        await self._async_write_value(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Set the field to false."""
        await self._async_write_value(False)
