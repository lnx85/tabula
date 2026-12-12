"""Time entities of the records and of their time fields."""

from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .models import as_time
from .runtime import TabulaConfigEntry


# Set up the time entities
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "time", TabulaTime)


class TabulaTime(TabulaEntity, TimeEntity):
    """Time field of a record."""

    entity_domain = "time"

    @property
    def native_value(self) -> time | None:
        """Return the value of the field."""
        return as_time(self.value)

    async def async_set_value(self, value: time) -> None:
        """Change the value of the field."""
        await self._async_write_value(value)
