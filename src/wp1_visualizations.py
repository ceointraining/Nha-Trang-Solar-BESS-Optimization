
"""Generate four validated WP1 analytical visualizations.

Data provenance:
- Weather: NASA POWER gridded hourly data, not onsite measurements.
- Electricity demand: synthetic hypothetical hotel load, not measured data.
- Load assumptions: PROVISIONAL_WP1.

Outputs:
    results/charts/wp1_01_weather_overview.png
    results/charts/wp1_02_daily_load_profile.png
    results/charts/wp1_03_monthly_demand.png
    results/charts/wp1_04_load_component_breakdown.png
"""

from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd


REPO_ROOT = Path(__file__).resolve().parents[1]
MASTER_CSV = REPO_ROOT / "data" / "processed" / "master_nhatrang_2025.csv"
CHART_DIR = REPO_ROOT / "results" / "charts"

TIMEZONE = "Asia/Ho_Chi_Minh"
TARGET_YEAR = 2025

MONTH_LABELS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
]

COMPONENT_META = [
    ("hvac_kw", "HVAC / Cooling", "#1f77b4"),
    ("guest_rooms_kw", "Guest Rooms (Plug/Minibar)", "#ff7f0e"),
    ("lighting_kw", "Lighting", "#2ca02c"),
    ("kitchen_ref_kw", "Kitchen & Refrigeration", "#d62728"),
    ("pumps_aux_kw", "Pumps, Elevators & Aux.", "#9467bd"),
    ("common_areas_kw", "Common Areas (IT/Lobby)", "#8c564b"),
    ("water_heating_kw", "Electric Water Heating", "#e377c2"),
    ("laundry_kw", "Laundry", "#7f7f7f"),
]

WEATHER_COLUMNS = [
    "ghi", "dni", "dhi", "temp_air", "wind_speed",
]

LOAD_COLUMNS = [
    "occupancy_base_frac",
    "guest_rooms_kw",
    "hvac_kw",
    "lighting_kw",
    "kitchen_ref_kw",
    "laundry_kw",
    "water_heating_kw",
    "common_areas_kw",
    "pumps_aux_kw",
    "load_base_kw",
    "load_low_kw",
    "load_high_kw",
]

REQUIRED_COLUMNS = [
    "timestamp",
    "timestamp_utc",
    *WEATHER_COLUMNS,
    *LOAD_COLUMNS,
    "interval_hours",
    "month",
    "hour_ict",
    "day_of_week",
    "is_load_synthetic",
]


def fail(message: str) -> None:
    raise ValueError(
        f"WP1 visualization input validation failed: {message}"
    )


