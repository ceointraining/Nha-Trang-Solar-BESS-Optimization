# NhaTrang-Solar-BESS-Optimization

Independent hourly energy-systems modeling and 10-year techno-economic optimization of a grid-connected **solar PV + battery energy storage system (BESS)** for a hypothetical 50-room commercial hotel in **Nha Trang, Khánh Hòa, Vietnam**.

> **Status:** Day 1 complete (research design, system boundary, assumptions register, and project setup). No simulation results have been generated yet.

---

## Research Question

> *"Under Nha Trang's solar irradiance and temperature conditions, what combination of solar PV capacity (kWp) and battery energy storage capacity (kWh) provides the most economically effective solution for reducing grid electricity costs over a 10-year period for a medium-sized commercial hotel?"*

## Important Disclaimer

- This is an **independent educational engineering research project**, NOT a construction-ready design and NOT a study of any real named hotel.
- The hotel electricity-demand profile will be **synthetic** and explicitly distinguished from measured utility-meter data.
- Base case assumes **zero grid export** and **no grid-to-battery charging** (conservative solar self-consumption boundary).

## Planned Data Sources

- **Solar & Weather Data:** [NASA POWER Hourly API](https://power.larc.nasa.gov/docs/services/api/temporal/hourly/) (`UTC` converted to `Asia/Ho_Chi_Minh`)
- **Electricity Tariffs:** [EVN Vietnam](https://en.evn.com.vn/) Tourist Accommodation Time-of-Use tariff *(to be verified live)*
- **Hotel Benchmarks:** [Cornell CHSB / Greenview](https://greenview.sg/chsb-index/)
- **Cost Benchmarks:** [NREL ATB](https://atb.nrel.gov/) & [IRENA Costs](https://www.irena.org/Costs)

## Repository Structure

```text
NhaTrang-Solar-BESS-Optimization/
├── config/config.yaml        # Central configuration & assumptions
├── data/
│   ├── raw/                  # Unmodified NASA POWER downloads
│   ├── processed/            # Cleaned weather & synthetic load CSVs
│   └── data_dictionary.md
├── src/                      # Modular Python simulation code
├── notebooks/                # Exploration & learning notebooks
├── results/
│   ├── charts/               # Generated PNG figures
│   └── tables/               # Generated CSV summary tables
├── documentation/            # Research design, assumptions, methodology, limitations, log
├── research_report/          # Final technical report
├── references/sources.md     # Verified citations & datasheets
└── tests/                    # Automated pytest validation checks
```

## Quick Setup (Windows PowerShell)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install pandas numpy requests pvlib matplotlib seaborn pyyaml pytest jupyter
```

*(Full reproduction commands will be added once simulation scripts are implemented.)*
