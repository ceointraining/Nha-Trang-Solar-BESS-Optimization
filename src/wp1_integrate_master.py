
"""Phase E: Integrate cleaned weather and synthetic hotel load.

Merges weather and synthetic hotel load on exact Asia/Ho_Chi_Minh
hour-beginning timestamps with strict integrity checks.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
WEATHER_CSV = REPO_ROOT / "data" / "processed" / "weather_nhatrang_2025.csv"
LOAD_CSV = REPO_ROOT / "data" / "processed" / "hotel_load_2025.csv"
OUT_MASTER_CSV = REPO_ROOT / "data" / "processed" / "master_nhatrang_2025.csv"
OUT_META_JSON = REPO_ROOT / "results" / "tables" / "wp1_master_summary.json"


def _load_tz() -> str:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Config not found: {CONFIG_PATH}")

    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    try:
        tz_local = cfg["location"]["timezone"]
    except (KeyError, TypeError) as exc:
        raise ValueError(
            "Missing location.timezone in config/config.yaml"
        ) from exc

    if not isinstance(tz_local, str) or not tz_local.strip():
        raise ValueError("Configured timezone must be a non-empty string.")

    return tz_local


def _read_timestamped_csv(
    path: Path,
    tz_local: str,
    label: str,
) -> tuple[pd.DataFrame, pd.DatetimeIndex]:
    if not path.exists():
        raise FileNotFoundError(f"{label} CSV not found: {path}")

    df = pd.read_csv(path)

    if df.empty:
        raise ValueError(f"{label} CSV is empty.")

    if df.columns.duplicated().any():
        raise ValueError(f"{label} CSV contains duplicate column names.")

    if "timestamp" not in df.columns:
        raise ValueError(f"{label} CSV is missing 'timestamp'.")

    try:
        parsed = pd.to_datetime(df["timestamp"], errors="raise")
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{label} timestamps cannot be parsed consistently."
        ) from exc

    if not isinstance(parsed.dtype, pd.DatetimeTZDtype):
        raise ValueError(
            f"{label} timestamps must be timezone-aware. "
            "No automatic timezone assumption will be applied."
        )

    try:
        idx = pd.DatetimeIndex(parsed.dt.tz_convert(tz_local))
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"{label} timestamps cannot be converted to timezone {tz_local!r}."
        ) from exc

    data = df.drop(columns=["timestamp"]).copy()
    data.index = idx
    data.index.name = "timestamp"

    if data.empty or len(data.columns) == 0:
        raise ValueError(f"{label} CSV contains no data columns.")

    return data, idx


def _build_expected_2025_index(tz_local: str) -> pd.DatetimeIndex:
    try:
        return pd.date_range(
            start="2025-01-01 00:00:00",
            end="2025-12-31 23:00:00",
            freq="h",
            tz=tz_local,
            name="timestamp",
        )
    except (ValueError, TypeError) as exc:
        raise ValueError(
            f"Cannot build expected 2025 hourly index for timezone {tz_local!r}."
        ) from exc


def integrate_master() -> dict:
    tz_local = _load_tz()

    wdf, w_idx = _read_timestamped_csv(WEATHER_CSV, tz_local, "Weather")
    ldf, l_idx = _read_timestamped_csv(LOAD_CSV, tz_local, "Load")

    expected_index = _build_expected_2025_index(tz_local)
    expected_rows = len(expected_index)

    if len(wdf) != expected_rows or len(ldf) != expected_rows:
        raise ValueError(
            f"Expected {expected_rows} rows; "
            f"weather={len(wdf)}, load={len(ldf)}."
        )

    if w_idx.has_duplicates or l_idx.has_duplicates:
        raise ValueError("Duplicate timestamps detected.")

    if not w_idx.is_monotonic_increasing:
        raise ValueError("Weather timestamps are not chronological.")

    if not l_idx.is_monotonic_increasing:
        raise ValueError("Load timestamps are not chronological.")

    if not w_idx.equals(expected_index):
        raise ValueError(
            "Weather index does not match the complete 2025 hourly index."
        )

    if not l_idx.equals(expected_index):
        raise ValueError(
            "Load index does not match the complete 2025 hourly index."
        )

    if not w_idx.equals(l_idx):
        raise ValueError("Weather and load indices do not match.")

    overlapping = sorted(set(wdf.columns) & set(ldf.columns))
    if overlapping:
        raise ValueError(f"Overlapping columns detected: {overlapping}")

    master = pd.concat([wdf, ldf], axis=1)

    if master.isna().any().any():
        missing = master.isna().sum()
        missing = missing[missing > 0].to_dict()
        raise ValueError(f"Missing values detected: {missing}")

    numeric = master.select_dtypes(include=[np.number])
    if not np.isfinite(numeric.to_numpy(dtype=float)).all():
        raise ValueError("Non-finite numeric values detected (inf or -inf).")

    if "timestamp_utc" in master.columns:
        try:
            utc_values = pd.to_datetime(
                master["timestamp_utc"],
                utc=True,
                errors="raise",
            )
        except (ValueError, TypeError) as exc:
            raise ValueError("Invalid timestamp_utc values.") from exc

        utc_idx = pd.DatetimeIndex(utc_values)
        expected_utc = master.index.tz_convert("UTC")

        if not utc_idx.equals(expected_utc):
            raise ValueError(
                "timestamp_utc does not match the ICT master index."
            )

    master["interval_hours"] = 1.0
    master["month"] = master.index.month.astype(int)
    master["hour_ict"] = master.index.hour.astype(int)
    master["day_of_week"] = master.index.day_of_week.astype(int)
    master["is_load_synthetic"] = True

    if master.isna().any().any():
        raise ValueError("Missing values appeared after metadata creation.")

    numeric_final = master.select_dtypes(include=[np.number])
    if not np.isfinite(numeric_final.to_numpy(dtype=float)).all():
        raise ValueError(
            "Non-finite numeric values detected in final master dataset."
        )

    nan_counts = {
        col: int(master[col].isna().sum())
        for col in master.columns
    }

    summary = {
        "output_file": str(
            OUT_MASTER_CSV.relative_to(REPO_ROOT)
        ).replace("\\", "/"),
        "rows": int(len(master)),
        "columns": list(master.columns),
        "n_columns": int(len(master.columns)),
        "timezone": tz_local,
        "timestamp_convention": "hour_beginning",
        "expected_rows": int(expected_rows),
        "complete_year_2025": bool(master.index.equals(expected_index)),
        "first_timestamp_ict": str(master.index[0]),
        "last_timestamp_ict": str(master.index[-1]),
        "first_timestamp_utc": str(master.index[0].tz_convert("UTC")),
        "last_timestamp_utc": str(master.index[-1].tz_convert("UTC")),
        "duplicate_timestamps": int(master.index.duplicated().sum()),
        "total_nan_cells": int(sum(nan_counts.values())),
        "nan_counts_by_column": nan_counts,
        "note_energy_vs_power": (
            "Each row represents a 1-hour interval. Load columns in kW "
            "represent average power during that interval. Corresponding "
            "interval energy in kWh equals average kW multiplied by "
            "1.0 hour. GHI/DNI/DHI retain their source units of Wh/m^2 "
            "per hourly interval."
        ),
    }

    OUT_MASTER_CSV.parent.mkdir(parents=True, exist_ok=True)
    OUT_META_JSON.parent.mkdir(parents=True, exist_ok=True)

    master.to_csv(
        OUT_MASTER_CSV,
        index=True,
        date_format="%Y-%m-%d %H:%M:%S%z",
    )

    OUT_META_JSON.write_text(
        json.dumps(summary, indent=2),
        encoding="utf-8",
    )

    print(
        f"Master dataset saved: {OUT_MASTER_CSV} "
        f"({len(master)} rows x {len(master.columns) + 1} CSV columns)"
    )
    print(
        f"Range ICT: {summary['first_timestamp_ict']} "
        f".. {summary['last_timestamp_ict']}"
    )
    print(
        f"Complete 2025 hourly index: "
        f"{summary['complete_year_2025']}"
    )
    print(
        f"Duplicates: {summary['duplicate_timestamps']}, "
        f"Total NaN cells: {summary['total_nan_cells']}"
    )

    return summary


if __name__ == "__main__":
    integrate_master()