def load_master() -> pd.DataFrame:
    """Load the master dataset and validate it before plotting."""

    if not MASTER_CSV.exists():
        fail(f"Master CSV not found: {MASTER_CSV}")

    raw = pd.read_csv(MASTER_CSV)

    if raw.empty:
        fail("Master CSV is empty.")

    if raw.columns.duplicated().any():
        fail("Duplicate column names detected.")

    missing = sorted(set(REQUIRED_COLUMNS) - set(raw.columns))
    if missing:
        fail(f"Missing required columns: {missing}")

    if len(raw) != 8760:
        fail(f"Expected 8,760 hourly rows; found {len(raw):,}.")

    # Require explicit timezone offsets in source timestamps.
    timestamp_strings = raw["timestamp"].astype(str).str.strip()

    has_timezone = timestamp_strings.str.contains(
        r"(?:Z|[+-]\d{2}:?\d{2})$",
        regex=True,
        case=False,
    )

    if not has_timezone.all():
        fail("Some timestamps do not contain explicit timezone offsets.")

    try:
        timestamps_utc = pd.to_datetime(
            timestamp_strings,
            errors="raise",
            utc=True,
        )
    except Exception as exc:
        fail(f"Could not parse timestamp column: {exc}")

    idx = pd.DatetimeIndex(timestamps_utc).tz_convert(TIMEZONE)
    idx.name = "timestamp"

    if idx.has_duplicates:
        fail("Duplicate timestamps detected.")

    if not idx.is_monotonic_increasing:
        fail("Timestamps are not in chronological order.")

    expected_index = pd.date_range(
        start=f"{TARGET_YEAR}-01-01 00:00:00",
        end=f"{TARGET_YEAR}-12-31 23:00:00",
        freq="h",
        tz=TIMEZONE,
    )

    if not idx.equals(expected_index):
        fail(
            "Timestamps do not match the complete local calendar year "
            f"{TARGET_YEAR} in {TIMEZONE}."
        )

    # Independently verify the UTC timestamp column.
    try:
        recorded_utc = pd.DatetimeIndex(
            pd.to_datetime(
                raw["timestamp_utc"],
                errors="raise",
                utc=True,
            )
        )
    except Exception as exc:
        fail(f"Could not parse timestamp_utc: {exc}")

    if not np.array_equal(
        recorded_utc.asi8,
        timestamps_utc.array.asi8,
    ):
        fail(
            "timestamp_utc does not match timestamp "
            "after timezone conversion."
        )

    df = raw.drop(
        columns=["timestamp", "timestamp_utc"]
    ).copy()

    df.index = idx

    # Numeric and finite-value validation.
    numeric_columns = [
        *WEATHER_COLUMNS,
        *LOAD_COLUMNS,
        "interval_hours",
        "month",
        "hour_ict",
        "day_of_week",
    ]

    for column in numeric_columns:
        df[column] = pd.to_numeric(
            df[column],
            errors="coerce",
        )

        if not np.isfinite(
            df[column].to_numpy(dtype=float)
        ).all():
            fail(
                f"Column '{column}' contains NaN "
                "or infinite values."
            )

    # Current WP1 model uses one-hour intervals.
    if not np.allclose(df["interval_hours"].to_numpy(), 1.0):
        fail("Expected all interval_hours values to equal 1.0.")

    # Calendar metadata must agree with local timestamps.
    if not np.array_equal(df["month"].to_numpy(), idx.month):
        fail("The month column does not match local timestamps.")

    if not np.array_equal(df["hour_ict"].to_numpy(), idx.hour):
        fail("The hour_ict column does not match local timestamps.")

    if not np.array_equal(
        df["day_of_week"].to_numpy(),
        idx.day_of_week,
    ):
        fail("The day_of_week column does not match local timestamps.")

    # Every row must identify demand as synthetic.
    synthetic_flags = (
        df["is_load_synthetic"]
        .astype(str)
        .str.strip()
        .str.lower()
    )

    if not synthetic_flags.eq("true").all():
        fail("Not all rows are explicitly marked as synthetic load.")

    # Physical non-negativity checks.
    nonnegative_columns = [
        *WEATHER_COLUMNS[:3],
        "wind_speed",
        *[item[0] for item in COMPONENT_META],
        "load_base_kw",
        "load_low_kw",
        "load_high_kw",
    ]

    for column in nonnegative_columns:
        if (df[column] < 0).any():
            fail(f"Negative values detected in '{column}'.")

    # Occupancy must be a fraction between zero and one.
    occupancy = df["occupancy_base_frac"]

    if ((occupancy < 0) | (occupancy > 1)).any():
        fail("occupancy_base_frac must remain between 0 and 1.")

    # Component-level reconciliation.
    component_columns = [
        item[0] for item in COMPONENT_META
    ]

    component_total = df[component_columns].sum(axis=1)

    if not np.allclose(
        component_total.to_numpy(),
        df["load_base_kw"].to_numpy(),
        rtol=1e-10,
        atol=1e-8,
    ):
        fail(
            "End-use components do not reconcile "
            "with load_base_kw."
        )

    # Scenario ordering.
    low = df["load_low_kw"].to_numpy()
    base = df["load_base_kw"].to_numpy()
    high = df["load_high_kw"].to_numpy()

    if np.any(low > base + 1e-8):
        fail("Low scenario exceeds the base scenario.")

    if np.any(base > high + 1e-8):
        fail("Base scenario exceeds the high scenario.")

    # Confirm all months and local hours are represented.
    if set(df["month"].astype(int).unique()) != set(range(1, 13)):
        fail("Not all 12 months are represented.")

    if set(df["hour_ict"].astype(int).unique()) != set(range(24)):
        fail("Not all 24 local hours are represented.")

    print("Master dataset validation: PASS")
    print(f"Rows: {len(df):,}")
    print(f"Timezone: {TIMEZONE}")
    print(f"Local range: {idx[0]} to {idx[-1]}")
    print("Synthetic load flag: TRUE for all rows")
    print("Occupancy bounds: PASS")
    print("Component reconciliation: PASS")
    print("Scenario ordering: PASS")

    return df


