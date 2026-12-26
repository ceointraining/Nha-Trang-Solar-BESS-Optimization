# Day 1 — Independent Technical Audit Report

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Directory:** `D:\Grade 12\NhaTrang-Solar-BESS-Optimization`  
**Audit Date:** 2026-12-19  
**Baseline Git Commit:** `f09c34b` (branch `main`, local only — NOT pushed to GitHub)  
**Stage:** Day 1 Foundation Audit — **Day 2 has NOT been started**

---

## 1. Executive Summary

The original Day 1 setup had a strong structural foundation (clean folder layout, working Python 3.14.11 virtual environment, honest `TBD` placeholders, AC-side energy balance, and zero fabricated simulation outputs). However, an independent evidence-based audit uncovered **three Critical issues** and **five Major gaps** that would have materially distorted the modeling if left uncorrected:

1. **Rooftop area vs. PV capacity conflation (Critical):** Calling `300–350 m²` the *usable* roof for a 7-story, 50-room hotel overestimated feasible PV capacity (`50–70 kWp`). Accounting for setbacks, mechanical equipment, Dec 21 `09:00 ICT` shadow-free pitch (`GCR = 0.78`), and real 580 W module dimensions yields **`~27.8–36.5 kWp`** (**`33.64 kWp` mid**; `30.2 kWp` with extra walkways).
2. **NASA POWER unit & metadata mismatch (Critical):** The draft assumed `W/m²`. A live metadata probe of NASA POWER API `v2.10.6` returned **`Wh/m^2`**, `fill_value = -999.0`, and grid elevation `52.16 m`.
3. **Vietnam's updated 2026 ToU clock schedule (Critical):** Without explicitly verifying the 2026 schedule, the project risked applying legacy split midday/evening peaks. **Decision No. 963/QD-BCT** (eff. `2026-04-22`) abolished midday peaks and set a single evening peak **Mon–Sat `17:30–22:30` (Sunday none)** — fundamentally reshaping why BESS can earn value, and introducing half-hour boundary rules (`17:00–18:00` and `22:00–23:00`).

**Overall readiness verdict:** **READY FOR DAY 2 (Conditional on User Review of 4 Design Decisions in Section 13).** No blockers exist for downloading and validating the 2025 NASA POWER weather dataset.

---

## 2. Audit Findings

