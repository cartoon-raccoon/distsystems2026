"""
Generate topology and experiment files.

With no arguments, this writes the default setup of the STEAM paper for each
workload (Table II): surf on 277 hosts in NL, marconi on 972 hosts in IT and
borg on 1534 hosts in US-NY-NYIS.

Examples:
    python generate_inputs.py
    python generate_inputs.py --workloads surf --hosts 200 277 --regions NL DE
"""

import argparse

from config import DEFAULTS, WORKLOADS, carbon_trace_path, workload_trace_path
from experiments.generate_experiment import generate_experiment


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workloads", nargs="+", choices=WORKLOADS, default=list(WORKLOADS))
    parser.add_argument("--hosts", nargs="+", type=int, help="host counts (default: per-workload value from the paper)")
    parser.add_argument("--regions", nargs="+", help="carbon regions (default: per-workload region from the paper)")
    args = parser.parse_args()

    for workload in args.workloads:
        if not workload_trace_path(workload).is_dir():
            raise SystemExit(f"workload trace not found: {workload_trace_path(workload)}")

        for num_hosts in args.hosts or [DEFAULTS[workload]["hosts"]]:
            for region in args.regions or [DEFAULTS[workload]["region"]]:
                if not carbon_trace_path(region).is_file():
                    raise SystemExit(f"carbon trace not found: {carbon_trace_path(region)}")
                print(generate_experiment(workload, num_hosts, region))


if __name__ == "__main__":
    main()
