# Limitations Register

**Project:** `NhaTrang-Solar-BESS-Optimization`  
**Last updated:** 2026-12-19 (Day 1)

This register tracks known scientific, data, modeling, and economic limitations honestly from Day 1 onward.

| ID | Category | Limitation | Potential Impact | Mitigation / Handling |
|---|---|---|---|---|
| L-01 | Weather data | **Coarse spatial resolution** of NASA POWER (satellite solar ~1° × 1°, meteorological MERRA-2 ~0.5° × 0.625°). | Smooths out hyper-local coastal cloud cover and sea-breeze effects in Nha Trang. | Document exact grid resolution; state clearly in report. |
| L-02 | Weather data | **Single calendar year** used for base simulation. | One unusually sunny or cloudy/El Niño year can shift PV yield slightly. | Document study year explicitly; optional multi-year check if time allows. |
| L-03 | Building load | **Synthetic electricity demand** (not actual hotel utility-meter data). | Load shape/magnitude strongly affects self-consumption and optimal sizing. | Ground with published benchmarks (CHSB) + run Low / Base / High demand scenarios. |
| L-04 | System scope | **Zero grid export** assumed in base case (surplus PV curtailed). | Conservative relative to Vietnam's self-consumption surplus-sale decrees (Decree 58/2025 & 243/2026). | Clearly state regulatory context; discuss as future work / optional extension. |
| L-05 | BESS model | **Simplified energy-bucket SOC model** (no detailed cell voltage, temperature-dependent degradation, or inverter standby draw). | Slightly optimistic or idealized battery behavior; aging effects omitted unless modeled simply. | Acknowledge in report; test RTE & replacement-timing sensitivities on Day 10. |
| L-06 | Economics | **10-year evaluation window** is shorter than PV array lifetime (~25 years). | Without residual value, PV looks artificially expensive; with assumed residual value, result depends on depreciation choice. | Report straight-line residual value base case AND `0%` residual-value sensitivity. |
| L-07 | Economics | **No kW peak-demand charge** assumed unless confirmed applicable in EVN tourist tariff. | If any demand fee applies in real commercial contracts, BESS peak-shaving value could be underestimated. | Verify tariff structure directly on `en.evn.com.vn` before finalizing Day 9. |
| L-08 | Installation | **No 3D shading or structural roof survey** (hypothetical hotel). | Real chimneys, neighboring buildings, salt-mist corrosion, and roof tilt limits can reduce real output. | Include reasonable system losses and explicitly disclaim construction readiness. |
