
"""
WP2 — Normalized 1 kWp DC Solar PV Generation Model for Nha Trang (2025).

Data provenance:
- Weather inputs: NASA POWER gridded hourly data (MERRA2/SYN1DEG/POWER)
  from WP1 master dataset. These are NOT onsite measurements.
- Hotel demand in the WP1 master dataset is synthetic and is not modified.
- PV configuration: config/wp2_pv_assumptions.yaml (PROVISIONAL_WP2).
- Location, timezone, target year, transposition model, gamma_pmax_per_c,
  and dc_ac_ratio are read dynamically from config/config.yaml.

Output:
    data/processed/pv_generation_2025.csv

Expected dataset:
    8,760 hourly records, local ICT hour-beginning, year 2025.

Model:
    Solar position: pvlib
    POA transposition: Hay-Davies
    Module temperature: Faiman
    DC power: PVWatts DC
    AC power: PVWatts inverter

Important modeling notes:
- Hourly NASA POWER irradiation (Wh/m² per interval) is converted to
  interval-average irradiance (W/m²).
- Solar position is evaluated at the interval midpoint.
- Effective irradiance is approximated as total POA irradiance.
  No additional AOI or spectral modifier is applied.
- DC losses are applied once, after gross PVWatts DC power.
- Negative inverter nighttime tare is excluded from gross PV generation.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any
import json

import numpy as np
import pandas as pd
import pvlib
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
WP2_CONFIG_PATH = REPO_ROOT / "config" / "wp2_pv_assumptions.yaml"

EXPECTED_HOURS = 8760
EXPECTED_INTERVAL_HOURS = 1.0
NUMERIC_TOLERANCE = 1e-9
IRRADIANCE_NEGATIVE_TOLERANCE = 1e-6
POWER_NEGATIVE_TOLERANCE_W = 1e-6


# ---------------------------------------------------------------------
# Configuration and validation helpers
# ---------------------------------------------------------------------

def load_yaml(path: Path) -> dict:
    """Load a YAML file and require a top-level mapping."""
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")

    with path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    if not isinstance(data, dict):
        raise ValueError(
            f"Expected a YAML mapping in {path}, "
            f"got {type(data).__name__}."
        )

    return data


def require_mapping(data: dict, key: str, parent: str = "config") -> dict:
    """Retrieve a required nested mapping."""
    value = data.get(key)

    if not isinstance(value, dict):
        raise ValueError(
            f"Missing or invalid mapping: {parent}.{key}"
        )

    return value


def require_finite(
    name: str,
    value: Any,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
) -> float:
    """Convert a configuration value to float and validate its range."""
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

    if minimum is not None and result < minimum:
        raise ValueError(
            f"Configuration value '{name}' must be >= {minimum}."
        )

    if maximum is not None and result > maximum:
        raise ValueError(
            f"Configuration value '{name}' must be <= {maximum}."
        )

    return result


def require_columns(
    df: pd.DataFrame,
    required_columns: list[str],
    dataset_name: str,
) -> None:
    """Fail clearly if required columns are missing."""
    missing = sorted(set(required_columns) - set(df.columns))

    if missing:
        raise ValueError(
            f"{dataset_name} is missing required columns: {missing}"
        )


def numeric_column(
    df: pd.DataFrame,
    column: str,
) -> np.ndarray:
    """Convert a dataframe column to a finite float array."""
    try:
        values = pd.to_numeric(
            df[column],
            errors="raise",
        ).to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"Column '{column}' contains non-numeric values."
        ) from exc

    if not np.isfinite(values).all():
        raise ValueError(
            f"Column '{column}' contains NaN or infinite values."
        )

    return values


def validate_synthetic_provenance(df: pd.DataFrame) -> None:
    """
    Require every WP1 master record to identify synthetic hotel demand.

    Accepts boolean True, numeric 1, or string representations "true"/"1".
    Rejects missing values, False, and ambiguous values.
    """
    flags = (
        df["is_load_synthetic"]
        .astype("string")
        .str.strip()
        .str.lower()
    )

    valid = flags.isin(["true", "1"])

    if not valid.all():
        invalid_count = int((~valid).sum())

        raise ValueError(
            "WP1 synthetic-load provenance check failed: "
            f"{invalid_count} record(s) are not explicitly marked True."
        )


# ---------------------------------------------------------------------
# Input dataset validation
# ---------------------------------------------------------------------

def load_and_validate_master(
    master_csv: Path,
    timezone: str,
    target_year: int,
) -> tuple[pd.DataFrame, pd.DatetimeIndex, np.ndarray]:
    """Load WP1 master data and validate its hourly time structure."""
    if not master_csv.is_file():
        raise FileNotFoundError(
            f"WP1 master dataset not found: {master_csv}"
        )

    df = pd.read_csv(master_csv)

    required_columns = [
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

    require_columns(
        df,
        required_columns,
        "WP1 master dataset",
    )

    if len(df) != EXPECTED_HOURS:
        raise ValueError(
            f"Expected {EXPECTED_HOURS:,} rows in WP1 master dataset, "
            f"got {len(df):,}."
        )

    # Parse local timestamps.
    try:
        ts_local = pd.to_datetime(
            df["timestamp"],
            errors="raise",
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Unable to parse WP1 local timestamps."
        ) from exc

    if ts_local.isna().any():
        raise ValueError(
            "WP1 local timestamps contain missing values."
        )

    if ts_local.dt.tz is None:
        ts_local = ts_local.dt.tz_localize(
            timezone,
            ambiguous="raise",
            nonexistent="raise",
        )
    else:
        ts_local = ts_local.dt.tz_convert(timezone)

    idx_local = pd.DatetimeIndex(ts_local)

    # Require exactly one complete local calendar year.
    expected_idx = pd.date_range(
        start=f"{target_year}-01-01 00:00:00",
        periods=EXPECTED_HOURS,
        freq="h",
        tz=timezone,
    )

    if not idx_local.is_unique:
        raise ValueError(
            "WP1 local timestamps contain duplicates."
        )

    if not idx_local.is_monotonic_increasing:
        raise ValueError(
            "WP1 local timestamps are not chronologically ordered."
        )

    if not idx_local.equals(expected_idx):
        raise ValueError(
            "WP1 local timestamps do not exactly match the expected "
            f"{target_year} hourly calendar in timezone {timezone}."
        )

    # Validate UTC/local timestamp consistency.
    try:
        ts_utc = pd.to_datetime(
            df["timestamp_utc"],
            errors="raise",
            utc=True,
        )
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "Unable to parse WP1 UTC timestamps."
        ) from exc

    if ts_utc.isna().any():
        raise ValueError(
            "WP1 UTC timestamps contain missing values."
        )

    expected_utc = idx_local.tz_convert("UTC")

    if not np.array_equal(
        pd.DatetimeIndex(ts_utc).asi8,
        expected_utc.asi8,
    ):
        raise ValueError(
            "WP1 UTC timestamps do not align with local timestamps."
        )

    # Require true hourly intervals.
    interval_hours = numeric_column(
        df,
        "interval_hours",
    )

    if not np.allclose(
        interval_hours,
        EXPECTED_INTERVAL_HOURS,
        rtol=0.0,
        atol=NUMERIC_TOLERANCE,
    ):
        raise ValueError(
            "WP2 expects hourly intervals with interval_hours = 1.0 "
            "for all 8,760 records."
        )

    # Validate weather inputs.
    weather_columns = [
        "ghi",
        "dni",
        "dhi",
        "temp_air",
        "wind_speed",
    ]

    weather = {
        column: numeric_column(df, column)
        for column in weather_columns
    }

    for column in ["ghi", "dni", "dhi", "wind_speed"]:
        if (weather[column] < -IRRADIANCE_NEGATIVE_TOLERANCE).any():
            raise ValueError(
                f"WP1 weather input '{column}' contains negative values."
            )

        # Remove only negligible negative floating-point noise.
        weather[column] = np.maximum(weather[column], 0.0)
        df[column] = weather[column]

    validate_synthetic_provenance(df)

    return df, idx_local, interval_hours


# ---------------------------------------------------------------------
# Main PV model
# ---------------------------------------------------------------------

def run_pv_model() -> pd.DataFrame:
    """Execute the WP2 normalized DC PV generation model."""

    # 1. Load configuration.
    cfg = load_yaml(CONFIG_PATH)
    wp2 = load_yaml(WP2_CONFIG_PATH)

    loc_cfg = require_mapping(cfg, "location")
    pv_cfg = require_mapping(cfg, "pv")

    sys_cfg = require_mapping(wp2, "system")
    solar_cfg = require_mapping(wp2, "solar_position")
    trans_cfg = require_mapping(wp2, "transposition")
    temp_cfg = require_mapping(wp2, "temperature_model")
    dc_cfg = require_mapping(wp2, "dc_model")
    inv_cfg = require_mapping(wp2, "inverter_model")
    io_cfg = require_mapping(wp2, "io")

    # 2. Read WP1 single-source-of-truth parameters.
    lat = require_finite(
        "location.latitude",
        loc_cfg["latitude"],
        minimum=-90.0,
        maximum=90.0,
    )

    lon = require_finite(
        "location.longitude",
        loc_cfg["longitude"],
        minimum=-180.0,
        maximum=180.0,
    )

    elev_m = require_finite(
        "location.nasa_returned_elevation_m",
        loc_cfg.get("nasa_returned_elevation_m", 0.0),
    )

    timezone = str(loc_cfg["timezone"])
    target_year = int(loc_cfg["target_year"])

    transposition_model = str(
        pv_cfg["transposition_model"]
    )

    gamma_pdc_per_c = require_finite(
        "pv.gamma_pmax_per_c",
        pv_cfg["gamma_pmax_per_c"],
    )

    dc_ac_ratio = require_finite(
        "pv.dc_ac_ratio",
        pv_cfg["dc_ac_ratio"],
        minimum=NUMERIC_TOLERANCE,
    )

    if not (-1.0 < gamma_pdc_per_c < 0.0):
        raise ValueError(
            "Expected a negative PV power temperature coefficient "
            "between -1 and 0 per °C."
        )

    if transposition_model.lower() != "haydavies":
        raise ValueError(
            "This WP2 implementation expects the Hay-Davies "
            f"transposition model, got '{transposition_model}'."
        )

    # 3. Read WP2 provisional PV assumptions.
    ref_dc_kwp = require_finite(
        "system.reference_dc_capacity_kwp",
        sys_cfg["reference_dc_capacity_kwp"],
        minimum=NUMERIC_TOLERANCE,
    )

    ref_dc_w = ref_dc_kwp * 1000.0

    tilt_deg = require_finite(
        "system.surface_tilt_deg",
        sys_cfg["surface_tilt_deg"],
        minimum=0.0,
        maximum=180.0,
    )

    surface_azimuth_deg = require_finite(
        "system.surface_azimuth_deg",
        sys_cfg["surface_azimuth_deg"],
        minimum=0.0,
        maximum=360.0,
    )

    albedo = require_finite(
        "system.ground_albedo",
        sys_cfg["ground_albedo"],
        minimum=0.0,
        maximum=1.0,
    )

    midpoint_min = require_finite(
        "solar_position.midpoint_shift_minutes",
        solar_cfg["midpoint_shift_minutes"],
        minimum=0.0,
        maximum=60.0,
    )

    if not np.isclose(
        midpoint_min,
        30.0,
        rtol=0.0,
        atol=NUMERIC_TOLERANCE,
    ):
        raise ValueError(
            "For the current 1-hour hour-beginning dataset, "
            "solar_position.midpoint_shift_minutes must equal 30."
        )

    solar_method = str(solar_cfg["method"])
    dni_extra_method = str(trans_cfg["dni_extra_method"])

    u0 = require_finite(
        "temperature_model.u0",
        temp_cfg["u0"],
        minimum=NUMERIC_TOLERANCE,
    )

    u1 = require_finite(
        "temperature_model.u1",
        temp_cfg["u1"],
        minimum=0.0,
    )

    temp_ref_c = require_finite(
        "dc_model.temp_ref_c",
        dc_cfg["temp_ref_c"],
    )

    dc_loss_frac = require_finite(
        "dc_model.dc_loss_fraction",
        dc_cfg["dc_loss_fraction"],
        minimum=0.0,
        maximum=1.0,
    )

    eta_inv_nom = require_finite(
        "inverter_model.eta_inv_nom",
        inv_cfg["eta_inv_nom"],
        minimum=NUMERIC_TOLERANCE,
        maximum=1.0,
    )

    eta_inv_ref = require_finite(
        "inverter_model.eta_inv_ref",
        inv_cfg["eta_inv_ref"],
        minimum=NUMERIC_TOLERANCE,
        maximum=1.0,
    )

    clipping_tolerance_kw = require_finite(
        "inverter_model.clipping_tolerance_kw",
        inv_cfg["clipping_tolerance_kw"],
        minimum=0.0,
    )

    # 4. Calculate inverter rating.
    ac_capacity_kw = ref_dc_kwp / dc_ac_ratio
    ac_capacity_w = ac_capacity_kw * 1000.0

    # pvlib PVWatts inverter AC limit = pdc0 * eta_inv_nom.
    pdc0_inv_w = ac_capacity_w / eta_inv_nom

    # 5. Load and validate WP1 master dataset.
    master_csv = REPO_ROOT / io_cfg["master_input_csv"]
    output_csv = REPO_ROOT / io_cfg["output_csv"]

    df_master, idx_local, interval_hours = (
        load_and_validate_master(
            master_csv=master_csv,
            timezone=timezone,
            target_year=target_year,
        )
    )

    output_csv.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # 6. Extract validated weather data.
    ghi_whm2 = numeric_column(df_master, "ghi")
    dni_whm2 = numeric_column(df_master, "dni")
    dhi_whm2 = numeric_column(df_master, "dhi")

    temp_air_c = numeric_column(df_master, "temp_air")
    wind_speed_ms = numeric_column(df_master, "wind_speed")

    # NASA POWER hourly irradiation is Wh/m² per interval.
    # Convert to interval-average irradiance in W/m².
    ghi_wm2 = ghi_whm2 / interval_hours
    dni_wm2 = dni_whm2 / interval_hours
    dhi_wm2 = dhi_whm2 / interval_hours

    # 7. Solar position at hourly interval midpoint.
    idx_mid = idx_local + pd.Timedelta(
        minutes=midpoint_min
    )

    solpos = pvlib.solarposition.get_solarposition(
        time=idx_mid,
        latitude=lat,
        longitude=lon,
        altitude=elev_m,
        method=solar_method,
    )

    apparent_zenith = solpos[
        "apparent_zenith"
    ].to_numpy(dtype=float)

    geometric_zenith = solpos[
        "zenith"
    ].to_numpy(dtype=float)

    solar_azimuth = solpos[
        "azimuth"
    ].to_numpy(dtype=float)

    # 8. Extraterrestrial DNI and Hay-Davies POA transposition.
    dni_extra = pvlib.irradiance.get_extra_radiation(
        idx_mid,
        method=dni_extra_method,
    ).to_numpy(dtype=float)

    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=tilt_deg,
        surface_azimuth=surface_azimuth_deg,
        solar_zenith=apparent_zenith,
        solar_azimuth=solar_azimuth,
        dni=dni_wm2,
        ghi=ghi_wm2,
        dhi=dhi_wm2,
        dni_extra=dni_extra,
        albedo=albedo,
        model=transposition_model,
    )

    poa_direct = np.asarray(
        poa["poa_direct"],
        dtype=float,
    )

    poa_sky_diffuse = np.asarray(
        poa["poa_sky_diffuse"],
        dtype=float,
    )

    poa_ground_diffuse = np.asarray(
        poa["poa_ground_diffuse"],
        dtype=float,
    )

    poa_global = np.asarray(
        poa["poa_global"],
        dtype=float,
    )

    # 9. Validate POA components before proceeding.
    poa_components = {
        "poa_direct": poa_direct,
        "poa_sky_diffuse": poa_sky_diffuse,
        "poa_ground_diffuse": poa_ground_diffuse,
        "poa_global": poa_global,
    }

    for name, values in poa_components.items():
        if not np.isfinite(values).all():
            raise ValueError(
                f"POA component '{name}' contains NaN or infinity."
            )

        if (values < -IRRADIANCE_NEGATIVE_TOLERANCE).any():
            raise ValueError(
                f"POA component '{name}' contains materially "
                "negative irradiance."
            )

        # Remove only negligible negative numerical noise.
        poa_components[name] = np.maximum(values, 0.0)

    poa_direct = poa_components["poa_direct"]
    poa_sky_diffuse = poa_components["poa_sky_diffuse"]
    poa_ground_diffuse = poa_components["poa_ground_diffuse"]
    poa_global = poa_components["poa_global"]

    # Numerical consistency check for POA component reconciliation.
    poa_reconstructed = (
        poa_direct
        + poa_sky_diffuse
        + poa_ground_diffuse
    )

    poa_reconciliation_error = float(
        np.max(
            np.abs(poa_global - poa_reconstructed)
        )
    )

    if poa_reconciliation_error > 1e-3:
        raise ValueError(
            "POA component reconciliation failed. "
            f"Maximum error = {poa_reconciliation_error:.6f} W/m²."
        )

    # 10. Effective irradiance approximation.
    # No separate AOI or spectral modifier is applied in this baseline.
    effective_irradiance = poa_global.copy()

    # 11. Module temperature using the Faiman model.
    temp_module_c = np.asarray(
        pvlib.temperature.faiman(
            poa_global=poa_global,
            temp_air=temp_air_c,
            wind_speed=wind_speed_ms,
            u0=u0,
            u1=u1,
        ),
        dtype=float,
    )

    if not np.isfinite(temp_module_c).all():
        raise ValueError(
            "Faiman module temperature calculation produced "
            "NaN or infinite values."
        )

    # 12. Gross DC power using PVWatts DC.
    pdc_gross_w = np.asarray(
        pvlib.pvsystem.pvwatts_dc(
            effective_irradiance=effective_irradiance,
            temp_cell=temp_module_c,
            pdc0=ref_dc_w,
            gamma_pdc=gamma_pdc_per_c,
            temp_ref=temp_ref_c,
        ),
        dtype=float,
    )

    if not np.isfinite(pdc_gross_w).all():
        raise ValueError(
            "PVWatts DC calculation produced NaN or infinity."
        )

    if (pdc_gross_w < -POWER_NEGATIVE_TOLERANCE_W).any():
        raise ValueError(
            "PVWatts DC calculation produced materially negative power."
        )

    # Remove negligible negative floating-point noise.
    pdc_gross_w = np.maximum(pdc_gross_w, 0.0)

    # 13. Apply DC losses exactly once.
    pdc_net_w = pdc_gross_w * (1.0 - dc_loss_frac)

    pdc_loss_w = pdc_gross_w - pdc_net_w

    # 14. AC power using the PVWatts inverter model.
    pac_raw_w = np.asarray(
        pvlib.inverter.pvwatts(
            pdc=pdc_net_w,
            pdc0=pdc0_inv_w,
            eta_inv_nom=eta_inv_nom,
            eta_inv_ref=eta_inv_ref,
        ),
        dtype=float,
    )

    if not np.isfinite(pac_raw_w).all():
        raise ValueError(
            "PVWatts inverter calculation produced NaN or infinity."
        )

    # The pvlib inverter model may return negative nighttime tare power.
    # For this project, output represents gross PV generation, not
    # net system consumption. Therefore negative AC output is excluded.
    pac_generation_w = np.where(
        pdc_net_w <= 0.0,
        0.0,
        np.maximum(pac_raw_w, 0.0),
    )

    # Check inverter AC cap using the configured tolerance.
    clipping_tolerance_w = clipping_tolerance_kw * 1000.0

    if (
        pac_generation_w
        > ac_capacity_w + clipping_tolerance_w
    ).any():
        raise ValueError(
            "PVWatts AC output exceeds the configured inverter AC limit."
        )

    # 15. Convert power to kW and interval energy to kWh.
    pv_dc_gross_kw = pdc_gross_w / 1000.0
    pv_dc_kw = pdc_net_w / 1000.0
    pv_dc_loss_kw = pdc_loss_w / 1000.0
    pv_ac_kw = pac_generation_w / 1000.0

    pv_dc_gross_energy_kwh = (
        pv_dc_gross_kw * interval_hours
    )

    pv_dc_net_energy_kwh = (
        pv_dc_kw * interval_hours
    )

    pv_dc_loss_energy_kwh = (
        pv_dc_loss_kw * interval_hours
    )

    pv_energy_kwh = (
        pv_ac_kw * interval_hours
    )

    # 16. Final output validation.
    output_arrays = {
        "solar_zenith_deg": geometric_zenith,
        "solar_apparent_zenith_deg": apparent_zenith,
        "solar_azimuth_deg": solar_azimuth,
        "ghi_wm2": ghi_wm2,
        "dni_wm2": dni_wm2,
        "dhi_wm2": dhi_wm2,
        "poa_direct_wm2": poa_direct,
        "poa_sky_diffuse_wm2": poa_sky_diffuse,
        "poa_ground_diffuse_wm2": poa_ground_diffuse,
        "poa_global_wm2": poa_global,
        "effective_irradiance_wm2": effective_irradiance,
        "temp_air_c": temp_air_c,
        "wind_speed_ms": wind_speed_ms,
        "temp_module_c": temp_module_c,
        "pv_dc_gross_kw": pv_dc_gross_kw,
        "pv_dc_kw": pv_dc_kw,
        "pv_dc_loss_kw": pv_dc_loss_kw,
        "pv_ac_kw": pv_ac_kw,
        "pv_dc_gross_energy_kwh": pv_dc_gross_energy_kwh,
        "pv_dc_net_energy_kwh": pv_dc_net_energy_kwh,
        "pv_dc_loss_energy_kwh": pv_dc_loss_energy_kwh,
        "pv_energy_kwh": pv_energy_kwh,
    }

    for name, values in output_arrays.items():
        if not np.isfinite(values).all():
            raise ValueError(
                f"Final output column '{name}' contains "
                "NaN or infinite values."
            )

    if (pv_dc_kw < -NUMERIC_TOLERANCE).any():
        raise ValueError("Net DC power contains negative values.")

    if (pv_ac_kw < -NUMERIC_TOLERANCE).any():
        raise ValueError("AC power contains negative values.")

    # 17. Build output dataframe.
    # Preserve the original WP1 timestamp strings exactly.
    out_df = pd.DataFrame(
        {
            "timestamp": df_master["timestamp"].astype(str),
            "timestamp_utc": df_master["timestamp_utc"].astype(str),

            "solar_zenith_deg": np.round(
                geometric_zenith, 6
            ),
            "solar_apparent_zenith_deg": np.round(
                apparent_zenith, 6
            ),
            "solar_azimuth_deg": np.round(
                solar_azimuth, 6
            ),

            "ghi_wm2": np.round(ghi_wm2, 4),
            "dni_wm2": np.round(dni_wm2, 4),
            "dhi_wm2": np.round(dhi_wm2, 4),

            "poa_direct_wm2": np.round(
                poa_direct, 4
            ),
            "poa_sky_diffuse_wm2": np.round(
                poa_sky_diffuse, 4
            ),
            "poa_ground_diffuse_wm2": np.round(
                poa_ground_diffuse, 4
            ),
            "poa_global_wm2": np.round(
                poa_global, 4
            ),
            "effective_irradiance_wm2": np.round(
                effective_irradiance, 4
            ),

            "temp_air_c": np.round(temp_air_c, 4),
            "wind_speed_ms": np.round(wind_speed_ms, 4),
            "temp_module_c": np.round(temp_module_c, 4),

            "pv_dc_gross_kw": np.round(
                pv_dc_gross_kw, 6
            ),
            "pv_dc_loss_kw": np.round(
                pv_dc_loss_kw, 6
            ),
            "pv_dc_kw": np.round(pv_dc_kw, 6),
            "pv_ac_kw": np.round(pv_ac_kw, 6),

            "pv_dc_gross_energy_kwh": np.round(
                pv_dc_gross_energy_kwh, 6
            ),
            "pv_dc_loss_energy_kwh": np.round(
                pv_dc_loss_energy_kwh, 6
            ),
            "pv_dc_net_energy_kwh": np.round(
                pv_dc_net_energy_kwh, 6
            ),
            "pv_energy_kwh": np.round(
                pv_energy_kwh, 6
            ),

            "interval_hours": interval_hours,
        }
    )

    # 18. Reconciliation checks.
    dc_power_reconciliation_error = float(
        np.max(
            np.abs(
                pv_dc_gross_kw
                - pv_dc_loss_kw
                - pv_dc_kw
            )
        )
    )

    dc_energy_reconciliation_error = float(
        np.max(
            np.abs(
                pv_dc_gross_energy_kwh
                - pv_dc_loss_energy_kwh
                - pv_dc_net_energy_kwh
            )
        )
    )

    if dc_power_reconciliation_error > 1e-9:
        raise ValueError(
            "DC power reconciliation failed."
        )

    if dc_energy_reconciliation_error > 1e-9:
        raise ValueError(
            "DC energy reconciliation failed."
        )

    # 19. Write output only after successful model and validation.
    out_df.to_csv(
        output_csv,
        index=False,
        encoding="utf-8",
    )

    # 20. Annual metrics.
    annual_poa_kwh_m2 = float(
        np.sum(poa_global * interval_hours) / 1000.0
    )

    annual_dc_gross_kwh = float(
        np.sum(pv_dc_gross_energy_kwh)
    )

    annual_dc_loss_kwh = float(
        np.sum(pv_dc_loss_energy_kwh)
    )

    annual_dc_net_kwh = float(
        np.sum(pv_dc_net_energy_kwh)
    )

    annual_ac_kwh = float(
        np.sum(pv_energy_kwh)
    )

    specific_dc_gross_yield = (
        annual_dc_gross_kwh / ref_dc_kwp
    )

    specific_dc_net_yield = (
        annual_dc_net_kwh / ref_dc_kwp
    )

    specific_ac_yield = (
        annual_ac_kwh / ref_dc_kwp
    )

    # 21. Console report.
    print("\n" + "=" * 68)
    print("WP2 — SOLAR PV GENERATION MODEL")
    print("=" * 68)

    print(f"Status:                 {wp2.get('status', 'UNSPECIFIED')}")
    print(f"Location:               {timezone}")
    print(f"Target year:            {target_year}")
    print(f"Records:                {len(out_df):,}")
    print(f"Reference DC capacity:  {ref_dc_kwp:.4f} kWp")
    print(f"DC/AC ratio:            {dc_ac_ratio:.4f}")
    print(f"Inverter AC limit:      {ac_capacity_kw:.6f} kW")

    print("-" * 68)
    print(f"Annual POA irradiation: {annual_poa_kwh_m2:.2f} kWh/m²")
    print(f"Gross DC energy:        {annual_dc_gross_kwh:.2f} kWh")
    print(f"DC losses:              {annual_dc_loss_kwh:.2f} kWh")
    print(f"Net DC energy:          {annual_dc_net_kwh:.2f} kWh")
    print(f"AC energy:              {annual_ac_kwh:.2f} kWh")

    print("-" * 68)
    print(
        f"Gross DC specific yield: {specific_dc_gross_yield:.2f} "
        "kWh/kWp"
    )
    print(
        f"Net DC specific yield:   {specific_dc_net_yield:.2f} "
        "kWh/kWp"
    )
    print(
        f"AC specific yield:       {specific_ac_yield:.2f} "
        "kWh/kWp"
    )

    print("-" * 68)
    print(
        f"Peak gross DC power:   {np.max(pv_dc_gross_kw):.4f} kW"
    )
    print(
        f"Peak net DC power:     {np.max(pv_dc_kw):.4f} kW"
    )
    print(
        f"Peak AC power:         {np.max(pv_ac_kw):.4f} kW"
    )

    print("-" * 68)
    print(
        "POA reconciliation:    "
        f"{poa_reconciliation_error:.8f} W/m² max error"
    )
    print(
        "DC power reconciliation: "
        f"{dc_power_reconciliation_error:.12f} kW max error"
    )
    print(
        "DC energy reconciliation: "
        f"{dc_energy_reconciliation_error:.12f} kWh max error"
    )

    print("-" * 68)
    print(f"Output: {output_csv}")
    print("Model execution and internal checks: PASS")
    print("=" * 68 + "\n")

    return out_df


if __name__ == "__main__":
    run_pv_model()
