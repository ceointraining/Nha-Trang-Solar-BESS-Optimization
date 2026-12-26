"""
WP4 — Independent Validator for Techno-Economic Assessment
Recalculates key billing, technical, arbitrage, financial, and sensitivity
relationships directly from raw inputs and generated CSVs.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def add_check(checks: list[dict[str, Any]], name: str, ok: bool, detail: str, level: str = "FAIL") -> None:
    checks.append({
        "check": name,
        "status": "PASS" if ok else level,
        "detail": detail,
    })


def main() -> None:
    cfg = load_yaml(PROJECT_ROOT / "config" / "wp4_economic_assumptions.yaml")
    io_cfg = cfg["io"]
    params = cfg["parameters"]
    tariff_cfg = cfg["tariff"]
    arb_cfg = cfg["alternative_tou_arbitrage"]

    checks: list[dict[str, Any]] = []

    master = pd.read_csv(PROJECT_ROOT / io_cfg["master_input_csv"])
    pv_df = pd.read_csv(PROJECT_ROOT / io_cfg["pv_input_csv"])
    wp3_sum = pd.read_csv(PROJECT_ROOT / io_cfg["wp3_scenario_summary_csv"])
    econ_df = pd.read_csv(PROJECT_ROOT / io_cfg["scenario_economics_csv"])
    cf_df = pd.read_csv(PROJECT_ROOT / io_cfg["annual_cash_flows_csv"])
    sens_df = pd.read_csv(PROJECT_ROOT / io_cfg["sensitivity_csv"])
    arb_sum = pd.read_csv(PROJECT_ROOT / io_cfg["arbitrage_summary_csv"])
    arb_disp = pd.read_csv(PROJECT_ROOT / io_cfg["arbitrage_dispatch_csv"])

    # A. Input and scenario integrity
    add_check(checks, "scenario_count_48", len(econ_df) == 48, f"Found {len(econ_df)} scenarios (expected 48).")
    add_check(checks, "unique_scenario_ids", econ_df["scenario_id"].nunique() == 48, f"{econ_df['scenario_id'].nunique()} unique IDs.")
    add_check(checks, "nonnegative_capacities", bool((econ_df["pv_capacity_kwp"] >= 0).all() and (econ_df["bess_capacity_kwh"] >= 0).all()), "All PV and BESS capacities >= 0.")
    add_check(checks, "timestamp_row_count_8760", len(master) == 8760 and len(pv_df) == 8760, f"master={len(master)}, pv={len(pv_df)}.")

    # B. Independent TOU rate & billing check
    rates = tariff_cfg["rates_vnd_per_kwh_ex_vat"][tariff_cfg["voltage_level_base"]]
    h = master["hour_ict"].to_numpy(dtype=int)
    dow = master["day_of_week"].to_numpy(dtype=int)
    ld_kwh = master["load_base_kw"].to_numpy(dtype=float) * master["interval_hours"].to_numpy(dtype=float)
    r_ind = np.full(len(h), float(rates["normal"]), dtype=float)
    r_ind[(h >= 0) & (h < 6)] = float(rates["off_peak"])
    r_ind[(dow <= 5) & (h >= 18) & (h <= 21)] = float(rates["peak"])
    r_ind[(dow <= 5) & ((h == 17) | (h == 22))] = 0.5 * float(rates["normal"]) + 0.5 * float(rates["peak"])

    baseline_bill_ind = float(np.sum(ld_kwh * r_ind))
    pv0_bill = float(econ_df.loc[econ_df["scenario_id"] == "PV0_BESS0", "yr1_electricity_bill_vnd"].iloc[0])
    err_bill = abs(baseline_bill_ind - pv0_bill)
    add_check(checks, "grid_only_tou_bill_reconciliation", err_bill < 1.0, f"|independent - model| = {err_bill:.4f} VND.")

    # C. WP3 technical reconciliation & zero base-case BESS savings
    merged = econ_df.merge(wp3_sum[["scenario_id", "grid_import_kwh"]], on="scenario_id", suffixes=("", "_wp3"))
    max_imp_err = float(np.max(np.abs(merged["yr1_grid_import_kwh"] - merged["grid_import_kwh"])))
    add_check(checks, "wp3_grid_import_reconciliation_all_48", max_imp_err < 1e-2, f"Max |WP4 - WP3| grid import = {max_imp_err:.6e} kWh.")

    # Verify identical Year-1 bill across all BESS sizes for each PV size
    max_bess_bill_spread = 0.0
    for _pv, grp in econ_df.groupby("pv_capacity_kwp"):
        spread = float(grp["yr1_electricity_bill_vnd"].max() - grp["yr1_electricity_bill_vnd"].min())
        max_bess_bill_spread = max(max_bess_bill_spread, spread)
    add_check(checks, "zero_base_case_bess_bill_savings", max_bess_bill_spread < 1e-6, f"Max bill spread across BESS sizes for fixed PV = {max_bess_bill_spread:.2e} VND.")

    # D. Financial integrity
    c_pv = float(params["capex_pv_vnd_per_kwp"]["value"])
    c_bess = float(params["capex_bess_vnd_per_kwh"]["value"])
    om_pv = float(params["opex_pv_pct_capex_per_yr"]["value"])
    om_bess = float(params["opex_bess_pct_capex_per_yr"]["value"])
    dr = float(params["discount_rate_real"]["value"])

    capex_err = float(np.max(np.abs(econ_df["capex_total_vnd"] - (econ_df["pv_capacity_kwp"] * c_pv + econ_df["bess_capacity_kwh"] * c_bess))))
    add_check(checks, "capex_formula_reconciliation", capex_err < 1e-3, f"Max |CAPEX error| = {capex_err:.4e} VND.")

    om_err = float(np.max(np.abs(econ_df["annual_om_total_vnd"] - (econ_df["pv_capacity_kwp"] * c_pv * om_pv + econ_df["bess_capacity_kwh"] * c_bess * om_bess))))
    add_check(checks, "om_formula_reconciliation", om_err < 1e-3, f"Max |O&M error| = {om_err:.4e} VND.")

    # Recalculate NPV independently from annual cash flows for all 48 scenarios
    max_npv_err = 0.0
    for sid, grp in cf_df.groupby("scenario_id"):
        grp = grp.sort_values("year_index")
        cfs = grp["net_cash_flow_vnd"].to_numpy(dtype=float)
        yrs = grp["year_index"].to_numpy(dtype=float)
        npv_ind = float(np.sum(cfs / np.power(1.0 + dr, yrs)))
        npv_mod = float(econ_df.loc[econ_df["scenario_id"] == sid, "npv_vnd"].iloc[0])
        max_npv_err = max(max_npv_err, abs(npv_ind - npv_mod))
    add_check(checks, "npv_independent_recalculation_all_48", max_npv_err < 1e-1, f"Max |NPV error| = {max_npv_err:.4e} VND.")

    # E. Alternative TOU arbitrage checks
    e_nom = float(arb_cfg["representative_bess_kwh"])
    e_min = float(arb_cfg["soc_min"]) * e_nom
    e_max = float(arb_cfg["soc_max"]) * e_nom
    p_max = e_nom / float(arb_cfg["duration_hours"])
    tol = 1e-6

    # Verify cyclic SOC convergence from the arbitrage simulation
    cyclic_tol = float(arb_cfg["cyclic_soc_tolerance_kwh"])
    arb_row = arb_sum.iloc[0]
    cyclic_converged = bool(arb_row["cyclic_soc_converged"])
    cyclic_delta = float(arb_row["cyclic_soc_delta_kwh"])

    cyclic_ok = (
        cyclic_converged
        and np.isfinite(cyclic_delta)
        and cyclic_delta <= cyclic_tol
    )
    add_check(
        checks,
        "arb_cyclic_soc_convergence",
        cyclic_ok,
        f"Converged={cyclic_converged}, final delta={cyclic_delta:.6f} kWh, tolerance={cyclic_tol:.3f} kWh."
    )

    soc_ok = bool((arb_disp["soc_kwh"] >= e_min - tol).all() and (arb_disp["soc_kwh"] <= e_max + tol).all())
    add_check(checks, "arb_soc_bounds", soc_ok, f"SOC range [{arb_disp['soc_kwh'].min():.2f}, {arb_disp['soc_kwh'].max():.2f}] kWh (bounds [{e_min:.1f}, {e_max:.1f}]).")

    pwr_ok = bool((arb_disp["bess_charge_kwh"] <= p_max + tol).all() and (arb_disp["bess_discharge_kwh"] <= p_max + tol).all())
    add_check(checks, "arb_power_limits", pwr_ok, f"Max ch={arb_disp['bess_charge_kwh'].max():.2f}, dis={arb_disp['bess_discharge_kwh'].max():.2f} kWh/h (limit {p_max:.1f}).")

    sim_ok = bool(((arb_disp["bess_charge_kwh"] > tol) & (arb_disp["bess_discharge_kwh"] > tol)).sum() == 0)
    add_check(checks, "arb_no_simultaneous_ch_dis", sim_ok, "Checked all 8760 hours.")

    off_hours = set(int(x) for x in arb_cfg["charge_hours_ict_daily"])
    bad_gch = int(((arb_disp["grid_charge_kwh"] > tol) & (~arb_disp["hour_ict"].isin(off_hours))).sum())
    add_check(checks, "arb_grid_charge_only_off_peak", bad_gch == 0, f"Violations outside off-peak hours: {bad_gch}.")

    lhs = ld_kwh + arb_disp["bess_charge_kwh"].to_numpy() + arb_disp["curtailed_pv_kwh"].to_numpy()
    rhs = arb_disp["pv_generation_kwh"].to_numpy() + arb_disp["grid_import_kwh"].to_numpy() + arb_disp["bess_discharge_kwh"].to_numpy()
    max_arb_res = float(np.max(np.abs(lhs - rhs)))
    add_check(checks, "arb_energy_balance", max_arb_res < tol, f"Max |residual| = {max_arb_res:.3e} kWh.")

    # F. Sensitivity monotonicity (PV33.64_BESS0)
    s0 = sens_df[sens_df["scenario_id"] == "PV33.64_BESS0"]
    t_vals = s0[s0["parameter"] == "Tariff Level"]["npv_vnd"].to_numpy(dtype=float)
    add_check(checks, "sensitivity_tariff_monotonic", bool(t_vals[0] < t_vals[1] < t_vals[2]), f"Tariff NPVs: {[round(x/1e6,1) for x in t_vals]} M VND.")
    c_vals = s0[s0["parameter"] == "PV CAPEX"]["npv_vnd"].to_numpy(dtype=float)
    add_check(checks, "sensitivity_pv_capex_monotonic", bool(c_vals[0] > c_vals[1] > c_vals[2]), f"PV CAPEX NPVs: {[round(x/1e6,1) for x in c_vals]} M VND.")

    # Alternative TOU arbitrage: cycle-degradation cost sensitivity
    s_arb = sens_df[
        (sens_df["scenario_id"] == "PV33.64_BESS100_TOU_ARBITRAGE")
        & (sens_df["parameter"] == "BESS Cycle Degradation Cost")
    ].copy()

    s_arb["cost_numeric"] = (
        s_arb["case_value"]
        .str.replace(",", "", regex=False)
        .str.extract(r"([\d.]+)", expand=False)
        .astype(float)
    )

    s_arb = s_arb.sort_values("cost_numeric")
    arb_cycle_npvs = s_arb["npv_vnd"].to_numpy(dtype=float)
    arb_cycle_costs = s_arb["cost_numeric"].to_numpy(dtype=float)

    arb_cycle_ok = (
        len(s_arb) == 3
        and np.allclose(arb_cycle_costs, [0.0, 500.0, 1000.0])
        and np.all(np.diff(arb_cycle_npvs) < 0)
    )

    add_check(
        checks,
        "sensitivity_arb_cycle_cost_monotonic",
        bool(arb_cycle_ok),
        f"Cycle costs: {arb_cycle_costs.tolist()}, "
        f"NPVs: {[round(x/1e6, 2) for x in arb_cycle_npvs]} M VND."
    )

    counts = {
        "PASS": sum(1 for c in checks if c["status"] == "PASS"),
        "FAIL": sum(1 for c in checks if c["status"] == "FAIL"),
        "WARNING": sum(1 for c in checks if c["status"] == "WARNING"),
        "NOT CHECKED": sum(1 for c in checks if c["status"] == "NOT CHECKED"),
    }
    overall = "PASS" if counts["FAIL"] == 0 else "FAIL"

    qa_payload = {
        "work_package": "WP4",
        "overall_status": overall,
        "counts": counts,
        "checks": checks,
    }
    with (PROJECT_ROOT / io_cfg["qa_summary_json"]).open("w", encoding="utf-8") as f:
        json.dump(qa_payload, f, indent=2)

    print(f"WP4 validation {overall}: PASS={counts['PASS']}, FAIL={counts['FAIL']}, WARNING={counts['WARNING']}, NOT CHECKED={counts['NOT CHECKED']}")
    if counts["FAIL"] > 0:
        for c in checks:
            if c["status"] == "FAIL":
                print(f"  FAIL: {c['check']} — {c['detail']}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
