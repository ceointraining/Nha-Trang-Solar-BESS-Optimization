
"""WP2 — Generate five analytical visualizations for the normalized PV model.

Outputs:
    results/charts/wp2_01_monthly_resource_generation.png
    results/charts/wp2_02_seasonal_daily_profile.png
    results/charts/wp2_03_dc_vs_ac_clipping.png
    results/charts/wp2_04_monthly_performance_summary.png
    results/charts/wp2_05_first_seven_day_peak_month_profile.png

Important:
    - PV generation is modeled, not measured.
    - Weather inputs are NASA POWER gridded data, not onsite measurements.
    - Specific yield and normalized power are divided by reference DC capacity.
    - Chart 3 intentionally uses absolute DC and AC power in kW.
    - AC-cap intervals follow the WP2 validator diagnostic definition.
    - AC-cap intervals are not definitive measurements of physical clipping.
    - Seasonal groups are approximate project-defined analytical groups.
    - Chart 5 displays the first seven days of the highest-generation month.
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml


REPO_ROOT = Path(__file__).resolve().parents[1]

CONFIG_PATH = REPO_ROOT / "config" / "config.yaml"
WP2_CONFIG_PATH = REPO_ROOT / "config" / "wp2_pv_assumptions.yaml"

MONTH_LABELS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

EXPECTED_RECORDS = 8760

# Must match AC_CAP_TOLERANCE_KW in src/wp2_validate_pv.py.
# Intentionally distinct from the inverter model's clipping_tolerance_kw.
AC_CAP_TOLERANCE_KW = 2.0e-6

REQUIRED_COLUMNS = [
    "timestamp",
    "poa_global_wm2",
    "pv_dc_kw",
    "pv_ac_kw",
    "pv_energy_kwh",
]


def load_yaml(path: Path) -> dict:
    """Load and validate a UTF-8 YAML configuration file."""

    with path.open("r", encoding="utf-8") as file:
        data = yaml.safe_load(file)

    if not isinstance(data, dict):
        raise ValueError(
            f"Configuration is not a YAML mapping: {path}"
        )

    return data


def validate_input_dataframe(
    df: pd.DataFrame,
    expected_local: pd.DatetimeIndex,
) -> None:
    """Validate required columns, numeric values, and hourly calendar."""

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in df.columns
    ]

    if missing:
        raise ValueError(
            f"PV output CSV is missing required columns: {missing}"
        )

    if len(df) != EXPECTED_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_RECORDS} hourly records; "
            f"found {len(df)}."
        )

    numeric_columns = [
        "poa_global_wm2",
        "pv_dc_kw",
        "pv_ac_kw",
        "pv_energy_kwh",
    ]

    for column in numeric_columns:
        values = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        if values.isna().any():
            raise ValueError(
                f"Column '{column}' contains missing or "
                "non-numeric values."
            )

        if not np.isfinite(values.to_numpy(dtype=float)).all():
            raise ValueError(
                f"Column '{column}' contains non-finite values."
            )

        df[column] = values

    if (df["poa_global_wm2"] < -1e-9).any():
        raise ValueError("POA irradiance contains negative values.")

    if (df["pv_dc_kw"] < -1e-9).any():
        raise ValueError("Net DC power contains negative values.")

    if (df["pv_ac_kw"] < -1e-9).any():
        raise ValueError("AC power contains negative values.")

    if (df["pv_energy_kwh"] < -1e-9).any():
        raise ValueError("AC energy contains negative values.")

    timestamps = pd.DatetimeIndex(
        pd.to_datetime(df["timestamp"])
    )

    if timestamps.hasnans:
        raise ValueError("Timestamp column contains missing values.")

    if timestamps.tz is None:
        raise ValueError(
            "PV timestamps must contain timezone information."
        )

    timestamps = timestamps.tz_convert(expected_local.tz)

    if timestamps.has_duplicates:
        raise ValueError("PV output contains duplicate timestamps.")

    if not timestamps.is_monotonic_increasing:
        raise ValueError(
            "PV timestamps are not chronologically ordered."
        )

    if not timestamps.equals(expected_local):
        raise ValueError(
            "PV timestamps do not exactly match the expected "
            "complete hourly calendar."
        )


def main() -> None:
    # ------------------------------------------------------------
    # 1. Load configuration
    # ------------------------------------------------------------

    cfg = load_yaml(CONFIG_PATH)
    wp2 = load_yaml(WP2_CONFIG_PATH)

    try:
        tz = str(cfg["location"]["timezone"])
        target_year = int(cfg["location"]["target_year"])

        dc_ac_ratio = float(cfg["pv"]["dc_ac_ratio"])

        ref_dc_kwp = float(
            wp2["system"]["reference_dc_capacity_kwp"]
        )

        pv_csv = REPO_ROOT / wp2["io"]["output_csv"]
        chart_dir = REPO_ROOT / wp2["io"]["chart_dir"]

    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError(
            "Missing or invalid required configuration value."
        ) from exc

    if not np.isfinite(dc_ac_ratio) or dc_ac_ratio <= 0:
        raise ValueError("DC/AC ratio must be finite and positive.")

    if not np.isfinite(ref_dc_kwp) or ref_dc_kwp <= 0:
        raise ValueError(
            "Reference DC capacity must be finite and positive."
        )

    if AC_CAP_TOLERANCE_KW < 0:
        raise ValueError(
            "AC-cap tolerance cannot be negative."
        )

    ac_limit_kw = ref_dc_kwp / dc_ac_ratio

    # Normalized inverter AC limit.
    ac_limit_kw_per_kwp = ac_limit_kw / ref_dc_kwp

    if not pv_csv.exists():
        raise FileNotFoundError(
            f"WP2 PV output CSV not found: {pv_csv}"
        )

    chart_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    # ------------------------------------------------------------
    # 2. Load and validate PV output
    # ------------------------------------------------------------

    df = pd.read_csv(pv_csv)

    expected_local = pd.date_range(
        start=f"{target_year}-01-01 00:00:00",
        periods=EXPECTED_RECORDS,
        freq="h",
        tz=tz,
    )

    validate_input_dataframe(
        df,
        expected_local,
    )

    ts = pd.DatetimeIndex(
        pd.to_datetime(df["timestamp"])
    ).tz_convert(tz)

    df["local_timestamp"] = ts
    df["month"] = ts.month
    df["hour"] = ts.hour

    # ------------------------------------------------------------
    # 3. AC-cap diagnostic
    # ------------------------------------------------------------
    #
    # Exact WP2 validator definition:
    #
    #   (ac >= ac_limit_kw - AC_CAP_TOLERANCE_KW)
    #   & (dc_net > 0.0)
    #
    # This is an estimated AC-cap diagnostic, not a definitive
    # physical inverter clipping measurement.

    df["is_ac_cap"] = (
        (
            df["pv_ac_kw"]
            >= ac_limit_kw - AC_CAP_TOLERANCE_KW
        )
        & (df["pv_dc_kw"] > 0.0)
    )

    total_ac_cap_intervals = int(
        df["is_ac_cap"].sum()
    )

    # ------------------------------------------------------------
    # 4. Plot styling
    # ------------------------------------------------------------

    plt.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 150,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "font.size": 10,
    })

    # ------------------------------------------------------------
    # 5. Monthly aggregation
    # ------------------------------------------------------------

    monthly = df.groupby("month").agg(
        poa_kwh_m2=(
            "poa_global_wm2",
            lambda values: values.sum() / 1000.0,
        ),
        dc_kwh=(
            "pv_dc_kw",
            "sum",
        ),
        ac_energy_kwh=(
            "pv_energy_kwh",
            "sum",
        ),
        ac_cap_intervals=(
            "is_ac_cap",
            "sum",
        ),
    )

    monthly = monthly.reindex(range(1, 13))

    if monthly.isna().any().any():
        raise ValueError(
            "Monthly aggregation is incomplete."
        )

    # Convert AC energy to specific yield.
    # This keeps the result correct if reference DC capacity changes.
    monthly["ac_specific_yield_kwh_per_kwp"] = (
        monthly["ac_energy_kwh"] / ref_dc_kwp
    )

    x = np.arange(1, 13)

    # ------------------------------------------------------------
    # Chart 1 — Monthly POA and AC specific yield
    # ------------------------------------------------------------
    #
    # Separate panels prevent comparison of different physical units
    # on the same y-axis.

    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(10, 7),
        sharex=True,
    )

    ax1.bar(
        x,
        monthly["poa_kwh_m2"],
        width=0.65,
        color="#f39c12",
        label="POA Irradiation",
    )

    ax1.set_ylabel("POA Irradiation (kWh/m²)")
    ax1.set_title(
        "Monthly Plane-of-Array Solar Irradiation"
    )
    ax1.legend(frameon=True)

    ax2.bar(
        x,
        monthly["ac_specific_yield_kwh_per_kwp"],
        width=0.65,
        color="#1f77b4",
        label="AC Specific Yield",
    )

    ax2.set_ylabel("AC Specific Yield (kWh/kWp)")
    ax2.set_xlabel("Month")
    ax2.set_title(
        "Monthly Modeled AC PV Specific Yield"
    )

    ax2.set_xticks(x)
    ax2.set_xticklabels(MONTH_LABELS)
    ax2.legend(frameon=True)

    fig.suptitle(
        f"Monthly Solar Resource and Modeled PV Specific Yield "
        f"(Nha Trang, {target_year}; "
        f"{ref_dc_kwp:g} kWp DC reference)",
        fontsize=12,
    )

    fig.text(
        0.5,
        0.01,
        "Modeled from NASA POWER gridded hourly weather data; "
        "not onsite measurements.",
        ha="center",
        fontsize=8,
        color="#555555",
    )

    fig.tight_layout(
        rect=[0, 0.04, 1, 0.94]
    )

    fig.savefig(
        chart_dir / "wp2_01_monthly_resource_generation.png",
        bbox_inches="tight",
    )

    plt.close(fig)

    # ------------------------------------------------------------
    # Chart 2 — Approximate seasonal hourly AC profile
    # ------------------------------------------------------------
    #
    # Project-defined approximate grouping:
    #   Dry-season grouping: Jan-Aug
    #   Rainy-season grouping: Sep-Dec
    #
    # These are simplified analytical groups, not independently
    # verified formal climate-season boundaries.
    #
    # Power is normalized by reference DC capacity.

    dry_months = [
        1, 2, 3, 4, 5, 6, 7, 8
    ]

    rainy_months = [
        9, 10, 11, 12
    ]

    dry = (
        df[df["month"].isin(dry_months)]
        .groupby("hour")["pv_ac_kw"]
        .mean()
        / ref_dc_kwp
    )

    rainy = (
        df[df["month"].isin(rainy_months)]
        .groupby("hour")["pv_ac_kw"]
        .mean()
        / ref_dc_kwp
    )

    annual = (
        df.groupby("hour")["pv_ac_kw"]
        .mean()
        / ref_dc_kwp
    )

    fig, ax = plt.subplots(
        figsize=(10, 5)
    )

    ax.plot(
        dry.index,
        dry.values,
        label="Approx. Dry-Season Grouping (Jan-Aug)",
        color="#e67e22",
        linewidth=2.2,
    )

    ax.plot(
        annual.index,
        annual.values,
        label="Annual Mean",
        color="#1f77b4",
        linewidth=2.0,
        linestyle="--",
    )

    ax.plot(
        rainy.index,
        rainy.values,
        label="Approx. Rainy-Season Grouping (Sep-Dec)",
        color="#2c3e50",
        linewidth=2.2,
    )

    ax.set_xticks(range(0, 24, 2))
    ax.set_xlabel(
        "Hour of Day (ICT, hour-beginning)"
    )
    ax.set_ylabel(
        "Average AC Specific Power (kW/kWp DC)"
    )

    ax.set_title(
        "Approximate Seasonal Grouping of Average Hourly "
        f"PV AC Generation (Nha Trang, {target_year})"
    )

    ax.legend(frameon=True)

    fig.tight_layout()

    fig.savefig(
        chart_dir / "wp2_02_seasonal_daily_profile.png",
        bbox_inches="tight",
    )

    plt.close(fig)

    # ------------------------------------------------------------
    # Chart 3 — Absolute net DC input vs AC output
    # ------------------------------------------------------------
    #
    # This chart intentionally retains absolute kW values.
    # It shows the inverter's input-output relationship and
    # the absolute inverter AC output limit.

    daylight_df = df[
        df["pv_dc_kw"] > 0
    ].copy()

    ac_cap_df = daylight_df[
        daylight_df["is_ac_cap"]
    ]

    normal_df = daylight_df[
        ~daylight_df["is_ac_cap"]
    ]

    fig, ax = plt.subplots(
        figsize=(8, 6)
    )

    ax.scatter(
        normal_df["pv_dc_kw"],
        normal_df["pv_ac_kw"],
        s=8,
        alpha=0.4,
        color="#1f77b4",
        label="Other Positive-DC Intervals",
    )

    if not ac_cap_df.empty:
        ax.scatter(
            ac_cap_df["pv_dc_kw"],
            ac_cap_df["pv_ac_kw"],
            s=22,
            alpha=0.9,
            color="#d62728",
            label=(
                "Estimated AC-Cap Intervals "
                f"(n = {len(ac_cap_df)})"
            ),
        )

    ax.axhline(
        ac_limit_kw,
        color="#d62728",
        linestyle="--",
        linewidth=1.3,
        label=(
            f"Inverter AC Limit ({ac_limit_kw:.3f} kW)"
        ),
    )

    ax.set_xlabel(
        "Net DC Input Power (kW)"
    )

    ax.set_ylabel(
        "AC Output Power (kW)"
    )

    ax.set_title(
        "PV Inverter Output: Net DC Input vs AC Generation "
        f"({target_year})"
    )

    ax.legend(
        frameon=True,
        loc="lower right",
    )

    fig.tight_layout()

    fig.savefig(
        chart_dir / "wp2_03_dc_vs_ac_clipping.png",
        bbox_inches="tight",
    )

    plt.close(fig)

    # ------------------------------------------------------------
    # Chart 4 — Monthly AC specific yield and AC-cap intervals
    # ------------------------------------------------------------

    fig, ax1 = plt.subplots(
        figsize=(10, 5)
    )

    ax1.bar(
        x,
        monthly["ac_specific_yield_kwh_per_kwp"],
        color="#2ca02c",
        alpha=0.85,
        label="AC Specific Yield",
    )

    ax1.set_xticks(x)
    ax1.set_xticklabels(MONTH_LABELS)

    ax1.set_xlabel("Month")
    ax1.set_ylabel(
        "AC Specific Yield (kWh/kWp)"
    )

    ax1.set_title(
        "Monthly PV Specific Yield and Estimated "
        f"AC-Cap Intervals ({target_year})"
    )

    ax2 = ax1.twinx()

    ax2.plot(
        x,
        monthly["ac_cap_intervals"],
        color="#d62728",
        marker="o",
        linewidth=2.0,
        label="Estimated AC-Cap Intervals",
    )

    ax2.set_ylabel(
        "Estimated AC-Cap Intervals (1-hour intervals)"
    )

    max_monthly_intervals = int(
        monthly["ac_cap_intervals"].max()
    )

    ax2.set_ylim(
        0,
        max(5, max_monthly_intervals + 2),
    )

    ax2.grid(False)

    handles1, labels1 = (
        ax1.get_legend_handles_labels()
    )

    handles2, labels2 = (
        ax2.get_legend_handles_labels()
    )

    ax1.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="upper right",
        frameon=True,
    )

    fig.tight_layout()

    fig.savefig(
        chart_dir / "wp2_04_monthly_performance_summary.png",
        bbox_inches="tight",
    )

    plt.close(fig)

    # ------------------------------------------------------------
    # Chart 5 — First seven days of peak-generation month
    # ------------------------------------------------------------
    #
    # Select the first 168 hourly records of the month with the
    # highest total AC generation.
    #
    # This is not claimed to be a statistically representative week.
    #
    # Both AC power and inverter limit are normalized by reference
    # DC capacity, so they share consistent units.

    peak_month = int(
        monthly["ac_energy_kwh"].idxmax()
    )

    peak_month_df = (
        df[df["month"] == peak_month]
        .sort_values("local_timestamp")
        .copy()
    )

    profile_df = peak_month_df.iloc[:168].copy()

    if len(profile_df) != 168:
        raise ValueError(
            "Could not extract 168 hourly records "
            "for the first seven days of the peak-generation month."
        )

    profile_ts = pd.DatetimeIndex(
        profile_df["local_timestamp"]
    )

    profile_ac_specific_power = (
        profile_df["pv_ac_kw"] / ref_dc_kwp
    )

    peak_month_label = MONTH_LABELS[
        peak_month - 1
    ]

    fig, ax1 = plt.subplots(
        figsize=(11, 4.5)
    )

    ax1.plot(
        profile_ts,
        profile_ac_specific_power,
        color="#1f77b4",
        linewidth=1.8,
        label="AC Specific Power (kW/kWp DC)",
    )

    ax1.axhline(
        ac_limit_kw_per_kwp,
        color="#d62728",
        linestyle=":",
        linewidth=1.2,
        label=(
            "Normalized Inverter AC Limit "
            f"({ac_limit_kw_per_kwp:.3f} kW/kWp DC)"
        ),
    )

    ax1.set_ylabel(
        "AC Specific Power (kW/kWp DC)"
    )

    ax1.set_xlabel(
        f"Timestamp (ICT; first seven days of "
        f"{peak_month_label} {target_year})"
    )

    ax1.set_title(
        "First Seven-Day PV Generation Profile in the "
        f"Peak-Generation Month ({peak_month_label} {target_year})"
    )

    ax2 = ax1.twinx()

    ax2.fill_between(
        profile_ts,
        0,
        profile_df["poa_global_wm2"].to_numpy(dtype=float),
        color="#f39c12",
        alpha=0.18,
        label="POA Irradiance (W/m²)",
    )

    ax2.set_ylabel(
        "POA Irradiance (W/m²)"
    )

    ax2.grid(False)

    handles1, labels1 = (
        ax1.get_legend_handles_labels()
    )

    handles2, labels2 = (
        ax2.get_legend_handles_labels()
    )

    ax1.legend(
        handles1 + handles2,
        labels1 + labels2,
        loc="upper right",
        frameon=True,
    )

    fig.autofmt_xdate()
    fig.tight_layout()

    fig.savefig(
        chart_dir / "wp2_05_first_seven_day_peak_month_profile.png",
        bbox_inches="tight",
    )

    plt.close(fig)

    # ------------------------------------------------------------
    # 6. Final aggregation consistency check and diagnostics
    # ------------------------------------------------------------

    monthly_ac_cap_total = int(
        monthly["ac_cap_intervals"].sum()
    )

    if monthly_ac_cap_total != total_ac_cap_intervals:
        raise RuntimeError(
            "Monthly AC-cap aggregation does not match "
            "the annual AC-cap interval count."
        )

    annual_ac_energy_kwh = float(
        monthly["ac_energy_kwh"].sum()
    )

    annual_ac_specific_yield = (
        annual_ac_energy_kwh / ref_dc_kwp
    )

    peak_month_energy_kwh = float(
        monthly.loc[peak_month, "ac_energy_kwh"]
    )

    peak_month_specific_yield = float(
        monthly.loc[
            peak_month,
            "ac_specific_yield_kwh_per_kwp",
        ]
    )

    print("=" * 68)
    print("WP2 VISUALIZATION GENERATION")
    print("=" * 68)

    print(f"Input records: {len(df)}")
    print(f"Target year: {target_year}")
    print(f"Timezone: {tz}")
    print(f"Reference DC capacity: {ref_dc_kwp:.3f} kWp")
    print(f"DC/AC ratio: {dc_ac_ratio:.3f}")
    print(f"Inverter AC limit: {ac_limit_kw:.9f} kW")
    print(
        "Normalized inverter AC limit: "
        f"{ac_limit_kw_per_kwp:.9f} kW/kWp DC"
    )

    print(
        "AC-cap tolerance (validator): "
        f"{AC_CAP_TOLERANCE_KW:.9f} kW"
    )

    print(
        "Estimated AC-cap intervals (annual): "
        f"{total_ac_cap_intervals}"
    )

    print(
        "Estimated AC-cap intervals (monthly sum): "
        f"{monthly_ac_cap_total}"
    )

    print(
        "Annual AC energy: "
        f"{annual_ac_energy_kwh:.3f} kWh"
    )

    print(
        "Annual AC specific yield: "
        f"{annual_ac_specific_yield:.3f} kWh/kWp"
    )

    print(
        "Peak-generation month: "
        f"{peak_month_label} "
        f"({peak_month_energy_kwh:.3f} kWh; "
        f"{peak_month_specific_yield:.3f} kWh/kWp)"
    )

    print("Charts generated: 5")
    print(f"Output directory: {chart_dir}")

    print("=" * 68)


if __name__ == "__main__":
    main()
