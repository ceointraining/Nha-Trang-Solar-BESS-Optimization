# Research Log

This log records daily progress, engineering concepts learned, decisions, errors, and next steps across the 12-day project.

---

## Day 1 — 2026-12-19 | Research Design & Project Setup

- **Target time:** ~3 hours (setup + design phase)
- **Tasks completed:**
  - Verified local environment (`Python 3.14.11`, `pip 26.3`, `Git 2.56.1.windows.2`) and configured Git identity (`Ame`, branch `main`).
  - Created clean repository structure at `D:\Grade 12\NhaTrang-Solar-BESS-Optimization` (separate from Python's system files in `D:\Grade 12\`).
  - Formalized the research question, 6 sub-questions, 50-room hotel scenario, roof-area feasibility check, AC-side system-boundary diagram, Scenarios A/B/C, and technical/economic metrics in `documentation/research_design.md`.
  - Created the initial Assumptions Register (`documentation/assumptions.md`) with strict source-integrity tags (`RETRIEVED`, `PUBLISHED`, `ESTIMATED`, `ASSUMED`, `SYNTHETIC`, `TBD`).
  - Created `documentation/methodology.md`, `documentation/limitations.md`, `config/config.yaml`, `data/data_dictionary.md`, `references/sources.md`, `.gitignore`, and starter `README.md`.
  - Created `.venv` virtual environment and verified clean imports for `pandas 3.1.2`, `numpy 2.5.5`, `scipy 1.18.1`, `requests 2.34.2`, `pvlib 0.16.1`, `matplotlib 3.11.2`, `seaborn 0.13.2`, `pyyaml 6.0.5`, `pytest 9.2.0`, and `jupyter 1.1.1`. Saved pinned `requirements.txt`.
- **Engineering concepts covered:**
  - Common **AC-side energy boundary** (avoiding DC/AC mixing errors).
  - Difference between **Solar Self-Consumption Ratio (SCR)** and **Energy Self-Sufficiency Ratio (SSR)**.
  - Why **interval-midpoint timestamps** matter for solar angle calculations.
  - Why a **10-year NPC window** needs careful Year-10 residual-value treatment for 25-year PV panels.
  - Why a **virtual environment (`.venv`)** isolates project dependencies.
- **Assumptions added (proposed defaults — open for review):**
  - Coordinates `12.2388° N, 109.1967° E`, target year `2025`, 3-star 50-room hotel (`~300–350 m²` usable roof), Low Voltage base case (`≤ 1 kV`), real-price framework (ex-VAT provisional), straight-line PV residual value (`60%` at Year 10, `0%` sensitivity).
- **Errors / issues encountered:**
  - Initially `py --version` reported `No installed Python found!` while `python --version` worked (`D:\Grade 12\python.exe`). Resolution: use `python` directly throughout scripts and docs.
  - Sandbox denied writes outside workspace (`D:\Grade 12\`), resolved using elevated file commands; recommendation: set `D:\Grade 12\NhaTrang-Solar-BESS-Optimization` as the active Antigravity workspace.
- **Remaining limitations / open items:**
  - Verify exact `2025` NASA POWER hourly availability on Day 2.
  - Verify live EVN tourist accommodation tariff decision & ToU hours on `en.evn.com.vn`.
  - Confirm Ame's approval or edits to the 6 proposed Day 1 defaults.
- **Next steps (Day 2):**
  - Write `src/data_fetch.py` to pull NASA POWER hourly UTC data (`±2 day` buffer), convert to `Asia/Ho_Chi_Minh`, trim to exact local calendar year, save raw + processed files, and start recording EVN tariff details.
