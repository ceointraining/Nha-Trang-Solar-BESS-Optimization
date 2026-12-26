"""
WP4 — 10-Year Techno-Economic Assessment (2027–2036)
Nha Trang Solar + BESS Optimization (Hypothetical 50-Room Hotel)

READ-ONLY on WP1–WP3 files. Reads frozen WP1/WP2/WP3 inputs and dedicated
config/wp4_economic_assumptions.yaml, then writes WP4 outputs only.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml


PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def build_hourly_tou_rates(
    hour_ict: np.ndarray,
    day_of_week: np.ndarray,
    rates: dict[str, float],
) -> tuple[np.ndarray, np.ndarray]:
    """
    Build hourly TOU electricity rate (VND/kWh, ex-VAT) using Decision 963/QD-BCT
    windows and time-proportioned boundary hours (Mon–Sat 17:00 & 22:00 = 0.5*normal + 0.5*peak).
    day_of_week: 0=Monday .. 5=Saturday, 6=Sunday.
    Returns (rate_vnd_per_kwh, period_label).
    """
    r_normal = float(rates["normal"])
    r_off = float(rates["off_peak"])
    r_peak = float(rates["peak"])

    n = len(hour_ict)
    hourly_rate = np.full(n, r_normal, dtype=float)
    period_label = np.full(n, "normal", dtype=object)

    is_off = (hour_ict >= 0) & (hour_ict < 6)
    hourly_rate[is_off] = r_off
    period_label[is_off] = "off_peak"

    is_mon_sat = day_of_week <= 5
    is_full_peak = is_mon_sat & (hour_ict >= 18) & (hour_ict <= 21)
    hourly_rate[is_full_peak] = r_peak
    period_label[is_full_peak] = "peak"

    is_boundary_peak = is_mon_sat & ((hour_ict == 17) | (hour_ict == 22))
    hourly_rate[is_boundary_peak] = 0.5 * r_normal + 0.5 * r_peak
    period_label[is_boundary_peak] = "boundary_normal_peak_50_50"

    return hourly_rate, period_label


def compute_irr(cash_flows: list[float] | np.ndarray) -> float | None:
    """
    Compute IRR using bisection when cash flows have exactly one sign change
    (negative Year 0 followed by net positive stream) and NPV spans zero.
    Returns None if IRR is not mathematically meaningful or out of range.
    """
    cf = np.asarray(cash_flows, dtype=float)
    if np.all(cf >= 0) or np.all(cf <= 0):
        return None
    if cf[0] >= 0:
        return None
    if float(np.sum(cf)) <= 0:
        return None

    def npv_at(r: float) -> float:
        t = np.arange(len(cf), dtype=float)
        return float(np.sum(cf / np.power(1.0 + r, t)))

    low, high = -0.5, 5.0
    f_low, f_high = npv_at(low), npv_at(high)
    if f_low * f_high > 0:
        return None

    for _ in range(200):
        mid = 0.5 * (low + high)
        f_mid = npv_at(mid)
        if abs(f_mid) < 1e-6 or (high - low) < 1e-9:
            return float(mid)
        if f_low * f_mid <= 0:
            high, f_high = mid, f_mid
        else:
            low, f_low = mid, f_mid
    return None


def compute_payback(cash_flows: list[float] | np.ndarray, discount_rate: float = 0.0) -> float | None:
    """
    Simple payback (discount_rate=0) or discounted payback (discount_rate>0).
    Returns None if cumulative cash flow does not turn non-negative within horizon.
    """
    cf = np.asarray(cash_flows, dtype=float)
    if cf[0] >= 0:
        return None
    t = np.arange(len(cf), dtype=float)
    disc_cf = cf / np.power(1.0 + discount_rate, t)
    cum = np.cumsum(disc_cf)
    for year in range(1, len(cf)):
        if cum[year] >= 0:
            prev = cum[year - 1]
            step = disc_cf[year]
            if step <= 0:
                return None
            return float((year - 1) + (-prev / step))
    return None


def simulate_base_case_year(
    load_kw: np.ndarray,
    pv_ref_kwh: np.ndarray,
    pv_kwp: float,
    interval_hours: np.ndarray,
    degradation_factor: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """
    Exact frozen WP3 base-case energy balance for the zero-surplus regime:
    PV serves load first; no grid charging; no grid export.
    Returns (pv_gen_kwh, direct_pv_kwh, grid_import_kwh).
    """
    load_kwh = load_kw * interval_hours
    pv_gen_kwh = pv_ref_kwh * pv_kwp * degradation_factor
    direct_pv_kwh = np.minimum(pv_gen_kwh, load_kwh)
    grid_import_kwh = load_kwh - direct_pv_kwh
    return pv_gen_kwh, direct_pv_kwh, grid_import_kwh


def run_cash_flow_schedule(
    load_kw: np.ndarray,
    pv_ref_kwh: np.ndarray,
    interval_hours: np.ndarray,
    hourly_rate: np.ndarray,
    pv_kwp: float,
    bess_kwh: float,
    capex_pv_per_kwp: float,
    capex_bess_per_kwh: float,
    opex_pv_pct: float,
    opex_bess_pct: float,
    pv_degradation: float,
    discount_rate: float,
    tariff_escalation: float,
    horizon_years: int,
    start_year: int,
    annual_arb_incremental_savings_yr1: float = 0.0,
    annual_arb_cycle_cost_yr1: float = 0.0,
    residual_pv_frac: float = 0.0,
    residual_bess_frac: float = 0.0,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """
    Compute 10-year real-VND cash flows for one scenario.
    Year 0 = initial CAPEX. Years 1..horizon = operating cash flows.
    """
    load_kwh = load_kw * interval_hours
    baseline_bill_yr1 = float(np.sum(load_kwh * hourly_rate))

    capex_pv = pv_kwp * capex_pv_per_kwp
    capex_bess = bess_kwh * capex_bess_per_kwh
    capex_total = capex_pv + capex_bess

    opex_pv_yr = capex_pv * opex_pv_pct
    opex_bess_yr = capex_bess * opex_bess_pct
    opex_total_yr = opex_pv_yr + opex_bess_yr

    cf_rows: list[dict[str, Any]] = []
    cash_flows: list[float] = [-capex_total]
    cum_cf = -capex_total
    cum_disc_cf = -capex_total

    cf_rows.append({
        "year_index": 0,
        "calendar_year": start_year - 1,
        "baseline_bill_vnd": 0.0,
        "scenario_bill_vnd": 0.0,
        "bill_savings_vnd": 0.0,
        "om_cost_vnd": 0.0,
        "cycle_degradation_cost_vnd": 0.0,
        "replacement_cost_vnd": 0.0,
        "residual_value_vnd": 0.0,
        "capex_vnd": capex_total,
        "net_cash_flow_vnd": -capex_total,
        "discount_factor": 1.0,
        "discounted_cash_flow_vnd": -capex_total,
        "cumulative_cash_flow_vnd": cum_cf,
        "cumulative_discounted_cash_flow_vnd": cum_disc_cf,
    })

    npv = -capex_total
    yr1_pv_gen = 0.0
    yr1_grid_import = 0.0
    yr1_bill = 0.0
    yr1_savings = 0.0

    for y in range(1, horizon_years + 1):
        esc_factor = (1.0 + tariff_escalation) ** (y - 1)
        deg_factor = (1.0 - pv_degradation) ** (y - 1)

        pv_gen_kwh, _direct_pv, grid_import_kwh = simulate_base_case_year(
            load_kw, pv_ref_kwh, pv_kwp, interval_hours, deg_factor
        )
        base_bill_y = baseline_bill_yr1 * esc_factor
        scen_bill_y = float(np.sum(grid_import_kwh * hourly_rate)) * esc_factor
        bill_savings_y = (base_bill_y - scen_bill_y) + (annual_arb_incremental_savings_yr1 * esc_factor)

        cycle_cost_y = annual_arb_cycle_cost_yr1
        residual_y = 0.0
        if y == horizon_years:
            residual_y = capex_pv * residual_pv_frac + capex_bess * residual_bess_frac

        net_cf_y = bill_savings_y - opex_total_yr - cycle_cost_y + residual_y
        disc_factor = 1.0 / ((1.0 + discount_rate) ** y)
        disc_cf_y = net_cf_y * disc_factor

        cum_cf += net_cf_y
        cum_disc_cf += disc_cf_y
        npv += disc_cf_y
        cash_flows.append(net_cf_y)

        if y == 1:
            yr1_pv_gen = float(np.sum(pv_gen_kwh))
            yr1_grid_import = float(np.sum(grid_import_kwh))
            yr1_bill = float(scen_bill_y - annual_arb_incremental_savings_yr1)
            yr1_savings = float(bill_savings_y)

        cf_rows.append({
            "year_index": y,
            "calendar_year": start_year + y - 1,
            "baseline_bill_vnd": base_bill_y,
            "scenario_bill_vnd": scen_bill_y - (annual_arb_incremental_savings_yr1 * esc_factor),
            "bill_savings_vnd": bill_savings_y,
            "om_cost_vnd": opex_total_yr,
            "cycle_degradation_cost_vnd": cycle_cost_y,
            "replacement_cost_vnd": 0.0,
            "residual_value_vnd": residual_y,
            "capex_vnd": 0.0,
            "net_cash_flow_vnd": net_cf_y,
            "discount_factor": disc_factor,
            "discounted_cash_flow_vnd": disc_cf_y,
            "cumulative_cash_flow_vnd": cum_cf,
            "cumulative_discounted_cash_flow_vnd": cum_disc_cf,
        })

    irr = compute_irr(cash_flows)
    simple_pb = compute_payback(cash_flows, discount_rate=0.0)
    disc_pb = compute_payback(cash_flows, discount_rate=discount_rate)

    summary = {
        "yr1_pv_generation_kwh": yr1_pv_gen,
        "yr1_grid_import_kwh": yr1_grid_import,
        "yr1_baseline_bill_vnd": baseline_bill_yr1,
        "yr1_electricity_bill_vnd": yr1_bill,
        "yr1_bill_savings_vnd": yr1_savings,
        "capex_pv_vnd": capex_pv,
        "capex_bess_vnd": capex_bess,
        "capex_total_vnd": capex_total,
        "annual_om_pv_vnd": opex_pv_yr,
        "annual_om_bess_vnd": opex_bess_yr,
        "annual_om_total_vnd": opex_total_yr,
        "npv_vnd": npv,
        "irr": irr,
        "simple_payback_years": simple_pb,
        "discounted_payback_years": disc_pb,
    }
    return summary, cf_rows


def run_tou_arbitrage_simulation(
    timestamps: pd.Series,
    load_kw: np.ndarray,
    pv_ref_kwh: np.ndarray,
    interval_hours: np.ndarray,
    hour_ict: np.ndarray,
    day_of_week: np.ndarray,
    hourly_rate: np.ndarray,
    arb_cfg: dict[str, Any],
) -> tuple[dict[str, Any], pd.DataFrame]:
    """
    Separate WP4 alternative operating sensitivity:
    33.64 kWp PV + 100 kWh BESS with off-peak grid charging (00:00–06:00 daily)
    and peak-period discharging (17:30–22:30 Mon–Sat, time-proportioned).
    """
    pv_kwp = float(arb_cfg["representative_pv_kwp"])
    e_nom = float(arb_cfg["representative_bess_kwh"])
    duration_h = float(arb_cfg["duration_hours"])
    p_max_kw = e_nom / duration_h
    e_min = float(arb_cfg["soc_min"]) * e_nom
    e_max = float(arb_cfg["soc_max"]) * e_nom
    rte = float(arb_cfg["round_trip_efficiency"])
    eta_ch = math.sqrt(rte)
    eta_dis = math.sqrt(rte)
    tol_kwh = float(arb_cfg["cyclic_soc_tolerance_kwh"])
    max_iter = int(arb_cfg["cyclic_max_iter"])

    charge_hours = set(int(h) for h in arb_cfg["charge_hours_ict_daily"])
    discharge_weights = {int(k): float(v) for k, v in arb_cfg["discharge_weight_boundary_hours"].items()}

    n = len(load_kw)
    load_kwh = load_kw * interval_hours
    pv_gen_kwh = pv_ref_kwh * pv_kwp

    soc_start_guess = float(arb_cfg["initial_soc"]) * e_nom
    converged = False
    iters = 0

    for it in range(1, max_iter + 1):
        iters = it
        soc = soc_start_guess
        soc_arr = np.zeros(n, dtype=float)
        pv_direct_arr = np.zeros(n, dtype=float)
        grid_charge_arr = np.zeros(n, dtype=float)
        pv_charge_arr = np.zeros(n, dtype=float)
        bess_charge_arr = np.zeros(n, dtype=float)
        bess_dis_arr = np.zeros(n, dtype=float)
        grid_import_arr = np.zeros(n, dtype=float)
        curtailed_arr = np.zeros(n, dtype=float)
        losses_arr = np.zeros(n, dtype=float)

        for i in range(n):
            dt = float(interval_hours[i])
            h = int(hour_ict[i])
            dow = int(day_of_week[i])
            pv_i = float(pv_gen_kwh[i])
            ld_i = float(load_kwh[i])

            pv_direct = min(pv_i, ld_i)
            pv_surplus = pv_i - pv_direct
            residual_load = ld_i - pv_direct

            ch_ac = 0.0
            dis_ac = 0.0
            grid_ch_ac = 0.0
            pv_ch_ac = 0.0

            # Priority 1: PV surplus charging (if any)
            if pv_surplus > 0:
                headroom_ac = max(0.0, (e_max - soc) / eta_ch)
                pv_ch_ac = min(pv_surplus, p_max_kw * dt, headroom_ac)
                ch_ac = pv_ch_ac
                soc += ch_ac * eta_ch
                curtailed = pv_surplus - pv_ch_ac
            else:
                curtailed = 0.0

            # Priority 2: Off-peak grid charging (00:00-06:00 daily)
            if (h in charge_hours) and (ch_ac < p_max_kw * dt) and (soc < e_max):
                rem_power_ac = p_max_kw * dt - ch_ac
                headroom_ac = max(0.0, (e_max - soc) / eta_ch)
                grid_ch_ac = min(rem_power_ac, headroom_ac)
                ch_ac += grid_ch_ac
                soc += grid_ch_ac * eta_ch

            # Priority 3: Peak-period discharge (Mon-Sat, time-proportioned)
            if (ch_ac == 0.0) and (dow <= 5) and (h in discharge_weights) and (residual_load > 0) and (soc > e_min):
                w = discharge_weights[h]
                avail_ac = max(0.0, (soc - e_min) * eta_dis)
                dis_ac = min(residual_load * w, p_max_kw * dt * w, avail_ac)
                soc -= dis_ac / eta_dis

            grid_imp = residual_load - dis_ac + grid_ch_ac
            loss_i = ch_ac * (1.0 - eta_ch) + dis_ac * (1.0 / eta_dis - 1.0)

            soc_arr[i] = soc
            pv_direct_arr[i] = pv_direct
            grid_charge_arr[i] = grid_ch_ac
            pv_charge_arr[i] = pv_ch_ac
            bess_charge_arr[i] = ch_ac
            bess_dis_arr[i] = dis_ac
            grid_import_arr[i] = grid_imp
            curtailed_arr[i] = curtailed
            losses_arr[i] = loss_i

        delta = abs(soc_arr[-1] - soc_start_guess)
        if delta <= tol_kwh:
            converged = True
            break
        soc_start_guess = float(soc_arr[-1])

    dispatch_df = pd.DataFrame({
        "timestamp": timestamps,
        "hour_ict": hour_ict,
        "day_of_week": day_of_week,
        "load_kw": load_kw,
        "pv_generation_kwh": pv_gen_kwh,
        "pv_direct_kwh": pv_direct_arr,
        "grid_charge_kwh": grid_charge_arr,
        "pv_charge_kwh": pv_charge_arr,
        "bess_charge_kwh": bess_charge_arr,
        "bess_discharge_kwh": bess_dis_arr,
        "bess_losses_kwh": losses_arr,
        "grid_import_kwh": grid_import_arr,
        "curtailed_pv_kwh": curtailed_arr,
        "soc_kwh": soc_arr,
        "tou_rate_vnd_per_kwh": hourly_rate,
    })

    arb_bill = float(np.sum(grid_import_arr * hourly_rate))
    # Energy balance residual: load + bess_charge + curtailed == pv_gen + grid_import + bess_discharge
    lhs = load_kwh + bess_charge_arr + curtailed_arr
    rhs = pv_gen_kwh + grid_import_arr + bess_dis_arr
    max_resid = float(np.max(np.abs(lhs - rhs)))

    summary = {
        "scenario_id": "PV33.64_BESS100_TOU_ARBITRAGE",
        "pv_capacity_kwp": pv_kwp,
        "bess_capacity_kwh": e_nom,
        "annual_load_kwh": float(np.sum(load_kwh)),
        "annual_pv_generation_kwh": float(np.sum(pv_gen_kwh)),
        "annual_grid_import_kwh": float(np.sum(grid_import_arr)),
        "annual_off_peak_grid_charge_kwh": float(np.sum(grid_charge_arr)),
        "annual_pv_charge_kwh": float(np.sum(pv_charge_arr)),
        "annual_bess_charge_kwh": float(np.sum(bess_charge_arr)),
        "annual_bess_discharge_kwh": float(np.sum(bess_dis_arr)),
        "annual_bess_losses_kwh": float(np.sum(losses_arr)),
        "annual_curtailed_pv_kwh": float(np.sum(curtailed_arr)),
        "equivalent_full_cycles": float(np.sum(bess_dis_arr) / (0.70 * e_nom)),
        "annual_electricity_bill_vnd": arb_bill,
        "cyclic_soc_converged": converged,
        "cyclic_soc_iterations": iters,
        "cyclic_soc_delta_kwh": float(delta),
        "max_hourly_energy_balance_residual_kwh": max_resid,
        "soc_min_observed_kwh": float(np.min(soc_arr)),
        "soc_max_observed_kwh": float(np.max(soc_arr)),
    }
    return summary, dispatch_df


def generate_charts(
    econ_df: pd.DataFrame,
    cf_df: pd.DataFrame,
    sens_df: pd.DataFrame,
    arb_comp: dict[str, Any],
    chart_dir: Path,
) -> list[str]:
    chart_dir.mkdir(parents=True, exist_ok=True)
    generated: list[str] = []

    # 1. Annual electricity cost comparison (Year 1, PV-only vs grid-only + BESS note)
    pv_only = econ_df[econ_df["bess_capacity_kwh"] == 0.0].sort_values("pv_capacity_kwp")
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    labels = [f"{int(x) if x == int(x) else x}" for x in pv_only["pv_capacity_kwp"]]
    bills_m = pv_only["yr1_electricity_bill_vnd"] / 1e6
    bars = ax.bar(labels, bills_m, color="#2E6F9E", width=0.6)
    ax.set_xlabel("PV Capacity (kWp) — Identical across all BESS sizes in frozen WP3 base case")
    ax.set_ylabel("Year-1 Electricity Bill (Million VND, ex-VAT)")
    ax.set_title("WP4 Base Case: Year-1 Annual Electricity Cost by PV Capacity")
    ax.grid(axis="y", alpha=0.3)
    for b in bars:
        ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 4, f"{b.get_height():.1f}", ha="center", va="bottom", fontsize=8)
    p1 = chart_dir / "wp4_annual_electricity_cost.png"
    fig.tight_layout()
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    generated.append(str(p1.relative_to(PROJECT_ROOT)))

    # 2. NPV heatmap across all 48 PV x BESS scenarios
    piv = econ_df.pivot(index="pv_capacity_kwp", columns="bess_capacity_kwh", values="npv_vnd") / 1e6
    fig, ax = plt.subplots(figsize=(8.5, 5.2))
    im = ax.imshow(piv.values, cmap="RdYlGn", aspect="auto", origin="lower")
    ax.set_xticks(range(len(piv.columns)))
    ax.set_xticklabels([f"{int(c)}" for c in piv.columns])
    ax.set_yticks(range(len(piv.index)))
    ax.set_yticklabels([f"{int(r) if r == int(r) else r}" for r in piv.index])
    ax.set_xlabel("BESS Capacity (kWh)")
    ax.set_ylabel("PV Capacity (kWp)")
    ax.set_title("WP4 Base Case: 10-Year NPV (Million VND, Real 8% Discount Rate)")
    for i in range(len(piv.index)):
        for j in range(len(piv.columns)):
            ax.text(j, i, f"{piv.values[i, j]:.0f}", ha="center", va="center", fontsize=7.5, color="black")
    fig.colorbar(im, ax=ax, label="NPV (Million VND)")
    p2 = chart_dir / "wp4_npv_heatmap.png"
    fig.tight_layout()
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    generated.append(str(p2.relative_to(PROJECT_ROOT)))

    # 3. Cumulative cash flow for representative configurations
    rep_ids = ["PV0_BESS0", "PV33.64_BESS0", "PV33.64_BESS100"]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    colors = {"PV0_BESS0": "#666666", "PV33.64_BESS0": "#2A9D8F", "PV33.64_BESS100": "#D1495B"}
    for sid in rep_ids:
        sub = cf_df[cf_df["scenario_id"] == sid].sort_values("year_index")
        ax.plot(sub["year_index"], sub["cumulative_cash_flow_vnd"] / 1e6, marker="o", label=sid, color=colors.get(sid))
    ax.axhline(0, color="black", linewidth=0.9, linestyle="--")
    ax.set_xlabel("Project Year (0 = Initial CAPEX, 1–10 = 2027–2036)")
    ax.set_ylabel("Cumulative Undiscounted Cash Flow (Million VND, Real)")
    ax.set_title("WP4 Base Case: Cumulative Cash Flow — Representative Configurations")
    ax.legend()
    ax.grid(alpha=0.3)
    p3 = chart_dir / "wp4_cumulative_cash_flow.png"
    fig.tight_layout()
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    generated.append(str(p3.relative_to(PROJECT_ROOT)))

    # 4. Sensitivity tornado chart for PV33.64_BESS0 NPV
    rep_sens = sens_df[sens_df["scenario_id"] == "PV33.64_BESS0"].copy()
    base_npv = float(econ_df.loc[econ_df["scenario_id"] == "PV33.64_BESS0", "npv_vnd"].iloc[0]) / 1e6
    params = rep_sens["parameter"].unique()
    fig, ax = plt.subplots(figsize=(8.8, 4.8))
    y_pos = np.arange(len(params))
    lows, highs = [], []
    for p in params:
        vals = rep_sens[rep_sens["parameter"] == p]["npv_vnd"].values / 1e6
        lows.append(float(np.min(vals)) - base_npv)
        highs.append(float(np.max(vals)) - base_npv)
    ax.barh(y_pos, lows, color="#D1495B", label="Downside vs Base")
    ax.barh(y_pos, highs, color="#2A9D8F", label="Upside vs Base")
    ax.axvline(0, color="black", linewidth=0.9)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(params)
    ax.set_xlabel(f"Change in 10-Year NPV vs Base ({base_npv:.1f} M VND)")
    ax.set_title("WP4 Sensitivity Analysis: PV33.64_BESS0 NPV Impact")
    ax.legend()
    ax.grid(axis="x", alpha=0.3)
    p4 = chart_dir / "wp4_sensitivity_npv.png"
    fig.tight_layout()
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    generated.append(str(p4.relative_to(PROJECT_ROOT)))

    # 5. Alternative TOU arbitrage comparison (33.64 kWp PV + 100 kWh BESS)
    comp_labels = ["PV33.64_BESS0\n(PV-only)", "PV33.64_BESS100\n(Frozen Base)", "PV33.64_BESS100\n(TOU Arbitrage)"]
    comp_bills = [
        arb_comp["pv_only"]["yr1_electricity_bill_vnd"] / 1e6,
        arb_comp["base_pv_bess"]["yr1_electricity_bill_vnd"] / 1e6,
        arb_comp["tou_arbitrage"]["annual_electricity_bill_vnd"] / 1e6,
    ]
    comp_npvs = [
        arb_comp["pv_only"]["npv_vnd"] / 1e6,
        arb_comp["base_pv_bess"]["npv_vnd"] / 1e6,
        arb_comp["tou_arbitrage"]["npv_vnd"] / 1e6,
    ]
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.2, 4.5))
    ax1.bar(comp_labels, comp_bills, color=["#2A9D8F", "#8D99AE", "#E9C46A"])
    ax1.set_ylabel("Year-1 Electricity Bill (Million VND)")
    ax1.set_title("Year-1 Electricity Bill")
    ax1.grid(axis="y", alpha=0.3)
    ax2.bar(comp_labels, comp_npvs, color=["#2A9D8F", "#8D99AE", "#E9C46A"])
    ax2.axhline(0, color="black", linewidth=0.8, linestyle="--")
    ax2.set_ylabel("10-Year NPV (Million VND)")
    ax2.set_title("10-Year NPV (Real 8%)")
    ax2.grid(axis="y", alpha=0.3)
    fig.suptitle("WP4 Alternative Operating Sensitivity: Off-Peak Grid Charging TOU Arbitrage")
    p5 = chart_dir / "wp4_tou_arbitrage_comparison.png"
    fig.tight_layout()
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    generated.append(str(p5.relative_to(PROJECT_ROOT)))

    return generated


def main() -> None:
    wp4_cfg = load_yaml(PROJECT_ROOT / "config" / "wp4_economic_assumptions.yaml")
    io_cfg = wp4_cfg["io"]
    meta = wp4_cfg["metadata"]
    params = wp4_cfg["parameters"]
    tariff_cfg = wp4_cfg["tariff"]

    master = pd.read_csv(PROJECT_ROOT / io_cfg["master_input_csv"])
    pv_df = pd.read_csv(PROJECT_ROOT / io_cfg["pv_input_csv"])
    wp3_sum = pd.read_csv(PROJECT_ROOT / io_cfg["wp3_scenario_summary_csv"])

    load_kw = master["load_base_kw"].to_numpy(dtype=float)
    pv_ref_kwh = pv_df["pv_energy_kwh"].to_numpy(dtype=float)
    interval_hours = master["interval_hours"].to_numpy(dtype=float)
    hour_ict = master["hour_ict"].to_numpy(dtype=int)
    day_of_week = master["day_of_week"].to_numpy(dtype=int)
    timestamps = master["timestamp"]

    voltage_base = tariff_cfg["voltage_level_base"]
    base_rates = tariff_cfg["rates_vnd_per_kwh_ex_vat"][voltage_base]
    hourly_rate, _period_label = build_hourly_tou_rates(hour_ict, day_of_week, base_rates)

    horizon = int(meta["analysis_horizon_years"])
    start_year = int(meta["analysis_period_start_year"])

    capex_pv = float(params["capex_pv_vnd_per_kwp"]["value"])
    capex_bess = float(params["capex_bess_vnd_per_kwh"]["value"])
    opex_pv_pct = float(params["opex_pv_pct_capex_per_yr"]["value"])
    opex_bess_pct = float(params["opex_bess_pct_capex_per_yr"]["value"])
    pv_deg = float(params["pv_annual_degradation_rate"]["value"])
    disc_rate = float(params["discount_rate_real"]["value"])
    tariff_esc = float(params["real_tariff_escalation_per_yr"]["value"])
    res_pv = float(params["pv_year10_residual_fraction"]["value"])
    res_bess = float(params["bess_year10_residual_fraction"]["value"])

    scenario_rows: list[dict[str, Any]] = []
    all_cf_rows: list[dict[str, Any]] = []
    max_wp3_reconcil_err = 0.0

    for _, row in wp3_sum.iterrows():
        sid = str(row["scenario_id"])
        cat = str(row["category"])
        pv_kwp = float(row["pv_capacity_kwp"])
        bess_kwh = float(row["bess_capacity_kwh"])
        wp3_grid_imp = float(row["grid_import_kwh"])

        summary, cf_rows = run_cash_flow_schedule(
            load_kw=load_kw,
            pv_ref_kwh=pv_ref_kwh,
            interval_hours=interval_hours,
            hourly_rate=hourly_rate,
            pv_kwp=pv_kwp,
            bess_kwh=bess_kwh,
            capex_pv_per_kwp=capex_pv,
            capex_bess_per_kwh=capex_bess,
            opex_pv_pct=opex_pv_pct,
            opex_bess_pct=opex_bess_pct,
            pv_degradation=pv_deg,
            discount_rate=disc_rate,
            tariff_escalation=tariff_esc,
            horizon_years=horizon,
            start_year=start_year,
            residual_pv_frac=res_pv,
            residual_bess_frac=res_bess,
        )

        reconcil_err = abs(summary["yr1_grid_import_kwh"] - wp3_grid_imp)
        max_wp3_reconcil_err = max(max_wp3_reconcil_err, reconcil_err)

        rec = {
            "scenario_id": sid,
            "category": cat,
            "pv_capacity_kwp": pv_kwp,
            "bess_capacity_kwh": bess_kwh,
            "wp3_grid_import_kwh": wp3_grid_imp,
            "reconciliation_abs_err_kwh": reconcil_err,
            **summary,
        }
        scenario_rows.append(rec)

        for r in cf_rows:
            all_cf_rows.append({"scenario_id": sid, "pv_capacity_kwp": pv_kwp, "bess_capacity_kwh": bess_kwh, **r})

    econ_df = pd.DataFrame(scenario_rows)
    cf_df = pd.DataFrame(all_cf_rows)

    # Alternative TOU arbitrage sensitivity (33.64 kWp PV + 100 kWh BESS)
    arb_cfg = wp4_cfg["alternative_tou_arbitrage"]
    arb_tech, arb_dispatch_df = run_tou_arbitrage_simulation(
        timestamps, load_kw, pv_ref_kwh, interval_hours, hour_ict, day_of_week, hourly_rate, arb_cfg
    )
    base_100 = econ_df.loc[econ_df["scenario_id"] == "PV33.64_BESS100"].iloc[0].to_dict()
    base_0 = econ_df.loc[econ_df["scenario_id"] == "PV33.64_BESS0"].iloc[0].to_dict()
    incremental_arb_savings_yr1 = float(base_100["yr1_electricity_bill_vnd"] - arb_tech["annual_electricity_bill_vnd"])
    cycle_cost_per_kwh = float(arb_cfg["cycle_degradation_cost_vnd_per_kwh_discharged"])
    annual_cycle_cost = arb_tech["annual_bess_discharge_kwh"] * cycle_cost_per_kwh

    arb_fin, _arb_cf = run_cash_flow_schedule(
        load_kw=load_kw,
        pv_ref_kwh=pv_ref_kwh,
        interval_hours=interval_hours,
        hourly_rate=hourly_rate,
        pv_kwp=float(arb_cfg["representative_pv_kwp"]),
        bess_kwh=float(arb_cfg["representative_bess_kwh"]),
        capex_pv_per_kwp=capex_pv,
        capex_bess_per_kwh=capex_bess,
        opex_pv_pct=opex_pv_pct,
        opex_bess_pct=opex_bess_pct,
        pv_degradation=pv_deg,
        discount_rate=disc_rate,
        tariff_escalation=tariff_esc,
        horizon_years=horizon,
        start_year=start_year,
        annual_arb_incremental_savings_yr1=incremental_arb_savings_yr1,
        annual_arb_cycle_cost_yr1=annual_cycle_cost,
        residual_pv_frac=res_pv,
        residual_bess_frac=res_bess,
    )
    arb_combined = {
        **arb_tech,
        "incremental_savings_vs_base_bess_yr1_vnd": incremental_arb_savings_yr1,
        "annual_cycle_degradation_cost_vnd": annual_cycle_cost,
        "capex_total_vnd": arb_fin["capex_total_vnd"],
        "annual_om_total_vnd": arb_fin["annual_om_total_vnd"],
        "npv_vnd": arb_fin["npv_vnd"],
        "irr": arb_fin["irr"],
        "simple_payback_years": arb_fin["simple_payback_years"],
        "discounted_payback_years": arb_fin["discounted_payback_years"],
    }

    # Focused sensitivity analysis
    sens_cfg = wp4_cfg["sensitivity"]
    sens_rows: list[dict[str, Any]] = []
    for sid in [sens_cfg["representative_scenario_id"], sens_cfg["representative_bess_scenario_id"]]:
        r0 = econ_df.loc[econ_df["scenario_id"] == sid].iloc[0]
        p_kwp = float(r0["pv_capacity_kwp"])
        b_kwh = float(r0["bess_capacity_kwh"])

        for mult in sens_cfg["pv_capex_multipliers"]:
            s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate, p_kwp, b_kwh,
                                          capex_pv * mult, capex_bess, opex_pv_pct, opex_bess_pct, pv_deg,
                                          disc_rate, tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
            sens_rows.append({"scenario_id": sid, "parameter": "PV CAPEX", "case_value": f"{mult:.2f}x", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        if b_kwh > 0:
            for mult in sens_cfg["bess_capex_multipliers"]:
                s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate, p_kwp, b_kwh,
                                              capex_pv, capex_bess * mult, opex_pv_pct, opex_bess_pct, pv_deg,
                                              disc_rate, tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
                sens_rows.append({"scenario_id": sid, "parameter": "BESS CAPEX", "case_value": f"{mult:.2f}x", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        for mult in sens_cfg["tariff_level_multipliers"]:
            s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate * mult, p_kwp, b_kwh,
                                          capex_pv, capex_bess, opex_pv_pct, opex_bess_pct, pv_deg,
                                          disc_rate, tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
            sens_rows.append({"scenario_id": sid, "parameter": "Tariff Level", "case_value": f"{mult:.2f}x", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        for esc in sens_cfg["tariff_escalation_rates"]:
            s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate, p_kwp, b_kwh,
                                          capex_pv, capex_bess, opex_pv_pct, opex_bess_pct, pv_deg,
                                          disc_rate, float(esc), horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
            sens_rows.append({"scenario_id": sid, "parameter": "Tariff Escalation", "case_value": f"{esc*100:.1f}%/yr", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        for dr in sens_cfg["discount_rates"]:
            s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate, p_kwp, b_kwh,
                                          capex_pv, capex_bess, opex_pv_pct, opex_bess_pct, pv_deg,
                                          float(dr), tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
            sens_rows.append({"scenario_id": sid, "parameter": "Discount Rate", "case_value": f"{dr*100:.1f}%", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        for deg in sens_cfg["pv_degradation_rates"]:
            s, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, hourly_rate, p_kwp, b_kwh,
                                          capex_pv, capex_bess, opex_pv_pct, opex_bess_pct, float(deg),
                                          disc_rate, tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
            sens_rows.append({"scenario_id": sid, "parameter": "PV Degradation", "case_value": f"{deg*100:.1f}%/yr", "npv_vnd": s["npv_vnd"], "simple_payback_years": s["simple_payback_years"]})

        mv_rates = tariff_cfg["rates_vnd_per_kwh_ex_vat"][sens_cfg["alternative_voltage_level"]]
        mv_hourly_rate, _ = build_hourly_tou_rates(hour_ict, day_of_week, mv_rates)
        s_mv, _ = run_cash_flow_schedule(load_kw, pv_ref_kwh, interval_hours, mv_hourly_rate, p_kwp, b_kwh,
                                         capex_pv, capex_bess, opex_pv_pct, opex_bess_pct, pv_deg,
                                         disc_rate, tariff_esc, horizon, start_year, residual_pv_frac=res_pv, residual_bess_frac=res_bess)
        sens_rows.append({"scenario_id": sid, "parameter": "Voltage Level (MV)", "case_value": "medium_voltage_gt_1kv", "npv_vnd": s_mv["npv_vnd"], "simple_payback_years": s_mv["simple_payback_years"]})

    # Alternative TOU arbitrage: cycle-degradation cost sensitivity
    arb_cycle_cost_levels = sens_cfg["arb_cycle_cost_sensitivity_vnd_per_kwh_discharged"]
    arb_discharge_kwh = float(arb_tech["annual_bess_discharge_kwh"])

    for cost_per_kwh in arb_cycle_cost_levels:
        annual_cycle_cost_sensitivity = arb_discharge_kwh * float(cost_per_kwh)

        s_arb_cycle, _ = run_cash_flow_schedule(
            load_kw=load_kw,
            pv_ref_kwh=pv_ref_kwh,
            interval_hours=interval_hours,
            hourly_rate=hourly_rate,
            pv_kwp=float(arb_cfg["representative_pv_kwp"]),
            bess_kwh=float(arb_cfg["representative_bess_kwh"]),
            capex_pv_per_kwp=capex_pv,
            capex_bess_per_kwh=capex_bess,
            opex_pv_pct=opex_pv_pct,
            opex_bess_pct=opex_bess_pct,
            pv_degradation=pv_deg,
            discount_rate=disc_rate,
            tariff_escalation=tariff_esc,
            horizon_years=horizon,
            start_year=start_year,
            annual_arb_incremental_savings_yr1=incremental_arb_savings_yr1,
            annual_arb_cycle_cost_yr1=annual_cycle_cost_sensitivity,
            residual_pv_frac=res_pv,
            residual_bess_frac=res_bess,
        )

        sens_rows.append({
            "scenario_id": "PV33.64_BESS100_TOU_ARBITRAGE",
            "parameter": "BESS Cycle Degradation Cost",
            "case_value": f"{float(cost_per_kwh):,.0f} VND/kWh discharged",
            "npv_vnd": s_arb_cycle["npv_vnd"],
            "simple_payback_years": s_arb_cycle["simple_payback_years"],
        })  

    sens_df = pd.DataFrame(sens_rows)

    # Save CSV outputs
    econ_df.to_csv(PROJECT_ROOT / io_cfg["scenario_economics_csv"], index=False)
    cf_df.to_csv(PROJECT_ROOT / io_cfg["annual_cash_flows_csv"], index=False)
    sens_df.to_csv(PROJECT_ROOT / io_cfg["sensitivity_csv"], index=False)
    pd.DataFrame([arb_combined]).to_csv(PROJECT_ROOT / io_cfg["arbitrage_summary_csv"], index=False)
    arb_dispatch_df.to_csv(PROJECT_ROOT / io_cfg["arbitrage_dispatch_csv"], index=False)

    arb_comp = {
        "pv_only": base_0,
        "base_pv_bess": base_100,
        "tou_arbitrage": arb_combined,
    }
    charts = generate_charts(econ_df, cf_df, sens_df, arb_comp, PROJECT_ROOT / io_cfg["chart_dir"])

    best_idx = econ_df["npv_vnd"].idxmax()
    best_row = econ_df.loc[best_idx].to_dict()

    summary_payload = {
        "model": meta["model_name"],
        "execution_status": "COMPLETED",
        "analysis_period": f"{start_year}-{start_year + horizon - 1}",
        "currency": meta["currency"],
        "price_framework": meta["price_framework"],
        "vat_included": meta["vat_included"],
        "scenario_count": int(len(econ_df)),
        "max_wp3_grid_import_reconciliation_err_kwh": float(max_wp3_reconcil_err),
        "best_base_case_by_npv": best_row,
        "representative_scenarios": {
            "PV0_BESS0": econ_df.loc[econ_df["scenario_id"] == "PV0_BESS0"].iloc[0].to_dict(),
            "PV33.64_BESS0": base_0,
            "PV33.64_BESS100": base_100,
        },
        "alternative_tou_arbitrage": arb_combined,
        "charts_generated": charts,
    }
    with (PROJECT_ROOT / io_cfg["summary_json"]).open("w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2)

    print(f"WP4 model completed: {len(econ_df)} scenarios, max WP3 reconciliation err = {max_wp3_reconcil_err:.6e} kWh")
    print(f"Best base-case NPV: {best_row['scenario_id']} = {best_row['npv_vnd']:,.0f} VND")
    print(f"Alternative TOU arbitrage NPV (PV33.64_BESS100): {arb_combined['npv_vnd']:,.0f} VND (vs base {base_100['npv_vnd']:,.0f} VND)")


if __name__ == "__main__":
    main()
