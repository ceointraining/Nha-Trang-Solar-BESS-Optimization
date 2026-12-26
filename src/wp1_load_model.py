
"""Phase D: Deterministic bottom-up synthetic hotel electricity-demand model.

Uses cleaned 2025 NASA POWER air temperature and PROVISIONAL_WP1 assumptions.

Produces hourly average demand in kW for 8 end-use components,
plus low/base/high scenario totals.

ALL GENERATED DEMAND SERIES ARE SYNTHETIC (NOT MEASURED METER DATA).
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml


# ---------------------------------------------------------------------
# 1. Paths and constants
# ---------------------------------------------------------------------

REPO_ROOT = Path(__file__).resolve().parents[1]

MAIN_CONFIG = REPO_ROOT / "config" / "config.yaml"
LOAD_CONFIG = REPO_ROOT / "config" / "wp1_load_assumptions.yaml"

WEATHER_CSV = REPO_ROOT / "data" / "processed" / "weather_nhatrang_2025.csv"

OUT_LOAD_CSV = REPO_ROOT / "data" / "processed" / "hotel_load_2025.csv"
OUT_SUMMARY_JSON = REPO_ROOT / "results" / "tables" / "wp1_load_summary.json"

EXPECTED_ROWS = 8760
EXPECTED_INTERVAL_HOURS = 1.0
EXPECTED_YEAR = 2025

SCENARIO_NAMES = ("low", "base", "high")

COMPONENT_COLS = [
    "guest_rooms_kw",
    "hvac_kw",
    "lighting_kw",
    "kitchen_ref_kw",
    "laundry_kw",
    "water_heating_kw",
    "common_areas_kw",
    "pumps_aux_kw",
]


# ---------------------------------------------------------------------
# 2. General validation helpers
# ---------------------------------------------------------------------

def _require(condition: bool, message: str) -> None:
    """Raise a clear error when a validation condition is not satisfied."""
    if not condition:
        raise ValueError(message)


def _load_yaml(path: Path) -> dict:
    """Load a YAML file and validate its top-level structure."""

    _require(
        path.is_file(),
        f"Required configuration file not found: {path}",
    )

    try:
        with path.open("r", encoding="utf-8") as f:
            data = yaml.safe_load(f)
    except yaml.YAMLError as exc:
        raise ValueError(
            f"Invalid YAML syntax in {path}: {exc}"
        ) from exc

    _require(
        isinstance(data, dict),
        f"Configuration must contain a YAML mapping: {path}",
    )

    return data


def _get_number(
    mapping: dict,
    key: str,
    location: str,
    *,
    minimum: float | None = None,
    maximum: float | None = None,
    strictly_positive: bool = False,
) -> float:
    """Read a numeric configuration value and validate its range."""

    _require(
        isinstance(mapping, dict) and key in mapping,
        f"Missing configuration value: {location}.{key}",
    )

    value = mapping[key]

    _require(
        isinstance(value, (int, float, np.integer, np.floating))
        and not isinstance(value, (bool, np.bool_)),
        f"{location}.{key} must be numeric.",
    )

    value = float(value)

    _require(
        np.isfinite(value),
        f"{location}.{key} must be finite.",
    )

    if strictly_positive:
        _require(
            value > 0,
            f"{location}.{key} must be greater than zero.",
        )

    if minimum is not None:
        _require(
            value >= minimum,
            f"{location}.{key} must be >= {minimum}.",
        )

    if maximum is not None:
        _require(
            value <= maximum,
            f"{location}.{key} must be <= {maximum}.",
        )

    return value


def _validate_status(mapping: dict, location: str) -> None:
    """Require an assumption section to remain provisional."""

    _require(
        isinstance(mapping, dict),
        f"Missing or invalid assumption section: {location}.",
    )

    _require(
        mapping.get("status") == "PROVISIONAL_WP1",
        (
            f"{location}.status must be PROVISIONAL_WP1; "
            f"found {mapping.get('status')!r}."
        ),
    )


def _validate_schedule(
    component: dict,
    key: str,
    location: str,
) -> None:
    """Require a finite, nonnegative 24-hour operating schedule."""

    _require(
        isinstance(component, dict) and key in component,
        f"Missing schedule: {location}.{key}",
    )

    try:
        schedule = np.asarray(component[key], dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f"{location}.{key} must contain numeric values."
        ) from exc

    _require(
        schedule.ndim == 1 and len(schedule) == 24,
        f"{location}.{key} must contain exactly 24 hourly values.",
    )

    _require(
        np.isfinite(schedule).all(),
        f"{location}.{key} contains NaN or infinite values.",
    )

    _require(
        (schedule >= 0).all(),
        f"{location}.{key} contains negative values.",
    )


# ---------------------------------------------------------------------
# 3. Configuration validation
# ---------------------------------------------------------------------

def _validate_load_configuration(
    main_cfg: dict,
    load_cfg: dict,
) -> tuple[str, int, float, int]:

    # Main configuration structure.
    location = main_cfg.get("location")
    hotel = main_cfg.get("hotel")

    _require(isinstance(location, dict), "Missing or invalid location section.")
    _require(isinstance(hotel, dict), "Missing or invalid hotel section.")

    timezone = location.get("timezone")

    _require(
        isinstance(timezone, str) and bool(timezone.strip()),
        "location.timezone must be a non-empty string.",
    )

    try:
        pd.Timestamp("2025-01-01", tz=timezone)
    except Exception as exc:
        raise ValueError(
            f"Invalid timezone in config.yaml: {timezone}"
        ) from exc

    target_year = location.get("target_year")

    _require(
        isinstance(target_year, int) and not isinstance(target_year, bool),
        "location.target_year must be an integer.",
    )

    _require(
        target_year == EXPECTED_YEAR,
        f"This WP1 model expects target_year = {EXPECTED_YEAR}.",
    )

    rooms_value = _get_number(
        hotel,
        "rooms",
        "hotel",
        minimum=1,
    )

    _require(
        rooms_value.is_integer(),
        "hotel.rooms must be an integer.",
    )

    rooms = int(rooms_value)

    gfa_m2 = _get_number(
        hotel,
        "estimated_gfa_m2",
        "hotel",
        strictly_positive=True,
    )

    # Assumption metadata.
    meta = load_cfg.get("meta")

    _require(
        isinstance(meta, dict),
        "Missing or invalid assumptions section: meta.",
    )

    _require(
        meta.get("assumption_status") == "PROVISIONAL_WP1",
        "meta.assumption_status must be PROVISIONAL_WP1.",
    )

    _require(
        meta.get("synthetic_data_label") == "SYNTHETIC_NOT_MEASURED",
        "Unexpected synthetic data label.",
    )

    interval_hours = _get_number(
        meta,
        "interval_hours",
        "meta",
        strictly_positive=True,
    )

    _require(
        np.isclose(interval_hours, EXPECTED_INTERVAL_HOURS),
        "This model requires interval_hours = 1.0.",
    )

    # Component configuration.
    components = load_cfg.get("components")

    _require(
        isinstance(components, dict),
        "Missing or invalid assumptions section: components.",
    )

    # Check status and room counts.
    for component_name in COMPONENT_COLS:
        pass

    for component_name in (
        "guest_rooms",
        "hvac",
        "lighting",
        "kitchen_ref",
        "laundry",
        "water_heating",
        "common_areas",
        "pumps_aux",
    ):
        component = components.get(component_name)

        _validate_status(
            component,
            f"components.{component_name}",
        )

    for component_name in ("guest_rooms", "hvac"):
        component = components[component_name]

        component_rooms = _get_number(
            component,
            "rooms",
            f"components.{component_name}",
            minimum=1,
        )

        _require(
            component_rooms.is_integer()
            and int(component_rooms) == rooms,
            (
                f"Room-count mismatch: hotel.rooms={rooms}, "
                f"components.{component_name}.rooms={component_rooms}."
            ),
        )

    # Occupancy assumptions.
    occupancy = load_cfg.get("occupancy")

    _validate_status(occupancy, "occupancy")

    monthly_base = occupancy.get("monthly_base")

    _require(
        isinstance(monthly_base, dict),
        "occupancy.monthly_base must be a mapping.",
    )

    try:
        monthly_map = {
            int(month): float(value)
            for month, value in monthly_base.items()
        }
    except (TypeError, ValueError) as exc:
        raise ValueError(
            "occupancy.monthly_base must contain numeric month/value pairs."
        ) from exc

    _require(
        set(monthly_map) == set(range(1, 13)),
        "occupancy.monthly_base must define exactly months 1 through 12.",
    )

    for month, value in monthly_map.items():
        _require(
            np.isfinite(value) and 0 <= value <= 1,
            f"Invalid monthly occupancy value for month {month}.",
        )

    _get_number(
        occupancy,
        "weekend_multiplier",
        "occupancy",
        minimum=0,
    )

    _get_number(
        occupancy,
        "weekday_multiplier",
        "occupancy",
        minimum=0,
    )

    # Scenario assumptions.
    scenarios = load_cfg.get("scenarios")

    _require(
        isinstance(scenarios, dict),
        "Missing or invalid assumptions section: scenarios.",
    )

    for scenario_name in SCENARIO_NAMES:
        scenario = scenarios.get(scenario_name)

        _validate_status(
            scenario,
            f"scenarios.{scenario_name}",
        )

        for key in (
            "occupancy_scale",
            "hvac_capacity_scale",
            "plug_service_scale",
        ):
            _get_number(
                scenario,
                key,
                f"scenarios.{scenario_name}",
                minimum=0,
            )

    # Validate schedules.
    required_schedules = {
        "guest_rooms": ["diurnal_diversity_24h"],
        "hvac": ["diurnal_room_24h", "diurnal_common_24h"],
        "lighting": ["diurnal_24h"],
        "kitchen_ref": ["diurnal_cooking_24h"],
        "laundry": ["diurnal_24h"],
        "water_heating": ["diurnal_24h"],
        "common_areas": ["diurnal_24h"],
        "pumps_aux": ["diurnal_24h"],
    }

    for component_name, schedule_names in required_schedules.items():
        for schedule_name in schedule_names:
            _validate_schedule(
                components[component_name],
                schedule_name,
                f"components.{component_name}",
            )

    # Guest-room parameters.
    gr = components["guest_rooms"]

    _get_number(
        gr,
        "minibar_kw_per_room_avg",
        "components.guest_rooms",
        minimum=0,
    )

    _get_number(
        gr,
        "plug_kw_per_occ_room_peak",
        "components.guest_rooms",
        minimum=0,
    )

    # HVAC parameters.
    hv = components["hvac"]

    _get_number(hv, "t_balance_c", "components.hvac")

    _get_number(
        hv,
        "ref_cdh_c",
        "components.hvac",
        strictly_positive=True,
    )

    for key in (
        "common_base_kw_at_ref",
        "room_cool_kw_per_occ_room_at_ref",
    ):
        _get_number(
            hv,
            key,
            "components.hvac",
            minimum=0,
        )

    _get_number(
        hv,
        "unoccupied_standby_frac",
        "components.hvac",
        minimum=0,
        maximum=1,
    )

    min_temp_factor = _get_number(
        hv,
        "min_temp_factor",
        "components.hvac",
        minimum=0,
    )

    max_temp_factor = _get_number(
        hv,
        "max_temp_factor",
        "components.hvac",
        minimum=0,
    )

    _require(
        max_temp_factor >= min_temp_factor,
        "HVAC max_temp_factor must be >= min_temp_factor.",
    )

    # Lighting parameters.
    lt = components["lighting"]

    _get_number(
        lt,
        "installed_kw",
        "components.lighting",
        minimum=0,
    )

    base_fraction = _get_number(
        lt,
        "base_fraction",
        "components.lighting",
        minimum=0,
        maximum=1,
    )

    variable_fraction = _get_number(
        lt,
        "variable_fraction",
        "components.lighting",
        minimum=0,
        maximum=1,
    )

    _require(
        np.isclose(base_fraction + variable_fraction, 1.0),
        "Lighting base_fraction + variable_fraction must equal 1.",
    )

    # Occupancy elasticities.
    for component_name in (
        "kitchen_ref",
        "laundry",
        "water_heating",
    ):
        _get_number(
            components[component_name],
            "occ_elasticity",
            f"components.{component_name}",
            minimum=0,
            maximum=1,
        )

    # Kitchen, laundry and DHW loads.
    for key in ("refrigeration_kw_const", "cooking_kw_peak"):
        _get_number(
            components["kitchen_ref"],
            key,
            "components.kitchen_ref",
            minimum=0,
        )

    _get_number(
        components["laundry"],
        "installed_avg_kw_peak",
        "components.laundry",
        minimum=0,
    )

    _get_number(
        components["water_heating"],
        "heat_pump_backup_kw_peak",
        "components.water_heating",
        minimum=0,
    )

    # Common-area and pump loads.
    for component_name in ("common_areas", "pumps_aux"):
        for key in ("base_kw", "variable_kw_peak"):
            _get_number(
                components[component_name],
                key,
                f"components.{component_name}",
                minimum=0,
            )

    return timezone, rooms, gfa_m2, target_year


# ---------------------------------------------------------------------
# 4. Weather input validation
# ---------------------------------------------------------------------

def _load_and_validate_weather(
    timezone: str,
    target_year: int,
) -> tuple[pd.DatetimeIndex, np.ndarray]:

    _require(
        WEATHER_CSV.is_file(),
        f"Weather input file not found: {WEATHER_CSV}",
    )

    wdf = pd.read_csv(WEATHER_CSV)

    required_columns = {"timestamp", "timestamp_utc", "temp_air"}

    _require(
        required_columns.issubset(wdf.columns),
        (
            "Weather CSV is missing required columns. "
            f"Required: {sorted(required_columns)}; "
            f"found: {list(wdf.columns)}."
        ),
    )

    _require(
        len(wdf) == EXPECTED_ROWS,
        (
            f"Weather CSV must contain exactly {EXPECTED_ROWS} rows; "
            f"found {len(wdf)}."
        ),
    )

    # Parse local timestamps through UTC to handle explicit offsets.
    timestamps_utc_from_local = pd.to_datetime(
        wdf["timestamp"],
        errors="coerce",
        utc=True,
    )

    _require(
        timestamps_utc_from_local.notna().all(),
        "Weather timestamp contains invalid or missing values.",
    )

    index = pd.DatetimeIndex(
        timestamps_utc_from_local
    ).tz_convert(timezone)

    _require(
        not index.has_duplicates,
        "Weather timestamps contain duplicates.",
    )

    _require(
        index.is_monotonic_increasing,
        "Weather timestamps are not in chronological order.",
    )

    _require(
        (index.year == target_year).all(),
        f"Weather timestamps must all belong to {target_year}.",
    )

    expected_index = pd.date_range(
        start=f"{target_year}-01-01 00:00:00",
        end=f"{target_year}-12-31 23:00:00",
        freq="h",
        tz=timezone,
    )

    _require(
        len(expected_index) == EXPECTED_ROWS,
        "Internal expected hourly index does not contain 8,760 rows.",
    )

    _require(
        index.equals(expected_index),
        (
            "Weather timestamps do not exactly match the complete "
            f"{target_year} hourly index in {timezone}."
        ),
    )

    # Independently validate the UTC timestamp column.
    timestamps_utc_column = pd.to_datetime(
        wdf["timestamp_utc"],
        errors="coerce",
        utc=True,
    )

    _require(
        timestamps_utc_column.notna().all(),
        "Weather timestamp_utc contains invalid or missing values.",
    )

    expected_utc = index.tz_convert("UTC")

    actual_utc = pd.DatetimeIndex(timestamps_utc_column)

    _require(
        actual_utc.equals(expected_utc),
        (
            "timestamp_utc does not exactly match timestamp converted "
            "to UTC. Check weather timezone alignment."
        ),
    )

    # Temperature validation.
    temp_air = pd.to_numeric(
        wdf["temp_air"],
        errors="coerce",
    ).to_numpy(dtype=float)

    _require(
        len(temp_air) == EXPECTED_ROWS,
        "Temperature array length does not match expected hourly data.",
    )

    _require(
        np.isfinite(temp_air).all(),
        "Weather temp_air contains NaN or infinite values.",
    )

    return index, temp_air


# ---------------------------------------------------------------------
# 5. Occupancy model
# ---------------------------------------------------------------------

def compute_occupancy(
    index: pd.DatetimeIndex,
    occ_cfg: dict,
    occ_scale: float,
) -> np.ndarray:
    """Deterministic hourly occupancy factor in [0, 0.98].

    Weekend multiplier applies to all 24 hours of Friday and Saturday.
    """

    monthly_map = {
        int(k): float(v)
        for k, v in occ_cfg["monthly_base"].items()
    }

    base = np.array(
        [monthly_map[month] for month in index.month],
        dtype=float,
    )

    # Friday (4) and Saturday (5): multiplier applies throughout each day.
    is_weekend_day = np.isin(index.day_of_week, [4, 5])

    day_multiplier = np.where(
        is_weekend_day,
        float(occ_cfg["weekend_multiplier"]),
        float(occ_cfg["weekday_multiplier"]),
    )

    return np.clip(
        base * day_multiplier * occ_scale,
        0.0,
        0.98,
    )


# ---------------------------------------------------------------------
# 6. Scenario simulation
# ---------------------------------------------------------------------

def simulate_scenario(
    index: pd.DatetimeIndex,
    temp_air_c: np.ndarray,
    load_cfg: dict,
    scen_name: str,
) -> pd.DataFrame:
    """Compute eight hourly demand components for one scenario."""

    _require(
        scen_name in SCENARIO_NAMES,
        f"Unknown scenario: {scen_name}.",
    )

    scenario = load_cfg["scenarios"][scen_name]

    occ_scale = float(scenario["occupancy_scale"])
    hvac_scale = float(scenario["hvac_capacity_scale"])
    plug_scale = float(scenario["plug_service_scale"])

    hours = index.hour.to_numpy()

    occ = compute_occupancy(
        index,
        load_cfg["occupancy"],
        occ_scale,
    )

    comp = load_cfg["components"]

    # 1. Guest rooms: minibars + occupied-room plug/TV diversity.
    gr = comp["guest_rooms"]

    gr_rooms = float(gr["rooms"])

    gr_schedule = np.asarray(
        gr["diurnal_diversity_24h"],
        dtype=float,
    )[hours]

    guest_rooms_kw = (
        gr_rooms * float(gr["minibar_kw_per_room_avg"])
        + gr_rooms
        * occ
        * float(gr["plug_kw_per_occ_room_peak"])
        * gr_schedule
    ) * plug_scale

    # 2. HVAC / Cooling: cooling-degree-hour × occupancy model.
    hv = comp["hvac"]

    cdh = np.maximum(
        temp_air_c - float(hv["t_balance_c"]),
        0.0,
    )

    temp_factor = np.clip(
        cdh / float(hv["ref_cdh_c"]),
        float(hv["min_temp_factor"]),
        float(hv["max_temp_factor"]),
    )

    hv_room_schedule = np.asarray(
        hv["diurnal_room_24h"],
        dtype=float,
    )[hours]

    hv_common_schedule = np.asarray(
        hv["diurnal_common_24h"],
        dtype=float,
    )[hours]

    occ_effective = (
        occ
        + (1.0 - occ) * float(hv["unoccupied_standby_frac"])
    )

    hvac_common_kw = (
        float(hv["common_base_kw_at_ref"])
        * temp_factor
        * hv_common_schedule
    )

    hvac_room_kw = (
        float(hv["rooms"])
        * occ_effective
        * float(hv["room_cool_kw_per_occ_room_at_ref"])
        * temp_factor
        * hv_room_schedule
    )

    hvac_kw = (
        hvac_common_kw + hvac_room_kw
    ) * hvac_scale

    # 3. Lighting: fixed safety base + variable lighting.
    lt = comp["lighting"]

    lt_schedule = np.asarray(
        lt["diurnal_24h"],
        dtype=float,
    )[hours]

    lt_occ_weight = 0.45 + 0.55 * occ

    lighting_kw = float(lt["installed_kw"]) * (
        float(lt["base_fraction"])
        + float(lt["variable_fraction"])
        * lt_schedule
        * lt_occ_weight
    ) * plug_scale

    # 4. Kitchen and commercial refrigeration.
    kt = comp["kitchen_ref"]

    kt_schedule = np.asarray(
        kt["diurnal_cooking_24h"],
        dtype=float,
    )[hours]

    kt_occ = (
        1.0 - float(kt["occ_elasticity"])
    ) + float(kt["occ_elasticity"]) * occ

    kitchen_ref_kw = (
        float(kt["refrigeration_kw_const"])
        + float(kt["cooking_kw_peak"]) * kt_schedule * kt_occ
    ) * plug_scale

    # 5. Laundry.
    ld = comp["laundry"]

    ld_schedule = np.asarray(
        ld["diurnal_24h"],
        dtype=float,
    )[hours]

    ld_occ = (
        1.0 - float(ld["occ_elasticity"])
    ) + float(ld["occ_elasticity"]) * occ

    laundry_kw = (
        float(ld["installed_avg_kw_peak"])
        * ld_schedule
        * ld_occ
        * plug_scale
    )

    # 6. Electric domestic hot water.
    dhw = comp["water_heating"]

    dhw_schedule = np.asarray(
        dhw["diurnal_24h"],
        dtype=float,
    )[hours]

    dhw_occ = (
        1.0 - float(dhw["occ_elasticity"])
    ) + float(dhw["occ_elasticity"]) * occ

    water_heating_kw = (
        float(dhw["heat_pump_backup_kw_peak"])
        * dhw_schedule
        * dhw_occ
        * plug_scale
    )

    # 7. Common areas: excludes HVAC and lighting.
    ca = comp["common_areas"]

    ca_schedule = np.asarray(
        ca["diurnal_24h"],
        dtype=float,
    )[hours]

    common_areas_kw = (
        float(ca["base_kw"])
        + float(ca["variable_kw_peak"]) * ca_schedule
    ) * plug_scale

    # 8. Pumps, elevators and auxiliaries.
    px = comp["pumps_aux"]

    px_schedule = np.asarray(
        px["diurnal_24h"],
        dtype=float,
    )[hours]

    px_occ = 0.50 + 0.50 * occ

    pumps_aux_kw = (
        float(px["base_kw"])
        + float(px["variable_kw_peak"]) * px_schedule * px_occ
    ) * plug_scale

    out = pd.DataFrame(
        {
            "occupancy_frac": occ,
            "guest_rooms_kw": guest_rooms_kw,
            "hvac_kw": hvac_kw,
            "lighting_kw": lighting_kw,
            "kitchen_ref_kw": kitchen_ref_kw,
            "laundry_kw": laundry_kw,
            "water_heating_kw": water_heating_kw,
            "common_areas_kw": common_areas_kw,
            "pumps_aux_kw": pumps_aux_kw,
        },
        index=index,
    )

    out["total_kw"] = out[COMPONENT_COLS].sum(axis=1)

    _require(
        np.isfinite(out.to_numpy(dtype=float)).all(),
        f"Scenario {scen_name} generated NaN or infinite values.",
    )

    _require(
        (out[COMPONENT_COLS].to_numpy(dtype=float) >= 0).all(),
        f"Scenario {scen_name} generated negative component demand.",
    )

    _require(
        (
            (out["occupancy_frac"].to_numpy() >= 0)
            & (out["occupancy_frac"].to_numpy() <= 0.98)
        ).all(),
        f"Scenario {scen_name} generated occupancy outside [0, 0.98].",
    )

    return out


# ---------------------------------------------------------------------
# 7. Statistical helpers
# ---------------------------------------------------------------------

def _safe_ratio(
    numerator: float,
    denominator: float,
) -> float | None:
    """Return a finite ratio, or None if denominator is zero."""

    if not np.isfinite(numerator) or not np.isfinite(denominator):
        return None

    if denominator == 0:
        return None

    result = numerator / denominator

    if not np.isfinite(result):
        return None

    return result


def _safe_correlation(
    x: np.ndarray,
    y: np.ndarray,
) -> float | None:
    """Return Pearson correlation, or None if mathematically undefined."""

    if len(x) != len(y):
        return None

    if not np.isfinite(x).all() or not np.isfinite(y).all():
        return None

    if np.std(x) == 0 or np.std(y) == 0:
        return None

    result = float(np.corrcoef(x, y)[0, 1])

    if not np.isfinite(result):
        return None

    return round(result, 4)


# ---------------------------------------------------------------------
# 8. Main execution
# ---------------------------------------------------------------------

def run_load_model() -> dict[str, Any]:

    main_cfg = _load_yaml(MAIN_CONFIG)
    load_cfg = _load_yaml(LOAD_CONFIG)

    timezone, rooms, gfa_m2, target_year = (
        _validate_load_configuration(main_cfg, load_cfg)
    )

    # Validate and load weather.
    index, temp_air = _load_and_validate_weather(
        timezone,
        target_year,
    )

    # Run three scenarios.
    df_low = simulate_scenario(
        index,
        temp_air,
        load_cfg,
        "low",
    )

    df_base = simulate_scenario(
        index,
        temp_air,
        load_cfg,
        "base",
    )

    df_high = simulate_scenario(
        index,
        temp_air,
        load_cfg,
        "high",
    )

    # Check scenario ordering for every hour.
    tolerance = 1e-9

    _require(
        (
            df_low["total_kw"].to_numpy()
            <= df_base["total_kw"].to_numpy() + tolerance
        ).all(),
        "Scenario validation failed: Low demand exceeds Base demand.",
    )

    _require(
        (
            df_base["total_kw"].to_numpy()
            <= df_high["total_kw"].to_numpy() + tolerance
        ).all(),
        "Scenario validation failed: Base demand exceeds High demand.",
    )

    # Assemble base component output.
    out = pd.DataFrame(index=index)
    out.index.name = "timestamp"

    out["occupancy_base_frac"] = (
        df_base["occupancy_frac"].round(4)
    )

    for col in COMPONENT_COLS:
        out[col] = df_base[col].round(4)

    # Keep the total exactly reconciled to rounded base components.
    out["load_base_kw"] = (
        out[COMPONENT_COLS].sum(axis=1).round(4)
    )

    out["load_low_kw"] = df_low["total_kw"].round(4)
    out["load_high_kw"] = df_high["total_kw"].round(4)

    # Validate final output.
    _require(
        len(out) == EXPECTED_ROWS,
        f"Output must contain {EXPECTED_ROWS} rows; found {len(out)}.",
    )

    _require(
        out.index.equals(index),
        "Output timestamp index does not match validated weather index.",
    )

    _require(
        np.isfinite(out.to_numpy(dtype=float)).all(),
        "Output contains NaN or infinite values.",
    )

    demand_cols = COMPONENT_COLS + [
        "load_base_kw",
        "load_low_kw",
        "load_high_kw",
    ]

    _require(
        (out[demand_cols].to_numpy(dtype=float) >= 0).all(),
        "Output contains negative electricity demand.",
    )

    # Check scenario ordering again after rounding.
    _require(
        (
            out["load_low_kw"].to_numpy()
            <= out["load_base_kw"].to_numpy() + tolerance
        ).all(),
        "Rounded output violates Low <= Base scenario ordering.",
    )

    _require(
        (
            out["load_base_kw"].to_numpy()
            <= out["load_high_kw"].to_numpy() + tolerance
        ).all(),
        "Rounded output violates Base <= High scenario ordering.",
    )

    # Statistics.
    def stats_for(series: pd.Series) -> dict:

        annual_kwh = float(series.sum())
        avg_kw = float(series.mean())
        peak_kw = float(series.max())
        min_kw = float(series.min())

        _require(
            np.isfinite(
                [annual_kwh, avg_kw, peak_kw, min_kw]
            ).all(),
            "Scenario statistics contain non-finite values.",
        )

        eui = _safe_ratio(annual_kwh, gfa_m2)
        per_room = _safe_ratio(annual_kwh, rooms)
        load_factor = _safe_ratio(avg_kw, peak_kw)

        return {
            "annual_kwh": round(annual_kwh, 2),
            "eui_kwh_per_m2_yr": (
                round(eui, 2) if eui is not None else None
            ),
            "kwh_per_room_yr": (
                round(per_room, 2) if per_room is not None else None
            ),
            "avg_kw": round(avg_kw, 3),
            "peak_kw": round(peak_kw, 3),
            "min_kw": round(min_kw, 3),
            "peak_timestamp_ict": str(series.idxmax()),
            "load_factor": (
                round(load_factor, 4)
                if load_factor is not None
                else None
            ),
        }

    base_total = out["load_base_kw"]

    # Base component summary.
    component_summary = {}

    for col in COMPONENT_COLS:

        series = out[col]

        share = _safe_ratio(
            float(series.sum()),
            float(base_total.sum()),
        )

        component_summary[col] = {
            "annual_kwh": round(float(series.sum()), 2),
            "share_pct": (
                round(100.0 * share, 2)
                if share is not None
                else None
            ),
            "avg_kw": round(float(series.mean()), 3),
            "peak_kw": round(float(series.max()), 3),
        }

    # Monthly summary.
    monthly_kwh = out.groupby(out.index.month).agg(
        load_low_kwh=(
            "load_low_kw",
            lambda x: round(float(x.sum()), 1),
        ),
        load_base_kwh=(
            "load_base_kw",
            lambda x: round(float(x.sum()), 1),
        ),
        load_high_kwh=(
            "load_high_kw",
            lambda x: round(float(x.sum()), 1),
        ),
        hvac_base_kwh=(
            "hvac_kw",
            lambda x: round(float(x.sum()), 1),
        ),
        peak_base_kw=(
            "load_base_kw",
            lambda x: round(float(x.max()), 2),
        ),
        occ_base_mean=(
            "occupancy_base_frac",
            lambda x: round(float(x.mean()), 3),
        ),
    )

    _require(
        len(monthly_kwh) == 12
        and set(monthly_kwh.index) == set(range(1, 13)),
        "Monthly summary must contain exactly months 1 through 12.",
    )

    # Time-of-day diagnostics.
    night_mask = out.index.hour.isin([0, 1, 2, 3, 4, 5])
    day_mask = out.index.hour.isin(range(8, 18))
    evening_mask = out.index.hour.isin([18, 19, 20, 21])

    night_mean = float(base_total[night_mask].mean())
    day_mean = float(base_total[day_mask].mean())
    evening_mean = float(base_total[evening_mask].mean())

    night_to_day_ratio = _safe_ratio(
        night_mean,
        day_mean,
    )

    corr_hvac_temp = _safe_correlation(
        out["hvac_kw"].to_numpy(dtype=float),
        temp_air,
    )

    corr_total_temp = _safe_correlation(
        base_total.to_numpy(dtype=float),
        temp_air,
    )

    corr_hvac_occ = _safe_correlation(
        out["hvac_kw"].to_numpy(dtype=float),
        out["occupancy_base_frac"].to_numpy(dtype=float),
    )

    reconciliation_error = float(
        (
            out[COMPONENT_COLS].sum(axis=1)
            - out["load_base_kw"]
        ).abs().max()
    )

    # Summary object.
    summary = {
        "synthetic_data_label": "SYNTHETIC_NOT_MEASURED",
        "assumption_status": "PROVISIONAL_WP1",
        "random_seed": None,
        "deterministic": True,
        "interval_hours": EXPECTED_INTERVAL_HOURS,
        "rooms": rooms,
        "gfa_m2": gfa_m2,
        "output_file": str(
            OUT_LOAD_CSV.relative_to(REPO_ROOT)
        ).replace("\\", "/"),
        "rows": len(out),
        "scenarios": {
            "low": stats_for(out["load_low_kw"]),
            "base": stats_for(out["load_base_kw"]),
            "high": stats_for(out["load_high_kw"]),
        },
        "base_components": component_summary,
        "diagnostics": {
            "night_mean_kw_00_05": round(night_mean, 3),
            "day_mean_kw_08_17": round(day_mean, 3),
            "evening_mean_kw_18_21": round(evening_mean, 3),
            "night_to_day_ratio": (
                round(night_to_day_ratio, 3)
                if night_to_day_ratio is not None
                else None
            ),
            "corr_hvac_vs_temp_air": corr_hvac_temp,
            "corr_total_vs_temp_air": corr_total_temp,
            "corr_hvac_vs_occupancy": corr_hvac_occ,
            "max_component_reconciliation_abs_err_kw": round(
                reconciliation_error,
                8,
            ),
        },
        "monthly_summary": monthly_kwh.to_dict(orient="index"),
    }

    # Ensure strict JSON serialization (no NaN or Infinity).
    summary_json = json.dumps(
        summary,
        indent=2,
        allow_nan=False,
    )

    # Stage both outputs before replacing the existing output files.
    temp_csv = OUT_LOAD_CSV.with_name(
        OUT_LOAD_CSV.name + ".tmp"
    )

    temp_json = OUT_SUMMARY_JSON.with_name(
        OUT_SUMMARY_JSON.name + ".tmp"
    )

    try:
        OUT_LOAD_CSV.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        OUT_SUMMARY_JSON.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        out.to_csv(
            temp_csv,
            index=True,
            date_format="%Y-%m-%d %H:%M:%S%z",
        )

        temp_json.write_text(
            summary_json,
            encoding="utf-8",
        )

        _require(
            temp_csv.is_file() and temp_json.is_file(),
            "Temporary output files were not created successfully.",
        )

        _require(
            temp_csv.stat().st_size > 0
            and temp_json.stat().st_size > 0,
            "A temporary output file is empty.",
        )

        # Replace final outputs only after both temporary files exist.
        os.replace(temp_csv, OUT_LOAD_CSV)
        os.replace(temp_json, OUT_SUMMARY_JSON)

    finally:
        # Remove leftover temporary files after success or failure.
        if temp_csv.exists():
            temp_csv.unlink()

        if temp_json.exists():
            temp_json.unlink()

    # Console output.
    print(
        f"Synthetic load saved: {OUT_LOAD_CSV} "
        f"({len(out)} rows)"
    )

    for name in SCENARIO_NAMES:

        stats = summary["scenarios"][name]

        print(
            f"  {name.upper():4s}: "
            f"{stats['annual_kwh']:,.1f} kWh/yr | "
            f"EUI={stats['eui_kwh_per_m2_yr']} kWh/m2/yr | "
            f"{stats['kwh_per_room_yr']} kWh/room/yr | "
            f"avg={stats['avg_kw']} kW | "
            f"peak={stats['peak_kw']} kW | "
            f"min={stats['min_kw']} kW | "
            f"LF={stats['load_factor']}"
        )

    print("Base component shares:")

    for col, info in component_summary.items():

        print(
            f"  {col:18s}: "
            f"{info['annual_kwh']:9,.1f} kWh/yr "
            f"({info['share_pct']:5.2f}%) | "
            f"peak={info['peak_kw']:6.2f} kW"
        )

    print(f"Diagnostics: {summary['diagnostics']}")

    print(
        "Peak base timestamp: "
        f"{summary['scenarios']['base']['peak_timestamp_ict']}"
    )

    print("Validation: PASSED")

    return summary


if __name__ == "__main__":
    run_load_model()
