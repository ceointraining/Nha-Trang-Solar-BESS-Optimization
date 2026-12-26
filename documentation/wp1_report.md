# WP1 Report — Data Engineering & Quality Assurance

**Project:** `NhaTrang-Solar-BESS-Optimization` | **Date:** 2026-12-19 | **Scope:** WP1 only (WP2 not started; Day 1 docs and `config/config.yaml` preserved).

## 1. Data Provenance & Retrieval

- **API:** NASA POWER Hourly `v2.10.6` (`community=RE`, sources: `MERRA2`, `SYN1DEG`, `POWER`).
- **Endpoint:** `https://power.larc.nasa.gov/api/temporal/hourly/point`
- **Coordinates:** Query `12.2388° N, 109.1967° E`; returned grid `[109.197, 12.239, 52.16 m]`.
- **Window:** Buffered UTC `20241230`–`20260102` (`±2` d) → **8,856** rows/variable, HTTP `200`, retrieved `2026-12-19T05:09:42Z`.
- **Raw files:** `data/raw/nasa_power_nhatrang_2025_raw.json` (`813,429` B, SHA-256 `e89b7030c3e1...`) + `nasa_power_nhatrang_2025_metadata.json`.
- **Fill value:** `-999.0`. All 5 variables are natively hourly:

| NASA Parameter | Column | API Unit | Note |
|---|---|---|---|
| `ALLSKY_SFC_SW_DWN` | `ghi` | `Wh/m^2` | 1-h irradiation (= 1-h avg `W/m²`) |
| `ALLSKY_SFC_SW_DNI` | `dni` | `Wh/m^2` | 1-h irradiation (= 1-h avg `W/m²`) |
| `ALLSKY_SFC_SW_DIFF` | `dhi` | `Wh/m^2` | 1-h irradiation (= 1-h avg `W/m²`) |
| `T2M` | `temp_air` | `C` | Air temp at 2 m |
| `WS10M` | `wind_speed` | `m/s` | Wind speed at 10 m |

## 2. Timestamp Convention & Timezone

- Header confirms `time_standard = "UTC"`. Raw keys preserved in `timestamp_utc` (`2024-12-31T17:00:00Z`–`2025-12-31T16:00:00Z`).
- Converted to `Asia/Ho_Chi_Minh` (`UTC+07:00`, no DST) and trimmed to `2025-01-01 00:00:00+07:00`–`2025-12-31 23:00:00+07:00` (**8,760** unique 1-h rows; 0 gaps/duplicates).
- **Empirical closure check (`GHI` vs `DNI·cos θ_z + DHI`, `θ_z < 80°`):**

| Offset | MAE | RMSE | MBE | Night `GHI>0` (`elev<-2°`) |
|---|---|---|---|---|
| `hour_ending (-30 m)` | 68.37 | 87.92 | 30.87 | 392 |
| `instant (0 m)` | 54.46 | 73.98 | 25.91 | 270 |
| **`hour_beginning (+30 m)`** | **46.51** | **67.65** | **23.90** | **37** |

The `+30 m` midpoint wins decisively, verifying **hour-beginning** timestamps. All 37 `elev<-2°` rows (`max GHI=4.80 Wh/m²`, `elev` `-3.37°` to `-2.00°`) are dawn/dusk boundary hours (`05:00`, `17:00`). Deep night (`elev<-5°`) is identically `0.0`.

## 3. Weather QA (`weather_nhatrang_2025.csv`)

**0** fill (`-999.0`), **0** `NaN`, **0** negative, **0** extreme outliers (`GHI/DNI>1361`, `DHI>1000`, `T2M` outside `[12,42]`, `WS10M>35`). No interpolation applied.

| Variable | Annual (kWh/m²) | Daily Mean | Min | Mean | Max |
|---|---|---|---|---|---|
| `ghi` | 1,771.54 | 4.854 | 0.00 | 202.23 | 1,015.25 |
| `dni` | 1,180.52 | 3.234 | 0.00 | 134.76 | 934.04 |
| `dhi` | 732.02 | 2.005 | 0.00 | 83.56 | 563.92 |
| `temp_air` (°C) | — | — | 20.80 | 26.68 | 30.93 |
| `wind_speed` (m/s) | — | — | 0.10 | 5.32 | 15.02 |

## 4. Synthetic Load Model (`hotel_load_2025.csv`)

**ALL load series are `SYNTHETIC_NOT_MEASURED`.** Assumptions live separately in `config/wp1_load_assumptions.yaml` (`PROVISIONAL_WP1`) so Day 1 `config/config.yaml` stays unchanged. Fully **deterministic** (`random_seed: null`), `Δt=1.0 h` (`kW ≡ kWh/h`).

- **Day 1 literature conflict:** `methodology.md` lists both `100–140 kWh/m²/yr` (`220–308 MWh/yr` @ `2,200 m²`) and `7,500–9,000 kWh/room/yr` (`375–450 MWh/yr` @ `50 rooms`). Non-overlapping due to compact `44 m²/room`. Scenarios span both bands.

