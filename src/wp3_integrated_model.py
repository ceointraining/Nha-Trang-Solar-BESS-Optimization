"""
WP3 — Hourly AC-Coupled PV + Generic LFP BESS Integrated Energy Simulation (2025).

Integrates:
- Synthetic hotel base load from WP1 (data/processed/master_nhatrang_2025.csv)
- Normalized 1 kWp DC PV AC output from WP2 (data/processed/pv_generation_2025.csv)
- Generic AC-coupled LFP battery energy-bucket model (config/wp3_bess_assumptions.yaml)

Reads global parameters from config/config.yaml without modifying WP1/WP2 files.
Technical simulation and scenario comparison only — no tariff/CAPEX/NPV optimization.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
WP3_CONFIG_PATH = REPO_ROOT / "config" / "wp3_bess_assumptions.yaml"

EXPECTED_HOURS = 8760
EXPECTED_INTERVAL_HOURS = 1.0


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Configuration file not found: {path}")
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    if not isinstance(data, dict):
        raise ValueError(f"Expected YAML mapping in {path}, got {type(data).__name__}.")
    return data


def load_and_validate_inputs(
    master_path: Path,
    pv_path: Path,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load WP1 master and WP2 PV datasets and enforce strict alignment checks."""
    if not master_path.is_file():
        raise FileNotFoundError(f"WP1 master dataset not found: {master_path}")
    if not pv_path.is_file():
        raise FileNotFoundError(f"WP2 PV dataset not found: {pv_path}")

    master = pd.read_csv(master_path)
    pv = pd.read_csv(pv_path)

    # Required columns
    master_req = ["timestamp", "load_base_kw", "interval_hours"]
    pv_req = ["timestamp", "pv_ac_kw", "pv_energy_kwh", "interval_hours"]
    missing_m = [c for c in master_req if c not in master.columns]
    missing_p = [c for c in pv_req if c not in pv.columns]
    if missing_m:
        raise ValueError(f"Missing columns in master dataset: {missing_m}")
    if missing_p:
        raise ValueError(f"Missing columns in PV dataset: {missing_p}")

    # Row counts
    if len(master) != EXPECTED_HOURS:
        raise ValueError(f"Expected {EXPECTED_HOURS} rows in master dataset, got {len(master)}.")
    if len(pv) != EXPECTED_HOURS:
        raise ValueError(f"Expected {EXPECTED_HOURS} rows in PV dataset, got {len(pv)}.")

    # Missing / duplicate timestamps
    if master["timestamp"].isna().any() or pv["timestamp"].isna().any():
        raise ValueError("Missing timestamps detected in input datasets.")
    if master["timestamp"].duplicated().any() or pv["timestamp"].duplicated().any():
        raise ValueError("Duplicate timestamps detected in input datasets.")

    # Exact timestamp alignment
    if not (master["timestamp"].values == pv["timestamp"].values).all():
        raise ValueError("Timestamps in master_nhatrang_2025.csv and pv_generation_2025.csv do not match exactly.")

    # Chronological ordering
    ts_parsed = pd.to_datetime(master["timestamp"])
    if not ts_parsed.is_monotonic_increasing:
        raise ValueError("Timestamps are not strictly chronologically ordered.")

    # Interval duration consistency
    dt_m = master["interval_hours"].to_numpy(dtype=float)
    dt_p = pv["interval_hours"].to_numpy(dtype=float)
    if not np.allclose(dt_m, EXPECTED_INTERVAL_HOURS) or not np.allclose(dt_p, EXPECTED_INTERVAL_HOURS):
        raise ValueError("interval_hours is not consistently 1.0 hour across both datasets.")

    # Finite and non-negative numeric inputs
    load_kw = master["load_base_kw"].to_numpy(dtype=float)
    pv_ac_kw = pv["pv_ac_kw"].to_numpy(dtype=float)
    pv_energy_kwh = pv["pv_energy_kwh"].to_numpy(dtype=float)

    for name, arr in [("load_base_kw", load_kw), ("pv_ac_kw", pv_ac_kw), ("pv_energy_kwh", pv_energy_kwh)]:
        if not np.all(np.isfinite(arr)):
            raise ValueError(f"Non-finite values detected in {name}.")
        if np.any(arr < 0.0):
            raise ValueError(f"Negative values detected in {name} (min={arr.min()}).")

    # Verify pv_ac_kw * dt == pv_energy_kwh (prevents double-multiplying dt)
    if not np.allclose(pv_ac_kw * dt_p, pv_energy_kwh, atol=1e-6):
        raise ValueError("WP2 pv_ac_kw * interval_hours does not match pv_energy_kwh.")

    df = pd.DataFrame({
        "timestamp": master["timestamp"],
        "load_kw": load_kw,
        "pv_ref_ac_kw": pv_ac_kw,
        "interval_hours": dt_m,
    })

    meta = {
        "row_count": int(len(df)),
        "first_timestamp": str(df["timestamp"].iloc[0]),
        "last_timestamp": str(df["timestamp"].iloc[-1]),
        "interval_hours": float(EXPECTED_INTERVAL_HOURS),
        "annual_load_kwh": float((load_kw * dt_m).sum()),
        "pv_ref_annual_kwh_per_kwp": float((pv_ac_kw * dt_m).sum()),
    }
    return df, meta


