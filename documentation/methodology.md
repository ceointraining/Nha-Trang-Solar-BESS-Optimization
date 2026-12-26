# Research Methodology (Post-Audit Baseline)

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Last updated:** 2026-12-19 (Day 1 audit — design only, no simulation code implemented yet)

---

## 1. Weather Data Acquisition & Validation (Day 2)

- **Source:** NASA POWER Hourly API (`v2.10.6`, `time-standard=UTC`, `community=RE`).
- **Coordinate:** `12.2388° N, 109.1967° E` (returned grid center `12.239° N, 109.197° E`, elevation `52.16 m`).
- **Variables & verified API units:** `ALLSKY_SFC_SW_DWN` (`Wh/m^2`), `ALLSKY_SFC_SW_DNI` (`Wh/m^2`), `ALLSKY_SFC_SW_DIFF` (`Wh/m^2`), `T2M` (`C`), `WS10M` (`m/s`). Fill value: `-999.0`.
- **Time-zone alignment:** Download `2025` with `±2` UTC buffer days → parse `YYYYMMDDHH` as UTC **hour-beginning** timestamps → convert via `tz_convert("Asia/Ho_Chi_Minh")` → trim strictly to `2025-01-01 00:00` through `2025-12-31 23:00` ICT (expect **8,760** rows for non-leap year 2025).
- **Energy-to-irradiance conversion:** For a 1-hour interval, hourly irradiation in `Wh/m²` divided by `1 h` equals average irradiance in `W/m²`.
- **QA checks:** Missing/duplicate timestamps, fill values (`-999.0`), negative irradiance, physically impossible extremes (e.g., `GHI > 1,361 W/m²`), nighttime non-zero irradiance, variable coverage parity.
- **Irradiance consistency check (concept):** Compare `GHI` against `DNI · cos(θ_z) + DHI` using solar zenith angle `θ_z` evaluated at the **interval midpoint** (`t + 30 min`). Evaluate closure only for moderate sun angles (`θ_z < 80°–85°`), because small timing/sensor differences amplify sharply near sunrise/sunset.
- **Missing-data rule:** Never silently interpolate. Any gap must be logged, investigated, and either explicitly justified or trigger switching to another complete calendar year.

---

## 2. Synthetic Hotel Load Model Design (Day 3 — Design Only)

*No measured hotel meter data exists. All generated load series will be explicitly labeled **synthetic**.*

- **Structure:** Simplified bottom-up hourly end-use profile calibrated to published Vietnam/tropical 3-star hotel ranges (`~100–140 kWh/m²/yr` EUI; cross-check `~7,500–9,000 kWh/room/yr` — verify primary papers on Day 3).
- **End-use groups (proportionate complexity):**
  1. **HVAC / Cooling** (~50–55% typical tropical share; modulated by ambient `T2M` relative to cooling setpoint + guest occupancy).
  2. **Guest-room plugs, minibars & appliances** (morning/evening occupancy shape).
  3. **Lighting** (daytime lobby/corridor + evening peak).
  4. **Kitchen, refrigeration & laundry** (breakfast/lunch/dinner & midday service windows).
  5. **Elevators, pumps & base building services** (24/7 base + daytime/evening activity).
- **Temporal drivers:** Hourly diurnal profile, weekday vs. weekend adjustment, seasonal Nha Trang occupancy / tourism modulation (transparent scenario factor), and ambient temperature linkage via Day 2 `T2M`.
- **Three scenarios:** Low, Base, and High annual demand (plus optional load-shape shift sensitivity if time permits).
- **Mandatory plausibility checks (before accepting load):** Annual kWh, `kWh/room/yr`, `kWh/m²/yr` (EUI), peak demand (kW), load factor (`mean_kW / peak_kW`), nighttime-to-daytime ratio, and HVAC share vs. tropical hotel literature.

---

## 3. Solar PV Physical Model (Days 4–5)

1. **Solar position:** Compute apparent zenith `θ_z` and azimuth `ψ_s` via `pvlib.solarposition.get_solarposition` at **interval midpoint (`t + 30 min`)**.
2. **POA irradiance transposition:** Convert `GHI`, `DNI`, `DHI` (horizontal) → Plane-of-Array `G_poa` (`W/m²`) using `pvlib.irradiance.get_total_irradiance(model="haydavies")` with chosen tilt, azimuth, and ground albedo. *Never treat GHI as POA.*
3. **Module/cell temperature:** Estimate `T_mod` (°C) from `G_poa`, `T2M`, and `WS10M` via a recognized `pvlib` thermal model (Faiman or SAPM — select mounting assumption explicitly on Day 4, accounting for lower rooftop airflow vs. open-field racks).
4. **Temperature-corrected DC power:**
   `P_dc,t = P_stc × (G_poa,t / 1000) × [1 + γ × (T_mod,t − 25)] × f_loss_dc`
   where `γ` (`per °C`, negative!) comes from the selected module datasheet, and `f_loss_dc` captures soiling, mismatch, DC wiring, and LID **only** (excluding inverter efficiency).
