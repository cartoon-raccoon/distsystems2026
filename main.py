"""
Generate the input files, run OpenDC, and post-process each run.

For every combination of workload, host count and region, this:
1. writes input/topologies/<workload>/<hosts>/<region>.json and
   input/experiments/<workload>/<hosts>/<region>.json,
2. runs OpenDC, which writes to
   output/<workload>/<hosts>/<region>/<workload>-<hosts>-<region>/raw-output/0/seed=0/,
3. post-processes that run directory.

With no arguments, this uses the default setup of the STEAM paper for each
workload (Table II): surf on 277 hosts in NL, marconi on 972 hosts in IT and
borg on 1534 hosts in US-NY-NYIS.

Experiments run one after another, because borg alone needs about 20 GB of RAM.

Examples:
    python main.py
    python main.py --workloads surf
    python main.py --workloads surf --hosts 200 277 --regions NL DE
    python main.py --workloads surf --temp 30 --rh 0.4
"""

import argparse
import subprocess
from pathlib import Path

from config import (
    DEFAULT_RH,
    DEFAULT_TEMP_C,
    DEFAULTS,
    OUTPUT_DIR,
    WORKLOADS,
    carbon_trace_path,
    workload_trace_path,
)
from experiments.generate_experiment import generate_experiment
from parquet import run_dir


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


def postprocess(run: Path, temp: float, rh: float) -> None:
    """Post-process one finished run at temperature temp (deg C) and RH rh (0.0-1.0). Not hooked in yet."""
    pass


def fraction(value: str) -> float:
    """argparse type for a number from 0.0 to 1.0."""
    try:
        result = float(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{value!r} is not a number")
    if not 0.0 <= result <= 1.0:  # also rejects nan
        raise argparse.ArgumentTypeError(f"{value} is not between 0.0 and 1.0")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workloads", nargs="+", choices=WORKLOADS, default=list(WORKLOADS))
    parser.add_argument("--hosts", nargs="+", type=int, help="host counts (default: per-workload value from the paper)")
    parser.add_argument("--regions", nargs="+", help="carbon regions (default: per-workload region from the paper)")
    parser.add_argument("--opendc", default="opendc", help="OpenDC executable")
    parser.add_argument("--temp", type=float, default=DEFAULT_TEMP_C,
                        help=f"constant dry-bulb temperature in deg C (default: {DEFAULT_TEMP_C})")
    parser.add_argument("--rh", type=fraction, default=DEFAULT_RH,
                        help=f"constant relative humidity, 0.0 to 1.0 (default: {DEFAULT_RH})")
    args = parser.parse_args()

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
        postprocess(run_dir(workload, num_hosts, region), args.temp, args.rh)


if __name__ == "__main__":
    main()
