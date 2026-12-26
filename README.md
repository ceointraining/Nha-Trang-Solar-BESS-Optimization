# Nha Trang Solar & BESS Optimization

*A techno-economic study of rooftop solar PV and battery storage for a hypothetical coastal hotel in Nha Trang, Vietnam.*

**8,760 hours of simulation · 48 system configurations · 2025 NASA POWER data · 2027–2036 financial assessment**

---

## Why I Built This Project:

Living in Nha Trang, a coastal city with year-round sunshine, I noticed many hotels used solar panels, while battery storage was less common. I initially assumed that adding a battery automatically makes a solar energy system better. To test this, I simulated a hotel's hourly power demand and tested different solar & battery setups under Vietnam's commercial electricity rates.

**Research Question:** Under what conditions does adding battery storage improve the economic benefit of a rooftop solar system?

---

## The Main Finding:

**A larger battery did not create more economic value.**

I examined 48 PV and battery configurations for a hypothetical 50-room, 3-star coastal hotel in Nha Trang.

![Ten-year net present value heatmap across PV and BESS configurations](results/charts/wp4_npv_heatmap.png)

<sub>**Figure 1.** Ten-year net present value (NPV) across the tested PV and BESS capacity combinations. The PV-only configuration produced the highest NPV in the base case.</sub>

| **48** | **14.1%** |
|:---:|:---:|
| PV & BESS configurations evaluated | Share of annual hotel electricity demand met by PV at maximum tested capacity |
| **100%** | **+15.01M VND (~$577.31)** |
| Solar self-consumption ratio (SCR) | 10-year NPV of the best tested base-case configuration |

### What the model revealed:

- **No surplus solar energy to store:** Even at maximum PV capacity, the hotel used all 46,877 kWh of solar power directly as it was generated (100% self-consumption), leaving no excess energy to charge a battery.
- **No benefit from adding a battery in the base case:** Because there was no extra solar energy to store, increasing battery size from 0 to 100 kWh resulted in zero battery activity.
- **Grid charging helped, but didn't make it profitable:** Charging the battery from the grid during off-peak hours improved the 100 kWh system's 10-year NPV from -1,031M VND (-$39,654) to -768M VND (-$29,538), yet the investment still lost money.

**Important scope and currency note:** This is a simulation using synthetic hotel demand, 2025 NASA POWER weather data, and stated engineering assumptions, not an audit of an operating building. Costs were modeled in VND to match Vietnam's electricity tariffs, with USD equivalents shown at 1 USD = 26,000 VND.

---

## 1. System Overview

The reference system represents a hypothetical three-star coastal hotel.

| Parameter | Model specification |
|---|---|
| Location | Nha Trang (Khanh Hoa), Vietnam |
| Building | 50 rooms, 7 floors |
| Estimated gross floor area | 2,200 m² |
| Annual modeled electricity demand | 331,530.8 kWh |
| Peak modeled demand | 72.10 kW |
| PV capacity range | 0–33.64 kWp |
| BESS capacity range | 0–100 kWh |
| Battery technology assumption | Generic lithium iron phosphate (LFP) |
| State-of-charge limits | 20–90% |
| Round-trip efficiency | 90% |
| Weather input | 2025 NASA POWER hourly data |
| Financial assessment | 2027–2036 |
| Discount rate | 8% |

*Note: The financial period is a projected 10-year evaluation horizon. The 2025 weather dataset serves as a reference weather year, not a forecast of weather conditions during 2027–2036.*

---

## 2. Modeling Pipeline

The model contains four work packages, progressing from resource and demand modeling to system simulation and financial evaluation.

### WP1: Demand & Weather Modeling

Modeled a full-year hourly electricity load profile (8,760 hours) and processed NASA POWER data for Nha Trang.

- Annual modeled demand: 331,530.8 kWh.
- Peak modeled demand: 72.10 kW.
- Weather inputs: 2025 hourly solar and meteorological data.

![Nha Trang weather resource overview](results/charts/wp1_01_weather_overview.png)

<sub>Figure 2. Weather-resource overview used as input to the solar PV model.</sub>

![Synthetic hotel daily electricity demand profile](results/charts/wp1_02_daily_load_profile.png)

<sub>Figure 3. Modeled daily electricity-demand profile for the reference hotel.</sub>

### WP2: Solar PV Yield Modeling

Simulated a 1 kWp reference PV system to estimate annual AC energy yield using local weather data and realistic system losses.

