# Data Dictionary

**Last updated:** 2026-12-19 (Day 1 — placeholder schema ready for Day 2 retrieval)

All processed time-series datasets in `data/processed/` will share an identical hourly timestamp index in **`Asia/Ho_Chi_Minh` (UTC+07:00)**.

## Planned Weather Columns (`data/processed/weather_nhatrang_<year>.csv`)

| Column Name | NASA POWER Source | Physical Meaning | Expected Unit | Notes |
|---|---|---|---|---|
| `timestamp` | API time key (UTC → UTC+7) | Local civil time | ISO-8601 (`+07:00`) | Verify hour-beginning vs. hour-ending on Day 2 |
| `ghi` | `ALLSKY_SFC_SW_DWN` | Global horizontal irradiance | `W/m²` *(confirm from API header)* | Hourly average irradiance |
| `dni` | `ALLSKY_SFC_SW_DNI` | Direct normal irradiance | `W/m²` *(confirm from API header)* | Used for POA transposition |
| `dhi` | `ALLSKY_SFC_SW_DIFF` | Diffuse horizontal irradiance | `W/m²` *(confirm from API header)* | Used for POA transposition |
| `temp_air` | `T2M` | Air temperature at 2 m height | `°C` | Used for PV thermal modeling |
| `wind_speed` | `WS10M` | Wind speed at 10 m height | `m/s` | Optional input to module-temperature model |

*(Exact units, missing-value flags, and spatial grid metadata will be copied verbatim from the NASA POWER API response header on Day 2.)*
