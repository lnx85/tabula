"""Date entities of the records and of their date fields."""

from __future__ import annotations

from datetime import date

from homeassistant.components.date import DateEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .models import as_date
from .runtime import TabulaConfigEntry


# Set up the date entities
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "date", TabulaDate)


class TabulaDate(TabulaEntity, DateEntity):
    """Date field of a record."""

    entity_domain = "date"

    @property
    def native_value(self) -> date | None:
        """Return the value of the field."""
        return as_date(self.value)

    async def async_set_value(self, value: date) -> None:
        """Change the value of the field."""
        await self._async_write_value(value)