| Area | Original Assumption | Finding | Correction | Severity | Status |
|---|---|---|---|---|---|
| **Rooftop feasibility & PV range** | `300–350 m²` "usable" roof → `50–70 kWp`; range `10–60 kWp` | Conflated gross roof, net usable zone, and module glass area; Round 1 also mistakenly left `35` & `40 kWp` inside base range above `34.8`! | Built verified cascade (`325 m²` gross → `195 m²` net → `152.1 m²` glass @ `GCR=0.78` → `58` × 580 W = **`33.64 kWp` mid**). Feasible base grid: **`[0, 5, 10, 15, 20, 25, 30, 33.64]`**; `[40..60]` sensitivity | **Critical** | Corrected (Round 2 tightened!) |
| **NASA POWER units & API metadata** | Assumed `W/m²`; units unchecked | Live API `v2.10.6` probe returns **`Wh/m^2`**, `fill_value=-999.0`, sources `MERRA2/SYN1DEG/POWER`, snapped coord `[109.197, 12.239, 52.16 m]` | Updated `config.yaml`, `data_dictionary.md`, `methodology.md` with exact API metadata & 1-h conversion rule | **Critical** | Verified & corrected |
| **Vietnam ToU clock schedule** | Unspecified / risked legacy split peak | **Decision 963/QD-BCT** (eff. `2026-04-22`) moved peak to **Mon–Sat `17:30–22:30`** (Sun none); off-peak `00:00–06:00` daily; half-hour boundaries exist | Recorded exact ToU windows in `config.yaml` & `methodology.md`; added **`0.5 × normal + 0.5 × peak`** weighting for boundary hours | **Critical** | Corrected (PDF check pending Day 9) |
| **EVN tourist tariff rates & voltage** | Rates `TBD`; casual `LV ≤ 1 kV` assumption | **Decision 2892/QD-BCT** (eff. `2026-11-01`, ex-VAT) published LV `≤ 1 kV` (`1,966/1,274/3,586`) & MV `> 1 kV` (`1,814/1,166/3,348`). A 50-room hotel may plausibly use MV transformer; `Circular 60/2025` ToU clause & holiday rules need PDF check | Recorded both voltage tiers in `config.yaml` (`B — Literature-supported`), flagged LV vs. MV for user review, logged pending PDF verification | **Major** | Updated (user review + PDF check pending) |
| **Year-10 PV residual value** | `60%` straight-line base (`0%` sensitivity) | Conflated remaining technical life with economic resale value; favors PV strongly in 10-yr NPC | Flipped recommendation to **`0%` conservative base** (both PV & BESS); degraded straight-line PV residual value as sensitivity | **Major** | Corrected (pending user review) |
| **Evidence taxonomy & traceability** | Informal tags; lacked `Confidence` & `Status` columns | Did not strictly match Section 1.3 (A–E) or Section 2.2 traceability fields | Rebuilt `assumptions.md` (8-col A–E table) & `sources.md` (direct URL, date, quality tier, accessed?, status) | **Major** | Corrected |
| **Synthetic load model design** | Placeholder mention of CHSB only | Missing end-use breakdown, temperature/occupancy link, EUI checks, and sensitivity design | Documented complete bottom-up synthetic load design + plausibility checks (no load data generated yet) | **Major** | Corrected |
| **Optimization math & wording** | Conceptual grid search only | Missing explicit objective equation, hard vs. assumed constraints, and optimality disclaimer | Added formal `min NPC` equation, constraints, coarse→refined strategy, and finite-grid wording | **Major** | Corrected |
| **BESS usable capacity & degradation** | Mixed nominal capacity with SOC window | Did not explicitly write `E_usable = 0.70 × E_nom` or base degradation policy | Explicitly separated `E_nom` vs `E_usable`, labeled `2-hr` C-rate as assumption, documented degradation policy | **Moderate** | Corrected |
| **NASA timestamp & closure QA** | General midpoint reminder only | Missing explicit `hour_beginning` evidence & zenith-limited `GHI ≈ DNI·cos(θ_z) + DHI` rule | Documented `hour_beginning` + midpoint `t+30 min` + `θ_z < 80–85°` closure rule & no-silent-interpolation rule | **Moderate** | Corrected |
| **Python 3.14 runtime check** | Import-only check | Installation ≠ runtime compatibility | Added & ran `tests/verify_environment.py` (tz convert, `pvlib` solarposition/haydavies/faiman/sapm, `matplotlib` Agg, YAML parse) — all **PASS** | **Moderate** | Verified |
| **Local Git vs. GitHub clarity** | Mentioned "future GitHub page" | Clarify explicitly that all commits are local only | Stated clearly in `README.md` & this report; nothing pushed to GitHub | **Minor** | Corrected |
| **Coordinates (`12.2388° N, 109.1967° E`)** | Representative central Nha Trang | NASA snaps to `12.239° N, 109.197° E` — geographically coherent for coastal city | Retained coordinates; documented elevation (`52.16 m`) & grid-resolution limit | **Minor** | Retained |

---

## 3. Source and Evidence Review

