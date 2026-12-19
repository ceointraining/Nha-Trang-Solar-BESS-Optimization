# Data Dictionary (Post-Audit Baseline)

**Last updated:** 2026-12-19 (Day 1 independent audit — NASA POWER API v2.10.6 metadata verified)

All processed time-series datasets in `data/processed/` will share an identical hourly timestamp index in **`Asia/Ho_Chi_Minh` (`UTC+07:00`)**, **hour-beginning** convention (`YYYY-MM-DD HH:00:00+07:00` represents `[HH:00, HH+1:00)`).

## 1. Weather Dataset (`data/processed/weather_nhatrang_2025.csv` — planned Day 2)

| Column Name | Raw NASA POWER Parameter | Definition | API Unit | Data Type | Expected Physical Range | Time Convention | Missing-Data Rule |
|---|---|---|---|---|---|---|---|
| `timestamp` | API key `YYYYMMDDHH` (`UTC` → `ICT`) | Start of 1-hour interval in local civil time | ISO-8601 (`+07:00`) | `datetime64[ns, Asia/Ho_Chi_Minh]` | `2025-01-01 00:00` to `2025-12-31 23:00` (8,760 rows) | Hour-beginning ICT | Flag any gap; never silently interpolate |
| `ghi` | `ALLSKY_SFC_SW_DWN` | All-sky global horizontal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,361` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `dni` | `ALLSKY_SFC_SW_DNI` | All-sky direct normal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,361` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `dhi` | `ALLSKY_SFC_SW_DIFF` | All-sky diffuse horizontal irradiation (= avg W/m² over 1 h) | `Wh/m^2` | `float64` | `0` to `1,000` *(night = 0)* | 1-h accumulated / avg | Raw fill `-999.0` → `NaN`, log & investigate |
| `temp_air` | `T2M` | Air temperature at 2 m above ground | `C` | `float64` | ~`12` to `42` (coastal Nha Trang plausibility) | Hourly value | Raw fill `-999.0` → `NaN`, log & investigate |
| `wind_speed` | `WS10M` | Wind speed at 10 m above ground | `m/s` | `float64` | `0` to `35` (non-negative) | Hourly value | Raw fill `-999.0` → `NaN`, log & investigate |

**Source metadata verified on 2026-12-19 (`v2.10.6`):**
- Query coordinate: `12.2388° N, 109.1967° E` → Returned grid coordinate: `[109.197, 12.239, 52.16 m]`
- Sources listed in API header: `MERRA2`, `SYN1DEG`, `POWER`
- Raw fill value: `-999.0`
- **Important:** When calling `pvlib.solarposition.get_solarposition(...)`, shift timestamps by **+30 minutes** (interval midpoint) to prevent half-hour sunrise/sunset angle errors!

## 2. Planned Synthetic Load Dataset (`data/processed/hotel_load_2025.csv` — Day 3)

| Column Name | Definition | Unit | Data Type | Notes |
|---|---|---|---|---|
| `timestamp` | Hour-beginning local civil time | ISO-8601 (`+07:00`) | `datetime64[ns, Asia/Ho_Chi_Minh]` | Must match weather index exactly |
| `load_low_kw` | Low-demand scenario total AC load (= kWh/h) | `kW` | `float64` | **SYNTHETIC** — never measured data |
| `load_base_kw` | Base-demand scenario total AC load (= kWh/h) | `kW` | `float64` | **SYNTHETIC** — never measured data |
| `load_high_kw` | High-demand scenario total AC load (= kWh/h) | `kW` | `float64` | **SYNTHETIC** — never measured data |