| Scenario | Annual (kWh/yr) | EUI (kWh/m²) | kWh/room | Avg (kW) | Peak (kW) | Min (kW) | LF |
|---|---|---|---|---|---|---|---|
| Low | 265,646.7 | 120.75 | 5,312.9 | 30.33 | 56.04 | 11.06 | 0.541 |
| **Base** | **331,530.8** | **150.70** | **6,630.6** | **37.85** | **72.10** | **13.09** | **0.525** |
| High | 404,866.3 | 184.03 | 8,097.3 | 46.22 | 87.33 | 15.44 | 0.529 |

Base peak: **`2025-06-07 18:00:00+07:00`** (Sat peak-season evening, inside EVN peak `17:30–22:30 ICT`).

| Base Component | Annual (kWh/yr) | Share (%) | Peak (kW) | Key Driver (`PROVISIONAL_WP1`) |
|---|---|---|---|---|
| HVAC / Cooling | 159,608.1 | 48.14 | 42.08 | `CDH (T_bal=20 °C)` × occ. |
| Guest Rooms | 36,413.5 | 10.98 | 8.65 | Minibars + occ. plug diversity |
| Lighting | 33,987.2 | 10.25 | 6.86 | 7.0 kW LED + diurnal curve |
| Kitchen & Refrig. | 33,975.9 | 10.25 | 7.44 | 1.8 kW base + meal peaks |
| Pumps / Elev. / Aux. | 23,127.2 | 6.98 | 3.93 | 1.3 kW base + movement |
| Common Areas | 18,459.5 | 5.57 | 2.80 | 1.1 kW IT base + office hrs |
| Electric DHW | 17,323.5 | 5.23 | 6.23 | AM/PM shower peaks |
| Laundry | 8,635.9 | 2.60 | 4.32 | 08:00–16:00 turnover |

Diagnostics: reconciliation error `0.0 kW`; night/day ratio `0.507` (`22.65`/`44.66 kW`); evening (`18–21 h`) `46.50 kW`; `r(HVAC,T2M)=0.817`, `r(total,T2M)=0.633`, `r(HVAC,occ)=0.477`.

## 5. Dictionary, Artifacts & Verification

- **Updated:** `data/data_dictionary.md` (added `timestamp_utc`, `occupancy_base_frac`, 8 components, and `master_nhatrang_2025.csv` `8,760×23` schema).
- **Outputs:** `data/processed/*.csv`, `results/tables/wp1_*_summary.json`, `results/charts/wp1_01..04_*.png`.
- **Execution:** All 5 scripts exit `0`.
- **Tests:** `pytest tests/test_wp1_pipeline.py -v` → **6/6 PASSED**.
- **Plausibility:** `+30 m` closure minimum, deep-night zeros, `48.1%` HVAC, `LF=0.525`, summer-PM HVAC >2× winter-AM HVAC.
- **Independent audit:** Raw JSON spot checks (`2024123117`, `2025060711`, `2025123116`) and independent annual GHI sum match `master_nhatrang_2025.csv` within `<1e-6`.

## 6. Limitations & Reproduction

- Coarse NASA grid (`SYN1DEG`/`MERRA2`, `52.16 m`) smooths coastal clouds/temps (`20.8–30.9 °C`).
- `PROVISIONAL_WP1` load assumptions drive kWh, peak, and HVAC share (no meter data). Positive closure MBE (`+23.9 Wh/m²`) warrants WP2 transposition check.
- **Reproduce (repo root):** run `wp1_fetch_weather.py` (cached), `wp1_process_weather.py`, `wp1_load_model.py`, `wp1_integrate_master.py`, `wp1_visualizations.py` via `.\.venv\Scripts\python.exe src\...`, then `.\.venv\Scripts\pytest.exe tests\test_wp1_pipeline.py -v`.

## 7. Acceptance Criteria

| Criterion | Status | Evidence |
|---|---|---|
| Day 1 preservation | PASS | Docs & `config/config.yaml` unchanged |
| Weather acquisition | PASS | 5/5 hourly NASA POWER vars (`v2.10.6`) |
| Raw preservation | PASS | Bytes + SHA-256 sidecar verified |
| Weather QA | PASS | 0 missing/fill/neg/extreme; twilight ok |
| Timestamp integrity | PASS | 8,760 ICT 1-h; UTC+7 exact; `+30 m` ok |
| Synthetic demand model | PASS | Deterministic 8-group, 3 scenarios |
| Load assumptions | PARTIAL | Isolated `PROVISIONAL_WP1`; awaits sign-off |
| Unit consistency | PASS | `Wh/m²` vs `W/m²`, `kW` vs `kWh` explicit |
| Dataset integration | PASS | Master `8,760×23`, 0 NaNs, exact merge |
| Automated testing | PASS | 6/6 `pytest` passed |
| Independent verification | PASS | Raw spot & annual GHI sum `<1e-6` |
| Documentation | PASS | Data dict updated; report <1,200 words |
| **WP2 readiness** | **PASS** | Ready; keep load flagged provisional |