5. **DC → AC conversion & clipping:**
   `P_ac,t = min(P_dc,t × η_inv, P_inv_max)` where `P_inv_max = P_stc / dc_ac_ratio`.
   Energy over `Δt = 1 h`: `E_pv,t = P_ac,t × Δt` (kWh AC).

---

## 4. Battery Energy Storage System (BESS) Model (Day 6)

- **Distinction:** `E_nom` (nominal kWh) vs. **usable capacity** `E_usable = E_nom × (SOC_max − SOC_min)`. At `20%–90%`, `E_usable = 0.70 × E_nom`.
- **Power limit (engineering assumption):** `P_max_ch = P_max_dis = E_nom / 2.0 h` (kW AC). Zero when `E_nom = 0`. Sensitivity tests `4.0 h` duration.
- **AC-coupled energy state equation (`Δt = 1 h`):**
  `E_(t+1) = E_t + η_ch × P_ch,t × Δt − (P_dis,t / η_dis) × Δt`
  with symmetric `η_ch = η_dis = √η_RTE`, where `η_RTE` is the **combined AC-to-AC round-trip efficiency** (PCS + battery cell — no double counting!).
- **Strict constraints:**
  - `E_min ≤ E_t ≤ E_max` (`0.20·E_nom ≤ E_t ≤ 0.90·E_nom`)
  - `0 ≤ P_ch,t ≤ P_max_ch` and `0 ≤ P_dis,t ≤ P_max_dis`
  - `P_ch,t · P_dis,t = 0` (no simultaneous charge/discharge)
  - Charging allowed **only** from surplus PV (`max(0, E_pv,t − E_load,t)`)
- **Annual boundary condition:** Iterative cyclic simulation (end-of-year `SOC_end` feeds back as `SOC_start`, up to `max_iter = 10`, stopping when `|SOC_end − SOC_start| ≤ 0.1 kWh`; raise a warning if non-convergent — never assume 2 passes always converge). Eliminates free starting energy bias.
- **Degradation policy:** Cell capacity fade excluded from simplified base simulation and documented in `limitations.md`; tested via reduced-capacity / replacement sensitivity on Day 10.

---

## 5. Integrated System Energy Balance (Day 7)

For every hour `t` at the common AC-side bus (tolerance `|residual| ≤ 1e-6 kWh`):

`E_pv,t + E_grid,t + E_dis,t = E_load,t + E_ch,t + E_curt,t`

**Unambiguous annual metrics:**
- `SCR = (Σ E_pv − Σ E_curt) / Σ E_pv` *(fraction of solar generated that stayed on site)*
- `SSR = 1 − (Σ E_grid / Σ E_load)` *(fraction of hotel demand met without the grid)*
- `Grid Dependency = Σ E_grid / Σ E_load = 1 − SSR`
- `BESS Loss = Σ E_ch − Σ E_dis − (E_end − E_start)` *(exact AC-side conservation proof: from `ΔE = η_ch·ΣE_ch − ΣE_dis/η_dis`, charge loss = `(1−η_ch)·ΣE_ch` and discharge loss = `(1/η_dis − 1)·ΣE_dis`, whose sum equals `ΣE_ch − ΣE_dis − ΔE ≥ 0`!)*

---

## 6. Tariff Mapping & 10-Year Economic Model (Day 9)

