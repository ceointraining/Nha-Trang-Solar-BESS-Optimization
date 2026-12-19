# Initial Assumptions Register

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Last updated:** 2026-12-19 (Day 1)

### Status Tags (Source Integrity — Part 14.7)
- `RETRIEVED` — Downloaded directly from a primary data source (with date & URL).
- `PUBLISHED` — Taken from an official regulation, datasheet, or peer-reviewed/institutional benchmark.
- `ESTIMATED` — Derived transparently from published values.
- `ASSUMED` — Engineering judgment / illustrative modeling assumption (not a measurement).
- `SYNTHETIC` — Generated mathematically by our model (never presented as meter data).
- `TBD` — Intentionally left blank until verified from the official source on its scheduled day.

---

## 1. Study Scope & Location

| ID | Parameter | Value | Unit | Status | Source / Rationale | Review Day |
|---|---|---|---|---|---|---|
| A-01 | Location name | Nha Trang, Khánh Hòa, Vietnam | — | `ASSUMED` | Research brief | Day 1 |
| A-02 | Latitude / Longitude | `12.2388, 109.1967` | deg | `ASSUMED` | Representative central coastal Nha Trang point *(edit if you prefer a specific area)* | Day 2 |
| A-03 | Time zone | `Asia/Ho_Chi_Minh` (UTC+7) | — | `PUBLISHED` | Vietnam standard civil time (no DST) | Day 2 |
| A-04 | Target calendar year | `2025` | year | `TBD` | Latest complete calendar year before Dec 2026; verify NASA POWER completeness | Day 2 |
| A-05 | Time step | `1.0` | hour | `ASSUMED` | Matches NASA POWER hourly endpoint | Day 2 |

## 2. Building Scenario (Hypothetical 50-Room Hotel)

| ID | Parameter | Value | Unit | Status | Source / Rationale | Review Day |
|---|---|---|---|---|---|---|
| B-01 | Room count | `50` | rooms | `ASSUMED` | Research brief | Day 1 |
| B-02 | Archetype | Mid-size 3-star tourist hotel (~7 floors) | — | `ASSUMED` | Representative Nha Trang commercial hotel | Day 3 |
| B-03 | Usable clear roof area | `300–350` | m² | `ESTIMATED` | Check physical feasibility for 10–60 kWp (~5–6 m²/kWp) | Day 4 |
| B-04 | Annual electricity demand (Low/Base/High) | `TBD` | kWh/yr | `TBD` | Ground with Cornell CHSB / Hotel Footprints benchmarks | Day 3 |
| B-05 | Demand profile shape | Hourly end-use model | kW | `SYNTHETIC` | Clearly labeled synthetic; never meter data | Day 3 |

## 3. System Architecture & PV Model

| ID | Parameter | Value | Unit | Status | Source / Rationale | Review Day |
|---|---|---|---|---|---|---|
| P-01 | Energy boundary | Common AC-side building bus | — | `ASSUMED` | Prevents DC/AC mixing error | Day 1 |
| P-02 | Grid export | `0` (curtail excess) | kWh | `ASSUMED` | Zero-export self-consumption base case *(conservative vs. Decree 58/2025 & 243/2026)* | Day 1 |
| P-03 | PV search range | `10–60` (plus `0` baseline) | kWp DC | `ASSUMED` | Research brief; check against roof area on Day 4 | Day 4 |
| P-04 | Module specs (`efficiency`, `gamma`) | `TBD` | %, %/°C | `TBD` | Select 1 real Tier-1 datasheet PDF | Day 4 |
| P-05 | Array tilt / azimuth | `TBD` (initial idea: ~12° tilt, 180° South) | deg | `ASSUMED` | Latitude-matched rule of thumb; refine on Day 4 | Day 4 |
| P-06 | DC/AC ratio | `1.15` (tentative) | — | `ASSUMED` | Typical commercial rooftop sizing; confirm on Day 4 | Day 4 |
| P-07 | Transposition model | `haydavies` (`pvlib` default) | — | `ASSUMED` | Established anisotropic sky-diffuse model; explain & test vs. alternative if useful | Day 4 |
| P-08 | Cell temperature model | `TBD` (Faiman or SAPM) | — | `ASSUMED` | Select on Day 4 using `T2M`, `POA`, and `WS10M` | Day 4 |
| P-09 | Remaining DC loss factor | `TBD` (avoid double-counting inverter!) | % | `ESTIMATED` | Soiling, mismatch, DC wiring, LID documented separately | Day 4 |

