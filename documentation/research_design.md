# Research Design & Problem Formulation (Post-Audit Baseline)

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Author:** Ame  
**Date:** 2026-12-19 (revised after Day 1 independent technical audit)  
**Status:** Day 1 Foundation Ready — Pending User Review Before Day 2

---

## 1. Study Identity & Research Question

- **Project type:** Independent engineering research & techno-economic modeling (NOT a construction-ready design and NOT a study of any real named hotel).
- **Central research question:**
  > *"With Nha Trang's solar irradiance and temperature conditions, what combination of PV capacity (kWp) and battery storage capacity (kWh) best reduces grid electricity costs over 10 years for a medium-sized commercial hotel?"*
- **Research sub-questions:**
  1. How do Nha Trang's hourly solar irradiance and temperature conditions influence PV electricity generation?
  2. How does the mismatch between PV generation and hotel electricity demand affect direct solar self-consumption?
  3. How does battery storage change solar self-consumption, grid imports, and energy self-sufficiency?
  4. What relationship exists between PV capacity, battery capacity, and 10-year lifecycle electricity costs?
  5. Under what assumptions (especially Vietnam's evening-only peak tariff under Decision 963/QD-BCT) does battery storage become economically beneficial?
  6. How sensitive are the optimal configuration and conclusions to demand, tariff, equipment cost, discount rate, and technical assumptions?

---

## 2. Geographic Reference Point

- **Location:** Central Nha Trang, Khánh Hòa Province, Vietnam.
- **Representative coordinates (engineering assumption — NOT a real hotel):** `12.2388° N, 109.1967° E`.
- **NASA POWER API returned grid point (verified probe, 2026-12-19):** `12.239° N, 109.197° E`, elevation `52.16 m`.
- **Civil time zone:** `Asia/Ho_Chi_Minh` (`UTC+07:00`, no DST).
- **Weather year:** `2025` (provisional — start/end probes valid; full 8,760-hr completeness check scheduled for Day 2).

---

## 3. Hypothetical Building Scenario & Physical Rooftop Check

- **Building:** Hypothetical 50-room, mid-size 3-star urban/coastal hotel (~7 floors: lobby/common + 6 guest floors; illustrative GFA `~2,200 m²`).
- **Core electricity-using systems (conceptual scope):** HVAC/cooling (dominant load in tropical climate), guest-room plug loads & minibars, kitchen/refrigeration/laundry, vertical transport (elevators), lighting, water heating/pumps.
- **Corrected rooftop area cascade (audit fix — distinguishing gross vs. usable vs. module area):**

| Layer | Calculation / Rationale | Value |
|---|---|---|
| 1. **Gross rooftop area** | `~2,200 m² GFA ÷ 7 floors` | `300–350 m²` (mid: `325 m²`) |
| 2. **Net usable PV layout zone** | Deduct `~40%` for parapets, stair/elevator overrun, HVAC condensers, water tanks | `180–210 m²` (mid: `195 m²`) |
| 3. **Actual module-covered glass area** | Apply `~80%` packing factor for walkways & row spacing | `144–168 m²` (mid: `156 m²`) |
| 4. **Reference Tier-1 module** | 580 W (`2.278 × 1.134 m = 2.583 m²`, ~22.45–22.5% eff.) *(confirm PDF Day 4)* | `2.583 m² / module` |
| 5. **Max physically feasible DC capacity** | `floor(module_area / 2.583) × 0.580 kWp` | **`31.9–37.7 kWp`** (mid: **`34.8 kWp`**; upper generous layout ~`40 kWp`) |
| 6. **Max inverter AC rating** | At tentative `DC/AC = 1.15` | `~30.3 kW AC` (mid) |

> **Audit conclusion:** A `60 kWp` installation needs `~267 m²` of *pure module glass* (`~550–600 m²` gross roof), exceeding a typical 7-story 50-room hotel roof. Base-case optimization should therefore be constrained to **`0–40 kWp`** *(pending user review to adjust the brief's initial `10–60 kWp` range)*, with `45–60 kWp` clearly separated as an **unconstrained/larger-roof sensitivity scenario**.

---

## 4. System Boundary & Scenarios (AC-Side Convention)

All energy flows are evaluated at a **single common AC-side building bus** so DC PV power is never mixed with AC load.

```mermaid
flowchart LR
    SUN["Solar Resource\n(NASA POWER: GHI, DNI, DHI, T2M, WS10M)"] --> PV["Solar PV Array\n(DC Output, kW)"]
    PV --> INV["PV Inverter\n(DC→AC Efficiency + Clipping)"]
    INV -->|"E_pv (kWh AC)"| BUS(("Common AC-Side\nBuilding Energy Boundary"))
    GRID["Utility Grid\n(EVN Tourist Accomm. ToU)"] -->|"E_grid (kWh AC)\n(Import Only)"| BUS
    BESS["BESS\n(AC-Coupled LFP)\nSOC: 20%–90% | 2-hr C-rate"] -->|"E_dis (kWh AC)"| BUS
    BUS -->|"E_ch (kWh AC)\n(PV Surplus Only)"| BESS
    BUS -->|"E_load (kWh AC)"| HOTEL["50-Room Hotel Load\n(Synthetic Hourly Profile)"]
    BUS -->|"E_curt (kWh AC)"| CURT["Curtailed Surplus Solar\n(Zero Export Base Case)"]
```

### Hourly AC-Side Energy Balance (Every Hour `t`)
`E_pv,t + E_grid,t + E_dis,t = E_load,t + E_ch,t + E_curt,t`

### Base-Case Operating Rules & Exclusions
1. PV serves building demand first.
2. Excess PV charges BESS up to `P_max_ch` and `SOC_max`.
3. Remaining excess PV is **curtailed** (`E_export = 0`).
4. When PV < load, BESS discharges up to `P_max_dis` and `SOC_min`.
5. Grid supplies any remaining deficit.
6. **Excluded from base case:** grid export/compensation (noted as future work relative to Decree 58/2025 & 243/2026), grid-to-battery charging, simultaneous charge/discharge, and kW demand-charge shaving (unless verified applicable).

### Three Comparable Scenarios (Identical Load, Tariff, Horizon, & Financial Rules)
| Scenario | PV Capacity | BESS Capacity | Analytical Purpose |
|---|---|---|---|
| **A — Grid-only** | `0 kWp` | `0 kWh` | Reference baseline |
| **B — PV-only** | `P_pv > 0` | `0 kWh` | Isolates standalone solar impact |
| **C — PV + BESS** | `P_pv > 0` | `E_bess > 0` | Isolates incremental battery impact |

---

## 5. Evaluation Horizon & Scope Boundaries

- **Economic horizon:** `10 years` (constant real VND; Year-10 residual value conservatively recommended at `0%`, with degraded straight-line sensitivity).
- **Explicit non-claims:** Not a bankable feasibility study, not measured hotel consumption data, and not a claim of continuous mathematical global optimality (discrete grid search reports the best *tested* candidate).
