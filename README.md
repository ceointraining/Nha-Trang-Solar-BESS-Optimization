# NhaTrang-Solar-BESS-Optimization

Independent hourly energy-systems modeling and 10-year techno-economic optimization of a grid-connected **solar PV + battery energy storage system (BESS)** for a hypothetical 50-room commercial hotel in **Nha Trang, Khánh Hòa, Vietnam**.

> **Status:** Day 1 **post-audit baseline complete** — see [day1_audit_report.md](day1_audit_report.md). Day 2 (full NASA POWER download & QA) has **not started yet**.  
> **Git status:** All commits are **local only** (not yet pushed to GitHub).

---

## Research Question

> *"With Nha Trang's solar irradiance and temperature conditions, what combination of PV capacity (kWp) and battery storage capacity (kWh) best reduces grid electricity costs over 10 years for a medium-sized commercial hotel?"*

## Important Scope & Research Integrity Notes

- **Independent educational research**, NOT a construction-ready engineering design and NOT a study of any real named hotel.
- The hotel electricity-demand profile will be **synthetic** and explicitly distinguished from measured utility-meter data.
- Base case assumes **zero grid export** and **no grid-to-battery charging** (conservative self-consumption boundary).
- A zero-battery (`0 kWh`) optimum or a payback `> 10 years` are completely valid research findings.

## Key Verified Data & Policy Sources

- **Solar & Weather Data:** [NASA POWER Hourly API](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) (`v2.10.6`, `time-standard=UTC`, irradiance in `Wh/m^2`, `fill_value=-999.0`)
- **Electricity Tariffs & ToU Windows:** [EVN Vietnam](https://en.evn.com.vn/) — Decision `2892/QD-BCT` (eff. 2026-11-01, ex-VAT) & Decision `963/QD-BCT` (eff. 2026-04-22, evening-only peak Mon–Sat `17:30–22:30`) — *confirm official PDFs on Day 9*
- **Hotel Benchmarks:** [Cornell CHSB / Greenview](https://greenview.sg/chsb-index/) & [Hotel Footprints](https://www.hotelfootprints.org/)
- **Cost Benchmarks:** [NREL ATB](https://atb.nrel.gov/) & [IRENA Costs](https://www.irena.org/Costs)
- **PV Modeling Library:** [`pvlib 0.16.1`](https://pvlib-python.readthedocs.io/en/stable/user_guide/irradiance.html)

## Repository Structure

```text
NhaTrang-Solar-BESS-Optimization/
├── day1_audit_report.md      # Independent Day 1 technical audit & acceptance review
├── config/config.yaml        # Single source of truth for parameters & statuses
├── data/
│   ├── raw/                  # Unmodified NASA POWER downloads (Day 2)
│   ├── processed/            # Cleaned weather & synthetic load CSVs (Days 2–3)
│   └── data_dictionary.md
├── src/                      # Modular Python simulation code (Days 2–10)
├── notebooks/                # Exploration & learning notebooks
├── results/
│   ├── charts/               # Generated PNG figures
│   └── tables/               # Generated CSV summary tables
├── documentation/            # Research design, assumptions, methodology, limitations, log
├── research_report/          # Final technical report
├── references/sources.md     # Traceable source register
└── tests/
    └── verify_environment.py # Python 3.14 runtime & YAML config check
```

## Reproducibility & Environment Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python tests/verify_environment.py
```

*(Verified on **Python 3.14.11** — note: use `python`, not `py`, if `py` launcher does not detect the installation path.)*