- **Temporal framing:** Prospective Years `1–10` (`2027–2036`) evaluated under the currently enacted late-2026 tariff (`Decision 2892/QD-BCT`) and ToU clock (`Decision 963/QD-BCT`), using `2025` weather strictly as a repeatable climate proxy (both `2025` and `2027` are 365-day years with 52 Sundays; use `DatetimeIndex.day_of_week`, NOT deprecated `dayofweek`).
- **Tariff category & schedule (provisional pending primary PDF confirmation):**
  - Tourist Accommodation Establishments, **Decision 2892/QD-BCT** (eff. 2026-11-01, ex-VAT): LV (`≤ 1 kV`) vs. MV (`> 1 kV`). *(Requires tourism-law registration; mixed-use leased retail must be billed at higher Business rates!)*
  - Time-of-Use schedule, **Decision 963/QD-BCT** (eff. 2026-04-22): Peak Mon–Sat `17:30–22:30` (Sun none), Off-peak `00:00–06:00` daily, Normal otherwise.
  - **Boundary-hour rule (hour-beginning ICT timestamps):** `17:00–18:00` and `22:00–23:00` on Mon–Sat use `0.5 × rate_normal + 0.5 × rate_peak`. *(Approximation note: during `17:00–18:00`, PV drops sharply before sunset in summer, so net grid import isn't strictly 50/50 — small sub-hour bias acknowledged in `limitations.md`!)*
- **Financial convention:** Constant **real VND** (no general inflation added to cash flows), paired with a **real discount rate `r`**. VAT consistently **excluded** across CapEx, O&M, and EVN tariffs.
- **10-Year Net Present Cost (NPC):**
  `NPC = CAPEX_0 + Σ_{y=1..10} [(C_grid,y + C_om,y + C_rep,y) / (1 + r)^y] − [V_res,10 / (1 + r)^10]`
  - `C_grid,y`: annual EVN electricity bill (constant real tariff in base case; real escalation sensitivity optional).
  - `C_om,y`: annual PV + BESS O&M.
  - `C_rep,y`: replacement CapEx if equipment lifetime < 10 years (check string-inverter 10–15 yr warranty on Day 4/9 & BESS aging sensitivity on Day 10).
  - `V_res,10`: recommended **`0`** in conservative base case; degraded straight-line sensitivity for PV tested separately.
- **Derived metrics:** `NPS = NPC_grid_only − NPC_config`, simple payback, and discounted payback (explicitly stated as `> 10 years` / `Not recovered` if applicable).

---

## 7. Optimization Formulation (Day 8)

- **Decision variables:** `(P_pv, E_bess)` — PV DC capacity (`kWp`) and BESS nominal capacity (`kWh`).
- **Objective (equivalent to maximizing `NPS` for identical load):**
  `minimize_{P_pv, E_bess} NPC(P_pv, E_bess)`
- **Hard constraints:** Hourly AC energy balance, non-negative `E_grid` & `E_curt`, SOC bounds, power limits, no simultaneous charge/discharge, no grid export, no grid charging, `0 ≤ P_pv ≤ P_pv_roof_max` (base feasible case).
- **Assumed/grid constraints:** Discrete search grid, fixed `dc_ac_ratio`, fixed 2-hr BESS duration, cyclic SOC boundary.
- **Zero-battery allowance:** `E_bess = 0` is always evaluated in the grid.
- **Search strategy:** Coarse grid first (e.g., PV step `5 kWp`, BESS step `20 kWh`), then refine around top candidates (e.g., PV step `2.5 kWp`, BESS step `5–10 kWh`) and inspect neighbor stability & boundary hits.
- **Optimality wording:** Report as the *"lowest-NPC configuration among tested candidates on the feasible grid"* — never claim a continuous global optimum.

---

## 8. Sensitivity & Uncertainty Design (Day 10)

Distinguish:
- **Sensitivity analysis:** How much the result moves when one parameter shifts (Low / Base / High tornado chart).
- **Scenario analysis:** Distinct alternative setups (e.g., **MV `> 1 kV` vs. LV `≤ 1 kV`**, **Unconstrained roof `45–60 kWp`**, **Non-zero PV residual value**, **4-hr BESS**).
- **Priority ranking (highest expected leverage first):**
  1. Annual hotel demand & load shape (incl. occupancy/cooling).
  2. Voltage level & EVN tariff escalation.
  3. BESS turnkey CAPEX & PV turnkey CAPEX.
  4. Real discount rate.
  5. Year-10 PV residual value (`0%` vs. degraded remaining life).
  6. BESS round-trip efficiency & C-rate duration (`2 h` vs. `4 h`).
  7. PV thermal model / loss assumptions / degradation.

---

## 9. Validation Strategy (Mandatory — Part 11)
Automated `pytest` checks will verify: data schema/count/timezone/fill values, PV zero-irradiance/monotonicity/temperature/clipping physics, BESS SOC/power/exclusivity/conservation, AC energy-balance residual `≤ 1e-6 kWh`, and optimization reproducibility + `Grid-only` baseline consistency.