def simulate_single_pass(
    load_kw: np.ndarray,
    pv_kw: np.ndarray,
    dt: np.ndarray,
    e_nom_kwh: float,
    p_max_kw: float,
    soc_min_kwh: float,
    soc_max_kwh: float,
    soc_init_kwh: float,
    eta_ch: float,
    eta_dis: float,
) -> dict[str, np.ndarray]:
    """Run one 8,760-hour pass of rule-based AC-coupled PV-BESS dispatch."""
    n = len(load_kw)
    pv_direct_kw = np.zeros(n, dtype=float)
    bess_charge_kw = np.zeros(n, dtype=float)
    bess_discharge_kw = np.zeros(n, dtype=float)
    grid_import_kw = np.zeros(n, dtype=float)
    curtailed_pv_kw = np.zeros(n, dtype=float)
    soc_start_kwh = np.zeros(n, dtype=float)
    soc_end_kwh = np.zeros(n, dtype=float)

    soc = soc_init_kwh

    for t in range(n):
        d = dt[t]
        p_load = load_kw[t]
        p_pv = pv_kw[t]

        soc_start_kwh[t] = soc

        # Step 1: PV serves load directly
        p_dir = min(p_pv, p_load)
        pv_direct_kw[t] = p_dir

        # Step 2: Surplus and deficit
        p_surplus = max(p_pv - p_load, 0.0)
        p_deficit = max(p_load - p_pv, 0.0)

        p_ch = 0.0
        p_dis = 0.0
        p_curt = 0.0
        p_grid = 0.0

        if e_nom_kwh > 0.0:
            if p_surplus > 0.0:
                # Step 3: Charge BESS from PV surplus only
                headroom_ac_kw = max(soc_max_kwh - soc, 0.0) / (eta_ch * d)
                p_ch = min(p_surplus, p_max_kw, headroom_ac_kw)
                soc = soc + eta_ch * p_ch * d
                # Step 4: Curtail remaining PV surplus
                p_curt = p_surplus - p_ch
            elif p_deficit > 0.0:
                # Step 5: Discharge BESS during PV deficit
                available_ac_kw = max(soc - soc_min_kwh, 0.0) * eta_dis / d
                p_dis = min(p_deficit, p_max_kw, available_ac_kw)
                soc = soc - (p_dis * d) / eta_dis
                # Step 6: Grid import serves remaining deficit
                p_grid = p_deficit - p_dis
        else:
            # Zero-capacity BESS: no charging or discharging
            p_curt = p_surplus
            p_grid = p_deficit

        bess_charge_kw[t] = p_ch
        bess_discharge_kw[t] = p_dis
        curtailed_pv_kw[t] = p_curt
        grid_import_kw[t] = p_grid
        soc_end_kwh[t] = soc

    return {
        "pv_direct_kw": pv_direct_kw,
        "bess_charge_kw": bess_charge_kw,
        "bess_discharge_kw": bess_discharge_kw,
        "grid_import_kw": grid_import_kw,
        "curtailed_pv_kw": curtailed_pv_kw,
        "soc_start_kwh": soc_start_kwh,
        "soc_end_kwh": soc_end_kwh,
    }


