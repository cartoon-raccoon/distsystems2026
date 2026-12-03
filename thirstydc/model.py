import numpy as np
import pandas as pd

from typing import *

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
    Uses the formula outlined in Stull (2011). Valid for 5-99% RH and -20 to 50 deg C at sea-level pressure.
    """
    rh_pct = rh * 100
    return (t_c * np.arctan(0.151977 * np.sqrt(rh_pct + 8.313659))
            + np.arctan(t_c + rh_pct)
            - np.arctan(rh_pct - 1.676331)
            + 0.00391838 * rh_pct**1.5 * np.arctan(0.023101 * rh_pct)
            - 4.686035)


class Consts:
    """Constants used by the model."""
    def __init__(self, **constants):
        self.H_FG = constants.get("h_fg", H_FG)
        self.COC = constants.get("coc", COC)
        self.CP_AIR = constants.get("cp_air", CP_AIR)
        self.APPROACH = constants.get("approach", APPROACH)
        self.RANGE = constants.get("range", RANGE)
        self.KAPPA = constants.get("kappa", KAPPA)
        self.T_COLD_MIN = constants.get("t_cold_min", T_COLD_MIN)        


def water_usage(e_it, temp, rh, f_dry, consts=None):
    """
    Given energy (in kWh), dry heat loss (dimensionless fraction from 0.0 to 1.0),
    ambient dry-bulb temperature (in degrees C) and relative humidity (0.0-1.0),
    calculate the water loss in L for that timestep and the tower exit air temperature (in C).
    """
    c = consts or Consts()

    # Step 1: Weather

    # dry bulb temperature
    t_db = temp
    # wet bulb temperature
    t_wb = wet_bulb(t_db, rh)

    # Step 2: Tower Temperatures

    # cold water temperature
    t_cold = np.maximum(t_wb + c.APPROACH, c.T_COLD_MIN)
    # exit air temperature
    t_exit = t_cold + KAPPA * RANGE

    # Step 3: Latent Heat Fraction

    # air-side energy balance per kg of dry air
    w_in = humidity_ratio(rh * sat_vapour_pressure(t_db))
    w_exit = humidity_ratio(sat_vapour_pressure(t_exit))
    # latent heat transfer: energy lost through evaporation.
    q_lat = c.H_FG * 1000 * (w_exit - w_in)   # kJ/kg
    # sensible heat transfer: energy lost through heat transfer to the air.
    q_sens = c.CP_AIR * (t_exit - t_db)       # kJ/kg

    # IMPORTANT: it is possible for this to rise above 1. This happens when the outside air (temp)
    # is hotter than the exit temperature, so the outside air is also being cooled by the tower.
    latent_frac = q_lat / (q_lat + q_sens)

    # Step 4: Overall Water Use

    # fixme: this fails if f_dry ever becomes a pd.Series.
    # currently, f_dry is a constant, since we do not specifically account for variations in dry cooling,
    # but if it ever does become a variable, we need to do something similar to `evap =` below.
    tower_heat = (1 - f_dry) * e_it
    # we need this if-else expression for the case where temp and rh are non-constant pd.Series.
    # overloaded multiplication of a pd.Series by a pd.DataFrame matches column-wise, which leads
    # to garbage data. So, we need to specify the axis to multiply on, so we have to call .mul directly.
    evap = (tower_heat.mul(latent_frac, axis=0) 
            if isinstance(tower_heat, pd.DataFrame) 
            else latent_frac * tower_heat) * (3.6 / c.H_FG)
    
    # https://h2ocooling.com/cooling-tower-blowdown-calculation/
    blowdown = evap / (c.COC - 1)
    total = evap + blowdown

    return total, latent_frac, t_exit


def sweep(e_it, temp_range, rh_range, f_dry, nsteps) -> pd.DataFrame:
    """
    Perform a "full" sweep: sweep the model over every (temperature, relative humidity) pair.

    Each range is split into `nsteps` equal intervals. This gives `nsteps + 1`
    points per axis, including both ends. The model is then evaluated at every
    combination of those points, so (nsteps + 1)**2 rows in total.

    Returns a Pandas DataFrame with the following columns:

    - t_dry: the dry bulb temperature
    - rh: the relative humidity
    - water_use: the water usage as calculated by the model
    - latent_frac: the latent heat fraction as calculated by the model
    - t_exit: the exit air temperature as calculated by the model
    """

    # nsteps intervals gives nsteps + 1 evenly spaced points, both ends included
    temps = np.linspace(temp_range[0], temp_range[1], nsteps + 1)
    rhs = np.linspace(rh_range[0], rh_range[1], nsteps + 1)

    # build the coordinate space using meshgrid
    t_grid, rh_grid = np.meshgrid(temps, rhs, indexing="ij")

    # flatten the grids
    t_dry = t_grid.ravel()
    rh = rh_grid.ravel()

    water_use, latent_frac, t_exit = water_usage(e_it, t_dry, rh, f_dry)

    return pd.DataFrame({
        "t_dry": t_dry,
        "rh": rh,
        "water_use": water_use,
        "latent_frac": latent_frac,
        "t_exit": t_exit,
    })


def min_sweep(e_it, temp_range, rh_range, f_dry, nsteps) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Perform a "min" sweep: sweep the model over temperature and humidity separately,
    while holding the other constant.

    Each range is split into `nsteps` equal intervals. This gives `nsteps + 1`
    points per axis, including both ends. The model then does two runs:

    - varying temperature, holding humidity at the mean
    - varying humidity, holding temperature at the mean

    Returns a tuple of two Pandas DataFrames, each with the following columns:

    - t_dry: the dry bulb temperature
    - rh: the relative humidity
    - water_use: the water usage as calculated by the model
    - latent_frac: the latent heat fraction as calculated by the model
    - t_exit: the exit air temperature as calculated by the model

    The first DataFrame contains the data for the temperature run, and the second for the humidity run.
    """

    temp_mean = (temp_range[1] + temp_range[0]) / 2
    rh_mean = (rh_range[1] + rh_range[0]) / 2

    # nsteps intervals gives nsteps + 1 evenly spaced points, both ends included
    temps = np.linspace(temp_range[0], temp_range[1], nsteps + 1)
    rhs = np.linspace(rh_range[0], rh_range[1], nsteps + 1)

    water_temp, latent_frac_temp, t_exit_temp = water_usage(e_it, temps, rh_mean, f_dry)
    water_rh, latent_frac_rh, t_exit_rh = water_usage(e_it, temp_mean, rhs, f_dry)

    temp_df = pd.DataFrame({
        "t_dry": temps,
        "rh": np.full_like(temps, rh_mean),
        "water_use": water_temp,
        "latent_frac": latent_frac_temp,
        "t_exit": t_exit_temp,
    })

    rh_df = pd.DataFrame({
        "t_dry": np.full_like(rhs, temp_mean),
        "rh": rhs,
        "water_use": water_rh,
        "latent_frac": latent_frac_rh,
        "t_exit": t_exit_rh,
    })

    return temp_df, rh_df

    # n = nsteps + 1
    
    # # run 1: vary temperature, hold humidity at its mean
    # # run 2: vary humidity, hold temperature at its mean
    # t_dry = np.concatenate([temps, np.full(n, temp_mean)])
    # rh = np.concatenate([np.full(n, rh_mean), rhs])

    # water_use, latent_frac, t_exit = water_usage(e_it, t_dry, rh, f_dry)

    # return pd.DataFrame({
    #     "t_dry": t_dry,
    #     "rh": rh,
    #     "water_use": water_use,
    #     "latent_frac": latent_frac,
    #     "t_exit": t_exit,
    # })




