# Limitations Register (Post-Audit Baseline)

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Last updated:** 2026-12-19 (Day 1 independent audit)

| ID | Category | Limitation | Impact on Conclusions | Handling / Mitigation |
|---|---|---|---|---|
| L-01 | Weather data | **Coarse NASA POWER grid resolution** (`SYN1DEG` solar ~1°×1°, `MERRA2` met ~0.5°×0.625°; elevation `52.16 m`). | Smooths coastal cloud cover, shading, and sea-breeze cooling in Nha Trang. | Record exact returned coordinates; note clearly in report. |
| L-02 | Weather data | **Single calendar year (`2025`)** for base simulation. | One unusually sunny or cloudy year shifts annual PV yield slightly. | Document study year explicitly; optional multi-year check if time allows. |
| L-03 | Weather timing | **Hour-beginning convention** corroborated by probe, not yet confirmed across all 8,760 hours. | Half-hour sun-angle shift causes sunrise/sunset POA spikes if mishandled. | Use interval midpoint (`t + 30 min`) for solar position; validate sunrise/sunset symmetry on Day 2. |
| L-04 | Building load | **Synthetic electricity demand** (zero measured hotel meter data). | Load shape/magnitude directly governs self-consumption and optimal PV/BESS size. | Ground in literature ranges; run Low / Base / High demand + shape sensitivity; never claim measured data. |
| L-05 | Rooftop feasibility | **No architectural roof survey or 3D shading model** for hypothetical hotel. | Actual obstructions (salt mist, parapets, neighboring towers) reduce usable area/yield. | Transparent roof deduction cascade (`325 m²` gross → `~156 m²` module glass → `~34.8 kWp` mid); keep `45–60 kWp` separate. |
| L-06 | Tariff & law | **Pending primary-PDF confirmation** of Decisions 2892/QD-BCT, 963/QD-BCT, and Circular 60/2025/TT-BCT eligibility/holiday clauses; voltage level unknown. | LV vs. MV changes unit rates (~7–8%); holiday hours slightly alter annual bill. | Flag clearly as literature/EVN-published pending PDF review; test LV & MV scenarios on Day 9–10. |
| L-07 | System boundary | **Zero grid export & no grid-to-BESS charging** in base case. | Conservative relative to Vietnam Decree 58/2025 & Decree 243/2026 surplus-sale options. | Explain legal context; reserve surplus export/arbitrage for clearly separated optional future work. |
| L-08 | BESS modeling | **Simplified energy-bucket SOC model** (no detailed cell voltage, thermal derating, standby draw, or dynamic aging). | Slightly idealized battery round-trip behavior. | Document clearly; test RTE, 4-hr duration, and replacement/degradation sensitivities. |
| L-09 | Economics | **10-year horizon < 25-year PV lifetime.** | Setting residual value to `0%` is conservative and understates post-Year-10 PV benefit; nonzero residual adds assumption risk. | Use `0%` conservative base and degraded straight-line residual sensitivity. |
| L-10 | Economics | **VAT excluded & no kW peak-demand charge** modeled (pending final confirmation of EVN contract terms). | Hotels unable to recover input VAT face higher effective CapEx; if any demand charge applies, BESS value differs. | Keep VAT treatment strictly consistent; note hotel tax status limitation explicitly. |
| L-11 | Optimization | **Discrete finite grid search.** | Finds best tested candidate, not a proven continuous global optimum. | Coarse-to-refined grid + neighbor inspection + boundary-hit check. |
| L-12 | Equipment data | **Reference module/inverter/LFP PDFs not yet archived locally.** | Preliminary 580 W specs (`2.583 m²`, `-0.29%/°C`) come from secondary datasheet listings. | Download & verify official manufacturer PDFs before Day 4 (PV) and Day 6 (BESS). |
