"""Phase F: Automated pytest suite and independent numerical checks for WP1."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pvlib
import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_JSON = REPO_ROOT / "data" / "raw" / "nasa_power_nhatrang_2025_raw.json"
META_JSON = REPO_ROOT / "data" / "raw" / "nasa_power_nhatrang_2025_metadata.json"
WEATHER_CSV = REPO_ROOT / "data" / "processed" / "weather_nhatrang_2025.csv"
LOAD_CSV = REPO_ROOT / "data" / "processed" / "hotel_load_2025.csv"
MASTER_CSV = REPO_ROOT / "data" / "processed" / "master_nhatrang_2025.csv"
LOAD_CONFIG = REPO_ROOT / "config" / "wp1_load_assumptions.yaml"

COMPONENTS = [
    "guest_rooms_kw",
    "hvac_kw",
    "lighting_kw",
    "kitchen_ref_kw",
    "laundry_kw",
    "water_heating_kw",
    "common_areas_kw",
    "pumps_aux_kw",
]


@pytest.fixture(scope="module")
def weather_df() -> pd.DataFrame:
    df = pd.read_csv(WEATHER_CSV)
    idx = pd.DatetimeIndex(pd.to_datetime(df["timestamp"]).dt.tz_convert("Asia/Ho_Chi_Minh"))
    df = df.drop(columns=["timestamp"]).set_index(idx)
    df.index.name = "timestamp"
    return df


@pytest.fixture(scope="module")
def load_df() -> pd.DataFrame:
    df = pd.read_csv(LOAD_CSV)
    idx = pd.DatetimeIndex(pd.to_datetime(df["timestamp"]).dt.tz_convert("Asia/Ho_Chi_Minh"))
    df = df.drop(columns=["timestamp"]).set_index(idx)
    df.index.name = "timestamp"
    return df


@pytest.fixture(scope="module")
def master_df() -> pd.DataFrame:
    df = pd.read_csv(MASTER_CSV)
    idx = pd.DatetimeIndex(pd.to_datetime(df["timestamp"]).dt.tz_convert("Asia/Ho_Chi_Minh"))
    df = df.drop(columns=["timestamp"]).set_index(idx)
    df.index.name = "timestamp"
    return df


def test_raw_preservation_and_integrity() -> None:
    assert RAW_JSON.exists() and META_JSON.exists()
    meta = json.loads(META_JSON.read_text(encoding="utf-8"))
    sha = hashlib.sha256(RAW_JSON.read_bytes()).hexdigest()
    assert sha == meta["raw_file_sha256"]
    assert meta["http_status"] == 200
    assert meta["response_header"]["time_standard"] == "UTC"
    assert meta["response_header"]["fill_value"] == -999.0
    for param, unit in [
        ("ALLSKY_SFC_SW_DWN", "Wh/m^2"),
        ("ALLSKY_SFC_SW_DNI", "Wh/m^2"),
        ("ALLSKY_SFC_SW_DIFF", "Wh/m^2"),
        ("T2M", "C"),
        ("WS10M", "m/s"),
    ]:
        assert meta["response_parameters_metadata"][param]["units"] == unit
        assert meta["record_counts_by_parameter"][param] == 8856


def test_weather_timestamp_continuity_and_utc_offset(weather_df: pd.DataFrame) -> None:
    assert len(weather_df) == 8760
    assert weather_df.index.is_unique
    assert weather_df.index.is_monotonic_increasing
    diffs = weather_df.index.to_series().diff().dropna()
    assert (diffs == pd.Timedelta(hours=1)).all()
    assert str(weather_df.index[0]) == "2025-01-01 00:00:00+07:00"
    assert str(weather_df.index[-1]) == "2025-12-31 23:00:00+07:00"

    # Independent check against double conversion / row shift:
    # timestamp_utc + 7 hours MUST equal local ICT wall clock identically.
    utc_ts = pd.DatetimeIndex(pd.to_datetime(weather_df["timestamp_utc"], utc=True))
    assert utc_ts.tz_convert("Asia/Ho_Chi_Minh").equals(weather_df.index)
    # Cross-check spot value directly from untouched raw JSON
    raw = json.loads(RAW_JSON.read_text(encoding="utf-8"))
    for raw_key, ict_str in [
        ("2024123117", "2025-01-01 00:00:00+07:00"),
        ("2025060711", "2025-06-07 18:00:00+07:00"),
        ("2025123116", "2025-12-31 23:00:00+07:00"),
    ]:
        ts = pd.Timestamp(ict_str)
        assert float(weather_df.loc[ts, "ghi"]) == pytest.approx(
            float(raw["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"][raw_key]), abs=1e-9
        )
        assert float(weather_df.loc[ts, "temp_air"]) == pytest.approx(
            float(raw["properties"]["parameter"]["T2M"][raw_key]), abs=1e-9
        )


def test_weather_physical_validity(weather_df: pd.DataFrame) -> None:
    cols = ["ghi", "dni", "dhi", "temp_air", "wind_speed"]
    assert weather_df[cols].isna().sum().sum() == 0
    assert (weather_df[cols] != -999.0).all().all()
    assert (weather_df["ghi"] >= 0).all()
    assert (weather_df["dni"] >= 0).all()
    assert (weather_df["dhi"] >= 0).all()
    assert (weather_df["wind_speed"] >= 0).all()
    assert (weather_df["ghi"] <= 1361.0).all()
    assert (weather_df["dni"] <= 1361.0).all()
    assert (weather_df["dhi"] <= 1000.0).all()
    assert ((weather_df["temp_air"] >= 12.0) & (weather_df["temp_air"] <= 42.0)).all()
    assert (weather_df["wind_speed"] <= 35.0).all()

    # Deep night (< -5 deg elevation at interval midpoint) must be strictly zero
    sp = pvlib.solarposition.get_solarposition(
        weather_df.index + pd.Timedelta(minutes=30), 12.2388, 109.1967
    )
    deep_night = sp["apparent_elevation"].to_numpy() < -5.0
    assert (weather_df["ghi"].to_numpy()[deep_night] == 0.0).all()
    assert (weather_df["dni"].to_numpy()[deep_night] == 0.0).all()
    assert (weather_df["dhi"].to_numpy()[deep_night] == 0.0).all()


def test_load_model_reconciliation_and_ordering(load_df: pd.DataFrame) -> None:
    assert len(load_df) == 8760
    assert load_df.isna().sum().sum() == 0
    for col in COMPONENTS + ["load_low_kw", "load_base_kw", "load_high_kw"]:
        assert (load_df[col] >= 0.0).all()
    assert (load_df["load_low_kw"] < load_df["load_base_kw"]).all()
    assert (load_df["load_base_kw"] < load_df["load_high_kw"]).all()
    # Exact component-to-total reconciliation
    comp_sum = load_df[COMPONENTS].sum(axis=1)
    assert float((comp_sum - load_df["load_base_kw"]).abs().max()) <= 1e-3
    # Reasonable commercial hotel load factor (0.35 - 0.75)
    lf = float(load_df["load_base_kw"].mean() / load_df["load_base_kw"].max())
    assert 0.35 <= lf <= 0.75


def test_load_model_reproducibility(weather_df: pd.DataFrame) -> None:
    import sys

    sys.path.insert(0, str(REPO_ROOT / "src"))
    from wp1_load_model import simulate_scenario

    cfg = yaml.safe_load(LOAD_CONFIG.read_text(encoding="utf-8"))
    run1 = simulate_scenario(weather_df.index, weather_df["temp_air"].to_numpy(), cfg, "base")
    run2 = simulate_scenario(weather_df.index, weather_df["temp_air"].to_numpy(), cfg, "base")
    pd.testing.assert_frame_equal(run1, run2)


def test_master_integration_and_weather_load_alignment(
    weather_df: pd.DataFrame, load_df: pd.DataFrame, master_df: pd.DataFrame
) -> None:
    assert len(master_df) == 8760
    assert master_df.index.equals(weather_df.index)
    assert master_df.index.equals(load_df.index)
    assert master_df.isna().sum().sum() == 0
    assert (master_df["interval_hours"] == 1.0).all()
    assert master_df["is_load_synthetic"].all()

    # Exact column alignment check (no shifted rows during merge)
    np.testing.assert_allclose(master_df["ghi"].to_numpy(), weather_df["ghi"].to_numpy(), rtol=0, atol=1e-12)
    np.testing.assert_allclose(master_df["temp_air"].to_numpy(), weather_df["temp_air"].to_numpy(), rtol=0, atol=1e-12)
    np.testing.assert_allclose(master_df["load_base_kw"].to_numpy(), load_df["load_base_kw"].to_numpy(), rtol=0, atol=1e-12)

    # Independent weather-load physical alignment
    corr_hvac = float(np.corrcoef(master_df["hvac_kw"], master_df["temp_air"])[0, 1])
    assert corr_hvac > 0.70
    summer_pm_hvac = float(
        master_df[(master_df["month"].isin([5, 6, 7])) & (master_df["hour_ict"].isin([14, 15, 16]))]["hvac_kw"].mean()
    )
    winter_am_hvac = float(
        master_df[(master_df["month"].isin([11, 12, 1])) & (master_df["hour_ict"].isin([2, 3, 4]))]["hvac_kw"].mean()
    )
    assert summer_pm_hvac > 2.0 * winter_am_hvac
    # Energy vs power identity check over 1-h intervals
    annual_kwh = float((master_df["load_base_kw"] * master_df["interval_hours"]).sum())
    assert annual_kwh == pytest.approx(float(master_df["load_base_kw"].sum()), abs=1e-6)
    # Independent annual GHI total computed directly from raw JSON (UTC window covering 2025 ICT)
    raw = json.loads(RAW_JSON.read_text(encoding="utf-8"))
    raw_ghi_series = pd.Series(raw["properties"]["parameter"]["ALLSKY_SFC_SW_DWN"], dtype=float)
    raw_idx_ict = pd.to_datetime(raw_ghi_series.index, format="%Y%m%d%H", utc=True).tz_convert("Asia/Ho_Chi_Minh")
    raw_ghi_2025 = raw_ghi_series.set_axis(raw_idx_ict).loc["2025-01-01 00:00+07:00":"2025-12-31 23:00+07:00"]
    assert float(master_df["ghi"].sum()) == pytest.approx(float(raw_ghi_2025.sum()), abs=1e-6)
