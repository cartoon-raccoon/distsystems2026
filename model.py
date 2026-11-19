import json
import pyarrow as pa
import pyarrow.parquet as pq

# heat of vaporization of water (in MJ/kg) at 18 deg C, taken from
# https://www.engineeringtoolbox.com/water-properties-d_1573.html.
H_FG = 2.4583

# cycles of concentration
COC = 3

# latent fraction - fraction of heat lost through water (as opposed to directly through the air)
LATENT_FRAC = 0.9

def water_usage(e_it, f_dry):
    """
    Given energy (in kWh) and dry heat loss (as a dimensionless fraction from 0.0 to 1.0),
    calculate the water loss in L for that timestep.
    """
    tower_heat = (1 - f_dry) * e_it
    evap = LATENT_FRAC * tower_heat * (3.6 / H_FG)
    # https://h2ocooling.com/cooling-tower-blowdown-calculation/
    blowdown = evap / (COC - 1)
    total = evap + blowdown

    return total 