| Parameter | Value |
|---|---:|
| Reference PV capacity | 1 kWp |
| Module tilt | 12° |
| Azimuth | 180° (facing South) |
| Aggregate DC loss allowance | 10% |
| Annual AC energy yield | 1,393.49 kWh/kWp |

![Monthly solar resource and PV generation](results/charts/wp2_01_monthly_resource_generation.png)

<sub>Figure 4. Monthly solar resource and modeled PV generation.</sub>

### WP3: Hourly PV & BESS Simulation

Evaluated 48 PV and BESS configurations using an hourly energy-balance model and rule-based battery dispatch.

**Tested design space:**

- PV: 0, 5, 10, 15, 20, 25, 30, and 33.64 kWp.
- BESS: 0, 20, 40, 60, 80, and 100 kWh.
- Generic LFP battery assumptions.
- State of charge: 20–90%.
- Round-trip efficiency: 90%.

**At the maximum tested PV capacity:**

| Energy metric | Annual result |
|---|---:|
| PV generation | 46,876.91 kWh |
| Direct PV consumption | 46,876.91 kWh |
| Solar self-consumption ratio | 100% |
| Share of annual demand met by PV | ~14.1% |
| Grid electricity consumption | 284,653.89 kWh |
| PV curtailment | 0 kWh |
| Battery energy shifted in base case | 0 kWh |

*Note: 100% self-consumption does not mean the hotel runs entirely on solar. The hotel uses all of its generated solar energy on-site, which covers about 14.1% of its annual electricity demand.*

![PV and BESS performance heatmap](results/charts/wp3_pv_bess_performance_heatmap.png)

<sub>Figure 5. System performance across the tested PV and BESS capacities.</sub>

![Representative hourly PV generation, hotel demand, and battery dispatch](results/charts/wp3_hourly_dispatch_sample.png)

<sub>Figure 6. Representative hourly dispatch showing the relationship between PV generation and building demand.</sub>

### WP4: Techno-Economic Evaluation

Evaluated the 10-year financial performance of the tested configurations using hourly electricity tariffs and discounted cash-flow analysis.

**The model contained:**

- PV and BESS capital expenditure (CAPEX).
- Operation and maintenance (O&M) costs.
- PV degradation.
- Hourly electricity tariffs.
- Discounted cash flows.
- Net present value (NPV), internal rate of return (IRR), and payback periods.

**Best tested base-case configuration: 33.64 kWp PV + 0 kWh BESS**

| Financial metric | Result |
|---|---:|
| Year 1 electricity cost savings | 92.29M VND |
| Initial CAPEX | 538.24M VND |
| 10-year NPV | +15.01M VND |
| IRR | 8.62% |
| Simple payback period | 6.49 years |
| Discounted payback period | 9.60 years |

The resulting NPV is positive but modest compared to the initial investment. The modeled IRR is only slightly above the 8% discount rate.

![Annual electricity cost comparison](results/charts/wp4_annual_electricity_cost.png)

<sub>Figure 7. Modeled annual electricity costs under the evaluated system configurations.</sub>

![Cumulative discounted cash flow over the financial assessment period](results/charts/wp4_cumulative_cash_flow.png)

<sub>Figure 8. Cumulative cash-flow comparison over the 10-year assessment period.</sub>

![NPV sensitivity analysis](results/charts/wp4_sensitivity_npv.png)

<sub>Figure 9. Sensitivity of modeled NPV to changes in key financial assumptions.</sub>

---

## 3. Testing an Alternative Battery Operating Strategy

In the base case, the battery is only charged from excess solar power. I wanted to see whether a different operating strategy could be profitable, so I modeled an alternative scenario that charges the battery from the grid during off-peak hours.

The table below uses the 33.64 kWp PV and 100 kWh BESS configuration for both battery cases.

| Metric | PV-only base case | 100 kWh BESS: base case | 100 kWh BESS: TOU grid charging |
|---|---:|---:|---:|
| PV capacity | 33.64 kWp | 33.64 kWp | 33.64 kWp |
| BESS capacity | 0 kWh | 100 kWh | 100 kWh |
| Initial CAPEX | 538.24M VND | 1,488.24M VND | 1,488.24M VND |
| Battery discharge | 0 kWh/yr | 0 kWh/yr | 20,786 kWh/yr |
| Equivalent full cycles | - | 0 | 296.9 cycles/yr |
| 10-year NPV | +15.01M VND | -1,030.60M VND | -767.51M VND |