def run_scenario(
    scenario_id: str,
    pv_kwp: float,
    bess_kwh: float,
    df_inputs: pd.DataFrame,
    params: dict[str, Any],
) -> tuple[dict[str, Any], pd.DataFrame]:
    """Run cyclic annual simulation for a single PV x BESS scenario."""
    load_kw = df_inputs["load_kw"].to_numpy(dtype=float)
    pv_kw = df_inputs["pv_ref_ac_kw"].to_numpy(dtype=float) * pv_kwp
    dt = df_inputs["interval_hours"].to_numpy(dtype=float)

    duration_h = params["duration_hours"]
    soc_min_frac = params["soc_min"]
    soc_max_frac = params["soc_max"]
    init_soc_frac = params["initial_soc"]
    cyclic_tol = params["cyclic_soc_tolerance_kwh"]
    cyclic_max_iter = params["cyclic_max_iter"]
    eta_ch = params["eta_ch"]
    eta_dis = params["eta_dis"]
    eb_tol = params["energy_balance_tolerance_kwh"]
    p_tol = params["power_limit_tolerance_kw"]
    soc_tol = params["soc_bound_tolerance_kwh"]
    sim_tol = params["simultaneous_flow_tolerance_kwh"]

    p_max_kw = (bess_kwh / duration_h) if bess_kwh > 0.0 else 0.0
    soc_min_kwh = soc_min_frac * bess_kwh
    soc_max_kwh = soc_max_frac * bess_kwh

    if bess_kwh == 0.0:
        res = simulate_single_pass(
            load_kw, pv_kw, dt, 0.0, 0.0, 0.0, 0.0, 0.0, eta_ch, eta_dis
        )
        cyclic_converged = True
        cyclic_iterations = 1
        cyclic_delta_kwh = 0.0
    else:
        soc_init = init_soc_frac * bess_kwh
        cyclic_converged = False
        cyclic_iterations = 0
        cyclic_delta_kwh = float("inf")
        res = {}
        for it in range(1, cyclic_max_iter + 1):
            res = simulate_single_pass(
                load_kw, pv_kw, dt, bess_kwh, p_max_kw,
                soc_min_kwh, soc_max_kwh, soc_init, eta_ch, eta_dis
            )
            soc_end = float(res["soc_end_kwh"][-1])
            cyclic_delta_kwh = abs(soc_end - soc_init)
            cyclic_iterations = it
            if cyclic_delta_kwh <= cyclic_tol:
                cyclic_converged = True
                break
            soc_init = soc_end

    # Convert power to energy per interval (kWh)
    e_load = load_kw * dt
    e_pv = pv_kw * dt
    e_pv_dir = res["pv_direct_kw"] * dt
    e_ch = res["bess_charge_kw"] * dt
    e_dis = res["bess_discharge_kw"] * dt
    e_grid = res["grid_import_kw"] * dt
    e_curt = res["curtailed_pv_kw"] * dt
    soc_end_arr = res["soc_end_kwh"]

    # Hourly AC energy balance residual: E_pv + E_grid + E_dis - (E_load + E_ch + E_curt)
    residual = (e_pv + e_grid + e_dis) - (e_load + e_ch + e_curt)
    max_abs_residual = float(np.max(np.abs(residual)))

    # Internal consistency checks
    check_energy_balance = max_abs_residual <= eb_tol
    check_soc_bounds = bool(
        np.all(soc_end_arr >= soc_min_kwh - soc_tol)
        and np.all(soc_end_arr <= soc_max_kwh + soc_tol)
    )
    check_power_limits = bool(
        np.all(res["bess_charge_kw"] <= p_max_kw + p_tol)
        and np.all(res["bess_discharge_kw"] <= p_max_kw + p_tol)
    )
    check_no_simultaneous = bool(
        np.all(~((e_ch > sim_tol) & (e_dis > sim_tol)))
    )
    check_no_grid_charging = bool(
        np.all(e_ch <= np.maximum(e_pv - e_load, 0.0) + eb_tol)
    )
    check_no_grid_export = bool(np.all(e_grid >= -eb_tol))
    check_non_negative = bool(
        np.all(e_pv_dir >= -eb_tol)
        and np.all(e_ch >= -eb_tol)
        and np.all(e_dis >= -eb_tol)
        and np.all(e_grid >= -eb_tol)
        and np.all(e_curt >= -eb_tol)
    )

    # Annual metrics
    annual_load = float(e_load.sum())
    annual_pv = float(e_pv.sum())
    annual_pv_dir = float(e_pv_dir.sum())
    annual_ch = float(e_ch.sum())
    annual_dis = float(e_dis.sum())
    annual_losses = float(annual_ch - annual_dis)
    annual_grid = float(e_grid.sum())
    annual_curt = float(e_curt.sum())
    peak_grid_kw = float(np.max(res["grid_import_kw"]))

    if annual_pv > 0.0:
        scr: float | str = (annual_pv - annual_curt) / annual_pv
    else:
        scr = params["zero_pv_scr_convention"]

    grid_dep = annual_grid / annual_load
    ssr = 1.0 - grid_dep
    efc = (annual_dis / bess_kwh) if bess_kwh > 0.0 else 0.0

    # Category label
    if pv_kwp == 0.0 and bess_kwh == 0.0:
        category = "grid_only"
    elif pv_kwp > 0.0 and bess_kwh == 0.0:
        category = "pv_only"
    elif pv_kwp == 0.0 and bess_kwh > 0.0:
        category = "zero_pv_with_bess"
    else:
        category = "pv_bess"

    summary = {
        "scenario_id": scenario_id,
        "category": category,
        "pv_capacity_kwp": pv_kwp,
        "bess_capacity_kwh": bess_kwh,
        "annual_load_kwh": round(annual_load, 4),
        "annual_pv_generation_kwh": round(annual_pv, 4),
        "direct_pv_to_load_kwh": round(annual_pv_dir, 4),
        "bess_charge_kwh": round(annual_ch, 4),
        "bess_discharge_kwh": round(annual_dis, 4),
        "bess_conversion_losses_kwh": round(annual_losses, 4),
        "grid_import_kwh": round(annual_grid, 4),
        "curtailed_pv_kwh": round(annual_curt, 4),
        "scr": round(scr, 6) if isinstance(scr, float) else scr,
        "ssr": round(ssr, 6),
        "grid_dependency": round(grid_dep, 6),
        "peak_grid_import_kw": round(peak_grid_kw, 4),
        "equivalent_full_cycles": round(efc, 4),
        "cyclic_soc_converged": cyclic_converged,
        "cyclic_soc_iterations": cyclic_iterations,
        "cyclic_soc_delta_kwh": round(cyclic_delta_kwh, 6),
        "max_hourly_residual_kwh": max_abs_residual,
        "qa_energy_balance": check_energy_balance,
        "qa_soc_bounds": check_soc_bounds,
        "qa_power_limits": check_power_limits,
        "qa_no_simultaneous": check_no_simultaneous,
        "qa_no_grid_charging": check_no_grid_charging,
        "qa_no_grid_export": check_no_grid_export,
        "qa_non_negative": check_non_negative,
    }

    soc_pct = (soc_end_arr / bess_kwh * 100.0) if bess_kwh > 0.0 else np.zeros_like(soc_end_arr)

    hourly_df = pd.DataFrame({
        "scenario_id": scenario_id,
        "pv_capacity_kwp": pv_kwp,
        "bess_capacity_kwh": bess_kwh,
        "timestamp": df_inputs["timestamp"],
        "load_kw": load_kw,
        "pv_generation_kw": pv_kw,
        "pv_direct_kw": res["pv_direct_kw"],
        "bess_charge_kw": res["bess_charge_kw"],
        "bess_discharge_kw": res["bess_discharge_kw"],
        "grid_import_kw": res["grid_import_kw"],
        "curtailed_pv_kw": res["curtailed_pv_kw"],
        "soc_kwh": soc_end_arr,
        "soc_pct": soc_pct,
        "energy_balance_residual_kwh": residual,
    })

    return summary, hourly_df


