"""Select entities of the records and of their select fields."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .runtime import TabulaConfigEntry


# Set up the select entities
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "select", TabulaSelect)


class TabulaSelect(TabulaEntity, SelectEntity):
    """Select field of a record."""

    entity_domain = "select"

    @property
    def options(self) -> list[str]:
        """Return the options of the field."""
        assert self.field_def is not None
        return list(self.field_def.options)

    @property
    def current_option(self) -> str | None:
        """Return the value of the field."""
        return self.value

    async def async_select_option(self, option: str) -> None:
        """Change the value of the field."""
        await self._async_write_value(option)
