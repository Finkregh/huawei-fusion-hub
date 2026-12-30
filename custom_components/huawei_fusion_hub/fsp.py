"""FusionSolarPlus entity recognition helpers.

FusionSolarPlus v3 creates one config entry and one Home Assistant device per
plant/device, and builds entity unique_ids as ``{device_id}_{key}``.  The key
is generated from the integration's descriptors: semantic strings for v3
(``pv1_power``, ``module_1_bp_1_voltage``, ``flow_solar_power`` …) while v2
used numeric signal ids for several device types and stored a generic device
type in the device model (``Inverter``, ``Battery``, ``Power Sensor``,
``Plant``, ``SmartAssistant``).

v3 replaces those generic model strings with hardware models such as
``SUN2000-12K-MAP0`` or ``LUNA2000-10KW-C1`` and renames many unique_id keys,
so the hub cannot recognise device roles from the model alone.  Instead of
hardcoding plant names, serial numbers or hardware models, this module derives
each device's role from the *shape* of the keys generated for it:

* plant - energy/flow/ratio keys (``dailyEnergy``, ``flow_solar_power`` …)
* battery - per-module and pack keys (``module_1_*``) and numeric signal ids
* inverter - PV string, optimizer and inverter status/yield keys
* EMMA/Smart Assistant - EMMA configuration and energy-flow keys
* power sensor - meter status, signed energy and DTSU/iAcMeter keys
* backup box - backup-load voltage and grid phase keys

The returned role names are the same device-type strings the legacy v2
matching used, so mapping.py patterns of the form ``Role:key`` work for both
generations.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Iterable, Mapping

ROLE_BACKUP_BOX = "BackupBox"
ROLE_BATTERY = "Battery"
ROLE_EMMA = "SmartAssistant"
ROLE_INVERTER = "Inverter"
ROLE_PLANT = "Plant"
ROLE_POWER_SENSOR = "Power Sensor"

_LEGACY_ROLES = {
    "inverter": ROLE_INVERTER,
    "battery": ROLE_BATTERY,
    "power sensor": ROLE_POWER_SENSOR,
    "powersensor": ROLE_POWER_SENSOR,
    "plant": ROLE_PLANT,
    "smartassistant": ROLE_EMMA,
    "smart assistant": ROLE_EMMA,
    "backupbox": ROLE_BACKUP_BOX,
    "backup box": ROLE_BACKUP_BOX,
    "backup_box": ROLE_BACKUP_BOX,
}

_BACKUP_BOX_KEYS = {
    "grid_a_phase_voltage",
    "grid_b_phase_voltage",
    "grid_c_phase_voltage",
    "phase_a_voltage_of_backup_load",
    "phase_b_voltage_of_backup_load",
    "phase_c_voltage_of_backup_load",
    "internal_ambient_temperature",
}

_EMMA_KEYS = {
    "forward_active_energy",
    "reverse_active_energy",
    "peak_shaving",
    "backup_power_soc_for_peak_shaving",
    "peak_power",
    "allowed_ac_charge_power",
    "working_mode",
    "charge_from_ac",
    "grid_charge_cutoff_soc",
    "active_power_control_mode",
    "max_grid_feed_in_power",
    "maximum_mains_power",
    "pv_power_priority",
    "active_power_pa",
    "active_power_pb",
    "active_power_pc",
}

_POWER_SENSOR_KEYS = {
    "meter_status",
    "positive_active_energy",
    "negative_active_energy",
    "phase_a_active_power",
    "phase_b_active_power",
    "phase_c_active_power",
    "ab_line_voltage",
    "bc_line_voltage",
    "ca_line_voltage",
    "communication_status",
    "comm_status",
    "meter_data_source",
    "rs485_2_port_mode",
    "wifi_signal_strength",
    "signal_strength",
}

_PLANT_KEYS = {
    "realtimepower",
    "monthenergy",
    "cumulativeenergy",
    "dailyincome",
    "dailyenergy",
    "yearenergy",
    "totalselfuseenergy",
    "dailyuseenergy",
    "pvselfconsumptionenergy",
    "totalfeedinenergy",
    "totalgridimportenergy",
    "totalconsumptionenergy",
    "gridimportratio",
    "pvselfconsumptionratio",
    "pvselfconsumptionratiobyproduction",
    "flow_solar_power",
    "flow_battery_power",
    "flow_load_power",
    "flow_grid_power",
    "daily_production_energy",
    "daily_feed_in_ratio",
    "daily_generator_energy",
    "daily_business_generator_energy",
    "daily_generator_ratio",
    "daily_business_generator_ratio",
}

_INVERTER_KEYS = {
    "active_power",
    "cumulative_energy",
    "daily_energy",
    "grid_frequency",
    "grid_phase_a_current",
    "grid_phase_b_current",
    "grid_phase_c_current",
    "grid_voltage",
    "insulation_resistance",
    "internal_temperature",
    "inverter_efficiency",
    "inverter_rated_power",
    "inverter_startup_time",
    "inverter_shutdown_time",
    "inverter_status",
    "output_mode",
    "output_reactive_power",
    "phase_a_voltage",
    "phase_b_voltage",
    "phase_c_voltage",
    "power_factor",
}

_PV_KEY = re.compile(r"^pv\d+_(voltage|current|power)$")


def fsp_unique_id_key(
    unique_id: str | None,
    identifiers: Iterable[tuple[str, str]] | None,
) -> str:
    """Return the descriptor key part of an FSP ``{device_id}_{key}`` unique_id."""
    if not unique_id:
        return ""
    for domain, identifier in identifiers or ():
        if domain != "fusionsolarplus":
            continue
        prefix = f"{identifier}_"
        if unique_id.startswith(prefix):
            return unique_id[len(prefix) :]
    return ""


def classify_fsp_role(
    model: str | None,
    keys: Iterable[str],
) -> str | None:
    """Derive the FSP device role from its legacy model or generated entity keys."""
    legacy = _LEGACY_ROLES.get((model or "").strip().lower())
    if legacy:
        return legacy

    normalized = {key.lower() for key in keys if key}
    if not normalized:
        return None

    if normalized & _BACKUP_BOX_KEYS:
        return ROLE_BACKUP_BOX
    if normalized & _EMMA_KEYS:
        return ROLE_EMMA
    if normalized & _POWER_SENSOR_KEYS or any(
        key.startswith(("dtsu_", "iacmeter")) for key in normalized
    ):
        return ROLE_POWER_SENSOR
    if any(key.startswith("module_") or key.isdigit() for key in normalized):
        return ROLE_BATTERY
    if normalized & _PLANT_KEYS or any(
        key.startswith(("prev_month_", "month_", "year_", "lifetime_"))
        for key in normalized
    ):
        return ROLE_PLANT
    if (
        normalized & _INVERTER_KEYS
        or any(key.startswith("opt_") for key in normalized)
        or any(_PV_KEY.match(key) for key in normalized)
    ):
        return ROLE_INVERTER
    return None


# Keys reused by more than one FSP v3 device type. They cannot determine a
# role on their own, so a device-less orphan entity is not guessed from them.
_AMBIGUOUS_ROLE_KEYS = {
    "active_power",
    "reactive_power",
    "power_factor",
    "phase_a_voltage",
    "phase_b_voltage",
    "phase_c_voltage",
    "phase_a_current",
    "phase_b_current",
    "phase_c_current",
    "grid_frequency",
}


def classify_fsp_orphan_unique_id(unique_id: str | None) -> str | None:
    """Classify a device-less FSP v3 entity from an unambiguous key suffix.

    Some migrated entities lose their device link (``device_id`` is None).
    Their unique_id still is ``{device_id}_{key}``; try every suffix after an
    underscore and accept only an unambiguous role. Numeric signal ids and
    keys shared across roles are ignored rather than guessed.
    """
    if not unique_id:
        return None
    roles: set[str] = set()
    for index, char in enumerate(unique_id):
        if char != "_":
            continue
        key = unique_id[index + 1 :]
        if not key or key.isdigit() or key.lower() in _AMBIGUOUS_ROLE_KEYS:
            continue
        role = classify_fsp_role(None, [key])
        if role:
            roles.add(role)
    return roles.pop() if len(roles) == 1 else None


def build_fsp_role_map(
    records: Iterable[
        tuple[str | None, str | None, str | None, Iterable[tuple[str, str]] | None]
    ],
) -> dict[str | None, str | None]:
    """Classify each FSP device from all of its generated entity keys.

    ``records`` yields ``(device_id, unique_id, device_model, identifiers)``
    for every FSP sensor entity in the registry.
    """
    keys_by_device: dict[str | None, set[str]] = defaultdict(set)
    model_by_device: dict[str | None, str | None] = {}
    for device_id, unique_id, model, identifiers in records:
        key = fsp_unique_id_key(unique_id, identifiers)
        if not key:
            continue
        keys_by_device[device_id].add(key)
        model_by_device[device_id] = model
    return {
        device_id: classify_fsp_role(model_by_device.get(device_id), keys)
        for device_id, keys in keys_by_device.items()
    }


def build_fsp_orphan_role_map(
    records: Iterable[
        tuple[str | None, str | None, str | None, Iterable[tuple[str, str]] | None]
    ],
    device_roles: Mapping[str | None, str | None],
) -> dict[str, str]:
    """Classify the device-less FSP entities, as ``{unique_id: role}``.

    The unique_id still starts with the id of the lost device, so entities are
    grouped by that prefix instead of being judged one key at a time. A group
    takes the role of a sibling that is still linked, or the role its own keys
    add up to. Numeric signal ids and ambiguous keys never decide a role, but
    they do inherit the one of their group.
    """
    orphans: dict[str, set[str]] = defaultdict(set)
    linked_roles: dict[str, str] = {}
    for device_id, unique_id, _model, _identifiers in records:
        if not unique_id:
            continue
        prefix, _, key = unique_id.partition("_")
        if device_id is None:
            orphans[prefix].add(key)
        elif role := device_roles.get(device_id):
            linked_roles[prefix] = role

    result: dict[str, str] = {}
    for prefix, keys in orphans.items():
        telling = {
            key
            for key in keys
            if not key.isdigit() and key.lower() not in _AMBIGUOUS_ROLE_KEYS
        }
        group_role = linked_roles.get(prefix) or classify_fsp_role(None, telling)
        for key in keys:
            unique_id = f"{prefix}_{key}"
            role = group_role or classify_fsp_orphan_unique_id(unique_id)
            if role:
                result[unique_id] = role
    return result
