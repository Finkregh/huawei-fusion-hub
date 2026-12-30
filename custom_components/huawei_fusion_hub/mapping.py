"""Canonical sensor definitions, generated programmatically.

Full union of the sensor entities exposed by the three sources.
See ENTITY_MAP.md for the human-readable correspondence table.

Pattern syntax and matching rules are documented in coordinator._match:
unique_id primary layer ("Model:pattern" restricts to a device model),
object_id fallback layer for older source versions.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from homeassistant.components.sensor import SensorDeviceClass, SensorStateClass
from homeassistant.const import (
    PERCENTAGE,
    EntityCategory,
    UnitOfElectricCurrent,
    UnitOfElectricPotential,
    UnitOfEnergy,
    UnitOfFrequency,
    UnitOfPower,
    UnitOfReactiveEnergy,
    UnitOfTemperature,
    UnitOfTime,
)

from .const import (
    DEVICE_BATTERY,
    DEVICE_BATTERY_UNIT_1,
    DEVICE_BATTERY_UNIT_2,
    DEVICE_EMMA,
    DEVICE_INVERTER,
    DEVICE_METER,
    DEVICE_PLANT,
    SOURCE_FUSION_SOLAR,
    SOURCE_FUSION_SOLAR_PLUS,
    SOURCE_HUAWEI_SOLAR,
)

HS = SOURCE_HUAWEI_SOLAR
FS = SOURCE_FUSION_SOLAR
FSP = SOURCE_FUSION_SOLAR_PLUS

INV = "Inverter"
# FusionSolar (OpenAPI) device models — matched with startswith
FS_RINV = "Residential inverter"
FS_SINV = "String inverter"
FS_BAT = "Battery"
FS_PWS = "Power Sensor"
FS_GM = "Grid meter"
BAT = "Battery"
PWS = "Power Sensor"
PLT = "Plant"
# EMMA / Smart Assistant: FSP stores "SmartAssistant" as the device model
EMMA = "SmartAssistant"


@dataclass(frozen=True)
class HubSensorDef:
    key: str
    name: str
    device: str
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    unit: str | None = None
    icon: str | None = None
    matchers: dict[str, list[str]] = field(default_factory=dict)
    fallbacks: dict[str, list[str]] = field(default_factory=dict)
    category: EntityCategory | None = None


# kind -> (device_class, state_class, unit)
# fmt: off
_KINDS = {
    "power": (SensorDeviceClass.POWER, SensorStateClass.MEASUREMENT, UnitOfPower.WATT),
    "energy": (SensorDeviceClass.ENERGY, SensorStateClass.TOTAL_INCREASING, UnitOfEnergy.KILO_WATT_HOUR),
    "energy_total": (SensorDeviceClass.ENERGY, SensorStateClass.TOTAL, UnitOfEnergy.KILO_WATT_HOUR),
    # ENERGY_STORAGE allows only `measurement` in Home Assistant
    "energy_storage": (SensorDeviceClass.ENERGY_STORAGE, SensorStateClass.MEASUREMENT, UnitOfEnergy.KILO_WATT_HOUR),
    # grid_accumulated_reactive_power is GRID_ACCUMULATED_REACTIVE_POWER,
    # I32Register("kvarh", 100, 37123) in huawei-solar 3.2.4: signed, so the value can
    # go down and `total` is the correct state class, not `total_increasing`
    "reactive_energy": (SensorDeviceClass.REACTIVE_ENERGY, SensorStateClass.TOTAL, UnitOfReactiveEnergy.VOLT_AMPERE_REACTIVE_HOUR),
    "voltage": (SensorDeviceClass.VOLTAGE, SensorStateClass.MEASUREMENT, UnitOfElectricPotential.VOLT),
    "current": (SensorDeviceClass.CURRENT, SensorStateClass.MEASUREMENT, UnitOfElectricCurrent.AMPERE),
    "percent": (None, SensorStateClass.MEASUREMENT, PERCENTAGE),
    "battery": (SensorDeviceClass.BATTERY, SensorStateClass.MEASUREMENT, PERCENTAGE),
    "temp": (SensorDeviceClass.TEMPERATURE, SensorStateClass.MEASUREMENT, UnitOfTemperature.CELSIUS),
    "freq": (SensorDeviceClass.FREQUENCY, SensorStateClass.MEASUREMENT, UnitOfFrequency.HERTZ),
    "pf": (SensorDeviceClass.POWER_FACTOR, SensorStateClass.MEASUREMENT, None),
    "reactive": (SensorDeviceClass.REACTIVE_POWER, SensorStateClass.MEASUREMENT, "var"),
    "resistance": (None, SensorStateClass.MEASUREMENT, "MΩ"),
    "minutes": (SensorDeviceClass.DURATION, SensorStateClass.MEASUREMENT, UnitOfTime.MINUTES),
    "text": (None, None, None),
}
# fmt: on


def _def(
    key, name, device, kind, hs=None, fsp=None, fs=None, icon=None, diagnostic=False
):
    device_class, state_class, unit = _KINDS[kind]
    matchers: dict[str, list[str]] = {}
    if hs:
        matchers[HS] = [hs] if isinstance(hs, str) else list(hs)
    if fsp:
        matchers[FSP] = [fsp] if isinstance(fsp, str) else list(fsp)
    if fs:
        matchers[FS] = [fs] if isinstance(fs, str) else list(fs)
    return HubSensorDef(
        key=key,
        name=name,
        device=device,
        device_class=device_class,
        state_class=state_class,
        unit=unit,
        icon=icon,
        matchers=matchers,
        fallbacks=_FALLBACKS.get(key, {}),
        category=EntityCategory.DIAGNOSTIC if diagnostic else None,
    )


# object_id fallbacks for older source versions (v0.2 verified set)
# fmt: off
_FALLBACKS: dict[str, dict[str, list[str]]] = {
    "pv_active_power": {HS: ["inverter_active_power"], FSP: ["current_active_power"]},
    "pv_input_power": {HS: ["inverter_input_power"], FSP: ["flow_solar_power"]},
    "inverter_yield_today": {HS: ["inverter_daily_yield"], FSP: ["daily_energy"]},
    "inverter_yield_month": {HS: ["inverter_monthly_yield"]},
    "inverter_yield_year": {HS: ["inverter_yearly_yield"]},
    "inverter_yield_total": {HS: ["inverter_total_yield"], FSP: ["total_energy_produced"]},
    "inverter_temperature": {HS: ["inverter_internal_temperature"], FSP: ["temperature"]},
    "inverter_efficiency": {HS: ["inverter_efficiency"]},
    "inverter_power_factor": {HS: ["inverter_power_factor"], FSP: ["power_factor"]},
    "inverter_reactive_power": {HS: ["inverter_reactive_power"], FSP: ["reactive_power"]},
    "inverter_status": {HS: ["inverter_device_status"], FSP: ["status"]},
    "inverter_insulation_resistance": {
        HS: ["inverter_insulation_resistance"], FSP: ["insulation_resistance"],
    },
    "inverter_phase_a_voltage": {HS: ["inverter_phase_a_voltage"], FSP: ["phase_a_voltage"]},
    "inverter_phase_a_current": {HS: ["inverter_phase_a_current"], FSP: ["phase_a_current"]},
    "inverter_grid_frequency": {FSP: ["grid_frequency"]},
    "pv_1_voltage": {HS: ["inverter_pv_1_voltage"], FSP: ["pv_1_input_voltage"]},
    "pv_1_current": {HS: ["inverter_pv_1_current"], FSP: ["pv_1_input_current"]},
    "pv_1_power": {FSP: ["pv_1_input_power"]},
    "pv_2_voltage": {HS: ["inverter_pv_2_voltage"], FSP: ["pv_2_input_voltage"]},
    "pv_2_current": {HS: ["inverter_pv_2_current"], FSP: ["pv_2_input_current"]},
    "pv_2_power": {FSP: ["pv_2_input_power"]},
    "meter_active_power": {HS: ["power_meter_active_power"], FSP: ["active_power"]},
    "meter_reactive_power": {HS: ["power_meter_reactive_power"], FSP: ["reactive_power_2"]},
    "meter_power_factor": {HS: ["power_meter_power_factor"], FSP: ["power_factor_2"]},
    "meter_phase_a_voltage": {HS: ["power_meter_voltage"], FSP: ["phase_a_voltage_2"]},
    "meter_phase_a_current": {HS: ["power_meter_current"], FSP: ["phase_a_current_2"]},
    "meter_frequency": {HS: ["power_meter_frequency"], FSP: ["grid_frequency_2"]},
    "grid_exported_energy": {HS: ["power_meter_exported"], FSP: ["positive_active_energy"]},
    "grid_imported_energy": {HS: ["power_meter_consumption"], FSP: ["negative_active_energy"]},
    "meter_status": {HS: ["power_meter_meter_status"], FSP: ["meter_status"]},
    "battery_soc": {HS: ["battery_state_of_capacity"], FSP: ["state_of_charge"]},
    "battery_power": {HS: ["battery_charge_discharge_power"], FSP: ["charge_discharge_power"]},
    "battery_charged_today": {HS: ["battery_day_charge"], FSP: ["energy_charged_today"]},
    "battery_discharged_today": {HS: ["battery_day_discharge"], FSP: ["energy_discharged_today"]},
    "battery_total_charge": {HS: ["battery_total_charge"]},
    "battery_total_discharge": {HS: ["battery_total_discharge"]},
    "battery_bus_voltage": {HS: ["battery_bus_voltage"], FSP: ["bus_voltage"]},
    "battery_bus_current": {HS: ["battery_bus_current"]},
    "battery_status": {HS: ["battery_status"], FSP: ["operating_status"]},
    "battery_working_mode": {FSP: ["charge_discharge_mode"]},
    "battery_rated_capacity": {FSP: ["rated_capacity"]},
    "battery_unit_1_temperature": {FSP: ["module_1_internal_temperature"]},
    "battery_unit_1_bus_current": {FSP: ["module_1_bus_current"]},
    "plant_power": {FS: ["realtime_power"], FSP: ["flow_solar_power"]},
    "plant_energy_today": {FS: ["total_current_day_energy"], FSP: ["today_energy"]},
    "plant_energy_month": {FS: ["total_current_month_energy"], FSP: ["monthly_energy"]},
    "plant_energy_year": {FS: ["total_current_year_energy"], FSP: ["yearly_energy"]},
    "plant_energy_total": {FS: ["total_lifetime_energy"], FSP: ["total_energy"]},
    "consumption_today": {FSP: ["consumption_today"]},
    "self_used_energy_today": {FSP: ["self_used_energy_today"]},
    "pv_feed_in_energy_today": {FSP: ["pv_feed_in_energy"]},
    "imported_grid_energy_today": {FSP: ["imported_grid_energy"]},
    "self_consumption_ratio": {FSP: ["self_consumption_ratio"]},
    "grid_import_ratio": {FSP: ["grid_import_ratio"]},
    "flow_battery_power": {FSP: ["flow_battery_power"]},
    "flow_load_power": {FSP: ["flow_load_power"]},
    "flow_grid_power": {FSP: ["flow_grid_power"]},
}
# fmt: on


def _build() -> list[HubSensorDef]:
    defs: list[HubSensorDef] = []
    d = defs.append
    DI, DM, DB, DP = DEVICE_INVERTER, DEVICE_METER, DEVICE_BATTERY, DEVICE_PLANT
    DE = DEVICE_EMMA

    # fmt: off
    # ---------------- Inverter ----------------
    d(_def("inverter_rated_power", "Rated power", DI, "power",
           hs="rated_power", fsp=[f"{INV}:10006", f"{INV}:inverter_rated_power"],
           diagnostic=True))
    d(_def("inverter_p_max", "P max", DI, "power", hs="p_max", diagnostic=True))
    d(_def("pv_input_power", "PV input power", DI, "power",
           hs=["input_power", "pv_output_power"],
           fsp=f"{PLT}:flow_solar_power", icon="mdi:solar-power",
           fs=[f"{FS_RINV}:mppt_power", f"{FS_SINV}:mppt_power"]))
    d(_def("inverter_line_voltage_a_b", "Line voltage A-B", DI, "voltage",
           hs="line_voltage_a_b",
           fs=[f"{FS_RINV}:ab_u", f"{FS_SINV}:ab_u"]))
    d(_def("inverter_line_voltage_b_c", "Line voltage B-C", DI, "voltage",
           hs="line_voltage_b_c",
           fs=[f"{FS_RINV}:bc_u", f"{FS_SINV}:bc_u"]))
    d(_def("inverter_line_voltage_c_a", "Line voltage C-A", DI, "voltage",
           hs="line_voltage_c_a",
           fs=[f"{FS_RINV}:ca_u", f"{FS_SINV}:ca_u"]))
    d(_def("inverter_phase_a_voltage", "Phase A voltage", DI, "voltage",
           hs="phase_a_voltage",
           fsp=[f"{INV}:10011", f"{INV}:10008",
                f"{INV}:phase_a_voltage", f"{INV}:grid_voltage"],
           fs=[f"{FS_RINV}:a_u", f"{FS_SINV}:a_u"]))
    d(_def("inverter_phase_b_voltage", "Phase B voltage", DI, "voltage",
           hs="phase_b_voltage", fsp=[f"{INV}:10012", f"{INV}:phase_b_voltage"],
           fs=[f"{FS_RINV}:b_u", f"{FS_SINV}:b_u"]))
    d(_def("inverter_phase_c_voltage", "Phase C voltage", DI, "voltage",
           hs="phase_c_voltage", fsp=[f"{INV}:10013", f"{INV}:phase_c_voltage"],
           fs=[f"{FS_RINV}:c_u", f"{FS_SINV}:c_u"]))
    d(_def("inverter_phase_a_current", "Phase A current", DI, "current",
           hs="phase_a_current",
           fsp=[f"{INV}:10014", f"{INV}:grid_phase_a_current"],
           fs=[f"{FS_RINV}:a_i", f"{FS_SINV}:a_i"]))
    d(_def("inverter_phase_b_current", "Phase B current", DI, "current",
           hs="phase_b_current",
           fsp=[f"{INV}:10015", f"{INV}:grid_phase_b_current"],
           fs=[f"{FS_RINV}:b_i", f"{FS_SINV}:b_i"]))
    d(_def("inverter_phase_c_current", "Phase C current", DI, "current",
           hs="phase_c_current",
           fsp=[f"{INV}:10016", f"{INV}:grid_phase_c_current"],
           fs=[f"{FS_RINV}:c_i", f"{FS_SINV}:c_i"]))
    d(_def("inverter_day_active_power_peak", "Day active power peak", DI, "power",
           hs="day_active_power_peak"))
    d(_def("pv_active_power", "PV active power", DI, "power",
           hs="active_power", fsp=[f"{INV}:10018", f"{INV}:active_power"],
           fs=[f"{FS_RINV}:active_power", f"{FS_SINV}:active_power"]))
    d(_def("inverter_reactive_power", "Reactive power", DI, "reactive",
           hs="reactive_power",
           fsp=[f"{INV}:10019", f"{INV}:output_reactive_power"],
           fs=[f"{FS_RINV}:reactive_power", f"{FS_SINV}:reactive_power"]))
    d(_def("inverter_power_factor", "Power factor", DI, "pf",
           hs="power_factor", fsp=[f"{INV}:10020", f"{INV}:power_factor"],
           fs=[f"{FS_RINV}:power_factor", f"{FS_SINV}:power_factor"]))
    d(_def("inverter_grid_frequency", "Grid frequency", DI, "freq",
           hs="grid_frequency", fsp=[f"{INV}:10021", f"{INV}:grid_frequency"],
           fs=[f"{FS_RINV}:elec_freq", f"{FS_SINV}:elec_freq"]))
    d(_def("inverter_efficiency", "Efficiency", DI, "percent",
           hs="efficiency", fsp=f"{INV}:inverter_efficiency", icon="mdi:percent",
           fs=[f"{FS_RINV}:efficiency", f"{FS_SINV}:efficiency"]))
    d(_def("inverter_temperature", "Temperature", DI, "temp",
           hs="internal_temperature",
           fsp=[f"{INV}:10023", f"{INV}:internal_temperature"],
           fs=[f"{FS_RINV}:temperature", f"{FS_SINV}:temperature"]))
    d(_def("inverter_insulation_resistance", "Insulation resistance", DI,
           "resistance", hs="insulation_resistance",
           fsp=[f"{INV}:10024", f"{INV}:insulation_resistance"],
           icon="mdi:omega", diagnostic=True))
    d(_def("inverter_status", "Status", DI, "text",
           hs="device_status", fsp=[f"{INV}:10025", f"{INV}:inverter_status"],
           icon="mdi:power-settings",
           fs=[f"{FS_RINV}:inverter_state", f"{FS_SINV}:inverter_state"], diagnostic=True))
    d(_def("inverter_startup_time", "Last startup time", DI, "text",
           hs="startup_time", fsp=[f"{INV}:10027", f"{INV}:inverter_startup_time"],
           icon="mdi:clock-start",
           fs=[f"{FS_RINV}:open_time", f"{FS_SINV}:open_time"], diagnostic=True))
    d(_def("inverter_shutdown_time", "Last shutdown time", DI, "text",
           hs="shutdown_time", fsp=[f"{INV}:10028", f"{INV}:inverter_shutdown_time"],
           icon="mdi:clock-end",
           fs=[f"{FS_RINV}:close_time", f"{FS_SINV}:close_time"], diagnostic=True))
    d(_def("inverter_yield_total", "Yield total", DI, "energy",
           hs=["accumulated_yield_energy", "inverter_total_energy_yield"],
           fsp=[f"{INV}:10029", f"{INV}:cumulative_energy"],
           fs=[f"{FS_RINV}:total_cap", f"{FS_SINV}:total_cap"]))
    d(_def("inverter_total_dc_input_energy", "Total DC input energy", DI,
           "energy", hs="total_dc_input_power"))
    d(_def("inverter_statistics_time", "Statistics time", DI, "text",
           hs="current_electricity_generation_statistics_time",
           icon="mdi:clock-outline", diagnostic=True))
    d(_def("inverter_yield_hour", "Yield this hour", DI, "energy",
           hs="hourly_yield_energy"))
    d(_def("inverter_yield_today", "Yield today", DI, "energy",
           hs=["daily_yield_energy", "inverter_energy_yield_today"],
           fsp=[f"{INV}:10032", f"{INV}:daily_energy"],
           fs=[f"{FS_RINV}:day_cap", f"{FS_SINV}:day_cap"]))
    d(_def("inverter_yield_month", "Yield this month", DI, "energy",
           hs="monthly_yield_energy"))
    d(_def("inverter_yield_year", "Yield this year", DI, "energy",
           hs="yearly_yield_energy"))
    d(_def("inverter_state_1", "State 1", DI, "text", hs="state_1",
           icon="mdi:state-machine", diagnostic=True))
    d(_def("inverter_output_mode", "Output mode", DI, "text",
           fsp=[f"{INV}:21029", f"{INV}:output_mode"],
           icon="mdi:sine-wave", diagnostic=True))
    for n, (v, c, p) in {1: ("11001", "11002", "11003"),
                         2: ("11004", "11005", "11006")}.items():
        d(_def(f"pv_{n}_voltage", f"PV string {n} voltage", DI, "voltage",
               hs=f"pv_0{n}_voltage",
               fsp=[f"{INV}:{v}", f"{INV}:pv{n}_voltage"],
               fs=[f"{FS_RINV}:pv{n}_u", f"{FS_SINV}:pv{n}_u"]))
        d(_def(f"pv_{n}_current", f"PV string {n} current", DI, "current",
               hs=f"pv_0{n}_current",
               fsp=[f"{INV}:{c}", f"{INV}:pv{n}_current"],
               fs=[f"{FS_RINV}:pv{n}_i", f"{FS_SINV}:pv{n}_i"]))
        d(_def(f"pv_{n}_power", f"PV string {n} power", DI, "power",
               fsp=[f"{INV}:{p}", f"{INV}:pv{n}_power"],
               icon="mdi:solar-panel"))

    # ---------------- Power Meter ----------------
    d(_def("meter_status", "Status", DM, "text",
           hs="meter_status",
           fsp=[f"{PWS}:10001", f"{PWS}:meter_status"],
           icon="mdi:meter-electric",
           fs=[f"{FS_PWS}:meter_status"], diagnostic=True))
    d(_def("meter_active_power", "Active power", DM, "power",
           hs="power_meter_active_power",
           fsp=[f"{PWS}:10004", f"{PWS}:11207", f"{PWS}:2101271",
                f"{EMMA}:11207", f"{PWS}:active_power",
                f"{PWS}:dtsu_active_power", f"{EMMA}:active_power"],
           icon="mdi:transmission-tower",
           fs=[f"{FS_PWS}:active_power", f"{FS_GM}:active_power"]))
    d(_def("meter_reactive_power", "Reactive power", DM, "reactive",
           hs="power_meter_reactive_power",
           fsp=[f"{PWS}:10005", f"{PWS}:11208", f"{PWS}:2101272",
                f"{EMMA}:11208", f"{PWS}:reactive_power",
                f"{PWS}:dtsu_reactive_power", f"{EMMA}:reactive_power"],
           fs=[f"{FS_PWS}:reactive_power", f"{FS_GM}:reactive_power"]))
    d(_def("meter_power_factor", "Power factor", DM, "pf",
           hs="active_grid_power_factor",
           fsp=[f"{PWS}:10006", f"{PWS}:10014", f"{PWS}:2101280",
                f"{EMMA}:10014", f"{PWS}:power_factor", f"{EMMA}:power_factor"],
           fs=[f"{FS_PWS}:power_factor", f"{FS_GM}:power_factor"]))
    d(_def("meter_frequency", "Grid frequency", DM, "freq",
           hs="active_grid_frequency",
           fsp=[f"{PWS}:10007", f"{PWS}:grid_frequency"],
           fs=[f"{FS_PWS}:grid_frequency", f"{FS_GM}:grid_frequency", f"{FS_RINV}:elec_freq"]))
    d(_def("grid_exported_energy", "Grid exported energy", DM, "energy",
           hs=["grid_exported_energy", "total_feed_in_to_grid",
               "total_negative_active_energy_built_in_energy",
               "total_negative_active_energy_external_energy"],
           fsp=[f"{PWS}:10008", f"{PWS}:11116", f"{EMMA}:11116",
                f"{PWS}:positive_active_energy", f"{EMMA}:reverse_active_energy"],
           icon="mdi:transmission-tower-import",
           fs=[f"{FS_PWS}:reverse_active_cap", f"{FS_GM}:reverse_active_cap"]))
    d(_def("grid_imported_energy", "Grid imported energy", DM, "energy",
           hs=["grid_accumulated_energy", "total_supply_from_grid",
               "total_positive_active_energy_built_in_energy",
               "total_positive_active_energy_external_energy"],
           fsp=[f"{PWS}:10009", f"{PWS}:11115", f"{EMMA}:11115",
                f"{PWS}:negative_active_energy", f"{EMMA}:forward_active_energy"],
           icon="mdi:transmission-tower-export",
           fs=[f"{FS_PWS}:active_cap", f"{FS_GM}:active_cap"]))
    d(_def("meter_reactive_energy", "Reactive energy", DM, "reactive_energy",
           hs="grid_accumulated_reactive_power", icon="mdi:counter", diagnostic=True))
    for ph, (hsv, fspv, hsc, fspc, hsp, fspp) in {
        "a": ("grid_a_voltage",
              [f"{PWS}:10002", f"{PWS}:11204", f"{PWS}:2101256", f"{EMMA}:11204",
               f"{PWS}:phase_a_voltage", f"{EMMA}:phase_a_voltage"],
              "active_grid_a_current",
              [f"{PWS}:10003", f"{PWS}:2101268", f"{EMMA}:10009",
               f"{PWS}:phase_a_current", f"{EMMA}:phase_a_current"],
              "active_grid_a_power",
              [f"{PWS}:10019", f"{PWS}:2101281", f"{EMMA}:11209",
               f"{PWS}:phase_a_active_power", f"{PWS}:dtsu_phase_a_active_power",
               f"{EMMA}:active_power_pa"]),
        "b": ("grid_b_voltage",
              [f"{PWS}:10010", f"{PWS}:11205", f"{PWS}:2101257", f"{EMMA}:11205",
               f"{PWS}:phase_b_voltage", f"{EMMA}:phase_b_voltage"],
              "active_grid_b_current",
              [f"{PWS}:10012", f"{PWS}:2101269", f"{EMMA}:10010",
               f"{PWS}:phase_b_current", f"{EMMA}:phase_b_current"],
              "active_grid_b_power",
              [f"{PWS}:10020", f"{PWS}:2101282", f"{EMMA}:11210",
               f"{PWS}:phase_b_active_power", f"{PWS}:dtsu_phase_b_active_power",
               f"{EMMA}:active_power_pb"]),
        "c": ("grid_c_voltage",
              [f"{PWS}:10011", f"{PWS}:11206", f"{PWS}:2101264", f"{EMMA}:11206",
               f"{PWS}:phase_c_voltage", f"{EMMA}:phase_c_voltage"],
              "active_grid_c_current",
              [f"{PWS}:10013", f"{PWS}:2101270", f"{EMMA}:10011",
               f"{PWS}:phase_c_current", f"{EMMA}:phase_c_current"],
              "active_grid_c_power",
              [f"{PWS}:10021", f"{PWS}:2101283", f"{EMMA}:11211",
               f"{PWS}:phase_c_active_power", f"{PWS}:dtsu_phase_c_active_power",
               f"{EMMA}:active_power_pc"]),
    }.items():
        d(_def(f"meter_phase_{ph}_voltage", f"Phase {ph.upper()} voltage",
               DM, "voltage", hs=hsv, fsp=fspv,
               fs=[f"{FS_PWS}:{ph}_u", f"{FS_GM}:{ph}_u"]))
        d(_def(f"meter_phase_{ph}_current", f"Phase {ph.upper()} current",
               DM, "current", hs=hsc, fsp=fspc,
               fs=[f"{FS_PWS}:{ph}_i", f"{FS_GM}:{ph}_i"]))
        d(_def(f"meter_phase_{ph}_active_power", f"Phase {ph.upper()} active power",
               DM, "power", hs=hsp, fsp=fspp,
               fs=[f"{FS_PWS}:active_power_{ph}", f"{FS_GM}:active_power_{ph}"]))
    d(_def("meter_line_voltage_a_b", "Line voltage A-B", DM, "voltage",
           hs="active_grid_a_b_voltage",
           fsp=[f"{PWS}:2101252", f"{PWS}:ab_line_voltage"],
           fs=[f"{FS_PWS}:ab_u", f"{FS_GM}:ab_u"]))
    d(_def("meter_line_voltage_b_c", "Line voltage B-C", DM, "voltage",
           hs="active_grid_b_c_voltage",
           fsp=[f"{PWS}:2101253", f"{PWS}:bc_line_voltage"],
           fs=[f"{FS_PWS}:bc_u", f"{FS_GM}:bc_u"]))
    d(_def("meter_line_voltage_c_a", "Line voltage C-A", DM, "voltage",
           hs="active_grid_c_a_voltage",
           fsp=[f"{PWS}:2101254", f"{PWS}:ca_line_voltage"],
           fs=[f"{FS_PWS}:ca_u", f"{FS_GM}:ca_u"]))
    d(_def("meter_rs485_port_mode", "RS485-2 port mode", DM, "text",
           fsp=[f"{PWS}:230700283", f"{PWS}:rs485_2_port_mode"], diagnostic=True))
    d(_def("meter_wifi_signal_strength", "WiFi signal strength", DM, "text",
           fsp=[f"{PWS}:15101", f"{PWS}:wifi_signal_strength"],
           icon="mdi:wifi", diagnostic=True))
    d(_def("meter_signal_strength", "Signal strength", DM, "text",
           fsp=[f"{PWS}:15102", f"{PWS}:signal_strength"],
           icon="mdi:signal", diagnostic=True))
    d(_def("meter_communication_status", "Communication status", DM, "text",
           fsp=[f"{PWS}:2101249", f"{PWS}:2101602",
                f"{PWS}:communication_status", f"{PWS}:comm_status"],
           icon="mdi:lan-connect", diagnostic=True))
    d(_def("meter_iacmeter", "iAcMeter", DM, "text",
           fsp=[f"{PWS}:2101600", f"{PWS}:iacmeter"], diagnostic=True))
    d(_def("meter_iacmeter_ip", "iAcMeter IP", DM, "text",
           fsp=[f"{PWS}:2101601", f"{PWS}:iacmeter_ip"],
           icon="mdi:ip-network", diagnostic=True))
    d(_def("meter_iacmeter_mode", "iAcMeter mode", DM, "text",
           fsp=[f"{PWS}:2101605", f"{PWS}:iacmeter_mode"], diagnostic=True))
    d(_def("meter_data_source", "Meter data source", DM, "text",
           fsp=[f"{PWS}:2101606", f"{PWS}:meter_data_source"], diagnostic=True))

    # ---------------- Battery (system) ----------------
    d(_def("battery_soc", "State of charge", DB, "battery",
           hs=["storage_state_of_capacity", "state_of_capacity"],
           fsp=[f"{BAT}:10006", f"{BAT}:37004"],
           fs=[f"{FS_BAT}:battery_soc"]))
    d(_def("battery_power", "Charge/discharge power", DB, "power",
           hs=["storage_charge_discharge_power", "battery_charge_discharge_power"],
           fsp=[f"{BAT}:10004", f"{BAT}:37001"],
           icon="mdi:battery-charging",
           fs=[f"{FS_BAT}:ch_discharge_power"]))
    d(_def("battery_charged_today", "Charged today", DB, "energy",
           hs=["storage_current_day_charge_capacity", "energy_charged_today"],
           fsp=[f"{BAT}:10001", f"{BAT}:37015"],
           icon="mdi:battery-plus",
           fs=[f"{FS_BAT}:charge_cap"]))
    d(_def("battery_discharged_today", "Discharged today", DB, "energy",
           hs=["storage_current_day_discharge_capacity", "energy_discharged_today"],
           fsp=[f"{BAT}:10002", f"{BAT}:37016"],
           icon="mdi:battery-minus",
           fs=[f"{FS_BAT}:discharge_cap"]))
    d(_def("battery_total_charge", "Total charge", DB, "energy",
           hs=["storage_total_charge", "total_charged_energy"],
           fsp=f"{BAT}:37007"))
    d(_def("battery_total_discharge", "Total discharge", DB, "energy",
           hs=["storage_total_discharge", "total_discharged_energy"],
           fsp=f"{BAT}:37008"))
    d(_def("battery_status", "Status", DB, "text",
           hs="storage_running_status", fsp=[f"{BAT}:10003", f"{BAT}:37000"],
           icon="mdi:battery-heart-variant",
           fs=[f"{FS_BAT}:battery_status"], diagnostic=True))
    d(_def("battery_bus_voltage", "Bus voltage", DB, "voltage",
           hs="storage_bus_voltage", fsp=[f"{BAT}:10005", f"{BAT}:37003"],
           fs=[f"{FS_BAT}:busbar_u"]))
    d(_def("battery_bus_current", "Bus current", DB, "current",
           hs="storage_bus_current"))
    d(_def("battery_rated_capacity", "Rated capacity", DB, "energy_storage",
           hs=["storage_rated_capacity", "rated_ess_capacity"],
           fsp=[f"{BAT}:10013", f"{BAT}:47086"],
           icon="mdi:battery-high", diagnostic=True))
    d(_def("battery_max_charge_power", "Maximum charge power", DB, "power",
           hs="storage_maximum_charge_power",
           fs=[f"{FS_BAT}:max_charge_power"], diagnostic=True))
    d(_def("battery_max_discharge_power", "Maximum discharge power", DB, "power",
           hs="storage_maximum_discharge_power",
           fs=[f"{FS_BAT}:max_discharge_power"], diagnostic=True))
    d(_def("battery_working_mode", "Working mode", DB, "text",
           fsp=f"{BAT}:10008", icon="mdi:battery-sync",
           fs=[f"{FS_BAT}:ch_discharge_model"], diagnostic=True))
    d(_def("battery_backup_time", "Backup time", DB, "minutes",
           fsp=f"{BAT}:10015", diagnostic=True))

    # ---------------- Battery units 1-2 (HS units <-> FSP modules) ----------------
    # FSP module signal ids per unit, extracted from FSP battery const.py
    fsp_unit = {
        1: {"no": "230320252", "status": "230320459", "sn": "230320275",
            "sw": "230320146", "soc": "230320463", "power": "230320473",
            "temp": "230320462", "charged_today": "230320469",
            "discharged_today": "230320470", "total_discharge": "230320108",
            "bus_v": "230320460", "bus_i": "230320461", "fe": "230320514",
            "total_charge": "230320107"},
        2: {"no": "230320253", "status": "230320464", "sn": "230320276",
            "sw": "230320145", "soc": "230320468", "power": "230320474",
            "temp": "230320467", "charged_today": "230320471",
            "discharged_today": "230320472", "total_discharge": "230320115",
            "bus_v": "230320465", "bus_i": "230320466", "fe": "230320515",
            "total_charge": "230320114"},
    }
    # FSP pack signal ids: {unit: {field: (pack1, pack2, pack3)}}
    fsp_pack = {
        1: {"no": ("230320265", "230320266", "230320267"),
            "firmware_version": ("230320148", "230320165", "230320181"),
            "serial_number": ("230320147", "230320164", "230320180"),
            "status": ("230320151", "230320168", "230320184"),
            "voltage": ("230320159", "230320174", "230320190"),
            "power": ("230320158", "230320173", "230320189"),
            "max_temperature": ("230320446", "230320448", "230320450"),
            "min_temperature": ("230320447", "230320449", "230320451"),
            "soc": ("230320152", "230320169", "230320185"),
            "total_discharge": ("230320163", "230320179", "230320194"),
            "health_check": ("230320492", "230320493", "230320494"),
            "heating_status": ("230320498", "230320499", "230320500")},
        2: {"no": ("230320268", "230320269", "230320270"),
            "firmware_version": ("230320196", "230320211", "230320226"),
            "serial_number": ("230320195", "230320210", "230320225"),
            "status": ("230320199", "230320214", "230320229"),
            "voltage": ("230320205", "230320220", "230320235"),
            "power": ("230320204", "230320219", "230320234"),
            "max_temperature": ("230320452", "230320454", "230320456"),
            "min_temperature": ("230320453", "230320455", "230320457"),
            "soc": ("230320200", "230320215", "230320230"),
            "total_discharge": ("230320209", "230320224", "230320239"),
            "health_check": ("230320495", "230320496", "230320497"),
            "heating_status": ("230320501", "230320502", "230320503")},
    }
    pack_fields = [
        # (field, name, kind, hs_template or None)
        ("no", "No.", "text", None),
        ("status", "Operating status", "text",
         "storage_unit_{u}_battery_pack_{p}_working_status"),
        ("firmware_version", "Firmware version", "text",
         "storage_unit_{u}_battery_pack_{p}_firmware_version"),
        ("serial_number", "Serial number", "text",
         "storage_unit_{u}_battery_pack_{p}_serial_number"),
        ("voltage", "Voltage", "voltage",
         "storage_unit_{u}_battery_pack_{p}_voltage"),
        ("power", "Charge/discharge power", "power",
         "storage_unit_{u}_battery_pack_{p}_charge_discharge_power"),
        ("soc", "State of charge", "battery",
         "storage_unit_{u}_battery_pack_{p}_state_of_capacity"),
        ("max_temperature", "Maximum temperature", "temp",
         "storage_unit_{u}_battery_pack_{p}_maximum_temperature"),
        ("min_temperature", "Minimum temperature", "temp",
         "storage_unit_{u}_battery_pack_{p}_minimum_temperature"),
        ("total_discharge", "Total discharge", "energy",
         "storage_unit_{u}_battery_pack_{p}_total_discharge"),
        ("health_check", "Health check", "text", None),
        ("heating_status", "Heating status", "text", None),
        # HS-only pack fields
        ("current", "Current", "current",
         "storage_unit_{u}_battery_pack_{p}_current"),
        ("soh_calibration", "SOH calibration", "text",
         "storage_unit_{u}_battery_pack_{p}_soh_calibration_status"),
        ("total_charge", "Total charge", "energy",
         "storage_unit_{u}_battery_pack_{p}_total_charge"),
    ]
    # FSP v3 semantic module keys (generated from "[Module N] ..." signal names)
    fsp_unit_sem = {
        u: {
            "status": f"module_{u}_working_status",
            "soc": f"module_{u}_soc",
            "power": f"module_{u}_charge_and_discharge_power",
            "temp": f"module_{u}_internal_temperature",
            "charged_today": f"module_{u}_daily_charge_energy",
            "discharged_today": f"module_{u}_daily_discharge_energy",
            "total_discharge": f"module_{u}_total_discharge_energy",
            "bus_v": f"module_{u}_bus_voltage",
            "bus_i": f"module_{u}_bus_current",
            "fe": f"module_{u}_fe_connection",
            "total_charge": f"module_{u}_total_charge_energy",
        }
        for u in (1, 2)
    }
    # FSP v3 semantic pack keys (generated from "[Battery pack N] ...")
    fsp_pack_sem = {
        "status": "operating_status",
        "voltage": "voltage",
        "power": "charge_discharge_power",
        "max_temperature": "maximum_temperature",
        "min_temperature": "minimum_temperature",
        "soc": "soc",
        "total_discharge": "total_discharge_energy",
        "health_check": "battery_health_check",
        "heating_status": "heating_status",
        "current": "current",
    }
    unit_devices = {1: DEVICE_BATTERY_UNIT_1, 2: DEVICE_BATTERY_UNIT_2}
    for u in (1, 2):
        dev = unit_devices[u]
        pref = f"battery_unit_{u}"
        sig = fsp_unit[u]
        sem = fsp_unit_sem[u]

        def unit_fsp(field, sig=sig, sem=sem):
            return [f"{BAT}:{sig[field]}", f"{BAT}:{sem[field]}"]
        d(_def(f"{pref}_working_mode", "Working mode", dev, "text",
               hs=f"storage_unit_{u}_working_mode_b", icon="mdi:battery-sync"))
        d(_def(f"{pref}_charged_today", "Charged today", dev, "energy",
               hs=f"storage_unit_{u}_current_day_charge_capacity",
               fsp=unit_fsp("charged_today"), icon="mdi:battery-plus"))
        d(_def(f"{pref}_discharged_today", "Discharged today", dev, "energy",
               hs=f"storage_unit_{u}_current_day_discharge_capacity",
               fsp=unit_fsp("discharged_today"), icon="mdi:battery-minus"))
        d(_def(f"{pref}_bus_current", "Bus current", dev, "current",
               hs=f"storage_unit_{u}_bus_current", fsp=unit_fsp("bus_i")))
        d(_def(f"{pref}_bus_voltage", "Bus voltage", dev, "voltage",
               hs=f"storage_unit_{u}_bus_voltage", fsp=unit_fsp("bus_v")))
        d(_def(f"{pref}_temperature", "Temperature", dev, "temp",
               hs=f"storage_unit_{u}_battery_temperature",
               fsp=unit_fsp("temp")))
        d(_def(f"{pref}_remaining_time", "Remaining charge/discharge time",
               dev, "minutes",
               hs=f"storage_unit_{u}_remaining_charge_dis_charge_time"))
        d(_def(f"{pref}_total_charge", "Total charge", dev, "energy",
               hs=f"storage_unit_{u}_total_charge",
               fsp=unit_fsp("total_charge")))
        d(_def(f"{pref}_total_discharge", "Total discharge", dev, "energy",
               hs=f"storage_unit_{u}_total_discharge",
               fsp=unit_fsp("total_discharge")))
        d(_def(f"{pref}_soc", "State of charge", dev, "battery",
               hs=f"storage_unit_{u}_state_of_capacity",
               fsp=unit_fsp("soc")))
        d(_def(f"{pref}_status", "Status", dev, "text",
               hs=f"storage_unit_{u}_running_status",
               fsp=unit_fsp("status"), icon="mdi:battery-heart-variant"))
        d(_def(f"{pref}_power", "Charge/discharge power", dev, "power",
               hs=f"storage_unit_{u}_charge_discharge_power",
               fsp=unit_fsp("power"), icon="mdi:battery-charging"))
        d(_def(f"{pref}_no", "No.", dev, "text",
               hs=f"storage_unit_{u}_no", fsp=f"{BAT}:{sig['no']}"))
        d(_def(f"{pref}_sn", "Serial number", dev, "text",
               fsp=f"{BAT}:{sig['sn']}"))
        d(_def(f"{pref}_software_version", "Software version", dev, "text",
               hs=f"storage_unit_{u}_software_version",
               fsp=f"{BAT}:{sig['sw']}"))
        d(_def(f"{pref}_fe_connection", "FE connection", dev, "text",
               fsp=unit_fsp("fe"), icon="mdi:lan-connect"))
        if u == 1:
            d(_def(f"{pref}_soh_calibration", "SOH calibration", dev, "text",
                   hs="storage_unit_soh_calibration_status"))
        for p in (1, 2, 3):
            for f_key, f_name, f_kind, hs_tpl in pack_fields:
                hs_reg = hs_tpl.format(u=u, p=p) if hs_tpl else None
                fsp_patterns = []
                if f_key in fsp_pack[u]:
                    fsp_patterns.append(f"{BAT}:{fsp_pack[u][f_key][p - 1]}")
                if f_key in fsp_pack_sem:
                    fsp_patterns.append(
                        f"{BAT}:module_{u}_bp_{p}_{fsp_pack_sem[f_key]}"
                    )
                fsp_sig = fsp_patterns or None
                if not hs_reg and not fsp_sig:
                    continue
                d(_def(f"{pref}_pack_{p}_{f_key}", f"Pack {p} {f_name.lower()}",
                       dev, f_kind, hs=hs_reg, fsp=fsp_sig))

    # ---------------- Plant ----------------
    d(_def("plant_power", "Realtime power", DP, "power",
           fs="realtime_power", fsp=f"{PLT}:flow_solar_power",
           icon="mdi:solar-power-variant"))
    d(_def("plant_energy_today", "Energy today", DP, "energy",
           fs="total_current_day_energy", fsp=f"{PLT}:dailyEnergy"))
    d(_def("plant_energy_month", "Energy this month", DP, "energy",
           fs="total_current_month_energy", fsp=f"{PLT}:monthEnergy"))
    d(_def("plant_energy_year", "Energy this year", DP, "energy",
           fs="total_current_year_energy", fsp=f"{PLT}:yearEnergy"))
    d(_def("plant_energy_total", "Energy total", DP, "energy",
           fs="total_lifetime_energy", fsp=f"{PLT}:cumulativeEnergy"))
    d(_def("plant_income_today", "Income today", DP, "text",
           fsp=f"{PLT}:dailyIncome", icon="mdi:cash"))
    d(_def("self_used_energy_today", "Self-used energy today", DP, "energy_total",
           fsp=f"{PLT}:totalSelfUseEnergy", icon="mdi:home-battery"))
    d(_def("consumption_today", "Consumption today", DP, "energy_total",
           hs="consumption_today",
           fsp=f"{PLT}:dailyUseEnergy", icon="mdi:home-lightning-bolt"))
    d(_def("pv_self_consumption_energy", "PV self-consumption", DP, "energy_total",
           fsp=f"{PLT}:pvSelfConsumptionEnergy"))
    d(_def("pv_feed_in_energy_today", "PV feed-in energy today", DP, "energy",
           hs="feed_in_to_grid_today",
           fsp=f"{PLT}:totalFeedInEnergy", icon="mdi:transmission-tower-import"))
    d(_def("imported_grid_energy_today", "Imported grid energy today", DP,
           "energy", hs="supply_from_grid_today",
           fsp=f"{PLT}:totalGridImportEnergy",
           icon="mdi:transmission-tower-export"))
    d(_def("total_consumption", "Total consumption", DP, "energy_total",
           hs="total_energy_consumption",
           fsp=f"{PLT}:totalConsumptionEnergy"))
    d(_def("grid_import_ratio", "Grid import ratio", DP, "percent",
           fsp=f"{PLT}:gridImportRatio", icon="mdi:percent"))
    d(_def("self_consumption_ratio", "Self-consumption ratio", DP, "percent",
           fsp=f"{PLT}:pvSelfConsumptionRatio", icon="mdi:percent"))
    d(_def("self_consumption_ratio_by_production",
           "Self-consumption ratio (by production)", DP, "percent",
           fsp=f"{PLT}:pvSelfConsumptionRatioByProduction", icon="mdi:percent"))
    d(_def("flow_battery_power", "Flow battery power", DP, "power",
           fsp=f"{PLT}:flow_battery_power", icon="mdi:battery-arrow-up-outline"))
    d(_def("flow_load_power", "Flow load power", DP, "power",
           fsp=f"{PLT}:flow_load_power", icon="mdi:home-lightning-bolt-outline"))
    d(_def("flow_grid_power", "Flow grid power", DP, "power",
           fsp=f"{PLT}:flow_grid_power", icon="mdi:transmission-tower"))

    # ---------------- EMMA / Smart Assistant ----------------
    # Configuration parameters from FusionSolarPlus >= 2.3.5
    # (deviceExt/get-config-signals, refreshed at most every 5 minutes).
    # FSP-only: huawei_solar exposes the comparable settings as writable
    # number/select entities, FusionSolar does not expose them at all.
    # Enumerations are mapped as plain text: the hub does not carry the
    # source option list, and an ENUM device class without options is invalid.
    d(_def("emma_peak_power", "Peak power", DE, "power",
           fsp=[f"{EMMA}:230700179", f"{EMMA}:peak_power"], icon="mdi:speedometer"))
    d(_def("emma_peak_shaving_mode", "Peak shaving mode", DE, "text",
           fsp=[f"{EMMA}:230700177", f"{EMMA}:peak_shaving"], icon="mdi:chart-sankey", diagnostic=True))
    d(_def("emma_peak_shaving_backup_soc", "Peak shaving backup SOC", DE,
           "percent", fsp=[f"{EMMA}:230700178", f"{EMMA}:backup_power_soc_for_peak_shaving"], icon="mdi:battery-lock",
           diagnostic=True))
    d(_def("emma_working_mode", "Working mode", DE, "text",
           fsp=[f"{EMMA}:21021", f"{EMMA}:working_mode"], icon="mdi:cog-sync", diagnostic=True))
    d(_def("emma_active_power_control_mode", "Active power control mode", DE,
           "text", fsp=[f"{EMMA}:21115", f"{EMMA}:active_power_control_mode"], icon="mdi:car-speed-limiter",
           diagnostic=True))
    d(_def("emma_max_grid_feed_in_power", "Maximum grid feed-in power", DE,
           "power", fsp=[f"{EMMA}:21098", f"{EMMA}:max_grid_feed_in_power"],
           icon="mdi:transmission-tower-import", diagnostic=True))
    d(_def("emma_max_mains_power", "Maximum mains power", DE, "power",
           fsp=[f"{EMMA}:230700200", f"{EMMA}:maximum_mains_power"], icon="mdi:transmission-tower-export",
           diagnostic=True))
    d(_def("emma_allowed_ac_charge_power", "Allowed AC charge power", DE,
           "power", fsp=[f"{EMMA}:21110", f"{EMMA}:allowed_ac_charge_power"], icon="mdi:battery-arrow-up",
           diagnostic=True))
    d(_def("emma_charge_from_ac", "Charge from AC", DE, "text",
           fsp=[f"{EMMA}:230700278", f"{EMMA}:charge_from_ac"], icon="mdi:battery-charging-outline",
           diagnostic=True))
    d(_def("emma_grid_charge_cutoff_soc", "Grid charge cutoff SOC", DE,
           "percent", fsp=[f"{EMMA}:230700279", f"{EMMA}:grid_charge_cutoff_soc"], icon="mdi:battery-sync",
           diagnostic=True))
    d(_def("emma_pv_power_priority", "PV power priority", DE, "text",
           fsp=[f"{EMMA}:230700180", f"{EMMA}:pv_power_priority"],
           icon="mdi:solar-power-variant-outline", diagnostic=True))
    # fmt: on

    return defs


SENSOR_DEFS: list[HubSensorDef] = _build()
SENSOR_DEFS_BY_KEY = {d.key: d for d in SENSOR_DEFS}


@dataclass(frozen=True)
class HubControlDef:
    """Writable control proxied from a source integration.

    Controls have no failover: only huawei_solar (Modbus) provides
    writable entities. The hub entity mirrors the source state and
    forwards commands to the source entity via service calls.
    """

    key: str
    name: str
    device: str
    platform: str  # "switch" | "select"
    matchers: dict[str, list[str]] = field(default_factory=dict)
    fallbacks: dict[str, list[str]] = field(default_factory=dict)
    icon: str | None = None


# fmt: off
CONTROL_DEFS: list[HubControlDef] = [
    HubControlDef(
        key="inverter_power", name="Inverter", device=DEVICE_INVERTER,
        platform="switch", icon="mdi:power",
        matchers={HS: ["startup"]},
        fallbacks={HS: ["inverter_inverter_on_off", "inverter_on_off"]},
    ),
    HubControlDef(
        key="battery_charge_from_grid", name="Charge from grid",
        device=DEVICE_BATTERY, platform="switch", icon="mdi:battery-charging-outline",
        matchers={HS: ["storage_charge_from_grid_function"]},
        fallbacks={HS: ["battery_charge_from_grid"]},
    ),
    HubControlDef(
        key="mppt_multimodal_scanning", name="MPPT multimodal scanning",
        device=DEVICE_INVERTER, platform="switch", icon="mdi:sun-compass",
        matchers={HS: ["mppt_multimodal_scanning"]},
        fallbacks={HS: ["inverter_mppt_multimodal_scanning"]},
    ),
    HubControlDef(
        key="battery_working_mode_select", name="Working mode",
        device=DEVICE_BATTERY, platform="select", icon="mdi:battery-sync",
        matchers={HS: ["storage_working_mode_settings"]},
        fallbacks={HS: ["battery_working_mode"]},
    ),
    HubControlDef(
        key="battery_excess_pv_energy_use_in_tou", name="Excess PV energy use in TOU",
        device=DEVICE_BATTERY, platform="select", icon="mdi:solar-power-variant-outline",
        matchers={HS: ["storage_excess_pv_energy_use_in_tou"]},
        fallbacks={HS: ["battery_excess_pv_energy_use_in_tou"]},
    ),
    HubControlDef(
        key="battery_capacity_control_mode", name="Capacity control mode",
        device=DEVICE_BATTERY, platform="select", icon="mdi:battery-sync-outline",
        matchers={HS: ["storage_capacity_control_mode"]},
        fallbacks={HS: ["battery_capacity_control_mode"]},
    ),
    # ---- number proxies (huawei_solar setpoints) ----
    HubControlDef(
        key="inverter_power_derating_percent", name="Active power derating (%)",
        device=DEVICE_INVERTER, platform="number", icon="mdi:car-speed-limiter",
        matchers={HS: ["active_power_percentage_derating"]},
    ),
    HubControlDef(
        key="inverter_power_derating_watt", name="Active power derating (W)",
        device=DEVICE_INVERTER, platform="number", icon="mdi:car-speed-limiter",
        matchers={HS: ["active_power_fixed_value_derating"]},
    ),
    HubControlDef(
        key="mppt_scanning_interval", name="MPPT scanning interval",
        device=DEVICE_INVERTER, platform="number", icon="mdi:timer-cog-outline",
        matchers={HS: ["mppt_scanning_interval"]},
    ),
    HubControlDef(
        key="battery_maximum_charging_power", name="Maximum charging power",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-arrow-up",
        matchers={HS: ["storage_maximum_charging_power"]},
    ),
    HubControlDef(
        key="battery_maximum_discharging_power", name="Maximum discharging power",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-arrow-down",
        matchers={HS: ["storage_maximum_discharging_power"]},
    ),
    HubControlDef(
        key="battery_end_of_charge_soc", name="End of charge SOC",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-charging-high",
        matchers={HS: ["storage_charging_cutoff_capacity"]},
    ),
    HubControlDef(
        key="battery_end_of_discharge_soc", name="End of discharge SOC",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-off-outline",
        matchers={HS: ["storage_discharging_cutoff_capacity"]},
    ),
    HubControlDef(
        key="battery_backup_power_soc", name="Backup power SOC",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-lock",
        matchers={HS: ["storage_backup_power_state_of_charge"]},
    ),
    HubControlDef(
        key="battery_grid_charge_cutoff_soc", name="Grid charge cutoff SOC",
        device=DEVICE_BATTERY, platform="number", icon="mdi:battery-sync",
        matchers={HS: ["storage_grid_charge_cutoff_state_of_charge"]},
    ),
    HubControlDef(
        key="battery_grid_charge_maximum_power", name="Grid charge maximum power",
        device=DEVICE_BATTERY, platform="number", icon="mdi:transmission-tower-import",
        matchers={HS: ["storage_power_of_charge_from_grid"]},
    ),
    HubControlDef(
        key="battery_peak_shaving_soc", name="Peak shaving SOC",
        device=DEVICE_BATTERY, platform="number", icon="mdi:chart-sankey",
        matchers={HS: ["storage_capacity_control_soc_peak_shaving"]},
    ),
    # ---- button proxies ----
    HubControlDef(
        key="battery_stop_forcible_charge", name="Stop forcible charge",
        device=DEVICE_BATTERY, platform="button", icon="mdi:stop-circle-outline",
        matchers={HS: ["stop_forcible_charge"]},
    ),
]
# fmt: on

CONTROL_DEFS_BY_KEY = {d.key: d for d in CONTROL_DEFS}
