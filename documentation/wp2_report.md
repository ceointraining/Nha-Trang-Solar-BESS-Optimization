
# WP2 Report — Solar PV Generation Modeling (Normalized 1 kWp DC)

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Status:** Completed — `PROVISIONAL_WP2` engineering assumptions  
**Input Dataset:** `data/processed/master_nhatrang_2025.csv` (WP1, unmodified)  
**Primary Output:** `data/processed/pv_generation_2025.csv` (8,760 hourly records)  
**Reference System:** 1.0 kWp DC

---

## 1. Objective and Data Provenance

WP2 develops a reproducible hourly solar photovoltaic (PV) generation model for a normalized 1 kWp DC reference system in Nha Trang, Vietnam (`12.2388° N, 109.1967° E`, elevation `52.16 m`, timezone `Asia/Ho_Chi_Minh`).

The normalized reference profile provides a consistent basis for subsequent PV and battery energy storage system (BESS) analysis. It is a modeled reference system, not a representation of an installed or commissioned PV array.

### Data provenance

- **Weather data:** Hourly gridded weather and solar resource data from NASA POWER (`v2.10.6`; sources reported as `MERRA2`, `SYN1DEG`, and `POWER`) for calendar year 2025. These are not onsite weather-station measurements.
- **Hotel electricity demand:** The WP1 master dataset contains a synthetic load profile for a hypothetical 50-room hotel. It is not measured, metered, or observed hotel consumption. WP2 preserves the WP1 dataset without modifying its load data.
- **PV generation:** All PV output values are modeled estimates derived from the weather inputs and the provisional engineering assumptions documented below. They are not measured PV production.

Location, target year, timezone, and selected shared PV parameters are obtained from `config/config.yaml`. PV-specific modeling assumptions are maintained in `config/wp2_pv_assumptions.yaml`.
The 2025 weather dataset is used as a historical reference-year proxy for the prospective 2027–2036 project analysis. It is not a weather forecast or a representation of future-year conditions.

---

## 2. Methodology and Engineering Assumptions

### 2.1 Solar position

Solar position is calculated using `pvlib.solarposition.get_solarposition` with the `nrel_numpy` method.

WP1 timestamps follow an hour-beginning convention. Solar position is therefore evaluated at the midpoint of each hourly interval by adding 30 minutes to the original timestamp.

The original WP1 timestamps are preserved in the WP2 output for exact dataset alignment.

### 2.2 Irradiance transposition

NASA POWER hourly irradiation values in Wh/m² per one-hour interval are converted to interval-average irradiance in W/m².

Plane-of-array (POA) irradiance is calculated using the Hay-Davies anisotropic sky-diffuse transposition model through `pvlib.irradiance.get_total_irradiance`. Spencer extraterrestrial DNI is calculated using `pvlib.irradiance.get_extra_radiation`.

The provisional surface assumptions are:

| Parameter | Value |
|---|---:|
| Surface tilt | 12.0° |
| Surface azimuth | 180.0° |
| Ground albedo | 0.25 |
| Transposition model | Hay-Davies |

Azimuth follows the pvlib convention: 0° = North, 90° = East, 180° = South, and 270° = West.

The selected tilt, azimuth, and albedo are engineering assumptions, not surveyed rooftop geometry or measured surface properties.

### 2.3 Module temperature

Module temperature is modeled using the Faiman temperature model:

- `u0 = 25.0 W/m²/°C`
- `u1 = 6.84 W·s/m³/°C`

NASA POWER `WS10M` represents gridded wind speed at 10 m. It is used directly without a vertical wind-shear adjustment to module height. This is a known modeling simplification.

### 2.4 DC power and system losses

Gross DC output is modeled using `pvlib.pvsystem.pvwatts_dc` with:

- Reference DC capacity: `1,000 W`
- Reference cell temperature: `25.0 °C`
- Temperature coefficient: `-0.0029 /°C`

A combined provisional DC loss factor of 10% is applied once to gross DC output. It represents an aggregate, provisional allowance for non-temperature DC-side losses. It is not a component-by-component loss model, and the 10% value has not been independently measured or calibrated for the site.

The loss factor is not an independently measured or site-calibrated value.

The model distinguishes:

1. **Gross DC power:** PVWatts DC output before the combined DC loss factor.
2. **DC losses:** The modeled reduction associated with the 10% loss factor.
3. **Net DC power:** Gross DC power after the modeled DC losses.

### 2.5 AC conversion and inverter limit

AC output is modeled using `pvlib.inverter.pvwatts`.

