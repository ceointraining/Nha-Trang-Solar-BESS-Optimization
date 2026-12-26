# WP3 Report — Hourly AC-Coupled PV + Generic LFP BESS Simulation (2025 Proxy)

## 1. Objective and Scope

Work Package 3 (WP3) integrates the existing synthetic hotel load profile (WP1), normalized modeled PV generation (WP2), and a generic AC-coupled Lithium Iron Phosphate (LFP) battery model. It evaluates 48 PV × BESS scenarios using transparent hourly rule-based dispatch to compare grid dependency, PV self-consumption ratio (SCR), and self-sufficiency ratio (SSR). WP3 is strictly a **technical simulation**; tariff-based economic optimization, TOU arbitrage, CAPEX, NPV, and payback are reserved for WP4.

## 2. Input Provenance

- **WP1 master dataset** (`data/processed/master_nhatrang_2025.csv`): 8,760 hourly records (2025, `Asia/Ho_Chi_Minh`, `interval_hours = 1.0`) containing the synthetic base hotel demand (`load_base_kw`, annual total **331,530.80 kWh**, peak **72.10 kW**).
- **WP2 PV reference dataset** (`data/processed/pv_generation_2025.csv`): 8,760 identically aligned hourly records of normalized 1.0 kWp DC PV AC output (`pv_ac_kw`, annual yield **1,393.49 kWh/kWp/yr**).
- All WP1 and WP2 files were treated as read-only and never modified or rerun.

## 3. Generic LFP BESS Assumptions

WP3-specific parameters are stored in `config/wp3_bess_assumptions.yaml` while global parameters are read dynamically from `config/config.yaml`:

- **Chemistry / Coupling:** Generic AC-coupled LFP (not a specific commercial datasheet).
- **Capacities:** `0, 20, 40, 60, 80, 100 kWh` (2-hour duration; `P_max = E_nom / 2 kW`).
- **SOC window:** 20% minimum, 90% maximum (70% usable), 50% initial guess.
- **Round-trip efficiency:** Provisional **90%** AC-to-AC (`eta_ch = eta_dis = sqrt(0.90) = 0.9487`), applied symmetrically as a WP3-specific engineering assumption (leaving `config.yaml`'s global value as `null`).
- **Operating rules:** PV serves load first; PV surplus charges BESS; remaining surplus is curtailed; BESS discharges during deficits; grid supplies the remainder. Grid charging, grid export, and simultaneous charge/discharge are disabled.

## 4. Dispatch Sequence and State Equation

Each hour uses a deterministic rule-based sequence on the AC bus:
1. `PV_direct = min(P_pv, P_load)`
2. `PV_surplus = max(P_pv - P_load, 0)` and `deficit = max(P_load - P_pv, 0)`
3. Charge BESS from `PV_surplus` subject to `P_max` and remaining SOC headroom; curtail excess.
4. Discharge BESS into `deficit` subject to `P_max` and available energy above `SOC_min`; import remaining deficit from the grid.

Internal stored energy updates as:
`SOC[t+1] = SOC[t] + eta_ch * E_charge_ac[t] - E_discharge_ac[t] / eta_dis`.

Cyclic annual closure was enforced by iterating until `|SOC_end - SOC_start| <= 0.1 kWh` (max 10 iterations).

## 5. Scenario Grid

All combinations of recommended base-case PV capacities `[0, 5, 10, 15, 20, 25, 30, 33.64] kWp` and BESS capacities `[0, 20, 40, 60, 80, 100] kWh` were simulated (**48 scenarios**).

## 6. Key Results and Scenario Comparison

| Scenario | PV (kWp) | BESS (kWh) | PV Gen (kWh) | Grid Import (kWh) | Curtailed PV (kWh) | BESS Disch. (kWh) | BESS Losses (kWh) | SCR | SSR | Peak Grid (kW) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `PV0_BESS0` (Grid-only) | 0.00 | 0 | 0.00 | 331,530.80 | 0.00 | 0.00 | 0.00 | N/A | 0.0% | 72.10 |
| `PV33.64_BESS0` (PV-only) | 33.64 | 0 | 46,876.91 | 284,653.89 | 0.00 | 0.00 | 0.00 | 100.0% | 14.1% | 72.10 |
| `PV33.64_BESS100` (PV+BESS) | 33.64 | 100 | 46,876.91 | 284,653.89 | 0.00 | 0.00 | 0.00 | 100.0% | 14.1% | 72.10 |

**Key finding:** Across the entire feasible base-case rooftop range (up to 33.64 kWp), **100% of modeled PV generation is consumed directly by the hotel load** in the hour it is produced. Because there is no hourly PV surplus and grid-to-BESS charging is disabled, adding a BESS provides **zero incremental energy shifting, zero curtailment reduction, and zero peak grid reduction** under WP3 base-case rules.

## 7. QA Validation Results

Independent validation (`src/wp3_validate_integrated.py`) returned **`overall = PASS`**:
- **PASS:** 39 | **FAIL:** 0 | **WARNING:** 0 | **NOT CHECKED:** 0
- Cyclic SOC converged for **48/48** scenarios.
- Maximum hourly AC energy balance residual: **1.42e-14 kWh** (limit: `1e-6 kWh`).
- Zero grid charging, zero grid export, no simultaneous charge/discharge, and exact baseline checks all passed.

## 8. Limitations and Interpretation

- Hotel load is synthetic and uncalibrated against real meter data.
- PV output is modeled, not measured.
- 2025 NASA POWER weather is a historical reference-year proxy, not a future forecast.
- The BESS is a simplified generic energy-bucket model (no degradation, thermal dynamics, cell electrochemistry, standby loss, or inverter control detail).
- No grid charging or export is allowed in this base case; results may change in WP4 if TOU arbitrage or larger unconstrained PV arrays are evaluated.
- Hourly resolution may mask sub-hourly demand spikes or PV ramps.

## 9. Generated Artifacts

- `config/wp3_bess_assumptions.yaml`
- `src/wp3_integrated_model.py`
- `src/wp3_validate_integrated.py`
- `data/processed/pv_bess_scenario_summary_2025.csv`
- `data/processed/pv_bess_dispatch_representative_2025.csv`
- `results/tables/wp3_integrated_summary.json`
- `results/tables/wp3_integrated_qa_summary.json`
- `results/charts/wp3_annual_energy_comparison.png`
- `results/charts/wp3_pv_bess_performance_heatmap.png`
- `results/charts/wp3_grid_import_comparison.png`
- `results/charts/wp3_hourly_dispatch_sample.png`
- `documentation/wp3_report.md`