The 100 kWh TOU scenario charged 23,095 kWh from the grid during off-peak periods and discharged 20,786 kWh. The alternative strategy improved modeled NPV by approximately 263.09M VND.

However, its NPV remained negative. Under the selected tariff (CAPEX) and operating assumptions, the project still lost money because tariff savings could not cover the battery's capital cost.

![Base-case and TOU grid-charging battery comparison](results/charts/wp4_tou_arbitrage_comparison.png)

<sub>Figure 10. Comparison of modeled battery operation and economic outcomes under alternative dispatch strategies.</sub>

---

## 4. Model Validation

I used automated validation scripts to check model consistency and accounting across the work packages.

| Work package | Internal validation result |
|---|---:|
| WP2: PV model | 24/24 checks passed |
| WP3: Integrated energy model | 39/39 checks passed |
| WP4: Economic model | 19/19 checks passed |

The representative WP3 hourly energy-balance check had a residual of approximately 1.42 × 10⁻¹⁴ kWh. These checks verify internal math, energy conservation, and code accuracy, rather than real-world accuracy. The hourly review covered representative outputs, not every hour across all 48 configurations.

---

## 5. Key Limitations

- **Simulated demand profile:** Actual hotel electricity bills and load data were unavailable, so hourly demand was modeled from building characteristics and load patterns.
- **Single-year weather input:** The model uses 2025 NASA POWER data as a representative baseline.
- **Simplified PV site design:** Roof capacity is estimated but detailed roof surveys, structures, and 3D shading analysis are outside the scope.
- **Simplified battery model:** Generic LFP parameters are used instead of a detailed electrochemical, thermal, and degradation model.
- **Estimated financial inputs:** CAPEX, O&M, tariff, and other financial parameters are modeling assumptions rather than confirmed supplier data or investment terms.
- **Fixed design space:** Conclusions apply to the 48 tested PV and BESS size setups and rule-based dispatch strategies, not every possible system design.

The reported financial results should be interpreted as scenario-based estimates, not guaranteed investment returns.

---

## 6. Repository Structure & Reproducibility

The project separates configuration, implementation, documentation, and outputs to support traceability and reproducibility.

```text
NhaTrang-Solar-BESS-Optimization/
│
├── config/
│   └── config.yaml
│
├── data/
│   ├── raw/
│   └── processed/
│
├── documentation/
│   ├── assumptions.md
│   ├── methodology.md
│   ├── research_design.md
│   ├── limitations.md
│   ├── research_log.md
│   ├── wp1_report.md
│   ├── wp2_report.md
│   ├── wp3_report.md
│   └── wp4_report.md
│
├── results/
│   ├── charts/
│   └── tables/
│
├── src/
│   ├── wp1_*.py
│   ├── wp2_*.py
│   ├── wp3_*.py
│   └── wp4_*.py
│
└── requirements.txt
```

### Main implementation scripts (src/)

- `wp1_fetch_weather.py` - retrieves weather inputs.
- `wp1_process_weather.py` - processes weather data.
- `wp1_load_model.py` - generates the synthetic hotel load profile.
- `wp1_integrate_master.py` - integrates WP1 model inputs.
- `wp2_pv_model.py` - simulates PV energy yield.
- `wp3_integrated_model.py` - performs hourly PV–BESS simulations.
- `wp4_economic_model.py` - evaluates 10-year financial performance.

### Validation scripts (src/)

- `wp2_validate_pv.py`
- `wp3_validate_integrated.py`
- `wp4_validate_economic.py`

The configuration file includes all model parameters, and work package reports document the methodology, assumptions, validation, and limitations. Generated charts and tables are stored separately from the source code.

---

## Core Reflection

This project started with a simple question about adding batteries to rooftop solar. Afterwards, I realized a principle in engineering: technology creates value only when it solves an actual constraint.

When daytime hotel demand already absorbs all generated solar power, adding storage does not automatically improve the energy balance. And when grid charging boosts battery utilization yet the project remains unprofitable, technical performance alone is not enough.

Ultimately, the goal was not simply to maximize installed capacity, but to understand when an added technology creates measurable value, and when it does not.

**Project note:** I came up with the research question, defined the techno-economic model and assumptions, verified all simulation results, and wrote this README file independently. AI tools were used as a co-working assistant for Python implementation and for formatting the detailed work-package reports from VS Code.