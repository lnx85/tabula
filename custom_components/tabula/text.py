"""Text entities of the records and of their text fields."""

from __future__ import annotations

from homeassistant.components.text import TextEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .models import TEXT_MAX
from .runtime import TabulaConfigEntry


# Set up the text entities
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "text", TabulaText)


class TabulaText(TabulaEntity, TextEntity):
    """Text field of a record."""

    entity_domain = "text"

    @property
    def native_value(self) -> str | None:
        """Return the value of the field."""
        return self.value

    @property
    def native_min(self) -> int:
        """Return the minimum length."""
        assert self.field_def is not None
        return int(self.field_def.min or 0)

    @property
    def native_max(self) -> int:
        """Return the maximum length."""
        assert self.field_def is not None
        return int(self.field_def.max if self.field_def.max is not None else TEXT_MAX)

    @property
    def pattern(self) -> str | None:
        """Return the pattern of the field."""
        assert self.field_def is not None
        return self.field_def.pattern

    async def async_set_value(self, value: str) -> None:
        """Change the value of the field."""
        await self._async_write_value(value)
