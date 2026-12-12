"""Number entities of the records and of their number fields."""

from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .entity import TabulaEntity, async_setup_records
from .runtime import TabulaConfigEntry

# Limits of the number fields that have none
NO_LIMIT = 1_000_000_000


# Set up the number entities
async def async_setup_entry(
    hass: HomeAssistant,
    entry: TabulaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_setup_records(entry, async_add_entities, "number", TabulaNumber)


class TabulaNumber(TabulaEntity, NumberEntity):
    """Number field of a record."""

    entity_domain = "number"

    @property
    def native_value(self) -> float | None:
        """Return the value of the field."""
        return self.value

    @property
    def native_min_value(self) -> float:
        """Return the minimum of the field."""
        assert self.field_def is not None
        return self.field_def.min if self.field_def.min is not None else -NO_LIMIT

    @property
    def native_max_value(self) -> float:
        """Return the maximum of the field."""
        assert self.field_def is not None
        return self.field_def.max if self.field_def.max is not None else NO_LIMIT

    @property
    def native_step(self) -> float | None:
        """Return the step of the field."""
        assert self.field_def is not None
        return self.field_def.step

    @property
    def native_unit_of_measurement(self) -> str | None:
        """Return the unit of the field."""
        assert self.field_def is not None
        return self.field_def.unit

    @property
    def mode(self) -> NumberMode:
        """Return how the field is shown."""
        assert self.field_def is not None
        return NumberMode(self.field_def.mode)

    async def async_set_native_value(self, value: float) -> None:
        """Change the value of the field."""
        await self._async_write_value(value)
