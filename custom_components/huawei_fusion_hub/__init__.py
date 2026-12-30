"""Huawei Fusion Hub - aggregates Huawei Solar / FusionSolar / FusionSolarPlus."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.device_registry import DeviceEntryType

from .const import (
    DEVICE_HUB,
    DEVICE_NAMES,
    DOMAIN,
    ISSUE_ENTITY_ID_DRIFT,
    ISSUE_FSP_V2_MIGRATION,
    SOURCE_FUSION_SOLAR_PLUS,
)
from .coordinator import HubCoordinator
from .fsp import is_legacy_fsp_entry

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.SWITCH,
    Platform.SELECT,
    Platform.NUMBER,
    Platform.BUTTON,
]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # create the hub device first: sub-devices link to it by its registry id
    device_registry = dr.async_get(hass)
    hub_device = device_registry.async_get_or_create(
        config_entry_id=entry.entry_id,
        identifiers={(DOMAIN, DEVICE_HUB)},
        name=DEVICE_NAMES[DEVICE_HUB],
        manufacturer="giorgioparri",
        entry_type=DeviceEntryType.SERVICE,
    )

    coordinator = HubCoordinator(hass, entry, hub_device.id)
    await coordinator.async_start()

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    _async_check_entity_id_drift(hass, entry)
    _async_check_fsp_legacy_entries(hass)

    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


@callback
def _async_check_entity_id_drift(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Raise a repair when a hub entity_id no longer matches its unique_id.

    Every entity this integration creates presets `self.entity_id` to
    `<domain>.<unique_id>`, and that invariant is what everything
    downstream relies on: templates, dashboards, long-term statistics and
    the InfluxDB schema all address the hub by its `hf_hub_*` ids.

    Home Assistant 2026.8 made renaming entity IDs a first-class action in
    the interface and added "Recreate entity IDs" on the device page. The
    latter regenerates the id from the area, device and entity names
    whenever a custom friendly name is set, which drops the `hf_hub_`
    prefix. Neither is undone on restart, so without this check the drift
    is completely silent.

    The registry is read rather than the live entities: it is loaded from
    storage before setup, so it already holds the ids from the previous
    run. On a fresh install it is simply empty here, and no drift is
    reported - which is correct.
    """
    registry = er.async_get(hass)
    drifted = sorted(
        f"{entity.entity_id} (expected {entity.domain}.{entity.unique_id})"
        for entity in er.async_entries_for_config_entry(registry, entry.entry_id)
        if entity.entity_id != f"{entity.domain}.{entity.unique_id}"
    )

    if not drifted:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_ENTITY_ID_DRIFT)
        return

    _LOGGER.warning(
        "%d hub entity id(s) no longer match their unique id: %s",
        len(drifted),
        ", ".join(drifted),
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_ENTITY_ID_DRIFT,
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_ENTITY_ID_DRIFT,
        translation_placeholders={
            "count": str(len(drifted)),
            "entities": "\n".join(f"- `{item}`" for item in drifted),
        },
        learn_more_url="https://github.com/giorgioparri/huawei-fusion-hub#entity-ids",
    )


@callback
def _async_check_fsp_legacy_entries(hass: HomeAssistant) -> None:
    """Raise a repair while FusionSolarPlus v2 entries still await migration."""
    legacy = [
        entry
        for entry in hass.config_entries.async_entries(SOURCE_FUSION_SOLAR_PLUS)
        if is_legacy_fsp_entry(entry.data)
    ]
    if not legacy:
        ir.async_delete_issue(hass, DOMAIN, ISSUE_FSP_V2_MIGRATION)
        return

    _LOGGER.warning(
        "%d legacy FusionSolarPlus v2 config entr(ies) are awaiting migration",
        len(legacy),
    )
    ir.async_create_issue(
        hass,
        DOMAIN,
        ISSUE_FSP_V2_MIGRATION,
        is_fixable=True,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_FSP_V2_MIGRATION,
        translation_placeholders={
            "count": str(len(legacy)),
            "entries": "\n".join(f"- `{item.title}`" for item in legacy),
        },
        learn_more_url=(
            "https://github.com/giorgioparri/huawei-fusion-hub#fusionsolarplus-v3"
        ),
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    coordinator: HubCoordinator = hass.data[DOMAIN][entry.entry_id]
    await coordinator.async_stop()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)
