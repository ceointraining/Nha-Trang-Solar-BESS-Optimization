"""Environment & configuration diagnostic check (NOT a simulation).

Verifies runtime compatibility of Python 3.14.11 and core scientific packages
in .venv, plus YAML parsing of config/config.yaml.
"""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
import scipy
import pvlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
import yaml
import requests
import pytest


def main() -> None:
    print(f"Python executable : {sys.executable}")
    print(f"Python version    : {sys.version.split()[0]}")
    print(f"numpy             : {np.__version__}")
    print(f"pandas            : {pd.__version__}")
    print(f"scipy             : {scipy.__version__}")
    print(f"pvlib             : {pvlib.__version__}")
    print(f"matplotlib        : {matplotlib.__version__}")
    print(f"seaborn           : {sns.__version__}")
    print(f"pyyaml            : {yaml.__version__}")
    print(f"requests          : {requests.__version__}")
    print(f"pytest            : {pytest.__version__}")

    # 1. Test pandas UTC -> Asia/Ho_Chi_Minh timezone conversion
    idx_utc = pd.date_range("2025-01-01 00:00", periods=3, freq="h", tz="UTC")
    idx_ict = idx_utc.tz_convert("Asia/Ho_Chi_Minh")
    assert str(idx_ict[0]) == "2025-01-01 07:00:00+07:00", idx_ict[0]
    print("PASS: pandas UTC -> Asia/Ho_Chi_Minh conversion")

    # 2. Test pvlib solar position + transposition + thermal calls (1 tiny midpoint sample)
    t_mid = pd.DatetimeIndex(["2025-06-21 12:30:00+07:00"])
    solpos = pvlib.solarposition.get_solarposition(t_mid, 12.2388, 109.1967)
    dni_extra = pvlib.irradiance.get_extra_radiation(t_mid)
    poa = pvlib.irradiance.get_total_irradiance(
        surface_tilt=12.0,
        surface_azimuth=180.0,
        solar_zenith=solpos["apparent_zenith"],
        solar_azimuth=solpos["azimuth"],
        dni=pd.Series([600.0], index=t_mid),
        ghi=pd.Series([850.0], index=t_mid),
        dhi=pd.Series([250.0], index=t_mid),
        dni_extra=dni_extra,
        model="haydavies",
    )
    t_faiman = pvlib.temperature.faiman(
        poa_global=poa["poa_global"], temp_air=32.0, wind_speed=2.5
    )
    sapm_params = pvlib.temperature.TEMPERATURE_MODEL_PARAMETERS["sapm"][
        "open_rack_glass_glass"
    ]
    t_sapm = pvlib.temperature.sapm_cell(
        poa["poa_global"], temp_air=32.0, wind_speed=2.5, **sapm_params
    )
    assert float(poa["poa_global"].iloc[0]) > 0
    assert float(t_faiman.iloc[0]) > 32.0 and float(t_sapm.iloc[0]) > 32.0
    print(
        f"PASS: pvlib runtime check (zenith={solpos['apparent_zenith'].iloc[0]:.2f} deg, "
        f"POA={poa['poa_global'].iloc[0]:.1f} W/m2, "
        f"T_faiman={t_faiman.iloc[0]:.1f} C, T_sapm={t_sapm.iloc[0]:.1f} C)"
    )

    # 3. Test matplotlib Agg figure rendering in memory
    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    fig.canvas.draw()
    plt.close(fig)
    print("PASS: matplotlib Agg rendering")

    # 4. Validate config/config.yaml parses cleanly
    cfg_path = Path(__file__).resolve().parents[1] / "config" / "config.yaml"
    with cfg_path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    assert isinstance(cfg, dict) and "location" in cfg and "economics" in cfg
    print(f"PASS: YAML parsed cleanly ({cfg_path.name}, top-level keys={list(cfg.keys())})")


if __name__ == "__main__":
    main()