## 4. Battery Energy Storage System (BESS)

| ID | Parameter | Value | Unit | Status | Source / Rationale | Review Day |
|---|---|---|---|---|---|---|
| S-01 | BESS search range | `0–100` | kWh nominal | `ASSUMED` | Research brief (`0` = PV-only) | Day 6 |
| S-02 | Chemistry | LFP (LiFePO₄), AC-coupled | — | `ASSUMED` | Standard commercial stationary storage | Day 6 |
| S-03 | Power rating (duration) | `E_nom / 2` (2-hour battery) | kW | `ASSUMED` | Research brief; test 4-hr as sensitivity | Day 6 |
| S-04 | SOC limits | `20% – 90%` | % | `ASSUMED` | Preliminary range; verify against selected datasheet | Day 6 |
| S-05 | AC-to-AC round-trip efficiency | `TBD` (symmetric `η_ch = η_dis = √η_RTE`) | % | `TBD` | Verify datasheet; avoid double-counting PCS loss | Day 6 |
| S-06 | Annual SOC boundary | Cyclic pass (`SOC_end ≈ SOC_start`) | — | `ASSUMED` | Eliminates free starting energy bias | Day 6 |
| S-07 | Grid charging | Disabled (`False`) | — | `ASSUMED` | Base case solar self-consumption only | Day 1 |

## 5. Tariff & Lifecycle Economics

| ID | Parameter | Value | Unit | Status | Source / Rationale | Review Day |
|---|---|---|---|---|---|---|
| E-01 | Analysis horizon | `10` | years | `ASSUMED` | Research brief | Day 1 |
| E-02 | Price convention | Real terms (constant VND) | — | `ASSUMED` | Avoids mixing nominal cash flows with real discount rate | Day 1 |
| E-03 | VAT treatment | Excluding VAT consistently *(provisional)* | — | `ASSUMED` | Matches EVN published base tables; check VAT sensitivity | Day 9 |
| E-04 | Tariff category | Tourist accommodation establishments (ToU) | — | `PUBLISHED` | Verify live decision on `en.evn.com.vn` | Day 2 / Day 9 |
| E-05 | Voltage level (base case) | Low Voltage (`≤ 1 kV`), MV (`> 1 kV`) as sensitivity | — | `ASSUMED` | Confirm typical 50-room hotel connection plausibility | Day 9 |
| E-06 | EVN ToU rates & hour schedule | `TBD` | VND/kWh | `TBD` | Retrieve exact official rates & effective date from `en.evn.com.vn` | Day 2 / Day 9 |
| E-07 | PV / BESS CapEx & O&M | `TBD` | VND/kWp, VND/kWh | `TBD` | Ground with NREL ATB / IRENA / public Vietnam benchmarks | Day 3 / Day 9 |
| E-08 | Real discount rate | `TBD` (low/base/high) | %/yr | `ASSUMED` | Document transparent range for Vietnam commercial context | Day 9 |
| E-09 | Year-10 PV residual value | Straight-line remaining life (15/25 = 60% of PV CapEx) vs. `0%` sensitivity | % | `ASSUMED` | Prevents unfairly penalizing 25-year PV in a 10-year NPC window | Day 9 |
| E-10 | Annual PV degradation | `TBD` (e.g., ~0.5%/yr or flat sensitivity) | %/yr | `ESTIMATED` | Document whether included in base or tested in sensitivity | Day 9 |
