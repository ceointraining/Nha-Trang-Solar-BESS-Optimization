# Assumptions Register (Post-Audit Baseline)

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Last updated:** 2026-12-19 (Day 1 independent audit)

### Evidence Classification (Section 1.3)
- **A — Verified fact:** Supported by a directly accessed primary source or reproducible check.
- **B — Literature-supported assumption:** Supported by published technical/official literature, not directly measured for this hypothetical building.
- **C — Engineering assumption:** Selected for modeling based on transparent engineering rationale.
- **D — Scenario assumption:** Deliberately chosen alternative to test uncertainty or operating cases.
- **E — Pending verification:** Insufficient evidence currently available (`null` in `config.yaml` where numerical).

---

| Parameter | Value | Unit | Classification | Justification | Source | Confidence | Status |
|---|---|---|---|---|---|---|---|
| Location name | Nha Trang, Khánh Hòa, Vietnam | — | **C** | Central research scope | Project brief | High | Retained |
| Study coordinates | `12.2388° N, 109.1967° E` | deg | **C** | Representative central coastal point (NOT a real hotel address); NASA snaps to `12.239° N, 109.197° E` | NASA POWER probe (2026-12-19) | High | Retained |
| NASA grid elevation | `52.16` | m | **A** | Returned directly by API `geometry.coordinates` | NASA POWER API v2.10.6 | High | Verified |
| Local civil time zone | `Asia/Ho_Chi_Minh` (UTC+07:00) | — | **A** | Standard Vietnam civil time, no DST | IANA tzdb / `pandas` check | High | Verified |
| Temporal framing | Prospective `2027–2036` (using `2025` weather proxy + Nov 2026 tariffs) | years | **C** | Avoids anachronism of back-casting 2025 bills with 2026 rates; both `2025` & `2027` have 365 days & 52 Sundays | Round 2 audit | High | **Added (critical fix)** |
| Target weather year | `2025` (historical proxy) | year | **E** | Latest complete year before Dec 2026; start & end dates return valid data; full 8,760-hr QA pending Day 2 | NASA POWER probe (2026-12-19) | Medium | Pending Day 2 full check |
| NASA irradiance units | `Wh/m^2` (GHI, DNI, DHI) | `Wh/m²` | **A** | Returned in API `parameters` metadata (`fill_value = -999.0`); equals avg W/m² over 1-h step | NASA POWER API v2.10.6 | High | **Corrected** (was `W/m²`) |
| NASA timestamp convention | `hour_beginning` (`YYYYMMDDHH` = `[HH:00, HH+1:00)`) | — | **B** | Documented convention + corroborated by `2025123123` UTC (`06:00` ICT) showing `51.88 Wh/m²` sunrise | NASA POWER docs & probe | Medium-High | Retain; verify edge hours Day 2 |
| Hotel room count | `50` | rooms | **C** | Central brief scope (hypothetical) | Project brief | High | Retained |
| Hotel archetype / floors | 3-star mid-size, ~7 floors, ~2,200 m² GFA | — | **C** | Plausible urban/coastal hotel (~44 m²/room incl. common space) | Engineering estimate | Medium | Retained (provisional) |
| Gross rooftop area | `300–350` | m² | **C** | `~2,200 m² GFA / 7 floors` | Geometry calculation | Medium | **Corrected** (was labeled "usable") |
| Roof unavailable fraction | `40%` | % | **C** | Parapet setbacks, stair/elevator overrun, HVAC chillers, water tanks | Engineering estimate | Medium | Added in audit |
| Array packing factor (GCR) | `0.78` (tight Dec 21 09:00 limit); `0.70` w/ walkways | — | **C** | Verified `pvlib` solar elevation `36.86°` at `12.24° N` on Dec 21 `09:00 ICT` (`12°` tilt, `1.134 m` side → `GCR = 0.779`) | Reproducible Python check | High | **Corrected** (was `0.80`) |
| Net module-covered area (mid) | `152.1` (`136.5` @ `0.70` GCR) | m² | **C** | `325 × (1 − 0.40) × 0.78 = 152.1 m²` | Reproducible calculation | Medium | **Corrected** (was `156 m²`) |
| Reference PV module | 580 W Tier-1 (2.278 × 1.134 m = `2.5833 m²`, ~22.45–22.5% eff, `γ = −0.29%/°C`) | — | **B** | Representative Jinko Tiger Neo / LONGi Hi-MO 6 specs (confirm official PDF Day 4) | Manufacturer datasheet listings | Medium | Pending PDF verification Day 4 |
| Physically feasible PV max | **`33.64`** kWp mid (`27.8–36.5` kWp range) | kWp DC | **C** | `floor(152.1 / 2.5833) = 58` modules × `0.580 kWp` (`30.2 kWp` @ `0.70` GCR) | Reproducible calculation | Medium | **Corrected** (was `34.8` / `50–70 kWp`) |
| PV base-case search range | Rec: **`[0, 5, 10, 15, 20, 25, 30, 33.64]`**; brief initial `[10..60]` | kWp DC | **D** | Strictly `≤ 33.64 kWp` mid-case roof limit; `[40..60]` kept as larger-roof sensitivity | Round 2 roof audit | Medium | **Corrected & pending review** |
| Annual hotel electricity demand | `null` (Low / Base / High) | kWh/yr | **E** | Literature range for Vietnam 3-star hotels ≈ `100–140 kWh/m²/yr` (~`7,500–9,000 kWh/room/yr`) — verify primary papers Day 3 | Vietnam/SEA hotel studies (secondary search) | Low-Medium | Pending Day 3 |
| Load profile data type | Synthetic hourly end-use profile | kW | **C** | No meter data available; clearly labeled synthetic | Project brief | High | Retained |
| System energy boundary | Common AC-side building bus | — | **C** | Prevents DC/AC mixing error | Engineering principle | High | Retained |
| Grid export (base case) | `0` (surplus curtailed) | kWh | **C** | Conservative self-consumption baseline vs. Decree 58/2025 & 243/2026 | Project brief | High | Retained |
| Grid-to-BESS charging | Disabled (`false`) | — | **C** | Base case solar self-consumption only | Project brief | High | Retained |
| DC/AC inverter ratio | `1.15` | — | **C** | Common commercial rooftop sizing convention | Engineering estimate | Medium | Tentative (confirm Day 4) |
| POA transposition model | `haydavies` | — | **C** | Standard anisotropic sky-diffuse model in `pvlib` | `pvlib` docs | High | Retained |
| Cell temperature model | `null` (Faiman vs. SAPM) | — | **E** | Choose mounting-appropriate model (`insulated_back` vs `open_rack`) on Day 4 | `pvlib` docs | Medium | Pending Day 4 |
| PV tilt / azimuth | `null` | deg | **E** | Initial idea ~10–12° tilt, 180° (South); check June north-sun impact on Day 4 | Solar geometry | Medium | Pending Day 4 |
| PV inverter eff / DC loss | `null` | % | **E** | Avoid double-counting inverter loss in `f_loss` | Datasheet Day 4 | Medium | Pending Day 4 |
| PV lifetime / Inverter life | PV `25` yr; Inverter `null` (10–15 yr typical) | years | **B/E** | Check datasheet warranty & possible Year-10 inverter replacement on Day 4/9 | Industry standard | High / Medium | Updated in Round 2 |
| PV annual degradation | `null` | %/yr | **E** | Typically ~0.4–0.6%/yr; finalize base vs. sensitivity Day 9 | Literature Day 9 | Medium | Pending Day 9 |
| BESS search range | `0–100` (step `20` coarse) | kWh nom. | **D** | Brief initial range; always includes `0` (PV-only) | Project brief | High | Retained |
| BESS coupling & chemistry | AC-coupled LFP (LiFePO₄) | — | **C** | Matches AC-side balance equation; standard commercial stationary storage | Engineering practice | High | Retained |
| BESS power rating | `E_nom / 2.0` (2-hr C-rate) | kW | **C** | Modeling assumption, NOT universal battery property; test 4-hr Day 10 | Project brief | Medium | Retained |
| BESS SOC range | `20% – 90%` (`E_usable = 0.70 × E_nom`) | % | **C** | Preliminary conservative window; verify vs. datasheet Day 6 | Engineering estimate | Medium | Provisional Day 6 |
| BESS annual SOC boundary | Iterative cyclic pass (`max_iter=10`, `|SOC_end − SOC_start| ≤ 0.1 kWh`) | kWh | **C** | Prevents artificial free starting energy; do not assume 2 passes always converge | Energy conservation | High | **Updated Round 2** |
| BESS AC-to-AC RTE | `null` (`η_ch = η_dis = √η_RTE`) | % | **E** | Combined PCS + cell efficiency (never double-count PCS loss!) | Datasheet Day 6 | Medium | Pending Day 6 |
| BESS lifetime / replacement | `null` | years | **E** | Confirm selected LFP datasheet cycle/calendar life | Datasheet Day 6/9 | Medium | Pending Day 6/9 |
| Analysis horizon | `10` | years | **C** | Central brief scope | Project brief | High | Retained |
| Financial price framework | Constant real VND (no general inflation) | — | **C** | Prevents mixing nominal cash flows with real discount rate | Engineering economics | High | Retained |
| VAT treatment | Excluding VAT consistently | — | **C** | Matches EVN published base rates; hotel tax recovery status unknown | Decision 2892/QD-BCT | Medium | Provisional (user review) |
| Tariff category | Tourist accommodation establishments (parity w/ production rates at LV & MV) | — | **B** | Distinct category under Dec. `14/2025/QD-TTg` (2025-05-29) & Circ. `60/2025/TT-BCT` (2025-12-02); requires tourism-law registration & separate metering for leased retail (else higher Business rate!) | EVN / MOIT | Medium-High | Confirm primary PDF Day 9 |
| ToU applicability | 3-period ToU (verify exact Circular 60/2025 clause) | — | **E** | Historical rule: `≥ 2,000 kWh/mo` or `≥ 25 kVA` transformer (hotel >> 2,000 kWh/mo) | Circ. 16/2014 vs. Circ. 60/2025 | Medium | Pending primary-text check |
| ToU clock windows (ICT) | Peak: Mon–Sat `17:30–22:30` (Sun none); Off-peak: `00:00–06:00`; Normal: rest | ICT | **B** | Abolished legacy midday peak; effective Apr 22, 2026 | Decision 963/QD-BCT | High | **Added in audit** (confirm PDF) |
| Boundary-hour tariff rule | `0.5 × Normal + 0.5 × Peak` for `17:00–18:00` & `22:00–23:00` (Mon–Sat) | VND/kWh | **C** | 1-h step approximation (note: PV drops sharply across `17:00–18:00`, introducing small sub-hour bias!) | Math consistency | Medium-High | **Caveat added Round 2** |
| EVN LV rates (`≤ 1 kV`) | Normal `1,966` / Off-peak `1,274` / Peak `3,586` | VND/kWh ex-VAT | **B** | Effective Nov 1, 2026 | Decision 2892/QD-BCT | High | **Added in audit** (confirm PDF) |
| EVN MV rates (`> 1 kV`) | Normal `1,814` / Off-peak `1,166` / Peak `3,348` | VND/kWh ex-VAT | **B** | Effective Nov 1, 2026 | Decision 2892/QD-BCT | High | **Added in audit** (confirm PDF) |
| Voltage level base case | Provisional `LV ≤ 1 kV` (MV `> 1 kV` sensitivity) | — | **E/D** | 50-room hotel may actually use a dedicated MV transformer — **needs user decision** | Audit review | Low | **Pending user review** |
| Holiday ToU rule | `null` | — | **E** | Check Vietnam public-holiday treatment under Decision 963/QD-BCT | MOIT text | Low | Pending Day 9 |
| Turnkey PV & BESS CAPEX | `null` | VND/kWp, VND/kWh | **E** | Must reflect **installed turnkey** system, NOT bare module/cell price | NREL ATB / IRENA / VN refs | Low | Pending Day 3/9 |
| Annual O&M costs | `null` | % CAPEX/yr | **E** | Separate PV and BESS O&M | Literature Day 9 | Low | Pending Day 9 |
| Real discount rate | `null` | %/yr | **E** | Select defensible Vietnam commercial real range (low/base/high) | Finance literature Day 9 | Low | Pending Day 9 |
| Real tariff escalation | `0.0%` base | %/yr | **D** | Constant real price base; test positive real escalation Day 10 | Economics convention | High | Retained |
| Year-10 PV residual value | **`0%` base** (degraded straight-line sensitivity) | % | **C** | Remaining technical life ≠ market resale value; `0%` is conservative | Audit correction | Medium | **Flipped** (pending user review) |
| Year-10 BESS residual value | `0%` base | % | **C** | Conservative; LFP near end of warranty/cycle life | Engineering judgment | High | Added in audit |