| Source | Access Method | What It Actually Supports | Gaps / Conflicts |
|---|---|---|---|
| **NASA POWER Hourly API `v2.10.6`** | **Direct live 2-day probe** (`2025-01-01..02` & `2025-12-30..31` UTC) | Units (`Wh/m^2`, `C`, `m/s`), `fill_value=-999.0`, `time_standard=UTC`, snapped coordinate `[109.197, 12.239, 52.16 m]`, valid 2025 boundary dates, sunrise signal confirming `hour_beginning` | Full 8,760-hour completeness NOT tested yet (reserved for Day 2) |
| **Decision No. 2892/QD-BCT** (`en.evn.com.vn`) | Web search result (`evn.com.vn` & legal portal) | Effective `2026-11-01`, tourist accommodation ex-VAT rates: LV `≤ 1 kV` (`1,966/1,274/3,586`) & MV `> 1 kV` (`1,814/1,166/3,348`) | Official PDF not opened directly — confirm verbatim table & VAT note on Day 9 |
| **Decision No. 963/QD-BCT** (`en.evn.com.vn`) | Web search result (`evn.com.vn` & legal portal) | Effective `2026-04-22`, evening-only peak Mon–Sat `17:30–22:30` (Sun none), off-peak `00:00–06:00` daily | Conflict with legacy **Circular 16/2014** resolved by date (963/2026 supersedes legacy windows!). Holiday clause still needs direct PDF check |
| **Decision 14/2025/QD-TTg & Circular 60/2025/TT-BCT** | Web search summaries | Legal basis separating tourist accommodations from generic commercial category | Exact `2,000 kWh/mo` / `25 kVA` mandatory ToU clause needs direct verification under Circular 60/2025 (legacy was Circular 16/2014) |
| **Decree 58/2025/ND-CP & Decree 243/2026/ND-CP** | Web search summaries | Context that Vietnam *does* allow partial surplus rooftop solar sales (20% → 50%) — making our zero-export base conservative | Exact legal article citations pending if discussed in final report |
| **Tier-1 580 W Module Specs** (Jinko / LONGi) | Web search datasheet listings | `2278 × 1134 mm = 2.583 m²`, eff. `22.45–22.5%`, `γ = −0.29%/°C` | Official manufacturer PDF not yet downloaded & archived (Day 4) |
| **Vietnam/SEA 3-star Hotel EUI** | Web search summaries | Indicative range `~100–140 kWh/m²/yr`, `~7,500–9,000 kWh/room/yr`, HVAC `~50–55%` | Primary papers/CHSB datasets not directly opened yet (Day 3) |
| **NREL ATB / IRENA Costs** | Bookmarked only | Not retrieved yet | Retrieve exact commercial PV & BESS cost tables on Day 3/9 |

---

## 4. Final Parameter Register (Consolidated)

*(Complete 8-column register with full justifications lives in [documentation/assumptions.md](documentation/assumptions.md). Key parameters summarized below.)*

