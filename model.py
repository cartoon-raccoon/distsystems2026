import numpy as np

# heat of vaporization of water (in MJ/kg) at 18 deg C, taken from
# https://www.engineeringtoolbox.com/water-properties-d_1573.html.
H_FG = 2.4583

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
    latent_frac = q_lat / (q_lat + q_sens)

    # water use
    tower_heat = (1 - f_dry) * e_it
    evap = latent_frac * tower_heat * (3.6 / H_FG)
    # https://h2ocooling.com/cooling-tower-blowdown-calculation/
    blowdown = evap / (COC - 1)
    total = evap + blowdown

    return total, latent_frac, t_exit