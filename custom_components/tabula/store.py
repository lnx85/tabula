"""Storage of the record values of a dataset."""

from __future__ import annotations

from typing import Any, TypedDict

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN, STORAGE_VERSION

SAVE_DELAY = 1


class StoredData(TypedDict):
    """Content of the file of a dataset."""

    order: list[str]
    records: dict[str, dict[str, Any]]


class DatasetStore:
    """File with the order and the values of the records of a dataset."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[StoredData] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.{entry_id}"
        )

    # Read the file, empty when missing
    async def async_load(self) -> StoredData:
        data = await self._store.async_load() or {}
        return {
            "order": list(data.get("order", [])),
            "records": {
                key: dict(value) for key, value in data.get("records", {}).items()
            },
        }

    # Save soon, collecting the changes made in the meantime
    def async_delay_save(self, data: StoredData) -> None:
        self._store.async_delay_save(lambda: data, SAVE_DELAY)

    # Save now
    async def async_save(self, data: StoredData) -> None:
        await self._store.async_save(data)

    # Delete the file
    async def async_remove(self) -> None:
        await self._store.async_remove()