| Parameter | Value |
|---|---:|
| DC/AC ratio | 1.15 |
| Nominal inverter efficiency | 0.96 |
| Reference inverter efficiency | 0.9637 |
| Reference DC capacity | 1.0 kWp |
| Inverter AC limit | 0.869565 kW |

The inverter AC limit is calculated from the reference DC capacity and DC/AC ratio:

`1.0 kWp / 1.15 = 0.869565 kW`

Small negative standby tare values returned by the inverter model at zero DC input are clamped to zero for gross PV generation accounting.

Hourly AC energy is calculated as:

`pv_energy_kwh = pv_ac_kw × interval_hours`

For the current dataset, each interval is one hour.

---

## 3. Summary Results — 2025, Normalized 1 kWp DC

### 3.1 Annual performance

| Metric | Result |
|---|---:|
| Dataset coverage | 8,760 hourly records |
| Annual POA irradiation | 1,689.17 kWh/m² |
| Annual gross DC energy | 1,619.91 kWh |
| Annual modeled DC losses | 161.99 kWh |
| Annual net DC energy | 1,457.92 kWh |
| Annual AC energy | 1,393.49 kWh |
| Gross DC specific yield | 1,619.91 kWh/kWp |
| Net DC specific yield | 1,457.92 kWh/kWp |
| AC specific yield | 1,393.49 kWh/kWp |
| Peak gross DC power | 1.2788 kW |
| Peak net DC power | 1.1509 kW |
| Peak AC power | 0.8696 kW |
| Inverter AC limit | 0.869565 kW |
| Estimated AC-cap intervals | 16 |
| Module temperature range | 20.8–68.3 °C |
| Maximum module temperature rise above air | 40.6 °C |

The annual gross DC energy, DC losses, and net DC energy are separate quantities. The net DC energy is the gross DC energy after the modeled 10% DC loss factor.

### 3.2 Estimated AC-cap intervals

The current validator and visualization use the following diagnostic definition:

- AC output is at or above the inverter AC limit minus `2.0e-6 kW`.
- Net DC input is greater than zero.

In other words:

`pv_ac_kw >= inverter_ac_limit_kw - 2.0e-6`

and

`pv_dc_kw > 0`

Under this definition, the model identifies **16 estimated AC-cap intervals** in 2025. Each record represents one hourly interval.

These are diagnostic intervals in which modeled AC output is effectively at the configured inverter limit. They should not be interpreted as a measured duration or as a separately quantified energy-loss estimate.

The monthly aggregation also sums to 16 intervals, consistent with the annual diagnostic count.

### 3.3 Monthly generation pattern

April is the highest modeled AC-generation month:

- April AC energy: approximately `142.542 kWh`
- April AC specific yield: approximately `142.542 kWh/kWp`

November is the lowest modeled AC-generation month in the current output.

Monthly POA irradiation and monthly AC specific yield are presented separately in `wp2_01_monthly_resource_generation.png` to avoid combining quantities with different units on one axis.

The seasonal daily-profile chart groups January–August and September–December as approximate analytical groupings. These groupings are descriptive choices for comparing modeled hourly profiles, not a formal climatological classification.

---

## 4. Validation and QA Diagnostics

The current WP2 validator, `src/wp2_validate_pv.py`, completed **24 of 24 configured checks**, with no failed checks.

**QA status: PASS**

The checks cover:

- Required output columns and expected hourly record count.
- Complete target-year calendar coverage.
- Timestamp uniqueness, chronological order, timezone consistency, and WP1/WP2 alignment.
- Hourly interval duration.
- Finite numeric values.
- Alignment of weather inputs with WP1.
- Preservation of synthetic-load provenance.
- Non-negative irradiance, wind, and PV power outputs.
- Solar-angle ranges.
- POA component reconciliation.
- Effective irradiance consistency.
- Module-temperature plausibility.
- DC loss and DC power reconciliation.
- DC and AC energy reconciliation.
- Inverter AC output limit.
- Independent PVWatts DC and inverter cross-checks.
- Fully nighttime generation checks.

Selected numerical diagnostics include:

| Diagnostic | Result |
|---|---:|
| WP1/WP2 weather input maximum difference | 0.00000000 |
| Maximum POA component reconciliation error | 0.0001 W/m² |
| Maximum DC loss calculation difference | 0.0000005 kW |
| Maximum DC power reconciliation error | 0.0000010 kW |
| Maximum component energy reconciliation error | 0.0000000 kWh |
| Maximum gross-loss-net energy reconciliation error | 0.0000010 kWh |
| Peak modeled AC output | 0.86956500 kW |
| Configured inverter AC limit | 0.86956522 kW |
| Independent PVWatts DC cross-check maximum difference | 0.000000639 kW |
| Independent inverter cross-check maximum difference | 0.000000980 kW |
| Fully nighttime intervals checked | 3,992 |
| Maximum gross DC output in fully nighttime intervals | 0.000000000 kW |
| Maximum AC output in fully nighttime intervals | 0.000000000 kW |

