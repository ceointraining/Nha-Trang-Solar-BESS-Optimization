
"""Phase C: Validate and process NASA POWER hourly weather data.

Input:
    data/raw/nasa_power_nhatrang_2025_raw.json

Outputs:
    data/processed/weather_nhatrang_2025.csv
    results/tables/wp1_weather_qa_summary.json

The cleaned CSV contract is:
    index: timestamp (Asia/Ho_Chi_Minh)
    columns:
        timestamp_utc, ghi, dni, dhi, temp_air, wind_speed

No interpolation, clipping, or unit scaling is performed.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pvlib
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
RAW_PATH = REPO_ROOT / "data" / "raw" / "nasa_power_nhatrang_2025_raw.json"

OUT_CSV = REPO_ROOT / "data" / "processed" / "weather_nhatrang_2025.csv"
OUT_QA_JSON = REPO_ROOT / "results" / "tables" / "wp1_weather_qa_summary.json"

PARAM_MAP = {
    "ALLSKY_SFC_SW_DWN": "ghi",
    "ALLSKY_SFC_SW_DNI": "dni",
    "ALLSKY_SFC_SW_DIFF": "dhi",
    "T2M": "temp_air",
    "WS10M": "wind_speed",
}

WEATHER_COLS = list(PARAM_MAP.values())
IRRADIANCE_COLS = ["ghi", "dni", "dhi"]
TIMESTAMP_FORMAT = "%Y%m%d%H"


def reject_duplicate_json_keys(pairs: list[tuple[str, Any]]) -> dict:
    """Reject duplicate keys in any JSON object."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key detected: {key!r}")
        result[key] = value
    return result


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Config file not found: {CONFIG_PATH}")

    with CONFIG_PATH.open("r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    if not isinstance(config, dict):
        raise ValueError("config.yaml must contain a YAML mapping.")

    location = config.get("location")
    if not isinstance(location, dict):
        raise ValueError("config.yaml is missing the location mapping.")

    required = ["timezone", "target_year", "latitude", "longitude"]
    missing = [key for key in required if key not in location]
    if missing:
        raise ValueError(f"Missing config location fields: {missing}")

    timezone = str(location["timezone"])
    target_year = int(location["target_year"])
    latitude = float(location["latitude"])
    longitude = float(location["longitude"])

    if not -90 <= latitude <= 90:
        raise ValueError(f"Invalid latitude: {latitude}")
    if not -180 <= longitude <= 180:
        raise ValueError(f"Invalid longitude: {longitude}")
    if not 1900 <= target_year <= 2100:
        raise ValueError(f"Invalid target year: {target_year}")

    try:
        pd.Timestamp("2025-01-01", tz=timezone)
    except Exception as exc:
        raise ValueError(f"Invalid configured timezone: {timezone}") from exc

    return {
        "timezone": timezone,
        "target_year": target_year,
        "latitude": latitude,
        "longitude": longitude,
    }


def load_raw_payload() -> tuple[dict, str]:
    if not RAW_PATH.exists():
        raise FileNotFoundError(f"NASA POWER raw file not found: {RAW_PATH}")

    raw_bytes = RAW_PATH.read_bytes()
    raw_sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        payload = json.loads(
            raw_bytes.decode("utf-8"),
            object_pairs_hook=reject_duplicate_json_keys,
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Raw NASA POWER JSON cannot be decoded: {exc}") from exc

    if not isinstance(payload, dict):
        raise ValueError("Raw NASA POWER JSON root must be an object.")

    header = payload.get("header")
    properties = payload.get("properties")

    if not isinstance(header, dict):
        raise ValueError("Raw NASA POWER JSON has no valid header object.")
    if not isinstance(properties, dict):
        raise ValueError("Raw NASA POWER JSON has no valid properties object.")
    if not isinstance(properties.get("parameter"), dict):
        raise ValueError("Raw NASA POWER JSON has no properties.parameter object.")

    return payload, raw_sha256


def build_raw_dataframe(
    payload: dict,
    fill_value: float,
) -> tuple[pd.DataFrame, dict]:
    """Validate parameter keys and build one UTC-indexed dataframe."""
    parameter_data = payload["properties"]["parameter"]

    missing_parameters = [
        name for name in PARAM_MAP if name not in parameter_data
    ]
    if missing_parameters:
        raise ValueError(
            f"Missing expected NASA POWER parameters: {missing_parameters}"
        )

    parameter_key_sets = {}
    parameter_series = {}
    parameter_record_counts = {}

    for raw_name, clean_name in PARAM_MAP.items():
        values = parameter_data[raw_name]

        if not isinstance(values, dict) or not values:
            raise ValueError(
                f"NASA POWER parameter {raw_name} must be a non-empty object."
            )

        invalid_keys = [
            str(key)
            for key in values
            if not re.fullmatch(r"\d{10}", str(key))
        ]
        if invalid_keys:
            raise ValueError(
                f"Invalid timestamp keys in {raw_name}: {invalid_keys[:5]}"
            )

        keys = set(values.keys())
        parameter_key_sets[raw_name] = keys
        parameter_record_counts[raw_name] = len(values)

        series = pd.to_numeric(
            pd.Series(values, dtype="object"),
            errors="coerce",
        )

        invalid_values = series[series.isna()]
        if not invalid_values.empty:
            raise ValueError(
                f"{raw_name} contains non-numeric values at keys "
                f"{invalid_values.index.tolist()[:5]}"
            )

        numeric_values = series.to_numpy(dtype=float)
        if not np.isfinite(numeric_values).all():
            raise ValueError(f"{raw_name} contains infinite numeric values.")

        parameter_series[clean_name] = series

    reference_name = next(iter(parameter_key_sets))
    reference_keys = parameter_key_sets[reference_name]

    mismatches = {}
    for raw_name, keys in parameter_key_sets.items():
        if keys != reference_keys:
            mismatches[raw_name] = {
                "missing_vs_reference": len(reference_keys - keys),
                "extra_vs_reference": len(keys - reference_keys),
            }

    if mismatches:
        raise ValueError(
            "NASA POWER parameters have inconsistent timestamp keys: "
            f"{mismatches}"
        )

    df = pd.DataFrame(parameter_series)

    try:
        utc_index = pd.to_datetime(
            df.index.astype(str),
            format=TIMESTAMP_FORMAT,
            utc=True,
            errors="raise",
        )
    except Exception as exc:
        raise ValueError(
            "Raw timestamp keys must be valid YYYYMMDDHH UTC values."
        ) from exc

    if utc_index.has_duplicates:
        raise ValueError("Duplicate UTC timestamps found in raw data.")

    df.index = utc_index
    df.index.name = "timestamp_utc"
    df = df.sort_index()

    if not df.index.is_monotonic_increasing:
        raise ValueError("Raw UTC timestamps are not sorted.")

    # Verify that the entire buffered raw download is continuous hourly data.
    expected_raw_index = pd.date_range(
        start=df.index[0],
        end=df.index[-1],
        freq="h",
    )
    missing_raw_hours = expected_raw_index.difference(df.index)
    extra_raw_hours = df.index.difference(expected_raw_index)

    if len(missing_raw_hours) or len(extra_raw_hours):
        raise ValueError(
            "Raw buffered data are not continuous hourly data. "
            f"Missing hours: {len(missing_raw_hours)}; "
            f"unexpected hours: {len(extra_raw_hours)}."
        )

    metadata = {
        "raw_row_count": int(len(df)),
        "raw_first_timestamp_utc": df.index[0].isoformat(),
        "raw_last_timestamp_utc": df.index[-1].isoformat(),
        "raw_duplicate_timestamps": 0,
        "raw_missing_hourly_timestamps": 0,
        "raw_hourly_continuity": True,
        "parameter_record_counts": parameter_record_counts,
        "parameter_timestamp_sets_match": True,
    }

    return df, metadata


def test_timestamp_convention(
    df: pd.DataFrame,
    latitude: float,
    longitude: float,
) -> dict:
    """Compare irradiance closure under three candidate timestamp offsets.

    This is diagnostic only. It cannot independently establish the source
    product's timestamp convention.
    """
    candidates = {
        "hour_ending_minus30m": -30,
        "instantaneous_0m": 0,
        "hour_beginning_plus30m": 30,
    }

    results = {}

    irradiance = df[IRRADIANCE_COLS].to_numpy(dtype=float)
    ghi = irradiance[:, 0]
    dni = irradiance[:, 1]
    dhi = irradiance[:, 2]

    for label, offset_minutes in candidates.items():
        evaluation_times = df.index + pd.Timedelta(minutes=offset_minutes)

        solar_position = pvlib.solarposition.get_solarposition(
            evaluation_times,
            latitude,
            longitude,
        )

        zenith = solar_position["apparent_zenith"].to_numpy()
        cos_zenith = np.cos(np.deg2rad(zenith))

        valid = (
            (zenith < 80.0)
            & np.isfinite(ghi)
            & np.isfinite(dni)
            & np.isfinite(dhi)
        )

        if not valid.any():
            raise ValueError(
                f"No valid irradiance closure observations for {label}."
            )

        reconstructed_ghi = dni * cos_zenith + dhi
        difference = ghi - reconstructed_ghi
        selected = difference[valid]

        night = (zenith > 92.0) & np.isfinite(ghi)
        night_nonzero = int(np.sum(ghi[night] > 0.0))
        night_max = float(np.max(ghi[night])) if night.any() else 0.0

        results[label] = {
            "offset_minutes": offset_minutes,
            "n_closure_hours": int(valid.sum()),
            "mae_wh_m2": round(float(np.mean(np.abs(selected))), 3),
            "rmse_wh_m2": round(
                float(np.sqrt(np.mean(selected**2))), 3
            ),
            "mbe_wh_m2": round(float(np.mean(selected)), 3),
            "night_nonzero_ghi_count": night_nonzero,
            "night_max_ghi_wh_m2": round(night_max, 3),
        }

    lowest_mae = min(
        results,
        key=lambda key: results[key]["mae_wh_m2"],
    )

    return {
        "candidates": results,
        "lowest_mae_candidate": lowest_mae,
        "interpretation": (
            "Diagnostic comparison only. Lowest MAE does not prove the "
            "NASA POWER timestamp convention."
        ),
    }


def calculate_statistics(df: pd.DataFrame) -> tuple[dict, dict]:
    annual = {}

    for column in WEATHER_COLS:
        series = df[column]

        stats = {
            "count": int(series.count()),
            "min": round(float(series.min()), 3),
            "mean": round(float(series.mean()), 3),
            "max": round(float(series.max()), 3),
            "p95": round(float(series.quantile(0.95)), 3),
        }

        if column in IRRADIANCE_COLS:
            stats["annual_sum_kwh_m2"] = round(
                float(series.sum()) / 1000.0, 2
            )
            stats["daily_mean_kwh_m2"] = round(
                float(series.sum()) / (1000.0 * 365.0), 3
            )

        annual[column] = stats

    monthly_frame = df.groupby(df.index.month).agg(
        hours=("ghi", "count"),
        ghi_kwh_m2=("ghi", lambda x: float(x.sum()) / 1000.0),
        dni_kwh_m2=("dni", lambda x: float(x.sum()) / 1000.0),
        dhi_kwh_m2=("dhi", lambda x: float(x.sum()) / 1000.0),
        temp_mean_c=("temp_air", "mean"),
        temp_max_c=("temp_air", "max"),
        wind_mean_ms=("wind_speed", "mean"),
    )

    monthly = {}
    for month, row in monthly_frame.iterrows():
        monthly[str(int(month))] = {
            "hours": int(row["hours"]),
            "ghi_kwh_m2": round(float(row["ghi_kwh_m2"]), 2),
            "dni_kwh_m2": round(float(row["dni_kwh_m2"]), 2),
            "dhi_kwh_m2": round(float(row["dhi_kwh_m2"]), 2),
            "temp_mean_c": round(float(row["temp_mean_c"]), 2),
            "temp_max_c": round(float(row["temp_max_c"]), 2),
            "wind_mean_ms": round(float(row["wind_mean_ms"]), 2),
        }

    return annual, monthly


def process_weather() -> dict:
    config = load_config()

    timezone = config["timezone"]
    target_year = config["target_year"]
    latitude = config["latitude"]
    longitude = config["longitude"]

    payload, raw_sha256 = load_raw_payload()

    header = payload["header"]
    if "fill_value" not in header or "time_standard" not in header:
        raise ValueError("NASA POWER header is missing fill_value or time_standard.")

    fill_value = float(header["fill_value"])
    raw_time_standard = str(header["time_standard"])

    if raw_time_standard != "UTC":
        raise ValueError(
            f"Expected raw time_standard='UTC', got {raw_time_standard!r}."
        )

    if not np.isfinite(fill_value):
        raise ValueError(f"Invalid NASA POWER fill value: {fill_value}")

    df_raw, raw_metadata = build_raw_dataframe(payload, fill_value)

    # Preserve original UTC timestamps before changing the index timezone.
    df_raw["timestamp_utc"] = df_raw.index.strftime("%Y-%m-%dT%H:%M:%SZ")

    fill_counts_raw = {
        column: int((df_raw[column] == fill_value).sum())
        for column in WEATHER_COLS
    }

    # Convert UTC to the configured local timezone.
    df_local = df_raw.copy()
    df_local.index = df_local.index.tz_convert(timezone)
    df_local.index.name = "timestamp"

    start_local = pd.Timestamp(
        f"{target_year}-01-01 00:00:00",
        tz=timezone,
    )
    end_local = pd.Timestamp(
        f"{target_year}-12-31 23:00:00",
        tz=timezone,
    )

    expected_index = pd.date_range(
        start=start_local,
        end=end_local,
        freq="h",
    )

    df = df_local.loc[start_local:end_local].copy()

    missing_timestamps = expected_index.difference(df.index)
    extra_timestamps = df.index.difference(expected_index)
    duplicate_timestamps = int(df.index.duplicated().sum())

    if duplicate_timestamps:
        raise ValueError(
            f"Duplicate local timestamps found: {duplicate_timestamps}"
        )

    if len(missing_timestamps):
        raise ValueError(
            f"Missing {len(missing_timestamps)} timestamps in {target_year}. "
            f"Examples: {list(missing_timestamps[:5])}"
        )

    if len(extra_timestamps):
        raise ValueError(
            f"Unexpected timestamps in selected year: {list(extra_timestamps[:5])}"
        )

    if not df.index.equals(expected_index):
        raise ValueError(
            "Local timestamp index does not exactly match the expected year."
        )

    if len(df) != 8760:
        raise ValueError(
            f"Expected 8,760 hourly records, received {len(df)}."
        )

    # Replace fill values with NaN; do not interpolate.
    fill_counts_2025 = {}
    for column in WEATHER_COLS:
        fill_mask = df[column] == fill_value
        fill_counts_2025[column] = int(fill_mask.sum())
        df.loc[fill_mask, column] = np.nan

    nan_counts = {
        column: int(df[column].isna().sum())
        for column in WEATHER_COLS
    }

    if any(nan_counts.values()):
        raise ValueError(
            "Missing weather values remain after fill-value conversion. "
            f"Counts: {nan_counts}. No interpolation was performed."
        )

    values = df[WEATHER_COLS].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("Non-finite weather values remain after cleaning.")

    negative_counts = {
        column: int((df[column] < 0).sum())
        for column in ["ghi", "dni", "dhi", "wind_speed"]
    }

    if any(negative_counts.values()):
        raise ValueError(
            f"Negative irradiance or wind-speed values detected: {negative_counts}"
        )

    # These are reported as diagnostic flags, not automatically clipped.
    extreme_checks = {
        "ghi_gt_1361": int((df["ghi"] > 1361.0).sum()),
        "dni_gt_1361": int((df["dni"] > 1361.0).sum()),
        "dhi_gt_1000": int((df["dhi"] > 1000.0).sum()),
        "temp_lt_12": int((df["temp_air"] < 12.0).sum()),
        "temp_gt_42": int((df["temp_air"] > 42.0).sum()),
        "wind_gt_35": int((df["wind_speed"] > 35.0).sum()),
    }

    timing_check = test_timestamp_convention(
        df,
        latitude=latitude,
        longitude=longitude,
    )

    midpoint_times = df.index + pd.Timedelta(minutes=30)
    solar_midpoint = pvlib.solarposition.get_solarposition(
        midpoint_times,
        latitude,
        longitude,
    )

    midpoint_elevation = solar_midpoint["apparent_elevation"].to_numpy()
    night_mask = midpoint_elevation < -2.0

    night_checks = {
        "night_hours_elev_lt_minus2": int(night_mask.sum()),
        "night_ghi_gt_0": int(
            (df["ghi"].to_numpy()[night_mask] > 0.0).sum()
        ),
        "night_dni_gt_0": int(
            (df["dni"].to_numpy()[night_mask] > 0.0).sum()
        ),
        "night_dhi_gt_0": int(
            (df["dhi"].to_numpy()[night_mask] > 0.0).sum()
        ),
    }

    annual_stats, monthly_summary = calculate_statistics(df)

    # Keep this exact output schema for downstream Phase D/E compatibility.
    output_columns = [
        "timestamp_utc",
        "ghi",
        "dni",
        "dhi",
        "temp_air",
        "wind_speed",
    ]
    df_out = df[output_columns].copy()

    step_differences = df_out.index.to_series().diff().dropna()
    non_hourly_steps = int(
        (step_differences != pd.Timedelta(hours=1)).sum()
    )

    if non_hourly_steps:
        raise ValueError(
            f"Found {non_hourly_steps} non-hourly timestamp intervals."
        )

    expected_utc = df_out.index.tz_convert("UTC").strftime(
        "%Y-%m-%dT%H:%M:%SZ"
    )

    if not np.array_equal(
        df_out["timestamp_utc"].to_numpy(),
        expected_utc.to_numpy(),
    ):
        raise ValueError(
            "timestamp_utc does not match the local timestamp index."
        )

    qa_summary = {
        "status": "PASS",
        "source_raw_file": str(RAW_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
        "source_raw_sha256": raw_sha256,
        "output_clean_file": str(OUT_CSV.relative_to(REPO_ROOT)).replace("\\", "/"),
        "output_qa_file": str(OUT_QA_JSON.relative_to(REPO_ROOT)).replace("\\", "/"),
        "target_year": target_year,
        "local_timezone": timezone,
        "raw_time_standard": raw_time_standard,
        "raw_fill_value": fill_value,
        "raw_metadata": raw_metadata,
        "fill_counts_raw_all": fill_counts_raw,
        "fill_counts_2025": fill_counts_2025,
        "nan_counts_2025": nan_counts,
        "clean_rows": int(len(df_out)),
        "expected_rows": int(len(expected_index)),
        "first_timestamp_local": str(df_out.index[0]),
        "last_timestamp_local": str(df_out.index[-1]),
        "first_timestamp_utc": str(df_out["timestamp_utc"].iloc[0]),
        "last_timestamp_utc": str(df_out["timestamp_utc"].iloc[-1]),
        "missing_timestamps_count": int(len(missing_timestamps)),
        "extra_timestamps_count": int(len(extra_timestamps)),
        "duplicate_timestamps_count": duplicate_timestamps,
        "non_hourly_steps_count": non_hourly_steps,
        "negative_value_counts": negative_counts,
        "extreme_value_checks": extreme_checks,
        "nighttime_checks_midpoint": night_checks,
        "timestamp_convention_closure_test": timing_check,
        "annual_statistics": annual_stats,
        "monthly_summary": monthly_summary,
        "units": {
            "ghi": "Wh/m^2 per 1-hour interval",
            "dni": "Wh/m^2 per 1-hour interval",
            "dhi": "Wh/m^2 per 1-hour interval",
            "temp_air": "C",
            "wind_speed": "m/s",
        },
        "transformations_applied": [
            "Parsed raw YYYYMMDDHH keys as UTC timestamps.",
            "Preserved original UTC timestamps in timestamp_utc.",
            f"Converted UTC index to {timezone}.",
            f"Trimmed to local calendar year {target_year}.",
            f"Replaced fill value {fill_value} with NaN.",
            "Did not interpolate missing observations.",
            "Did not apply unit scaling.",
            "Validated raw parameter timestamp alignment and hourly continuity.",
            "Validated complete local-year hourly coverage.",
            "Used irradiance closure as a diagnostic, not proof of timestamp convention.",
        ],
        "validation": {
            "raw_parameter_timestamp_sets_match": True,
            "raw_hourly_continuity": True,
            "raw_duplicate_timestamps": 0,
            "local_year_complete": True,
            "expected_hour_count": 8760,
            "actual_hour_count": int(len(df_out)),
            "no_missing_weather_values": True,
            "no_negative_irradiance_or_wind": True,
            "utc_local_timestamp_alignment": True,
            "hourly_continuity": True,
        },
        "limitations": [
            "NASA POWER gridded data are not on-site measurements.",
            "Irradiance closure is approximate and cannot independently prove timestamp convention.",
            "Extreme-value checks are diagnostic; values are not automatically clipped or removed.",
            "No interpolation or gap-filling was performed.",
        ],
    }

    # Stage both outputs before replacing either destination.
    # Each os.replace is atomic individually; the pair is not one transaction.
    OUT_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_QA_JSON.parent.mkdir(parents=True, exist_ok=True)

    csv_temp = OUT_CSV.with_name(OUT_CSV.name + ".tmp")
    json_temp = OUT_QA_JSON.with_name(OUT_QA_JSON.name + ".tmp")

    try:
        df_out.to_csv(
            csv_temp,
            index=True,
            index_label="timestamp",
            date_format="%Y-%m-%d %H:%M:%S%z",
        )

        json_temp.write_text(
            json.dumps(qa_summary, indent=2, allow_nan=False),
            encoding="utf-8",
        )

        os.replace(csv_temp, OUT_CSV)
        os.replace(json_temp, OUT_QA_JSON)

    finally:
        if csv_temp.exists():
            csv_temp.unlink()
        if json_temp.exists():
            json_temp.unlink()

    print(f"Cleaned weather saved: {OUT_CSV} ({len(df_out)} rows)")
    print(f"QA summary saved: {OUT_QA_JSON}")
    print(
        f"Range ICT: {qa_summary['first_timestamp_local']} .. "
        f"{qa_summary['last_timestamp_local']}"
    )
    print(
        f"Range UTC: {qa_summary['first_timestamp_utc']} .. "
        f"{qa_summary['last_timestamp_utc']}"
    )
    print(
        f"Raw rows: {raw_metadata['raw_row_count']} | "
        f"Raw hourly continuity: {raw_metadata['raw_hourly_continuity']}"
    )
    print(
        f"Clean rows: {len(df_out)}/{len(expected_index)} | "
        f"Missing: {len(missing_timestamps)} | "
        f"Duplicates: {duplicate_timestamps} | "
        f"Non-hourly steps: {non_hourly_steps}"
    )
    print(f"Fill counts in 2025: {fill_counts_2025}")
    print(f"NaN counts: {nan_counts}")
    print(f"Negative counts: {negative_counts}")
    print(f"Extreme-value diagnostics: {extreme_checks}")
    print(f"Nighttime diagnostics: {night_checks}")

    print("Timestamp convention closure diagnostic:")
    for label, result in timing_check["candidates"].items():
        print(
            f"  {label}: MAE={result['mae_wh_m2']}, "
            f"RMSE={result['rmse_wh_m2']}, "
            f"MBE={result['mbe_wh_m2']}, "
            f"night_ghi>0={result['night_nonzero_ghi_count']}"
        )

    print(
        "Lowest closure-error candidate (diagnostic only): "
        f"{timing_check['lowest_mae_candidate']}"
    )
    print(
        f"Annual GHI: {annual_stats['ghi']['annual_sum_kwh_m2']} "
        f"kWh/m^2/yr; daily mean "
        f"{annual_stats['ghi']['daily_mean_kwh_m2']} kWh/m^2/day"
    )
    print(
        f"Annual temperature: mean={annual_stats['temp_air']['mean']} C, "
        f"min={annual_stats['temp_air']['min']} C, "
        f"max={annual_stats['temp_air']['max']} C"
    )
    print(
        f"Annual wind speed: mean={annual_stats['wind_speed']['mean']} m/s, "
        f"min={annual_stats['wind_speed']['min']} m/s, "
        f"max={annual_stats['wind_speed']['max']} m/s"
    )
    print("Phase C validation: PASSED")

    return qa_summary


if __name__ == "__main__":
    process_weather()
