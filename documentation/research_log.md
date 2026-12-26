# Research Log

This log records daily progress, engineering concepts learned, decisions, audit corrections, errors, and next steps across the 12-day project.

---

## Day 1 — 2026-12-19 | Research Design & Project Setup

- **Target time:** ~3 hours (setup + design phase)
- **Tasks completed:**
  - Verified local environment (`Python 3.14.11`, `pip 26.3`, `Git 2.56.1.windows.2`) and configured Git identity (`Ame`, branch `main`).
  - Created clean repository structure at `D:\Grade 12\NhaTrang-Solar-BESS-Optimization` (separate from Python's system files in `D:\Grade 12\`).
  - Formalized the research question, 6 sub-questions, 50-room hotel scenario, AC-side system-boundary diagram, Scenarios A/B/C, and technical/economic metrics in `documentation/research_design.md`.
  - Created initial `assumptions.md`, `methodology.md`, `limitations.md`, `config/config.yaml`, `data/data_dictionary.md`, `references/sources.md`, `.gitignore`, and starter `README.md`.
  - Created `.venv` virtual environment and verified clean imports for `pandas 3.1.2`, `numpy 2.5.5`, `scipy 1.18.1`, `requests 2.34.2`, `pvlib 0.16.1`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `pyyaml 6.0.5`, `pytest 9.2.0`, and `jupyter 1.1.1`. Saved pinned `requirements.txt`.
- **Errors / issues encountered:**
  - `py --version` reported `No installed Python found!` while `python --version` worked (`D:\Grade 12\python.exe`). Resolution: use `python` directly.
  - Sandbox denied writes outside workspace (`D:\Grade 12\`), resolved with elevated commands; recommendation: set project directory as active Antigravity workspace.

---

## Day 1 (Independent Technical Audit) — 2026-12-19

- **Baseline checkpoint:** Clean working tree at commit `f09c34b`.
- **Key corrections made (see `day1_audit_report.md` for full table):**
  1. **Rooftop area vs. PV range (CRITICAL):** Original draft labeled `300–350 m²` as "usable clear roof area" fitting `50–70 kWp`. Corrected to `300–350 m²` *gross* roof → `~180–210 m²` net usable zone (after 40% equipment/setback deduction) → `~144–168 m²` pure module glass (80% packing factor) → **`~31.9–37.7 kWp`** (`~34.8 kWp` mid) using real 580 W Tier-1 module dimensions (`2.583 m²`). Recommended feasible base range `0–40 kWp` (keeping `45–60 kWp` as unconstrained sensitivity, **pending user review**).
  2. **NASA POWER units & metadata (CRITICAL):** Live 2-day probe to API `v2.10.6` showed irradiance units are **`Wh/m^2`** (NOT `W/m²`, though numerically equal to hourly average W/m² over `Δt = 1 h`), `fill_value = -999.0`, sources `MERRA2 / SYN1DEG / POWER`, returned grid `[109.197, 12.239, 52.16 m]`, and `2025` start/end dates return valid data.
  3. **Vietnam ToU clock schedule (CRITICAL):** Verified **Decision 963/QD-BCT** (eff. `2026-04-22`, under Dec. `14/2025/QD-TTg`) abolished midday peak and set **evening-only peak Mon–Sat `17:30–22:30` (Sun none)**, off-peak `00:00–06:00` daily. Added **50/50 time-proportioned weighting** for boundary hours `17:00–18:00` & `22:00–23:00`.
  4. **EVN tourist accommodation rates (MAJOR):** Recorded **Decision 2892/QD-BCT** (eff. `2026-11-01`, ex-VAT): LV `≤ 1 kV` (`1,966 / 1,274 / 3,586`) and MV `> 1 kV` (`1,814 / 1,166 / 3,348` VND/kWh). Flagged LV vs. MV selection for **user review** (50-room hotel may plausibly use MV transformer) and marked primary PDF check + Circular 60/2025 eligibility clause pending for Day 9.
  5. **Year-10 PV residual value (MAJOR):** Flipped recommended base case from `60%` straight-line to conservative **`0%`**, keeping degraded straight-line PV residual value as a sensitivity (**pending user review**).
  6. **Formalized frameworks:** Upgraded `assumptions.md` to A–E evidence classification (8 columns), `sources.md` to traceable source register, `methodology.md` with explicit NPC optimization formulation, load synthesis design, BESS usable-capacity equation, and irradiance closure check.
  7. **Runtime verification:** Created and passed `tests/verify_environment.py` on `Python 3.14.11` (`pandas` UTC→ICT tz, `pvlib` solarposition + `haydavies` + `faiman` + `sapm_cell`, `matplotlib` Agg render, `config.yaml` YAML parse).
- **Remaining uncertainties:** Full 8,760-hr `2025` NASA POWER QA (Day 2), primary hotel EUI papers (Day 3), official module/inverter/LFP PDFs (Days 4 & 6), official EVN/MOIT PDF checks + holiday rule + turnkey CAPEX/O&M/discount rate (Day 9).
- **Next steps:** Wait for Ame's review of `day1_audit_report.md` and the 4 user-review decisions before starting **Day 2**.

---

## Day 1 (Round 2 Ruthless Logic & Temporal Audit) — 2026-12-19

- **Trigger:** User requested a strict adversarial second pass ("pretend a very strict boss will fire you if any error slips through").
- **Seven subtle errors/weaknesses caught and fixed:**
  1. **Temporal mismatch:** Explicitly framed the study as a **prospective `2027–2036` investment analysis** using late-2026 tariffs (`2892/QD-BCT`, `963/QD-BCT`) and `2025` strictly as latest complete climate proxy (verified both `2025` & `2027` have 365 days & 52 Sundays).
  2. **Internal `config.yaml` contradiction (`35, 40 kWp > 34.8 kWp`):** Computed Dec 21 `09:00 ICT` shadow-free `GCR = 0.779` at `12.24° N` (`12°` tilt, `1.134 m` side) → `152.1 m²` glass → `58` mods → **`33.64 kWp` mid** (`27.8–36.5` range; `30.2 kWp` @ `0.70` GCR). Tightened base grid strictly to `[0, 5, 10, 15, 20, 25, 30, 33.64] kWp`; moved `[40..60]` to larger-roof sensitivity.
  3. **False absolute ("never Peak!"):** Verified via `pvlib` that **`274 / 365` days** in Nha Trang have sunset **`> 17:30 ICT`** (max **`18:12 ICT`** in June). Corrected report text everywhere.
  4. **Circular `60/2025/TT-BCT` eligibility & mixed-use Business tariff trap:** Verified `2892/QD-BCT` matches Production parity at LV & MV, **and** tourism-law registration + separate retail metering are required (else higher Business rate!).
  5. **Fixed 2-pass cyclic loop & `17:00–18:00` 50/50 split caveat:** Upgraded cyclic rule to `max_iter = 10` with convergence check; documented sub-hour PV sunset drop bias.
  6. **Missing simplifications & Pandas 4 warning:** Added `WS10M` vs. roof height, coastal `1°×1°` ocean cell, inverter low-load/night tare & 10–15 yr lifetime, and noted `day_of_week` instead of deprecated `dayofweek`.
  7. **Source URL precision:** Marked `en.evn.com.vn` explicitly as portal homepage (exact article URLs to archive Day 9).
- **Also verified algebraically:** `Loss_AC = Σ E_ch − Σ E_dis − (E_end − E_start)` is exact.
