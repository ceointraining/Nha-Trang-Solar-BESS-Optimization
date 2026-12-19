# References & Data Sources

**Last updated:** 2026-12-19 (Day 1)  
*Every numerical input imported into `config/config.yaml` must have a traceable URL, effective/publication date, and retrieval date here.*

---

## 1. Environmental Data (Mandatory)
- **NASA POWER Data Access Viewer** — https://power.larc.nasa.gov/data-access-viewer/  
  *Status:* Bookmarked; raw hourly dataset to be retrieved on Day 2.
- **NASA POWER Hourly Temporal API Documentation** — https://power.larc.nasa.gov/docs/services/api/temporal/hourly/  
  *Key note:* Request `time-standard=UTC` (default is LST) and check exact hour-interval convention.

## 2. Electricity Tariffs & Vietnam Policy
- **Vietnam Electricity (EVN) Official English Portal** — https://en.evn.com.vn/  
  *Status:* **TO VERIFY LIVE** on Day 2 / Day 9 — Tourist Accommodation Establishments Time-of-Use tariff (Low Voltage ≤ 1 kV vs. Medium Voltage > 1 kV), exact ToU hours, effective decision number, and VAT treatment.
- **Vietnam Rooftop Solar Self-Production / Self-Consumption Framework**  
  *Context noted (to cite exact official gazette links in final report):* Decree No. 135/2024/ND-CP → replaced by Decree No. 58/2025/ND-CP → amended by Decree No. 243/2026/ND-CP (zero-export base case is conservative relative to surplus-sale provisions).

## 3. Building Energy Benchmarks (Synthetic Load Model)
- **Cornell Hotel Sustainability Benchmarking (CHSB) / Greenview** — https://greenview.sg/chsb-index/  
  *Status:* To inspect on Day 3 for tropical/mid-size hotel kWh/occupied-room or kWh/m²/yr benchmarks.
- **Hotel Footprints (powered by CHSB)** — https://www.hotelfootprints.org/  
  *Status:* To inspect on Day 3.
- **Cornell eCommons** — https://ecommons.cornell.edu/  
  *Status:* Academic archive for published CHSB indices.

## 4. Equipment Cost Benchmarks & Modeling Libraries
- **NREL Annual Technology Baseline (ATB)** — https://atb.nrel.gov/  
  *Status:* To inspect on Day 3 / Day 9 for commercial PV and BESS CapEx/OpEx ranges.
- **IRENA Power Generation Costs Hub** — https://www.irena.org/Costs  
  *Status:* To inspect for solar PV cost context.
- **pvlib Python Documentation — Irradiance Transposition** — https://pvlib-python.readthedocs.io/en/stable/user_guide/irradiance.html
- **pvlib Python Documentation — `ModelChain`** — https://pvlib-python.readthedocs.io/en/stable/reference/generated/pvlib.modelchain.ModelChain.html

## 5. Equipment Datasheets (To Select)
- **PV Module Datasheet (Tier-1 550–600 W monocrystalline)** — `TBD (Day 4)`
- **Commercial String Inverter Datasheet** — `TBD (Day 4)`
- **Commercial LFP (LiFePO₄) BESS Datasheet** — `TBD (Day 6)`
