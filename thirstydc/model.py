import numpy as np
import pandas as pd

from .config import DEFAULT_H_FG

# heat of vaporization of water (in MJ/kg) at 18 deg C, taken from
# https://www.engineeringtoolbox.com/water-properties-d_1573.html.
H_FG = DEFAULT_H_FG

# cycles of concentration
COC = 3

# specific heat of dry air at constant pressure (in kJ/(kg*K))
CP_AIR = 1.006

# atmospheric pressure (in hPa), assumed constant
P_ATM = 1013.25

# tower approach: how far above wet-bulb the cold water leaves the tower (in C)
# defined by the ASHRAE handbook.
APPROACH = 3.0

# tower range: temperature drop of the water through the tower (in C)
RANGE = 5.6

# where the exit air temperature sits between cold (0.0) and hot (1.0) water
KAPPA = 0.5

# minimum cold water temperature, held by fan cycling in cold weather (in C)
T_COLD_MIN = 15  # 15 deg C


def sat_vapour_pressure(t_c):
    """Saturation vapour pressure over water (in hPa) at t_c (in deg C), Magnus formula."""
    return 6.112 * np.exp(17.62 * t_c / (243.12 + t_c))


def humidity_ratio(p_v):
    """Humidity ratio (kg water vapour per kg dry air) for vapour pressure p_v (in hPa)."""
    return 0.622 * p_v / (P_ATM - p_v)


def wet_bulb(t_c, rh):
    """
    Wet-bulb temperature (in deg C) from dry-bulb t_c (in deg C) and rh (0.0-1.0).
    Stull (2011). Valid for 5-99% RH and -20 to 50 deg C at sea-level pressure.
    """
    rh_pct = rh * 100
    return (t_c * np.arctan(0.151977 * np.sqrt(rh_pct + 8.313659))
            + np.arctan(t_c + rh_pct)
            - np.arctan(rh_pct - 1.676331)
            + 0.00391838 * rh_pct**1.5 * np.arctan(0.023101 * rh_pct)
            - 4.686035)


def water_usage(e_it, temp, rh, f_dry):
    """
    Given energy (in kWh), dry heat loss (dimensionless fraction from 0.0 to 1.0),
    ambient dry-bulb temperature (in degrees C) and relative humidity (0.0-1.0),
    calculate the water loss in L for that timestep and the tower exit air temperature (in C).
    """
    # weather
    t_db = temp # dry bulb temperature
    t_wb = wet_bulb(t_db, rh) # wet bulb temperature

    # tower temperatures
    # cold water temperature
    t_cold = np.maximum(t_wb + APPROACH, T_COLD_MIN)
    # exit air temperature
    t_exit = t_cold + KAPPA * RANGE

    # air-side energy balance per kg of dry air
    w_in = humidity_ratio(rh * sat_vapour_pressure(t_db))
    w_exit = humidity_ratio(sat_vapour_pressure(t_exit))
    # latent heat transfer: energy lost through evaporation.
    q_lat = H_FG * 1000 * (w_exit - w_in)   # kJ/kg
    # sensible heat transfer: energy lost through heat transfer to the air.
    q_sens = CP_AIR * (t_exit - t_db)       # kJ/kg

    # IMPORTANT: it is possible for this to rise above 1. This happens when the outside air (temp)
    # is hotter than the exit temperature, so the outside air is also being cooled by the tower.
    latent_frac = q_lat / (q_lat + q_sens)

    # water use
    tower_heat = (1 - f_dry) * e_it
    evap = (tower_heat.mul(latent_frac, axis=0) 
            if isinstance(tower_heat, pd.DataFrame) 
            else latent_frac * tower_heat) * (3.6 / H_FG)
    # https://h2ocooling.com/cooling-tower-blowdown-calculation/
    blowdown = evap / (COC - 1)
    total = evap + blowdown

    return total, latent_frac, t_exit

def sweep(e_it, temp_range, rh_range, f_dry, nsteps) -> pd.DataFrame:
    """
    Sweep the model using the provided constants and ranges, as well as the number of steps.
    Using a constant energy draw and dry heat fraction, along with a temperature and humidity range,
    this sweeps the model over `nsteps`.

    This does two runs: it first holds relative humidity constant at the range starting value, and sweeps
    along temperature, and then holds temperature constant at the range starting value, and sweeps along
    the relative humidity range.

    Returns a Pandas DataFrame with the following columns:

    - t_dry: the dry bulb temperature
    - rh: the relative humidity
    - f_dry: the dry heat fraction
    - water_use: the water usage as calculated by the model
    - latent_frac: the latent heat fraction as calculated by the model
    - t_exit: the exit air temperature as calculated by the model
    - run: the run this step belongs to: temp or rh.
    """
    temp_start = temp_range[0]
    temp_end = temp_range[1]

    temp_diff = temp_end - temp_start
    temp_step = temp_diff / nsteps

    rh_start = rh_range[0]
    rh_end = rh_range[1]

    rh_diff = rh_end - rh_start
    rh_step = rh_diff / nsteps

    # nsteps intervals gives nsteps + 1 points, so both range ends are included
    steps = np.arange(nsteps + 1)

    # run 1: hold rh at its start value and sweep along temperature
    t_run1 = temp_start + steps * temp_step
    rh_run1 = np.full(nsteps + 1, rh_start)

    # run 2: hold temperature at its start value and sweep along rh
    t_run2 = np.full(nsteps + 1, temp_start)
    rh_run2 = rh_start + steps * rh_step

    t_dry = np.concatenate([t_run1, t_run2])
    rh = np.concatenate([rh_run1, rh_run2])
    # tag each row with the variable that run sweeps along
    run = np.repeat(["temp", "rh"], nsteps + 1)

    # water_usage is built from numpy operations, so it accepts arrays directly
    water_use, latent_frac, t_exit = water_usage(e_it, t_dry, rh, f_dry)

    return pd.DataFrame({
        "t_dry": t_dry,
        "rh": rh,
        "f_dry": f_dry,
        "water_use": water_use,
        "latent_frac": latent_frac,
        "t_exit": t_exit,
        "run": run,
    })

