<p align="center">
      <img src="https://cdn.jsdelivr.net/gh/giorgioparri/huawei-fusion-hub@HEAD/custom_components/huawei_fusion_hub/brand/icon@2x.png" alt="Huawei Fusion Hub" width="120">
</p>

# Huawei Fusion Hub — Home Assistant Custom Integration

[![hacs_badge](https://img.shields.io/badge/HACS-Default-orange.svg)](https://github.com/hacs/default)
[![GitHub Release](https://img.shields.io/github/release/giorgioparri/huawei-fusion-hub.svg)](https://github.com/giorgioparri/huawei-fusion-hub/releases)
[![Validate](https://github.com/giorgioparri/huawei-fusion-hub/actions/workflows/validate.yml/badge.svg)](https://github.com/giorgioparri/huawei-fusion-hub/actions/workflows/validate.yml)
[![License](https://img.shields.io/github/license/giorgioparri/huawei-fusion-hub.svg)](https://github.com/giorgioparri/huawei-fusion-hub/blob/main/LICENSE)

[![Open your Home Assistant instance and open a repository inside the Home Assistant Community Store.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=giorgioparri&repository=huawei-fusion-hub&category=integration)

A [Home Assistant](https://www.home-assistant.io/) integration that aggregates data from up to three Huawei solar monitoring integrations — **Huawei Solar** (local Modbus), **FusionSolar** (Kiosk/OpenAPI) and **FusionSolarPlus** — into a single, stable set of `sensor.hf_hub_*` entities with automatic priority-based failover.

> [!WARNING]
> **Do not migrate to FusionSolarPlus v3 yet.** FusionSolarPlus 3.0.0 changes the device models and unique IDs this integration uses to recognise its entities. After the migration many hub sensors lose FusionSolarPlus as a source, even if you keep your entity IDs; with the new v3 entity names, a few can read the wrong entity. Huawei Solar and FusionSolar sources are not affected.
>
> Stay on FusionSolarPlus 2.3.6 until a compatible release of Huawei Fusion Hub is out. If you have already updated but **not** confirmed the migration under **Settings → Repairs**, reinstall 2.3.6 from HACS (**Redownload**, then pick the version) and restart Home Assistant. If you have already migrated, going back requires a backup made before the migration.

> **Why this exists:** the local Modbus connection ([Huawei Solar](https://github.com/wlcrs/huawei_solar)) is the most reactive and accurate source, but occasionally drops. The cloud sources ([FusionSolar](https://github.com/tijsverkoyen/HomeAssistant-FusionSolar), [FusionSolarPlus](https://github.com/JortvanSchijndel/FusionSolarPlus)) are more resilient but slower. This hub sits in front of all three and always serves the best available value — so your automations keep running regardless of which source is up.

---

## ⚠️ Important notes

- This integration **does not communicate directly** with your inverter or any cloud service. It only reads entity states already published in Home Assistant by the source integrations — zero extra polling.
- At least one of the three source integrations must be installed and configured. The hub works with any combination of one, two or all three.
- Entity discovery is **language-independent**: matching is done on registry `unique_id` values (register names for Huawei Solar, role-inferred keys for FusionSolarPlus (v2 numeric signal ids and v3 semantic keys), sensor ids for FusionSolar), so the hub works regardless of your Home Assistant language or any renamed entities.
- Unofficial project, not affiliated with Huawei Technologies Co., Ltd.

---

## Features

- **Priority-based failover**: for every quantity, the hub uses the highest-priority source that is currently available. Priority is configurable from the UI at any time — including adding or removing sources.
- **232 canonical sensors** — the complete union of quantities from all three sources, including single-source entities. Sensors are grouped into logical devices: **Inverter**, **Battery**, **Battery Unit 1/2**, **Power Meter**, **Plant** and **EMMA**.
- **Stable entity IDs**: automations and dashboards keep working regardless of which source is active. Every hub sensor exposes `source` and `source_entity` attributes so you always know where the value is coming from.
- **Automatic unit normalization**: values are converted to canonical units (W, kWh, °C) even when sources report differently (kW vs W, Wh vs kWh).
- **Dynamic rediscovery**: when a source integration is added or re-enabled, the hub automatically discovers and creates the new hub entities — no restart needed — and notifies you with grouped counts.
- **Source availability alerts**: a `binary_sensor` per source (connectivity device class), an event on the bus (`huawei_fusion_hub_source_offline` / `_online`), and configurable persistent notifications when a source goes down or recovers.
- **Initial summary notification**: on first setup, a persistent notification reports how many entities were created, grouped per device and per source.
- **Optional control aggregation**: switch, select, number and button entities (inverter on/off, battery working mode, power setpoints, forcible charge…) can be proxied through the hub — off by default, with the rationale explained in the config flow.
- **Native entity categories**: measurements, Diagnostic (statuses, identifiers) and Configuration (control proxies) are separated in each device page, mirroring the source integrations' layout.
- **Multi-language**: UI, entity names and notifications in English, Italian and German.

---

## Installation

### Via HACS (recommended)

1. Open HACS and search for **Huawei Fusion Hub**
2. Install, then restart Home Assistant

The integration is in the HACS default catalogue: no custom repository needed.

### Manual

1. Download the latest [release](https://github.com/giorgioparri/huawei-fusion-hub/releases/latest)
2. Copy `custom_components/huawei_fusion_hub` into `/config/custom_components/`
3. Restart Home Assistant

---

## Requirements

At least one of the following integrations must be installed and configured before adding the hub:

- [Huawei Solar](https://github.com/wlcrs/huawei_solar) — local Modbus, highest accuracy and frequency
- [FusionSolar](https://github.com/tijsverkoyen/HomeAssistant-FusionSolar) — cloud Kiosk or Northbound API
- [FusionSolarPlus](https://github.com/JortvanSchijndel/FusionSolarPlus) — cloud, direct credentials

---

## Home Assistant version support

This integration requires Home Assistant **2026.8** or newer.

The reason is a change in Home Assistant itself. Since 0.10.0 the hub attaches its sub-devices (Inverter, Battery, Power Meter…) to the hub device the way Home Assistant now expects, and that way only exists from 2026.8 onwards. The previous one is deprecated and stops working in Home Assistant 2027.8.

If your Home Assistant is older than 2026.8, version 0.9.7 keeps working as it is. HACS will still list newer releases as updates, but will refuse to install them until Home Assistant is upgraded.

---

## Configuration

1. **Settings → Devices & Services → Add Integration → Huawei Fusion Hub**
2. **Select sources**: installed integrations are auto-detected and pre-selected. You can select any combination.
3. **Set priority** (if more than one source): order the sources — the hub always tries the first available one.
4. **Aggregate control entities** (optional, off by default): choose whether switch, select, number and button controls should also be proxied through the hub. Controls exist only on the Modbus connection, so they gain no failover — the step explains the trade-off before you decide.

### Changing sources or priority

Open the integration's three-dot menu → **Configure** (Options) at any time to:
- **Add or remove** source integrations
- **Change the priority order**
- **Enable or disable control aggregation**
- **Toggle disconnect notifications**

No restart is needed when changing options.

---

## Migrating the Energy Dashboard

If you are switching from the source integrations to Huawei Fusion Hub in the Energy Dashboard and want to preserve your historical statistics, see **[ENERGY_MIGRATION.md](https://github.com/giorgioparri/huawei-fusion-hub/blob/HEAD/ENERGY_MIGRATION.md)** for a step-by-step guide.

This procedure renames the existing `statistic_id` entries in the Home Assistant database so the Energy Dashboard sees the hub entities as having the full history from the original source entities. It requires direct SQLite access and is intended for advanced users. If you are not comfortable working with databases from the command line, do not attempt this procedure — start fresh with the hub entities and let the Energy Dashboard build new statistics over time. In any case, the author assumes no responsibility for data loss or any other damage.

---

## FusionSolarPlus v3

From version 0.12.0, Huawei Fusion Hub supports both FusionSolarPlus v2 and
v3; earlier versions support v2 only. v3 changed the
Home Assistant device models from generic types (`Inverter`, `Battery`,
`Power Sensor`, `Plant`, `SmartAssistant`) to hardware models and renamed
most unique IDs from numeric signal ids to semantic keys
(`Inverter:inverter_rated_power`, `Battery:module_1_bp_1_voltage`, …). The hub
therefore infers each FusionSolarPlus device's role from the shape of the
entity keys generated for it, then matches the role-scoped key patterns. No
plant names, serial numbers or hardware model strings are used.

**Upgrading from FusionSolarPlus v2:**

- Update Huawei Fusion Hub to 0.12.0 or later first. It keeps reading v2
  entries normally, so there is no need to migrate right away.
- When you update to FusionSolarPlus v3, complete its migration under
  **Settings → Repairs** and leave **Keep my existing Entity IDs** enabled.
- After the migration, some old Hub entities may have no source anymore
  because v3 stopped publishing some unit/pack identity fields (e.g. unit
  serial numbers and software versions). **Settings → Repairs** lists those
  entities and offers either to remove the stale Hub entity registry entries
  or to ignore the issue; nothing is deleted automatically.
- FusionSolarPlus v3's plant **Energy Flow Battery Power** now follows the
  Home Assistant battery convention: charging is negative and discharging is
  positive. Huawei Fusion Hub passes that sign through unchanged; adjust
  templates or dashboards that reversed it for v2.

## Exposed entities

The hub exposes **232 canonical sensors** grouped into logical devices. The full correspondence table between hub entities and source entities is in **[ENTITY_MAP.md](https://github.com/giorgioparri/huawei-fusion-hub/blob/HEAD/ENTITY_MAP.md)**.

| Device | Entities |
|---|---|
| Inverter | 38 — active/reactive power, voltages, currents, yields, temperature, efficiency, PV strings… |
| Power Meter | 28 — active/reactive power, frequencies, grid import/export energy, per-phase measurements… |
| Battery | 14 — SoC, charge/discharge power, daily/total energy, bus voltage/current, status… |
| Battery Unit 1 | 62 — unit-level and per-pack (3 packs): voltage, power, SoC, temperatures, discharge energy… |
| Battery Unit 2 | 61 — same as Unit 1 |
| Plant | 18 — realtime power, daily/monthly/yearly/total energy, consumption, self-consumption ratios, flows… |
| EMMA | 11 — capacity control parameters (peak shaving, peak power, working mode, feed-in/mains limits, AC charge, PV priority). FusionSolarPlus-only, unverified: no EMMA hardware available for testing. |
| Controls (opt-in) | 18 — switch/select/number/button proxies: inverter on/off, working modes, power setpoints, SOC limits, forcible charge |

A hub sensor is created only when at least one configured source provides that quantity. Sensors only available from a single source have no failover but keep a stable entity name.

The FusionSolar column of the map covers both **Kiosk** mode (plant-level sensors) and **Northbound/OpenAPI** mode (per-device realtime data), so the hub takes full advantage of an OpenAPI account when available.

📋 **Full entity correspondence table: [ENTITY_MAP.md](https://github.com/giorgioparri/huawei-fusion-hub/blob/HEAD/ENTITY_MAP.md)**

---

## Battery runtime estimates

The hub derives two sensors from the battery power and state of charge it already aggregates:

| Entity | Meaning |
|---|---|
| `sensor.hf_hub_battery_estimated_time_to_full` | time until the battery reaches 100%, while charging |
| `sensor.hf_hub_battery_estimated_time_to_minimum` | time until it reaches the configured reserve, while discharging |

Only one of the two is ever available at a time, and **neither publishes anything while the battery is idle** (below 100 W) or when the arithmetic exceeds 24 hours. Just above the idle threshold a linear estimate reaches tens of hours, and a value clamped to a ceiling would look like a real reading.

They are computed from a rolling in-memory window of samples — 15 minutes on the local Modbus source, 20 minutes on cloud sources — so both stay `unknown` for the first few minutes after a restart. No extra polling and no recorder dependency.

### What the estimate assumes

Every estimate rests on one assumption: **that the current charge or discharge rate holds until the target**. A car starting to charge, an oven switching on, or a cloud passing over the array all invalidate it.

Rather than hide that, the hub measures it and publishes it alongside:

| Attribute | Meaning |
|---|---|
| `power_variation` | how much the battery power varied over the window, as a percentage of its own mean |
| `confidence` | `high`, `medium` or `low`, derived from `power_variation` and how full the sample window is |
| `samples`, `window_seconds` | how much history the estimate is based on |
| `estimation_method` | how it was computed — currently always `energy` |
| `capacity_kwh`, `capacity_factor` | the rated capacity used, and the conversion factor applied to it |
| `source` | which source integration supplied the underlying values |

`confidence: low` right after a sudden change in load is the system working, not failing: it means the window still holds the old regime and the number should not be trusted yet. It recovers within a few minutes.

### Configuring the estimates

Under *Settings → Devices & Services → Huawei Fusion Hub → Configure*:

- **Enable the estimates** — on by default. Nothing else depends on them.
- **Minimum charge level** — the SoC the discharge estimate counts down to, 5% by default. Set it to whatever your inverter actually stops at.
- **Battery capacity override** — only needed when the source does not publish a rated capacity. This is the **rated** capacity of the pack, not a figure you measured yourself: the conversion factor below is applied on top of it, so entering an observed value applies the correction twice.

### On accuracy

The state of charge is a property of the battery pack, but the power register is measured upstream of the DC conversion, so the two are not the same energy. The rated capacity is therefore scaled by a conversion factor before being divided by the current power.

That factor was calibrated on a single installation — one SUN2000 inverter with a LUNA2000 10 kWh battery — over three weeks and roughly 15000 published estimates. **It is a property of a particular inverter and battery pair, not of this integration**, and it will be wrong to some degree elsewhere. Deriving it per installation, from the battery's own energy counters, is [planned](https://github.com/giorgioparri/huawei-fusion-hub/issues).

On that plant, measured against the SoC rate actually observed over the following 30 minutes: 11% median error discharging and 4% charging while the power was steady, 13% and 17% across all estimates. Treat those as the reason the defaults are what they are, not as a specification for your own system — and if your own measurements disagree, that is worth an issue.

---

## Entity IDs

Every hub entity is pinned to `sensor.hf_hub_<key>`, where `<key>` is the canonical name listed in [ENTITY_MAP.md](https://github.com/giorgioparri/huawei-fusion-hub/blob/HEAD/ENTITY_MAP.md). The entity ID is set explicitly rather than derived from the friendly name, so it stays the same whatever your Home Assistant language is, whichever source is currently supplying the value, and however you rename things in the interface.

That is the point of the integration: an automation written against `sensor.hf_hub_battery_soc` keeps working when the Modbus connection drops and the value starts arriving from the cloud instead.

### The drift repair issue

Home Assistant 2026.8 made renaming entity IDs a first-class action and added **Recreate entity IDs** to the device page. That second one regenerates the ID from the area, device and entity names whenever a custom friendly name is set, which drops the `hf_hub_` prefix. Neither change is undone on restart, so without a check the drift would be completely silent — and every automation, template and dashboard card pointing at the old ID would quietly stop resolving.

The hub compares each entity ID against its unique ID at startup and raises a repair issue listing the ones that no longer match. **Renaming a hub entity is allowed** — nothing breaks inside the integration — but the repair issue exists to make sure it was your decision and not a side effect of a bulk action.

To resolve it, either rename the affected entities back to `sensor.hf_hub_<key>` (the issue lists the expected ID for each one), or leave them and update whatever refers to them. The issue clears by itself at the next restart once no entity is drifting.

Changing the **friendly name** of a hub entity is always safe: only the entity ID is checked.

---

## Automation example

Alert when the local Modbus connection drops and the hub falls back to cloud:

```yaml
automation:
  - alias: "Huawei Solar offline"
    triggers:
      - trigger: state
        entity_id: binary_sensor.hf_hub_huawei_solar_available
        to: "off"
        for: "00:02:00"
    actions:
      - action: notify.mobile_app_phone
        data:
          message: "Huawei Solar (Modbus) is offline — hub is now using cloud fallback."
```

Or use the event bus directly for more granular control:

```yaml
automation:
  - alias: "Hub source changed"
    triggers:
      - trigger: event
        event_type: huawei_fusion_hub_source_offline
    actions:
      - action: notify.mobile_app_phone
        data:
          message: "{{ trigger.event.data.name }} went offline."
```

---

## Source availability

A source is marked offline when more than 80% of its mapped entities are `unavailable` or `unknown`. This threshold avoids false positives when only a single entity is temporarily missing.

---

## Disabled source entities

The hub reads only entities Home Assistant actually runs. A source entity that is disabled in the entity registry gets no state at all — not `unknown`, simply absent — so the hub still discovers it by unique ID and lists it as a candidate, yet can never read a value from it: the failover it would provide does not exist. This is not a corner case. Source integrations ship most of their non-aggregate registers disabled by default: on one EMMA installation 117 of the 172 `huawei_solar` entities were.

Discovery therefore reports disabled source entities as **two** fixable repairs under **Settings > System > Repairs**, because the two cases cost different things:

- **Hub entities have no readable source** — every configured source of those hub entities is disabled, so they cannot produce a value at all. **Fix** enables the entities that are the sole source of those keys.
- **Fallback source entities are disabled** — another source is supplying the values right now, so nothing is broken; the disabled entity is a fallback lane that will be missing during an outage. **Fix** enables them if you want the failover back, or **ignore** the issue if you would rather not add those entities to your recorder.

Both flows enable entities through the entity registry after a confirmation — the same write the switch on the entity page performs, reversible at any time — and both issues clear themselves at the next rediscovery, because enabling is a registry change and that already triggers one.

Only entities disabled **by the source integration** are reported. Entities switched off in the interface, or disabled as a side effect of a disabled config entry or device, are deliberate choices and stay untouched: reporting them would nag, and the flow would try to re-enable entities of an integration that is itself disabled.

Battery packs are reported only when some source shows them installed. Huawei Solar registers the entities of packs 1 to 3 for every LUNA2000 unit, all disabled, whatever the number of modules actually fitted, and offers no way to tell how many there are; FusionSolarPlus creates entities only for the modules it sees. A pack is therefore reported only when at least one of its entities, in any source, is enabled. With Huawei Solar as the only source no pack is ever reported: enable the pack entities of the modules you have by hand.

This is also how a fallback disappears without any error: with the cloud source offline, a hub entity only fails over to a local source entity that is enabled.

---

## Changelog

See [CHANGELOG.md](https://github.com/giorgioparri/huawei-fusion-hub/blob/HEAD/CHANGELOG.md) for the full version history.

---

## License

GPL-3.0-or-later — see [LICENSE](https://github.com/giorgioparri/huawei-fusion-hub/blob/main/LICENSE)

## Disclaimer

This is an unofficial integration and is not affiliated with, endorsed by, or supported by Huawei Technologies Co., Ltd. or any of its subsidiaries. Use at your own risk.

## Acknowledgments

Built with the assistance of [Claude](https://claude.ai) by Anthropic.
