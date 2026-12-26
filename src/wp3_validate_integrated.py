"""
WP3 — Independent QA Validation & Chart Generation for PV-BESS Simulation.

Validates:
- All 48 scenario summary records (QA indicators, metric bounds, baseline rules)
- All 3 representative hourly dispatch series (recalculated AC energy balance,
  SOC bounds, power limits, no simultaneous ch/dis, no grid charging/export,
  cyclic SOC closure, annual metric reconciliation, timestamp integrity)

Outputs:
- results/tables/wp3_integrated_qa_summary.json
- results/charts/wp3_annual_energy_comparison.png
- results/charts/wp3_pv_bess_performance_heatmap.png
- results/charts/wp3_grid_import_comparison.png
- results/charts/wp3_hourly_dispatch_sample.png
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
WP3_CONFIG_PATH = REPO_ROOT / "config" / "wp3_bess_assumptions.yaml"

EXPECTED_HOURS = 8760


def load_yaml(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def add_check(checks: list[dict[str, Any]], name: str, status: str, detail: str) -> None:
    if status not in {"PASS", "FAIL", "WARNING", "NOT CHECKED"}:
        raise ValueError(f"Invalid QA status: {status}")
    checks.append({"check": name, "status": status, "detail": detail})


def generate_charts(
    df_sum: pd.DataFrame,
    df_rep: pd.DataFrame,
    chart_dir: Path,
    max_pv: float,
    rep_bess: float,
) -> list[str]:
    chart_dir.mkdir(parents=True, exist_ok=True)
    saved: list[str] = []

    # 1. Annual energy comparison across 3 representative scenarios
    rep_ids = [
        "PV0_BESS0",
        f"PV{max_pv:g}_BESS0",
        f"PV{max_pv:g}_BESS{rep_bess:g}",
    ]
    labels = [
        "Grid-only\n(0 kWp / 0 kWh)",
        f"PV-only\n({max_pv:g} kWp / 0 kWh)",
        f"PV + BESS\n({max_pv:g} kWp / {rep_bess:g} kWh)",
    ]
    sub = df_sum.set_index("scenario_id").loc[rep_ids]

    x = np.arange(len(rep_ids))
    width = 0.2
    fig, ax = plt.subplots(figsize=(9, 5.2))
    ax.bar(x - 1.5 * width, sub["grid_import_kwh"] / 1000.0, width, label="Grid Import")
    ax.bar(x - 0.5 * width, sub["direct_pv_to_load_kwh"] / 1000.0, width, label="Direct PV Use")
    ax.bar(x + 0.5 * width, sub["bess_discharge_kwh"] / 1000.0, width, label="BESS Discharge")
    ax.bar(x + 1.5 * width, sub["curtailed_pv_kwh"] / 1000.0, width, label="Curtailed PV")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylabel("Annual Energy (MWh/year)")
    ax.set_title("WP3: Annual Energy Comparison — Representative Scenarios (2025 Proxy)")
    ax.legend(frameon=True)
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    p1 = chart_dir / "wp3_annual_energy_comparison.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    saved.append(str(p1.relative_to(REPO_ROOT)))

    # 2. SSR heatmap (PV x BESS)
    pivot_ssr = df_sum.pivot(
        index="pv_capacity_kwp", columns="bess_capacity_kwh", values="ssr"
    ).sort_index(ascending=True) * 100.0

    fig, ax = plt.subplots(figsize=(8.2, 5.6))
    im = ax.imshow(pivot_ssr.values, aspect="auto", cmap="YlGn", origin="lower")
    ax.set_xticks(range(len(pivot_ssr.columns)))
    ax.set_xticklabels([f"{c:g}" for c in pivot_ssr.columns])
    ax.set_yticks(range(len(pivot_ssr.index)))
    ax.set_yticklabels([f"{r:g}" for r in pivot_ssr.index])
    ax.set_xlabel("BESS Nominal Capacity (kWh)")
    ax.set_ylabel("PV Capacity (kWp)")
    ax.set_title("WP3: PV Self-Sufficiency Ratio (SSR, %) Across Scenarios")
    for i in range(pivot_ssr.shape[0]):
        for j in range(pivot_ssr.shape[1]):
            val = pivot_ssr.values[i, j]
            ax.text(j, i, f"{val:.1f}%", ha="center", va="center", fontsize=8, color="black")
    cbar = fig.colorbar(im, ax=ax)
    cbar.set_label("SSR (%)")
    fig.tight_layout()
    p2 = chart_dir / "wp3_pv_bess_performance_heatmap.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    saved.append(str(p2.relative_to(REPO_ROOT)))

    # 3. Annual grid import vs BESS capacity for selected PV capacities
    selected_pvs = [0.0, 10.0, 20.0, 30.0, max_pv]
    fig, ax = plt.subplots(figsize=(8.5, 5.0))
    for pv_cap in selected_pvs:
        s = df_sum[np.isclose(df_sum["pv_capacity_kwp"], pv_cap)].sort_values("bess_capacity_kwh")
        if len(s) > 0:
            ax.plot(
                s["bess_capacity_kwh"],
                s["grid_import_kwh"] / 1000.0,
                marker="o",
                label=f"{pv_cap:g} kWp",
            )
    ax.set_xlabel("BESS Nominal Capacity (kWh)")
    ax.set_ylabel("Annual Grid Import (MWh/year)")
    ax.set_title("WP3: Annual Grid Import vs. BESS Capacity")
    ax.legend(title="PV Capacity", frameon=True)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    p3 = chart_dir / "wp3_grid_import_comparison.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    saved.append(str(p3.relative_to(REPO_ROOT)))

    # 4. 48-hour sample dispatch for max PV + 100 kWh BESS
    rep_id = f"PV{max_pv:g}_BESS{rep_bess:g}"
    d_rep = df_rep[df_rep["scenario_id"] == rep_id].copy().reset_index(drop=True)
    # Pick a high-solar 48-hour window around mid-year (first 48 hours of June)
    d_rep["ts_dt"] = pd.to_datetime(d_rep["timestamp"])
    june_idx = d_rep.index[d_rep["ts_dt"].dt.month == 6]
    start = int(june_idx[0]) if len(june_idx) >= 48 else 0
    sample = d_rep.iloc[start : start + 48].copy()
    hrs = np.arange(len(sample))

    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(10.5, 6.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1]})
    ax1.plot(hrs, sample["load_kw"], label="Hotel Load", color="black", linewidth=1.8)
    ax1.plot(hrs, sample["pv_generation_kw"], label="PV Generation", color="#e69f00", linewidth=1.8)
    ax1.plot(hrs, sample["grid_import_kw"], label="Grid Import", color="#0072b2", linestyle="--", linewidth=1.5)
    ax1.bar(hrs, sample["bess_charge_kw"], width=0.6, alpha=0.45, color="#009e73", label="BESS Charge")
    ax1.bar(hrs, -sample["bess_discharge_kw"], width=0.6, alpha=0.45, color="#d55e00", label="BESS Discharge (neg.)")
    ax1.set_ylabel("Power (kW)")
    ax1.set_title(f"WP3: 48-Hour Sample Dispatch — {max_pv:g} kWp PV + {rep_bess:g} kWh BESS")
    ax1.legend(loc="upper right", ncol=3, fontsize=8, frameon=True)
    ax1.grid(alpha=0.3)

    ax2.plot(hrs, sample["soc_pct"], color="#6a3d9a", linewidth=1.8, label="BESS SOC (%)")
    ax2.axhline(20, color="gray", linestyle=":", linewidth=1.0, label="SOC Bounds (20%–90%)")
    ax2.axhline(90, color="gray", linestyle=":", linewidth=1.0)
    ax2.set_ylim(0, 100)
    ax2.set_ylabel("SOC (%)")
    ax2.set_xlabel("Hour Index (48-hour window in June 2025)")
    ax2.legend(loc="upper right", fontsize=8, frameon=True)
    ax2.grid(alpha=0.3)

    fig.tight_layout()
    p4 = chart_dir / "wp3_hourly_dispatch_sample.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    saved.append(str(p4.relative_to(REPO_ROOT)))

    return saved


def main() -> None:
    cfg = load_yaml(CONFIG_PATH)
    wp3_cfg = load_yaml(WP3_CONFIG_PATH)
    io_cfg = wp3_cfg["io"]
    sim_cfg = wp3_cfg["simulation"]

    summary_csv = REPO_ROOT / io_cfg["scenario_summary_csv"]
    rep_csv = REPO_ROOT / io_cfg["representative_dispatch_csv"]
    qa_json_path = REPO_ROOT / io_cfg["qa_summary_json"]
    chart_dir = REPO_ROOT / io_cfg["chart_dir"]

    df_sum = pd.read_csv(summary_csv, keep_default_na=False)
    df_rep = pd.read_csv(rep_csv)

    # Convert numeric columns in df_sum cleanly (preserving "N/A" in scr)
    num_cols = [c for c in df_sum.columns if c not in {"scenario_id", "category", "scr", "cyclic_soc_converged",
                                                       "qa_energy_balance", "qa_soc_bounds", "qa_power_limits",
                                                       "qa_no_simultaneous", "qa_no_grid_charging",
                                                       "qa_no_grid_export", "qa_non_negative"}]
    for c in num_cols:
        df_sum[c] = pd.to_numeric(df_sum[c])

    def as_bool_series(col: str) -> pd.Series:
        return df_sum[col].astype(str).str.lower() == "true"

    pv_range = [float(x) for x in cfg["pv"]["capacity_range_kwp_recommended"]]
    bess_range = [float(x) for x in cfg["bess"]["capacity_range_kwh"]]
    expected_scenarios = len(pv_range) * len(bess_range)
    max_pv = max(pv_range)
    rep_bess = float(sim_cfg["representative_bess_kwh"])
    eb_tol = float(sim_cfg["energy_balance_tolerance_kwh"])
    p_tol = float(sim_cfg["power_limit_tolerance_kw"])
    soc_tol = float(sim_cfg["soc_bound_tolerance_kwh"])
    sim_tol = float(sim_cfg["simultaneous_flow_tolerance_kwh"])
    cyclic_tol = float(cfg["bess"]["cyclic_soc_tolerance_kwh"])
    soc_min_frac = float(cfg["bess"]["soc_min"])
    soc_max_frac = float(cfg["bess"]["soc_max"])
    duration_h = float(cfg["bess"]["duration_hours"])

    checks: list[dict[str, Any]] = []

    # --- A. Summary-level checks across all 48 scenarios ---
    add_check(
        checks,
        "scenario_count",
        "PASS" if len(df_sum) == expected_scenarios else "FAIL",
        f"Found {len(df_sum)} scenarios (expected {expected_scenarios}).",
    )

    conv_ok = int(as_bool_series("cyclic_soc_converged").sum())
    add_check(
        checks,
        "all_scenarios_cyclic_soc_converged",
        "PASS" if conv_ok == len(df_sum) else "WARNING",
        f"{conv_ok}/{len(df_sum)} scenarios converged cyclically within {cyclic_tol} kWh.",
    )

    for col, label in [
        ("qa_energy_balance", "all_scenarios_energy_balance_flag"),
        ("qa_soc_bounds", "all_scenarios_soc_bounds_flag"),
        ("qa_power_limits", "all_scenarios_power_limits_flag"),
        ("qa_no_simultaneous", "all_scenarios_no_simultaneous_flag"),
        ("qa_no_grid_charging", "all_scenarios_no_grid_charging_flag"),
        ("qa_no_grid_export", "all_scenarios_no_grid_export_flag"),
        ("qa_non_negative", "all_scenarios_non_negative_flag"),
    ]:
        ok_count = int(as_bool_series(col).sum())
        add_check(
            checks,
            label,
            "PASS" if ok_count == len(df_sum) else "FAIL",
            f"{ok_count}/{len(df_sum)} scenarios passed {col}.",
        )

    # SSR + Grid dependency = 1
    ssr_gd_diff = float(np.max(np.abs((df_sum["ssr"] + df_sum["grid_dependency"]) - 1.0)))
    add_check(
        checks,
        "ssr_plus_grid_dependency_equals_one",
        "PASS" if ssr_gd_diff <= 1e-4 else "FAIL",
        f"Max |SSR + Grid_dependency - 1| = {ssr_gd_diff:.2e}.",
    )

    # SCR zero-PV convention
    zero_pv = df_sum[df_sum["pv_capacity_kwp"] == 0.0]
    zero_pv_scr_ok = bool((zero_pv["scr"].astype(str) == str(sim_cfg["zero_pv_scr_convention"])).all())
    add_check(
        checks,
        "zero_pv_scr_convention",
        "PASS" if zero_pv_scr_ok else "FAIL",
        f"All {len(zero_pv)} zero-PV scenarios use SCR='{sim_cfg['zero_pv_scr_convention']}'.",
    )

    # Zero-PV scenarios have zero BESS activity
    zero_pv_bess_ok = bool(
        (zero_pv["bess_charge_kwh"].abs() <= 1e-6).all()
        and (zero_pv["bess_discharge_kwh"].abs() <= 1e-6).all()
    )
    add_check(
        checks,
        "zero_pv_no_bess_activity",
        "PASS" if zero_pv_bess_ok else "FAIL",
        "Zero-PV scenarios have zero BESS charge/discharge (no grid charging).",
    )

    # Zero-BESS scenarios have zero BESS activity
    zero_bess = df_sum[df_sum["bess_capacity_kwh"] == 0.0]
    zero_bess_ok = bool(
        (zero_bess["bess_charge_kwh"].abs() <= 1e-6).all()
        and (zero_bess["bess_discharge_kwh"].abs() <= 1e-6).all()
    )
    add_check(
        checks,
        "zero_bess_no_bess_activity",
        "PASS" if zero_bess_ok else "FAIL",
        f"All {len(zero_bess)} zero-BESS scenarios have zero BESS charge/discharge.",
    )

    # --- B. Independent verification of the 3 representative hourly exports ---
    rep_expected = ["PV0_BESS0", f"PV{max_pv:g}_BESS0", f"PV{max_pv:g}_BESS{rep_bess:g}"]
    found_reps = sorted(df_rep["scenario_id"].unique().tolist())
    add_check(
        checks,
        "representative_scenario_set",
        "PASS" if set(found_reps) == set(rep_expected) else "FAIL",
        f"Found {found_reps} (expected {rep_expected}).",
    )

    for sid in rep_expected:
        d = df_rep[df_rep["scenario_id"] == sid].reset_index(drop=True)
        row_sum = df_sum[df_sum["scenario_id"] == sid].iloc[0]
        bess_kwh = float(row_sum["bess_capacity_kwh"])
        p_max_kw = (bess_kwh / duration_h) if bess_kwh > 0.0 else 0.0
        soc_min_kwh = soc_min_frac * bess_kwh
        soc_max_kwh = soc_max_frac * bess_kwh

        # Row count & timestamp integrity
        ts_ok = len(d) == EXPECTED_HOURS and not d["timestamp"].isna().any() and not d["timestamp"].duplicated().any()
        add_check(checks, f"{sid}_timestamps_and_rows", "PASS" if ts_ok else "FAIL", f"{len(d)} rows.")

        # Recalculate hourly AC energy balance (dt = 1.0 h)
        residual = (
            d["pv_generation_kw"] + d["grid_import_kw"] + d["bess_discharge_kw"]
            - (d["load_kw"] + d["bess_charge_kw"] + d["curtailed_pv_kw"])
        )
        max_res = float(residual.abs().max())
        add_check(
            checks,
            f"{sid}_hourly_energy_balance",
            "PASS" if max_res <= eb_tol else "FAIL",
            f"Max |residual| = {max_res:.2e} kWh.",
        )

        # SOC bounds
        soc_ok = bool((d["soc_kwh"] >= soc_min_kwh - soc_tol).all() and (d["soc_kwh"] <= soc_max_kwh + soc_tol).all())
        add_check(checks, f"{sid}_soc_bounds", "PASS" if soc_ok else "FAIL", f"[{d['soc_kwh'].min():.3f}, {d['soc_kwh'].max():.3f}] kWh.")

        # Power limits
        p_ok = bool((d["bess_charge_kw"] <= p_max_kw + p_tol).all() and (d["bess_discharge_kw"] <= p_max_kw + p_tol).all())
        add_check(checks, f"{sid}_power_limits", "PASS" if p_ok else "FAIL", f"p_max = {p_max_kw:.2f} kW.")

        # No simultaneous ch/dis
        sim_ok = bool((~((d["bess_charge_kw"] > sim_tol) & (d["bess_discharge_kw"] > sim_tol))).all())
        add_check(checks, f"{sid}_no_simultaneous_ch_dis", "PASS" if sim_ok else "FAIL", "Simultaneous flow check.")

        # No grid charging or export
        no_gch = bool((d["bess_charge_kw"] <= np.maximum(d["pv_generation_kw"] - d["load_kw"], 0.0) + eb_tol).all())
        no_gexp = bool((d["grid_import_kw"] >= -eb_tol).all())
        add_check(checks, f"{sid}_no_grid_charging", "PASS" if no_gch else "FAIL", "PV-surplus-only charging check.")
        add_check(checks, f"{sid}_no_grid_export", "PASS" if no_gexp else "FAIL", "Zero-export check.")

        # Annual reconciliation
        diff_grid = abs(float(d["grid_import_kw"].sum()) - float(row_sum["grid_import_kwh"]))
        add_check(
            checks,
            f"{sid}_annual_grid_reconciliation",
            "PASS" if diff_grid <= 1e-2 else "FAIL",
            f"|hourly_sum - summary| = {diff_grid:.4f} kWh.",
        )

        # Grid-only special check
        if sid == "PV0_BESS0":
            go_ok = bool(
                np.allclose(d["grid_import_kw"], d["load_kw"], atol=1e-6)
                and np.allclose(d["pv_generation_kw"], 0.0, atol=1e-9)
                and np.allclose(d["bess_charge_kw"], 0.0, atol=1e-9)
                and np.allclose(d["bess_discharge_kw"], 0.0, atol=1e-9)
                and np.allclose(d["curtailed_pv_kw"], 0.0, atol=1e-9)
            )
            add_check(checks, "grid_only_baseline_exact", "PASS" if go_ok else "FAIL", "Grid import equals load every hour; all PV/BESS flows zero.")

    # Generate charts
    charts = generate_charts(df_sum, df_rep, chart_dir, max_pv, rep_bess)

    counts = {
        "PASS": sum(1 for c in checks if c["status"] == "PASS"),
        "FAIL": sum(1 for c in checks if c["status"] == "FAIL"),
        "WARNING": sum(1 for c in checks if c["status"] == "WARNING"),
        "NOT CHECKED": sum(1 for c in checks if c["status"] == "NOT CHECKED"),
    }

    overall = "PASS" if counts["FAIL"] == 0 and counts["WARNING"] == 0 else (
        "WARNING" if counts["FAIL"] == 0 else "FAIL"
    )

    qa_report = {
        "work_package": "WP3",
        "overall_status": overall,
        "counts": counts,
        "charts_generated": charts,
        "checks": checks,
    }

    qa_json_path.parent.mkdir(parents=True, exist_ok=True)
    with qa_json_path.open("w", encoding="utf-8") as f:
        json.dump(qa_report, f, indent=2)

    print(f"WP3 QA validation complete: overall={overall}")
    print(f"Counts: PASS={counts['PASS']}, FAIL={counts['FAIL']}, WARNING={counts['WARNING']}, NOT CHECKED={counts['NOT CHECKED']}")
    print(f"QA report saved: {qa_json_path.relative_to(REPO_ROOT)}")
    print(f"Charts generated ({len(charts)}):")
    for ch in charts:
        print(f"  - {ch}")


if __name__ == "__main__":
    main()