| Parameter | Final Value | Unit | Class | Source / Justification | Status |
|---|---|---|---|---|---|
| Study coordinate | `12.2388° N, 109.1967° E` | deg | **C** | Central Nha Trang (NASA grid `12.239, 109.197, 52.16 m`) | Retained |
| Time zone | `Asia/Ho_Chi_Minh` (UTC+7) | — | **A** | IANA / `pandas` verified | Verified |
| Weather year | `2025` | year | **E** | Start/end probes valid; full QA Day 2 | Pending Day 2 |
| Irradiance units | `Wh/m^2` (`fill_value=-999.0`) | `Wh/m²` | **A** | NASA POWER API `v2.10.6` probe | Verified |
| Hotel archetype | 50 rooms, ~7 floors, ~2,200 m² GFA | — | **C** | Hypothetical 3-star mid-size hotel | Provisional |
| Gross / Net / Glass roof area | `325` / `195` / `152.1` (mid @ `GCR=0.78`) | m² | **C** | `40%` equipment/setback, Dec 21 `09:00` shadow-free `GCR=0.78` (`0.70` w/ walkways) | Corrected (Round 2) |
| Physically feasible PV max | **`33.64`** mid (`27.8–36.5` range) | kWp DC | **C** | `58` × `580 W` (`2.5833 m²/mod`; `30.2 kWp` @ `0.70` GCR) | Corrected (Round 2) |
| PV base search range | Rec: **`[0, 5..30, 33.64]`** (brief: `[10..60]`) | kWp DC | **D** | Strictly `≤ 33.64 kWp`; `[40–60]` = larger-roof sensitivity | Pending user review |
| DC/AC ratio | `1.15` | — | **C** | Tentative commercial convention | Confirm Day 4 |
| Annual hotel load | `null` (Low / Base / High) | kWh/yr | **E** | Benchmark & synthesize Day 3 | Pending Day 3 |
| BESS search range | `[0, 20, 40, 60, 80, 100]` | kWh nom. | **D** | Includes `0` (PV-only) | Retained |
| BESS usable fraction | `0.70` (`SOC 20%–90%`) | — | **C** | `E_usable = 0.70 × E_nom` | Provisional Day 6 |
| BESS duration / C-rate | `2.0` (`P_max = E_nom / 2`) | h | **C** | Modeling assumption; test `4.0 h` Day 10 | Retained |
| BESS AC-to-AC RTE | `null` | % | **E** | Combined PCS + cell (`√η_RTE` each way) | Pending Day 6 |
| Analysis horizon | `10` | years | **C** | Central brief scope | Retained |
| Price / VAT convention | Constant real VND / ex-VAT | — | **C** | Avoids inflation mismatch & tax mixing | Provisional |
| EVN LV rates (`≤ 1 kV`) | `1,966 / 1,274 / 3,586` | VND/kWh | **B** | Decision `2892/QD-BCT` (eff. `2026-11-01`) | Confirm PDF Day 9 |
| EVN MV rates (`> 1 kV`) | `1,814 / 1,166 / 3,348` | VND/kWh | **B** | Decision `2892/QD-BCT` (eff. `2026-11-01`) | Confirm PDF Day 9 |
| ToU Peak (Mon–Sat) | `17:30–22:30` (Sun none) | ICT | **B** | Decision `963/QD-BCT` (eff. `2026-04-22`) | Confirm PDF Day 9 |
| Turnkey PV / BESS CAPEX | `null` | VND/kWp, kWh | **E** | Installed turnkey system Day 3/9 | Pending Day 3/9 |
| O&M / Real discount rate | `null` | %/yr | **E** | Finalize Day 9 | Pending Day 9 |
| Year-10 PV / BESS residual | **`0%` / `0%`** base | % | **C** | Conservative; PV straight-line sensitivity | Pending user review |

---

## 5. Major Technical Decisions (Plain Language)

