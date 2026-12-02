"""
Subcommands:

`run`: Generates the input files, runs OpenDC, and then postprocesses the results.

For every combination of workload, host count and region, this:
1. writes input/topologies/<workload>/<hosts>/<region>.json and
   input/experiments/<workload>/<hosts>/<region>.json,
2. runs OpenDC, which writes to
   output/<workload>/<hosts>/<region>/<workload>-<hosts>-<region>/raw-output/0/seed=0/,
3. post-processes that run directory.

With no other arguments, `run` uses the default setup of the STEAM paper for each
workload (Table II): surf on 277 hosts in NL, marconi on 972 hosts in IT and
borg on 1534 hosts in US-NY-NYIS.

Experiments run one after another, because each of them is extremely RAM-intensive.

Examples:
    python thirstydc.py run
    python thirstydc.py run --workloads surf
    python thirstydc.py run --workloads surf --hosts 200 277 --regions NL DE
    python thirstydc.py run --workloads surf --temp 30 --rh 0.4

`sweep`: Sweeps the model over a range of temperatures and a defined number of steps.

Example:
    python thirstydc.py sweep -n 20 -e 1000 -t 10,35 -r 0.3,0.9
"""

import argparse
import subprocess
from pathlib import Path

from . import config
from . import model
from . import parquet
from .config import (
    DEFAULT_RH,
    DEFAULT_TEMP_C,
    DEFAULT_F_DRY,
    DEFAULTS,
    DEFAULT_TRACE_FILENAME,
    OUTPUT_FILEXT,
    OUTPUT_DIR,
    WORKLOADS,
    carbon_trace_path,
    workload_trace_path,
)
from .experiments import generate_experiment
from .parquet import run_dir


def generate(workload: str, num_hosts: int, region: str) -> Path:
    """Write the topology and experiment files, and return the experiment path."""
    if not workload_trace_path(workload).is_dir():
        raise SystemExit(f"workload trace not found: {workload_trace_path(workload)}")
    if not carbon_trace_path(region).is_file():
        raise SystemExit(f"carbon trace not found: {carbon_trace_path(region)}")
    return generate_experiment(workload, num_hosts, region)


def run_opendc(experiment: Path, output: Path, opendc: str) -> None:
    """Run one experiment file with OpenDC."""
    subprocess.run(
        [opendc, "run", "--no-progress", "--output", str(output), str(experiment)],
        check=True,
    )


def fraction(value: str) -> float:
    """argparse type for a number from 0.0 to 1.0."""
    try:
        result = config.fraction(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{e}")
    return result


def temperature(value: str) -> float:
    """argparse type for a temperature from -50 to +50 deg C."""
    try:
        result = config.temperature(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{e}")
    return result


def positive_int(value: str) -> int:
    """argparse type for a whole number of 1 or more."""
    try:
        result = config.positive_int(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{e}")
    return result


def positive_float(value: str) -> float:
    """argparse type for a finite number greater than 0."""
    try:
        result = config.positive_float(value)
    except ValueError as e:
        raise argparse.ArgumentTypeError(f"{e}")
    return result


def pair_of(parse_one):
    """Return an argparse type for a 'start,end' pair, where parse_one checks each value."""
    def parse(value: str) -> tuple:
        parts = value.split(",")
        if len(parts) != 2:
            raise argparse.ArgumentTypeError(f"{value!r} is not a start,end pair")
        return tuple(parse_one(part.strip()) for part in parts)
    return parse


def postprocess(run: Path, temp, rh, f_dry: float):
    """Post-process one finished run at temperature temp (deg C) and RH rh (0.0-1.0). Not hooked in yet."""
    water = parquet.water_per_host(run, temp, rh, f_dry)

    output_file = run / (DEFAULT_TRACE_FILENAME + OUTPUT_FILEXT)

    water.reset_index().to_parquet(output_file, index=False)


def cmd_run(args):
    """Generate the inputs, run OpenDC and post-process each run."""
    runs = [
        (workload, num_hosts, region)
        for workload in args.workloads
        for num_hosts in args.hosts or [DEFAULTS[workload]["hosts"]]
        for region in args.regions or [DEFAULTS[workload]["region"]]
    ]

    # Generate every input first, so a missing trace stops the script before any long run.
    experiments = [generate(*r) for r in runs]

    for (workload, num_hosts, region), experiment in zip(runs, experiments):
        output = OUTPUT_DIR / workload / str(num_hosts) / region
        print(f"==> {workload} {num_hosts} {region} -> {output.relative_to(OUTPUT_DIR.parent)}", flush=True)
        run_opendc(experiment, output, args.opendc)
        postprocess(run_dir(workload, num_hosts, region), args.temp, args.humidity, args.f_dry)


def cmd_sweep(args):
    """Sweep the water model and export the results to output/sweep.parquet"""
    output_base = OUTPUT_DIR

    nsteps = args.steps
    energy = args.energy
    temp_range = args.temp
    rh_range = args.humidity
    f_dry = args.f_dry

    output_filestr = \
        f"sweep_{energy}kWh_{temp_range[0]}-{temp_range[1]}C_{rh_range[0]}-{rh_range[1]}_{f_dry}_x{nsteps}.parquet"

    output_path = output_base / output_filestr

    output_path.parent.mkdir(parents=True, exist_ok=True)

    results = model.sweep(energy, temp_range, rh_range, f_dry, nsteps)

    results.to_parquet(output_path, index=False)


def run():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    subparsers = parser.add_subparsers(dest="command", required=True)

    run_parser = subparsers.add_parser("run", help="generate inputs, run OpenDC and post-process each run")
    run_parser.add_argument("-W", "--workloads", nargs="+", choices=WORKLOADS, default=list(WORKLOADS))
    run_parser.add_argument("-H", "--hosts", nargs="+", type=int, help="host counts (default: per-workload value from the paper)")
    run_parser.add_argument("-G", "--regions", nargs="+", help="carbon regions (default: per-workload region from the paper)")
    run_parser.add_argument("-e", "--opendc", default="opendc", help="OpenDC executable")
    run_parser.add_argument("-t", "--temp", type=float, default=DEFAULT_TEMP_C,
                            help=f"constant dry-bulb temperature in deg C (default: {DEFAULT_TEMP_C})")
    run_parser.add_argument("-r", "--humidity", type=fraction, default=DEFAULT_RH,
                            help=f"constant relative humidity, 0.0 to 1.0 (default: {DEFAULT_RH})")
    run_parser.add_argument("-d", "--f-dry", type=fraction, default=DEFAULT_F_DRY,
                            help="dry heat fraction, between 0.0 and 1.0")
    run_parser.set_defaults(func=cmd_run)

    sweep_parser = subparsers.add_parser("sweep", help="sweep the water model over temperature and humidity")
    sweep_parser.add_argument("-n", "--steps", type=positive_int, required=True,
                              help="number of steps in each sweep")
    sweep_parser.add_argument("-e", "--energy", type=positive_float, required=True,
                              help="constant IT energy in kWh")
    sweep_parser.add_argument("-t", "--temp", type=pair_of(temperature), required=True, metavar="START,END",
                              help="dry-bulb temperature range in deg C, each value -50 to +50")
    sweep_parser.add_argument("-r", "--humidity", type=pair_of(fraction), required=True, metavar="START,END",
                              help="relative humidity range, each value 0.0 to 1.0")
    sweep_parser.add_argument("-d", "--f-dry", type=fraction, default=DEFAULT_F_DRY,
                              help="dry heat fraction, between 0.0 and 1.0")
    sweep_parser.set_defaults(func=cmd_sweep)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    run()