def plot_weather_overview(df: pd.DataFrame) -> Path:
    """Plot monthly irradiation and air-temperature summaries."""

    monthly = df.groupby("month").agg(
        ghi_kwh_m2=("ghi", lambda x: x.sum() / 1000.0),
        dni_kwh_m2=("dni", lambda x: x.sum() / 1000.0),
        dhi_kwh_m2=("dhi", lambda x: x.sum() / 1000.0),
        t_mean=("temp_air", "mean"),
        t_min=("temp_air", "min"),
        t_max=("temp_air", "max"),
    )

    x = np.arange(1, 13)

    fig, (ax1, ax2) = plt.subplots(
        2,
        1,
        figsize=(10, 6.5),
        sharex=True,
    )

    fig.subplots_adjust(hspace=0.18)

    width = 0.27

    ax1.bar(
        x - width,
        monthly["ghi_kwh_m2"],
        width=width,
        color="#f59e0b",
        label="GHI (Global Horizontal)",
    )

    ax1.bar(
        x,
        monthly["dni_kwh_m2"],
        width=width,
        color="#dc2626",
        label="DNI (Direct Normal)",
    )

    ax1.bar(
        x + width,
        monthly["dhi_kwh_m2"],
        width=width,
        color="#3b82f6",
        label="DHI (Diffuse Horizontal)",
    )

    ax1.set_ylabel("Monthly Irradiation\n(kWh/m²)")

    ax1.set_title(
        "Nha Trang 2025 NASA POWER Weather Overview\n"
        "(12.239°N, 109.197°E; gridded data, not onsite measurements)",
        fontweight="bold",
    )

    ax1.grid(axis="y", alpha=0.3)
    ax1.legend(
        loc="upper right",
        ncol=3,
        fontsize=8,
    )

    ax2.fill_between(
        x,
        monthly["t_min"],
        monthly["t_max"],
        color="#ef4444",
        alpha=0.18,
        label="Monthly T2M min–max range",
    )

    ax2.plot(
        x,
        monthly["t_mean"],
        "-o",
        color="#b91c1c",
        linewidth=2,
        label="Monthly mean T2M",
    )

    ax2.set_ylabel("Air Temperature\nat 2 m (°C)")
    ax2.set_xticks(x)
    ax2.set_xticklabels(MONTH_LABELS)
    ax2.grid(axis="y", alpha=0.3)
    ax2.legend(
        loc="lower right",
        fontsize=8,
    )

    out = CHART_DIR / "wp1_01_weather_overview.png"

    fig.savefig(
        out,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    return out


def plot_daily_load_profile(df: pd.DataFrame) -> Path:
    """Plot annual mean diurnal load and solar irradiance."""

    hourly = df.groupby("hour_ict").agg(
        low_mean=("load_low_kw", "mean"),
        base_mean=("load_base_kw", "mean"),
        high_mean=("load_high_kw", "mean"),
        ghi_mean=("ghi", "mean"),
    )

    h = hourly.index.to_numpy()

    fig, ax1 = plt.subplots(figsize=(10, 5))

    ax1.fill_between(
        h,
        hourly["low_mean"],
        hourly["high_mean"],
        color="#2563eb",
        alpha=0.18,
        label="Synthetic Low–High scenario band",
    )

    ax1.plot(
        h,
        hourly["base_mean"],
        "-o",
        color="#1d4ed8",
        linewidth=2.2,
        markersize=4,
        label="Synthetic Base mean demand",
    )

    ax1.set_xlabel(
        "Hour of Day (ICT, UTC+07:00; hour-beginning)"
    )

    ax1.set_ylabel("Average Electricity Demand (kW)")
    ax1.set_xticks(range(0, 24, 2))
    ax1.set_xlim(0, 23)

    upper_load = float(hourly["high_mean"].max())

    ax1.set_ylim(
        0,
        upper_load * 1.15 if upper_load > 0 else 1,
    )

    ax1.grid(axis="both", alpha=0.3)

    ax2 = ax1.twinx()

    ax2.plot(
        h,
        hourly["ghi_mean"],
        "--s",
        color="#d97706",
        linewidth=1.8,
        markersize=3.5,
        label="Mean hourly GHI (W/m² equivalent)",
    )

    upper_ghi = float(hourly["ghi_mean"].max())

    ax2.set_ylim(
        0,
        upper_ghi * 1.15 if upper_ghi > 0 else 1,
    )

    ax2.set_ylabel(
        "Mean Hourly Horizontal Irradiance "
        "(W/m² equivalent)"
    )

    lines1, labels1 = ax1.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()

    ax1.legend(
        lines1 + lines2,
        labels1 + labels2,
        loc="upper left",
        fontsize=8,
        frameon=True,
    )

    ax1.set_title(
        "Annual Mean Diurnal Hotel Load vs. Solar Irradiance\n"
        "(2025; synthetic electricity demand)",
        fontweight="bold",
    )

    out = CHART_DIR / "wp1_02_daily_load_profile.png"

    fig.savefig(
        out,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    return out


def plot_monthly_demand(df: pd.DataFrame) -> Path:
    """Plot monthly electricity consumption for all scenarios."""

    interval = df["interval_hours"]

    monthly = pd.DataFrame(index=range(1, 13))

    for scenario in ["low", "base", "high"]:
        energy_kwh = (
            df[f"load_{scenario}_kw"] * interval
        ).groupby(df["month"]).sum()

        monthly[f"{scenario}_mwh"] = energy_kwh / 1000.0

    x = np.arange(1, 13)
    width = 0.27

    annual_low = monthly["low_mwh"].sum()
    annual_base = monthly["base_mwh"].sum()
    annual_high = monthly["high_mwh"].sum()

    fig, ax = plt.subplots(figsize=(10, 4.8))

    ax.bar(
        x - width,
        monthly["low_mwh"],
        width=width,
        color="#93c5fd",
        label=f"Low ({annual_low:.1f} MWh/yr)",
    )

    ax.bar(
        x,
        monthly["base_mwh"],
        width=width,
        color="#2563eb",
        label=f"Base ({annual_base:.1f} MWh/yr)",
    )

    ax.bar(
        x + width,
        monthly["high_mwh"],
        width=width,
        color="#1e3a8a",
        label=f"High ({annual_high:.1f} MWh/yr)",
    )

    ax.set_xticks(x)
    ax.set_xticklabels(MONTH_LABELS)
    ax.set_ylabel("Monthly Electricity Consumption (MWh)")

    ax.set_title(
        "Monthly Synthetic Hotel Electricity Demand by Scenario (2025)",
        fontweight="bold",
    )

    ax.grid(axis="y", alpha=0.3)
    ax.legend(
        loc="upper right",
        fontsize=8.5,
    )

    out = CHART_DIR / "wp1_03_monthly_demand.png"

    fig.savefig(
        out,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    return out


def plot_load_component_breakdown(df: pd.DataFrame) -> Path:
    """Plot annual end-use energy and mean diurnal component profiles."""

    interval = df["interval_hours"]

    base_energy_kwh = float(
        (df["load_base_kw"] * interval).sum()
    )

    if base_energy_kwh <= 0:
        fail("Base annual energy must be positive.")

    labels = []
    values_mwh = []
    percentages = []
    colors = []

    for column, label, color in COMPONENT_META:
        component_kwh = float(
            (df[column] * interval).sum()
        )

        labels.append(label)
        values_mwh.append(component_kwh / 1000.0)
        percentages.append(
            100.0 * component_kwh / base_energy_kwh
        )
        colors.append(color)

    # Reverse order for horizontal bar display.
    labels.reverse()
    values_mwh.reverse()
    percentages.reverse()
    colors.reverse()

    fig, (ax1, ax2) = plt.subplots(
        1,
        2,
        figsize=(12, 5.2),
        gridspec_kw={"width_ratios": [1.0, 1.25]},
    )

    bars = ax1.barh(
        labels,
        values_mwh,
        color=colors,
    )

    ax1.set_xlabel("Annual Consumption (MWh/yr)")

    ax1.set_title(
        "Annual End-Use Breakdown (Base Scenario)",
        fontweight="bold",
        fontsize=10,
    )

    ax1.set_xlim(
        0,
        max(values_mwh) * 1.30,
    )

    ax1.grid(axis="x", alpha=0.3)

    for bar, percentage in zip(bars, percentages):
        ax1.text(
            bar.get_width() + 0.02 * max(values_mwh),
            bar.get_y() + bar.get_height() / 2,
            f"{percentage:.1f}%",
            va="center",
            fontsize=8,
        )

    hourly = df.groupby("hour_ict")[
        [item[0] for item in COMPONENT_META]
    ].mean()

    h = hourly.index.to_numpy()

    stack_values = [
        hourly[item[0]].to_numpy()
        for item in COMPONENT_META
    ]

    stack_labels = [
        item[1] for item in COMPONENT_META
    ]

    stack_colors = [
        item[2] for item in COMPONENT_META
    ]

    ax2.stackplot(
        h,
        stack_values,
        labels=stack_labels,
        colors=stack_colors,
        alpha=0.9,
    )

    ax2.set_xlabel("Hour of Day (ICT, UTC+07:00)")
    ax2.set_ylabel("Average Demand (kW)")
    ax2.set_xticks(range(0, 24, 3))
    ax2.set_xlim(0, 23)

    ax2.set_title(
        "Annual Mean Diurnal Profile by End-Use",
        fontweight="bold",
        fontsize=10,
    )

    ax2.grid(axis="y", alpha=0.25)

    ax2.legend(
        loc="upper left",
        fontsize=7,
        frameon=True,
        ncol=2,
    )

    annual_mwh = base_energy_kwh / 1000.0

    fig.suptitle(
        "Synthetic 50-Room Hotel Base-Load Composition\n"
        f"({annual_mwh:.1f} MWh/yr; PROVISIONAL_WP1)",
        fontweight="bold",
        y=1.02,
    )

    fig.tight_layout(rect=[0, 0, 1, 0.92])

    out = CHART_DIR / "wp1_04_load_component_breakdown.png"

    fig.savefig(
        out,
        dpi=180,
        bbox_inches="tight",
    )

    plt.close(fig)

    return out


def validate_png(path: Path) -> None:
    """Check that an output exists and has a valid PNG signature."""

    if not path.exists():
        fail(f"Expected chart was not created: {path}")

    if path.stat().st_size <= 0:
        fail(f"Chart output is empty: {path}")

    with path.open("rb") as file:
        signature = file.read(8)

    if signature != b"\x89PNG\r\n\x1a\n":
        fail(f"Output is not a valid PNG file: {path}")


def main() -> None:
    CHART_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    df = load_master()

    chart_functions = [
        plot_weather_overview,
        plot_daily_load_profile,
        plot_monthly_demand,
        plot_load_component_breakdown,
    ]

    paths = []

    for function in chart_functions:
        path = function(df)
        validate_png(path)
        paths.append(path)

    print("\nPHASE F VISUALIZATION GENERATION: PASS")
    print(f"Charts generated: {len(paths)}")

    for path in paths:
        print(
            f"Saved: {path.relative_to(REPO_ROOT)} "
            f"({path.stat().st_size:,} bytes)"
        )


if __name__ == "__main__":
    main()