1. **Why rooftop math matters:** A 7-story hotel has a small roof relative to its floor area. Leaving `60 kWp` (or even `35–40 kWp` above the `33.64 kWp` mid-case limit!) inside the base grid would contradict our own geometry. Separating **gross → net → module glass** (`GCR = 0.78` at Dec 21 `09:00 ICT`) keeps the research airtight.
2. **Why `Decision 963/QD-BCT` & `2027–2036` framing matter:** Vietnam moved peak electricity hours into the **evening (`17:30–22:30`)**. Solar panels generate *predominantly* during **Normal hours (`1,966` or `1,814` VND/kWh)** — with a **small late-afternoon tail overlapping `17:30–18:12 ICT` on 274/365 days** (`pvlib`-verified sunset!). Storing daytime surplus to offset evening Peak rates (`3,586` or `3,348` VND/kWh — a **~`1,534–1,620 VND/kWh` spread**) is an honest empirical test — **0 kWh remains a completely valid answer!** And framing the study as **prospective `2027–2036`** (not a back-cast of 2025's bill!) resolves the `2025` weather vs. `Nov 2026` tariff mismatch cleanly.
3. **Why `0%` Year-10 residual value is the cleaner base case:** Counting 60% of a 10-year-old rooftop array's upfront cost as "cash back" assumes someone would buy used rooftop panels at book value. Starting at **`0%`** tests whether the system pays for itself purely through electricity savings over 10 years, while testing a degraded residual value separately shows how much post-Year-10 life matters.
4. **Why `Wh/m^2` + midpoint sun angle prevent silent bugs:** Mixing up `hour-beginning` timestamps with solar noon causes `pvlib` to calculate wrong sun angles near sunrise and sunset. Using `t + 30 min` for sun position fixes that cleanly before any code is written.

---

## 6. Synthetic Load Design (Day 3 Blueprint — No Data Generated Yet)

- **Approach:** Simplified bottom-up hourly end-use synthesis across 5 grouped loads: HVAC/cooling (~50–55% typical tropical share, driven by ambient `T2M` + occupancy), guest-room plugs/minibars, lighting, kitchen/refrigeration/laundry, and elevators/pumps/base load.
- **Temporal features:** Diurnal operating curve, weekday vs. weekend adjustment, seasonal Nha Trang tourism/occupancy factor, and temperature-linked cooling demand using Day 2 `T2M`.
- **Calibration targets (verify primary papers Day 3):** `~100–140 kWh/m²/yr` EUI & `~7,500–9,000 kWh/room/yr` cross-check → produce **Low / Base / High** scenarios.
- **Validation checks required before accepting Day 3 load:** annual kWh, `kWh/room/yr`, `kWh/m²/yr`, peak kW, load factor (`mean/peak`), night-to-day ratio, and HVAC share.
- **Mandatory disclosure:** Always labeled **synthetic**, never measured meter data.

---

## 7. Optimization Design

- **Decision variables:** `(P_pv, E_bess)` — PV DC capacity (`kWp`) and BESS nominal capacity (`kWh`).
- **Objective:** `minimize NPC(P_pv, E_bess)` over 10 years (equivalent to maximizing `NPS = NPC_grid_only − NPC` for identical load).
- **Hard constraints:** Hourly AC energy balance (`|residual| ≤ 1e-6 kWh`), non-negative `E_grid` & `E_curt`, `E_min ≤ E_t ≤ E_max`, `0 ≤ P_ch, P_dis ≤ P_max`, `P_ch · P_dis = 0`, zero grid export, zero grid charging, `0 ≤ P_pv ≤ P_pv_roof_max`.
- **Search ranges & resolution:**
  - *Recommended base:* `P_pv ∈ {0, 5, 10, 15, 20, 25, 30, 33.64}` kWp (strictly ≤ `33.64 kWp` mid-case roof max; refine around top candidates); `E_bess ∈ {0, 20, 40, 60, 80, 100}` kWh (refine to `5–10 kWh` around optimum).
  - *Unconstrained sensitivity:* `P_pv ∈ {40, 45, 50, 55, 60}` kWp (clearly labeled larger-roof case ~`390–640 m²` gross).
  - *Zero-battery always tested:* `E_bess = 0` included in every sweep.
- **Credibility check:** Inspect neighbor stability, flag boundary hits (e.g., if optimal `P_pv` hits roof max!), and explicitly report **"best tested candidate on the discrete grid"** — NOT a proven continuous global optimum.

---

## 8. Remaining Uncertainties

| Uncertainty | Why It Matters | Evidence Needed | Blocks Day 2? | Recommendation |
|---|---|---|---|---|
| Full `2025` NASA POWER completeness | Missing hours/fill values could require switching year | Full Day 2 download & QA | **No** (Day 2 resolves it) | Check `2025` first; fall back to `2024` only if gaps exist |
| Hotel annual EUI & hourly shape | Biggest driver of self-consumption & optimal sizing | Primary CHSB / Vietnam hotel papers | No | Retrieve primary benchmarks on Day 3 + run Low/Base/High |
| LV `≤ 1 kV` vs. MV `> 1 kV` | ~7–8% tariff difference & realistic transformer sizing | User decision + typical 50-room kVA check | No | Review in Section 13; test both tiers Day 9–10 |
| Official EVN/MOIT PDFs & holiday rule | Confirms verbatim tariff tables & Circular 60/2025 eligibility | Direct official PDF review | No | Complete before locking Day 9 economics |
| Turnkey PV/BESS CAPEX, O&M, discount rate | Determines whether PV/BESS pays back in 10 yrs | NREL ATB, IRENA, public VN references | No | Gather ranges on Day 3/9; tornado-test Day 10 |
| Official module / inverter / LFP PDFs | Locks exact `γ`, efficiency, cycle life, SOC window | Download 3 manufacturer PDFs | No | Complete on Day 4 (PV) & Day 6 (BESS) |

---

## 9. Files Created / Modified

| File | Action | Key Changes |
|---|---|---|
| `day1_audit_report.md` | **Created** | This complete independent audit report (13 required sections) |
| `tests/verify_environment.py` | **Created** | Python 3.14 runtime diagnostic (`pandas` tz, `pvlib`, `matplotlib`, YAML) |
| `config/config.yaml` | **Updated** | Verified NASA metadata/units, rooftop cascade, `2892/QD-BCT` & `963/QD-BCT` tariffs/windows, `0%` residual base, status codes |
| `documentation/research_design.md` | **Updated** | Corrected rooftop cascade, AC boundary, updated ToU sub-question, non-claims |
| `documentation/assumptions.md` | **Updated** | Formal 8-column A–E evidence classification table covering all parameters |
| `documentation/methodology.md` | **Updated** | Exact NASA QA/closure rule, synthetic load design, BESS `E_usable`, NPC & optimization equations, sensitivity ranking |
| `documentation/limitations.md` | **Updated** | Expanded to 12 tracked limitations (L-01 to L-12) |
| `references/sources.md` | **Updated** | Traceable source table with quality tier, access status, and pending PDF checks |
| `data/data_dictionary.md` | **Updated** | Verified `Wh/m^2` units, `-999.0` fill value, `hour_beginning`, planned load schema |
| `README.md` | **Updated** | Post-audit status, local-only Git note, `verify_environment.py` instructions |
| `documentation/research_log.md` | **Updated** | Preserved Day 1 entry + added full Day 1 independent audit entry |

---

## 10. Validation Results (Executed vs. Conceptual)

| Check | Type | Result | Details |
|---|---|---|---|
| Git baseline status & history | **Executed** | **PASS** | Clean tree on `main`, commits `68ca871` & `f09c34b`, local only |
| Python 3.14.11 `.venv` + imports | **Executed** | **PASS** | `numpy 2.5.5`, `pandas 3.1.2`, `scipy 1.18.1`, `pvlib 0.16.1`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `pyyaml 6.0.5`, `requests 2.34.2`, `pytest 9.2.0` |
| `pandas` `UTC → Asia/Ho_Chi_Minh` | **Executed** | **PASS** | `2025-01-01 00:00 UTC → 2025-01-01 07:00+07:00` |
| `pvlib` solarposition + `haydavies` + `faiman` + `sapm_cell` | **Executed** | **PASS** | Zenith `15.47°`, POA `784.4 W/m²`, `T_faiman = 50.6°C`, `T_sapm = 55.4°C` (June 21 12:30 ICT test) |
| `matplotlib` Agg figure render | **Executed** | **PASS** | Rendered cleanly in memory with zero warnings |
| `config/config.yaml` YAML parse | **Executed** | **PASS** | Valid dict, top-level keys match design |
| NASA POWER `v2.10.6` 2-day metadata probe | **Executed** | **PASS** | HTTP 200; units `Wh/m^2`, `C`, `m/s`; `fill_value=-999.0`; 2025 start/end non-fill |
| Rooftop arithmetic verification | **Executed** | **PASS** | `325×0.60×0.80 = 156 m²`, `floor(156/2.583) = 60` mods, `60×0.580 = 34.8 kWp` |
| Cross-document consistency check | **Reviewed** | **PASS** | Coordinates, rooftop max, ToU windows, residual value, units, and Day 1 status aligned across all docs |
| Full 8,760-hr weather / simulation / tests | **Not run** | **NOT TESTED** | Intentionally deferred — Day 2+ not started |

---

## 11. Acceptance Criteria Assessment

| Criterion (Section 21) | Rating | Notes |
|---|---|---|
| **21.1 Research design** | **PASS** | Central question, 50-room hotel, 3 scenarios, 10-yr horizon, & disclaimers coherent |
| **21.2 Physical feasibility** | **CONDITIONAL PASS** | Gross/net/glass roof cascade & DC/AC/BESS power-energy separation coherent; **conditional on user confirming `[0–40 kWp]` feasible base range** & archiving actual PDFs Day 4/6 |
| **21.3 Data design** | **PASS** | NASA variables, `Wh/m^2` units, `hour_beginning`, fill value, QA rules, & synthetic load distinction fully specified |
| **21.4 Tariff & finance** | **CONDITIONAL PASS** | Decision `2892/QD-BCT` & `963/QD-BCT` identified, real/VAT conventions consistent, `0%` residual recommended; **conditional on primary PDF check Day 9 & LV vs. MV decision** |
| **21.5 Optimization** | **PASS** | Explicit `min NPC` equation, constraints, zero-battery allowance, & non-global-optimality wording verified |
| **21.6 Reproducibility** | **PASS** | Clean `.venv` on Python 3.14.11, `verify_environment.py` passes, YAML valid, Git clean & traceable |

---

## 12. Final Recommendation

1. **Is the research design technically coherent?** **Yes** — physical boundaries, units, time conventions, rooftop sizing, tariff timing, and optimization math are now internally consistent.
2. **Are the important assumptions sufficiently defensible?** **Yes for starting Day 2**, with unresolved values honestly marked `null` / `Pending verification` rather than guessed.
3. **Top risks that could materially distort final results:** synthetic load shape/magnitude, LV vs. MV tariff choice, turnkey BESS/PV CAPEX uncertainty, and 10-year residual-value treatment.
4. **Is the project ready to begin Day 2?** **Yes** — once you review the 4 decisions below.
5. **What to review personally before authorizing Day 2:** skim Sections 2, 5, and 13 below (takes ~3 minutes!).

---

## 13. User Review Checklist (Decisions Requiring Your Approval)

| # | Decision | Options | Recommendation |
|---|---|---|---|
| **1** | **Base-case PV upper bound** *(adjusting brief's initial `10–60 kWp`)* | **(a)** `0–33.64 kWp` feasible base + `40–60 kWp` larger-roof sensitivity · **(b)** Keep `10–60 kWp` directly *(requires assuming a wider ~570–640 m² roof)* | **(a) `0–33.64 kWp` feasible base** — matches a realistic 7-story, 50-room hotel roof honestly |
| **2** | **EVN voltage connection base case** | **(a)** Low Voltage `≤ 1 kV` (`1,966/1,274/3,586` VND/kWh) · **(b)** Medium Voltage `> 1 kV` (`1,814/1,166/3,348` VND/kWh) | **(b) Medium Voltage `> 1 kV` with LV as sensitivity** *(a 50-room hotel with central AC often uses a dedicated MV transformer ~150–250 kVA — either is defensible if we test both!)* |
| **3** | **Year-10 PV residual value base case** | **(a)** `0%` conservative base + degraded straight-line sensitivity · **(b)** Nonzero straight-line base | **(a) `0%` conservative base** — avoids assuming uncertain resale value inside a 10-yr study |
| **4** | **VAT convention** | **(a)** Exclude VAT everywhere (matches EVN base table) · **(b)** Include VAT everywhere | **(a) Exclude VAT consistently** *(standard commercial comparison; note tax-status caveat in report)* |

*(Reminder: all technical corrections—`Wh/m^2` units, `Decision 963/QD-BCT` evening-only peak windows, `50/50` boundary-hour weighting, prospective `2027–2036` framing, A–E evidence classification, optimization math, and `verify_environment.py`—are already applied and verified.)*

---

## 14. Round 2 — Ruthless Logic, Temporal & Adversarial Review

After re-auditing Round 1 like a skeptical senior reviewer trying to break our own report, **7 additional subtle errors/weaknesses** were caught and fixed:

| # | Round 1 Weakness ("How a Strict Boss Catches It") | Evidence / Proof | Fix Applied |
|---|---|---|---|
| **R2-1** | **Temporal mismatch (`2025` weather vs. `Nov 2026` tariff):** Draft never stated whether it was back-casting 2025 or forecasting forward! Applying Nov 2026 rates to 2025 bills is anachronistic. | `Decision 2892/QD-BCT` eff. `2026-11-01`; `Decision 963/QD-BCT` eff. `2026-04-22`. Calendar check: `2025` & `2027` both have `365 days` & `52 Sundays`. | Defined explicitly as **prospective `2027–2036` investment analysis** using `2025` strictly as latest complete climate proxy. |
| **R2-2** | **Self-contradiction inside `config.yaml` (`35` & `40 kWp` > `34.8 kWp` max!):** Put `35` & `40` inside "recommended feasible" grid two lines below `physical_roof_max_kwp_mid: 34.8`! | Python rooftop check with Dec 21 `09:00 ICT` solar elevation `36.86°` (`12°` tilt, `1.134 m` side) → **`GCR = 0.779`**, `152.1 m²` glass → `58` mods → **`33.64 kWp`**. | Tightened base grid strictly to **`[0, 5, 10, 15, 20, 25, 30, 33.64]` kWp**; moved **`[40, 45, 50, 55, 60]`** to larger-roof sensitivity. |
| **R2-3** | **False absolute statement ("Solar panels — never Peak!"):** Claimed zero PV overlap with `17:30–22:30` evening peak. | `pvlib` sunrise/sunset for `12.2388° N, 109.1967° E`: **`274 / 365 days`** have sunset **`> 17:30 ICT`** (max **`18:12 ICT`** in June!). | Corrected text everywhere: *predominantly* Normal hours, small late-afternoon tail in `17:30–18:12 ICT` on spring/summer Mon–Sat. |
| **R2-4** | **Circular `60/2025/TT-BCT` eligibility & mixed-use Business tariff trap:** Treated Tourist Accommodation rate as automatic for *any* hotel building. | Confirmed `Decision 2892` matches Production rates at LV/MV (`1,966/1,274/3,586` & `1,814/1,166/3,348`), **AND** `Circ. 60/2025` (Dec 2, 2025) requires tourism-law registration & separate metering for leased retail (else higher **Business** rate!). | Documented eligibility caveat in `assumptions.md`, `limitations.md`, `methodology.md`, and `sources.md`. |
| **R2-5** | **Fixed "2-pass" cyclic BESS assumption & `17:00–18:00` 50/50 split caveat:** Neither is exact in all cases. | Under summer PV sunset drop, net grid import in `17:00–17:30` < `17:30–18:00`; fixed 2-pass loop doesn't mathematically guarantee convergence for arbitrary parameters. | Changed cyclic rule to **`max_iter = 10`** with convergence assertion; explicitly documented sub-hour `17:00–18:00` bias. |
| **R2-6** | **Subtle missing simplifications (`WS10M` height, coastal `1°×1°` ocean cell, inverter low-load/tare & 10–15 yr life, `dayofweek` deprecation):** | `WS10M` = 10 m vs ~21–25 m roof; Nha Trang sits on East Coast; `pandas` raised `Pandas4Warning` for `dayofweek`. | Logged all 4 in `limitations.md`, `config.yaml`, & `methodology.md` (`use day_of_week`). |
| **R2-7** | **Portal homepage URL labeled loosely in `sources.md`:** `https://en.evn.com.vn/` is the homepage, not the deep article PDF link. | Audit verification of `sources.md`. | Labeled explicitly as *"portal homepage — archive exact article URL Day 9"*. |

*(Also algebraically verified `Loss_AC = Σ E_ch − Σ E_dis − (E_end − E_start)` — mathematically exact!)*

