# Research Design & Problem Formulation — Day 1

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Author:** Ame  
**Date:** 2026-12-19  
**Status:** Day 1 Baseline (editable as verified data arrives on Days 2–9)

---

## 1. Study Identity & Location

- **Project type:** Independent engineering research & techno-economic modeling (NOT a construction-ready design and NOT a study of any real named hotel).
- **Study location:** Nha Trang, Khánh Hòa Province, Vietnam
- **Representative coordinates (proposed default):** `12.2388° N, 109.1967° E` (central coastal Nha Trang; to be documented alongside NASA POWER's actual grid-cell center on Day 2).
- **Time zone:** `Asia/Ho_Chi_Minh` (`UTC+07:00`, no daylight saving time).
- **Target weather year (preliminary):** `2025` (latest complete calendar year prior to December 2026 — pending completeness verification on Day 2).

---

## 2. Main Research Question & Sub-Questions

### Main Research Question
> *"Under Nha Trang's solar irradiance and temperature conditions, what combination of solar PV capacity (kWp) and battery energy storage capacity (kWh) provides the most economically effective solution for reducing grid electricity costs over a 10-year period for a medium-sized commercial hotel?"*

### Research Sub-Questions
1. How do Nha Trang's hourly solar irradiance and temperature conditions influence solar PV electricity generation?
2. How does the mismatch between PV generation and building electricity demand affect the amount of solar electricity consumed directly?
3. How does battery storage change solar self-consumption, grid electricity imports, and energy self-sufficiency?
4. What relationship exists between PV capacity, battery capacity, and lifecycle electricity costs?
5. Under what assumptions does adding battery storage become economically beneficial?
6. How sensitive are the optimal system configuration and economic conclusions to changes in building demand, electricity tariffs, equipment costs, and technical assumptions?

---

## 3. Building Scenario & Physical Feasibility Check

- **Scenario:** Hypothetical 50-room, mid-size tourist accommodation building (representative 3-star urban/coastal hotel).
- **Preliminary geometry (assumed, for plausibility check):**
  - ~7 floors (ground floor reception/lobby/restaurant + 6 guest floors)
  - Estimated gross floor area: ~2,000 m² *(placeholder assumption — refined on Day 3 alongside CHSB benchmarks)*
  - Estimated total roof area: ~350–400 m²
  - Estimated usable clear roof area for PV (after chillers, water tanks, elevator room, walkways): **~300–350 m²**
- **Preliminary PV capacity sanity check:**
  - Modern commercial rooftop solar needs roughly **5.0–6.0 m² per kWp** (including row spacing and walkways).
  - So `300–350 m²` can physically host roughly **50–70 kWp**, which supports testing the brief's initial **10–60 kWp** range as physically plausible *(we will double-check against exact selected module dimensions on Day 4).*

---

## 4. System Boundary & Architecture (AC-Side Convention)

All energy comparisons happen at a **single common AC-side building bus**. This avoids mixing DC solar power with AC building demand.

```mermaid
flowchart LR
    SUN["Solar Resource\n(NASA POWER: GHI, DNI, DHI, T2M, WS10M)"] --> PV["Solar PV Array\n(DC Output, kW)"]
    PV --> INV["PV Inverter\n(DC→AC Efficiency + Clipping)"]
    INV -->|"E_pv (kWh AC)"| BUS(("Common AC-Side\nBuilding Energy Boundary"))
    GRID["Utility Grid\n(EVN Tourist Accomm. ToU)"] -->|"E_grid (kWh AC)\n(Import Only)"| BUS
    BESS["BESS\n(LiFePO₄, AC-Coupled)\nSOC: 20%–90% | 2-hr C-rate"] -->|"E_dis (kWh AC)"| BUS
    BUS -->|"E_ch (kWh AC)\n(PV Surplus Only)"| BESS
    BUS -->|"E_load (kWh AC)"| HOTEL["50-Room Hotel Load\n(Synthetic Hourly Profile)"]
    BUS -->|"E_curt (kWh AC)"| CURT["Curtailed Surplus Solar\n(Zero Export in Base Case)"]
```

### Base-Case Operating Rules
1. PV generation supplies hotel demand first.
2. Surplus PV charges the battery (up to `P_max_ch` and `SOC_max`).
3. Remaining surplus PV is **curtailed** (`E_export = 0` in the base case).
4. When PV < load, the battery discharges (up to `P_max_dis` and `SOC_min`).
5. The EVN grid supplies any remaining deficit.
6. **Prohibited in base case:** grid export, grid-to-battery charging, simultaneous charging and discharging, and independent arbitrage.

### Hourly Energy Balance Equation (Every Hour `t`)
At the common AC-side boundary (in kWh per 1-hour step):

`E_pv,t + E_grid,t + E_dis,t = E_load,t + E_ch,t + E_curt,t`

*(Battery conversion losses are already reflected inside the battery SOC equation between `E_ch` entering and `E_dis` leaving — never subtracted a second time.)*

### Three Required Comparison Scenarios
| Scenario | PV Installed | BESS Installed | Role |
|---|---|---|---|
| **A — Grid-only** | 0 kWp | 0 kWh | Reference baseline |
| **B — PV-only** | `P_pv > 0` kWp | 0 kWh | Measures pure solar contribution |
| **C — PV + BESS** | `P_pv > 0` kWp | `E_bess > 0` kWh | Measures incremental battery contribution |

---

## 5. Design Variables & Search Ranges

| Variable | Symbol | Unit | Initial Search Range | Notes |
|---|---|---|---|---|
| PV installed DC capacity | `P_pv` | kWp | `10 – 60` (plus `0` baseline) | Coarse step first (e.g., 10 kWp), then refine around optimum |
| Battery nominal energy capacity | `E_bess` | kWh | `0 – 100` | Always includes `0` (PV-only); power rating `P_max = E_bess / 2` kW |

---

## 6. Key Technical & Economic Metrics

| Metric | Plain Meaning | Formula (Annual) |
|---|---|---|
| **Annual PV generation** | Total usable AC solar electricity made | `Σ E_pv,t` (kWh/yr) |
| **Annual grid imports** | Total electricity bought from EVN | `Σ E_grid,t` (kWh/yr) |
| **Annual curtailed energy** | Excess solar wasted (zero-export limit) | `Σ E_curt,t` (kWh/yr) |
| **Solar Self-Consumption Ratio (SCR)** | Share of *solar generated* that stayed on site | `(Σ E_pv,t − Σ E_curt,t) / Σ E_pv,t` |
| **Energy Self-Sufficiency Ratio (SSR)** | Share of *hotel demand* met without the grid | `1 − (Σ E_grid,t / Σ E_load,t)` |
| **Grid Dependency** | Share of *hotel demand* still bought from EVN | `Σ E_grid,t / Σ E_load,t` |
| **Battery Round-Trip Losses** | Energy lost as heat inside battery/PCS | `Σ E_ch,t − Σ E_dis,t` (adjusted for ΔE_stored) |
| **10-Year Net Present Cost (NPC)** | Total discounted 10-yr cost *(minimize!)* | `CAPEX_0 + PV(OPEX) + PV(Replacements) − PV(Residual)` |
| **Net Present Savings (NPS)** | Money saved vs. Grid-only *(> 0 is good!)* | `NPC_grid_only − NPC_system` |
| **Simple / Discounted Payback** | Years to earn back upfront cost | Cumulative savings ≥ CAPEX (reported honestly if > 10 yr) |

> **Remember the difference:**  
> - **SCR** asks: *"Out of the solar I made, how much did I actually use?"*  
> - **SSR** asks: *"Out of the electricity my hotel needed, how much came from my own solar + battery?"*

---

## 7. Major Uncertainties to Watch & Test

1. **Hotel demand level & hourly shape** (biggest driver of self-consumption — tested via Low / Base / High load scenarios).
2. **EVN tourist accommodation tariff & voltage level** (Low Voltage ≤ 1 kV vs. Medium Voltage > 1 kV, plus rate escalations).
3. **Equipment CapEx** (PV VND/kWp and BESS VND/kWh, especially over a 10-year horizon).
4. **Discount rate** (changes how strongly future electricity savings count today).
5. **Battery efficiency & power duration** (round-trip efficiency and 2-hr vs. 4-hr C-rate).
6. **Year-10 PV residual value** (since PV panels last ~25 years, ignoring residual value penalizes PV heavily inside a 10-year window).
7. **Weather-year variability & NASA POWER grid resolution** (coarse satellite/reanalysis grid over coastal Nha Trang).

---

## 8. Day 1 Acceptance Criteria Check
- [x] Research question and 6 sub-questions formalized
- [x] Study location, coordinates, and time zone defined
- [x] Hypothetical 50-room hotel scenario & roof-area check documented
- [x] AC-side system boundary & energy balance equation specified
- [x] Primary design variables, scenarios A/B/C, and metrics defined
- [x] Initial assumptions register (`assumptions.md`) & uncertainties documented
- [ ] Ame confirms or adjusts the 6 proposed defaults in `config/config.yaml`
