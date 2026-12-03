import pyarrow.parquet as pq
import pandas as pd

from pathlib import Path

from .config import WEATHER_DIR
from . import model


def water_per_host(workload: str, run: Path, db_temp, rh, f_dry: float) -> pd.DataFrame:
    """
    Returns a pd.DataFrame for one run, at dry-bulb temperature
    db_temp (in deg C) and relative humidity rh (0.0-1.0).

    The return value is a pd.DataFrame of the cooling water use in L per timestep, with one
    column per host. Each row is one export timestep, indexed by the absolute
    (UTC) time at the end of that timestep. Each cell is the water used in that
    timestep to cool the IT energy of the host of that column.

    latent_frac and t_exit come from model.water_usage. They depend only on the
    weather, so with a constant temperature and RH they are single numbers.

    Host energy is the IT energy, also when the datacenter has a battery.

    The `db_temp` and `rh` parameters should be constant floats. These are used as fallbacks
    if a weather file does not exist for `workload`.
    """
    names = (
        pd.read_parquet(run / "meta" / "host.parquet")
        .set_index("host_id")["host_name"]
    )
    start_ms = pd.read_parquet(run / "meta" / "simulation.parquet")["start_time"].iloc[0]
    samples = pd.read_parquet(
        run / "host.parquet", columns=["timestamp", "host_id", "energy_usage"]
    )

    weather_file = WEATHER_DIR / (workload + ".parquet")

    # energy_usage is cumulative, in J, since the start of the simulation.
    cumulative = (
        samples.pivot(index="timestamp", columns="host_id", values="energy_usage")
        .sort_index()
        .ffill()
        .fillna(0.0)
        .astype("float64")
    )
    # Energy per timestep in kWh. The first timestep starts at 0 J.
    energy_kwh = cumulative.diff().fillna(cumulative) / 3.6e6
    # OpenDC timestamps are ms since the simulation start; make them absolute UTC times.
    energy_kwh.index = pd.to_datetime(start_ms + energy_kwh.index, unit="ms", utc=True).rename("time")

    # if weather file exists, use that, otherwise fallback to provided constant db_temp and rh
    if weather_file.exists():
        print(f"found weather file {weather_file.relative_to(weather_file.parent)} for workload {workload}")
        weather = pd.read_parquet(weather_file).set_index("time")
        weather = weather.reindex(energy_kwh.index, method="ffill", tolerance=pd.Timedelta("1h"))
        db_temp = weather["temperature_2m"]
        rh = weather["relative_humidity_2m"] / 100.0

    water, latent_frac, t_exit = model.water_usage(energy_kwh, db_temp, rh, f_dry)
    water.columns = water.columns.map(names).rename("host")
    # total is summed before the weather columns are added, so it covers only the hosts.
    # assign broadcasts a scalar to the full column, and aligns a Series on the index.
    water = water.assign(total=water.sum(axis=1), latent_frac=latent_frac, t_exit=t_exit)
    
    return water