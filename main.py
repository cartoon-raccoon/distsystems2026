"""
Run generated experiment files with OpenDC.

The results of input/experiments/<workload>/<hosts>/<region>.json are written to
output/<workload>/<hosts>/<region>/<workload>-<hosts>-<region>/raw-output/0/seed=0/.

Experiments run one after another, because borg alone needs about 20 GB of RAM.

Examples:
    python main.py                 # every generated experiment
    python main.py --workloads surf
"""

import argparse
import subprocess

from config import EXPERIMENT_DIR, OUTPUT_DIR, WORKLOADS


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--workloads", nargs="+", choices=WORKLOADS, default=list(WORKLOADS))
    parser.add_argument("--opendc", default="opendc", help="OpenDC executable")
    args = parser.parse_args()

    experiments = sorted(
        path for workload in args.workloads for path in (EXPERIMENT_DIR / workload).glob("*/*.json")
    )
    if not experiments:
        raise SystemExit("no experiment files found; run generate_inputs.py first")

    for experiment in experiments:
        output = OUTPUT_DIR / experiment.relative_to(EXPERIMENT_DIR).with_suffix("")
        print(f"==> {experiment.relative_to(EXPERIMENT_DIR)} -> {output.relative_to(OUTPUT_DIR.parent)}", flush=True)
        subprocess.run(
            [args.opendc, "run", "--no-progress", "--output", str(output), str(experiment)],
            check=True,
        )


if __name__ == "__main__":
    main()
