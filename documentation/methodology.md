# Research Methodology Outline

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Date:** 2026-12-19 (Day 1)

This document maps how the entire simulation connects together from raw weather data to final sensitivity conclusions. Each section will be expanded with verified equations, units, and numerical examples on its matching implementation day.

---

## End-to-End Pipeline

```text
[Day 2] NASA POWER API (UTC, ±2 day buffer)
          ↓ convert UTC → Asia/Ho_Chi_Minh, trim to exact local year
[Day 3] Data Quality Report + Cleaned Weather CSV
          + Synthetic 50-Room Hotel Load Model (Low / Base / High, local time)
          ↓
[Day 4–5] Solar PV Model (pvlib)
          solar position (interval midpoint!) → POA irradiance (W/m²)
          → module temperature (°C) → DC power (kW) → AC power w/ clipping (kW)
          ↓
[Day 6] Battery Model (BESS)
          AC-side SOC state machine (20%–90%, 2-hr P_max, cyclic annual pass)
          ↓
[Day 7] Integrated Hourly Simulation
          Scenario A (Grid-only) | Scenario B (PV-only) | Scenario C (PV + BESS)
          Check: E_pv + E_grid + E_dis = E_load + E_ch + E_curt (tolerance ≈ 1e-6 kWh)
          ↓
[Day 8] Two-Variable Grid Search Optimization
          PV capacity (kWp) × Battery capacity (kWh) → technical metrics table
          ↓
[Day 9] Lifecycle Economic Model
          Local-hour EVN ToU billing → 10-year real-price NPC, NPS, payback
          ↓
[Day 10] Sensitivity & Robustness Analysis
          Low / Base / High sweeps (demand, PV/BESS cost, tariff, discount rate, RTE, C-rate)
          ↓
[Day 11–12] Technical Report + Reproducible Full Re-run + GitHub Publication
```

---

## Core Design Principles

1. **Single source of truth:** All numerical assumptions live in `config/config.yaml` and are documented in `documentation/assumptions.md`.
2. **Strict units & time convention:**
   - Power in `kW` (or `W/m²` for irradiance); hourly energy in `kWh`.
   - Every time-series uses `Asia/Ho_Chi_Minh` civil time.
   - Solar geometry uses the **interval midpoint** (avoiding 30-minute sunrise/sunset misalignment).
3. **No double-counting losses:**
   - PV DC losses (`f_loss`) exclude inverter efficiency, which is applied once in the DC→AC stage.
   - BESS AC-side `η_ch` and `η_dis` represent combined PCS + battery cell efficiency (`√η_RTE` each way when symmetric).
4. **Honest economics:**
   - Grid-only, PV-only, and PV+BESS are evaluated under identical load, tariff, tax, and real-price discount conventions.
   - If the optimal battery is `0 kWh`, or payback exceeds 10 years, that result is reported honestly and explained physically and economically.
5. **Automated validation (`pytest`):**
   - Data checks, PV physics checks, BESS constraint/conservation checks, AC energy-balance checks, and optimization reproducibility checks run before accepting final results.
