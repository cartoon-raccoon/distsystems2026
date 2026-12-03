import pyarrow.parquet as pq
import pandas as pd

from pathlib import Path

from .config import WEATHER_DIR
from . import model


def process_results(workload: str, run: Path, db_temp, rh, f_dry: float) -> pd.DataFrame:
    """
    Processes OpenDC's output for that run, combining in weather data (if present), and returning
    the results in a single DataFrame.

    The DataFrame is indexed on timestamp, and has the following columns:
    - time (in pd.DateTime format): the timestamp.
    - one column per host, pulled from host.parquet and meta/host.parquet. Each column contains the
    water usage for that host, calculated from its power draw.
    - total_water: total water usage in L, summed from all hosts.
    - latent_frac: latent heat fraction, 0.0-1.0.
    - t_exit: the exit air temperature.
    - t_dry: the dry bulb temperature in C.
    - t_wet: the web bulb temperature in C.
    - rh: relative humidity, 0.0-1.0.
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
        print(f"Found weather file {weather_file.relative_to(weather_file.parent)} for workload {workload}")
        weather = pd.read_parquet(weather_file).set_index("time")
        weather = weather.reindex(energy_kwh.index, method="ffill", tolerance=pd.Timedelta("1h"))
        db_temp = weather["temperature_2m"]
        rh = weather["relative_humidity_2m"] / 100.0

    water, latent_frac, t_exit = model.water_usage(energy_kwh, db_temp, rh, f_dry)
    water.columns = water.columns.map(names).rename("host")
    # total_water is summed before the weather columns are added, so it covers only the hosts.
    # assign broadcasts a scalar to the full column, and aligns a Series on the index.
    results = water.assign(
        # compulsory columns
        total_water=water.sum(axis=1, skipna=False), 
        latent_frac=latent_frac,
        t_exit=t_exit,
        # optional columns
        energy=energy_kwh.sum(axis=1),
        t_dry=db_temp,
        t_wet=model.wet_bulb(db_temp, rh),
        rh=rh,
    )
    
    return results