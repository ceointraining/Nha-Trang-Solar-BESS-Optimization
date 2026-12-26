
"""
WP2 — Independent QA Validator
Normalized 1 kWp DC Solar PV Generation Model for Nha Trang (2025).

Validates:
- Dataset structure and timestamp alignment with WP1.
- Weather input preservation.
- Solar geometry and POA reconciliation.
- Faiman module-temperature behavior.
- DC power/loss/energy reconciliation.
- Independent PVWatts DC and inverter AC calculations.
- Inverter AC limit.

Important:
- This validator independently recomputes the PVWatts DC and AC
  calculations using the same configured assumptions as the model.
- NASA POWER weather data are gridded data, not onsite measurements.
- Hotel demand in WP1 is synthetic.
- Clipping intervals are diagnostic estimates based on AC output
  reaching the configured inverter limit.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import numpy as np
import pandas as pd
import pvlib
import yaml


# ---------------------------------------------------------------------
# Paths and global tolerances
# ---------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = ROOT / "config" / "config.yaml"
WP2_CONFIG_PATH = ROOT / "config" / "wp2_pv_assumptions.yaml"

MASTER_CSV = ROOT / "data" / "processed" / "master_nhatrang_2025.csv"
PV_CSV = ROOT / "data" / "processed" / "pv_generation_2025.csv"

QA_JSON = ROOT / "results" / "tables" / "wp2_pv_qa_summary.json"
SUMMARY_JSON = ROOT / "results" / "tables" / "wp2_pv_summary.json"

EXPECTED_HOURS = 8760

TIMESTAMP_TOLERANCE_SECONDS = 0.0
WEATHER_TOLERANCE = 1.1e-4

POWER_TOLERANCE_KW = 3.0e-6
ENERGY_TOLERANCE_KWH = 3.0e-6
POA_TOLERANCE_WM2 = 2.0e-4
TEMPERATURE_TOLERANCE_C = 1.1e-4

AC_CAP_TOLERANCE_KW = 2.0e-6
NIGHT_IRRADIANCE_TOLERANCE = 1.0e-4


# ---------------------------------------------------------------------
# General helpers
# ---------------------------------------------------------------------

def load_yaml(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError(f"Missing configuration file: {path}")

    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}")

    return data


def require_mapping(data: dict, key: str, parent: str = "config") -> dict:
    value = data.get(key)

    if not isinstance(value, dict):
        raise ValueError(f"Missing or invalid mapping: {parent}.{key}")

    return value


def require_columns(
    df: pd.DataFrame,
    columns: list[str],
    dataset_name: str,
) -> None:
    missing = sorted(set(columns) - set(df.columns))

    if missing:
        raise ValueError(
            f"{dataset_name} is missing required columns: {missing}"
        )


def numeric_array(df: pd.DataFrame, column: str) -> np.ndarray:
    values = pd.to_numeric(
        df[column],
        errors="raise",
    ).to_numpy(dtype=float)

    if not np.isfinite(values).all():
        raise ValueError(
            f"Column '{column}' contains NaN or infinite values."
        )

    return values


def safe_float(value: Any, name: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Configuration value '{name}' must be numeric."
        ) from exc

    if not np.isfinite(result):
        raise ValueError(
            f"Configuration value '{name}' must be finite."
        )

    return result


def add_check(
    checks: list[dict],
    name: str,
    passed: bool,
    detail: str,
) -> None:
    checks.append({
        "check": name,
        "status": "PASS" if bool(passed) else "FAIL",
        "detail": str(detail),
    })


def max_abs_difference(a: np.ndarray, b: np.ndarray) -> float:
    return float(np.max(np.abs(a - b)))


def load_local_timestamps(
    values: pd.Series,
    timezone: str,
    label: str,
) -> pd.DatetimeIndex:
    parsed = pd.to_datetime(values, errors="raise")

    if parsed.isna().any():
        raise ValueError(f"{label} contains missing timestamps.")

    if parsed.dt.tz is None:
        parsed = parsed.dt.tz_localize(
            timezone,
            ambiguous="raise",
            nonexistent="raise",
        )
    else:
        parsed = parsed.dt.tz_convert(timezone)

    return pd.DatetimeIndex(parsed)


def load_utc_timestamps(
    values: pd.Series,
    label: str,
) -> pd.DatetimeIndex:
    parsed = pd.to_datetime(
        values,
        errors="raise",
        utc=True,
    )

    if parsed.isna().any():
        raise ValueError(f"{label} contains missing UTC timestamps.")

    return pd.DatetimeIndex(parsed)


# ---------------------------------------------------------------------
# Configuration and input loading
# ---------------------------------------------------------------------

def load_inputs():
    cfg = load_yaml(CONFIG_PATH)
    wp2 = load_yaml(WP2_CONFIG_PATH)

    location = require_mapping(cfg, "location")
    pv_cfg = require_mapping(cfg, "pv")

    system = require_mapping(wp2, "system")
    solar_cfg = require_mapping(wp2, "solar_position")
    trans_cfg = require_mapping(wp2, "transposition")
    temp_cfg = require_mapping(wp2, "temperature_model")
    dc_cfg = require_mapping(wp2, "dc_model")
    inv_cfg = require_mapping(wp2, "inverter_model")

    timezone = str(location["timezone"])
    target_year = int(location["target_year"])

    latitude = safe_float(
        location["latitude"],
        "location.latitude",
    )

    longitude = safe_float(
        location["longitude"],
        "location.longitude",
    )

    elevation = safe_float(
        location.get("nasa_returned_elevation_m", 0.0),
        "location.nasa_returned_elevation_m",
    )

    ref_dc_kwp = safe_float(
        system["reference_dc_capacity_kwp"],
        "system.reference_dc_capacity_kwp",
    )

    ref_dc_w = ref_dc_kwp * 1000.0

    tilt = safe_float(
        system["surface_tilt_deg"],
        "system.surface_tilt_deg",
    )

    azimuth = safe_float(
        system["surface_azimuth_deg"],
        "system.surface_azimuth_deg",
    )

    albedo = safe_float(
        system["ground_albedo"],
        "system.ground_albedo",
    )

    midpoint_minutes = safe_float(
        solar_cfg["midpoint_shift_minutes"],
        "solar_position.midpoint_shift_minutes",
    )

    solar_method = str(solar_cfg["method"])
    dni_extra_method = str(trans_cfg["dni_extra_method"])

    transposition_model = str(pv_cfg["transposition_model"])

    gamma = safe_float(
        pv_cfg["gamma_pmax_per_c"],
        "pv.gamma_pmax_per_c",
    )

    dc_ac_ratio = safe_float(
        pv_cfg["dc_ac_ratio"],
        "pv.dc_ac_ratio",
    )

    u0 = safe_float(temp_cfg["u0"], "temperature_model.u0")
    u1 = safe_float(temp_cfg["u1"], "temperature_model.u1")

    temp_ref = safe_float(
        dc_cfg["temp_ref_c"],
        "dc_model.temp_ref_c",
    )

    dc_loss_fraction = safe_float(
        dc_cfg["dc_loss_fraction"],
        "dc_model.dc_loss_fraction",
    )

    eta_nom = safe_float(
        inv_cfg["eta_inv_nom"],
        "inverter_model.eta_inv_nom",
    )

    eta_ref = safe_float(
        inv_cfg["eta_inv_ref"],
        "inverter_model.eta_inv_ref",
    )

    if ref_dc_kwp <= 0 or dc_ac_ratio <= 0:
        raise ValueError("Reference DC capacity and DC/AC ratio must be positive.")

    if not 0 <= dc_loss_fraction <= 1:
        raise ValueError("DC loss fraction must be between 0 and 1.")

    if not 0 < eta_nom <= 1 or not 0 < eta_ref <= 1:
        raise ValueError("Inverter efficiencies must be between 0 and 1.")

    if not -1 < gamma < 0:
        raise ValueError("Expected a negative PV temperature coefficient.")

    if not np.isclose(midpoint_minutes, 30.0, atol=1e-9, rtol=0):
        raise ValueError(
            "This validator expects a 30-minute midpoint shift "
            "for hourly data."
        )

    if transposition_model.lower() != "haydavies":
        raise ValueError(
            "This validator expects the Hay-Davies transposition model."
        )

    master = pd.read_csv(MASTER_CSV)
    pv = pd.read_csv(PV_CSV)

    return {
        "cfg": cfg,
        "wp2": wp2,
        "master": master,
        "pv": pv,
        "timezone": timezone,
        "target_year": target_year,
        "latitude": latitude,
        "longitude": longitude,
        "elevation": elevation,
        "ref_dc_kwp": ref_dc_kwp,
        "ref_dc_w": ref_dc_w,
        "tilt": tilt,
        "azimuth": azimuth,
        "albedo": albedo,
        "midpoint_minutes": midpoint_minutes,
        "solar_method": solar_method,
        "dni_extra_method": dni_extra_method,
        "transposition_model": transposition_model,
        "gamma": gamma,
        "dc_ac_ratio": dc_ac_ratio,
        "u0": u0,
        "u1": u1,
        "temp_ref": temp_ref,
        "dc_loss_fraction": dc_loss_fraction,
        "eta_nom": eta_nom,
        "eta_ref": eta_ref,
    }


# ---------------------------------------------------------------------
# Main QA
# ---------------------------------------------------------------------

def run_validation() -> dict:
    d = load_inputs()

    master = d["master"]
    pv = d["pv"]

    timezone = d["timezone"]
    target_year = d["target_year"]

    checks: list[dict] = []

    # Required columns.
    master_required = [
        "timestamp",
        "timestamp_utc",
        "interval_hours",
        "ghi",
        "dni",
        "dhi",
        "temp_air",
        "wind_speed",
        "is_load_synthetic",
    ]

    pv_required = [
        "timestamp",
        "timestamp_utc",
        "interval_hours",
        "solar_zenith_deg",
        "solar_apparent_zenith_deg",
        "solar_azimuth_deg",
        "ghi_wm2",
        "dni_wm2",
        "dhi_wm2",
        "poa_direct_wm2",
        "poa_sky_diffuse_wm2",
        "poa_ground_diffuse_wm2",
        "poa_global_wm2",
        "effective_irradiance_wm2",
        "temp_air_c",
        "wind_speed_ms",
        "temp_module_c",
        "pv_dc_gross_kw",
        "pv_dc_loss_kw",
        "pv_dc_kw",
        "pv_ac_kw",
        "pv_dc_gross_energy_kwh",
        "pv_dc_loss_energy_kwh",
        "pv_dc_net_energy_kwh",
        "pv_energy_kwh",
    ]

    require_columns(master, master_required, "WP1 master dataset")
    require_columns(pv, pv_required, "WP2 PV dataset")

    add_check(
        checks,
        "01_required_columns",
        True,
        "All required WP1 and WP2 columns are present.",
    )

    # Record count.
    row_count_pass = (
        len(master) == EXPECTED_HOURS
        and len(pv) == EXPECTED_HOURS
    )

    add_check(
        checks,
        "02_expected_hourly_record_count",
        row_count_pass,
        f"WP1 rows={len(master)}, WP2 rows={len(pv)}, "
        f"expected={EXPECTED_HOURS}.",
    )

    # Parse timestamps.
    master_local = load_local_timestamps(
        master["timestamp"],
        timezone,
        "WP1 local timestamps",
    )

    pv_local = load_local_timestamps(
        pv["timestamp"],
        timezone,
        "WP2 local timestamps",
    )

    master_utc = load_utc_timestamps(
        master["timestamp_utc"],
        "WP1 UTC timestamps",
    )

    pv_utc = load_utc_timestamps(
        pv["timestamp_utc"],
        "WP2 UTC timestamps",
    )

    # Timestamp uniqueness and order.
    timestamp_order_pass = (
        master_local.is_unique
        and pv_local.is_unique
        and master_local.is_monotonic_increasing
        and pv_local.is_monotonic_increasing
    )

    add_check(
        checks,
        "03_timestamp_uniqueness_and_order",
        timestamp_order_pass,
        "Both datasets have unique, chronologically ordered local timestamps.",
    )

    # Expected calendar.
    expected_local = pd.date_range(
        start=f"{target_year}-01-01 00:00:00",
        periods=EXPECTED_HOURS,
        freq="h",
        tz=timezone,
    )

    calendar_pass = (
        master_local.equals(expected_local)
        and pv_local.equals(expected_local)
    )

    add_check(
        checks,
        "04_complete_target_year_calendar",
        calendar_pass,
        f"Both datasets match the complete {target_year} hourly calendar.",
    )

    # Local and UTC alignment.
    expected_utc = expected_local.tz_convert("UTC")

    utc_consistency_pass = (
        master_utc.equals(expected_utc)
        and pv_utc.equals(expected_utc)
    )

    add_check(
        checks,
        "05_utc_local_timestamp_consistency",
        utc_consistency_pass,
        "UTC timestamps match the local timestamps after timezone conversion.",
    )

    # WP1-WP2 exact timestamp alignment.
    timestamp_alignment_pass = (
        master_local.equals(pv_local)
        and master_utc.equals(pv_utc)
    )

    add_check(
        checks,
        "06_exact_wp1_wp2_timestamp_alignment",
        timestamp_alignment_pass,
        "WP2 timestamps align exactly with the WP1 master dataset.",
    )

    # Interval duration.
    master_interval = numeric_array(master, "interval_hours")
    pv_interval = numeric_array(pv, "interval_hours")

    interval_pass = (
        np.allclose(master_interval, 1.0, rtol=0, atol=1e-9)
        and np.allclose(pv_interval, 1.0, rtol=0, atol=1e-9)
    )

    add_check(
        checks,
        "07_hourly_interval_duration",
        interval_pass,
        "All WP1 and WP2 interval_hours values equal 1.0.",
    )

    # Finite numeric values.
    master_numeric_columns = [
        "interval_hours",
        "ghi",
        "dni",
        "dhi",
        "temp_air",
        "wind_speed",
    ]

    pv_numeric_columns = [
        c for c in pv_required
        if c not in ["timestamp", "timestamp_utc"]
    ]

    master_finite = all(
        np.isfinite(numeric_array(master, c)).all()
        for c in master_numeric_columns
    )

    pv_finite = all(
        np.isfinite(numeric_array(pv, c)).all()
        for c in pv_numeric_columns
    )

    add_check(
        checks,
        "08_finite_numeric_values",
        master_finite and pv_finite,
        "All required numeric inputs and outputs are finite.",
    )

    # Weather input preservation.
    weather_pairs = [
        ("ghi", "ghi_wm2"),
        ("dni", "dni_wm2"),
        ("dhi", "dhi_wm2"),
        ("temp_air", "temp_air_c"),
        ("wind_speed", "wind_speed_ms"),
    ]

    weather_differences = {}

    for master_col, pv_col in weather_pairs:
        source = numeric_array(master, master_col)
        output = numeric_array(pv, pv_col)

        if master_col in ["ghi", "dni", "dhi"]:
            expected = source / master_interval
        else:
            expected = source

        weather_differences[pv_col] = max_abs_difference(
            output,
            expected,
        )

    max_weather_difference = max(weather_differences.values())

    weather_alignment_pass = (
        max_weather_difference <= WEATHER_TOLERANCE
    )

    add_check(
        checks,
        "09_weather_input_alignment",
        weather_alignment_pass,
        f"Maximum WP1-to-WP2 weather difference="
        f"{max_weather_difference:.8f}; "
        f"tolerance={WEATHER_TOLERANCE:.8f}.",
    )

    # Synthetic load provenance.
    flags = (
        master["is_load_synthetic"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    provenance_pass = flags.isin(["true", "1"]).all()

    add_check(
        checks,
        "10_synthetic_load_provenance",
        provenance_pass,
        "All WP1 records explicitly identify hotel demand as synthetic."
        if provenance_pass
        else "One or more WP1 records are not explicitly marked synthetic.",
    )

    # Nonnegative irradiance and wind inputs.
    irradiance_columns = [
        "ghi_wm2",
        "dni_wm2",
        "dhi_wm2",
        "poa_direct_wm2",
        "poa_sky_diffuse_wm2",
        "poa_ground_diffuse_wm2",
        "poa_global_wm2",
        "effective_irradiance_wm2",
    ]

    irradiance_min = min(
        float(np.min(numeric_array(pv, c)))
        for c in irradiance_columns
    )

    wind_min = float(np.min(numeric_array(pv, "wind_speed_ms")))

    irradiance_pass = (
        irradiance_min >= -1e-6
        and wind_min >= -1e-6
    )

    add_check(
        checks,
        "11_nonnegative_irradiance_and_wind",
        irradiance_pass,
        f"Minimum irradiance={irradiance_min:.8f} W/m²; "
        f"minimum wind={wind_min:.8f} m/s.",
    )

    # Solar angle ranges.
    zenith = numeric_array(pv, "solar_zenith_deg")
    apparent_zenith = numeric_array(pv, "solar_apparent_zenith_deg")
    solar_azimuth = numeric_array(pv, "solar_azimuth_deg")

    solar_angles_pass = (
        np.all((zenith >= 0) & (zenith <= 180))
        and np.all((apparent_zenith >= 0) & (apparent_zenith <= 180))
        and np.all((solar_azimuth >= 0) & (solar_azimuth <= 360))
    )

    add_check(
        checks,
        "12_solar_angle_ranges",
        solar_angles_pass,
        "Solar zenith and apparent zenith are within 0–180 degrees; "
        "azimuth is within 0–360 degrees.",
    )

    # POA component reconciliation.
    poa_direct = numeric_array(pv, "poa_direct_wm2")
    poa_sky = numeric_array(pv, "poa_sky_diffuse_wm2")
    poa_ground = numeric_array(pv, "poa_ground_diffuse_wm2")
    poa_global = numeric_array(pv, "poa_global_wm2")

    poa_reconstructed = poa_direct + poa_sky + poa_ground

    poa_error = max_abs_difference(
        poa_global,
        poa_reconstructed,
    )

    poa_pass = poa_error <= POA_TOLERANCE_WM2

    add_check(
        checks,
        "13_poa_component_reconciliation",
        poa_pass,
        f"Maximum POA component reconciliation error="
        f"{poa_error:.8f} W/m²; "
        f"tolerance={POA_TOLERANCE_WM2:.8f} W/m².",
    )

    # Effective irradiance approximation.
    effective = numeric_array(pv, "effective_irradiance_wm2")

    effective_error = max_abs_difference(
        effective,
        poa_global,
    )

    effective_pass = effective_error <= POA_TOLERANCE_WM2

    add_check(
        checks,
        "14_effective_irradiance_equals_poa",
        effective_pass,
        f"Maximum effective-irradiance versus POA difference="
        f"{effective_error:.8f} W/m².",
    )

    # Faiman temperature plausibility.
    temp_air = numeric_array(pv, "temp_air_c")
    temp_module = numeric_array(pv, "temp_module_c")

    temp_rise = temp_module - temp_air

    min_temp_rise = float(np.min(temp_rise))
    max_temp_rise = float(np.max(temp_rise))

    temp_min = float(np.min(temp_module))
    temp_max = float(np.max(temp_module))

    # Faiman with nonnegative POA and wind should not produce
    # module temperature materially below ambient temperature.
    temperature_pass = (
        temp_min >= -20.0
        and temp_max <= 100.0
        and min_temp_rise >= -1e-3
    )

    add_check(
        checks,
        "15_module_temperature_plausibility",
        temperature_pass,
        f"Module temperature range={temp_min:.3f} to "
        f"{temp_max:.3f} °C; temperature rise range="
        f"{min_temp_rise:.4f} to {max_temp_rise:.4f} °C.",
    )

    # Nonnegative DC and AC power.
    dc_gross = numeric_array(pv, "pv_dc_gross_kw")
    dc_loss = numeric_array(pv, "pv_dc_loss_kw")
    dc_net = numeric_array(pv, "pv_dc_kw")
    ac = numeric_array(pv, "pv_ac_kw")

    nonnegative_power_pass = (
        np.min(dc_gross) >= -1e-9
        and np.min(dc_loss) >= -1e-9
        and np.min(dc_net) >= -1e-9
        and np.min(ac) >= -1e-9
    )

    add_check(
        checks,
        "16_nonnegative_power_outputs",
        nonnegative_power_pass,
        f"Minimum gross DC={np.min(dc_gross):.8f} kW; "
        f"net DC={np.min(dc_net):.8f} kW; "
        f"AC={np.min(ac):.8f} kW.",
    )

    # DC loss fraction consistency.
    expected_loss = dc_gross * d["dc_loss_fraction"]

    loss_error = max_abs_difference(
        dc_loss,
        expected_loss,
    )

    loss_pass = loss_error <= POWER_TOLERANCE_KW

    add_check(
        checks,
        "17_dc_loss_fraction",
        loss_pass,
        f"Maximum DC loss calculation difference="
        f"{loss_error:.9f} kW.",
    )

    # DC power reconciliation.
    dc_power_error = max_abs_difference(
        dc_gross - dc_loss,
        dc_net,
    )

    dc_power_pass = dc_power_error <= POWER_TOLERANCE_KW

    add_check(
        checks,
        "18_dc_power_reconciliation",
        dc_power_pass,
        f"Maximum DC power reconciliation error="
        f"{dc_power_error:.9f} kW.",
    )

    # DC energy reconciliation.
    gross_energy = numeric_array(
        pv,
        "pv_dc_gross_energy_kwh",
    )

    loss_energy = numeric_array(
        pv,
        "pv_dc_loss_energy_kwh",
    )

    net_energy = numeric_array(
        pv,
        "pv_dc_net_energy_kwh",
    )

    energy_interval = numeric_array(
        pv,
        "interval_hours",
    )

    expected_gross_energy = dc_gross * energy_interval
    expected_loss_energy = dc_loss * energy_interval
    expected_net_energy = dc_net * energy_interval

    energy_component_error = max(
        max_abs_difference(gross_energy, expected_gross_energy),
        max_abs_difference(loss_energy, expected_loss_energy),
        max_abs_difference(net_energy, expected_net_energy),
    )

    dc_energy_reconciliation_error = max_abs_difference(
        gross_energy - loss_energy,
        net_energy,
    )

    dc_energy_pass = (
        energy_component_error <= ENERGY_TOLERANCE_KWH
        and dc_energy_reconciliation_error <= ENERGY_TOLERANCE_KWH
    )

    add_check(
        checks,
        "19_dc_energy_reconciliation",
        dc_energy_pass,
        f"Maximum component energy error="
        f"{energy_component_error:.9f} kWh; "
        f"gross-loss-net error="
        f"{dc_energy_reconciliation_error:.9f} kWh.",
    )

    # AC energy reconciliation.
    ac_energy = numeric_array(pv, "pv_energy_kwh")
    expected_ac_energy = ac * energy_interval

    ac_energy_error = max_abs_difference(
        ac_energy,
        expected_ac_energy,
    )

    ac_energy_pass = ac_energy_error <= ENERGY_TOLERANCE_KWH

    add_check(
        checks,
        "20_ac_energy_reconciliation",
        ac_energy_pass,
        f"Maximum AC energy calculation difference="
        f"{ac_energy_error:.9f} kWh.",
    )

    # Inverter AC limit.
    ac_limit_kw = d["ref_dc_kwp"] / d["dc_ac_ratio"]

    peak_ac_kw = float(np.max(ac))

    ac_limit_pass = (
        peak_ac_kw <= ac_limit_kw + AC_CAP_TOLERANCE_KW
    )

    add_check(
        checks,
        "21_inverter_ac_limit",
        ac_limit_pass,
        f"Peak AC={peak_ac_kw:.8f} kW; "
        f"configured AC limit={ac_limit_kw:.8f} kW.",
    )

    # Independent PVWatts DC recomputation.
    expected_dc_gross_w = np.asarray(
        pvlib.pvsystem.pvwatts_dc(
            effective_irradiance=effective,
            temp_cell=temp_module,
            pdc0=d["ref_dc_w"],
            gamma_pdc=d["gamma"],
            temp_ref=d["temp_ref"],
        ),
        dtype=float,
    )

    expected_dc_gross_kw = np.maximum(
        expected_dc_gross_w,
        0.0,
    ) / 1000.0

    dc_model_error = max_abs_difference(
        dc_gross,
        expected_dc_gross_kw,
    )

    independent_dc_pass = (
        dc_model_error <= POWER_TOLERANCE_KW
    )

    add_check(
        checks,
        "22_independent_pvwatts_dc_crosscheck",
        independent_dc_pass,
        f"Maximum independent PVWatts DC difference="
        f"{dc_model_error:.9f} kW; "
        f"tolerance={POWER_TOLERANCE_KW:.9f} kW.",
    )

    # Independent PVWatts inverter recomputation.
    ac_limit_w = ac_limit_kw * 1000.0

    pdc0_inverter_w = (
        ac_limit_w / d["eta_nom"]
    )

    expected_ac_raw_w = np.asarray(
        pvlib.inverter.pvwatts(
            pdc=dc_net * 1000.0,
            pdc0=pdc0_inverter_w,
            eta_inv_nom=d["eta_nom"],
            eta_inv_ref=d["eta_ref"],
        ),
        dtype=float,
    )

    expected_ac_w = np.where(
        dc_net <= 0.0,
        0.0,
        np.maximum(expected_ac_raw_w, 0.0),
    )

    expected_ac_kw = expected_ac_w / 1000.0

    ac_model_error = max_abs_difference(
        ac,
        expected_ac_kw,
    )

    independent_ac_pass = (
        ac_model_error <= POWER_TOLERANCE_KW
    )

    add_check(
        checks,
        "23_independent_pvwatts_inverter_crosscheck",
        independent_ac_pass,
        f"Maximum independent PVWatts inverter difference="
        f"{ac_model_error:.9f} kW; "
        f"tolerance={POWER_TOLERANCE_KW:.9f} kW.",
    )

    # Nighttime diagnostic.
    # Use both interval endpoints to avoid classifying sunrise/sunset
    # intervals as fully nighttime based only on midpoint position.
    idx_mid = pv_local + pd.Timedelta(minutes=d["midpoint_minutes"])

    idx_start = pv_local
    idx_end = pv_local + pd.Timedelta(hours=1)

    solpos_start = pvlib.solarposition.get_solarposition(
        time=idx_start,
        latitude=d["latitude"],
        longitude=d["longitude"],
        altitude=d["elevation"],
        method=d["solar_method"],
    )

    solpos_end = pvlib.solarposition.get_solarposition(
        time=idx_end,
        latitude=d["latitude"],
        longitude=d["longitude"],
        altitude=d["elevation"],
        method=d["solar_method"],
    )

    fully_below_horizon = (
        (solpos_start["apparent_zenith"].to_numpy() >= 90.0)
        & (solpos_end["apparent_zenith"].to_numpy() >= 90.0)
    )

    ghi = numeric_array(pv, "ghi_wm2")
    dni = numeric_array(pv, "dni_wm2")
    dhi = numeric_array(pv, "dhi_wm2")

    nighttime_mask = (
        fully_below_horizon
        & (ghi <= NIGHT_IRRADIANCE_TOLERANCE)
        & (dni <= NIGHT_IRRADIANCE_TOLERANCE)
        & (dhi <= NIGHT_IRRADIANCE_TOLERANCE)
    )

    nighttime_dc_max = (
        float(np.max(dc_gross[nighttime_mask]))
        if nighttime_mask.any()
        else 0.0
    )

    nighttime_ac_max = (
        float(np.max(ac[nighttime_mask]))
        if nighttime_mask.any()
        else 0.0
    )

    nighttime_pass = (
        nighttime_dc_max <= POWER_TOLERANCE_KW
        and nighttime_ac_max <= POWER_TOLERANCE_KW
    )

    add_check(
        checks,
        "24_fully_nighttime_generation",
        nighttime_pass,
        f"Fully nighttime intervals={int(nighttime_mask.sum())}; "
        f"maximum gross DC={nighttime_dc_max:.9f} kW; "
        f"maximum AC={nighttime_ac_max:.9f} kW.",
    )

    # -----------------------------------------------------------------
    # Diagnostics and annual summary
    # -----------------------------------------------------------------

    # Estimated AC-cap intervals, not a definitive physical clipping test.
    estimated_ac_cap_mask = (
        (ac >= ac_limit_kw - AC_CAP_TOLERANCE_KW)
        & (dc_net > 0.0)
    )

    estimated_ac_cap_intervals = int(
        estimated_ac_cap_mask.sum()
    )

    monthly = pd.DataFrame({
        "timestamp": pv_local,
        "poa_global_wm2": poa_global,
        "pv_dc_gross_kw": dc_gross,
        "pv_dc_loss_kw": dc_loss,
        "pv_dc_kw": dc_net,
        "pv_ac_kw": ac,
        "pv_energy_kwh": ac_energy,
    })

    monthly["month"] = monthly["timestamp"].dt.month

    monthly_summary = (
        monthly.groupby("month")
        .agg(
            poa_irradiation_kwh_m2=(
                "poa_global_wm2",
                lambda x: float(x.sum() / 1000.0),
            ),
            gross_dc_energy_kwh=(
                "pv_dc_gross_kw",
                "sum",
            ),
            dc_loss_energy_kwh=(
                "pv_dc_loss_kw",
                "sum",
            ),
            net_dc_energy_kwh=(
                "pv_dc_kw",
                "sum",
            ),
            ac_energy_kwh=(
                "pv_energy_kwh",
                "sum",
            ),
            peak_ac_kw=(
                "pv_ac_kw",
                "max",
            ),
        )
        .reset_index()
    )

    annual_summary = {
        "status": d["wp2"].get("status", "UNSPECIFIED"),
        "location": "Nha Trang",
        "timezone": timezone,
        "target_year": target_year,
        "records": int(len(pv)),
        "reference_dc_capacity_kwp": d["ref_dc_kwp"],
        "dc_ac_ratio": d["dc_ac_ratio"],
        "inverter_ac_limit_kw": ac_limit_kw,
        "annual_poa_irradiation_kwh_m2": float(
            np.sum(poa_global * energy_interval) / 1000.0
        ),
        "annual_gross_dc_energy_kwh": float(
            gross_energy.sum()
        ),
        "annual_dc_loss_energy_kwh": float(
            loss_energy.sum()
        ),
        "annual_net_dc_energy_kwh": float(
            net_energy.sum()
        ),
        "annual_ac_energy_kwh": float(
            ac_energy.sum()
        ),
        "gross_dc_specific_yield_kwh_per_kwp": float(
            gross_energy.sum() / d["ref_dc_kwp"]
        ),
        "net_dc_specific_yield_kwh_per_kwp": float(
            net_energy.sum() / d["ref_dc_kwp"]
        ),
        "ac_specific_yield_kwh_per_kwp": float(
            ac_energy.sum() / d["ref_dc_kwp"]
        ),
        "peak_gross_dc_kw": float(np.max(dc_gross)),
        "peak_net_dc_kw": float(np.max(dc_net)),
        "peak_ac_kw": peak_ac_kw,
        "estimated_ac_cap_intervals": estimated_ac_cap_intervals,
        "nighttime_intervals_checked": int(nighttime_mask.sum()),
        "nighttime_max_gross_dc_kw": nighttime_dc_max,
        "nighttime_max_ac_kw": nighttime_ac_max,
        "monthly_summary": monthly_summary.to_dict(orient="records"),
    }

    # -----------------------------------------------------------------
    # QA result
    # -----------------------------------------------------------------

    passed_count = sum(
        item["status"] == "PASS"
        for item in checks
    )

    failed_count = sum(
        item["status"] == "FAIL"
        for item in checks
    )

    qa_result = {
        "project": "NhaTrang-Solar-BESS-Optimization",
        "work_package": "WP2",
        "validator": "wp2_validate_pv.py",
        "status": "PASS" if failed_count == 0 else "FAIL",
        "checks_passed": int(passed_count),
        "checks_failed": int(failed_count),
        "checks_total": int(len(checks)),
        "checks": checks,
        "diagnostics": {
            "estimated_ac_cap_intervals": estimated_ac_cap_intervals,
            "clipping_definition": (
                "AC output within configured tolerance of inverter "
                "AC limit while positive net DC input is available. "
                "This is an estimated AC-cap diagnostic, not a "
                "standalone physical clipping measurement."
            ),
            "nighttime_definition": (
                "Both interval endpoints have apparent zenith >= 90 "
                "degrees, and GHI, DNI, and DHI are all below the "
                "configured nighttime irradiance tolerance."
            ),
        },
    }

    QA_JSON.parent.mkdir(parents=True, exist_ok=True)
    SUMMARY_JSON.parent.mkdir(parents=True, exist_ok=True)

    with QA_JSON.open("w", encoding="utf-8") as f:
        json.dump(qa_result, f, indent=2, ensure_ascii=False)

    with SUMMARY_JSON.open("w", encoding="utf-8") as f:
        json.dump(annual_summary, f, indent=2, ensure_ascii=False)

    # -----------------------------------------------------------------
    # Console report
    # -----------------------------------------------------------------

    print("\n" + "=" * 72)
    print("WP2 — INDEPENDENT SOLAR PV QA VALIDATION")
    print("=" * 72)

    for item in checks:
        marker = "PASS" if item["status"] == "PASS" else "FAIL"

        print(f"[{marker}] {item['check']}")
        print(f"       {item['detail']}")

    print("-" * 72)
    print(f"Checks passed: {passed_count}/{len(checks)}")
    print(f"Checks failed: {failed_count}/{len(checks)}")
    print(f"QA status:     {qa_result['status']}")

    print("-" * 72)
    print(f"Annual POA:    {annual_summary['annual_poa_irradiation_kwh_m2']:.2f} kWh/m²")
    print(f"Gross DC:      {annual_summary['annual_gross_dc_energy_kwh']:.2f} kWh")
    print(f"DC losses:     {annual_summary['annual_dc_loss_energy_kwh']:.2f} kWh")
    print(f"Net DC:        {annual_summary['annual_net_dc_energy_kwh']:.2f} kWh")
    print(f"AC generation: {annual_summary['annual_ac_energy_kwh']:.2f} kWh")

    print("-" * 72)
    print(
        "Estimated AC-cap intervals: "
        f"{estimated_ac_cap_intervals}"
    )
    print(
        "Fully nighttime intervals checked: "
        f"{int(nighttime_mask.sum())}"
    )

    print("-" * 72)
    print(f"QA JSON:      {QA_JSON}")
    print(f"Summary JSON: {SUMMARY_JSON}")
    print("=" * 72 + "\n")

    if failed_count > 0:
        print("WP2 QA FAILED. Review the failed checks before proceeding.")
    else:
        print("WP2 QA PASSED. All configured validation checks passed.")

    return qa_result


if __name__ == "__main__":
    run_validation()
