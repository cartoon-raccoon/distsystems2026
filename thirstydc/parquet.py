import pyarrow.parquet as pq
import pandas as pd

from pathlib import Path

from .config import DEFAULTS, OUTPUT_DIR
from . import model

def run_dir(workload: str, hosts: int | None = None, region: str | None = None,
            scenario: int = 0, seed: int = 0) -> Path:
    """
    Return the OpenDC output directory of one run: the directory that holds
    host.parquet, powerSource.parquet, service.parquet and meta/.

    If you leave out hosts or region, the paper's default for that workload is used.
    """
    hosts = hosts or DEFAULTS[workload]["hosts"]
    region = region or DEFAULTS[workload]["region"]
    path = (
        OUTPUT_DIR / workload / str(hosts) / region
        / f"{workload}-{hosts}-{region}"  # the experiment "name" in experimenta.py
        / "raw-output" / str(scenario) / f"seed={seed}"
    )
    if not (path / "meta").is_dir():
        raise FileNotFoundError(f"no OpenDC output at {path}")
    return path


def water_per_host(run: Path, db_temp, rh, f_dry: float) -> pd.DataFrame:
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
    """
    names = (
        pd.read_parquet(run / "meta" / "host.parquet")
        .set_index("host_id")["host_name"]
    )
    start_ms = pd.read_parquet(run / "meta" / "simulation.parquet")["start_time"].iloc[0]
    samples = pd.read_parquet(
        run / "host.parquet", columns=["timestamp", "host_id", "energy_usage"]
    )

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

    water, latent_frac, t_exit = model.water_usage(energy_kwh, db_temp, rh, f_dry)
    water.columns = water.columns.map(names).rename("host")
    # total is summed before the weather columns are added, so it covers only the hosts.
    # assign broadcasts a scalar to the full column, and aligns a Series on the index.
    water = water.assign(total=water.sum(axis=1), latent_frac=latent_frac, t_exit=t_exit)
    water.index = pd.to_datetime(start_ms + water.index, unit="ms", utc=True).rename("time")
    
    return water