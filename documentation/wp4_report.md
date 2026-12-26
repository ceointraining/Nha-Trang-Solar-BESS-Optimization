# WP4 Report — 10-Year Techno-Economic Assessment (2027–2036)
**Project:** Nha Trang Solar + BESS Optimization (Hypothetical 50-Room, 7-Floor Hotel)  
**Work Package:** WP4 (Financial & Tariff Evaluation)  
**Status:** Completed and independently validated (`PASS=19, FAIL=0, WARNING=0, NOT CHECKED=0`)

## 1. Objective and Scope
WP4 evaluates the 10-year (2027–2036) techno-economic performance of all 48 frozen WP3 PV × BESS configurations (`PV = [0, 5, 10, 15, 20, 25, 30, 33.64] kWp`, `BESS = [0, 20, 40, 60, 80, 100] kWh`) for a hypothetical 50-room hotel in Nha Trang, Vietnam. In addition, WP4 runs one clearly separated alternative operating sensitivity: **off-peak grid-charging TOU arbitrage** for the representative `33.64 kWp PV + 100 kWh BESS` configuration. All WP1–WP3 files were treated as strictly read-only.

## 2. Input Provenance
- **WP1 load & weather:** `data/processed/master_nhatrang_2025.csv` (8,760 hourly rows, `Asia/Ho_Chi_Minh` UTC+07:00, annual load `331,530.80 kWh`, synthetic load proxy).
- **WP2 PV generation:** `data/processed/pv_generation_2025.csv` (8,760 hourly rows, 1 kWp DC normalized AC output, annual yield `1,393.49 kWh/kWp`).
- **WP3 scenario summary:** `data/processed/pv_bess_scenario_summary_2025.csv` (48 scenarios; zero BESS charging/discharging and zero PV curtailment across all 48 scenarios).
- **Tariff reference:** `config/config.yaml` (EVN Decision `2892/QD-BCT`, eff. 2026-11-01, ex-VAT; TOU windows per Decision `963/QD-BCT`, eff. 2026-04-22).
- **Hourly reconstruction:** Because WP3 exported full 8,760-hour dispatch only for 3 representative scenarios, WP4 reconstructed hourly grid imports for all 48 frozen scenarios from WP1 load and WP2 PV inputs and reconciled annual sums against WP3 (max discrepancy `5.00e-05 kWh`).

## 3. Economic Assumptions and Source Status
All WP4 assumptions are isolated in `config/wp4_economic_assumptions.yaml`:
- **Currency & framework:** Real constant VND (`financial_base_year: 2026`), ex-VAT (`vat_included: false`).
- **Analysis period:** 10 years (`2027–2036`, Year 0 = initial CAPEX).
- **Real discount rate:** `8.0%/yr` (`PROVISIONAL_ASSUMPTION`; sensitivity `6% / 8% / 10%`).
- **PV turnkey CAPEX:** `16,000,000 VND/kWp` ex-VAT (`PROVISIONAL_ASSUMPTION`; sensitivity `±20%`).
- **BESS installed-system CAPEX:** `9,500,000 VND/kWh` ex-VAT (`PROVISIONAL_ASSUMPTION`; sensitivity `±25%`).
- **PV & BESS O&M:** `1.5%` of initial CAPEX per year each (`PROVISIONAL_ASSUMPTION`).
- **PV degradation:** `0.5%/yr` (`PROVISIONAL_ASSUMPTION`; sensitivity `0.0% / 0.5% / 0.8%`).
- **Real tariff escalation:** `0.0%/yr` base (`PROVISIONAL_ASSUMPTION`; sensitivity `0% / 2% / 4%`).
- **BESS replacement & salvage:** No replacement within 10 years; residual value = `0 VND` at Year 10 (`PROVISIONAL_ASSUMPTION`).
- **Tariff rates & TOU schedule:** `VERIFIED_SOURCE` from `config/config.yaml` (Decision `2892/QD-BCT` & `963/QD-BCT`).
- **Public holiday rule:** `UNRESOLVED` (holidays follow calendar `day_of_week`).

## 4. Tariff Methodology
Electricity bills are calculated from **hourly grid imports** (never annual totals) using the low-voltage (`≤ 1 kV`, ex-VAT) tariff schedule for **tourist accommodation establishments**, based on Decision 2892/QĐ-BCT:
- **Off-peak (00:00–06:00 daily):** `1,274 VND/kWh`
- **Normal (Mon–Sat 06:00–17:30, 22:30–24:00; Sun 06:00–24:00):** `1,966 VND/kWh`
- **Peak (Mon–Sat 17:30–22:30):** `3,586 VND/kWh`
- **Boundary hours:** Mon–Sat `17:00` and `22:00` are time-proportioned `0.5 × normal + 0.5 × peak`.
Medium voltage (`> 1 kV`: normal `1,814`, off-peak `1,166`, peak `3,348 VND/kWh`) is evaluated as a sensitivity.
The low-voltage base case is inherited from the project configuration and is a modeling assumption; the actual supply voltage of the hypothetical hotel has not been verified.

## 5. CAPEX and O&M Methodology
- Initial CAPEX (`Year 0`) = `PV_kWp × 16,000,000 + BESS_kWh × 9,500,000` VND.
- Annual real O&M = `1.5% × PV_CAPEX + 1.5% × BESS_CAPEX` VND/yr.
- No artificial cycle-related degradation cost is applied in the frozen WP3 base case because BESS throughput is zero.