The QA result demonstrates internal consistency against the configured validation criteria. It does **not** establish empirical accuracy against an installed PV system, onsite irradiance measurements, or inverter telemetry.

The QA summary is stored at:

`results/tables/wp2_pv_qa_summary.json`

The numerical model summary is stored at:

`results/tables/wp2_pv_summary.json`

---

## 5. Visualization Outputs

Five analytical charts are generated from the WP2 hourly output.

1. **Monthly Solar Resource and Modeled PV Specific Yield**  
   Shows monthly POA irradiation and monthly modeled AC specific yield in separate panels with separate units.

2. **Approximate Seasonal Grouping of Average Hourly PV AC Generation**  
   Compares the approximate January–August and September–December hourly profiles with the annual mean profile.

3. **PV Inverter Output: Net DC Input vs AC Generation**  
   Shows modeled net DC input against AC output, highlighting estimated AC-cap intervals and the configured inverter AC limit.

4. **Monthly PV Specific Yield and Estimated AC-Cap Intervals**  
   Compares monthly AC specific yield with the number of estimated AC-cap hourly intervals.

5. **First Seven-Day PV Generation Profile in the Peak-Generation Month**  
   Shows the first seven days of April, the highest-generation month in the current model output, using normalized AC specific power and POA irradiance.

All charts are model-derived visualizations. They do not represent onsite measurements.

---

## 6. Limitations and Interpretation

The results should be interpreted in light of the following limitations.

### 6.1 Weather data resolution and representativeness

NASA POWER gridded weather data are not equivalent to onsite rooftop measurements. Gridded and satellite/reanalysis-derived inputs may smooth local cloud transients and microclimatic effects.

### 6.2 Hourly temporal resolution

The model operates at hourly resolution. It cannot fully resolve sub-hourly irradiance ramps, short cloud-enhancement events, or short-duration inverter behavior.

### 6.3 Provisional engineering assumptions

Surface tilt, azimuth, albedo, Faiman coefficients, DC loss factor, and inverter efficiency parameters are provisional assumptions. They are not based on a selected physical module or inverter datasheet, onsite commissioning data, or a measured rooftop installation.

### 6.4 Wind-speed height mismatch

NASA POWER `WS10M` is a 10 m wind-speed input. Using it directly as a module-temperature model input without a rooftop-height adjustment introduces uncertainty in modeled module cooling.

### 6.5 No empirical PV calibration

The model has passed internal numerical and structural QA checks, but it has not been calibrated or validated against measured PV generation from an operating installation.

### 6.6 Relationship to the synthetic hotel load

The PV model and the WP1 synthetic hotel load are separate modeled datasets. Their combination in later work packages is a scenario analysis, not a reconstruction of an actual hotel's historical electricity bill.

### 6.7 Scope

WP2 establishes the modeled PV generation profile. Battery dispatch, PV-BESS integration, system sizing optimization, and techno-economic evaluation are outside WP2 and are addressed in subsequent work packages.

---

## 7. Generated Artifacts

### Configuration

- `config/config.yaml`
- `config/wp2_pv_assumptions.yaml`

### Source scripts

- `src/wp2_pv_model.py`
- `src/wp2_validate_pv.py`
- `src/wp2_visualizations.py`

### Processed data

- `data/processed/master_nhatrang_2025.csv`
- `data/processed/pv_generation_2025.csv`

### Summary and QA tables

- `results/tables/wp2_pv_qa_summary.json`
- `results/tables/wp2_pv_summary.json`

### Charts

- `results/charts/wp2_01_monthly_resource_generation.png`
- `results/charts/wp2_02_seasonal_daily_profile.png`
- `results/charts/wp2_03_dc_vs_ac_clipping.png`
- `results/charts/wp2_04_monthly_performance_summary.png`
- `results/charts/wp2_05_first_seven_day_peak_month_profile.png`

---

## 8. WP2 Completion Statement

WP2 has produced an hourly, normalized 1 kWp DC PV generation profile for Nha Trang using NASA POWER 2025 weather inputs and documented provisional engineering assumptions.

The model output contains 8,760 hourly records, reports an annual modeled AC specific yield of approximately 1,393.49 kWh/kWp, and passes all 24 configured internal QA checks.

The output is suitable as a documented modeled input for subsequent PV-BESS scenario analysis, subject to the assumptions and limitations stated in this report.

It should not be interpreted as measured PV performance, a site-certified energy yield assessment, or a validated prediction for a specific installed system.
