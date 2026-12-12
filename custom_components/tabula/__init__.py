"""Tabula: datasets of custom records for Home Assistant."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.typing import ConfigType
from homeassistant.loader import async_get_integration

from .const import CARD_FILENAME, CARD_URL, DATA_FILL, DOMAIN, SIGNAL_RUNTIME
from .entity import record_unique_id
from .runtime import DATA_RUNTIMES, DatasetRuntime, TabulaConfigEntry
from .services import async_setup_services
from .store import DatasetStore
from .websocket_api import async_setup_websocket_api

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)


# Register the actions, the WebSocket commands and the card
async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    hass.data.setdefault(DATA_RUNTIMES, {})
    async_setup_services(hass)
    async_setup_websocket_api(hass)
    path = Path(__file__).parent / "frontend" / CARD_FILENAME
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL, str(path), True)]
    )
    integration = await async_get_integration(hass, DOMAIN)
    add_extra_js_url(hass, f"{CARD_URL}?v={integration.version}")
    return True


# Set up a dataset
async def async_setup_entry(hass: HomeAssistant, entry: TabulaConfigEntry) -> bool:
    runtime = DatasetRuntime(hass, entry, DatasetStore(hass, entry.entry_id))
    await runtime.async_load(hass.data.get(DATA_FILL, {}).pop(entry.entry_id, None))
    entry.runtime_data = runtime
    moved = remove_stale_entities(hass, runtime)
    await hass.config_entries.async_forward_entry_setups(entry, runtime.platforms)
    entry.async_on_unload(entry.add_update_listener(async_entry_updated))
    hass.data.setdefault(DATA_RUNTIMES, {})[entry.entry_id] = runtime
    async_dispatcher_send(hass, SIGNAL_RUNTIME, entry.entry_id)
    report_changes(hass, runtime, moved)
    return True


# Unload a dataset
async def async_unload_entry(hass: HomeAssistant, entry: TabulaConfigEntry) -> bool:
    runtime = entry.runtime_data
    if not await hass.config_entries.async_unload_platforms(entry, runtime.platforms):
        return False
    hass.data[DATA_RUNTIMES].pop(entry.entry_id, None)
    await runtime.async_shutdown()
    async_dispatcher_send(hass, SIGNAL_RUNTIME, entry.entry_id)
    return True


# Delete the stored values and the repairs of a removed dataset
async def async_remove_entry(hass: HomeAssistant, entry: TabulaConfigEntry) -> None:
    await DatasetStore(hass, entry.entry_id).async_remove()
    for issue in ("primary_changed", "values_adjusted"):
        ir.async_delete_issue(hass, DOMAIN, f"{issue}_{entry.entry_id}")


# Reload after a change of the schema or the name; follow new and removed records
async def async_entry_updated(hass: HomeAssistant, entry: TabulaConfigEntry) -> None:
    runtime = entry.runtime_data
    if dict(entry.options) != runtime.options or entry.title != runtime.title:
        await hass.config_entries.async_reload(entry.entry_id)
    else:
        runtime.async_sync()


# Remove the entities the schema no longer has; return the old IDs of moved records
def remove_stale_entities(
    hass: HomeAssistant, runtime: DatasetRuntime
) -> dict[str, str]:
    registry = er.async_get(hass)
    expected = {("sensor", f"{runtime.entry_id}_items")}
    records = {}
    for record_id in runtime.order:
        unique_id = record_unique_id(runtime.entry_id, record_id)
        records[unique_id] = record_id
        expected.add((runtime.record_platform, unique_id))
        for field in runtime.fields:
            if field.expose_as_entity and not field.is_primary:
                key = record_unique_id(runtime.entry_id, record_id, field.key)
                expected.add((field.platform, key))
    moved: dict[str, str] = {}
    for entity in er.async_entries_for_config_entry(registry, runtime.entry_id):
        if (entity.domain, entity.unique_id) in expected:
            continue
        if (record_id := records.get(entity.unique_id)) is not None:
            moved[record_id] = entity.entity_id
            runtime.object_ids[record_id] = entity.entity_id.split(".", 1)[1]
        registry.async_remove(entity.entity_id)
    return moved


# Return the automations and scripts that use an entity
def users_of(hass: HomeAssistant, entity_id: str) -> list[str]:
    found: list[str] = []
    if "automation" in hass.config.components:
        from homeassistant.components.automation import automations_with_entity

        found += automations_with_entity(hass, entity_id)
    if "script" in hass.config.components:
        from homeassistant.components.script import scripts_with_entity

        found += scripts_with_entity(hass, entity_id)
    return found


# Raise repairs for record entities with a new ID and for adjusted values
def report_changes(
    hass: HomeAssistant, runtime: DatasetRuntime, moved: dict[str, str]
) -> None:
    registry = er.async_get(hass)
    if moved:
        lines = []
        users: set[str] = set()
        for record_id, old in moved.items():
            new = registry.async_get_entity_id(
                runtime.record_platform,
                DOMAIN,
                record_unique_id(runtime.entry_id, record_id),
            )
            lines.append(f"- `{old}` → `{new}`")
            users.update(users_of(hass, old))
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"primary_changed_{runtime.entry_id}",
            is_fixable=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="primary_changed",
            translation_placeholders={
                "dataset": runtime.name,
                "entities": "\n".join(lines),
                "users": "\n".join(f"- `{item}`" for item in sorted(users)) or "-",
            },
        )
    if runtime.adjusted:
        ir.async_create_issue(
            hass,
            DOMAIN,
            f"values_adjusted_{runtime.entry_id}",
            is_fixable=False,
            is_persistent=False,
            severity=ir.IssueSeverity.WARNING,
            translation_key="values_adjusted",
            translation_placeholders={
                "dataset": runtime.name,
                "count": str(runtime.adjusted),
            },
        )