## 6. Cash-Flow and Discounting Methodology
For each operating year `t ∈ {1..10}` (2027–2036):
- PV generation scales by `(1 - d)^(t - 1)`.
- Tariff escalation scales bills by `(1 + e)^(t - 1)`.
- `Net_CF_t = (Baseline_Bill_t − Scenario_Bill_t) − OM_t + Residual_t`.
- `NPV = −CAPEX_0 + Σ Net_CF_t / (1 + r)^t` with real discount rate `r = 8%`.
- IRR is computed via bisection only when mathematically meaningful (reported as `N/A` otherwise).

## 7. Base-Case Scenario Comparison (Frozen WP3 Rules)
| Scenario ID | Year-1 PV (kWh) | Year-1 Grid Import (kWh) | Year-1 Bill (M VND) | Year-1 Savings (M VND) | Total CAPEX (M VND) | 10-yr NPV (M VND) | IRR | Simple Payback (yr) | Disc. Payback (yr) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `PV0_BESS0` | 0 | 331,531 | 733.33 | 0.00 | 0.00 | 0.00 | N/A | N/A | N/A |
| `PV33.64_BESS0` | 46,877 | 284,654 | 641.04 | 92.29 | 538.24 | **+15.01** | **8.62%** | **6.49** | **9.60** |
| `PV33.64_BESS100` | 46,877 | 284,654 | 641.04 | 92.29 | 1,488.24 | **−1,030.60** | N/A | N/A | N/A |

Because WP3 has zero hourly PV surplus, adding BESS produces **zero incremental bill savings** in the frozen base case while adding `950.0 M VND` CAPEX and `14.25 M VND/yr` O&M for a 100 kWh unit.

## 8. Alternative Grid-Charging TOU Arbitrage Sensitivity
For `PV33.64_BESS100` (separate WP4 sensitivity, `00:00–06:00` daily off-peak charging, Mon–Sat `17:30–22:30` peak discharging, cyclic SOC converged in 2 iterations, max energy-balance residual `1.42e-14 kWh`):
- Annual off-peak grid charging: `23,095 kWh`
- Annual BESS discharge: `20,786 kWh` (`296.9` equivalent full cycles/yr)
- Annual conversion losses: `2,310 kWh` (90% AC-to-AC RTE)
- Year-1 electricity bill: `601.83 M VND` (**`39.21 M VND/yr` incremental savings** vs frozen `PV33.64_BESS100`)
- 10-year NPV: **`−767.51 M VND`** (improved by `+263.10 M VND` vs frozen base `−1,030.60 M VND`, but still strongly negative relative to PV-only `+15.01 M VND`).
- Simple / discounted payback: Not achieved within 10 years.

**Cycle-degradation cost sensitivity (alternative TOU arbitrage):**

Because manufacturer-specific cycle-aging cost data are unavailable, three hypothetical cost levels were tested:

| Assumed cycle-degradation cost | 10-year NPV |
|---:|---:|
| 0 VND/kWh discharged | −767.51 M VND |
| 500 VND/kWh discharged | −837.24 M VND |
| 1,000 VND/kWh discharged | −906.98 M VND |

NPV decreases as the assumed cycle-degradation cost increases. These values are illustrative stress-test assumptions, not manufacturer-derived degradation costs. The sensitivity holds annual BESS discharge throughput constant at the modeled 20,786 kWh/year; it does not simulate battery capacity fade or changing dispatch over time.

## 9. Economic Sensitivity Analysis
Sensitivity cases were evaluated for the representative frozen WP3 scenarios `PV33.64_BESS0` and `PV33.64_BESS100`, plus a separate BESS cycle-degradation cost sensitivity for `PV33.64_BESS100_TOU_ARBITRAGE` (full results in `data/processed/wp4_sensitivity_results.csv` and chart `results/charts/wp4_sensitivity_npv.png`):
- Tariff level (`±15%`) and PV CAPEX (`±20%`) are the largest drivers of `PV33.64_BESS0` NPV.
- Tariff escalation (`0% → 4%/yr`) and lower discount rates (`10% → 6%`) meaningfully improve PV-only NPV.
- Medium-voltage tariffs (`> 1 kV`) reduce absolute bill savings relative to low-voltage tariffs.

## 10. Key Findings
1. Under base-case assumptions, **PV-only (`PV33.64_BESS0`) is the best configuration**, achieving a modestly positive 10-year real NPV of `+15.01 M VND` (`IRR 8.62%`, simple payback `6.49 yr`, discounted payback `9.60 yr`).
2. **BESS is not economically justified in the frozen WP3 base case** because there is zero hourly PV surplus to store or shift.
3. **Off-peak grid-charging TOU arbitrage improves BESS economics** by `~39.21 M VND/yr` (`+263.10 M VND` NPV), but at indicative installed-system costs (`9.5 M VND/kWh`), the arbitrage spread is **insufficient to recover BESS CAPEX within 10 years**.

## 11. Limitations and Interpretation
- 2025 NASA POWER weather and synthetic hotel load are historical reference-year proxies, not forecasts.
- CAPEX, O&M, discount rate, degradation, and escalation are provisional benchmarks rather than binding local quotations.
- Public holiday TOU treatment remains unresolved; demand charges and power-factor penalties are excluded.
- Results are intended for transparent academic analysis, not a bankable engineering feasibility study.
- The alternative TOU-arbitrage case assumes zero cycle-degradation cost (0 VND/kWh discharged) due to the absence of manufacturer-specific degradation and warranty data. This is a provisional modeling assumption, not evidence that cycling has no degradation cost.
- Consequently, the alternative arbitrage NPV (−767.51 M VND) excludes monetized cycle-related battery degradation and may overstate lifecycle economics. No battery capacity-fade, efficiency-fade, or cycle-based replacement model is included.