# Data Dictionary (Post-Audit Baseline)

**Last updated:** 2026-12-19 (WP1 completed — weather QA, synthetic load model, and master integration)

All processed time-series datasets in `data/processed/` share an identical hourly timestamp index in **`Asia/Ho_Chi_Minh` (`UTC+07:00`)**, **hour-beginning** convention (`YYYY-MM-DD HH:00:00+07:00` represents `[HH:00, HH+1:00)`). Each row represents `Δt = 1.0 h`: irradiance/irradiation in `Wh/m^2` is numerically equal to 1-h average irradiance in `W/m^2`, and demand in `kW` is numerically equal to energy in `kWh` consumed during that hour.

## 1. Weather Dataset (`data/processed/weather_nhatrang_2025.csv`)

| Column Name | Raw NASA POWER Parameter | Definition | API Unit | Data Type | Expected Physical Range | Time Convention | Missing-Data Rule |
|---|---|---|---|---|---|---|---|
| `timestamp` | API key `YYYYMMDDHH` (`UTC` → `ICT`) | Start of 1-hour interval in local civil time | ISO-8601 (`+07:00`) | `datetime64[ns, Asia/Ho_Chi_Minh]` | `2025-01-01 00:00` to `2025-12-31 23:00` (8,760 rows) | Hour-beginning ICT | Flag any gap; never silently interpolate |
| `timestamp_utc` | API key `YYYYMMDDHH` (`UTC`) | Preserved original UTC timestamp | ISO-8601 (`Z`) | `string` | `2024-12-31T17:00:00Z` to `2025-12-31T16:00:00Z` | Hour-beginning UTC | Immutable audit reference |
| `ghi` | `ALLSKY_SFC_SW_DWN` | All-sky global horizontal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,361` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `dni` | `ALLSKY_SFC_SW_DNI` | All-sky direct normal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,361` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `dhi` | `ALLSKY_SFC_SW_DIFF` | All-sky diffuse horizontal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,000` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `temp_air` | `T2M` | Air temperature at 2 m above ground | `C` | `float64` | ~`12` to `42` (coastal Nha Trang plausibility) | Hourly value | Raw fill `-999.0` → `NaN`, log & investigate |
| `wind_speed` | `WS10M` | Wind speed at 10 m above ground | `m/s` | `float64` | `0` to `35` (non-negative) | Hourly value | Raw fill `-999.0` → `NaN`, log & investigate |

**Source metadata verified on 2026-12-19 (`v2.10.6`):**
- Query coordinate: `12.2388° N, 109.1967° E` → Returned grid coordinate: `[109.197, 12.239, 52.16 m]`
- Sources listed in API header: `MERRA2`, `SYN1DEG`, `POWER`
- Raw fill value: `-999.0` (0 occurrences in 2025 ICT window)
- **Important:** When calling `pvlib.solarposition.get_solarposition(...)`, shift timestamps by **+30 minutes** (interval midpoint) to prevent half-hour sunrise/sunset angle errors!

## 2. Synthetic Load Dataset (`data/processed/hotel_load_2025.csv`)

Generated deterministically from `config/wp1_load_assumptions.yaml` (`PROVISIONAL_WP1` assumptions). **ALL load columns are SYNTHETIC — never measured meter data.**

| Column Name | Definition | Unit | Data Type | Notes |
|---|---|---|---|---|
| `timestamp` | Hour-beginning local civil time | ISO-8601 (`+07:00`) | `datetime64[ns, Asia/Ho_Chi_Minh]` | Exact match with weather index |
| `occupancy_base_frac` | Base-scenario hotel room occupancy fraction | `0–1` | `float64` | Deterministic seasonal + Fri/Sat lift |
| `guest_rooms_kw` | Guest-room minibars & plug loads (excl. HVAC/lighting) | `kW` (= kWh/h) | `float64` | Base scenario component 1/8 |
| `hvac_kw` | Cooling demand (`CDH` × occupancy) | `kW` (= kWh/h) | `float64` | Base scenario component 2/8 |
| `lighting_kw` | LED guest, corridor, lobby & exterior lighting | `kW` (= kWh/h) | `float64` | Base scenario component 3/8 |
| `kitchen_ref_kw` | Commercial refrigeration + cooking | `kW` (= kWh/h) | `float64` | Base scenario component 4/8 |
| `laundry_kw` | Daytime in-house linen/towel laundry | `kW` (= kWh/h) | `float64` | Base scenario component 5/8 |
| `water_heating_kw` | Electric domestic hot water (DHW) | `kW` (= kWh/h) | `float64` | Base scenario component 6/8 |
| `common_areas_kw` | Reception, IT/Wi-Fi, back-of-house (excl. HVAC/lighting) | `kW` (= kWh/h) | `float64` | Base scenario component 7/8 |
| `pumps_aux_kw` | Booster pumps, elevators, ventilation & auxiliaries | `kW` (= kWh/h) | `float64` | Base scenario component 8/8 |
| `load_base_kw` | Sum of all 8 base components (`= kWh/h`) | `kW` | `float64` | **SYNTHETIC** — exact sum (`0.0 kW` error) |
| `load_low_kw` | Low-demand scenario total AC load (`= kWh/h`) | `kW` | `float64` | **SYNTHETIC** — lower sensitivity bound |
| `load_high_kw` | High-demand scenario total AC load (`= kWh/h`) | `kW` | `float64` | **SYNTHETIC** — upper sensitivity bound |

## 3. Integrated Master Dataset (`data/processed/master_nhatrang_2025.csv`)

Combines all columns of Sections 1 & 2 (`8,760 × 23`, 0 NaNs, 0 duplicates) plus 5 helper metadata columns:

| Column Name | Definition | Unit / Values | Data Type |
|---|---|---|---|
| `interval_hours` | Step duration confirming `kW ≡ kWh/h` | `1.0` h | `float64` |
| `month` | Local civil month | `1–12` | `int64` |
| `hour_ict` | Hour-beginning ICT hour | `0–23` | `int64` |
| `day_of_week` | ISO weekday (`0`=Mon .. `6`=Sun) | `0–6` | `int64` |
| `is_load_synthetic` | Explicit synthetic-data flag | `True` | `bool` |