def main() -> None:
    cfg = load_yaml(CONFIG_PATH)
    wp3_cfg = load_yaml(WP3_CONFIG_PATH)

    io_cfg = wp3_cfg["io"]
    sim_cfg = wp3_cfg["simulation"]
    bess_wp3 = wp3_cfg["bess_model"]
    bess_global = cfg["bess"]
    pv_global = cfg["pv"]

    master_path = REPO_ROOT / io_cfg["master_input_csv"]
    pv_path = REPO_ROOT / io_cfg["pv_input_csv"]

    df_inputs, input_meta = load_and_validate_inputs(master_path, pv_path)

    pv_range = [float(x) for x in pv_global["capacity_range_kwp_recommended"]]
    bess_range = [float(x) for x in bess_global["capacity_range_kwh"]]
    rte = float(bess_wp3["round_trip_efficiency"])
    eta_ch = math.sqrt(rte)
    eta_dis = math.sqrt(rte)

    params = {
        "duration_hours": float(bess_global["duration_hours"]),
        "soc_min": float(bess_global["soc_min"]),
        "soc_max": float(bess_global["soc_max"]),
        "initial_soc": float(bess_global["initial_soc"]),
        "cyclic_soc_tolerance_kwh": float(bess_global["cyclic_soc_tolerance_kwh"]),
        "cyclic_max_iter": int(bess_global["cyclic_max_iter"]),
        "eta_ch": eta_ch,
        "eta_dis": eta_dis,
        "energy_balance_tolerance_kwh": float(sim_cfg["energy_balance_tolerance_kwh"]),
        "power_limit_tolerance_kw": float(sim_cfg["power_limit_tolerance_kw"]),
        "soc_bound_tolerance_kwh": float(sim_cfg["soc_bound_tolerance_kwh"]),
        "simultaneous_flow_tolerance_kwh": float(sim_cfg["simultaneous_flow_tolerance_kwh"]),
        "zero_pv_scr_convention": str(sim_cfg["zero_pv_scr_convention"]),
    }

    max_pv = max(pv_range)
    rep_bess = float(sim_cfg["representative_bess_kwh"])
    rep_keys = {
        (0.0, 0.0),
        (max_pv, 0.0),
        (max_pv, rep_bess),
    }

    summaries: list[dict[str, Any]] = []
    rep_frames: list[pd.DataFrame] = []

    for pv_kwp in pv_range:
        for bess_kwh in bess_range:
            scenario_id = f"PV{pv_kwp:g}_BESS{bess_kwh:g}"
            summary, hourly_df = run_scenario(scenario_id, pv_kwp, bess_kwh, df_inputs, params)
            summaries.append(summary)
            if (pv_kwp, bess_kwh) in rep_keys:
                rep_frames.append(hourly_df)

    # Export scenario summary CSV
    summary_csv = REPO_ROOT / io_cfg["scenario_summary_csv"]
    summary_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(summaries).to_csv(summary_csv, index=False)

    # Export representative hourly dispatch CSV (3 scenarios)
    rep_csv = REPO_ROOT / io_cfg["representative_dispatch_csv"]
    rep_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(rep_frames, ignore_index=True).to_csv(rep_csv, index=False)

    # Export machine-readable summary JSON
    converged_count = sum(1 for s in summaries if s["cyclic_soc_converged"])
    non_converged_count = len(summaries) - converged_count
    max_residual_overall = max(s["max_hourly_residual_kwh"] for s in summaries)

    json_summary = {
        "model": "WP3 Hourly AC-Coupled PV + Generic LFP BESS Simulation",
        "execution_status": "COMPLETED",
        "scenario_count": len(summaries),
        "input_record_count": input_meta["row_count"],
        "input_metadata": input_meta,
        "assumptions": {
            "pv_capacity_range_kwp": pv_range,
            "bess_capacity_range_kwh": bess_range,
            "duration_hours": params["duration_hours"],
            "soc_min": params["soc_min"],
            "soc_max": params["soc_max"],
            "initial_soc": params["initial_soc"],
            "round_trip_efficiency": rte,
            "round_trip_efficiency_status": bess_wp3["round_trip_efficiency_status"],
            "eta_ch": round(eta_ch, 6),
            "eta_dis": round(eta_dis, 6),
            "cyclic_soc_tolerance_kwh": params["cyclic_soc_tolerance_kwh"],
            "cyclic_max_iter": params["cyclic_max_iter"],
            "allow_grid_charging": bool(cfg["system_rules"]["allow_grid_charging"]),
            "allow_grid_export": bool(cfg["system_rules"]["allow_grid_export"]),
            "allow_simultaneous_ch_dis": bool(cfg["system_rules"]["allow_simultaneous_ch_dis"]),
        },
        "convergence": {
            "converged_count": converged_count,
            "non_converged_count": non_converged_count,
        },
        "max_hourly_energy_balance_residual_kwh": max_residual_overall,
        "scenarios": summaries,
    }

    summary_json_path = REPO_ROOT / io_cfg["summary_json"]
    summary_json_path.parent.mkdir(parents=True, exist_ok=True)
    with summary_json_path.open("w", encoding="utf-8") as f:
        json.dump(json_summary, f, indent=2)

    print(f"WP3 simulation complete: {len(summaries)} scenarios executed.")
    print(f"Cyclic SOC converged: {converged_count}/{len(summaries)}")
    print(f"Max hourly residual: {max_residual_overall:.2e} kWh")
    print(f"Outputs written:")
    print(f"  - {summary_csv.relative_to(REPO_ROOT)}")
    print(f"  - {rep_csv.relative_to(REPO_ROOT)} ({len(rep_frames)} representative scenarios)")
    print(f"  - {summary_json_path.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
