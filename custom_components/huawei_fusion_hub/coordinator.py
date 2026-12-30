"""Coordinator: discovers source entities, resolves values by priority."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from time import monotonic
from typing import Any

from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.entity_registry import RegistryEntryDisabler
from homeassistant.helpers.event import (
    async_call_later,
    async_track_state_change_event,
)
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util.unit_conversion import (
    EnergyConverter,
    PowerConverter,
    ReactiveEnergyConverter,
    TemperatureConverter,
)

from .const import (
    CONF_AGGREGATE_CONTROLS,
    CONF_BATTERY_CAPACITY,
    CONF_DERIVED_SENSORS,
    CONF_NOTIFY_ON_DISCONNECT,
    CONF_OVERRIDES,
    CONF_PRIORITY,
    CONF_RESERVE_SOC,
    CONTROL_DOMAINS,
    DEFAULT_BATTERY_CAPACITY,
    DEFAULT_DERIVED_SENSORS,
    DEFAULT_RESERVE_SOC,
    DERIVED_KEYS,
    DEVICE_NAMES,
    DOMAIN,
    ENTITY_PREFIX,
    ISSUE_DISABLED_FALLBACK_ENTITIES,
    ISSUE_DISABLED_SOURCE_ENTITIES,
    ISSUE_STALE_HUB_ENTITIES,
    KEY_BATTERY_CAPACITY,
    KEY_BATTERY_POWER,
    KEY_BATTERY_SOC,
    SIGNAL_CONTROLS_CHANGED,
    SIGNAL_NEW_KEYS,
    SOURCE_FUSION_SOLAR_PLUS,
    SOURCE_NAMES,
    SOURCE_OFFLINE_THRESHOLD,
    STORAGE_KEY,
    STORAGE_VERSION,
)
from .derived import BatteryRuntimeEstimator
from .fsp import build_fsp_orphan_role_map, build_fsp_role_map
from .mapping import (
    CONTROL_DEFS,
    SENSOR_DEFS,
    SENSOR_DEFS_BY_KEY,
    HubSensorDef,
)
from .notifications import get_texts

_LOGGER = logging.getLogger(__name__)

BAD_STATES = ("unavailable", "unknown", None, "")


def _as_float(resolved) -> float | None:
    """Numeric value of a ResolvedValue, or None when missing/non-numeric."""
    if resolved is None or resolved.value is None:
        return None
    try:
        return float(resolved.value)
    except TypeError, ValueError:
        return None


@dataclass
class ResolvedValue:
    value: Any
    source: str | None
    source_entity: str | None


@dataclass
class CandidateDiff:
    """What changed between two discovery passes.

    Kept free of Home Assistant objects so the rediscovery logic can be
    exercised directly in the test suite.
    """

    new_keys: list[str]
    gained: list[str]
    dropped: list[str]
    lost_sources: dict[str, list[str]]
    changed: bool

    @property
    def has_losses(self) -> bool:
        return bool(self.dropped or self.lost_sources)


def diff_candidates(
    old: dict[str, dict[str, str]],
    new: dict[str, dict[str, str]],
) -> CandidateDiff:
    """Compare two candidate mappings.

    `changed` is true whenever any resolved entity_id moved, including the
    case where a source entity was merely renamed: that produces no new,
    gained or dropped key, but it does invalidate the state subscriptions.
    """
    return CandidateDiff(
        new_keys=[k for k in new if k not in old],
        gained=[k for k in new if k in old and set(new[k]) - set(old[k])],
        dropped=[k for k in old if k not in new],
        lost_sources={
            k: sorted(set(old[k]) - set(new[k]))
            for k in old
            if k in new and set(old[k]) - set(new[k])
        },
        changed=old != new,
    )


def disabled_candidate_report(
    candidates: dict[str, dict[str, str]],
    disabled_by: dict[str, RegistryEntryDisabler | None],
) -> dict[str, dict[str, str]]:
    """Canonical keys whose resolved source entity is disabled in the registry.

    A registry entry with `disabled_by` set never gets an entity object, so it
    has no state at all - not `unknown`, simply absent. The hub discovers by
    registry, so such an entity stays a candidate forever while never being
    readable: a dead failover path rather than a value that comes and goes.
    Especially relevant because source integrations ship most non-aggregate
    registers disabled by default, so a mapping that looks complete can have no
    working source on a fresh install.

    Kept free of Home Assistant objects so it can be exercised directly.
    """
    report = {
        key: {
            source: entity_id
            for source, entity_id in per_source.items()
            if disabled_by.get(entity_id) is RegistryEntryDisabler.INTEGRATION
        }
        for key, per_source in candidates.items()
    }
    return {key: per_source for key, per_source in report.items() if per_source}


# canonical keys of a single battery pack: battery_unit_<u>_pack_<p>_<field>
_PACK_KEY = re.compile(r"^(battery_unit_\d+_pack_\d+)_")


def absent_pack_keys(
    candidates: dict[str, dict[str, str]],
    disabled_by: dict[str, RegistryEntryDisabler | None],
) -> set[str]:
    """Keys of battery packs that no source shows as installed.

    Huawei Solar registers the entities of packs 1 to 3 for every LUNA2000
    unit, all disabled, whatever the number of modules actually fitted, and
    exposes no register with the pack count. A pack is therefore taken as
    installed only when at least one of its candidates, in any source, is
    enabled: FusionSolarPlus creates entities only for the modules the cloud
    sees. A pack with every candidate disabled stays out of the repairs, which
    would otherwise offer to enable the registers of a module that does not
    exist. The cost: with Huawei Solar as the only source no pack is ever
    reported, since all of its pack entities start disabled.

    Kept free of Home Assistant objects so it can be exercised directly.
    """
    installed: dict[str, bool] = {}
    for key, per_source in candidates.items():
        match = _PACK_KEY.match(key)
        if not match:
            continue
        enabled = any(
            disabled_by.get(entity_id) is None for entity_id in per_source.values()
        )
        installed[match.group(1)] = installed.get(match.group(1), False) or enabled
    return {
        key
        for key in candidates
        if (match := _PACK_KEY.match(key)) and not installed[match.group(1)]
    }


def critical_disabled_candidates(
    candidates: dict[str, dict[str, str]],
    disabled: dict[str, dict[str, str]],
) -> dict[str, dict[str, str]]:
    """Keys where *every* configured source is disabled, so no value can resolve.

    Distinguishes "a fallback lane is dead" from "this key has no working source
    at all". Only the second kind costs the user a value today, so the repair
    flow offers it as the conservative choice; the rest is opt-in.
    """
    return {
        key: per_source
        for key, per_source in disabled.items()
        if key in candidates and set(candidates[key]) <= set(per_source)
    }


def _distinct_ids(report: dict[str, dict[str, str]]) -> list[str]:
    """The source entity IDs of a report, ordered and without duplicates."""
    seen: dict[str, None] = {}
    for entity_id in (
        entity_id for per_source in report.values() for entity_id in per_source.values()
    ):
        seen.setdefault(entity_id, None)
    return list(seen)


class HubCoordinator(DataUpdateCoordinator[dict[str, ResolvedValue]]):
    """Event-driven coordinator over already-existing HA entities."""

    def __init__(self, hass: HomeAssistant, entry, hub_device_id: str) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=None)
        self.entry = entry
        # registry id of the hub device, which the sub-devices link to
        self.hub_device_id = hub_device_id
        self.priority: list[str] = entry.options.get(
            CONF_PRIORITY, entry.data.get(CONF_PRIORITY, [])
        )
        self.notify_on_disconnect: bool = entry.options.get(
            CONF_NOTIFY_ON_DISCONNECT,
            entry.data.get(CONF_NOTIFY_ON_DISCONNECT, True),
        )
        self.aggregate_controls: bool = entry.options.get(
            CONF_AGGREGATE_CONTROLS,
            entry.data.get(CONF_AGGREGATE_CONTROLS, False),
        )
        self.derived_enabled: bool = entry.options.get(
            CONF_DERIVED_SENSORS,
            entry.data.get(CONF_DERIVED_SENSORS, DEFAULT_DERIVED_SENSORS),
        )
        self.estimator: BatteryRuntimeEstimator | None = None
        if self.derived_enabled:
            self.estimator = BatteryRuntimeEstimator(
                reserve_soc=float(
                    entry.options.get(
                        CONF_RESERVE_SOC,
                        entry.data.get(CONF_RESERVE_SOC, DEFAULT_RESERVE_SOC),
                    )
                ),
                capacity_override=float(
                    entry.options.get(
                        CONF_BATTERY_CAPACITY,
                        entry.data.get(CONF_BATTERY_CAPACITY, DEFAULT_BATTERY_CAPACITY),
                    )
                ),
            )
        # control_key -> {source: entity_id} (switch/select proxies)
        self.control_candidates: dict[str, dict[str, str]] = {}
        # canonical_key -> {source: entity_id}
        self.candidates: dict[str, dict[str, str]] = {}
        # source -> set of its mapped entity_ids
        self.source_entities: dict[str, set[str]] = {}
        # canonical_key -> {source: entity_id} for candidates whose registry
        # entry is disabled, i.e. readable by nobody
        self.disabled_candidates: dict[str, dict[str, str]] = {}

        # source -> bool (last known availability)
        self.source_available: dict[str, bool] = {}
        # sources for which an offline alert was actually fired this runtime;
        # online alerts fire only for these, so HA restarts (where sources
        # start unavailable and come up later) stay silent
        self._alerted_offline: set[str] = set()
        self._unsub = None
        self._unsub_registry = None
        self._rediscover_cancel = None
        self._store = Store(
            hass, STORAGE_VERSION, STORAGE_KEY.format(entry_id=entry.entry_id)
        )
        self._store_data: dict = {}

    # ------------------------------------------------------------
    # Discovery
    # ------------------------------------------------------------
    def discover(self) -> None:
        """Scan entity registry and resolve candidate entities per canonical key."""
        registry = er.async_get(self.hass)
        device_registry = dr.async_get(self.hass)
        overrides: dict[str, dict[str, str]] = self.entry.options.get(
            CONF_OVERRIDES, {}
        )

        # index registry entries by platform (source domain),
        # each entry paired with its device model (for FSP disambiguation).
        # FusionSolarPlus v3 replaced the v2 device-type models with
        # hardware models, so derive each FSP device's role from the shape
        # of its generated unique_id keys instead.
        fsp_roles, fsp_orphan_roles = self._fsp_role_maps(registry, device_registry)
        by_source: dict[str, list[tuple[er.RegistryEntry, str]]] = {
            s: [] for s in self.priority
        }
        for entity in registry.entities.values():
            if entity.platform in by_source and entity.domain == "sensor":
                if entity.platform == SOURCE_FUSION_SOLAR_PLUS:
                    model = (
                        fsp_roles.get(entity.device_id)
                        or fsp_orphan_roles.get(entity.unique_id)
                        or ""
                    )
                else:
                    model = ""
                    if entity.device_id:
                        device = device_registry.async_get(entity.device_id)
                        if device and device.model:
                            model = device.model
                by_source[entity.platform].append((entity, model))

        # entity_id -> disabled_by, for the report after matching
        disabled_by = {
            entity.entity_id: entity.disabled_by
            for entity in registry.entities.values()
        }

        self.candidates = {}
        self.source_entities = {s: set() for s in self.priority}

        for sensor_def in SENSOR_DEFS:
            per_source: dict[str, str] = {}
            for source in self.priority:
                # explicit user override wins
                override = overrides.get(sensor_def.key, {}).get(source)
                if override:
                    per_source[source] = override
                    self.source_entities[source].add(override)
                    continue
                entity_id = self._match(sensor_def, source, by_source.get(source, []))
                if entity_id:
                    per_source[source] = entity_id
                    self.source_entities[source].add(entity_id)
            if per_source:
                self.candidates[sensor_def.key] = per_source

        # --- controls (switch/select proxies), opt-in ---
        self.control_candidates = {}
        if self.aggregate_controls:
            by_source_ctl: dict[str, list[tuple[er.RegistryEntry, str]]] = {
                s: [] for s in self.priority
            }
            for entity in registry.entities.values():
                if (
                    entity.platform in by_source_ctl
                    and entity.domain in CONTROL_DOMAINS
                ):
                    if entity.platform == SOURCE_FUSION_SOLAR_PLUS:
                        model = (
                            fsp_roles.get(entity.device_id)
                            or fsp_orphan_roles.get(entity.unique_id)
                            or ""
                        )
                    else:
                        model = ""
                        if entity.device_id:
                            device = device_registry.async_get(entity.device_id)
                            if device and device.model:
                                model = device.model
                    by_source_ctl[entity.platform].append((entity, model))
            for control_def in CONTROL_DEFS:
                per_source: dict[str, str] = {}
                for source in self.priority:
                    entity_id = self._match(
                        control_def, source, by_source_ctl.get(source, [])
                    )
                    if entity_id:
                        per_source[source] = entity_id
                if per_source:
                    self.control_candidates[control_def.key] = per_source

        all_candidates = {**self.candidates, **self.control_candidates}
        absent = absent_pack_keys(all_candidates, disabled_by)
        self.disabled_candidates = disabled_candidate_report(
            {k: v for k, v in all_candidates.items() if k not in absent},
            disabled_by,
        )
        self._report_disabled_candidates()
        self._report_stale_entities(registry)

        _LOGGER.debug(
            "Discovery result: %d sensors, %d controls",
            len(self.candidates),
            len(self.control_candidates),
        )

    def _fsp_role_maps(
        self, registry, device_registry
    ) -> tuple[dict[str | None, str | None], dict[str, str]]:
        """Infer the FusionSolarPlus roles from the entity keys.

        Returns one role per FSP device, and one per unique_id for the entities
        that have no device, as happens while FusionSolarPlus migrates to v3.
        """
        records = []
        for entity in registry.entities.values():
            if entity.platform != SOURCE_FUSION_SOLAR_PLUS or entity.domain != "sensor":
                continue
            device = (
                device_registry.async_get(entity.device_id)
                if entity.device_id
                else None
            )
            records.append(
                (
                    entity.device_id,
                    entity.unique_id,
                    device.model if device else None,
                    device.identifiers if device else None,
                )
            )
        roles = build_fsp_role_map(records)
        return roles, build_fsp_orphan_role_map(records, roles)

    @staticmethod
    def _match(
        sensor_def: HubSensorDef,
        source: str,
        entities: list[tuple[er.RegistryEntry, str]],
    ) -> str | None:
        """Two-layer, language-independent matching.

        Layer 1 (primary): unique_id patterns from mapping.py. A pattern
        matches when the unique_id equals it or ends with "_pattern" /
        "-pattern" (case-insensitive). "Model:pattern" syntax restricts
        the match to entities whose device model equals Model (needed
        for FusionSolarPlus, which reuses numeric signal ids across
        device types; for FSP v3 the "model" is the role inferred from
        the generated unique_id keys). When both the definition and the
        registry entry declare a device class, they must agree.

        Layer 2 (fallback): same logic against object_ids, for older
        source versions with different unique_id schemes. For FSP the
        fallback is restricted to the roles named by that definition's
        unique_id patterns, so a legacy entity ID on another device type
        (for example EMMA phase A voltage) can never satisfy an inverter
        sensor.
        """

        allowed_roles = {
            raw_pattern.partition(":")[0].lower()
            for raw_pattern in sensor_def.matchers.get(source, [])
            if ":" in raw_pattern
        }

        def _find(patterns: list[str], attr: str) -> str | None:
            for raw_pattern in patterns:
                if ":" in raw_pattern:
                    model_req, _, pattern = raw_pattern.partition(":")
                else:
                    model_req, pattern = None, raw_pattern
                pattern = pattern.lower()
                matches: list[tuple[int, str]] = []
                for entity, model in entities:
                    if model_req:
                        if not model.lower().startswith(model_req.lower()):
                            continue
                    elif (
                        attr == "object_id"
                        and source == SOURCE_FUSION_SOLAR_PLUS
                        and allowed_roles
                        and model.lower() not in allowed_roles
                    ):
                        continue
                    if attr == "unique_id":
                        haystack = (entity.unique_id or "").lower()
                    else:
                        haystack = entity.entity_id.split(".", 1)[1].lower()
                    if not (
                        haystack == pattern
                        or haystack.endswith(f"_{pattern}")
                        or haystack.endswith(f"-{pattern}")
                    ):
                        continue
                    # device_class check removed: HA stores class as enum, string comparison unreliable
                    matches.append((len(haystack), entity.entity_id))
                if matches:
                    # shortest haystack wins: "SER_active_power" beats
                    # "SER_power_meter_active_power" for "active_power"
                    return sorted(matches)[0][1]
            return None

        result = _find(sensor_def.matchers.get(source, []), "unique_id")
        if result:
            return result
        return _find(sensor_def.fallbacks.get(source, []), "object_id")

    # ------------------------------------------------------------
    # Runtime
    # ------------------------------------------------------------
    async def async_start(self) -> None:
        # Load persisted state before the first discovery/refresh, so a
        # source that was offline before a Home Assistant restart is still
        # recognized as such: the recovery notification fires when it comes
        # back, instead of being mistaken for the silent startup transition.
        self._store_data = await self._store.async_load() or {}
        self._alerted_offline = set(self._store_data.get("alerted_offline", []))

        self.discover()
        self._subscribe_states()
        self._refresh_data()

        # rediscover when new source entities appear in the registry
        # (e.g. a source integration is installed or re-added later)
        self._unsub_registry = self.hass.bus.async_listen(
            er.EVENT_ENTITY_REGISTRY_UPDATED, self._handle_registry_event
        )

        # before the summary: on a fresh install the config flow has just
        # introduced the estimates, so only an upgrade deserves a notice
        await self._maybe_notify_derived()
        await self._maybe_notify_initial_summary()

    async def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        if self._unsub_registry:
            self._unsub_registry()
            self._unsub_registry = None
        if self._rediscover_cancel:
            self._rediscover_cancel()
            self._rediscover_cancel = None

    def _subscribe_states(self) -> None:
        if self._unsub:
            self._unsub()
            self._unsub = None
        tracked = sorted(
            {eid for sources in self.candidates.values() for eid in sources.values()}
        )
        if tracked:
            self._unsub = async_track_state_change_event(
                self.hass, tracked, self._handle_state_change
            )

    # ------------------------------------------------------------
    # Discovery notifications
    # ------------------------------------------------------------
    def _summary_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for key in self.candidates:
            device = SENSOR_DEFS_BY_KEY[key].device
            counts[device] = counts.get(device, 0) + 1
        return counts

    def _format_counts(self, counts: dict[str, int]) -> str:
        return ", ".join(
            f"{DEVICE_NAMES[device]}: {n}" for device, n in sorted(counts.items())
        )

    def _report_disabled_candidates(self) -> None:
        """Log and raise repairs for source entities the hub can never read.

        Two issues instead of one: a key whose every configured source is disabled
        has no value at all (a problem), while a disabled entity that merely shadows
        a working source is a dead fallback lane (worth knowing, not urgent). One
        repair each means one click each, and the second can simply be ignored.

        Runs on every discovery pass, so enabling an entity clears the repairs at
        the next rediscovery and disabling one raises them again.
        """
        critical = critical_disabled_candidates(
            self.candidates, self.disabled_candidates
        )
        critical_ids = _distinct_ids(critical)
        fallback_ids = [
            entity_id
            for entity_id in _distinct_ids(self.disabled_candidates)
            if entity_id not in set(critical_ids)
        ]

        if not critical_ids and not fallback_ids:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_DISABLED_SOURCE_ENTITIES)
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_DISABLED_FALLBACK_ENTITIES)
            return

        _LOGGER.warning(
            "%d source entit(y/ies) the hub needs are disabled: %d with no working "
            "source left, %d dead fallback lanes",
            len(critical_ids) + len(fallback_ids),
            len(critical_ids),
            len(fallback_ids),
        )
        self._raise_disabled_issue(
            ISSUE_DISABLED_SOURCE_ENTITIES,
            critical_ids,
            critical,
            severity=ir.IssueSeverity.WARNING,
        )
        self._raise_disabled_issue(
            ISSUE_DISABLED_FALLBACK_ENTITIES,
            fallback_ids,
            {
                key: per_source
                for key, per_source in self.disabled_candidates.items()
                if key not in critical
            },
            severity=ir.IssueSeverity.WARNING,
        )

    def _raise_disabled_issue(
        self,
        issue_id: str,
        entity_ids: list[str],
        report: dict[str, dict[str, str]],
        *,
        severity: ir.IssueSeverity,
    ) -> None:
        """Create one repair listing `entity_ids`, or clear it when empty."""
        if not entity_ids:
            ir.async_delete_issue(self.hass, DOMAIN, issue_id)
            return

        entries = [
            f"`{entity_id}` — {SOURCE_NAMES.get(source, source)}, key `{key}`"
            for key, per_source in sorted(report.items())
            for source, entity_id in sorted(per_source.items())
        ]
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            issue_id,
            is_fixable=True,
            severity=severity,
            translation_key=issue_id,
            # repair data is limited to str/int/float/None: ship the entity IDs
            # newline-joined, the flow splits them again
            data={"entities": "\n".join(entity_ids)},
            translation_placeholders={
                "count": str(len(entity_ids)),
                "keys": str(len(report)),
                "entities": "\n".join(f"- {item}" for item in entries),
            },
            learn_more_url=(
                "https://github.com/giorgioparri/huawei-fusion-hub"
                "#disabled-source-entities"
            ),
        )

    def _report_stale_entities(self, registry) -> None:
        """Raise a repair for hub entities no configured source can feed.

        FusionSolarPlus v3 stopped publishing some values the hub used to
        map (for example unit/pack serial numbers and firmware versions).
        After the upgrade the affected hub registry entries remain, enabled
        but permanently unavailable. List them so the user can remove the
        dead entities or ignore the issue; never delete anything silently.
        """
        if SOURCE_FUSION_SOLAR_PLUS not in self.priority:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_STALE_HUB_ENTITIES)
            return

        stale = sorted(
            entity.entity_id
            for entity in er.async_entries_for_config_entry(
                registry, self.entry.entry_id
            )
            if entity.domain == "sensor"
            and entity.disabled_by is None
            and entity.unique_id.startswith(f"{ENTITY_PREFIX}_")
            and (key := entity.unique_id[len(ENTITY_PREFIX) + 1 :])
            in SENSOR_DEFS_BY_KEY
            and key not in DERIVED_KEYS
            and key not in self.candidates
        )
        if not stale:
            ir.async_delete_issue(self.hass, DOMAIN, ISSUE_STALE_HUB_ENTITIES)
            return

        _LOGGER.warning(
            "%d hub entity/entities have no source after FusionSolarPlus v3: %s",
            len(stale),
            ", ".join(stale),
        )
        ir.async_create_issue(
            self.hass,
            DOMAIN,
            ISSUE_STALE_HUB_ENTITIES,
            is_fixable=True,
            severity=ir.IssueSeverity.WARNING,
            translation_key=ISSUE_STALE_HUB_ENTITIES,
            data={"entities": "\n".join(stale)},
            translation_placeholders={
                "count": str(len(stale)),
                "entities": "\n".join(f"- `{item}`" for item in stale),
            },
            learn_more_url=(
                "https://github.com/giorgioparri/huawei-fusion-hub#fusionsolarplus-v3"
            ),
        )

    async def _maybe_notify_initial_summary(self) -> None:
        if self._store_data.get("summary_shown"):
            return
        per_source = {
            source: sum(1 for c in self.candidates.values() if source in c)
            for source in self.priority
        }
        source_lines = ", ".join(
            f"{SOURCE_NAMES.get(s, s)}: {n}" for s, n in per_source.items()
        )
        texts = get_texts(self.hass)
        self._notify(
            f"{DOMAIN}_summary",
            texts["summary"].format(
                total=len(self.candidates),
                counts=self._format_counts(self._summary_counts()),
                per_source=source_lines,
            ),
        )
        self._store_data["summary_shown"] = True
        await self._store.async_save(self._store_data)

    async def _maybe_notify_derived(self) -> None:
        """Announce the battery estimates once, on the upgrade that adds them."""
        if not self.derived_available:
            return
        if self._store_data.get("derived_notified"):
            return
        if self._store_data.get("summary_shown"):
            self._notify(f"{DOMAIN}_derived", get_texts(self.hass)["derived"])
        self._store_data["derived_notified"] = True
        await self._store.async_save(self._store_data)

    @callback
    def _handle_registry_event(self, event: Event) -> None:
        if event.data.get("action") not in ("create", "update"):
            return
        # On a rename the event carries the *new* entity_id, which is what
        # the registry lookup below needs; "update" also covers a source
        # entity being enabled, disabled or moved to another device.
        entity_id = event.data.get("entity_id", "")
        domain = entity_id.split(".", 1)[0]
        if domain != "sensor" and not (
            self.aggregate_controls and domain in CONTROL_DOMAINS
        ):
            return
        entry = er.async_get(self.hass).async_get(entity_id)
        if not entry or entry.platform not in self.priority:
            return
        # debounce: sources create dozens of entities in a burst
        if self._rediscover_cancel:
            self._rediscover_cancel()
        self._rediscover_cancel = async_call_later(
            self.hass, 10, self._async_rediscover
        )

    async def _async_rediscover(self, _now=None) -> None:
        self._rediscover_cancel = None
        old_candidates = {k: dict(v) for k, v in self.candidates.items()}
        old_controls = {k: dict(v) for k, v in self.control_candidates.items()}
        self.discover()

        diff = diff_candidates(old_candidates, self.candidates)
        new_keys = diff.new_keys
        gained = diff.gained

        # A plain entity_id rename yields no new, gained or dropped key, yet
        # it silently breaks the state listener: that listener is still
        # tracking the old ids, which will never fire again, so the hub
        # sensors freeze on their last value until the next restart.
        # Re-subscribe whenever the resolved ids changed at all, and do it
        # before any early return below.
        if diff.changed:
            self._subscribe_states()
            self._refresh_data()

        # Control proxies keep their own state subscriptions; tell them to
        # re-arm when their mapping moved.
        if self.control_candidates != old_controls:
            async_dispatcher_send(
                self.hass,
                f"{SIGNAL_CONTROLS_CHANGED}_{self.entry.entry_id}",
            )

        # Losses get no persistent notification (a source that went offline
        # is already covered by the availability alerts), but they must be
        # visible somewhere: a renamed source entity that the object_id
        # fallback layer can no longer match shows up here and nowhere else.
        if diff.dropped:
            _LOGGER.warning(
                "Rediscovery: %d key(s) no longer resolve to any source: %s",
                len(diff.dropped),
                ", ".join(sorted(diff.dropped)),
            )
        if diff.lost_sources:
            _LOGGER.warning(
                "Rediscovery: %d key(s) lost a source: %s",
                len(diff.lost_sources),
                "; ".join(
                    f"{k} ({', '.join(v)})"
                    for k, v in sorted(diff.lost_sources.items())
                ),
            )

        if not new_keys and not gained:
            return

        if new_keys:
            async_dispatcher_send(
                self.hass,
                f"{SIGNAL_NEW_KEYS}_{self.entry.entry_id}",
                new_keys,
            )

        # which sources triggered the change
        changed_sources: set[str] = set()
        for k in new_keys:
            changed_sources.update(self.candidates[k])
        for k in gained:
            changed_sources.update(set(self.candidates[k]) - set(old_candidates[k]))
        source_names = ", ".join(
            SOURCE_NAMES.get(s, s) for s in sorted(changed_sources)
        )

        texts = get_texts(self.hass)
        parts = []
        if new_keys:
            counts: dict[str, int] = {}
            for k in new_keys:
                device = SENSOR_DEFS_BY_KEY[k].device
                counts[device] = counts.get(device, 0) + 1
            parts.append(
                texts["rediscovery_new"].format(
                    n=len(new_keys), counts=self._format_counts(counts)
                )
            )
        if gained:
            parts.append(texts["rediscovery_gained"].format(n=len(gained)))
        self._notify(
            f"{DOMAIN}_rediscovery",
            texts["rediscovery"].format(sources=source_names, parts="; ".join(parts)),
        )
        _LOGGER.info(
            "Rediscovery: %d new keys, %d gained fallback (%s)",
            len(new_keys),
            len(gained),
            source_names,
        )

    def _notify(self, notification_id: str, message: str) -> None:
        self.hass.async_create_task(
            self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "notification_id": notification_id,
                    "title": get_texts(self.hass)["title"],
                    "message": message,
                },
            )
        )

    @callback
    def _handle_state_change(self, event: Event) -> None:
        self._refresh_data()

    @callback
    def _refresh_data(self) -> None:
        data: dict[str, ResolvedValue] = {}
        for key, per_source in self.candidates.items():
            data[key] = self._resolve(key, per_source)
        self._update_source_availability()
        self._update_derived(data)
        self.async_set_updated_data(data)

    @property
    def derived_available(self) -> bool:
        """Whether the derived battery estimates can be produced at all."""
        if self.estimator is None:
            return False
        if not {KEY_BATTERY_SOC, KEY_BATTERY_POWER} <= set(self.candidates):
            return False
        return (
            KEY_BATTERY_CAPACITY in self.candidates
            or self.estimator.capacity_override is not None
        )

    def _update_derived(self, data: dict[str, ResolvedValue]) -> None:
        """Feed the runtime estimator with the resolved battery values."""
        if self.estimator is None:
            return

        soc = data.get(KEY_BATTERY_SOC)
        power = data.get(KEY_BATTERY_POWER)
        capacity = data.get(KEY_BATTERY_CAPACITY)

        self.estimator.update(
            monotonic(),
            _as_float(power),
            _as_float(soc),
            _as_float(capacity),
            soc.source if soc else None,
        )

    def _resolve(self, key: str, per_source: dict[str, str]) -> ResolvedValue:
        sensor_def = SENSOR_DEFS_BY_KEY[key]
        for source in self.priority:
            entity_id = per_source.get(source)
            if not entity_id:
                continue
            state = self.hass.states.get(entity_id)
            if state is None or state.state in BAD_STATES:
                continue
            value = self._normalize(sensor_def, state)
            if value is not None:
                return ResolvedValue(value, source, entity_id)
        return ResolvedValue(None, None, None)

    @staticmethod
    def _normalize(sensor_def: HubSensorDef, state) -> Any:
        """Convert source value to the canonical unit (W, kWh, °C)."""
        raw = state.state
        try:
            value = float(raw)
        except ValueError, TypeError:
            return raw  # non-numeric passthrough (e.g. status strings)

        src_unit = state.attributes.get("unit_of_measurement")
        dst_unit = sensor_def.unit
        if not src_unit or not dst_unit or src_unit == dst_unit:
            return value
        # reactive power is not covered by HA unit converters
        if dst_unit == "var" and src_unit in ("kvar", "kVar"):
            return round(value * 1000, 1)
        try:
            for converter in (
                PowerConverter,
                EnergyConverter,
                ReactiveEnergyConverter,
                TemperatureConverter,
            ):
                if (
                    src_unit in converter.VALID_UNITS
                    and dst_unit in converter.VALID_UNITS
                ):
                    return round(converter.convert(value, src_unit, dst_unit), 3)
        except Exception:  # unit conversion is best-effort, never fatal
            _LOGGER.debug(
                "Unit conversion failed for %s: %s -> %s",
                state.entity_id,
                src_unit,
                dst_unit,
            )
        return value

    # ------------------------------------------------------------
    # Source availability + alerts
    # ------------------------------------------------------------
    def _update_source_availability(self) -> None:
        for source, entity_ids in self.source_entities.items():
            if not entity_ids:
                continue
            unavailable = 0
            for entity_id in entity_ids:
                state = self.hass.states.get(entity_id)
                if state is None or state.state in BAD_STATES:
                    unavailable += 1
            available = (unavailable / len(entity_ids)) < SOURCE_OFFLINE_THRESHOLD
            previous = self.source_available.get(source)
            self.source_available[source] = available

            if previous is True and not available:
                self._alerted_offline.add(source)
                self._persist_alerted_offline()
                self._fire_alert(source, offline=True)
            elif available and source in self._alerted_offline:
                # Recovery. previous is usually False (offline seen earlier
                # this runtime), but after a Home Assistant restart the
                # in-memory `previous` is None even though the source was
                # genuinely offline before the restart — the persisted
                # `alerted_offline` flag is what lets us recognize this as
                # a real recovery instead of the silent startup transition.
                self._alerted_offline.discard(source)
                self._persist_alerted_offline()
                self._fire_alert(source, offline=False)

    def _persist_alerted_offline(self) -> None:
        self._store_data["alerted_offline"] = sorted(self._alerted_offline)
        self.hass.async_create_task(self._store.async_save(self._store_data))

    def _fire_alert(self, source: str, offline: bool) -> None:
        name = SOURCE_NAMES.get(source, source)
        texts = get_texts(self.hass)
        self.hass.bus.async_fire(
            f"{DOMAIN}_source_{'offline' if offline else 'online'}",
            {"source": source, "name": name},
        )
        if not self.notify_on_disconnect:
            return
        if offline:
            self._notify(
                f"{DOMAIN}_{source}_offline",
                texts["offline"].format(name=name),
            )
        else:
            self.hass.async_create_task(
                self.hass.services.async_call(
                    "persistent_notification",
                    "dismiss",
                    {"notification_id": f"{DOMAIN}_{source}_offline"},
                )
            )
            self._notify(
                f"{DOMAIN}_{source}_online",
                texts["online"].format(name=name),
            )
