"""
Experiment generation, adapted from the OpenDC-STEAM artifact
(experiments/generate_experiment.py) to the current OpenDC experiment format.

Only the baseline STEAM setup is kept: the "TaskNumMemorizing" scheduler,
no temporal shifting, no batteries and no failures. The export interval is
one hour, so the water model gets an hourly time series of IT energy.
"""

import json
from pathlib import Path

from .config import EXPERIMENT_DIR, SUBMISSION_TIME, workload_trace_path
from .topologies import generate_topology


def experiment_path(workload: str, num_hosts: int, region: str) -> Path:
    return EXPERIMENT_DIR / workload / str(num_hosts) / f"{region}.json"


def generate_name(workload: str, num_hosts: int, region: str):
    return f"{workload}-{num_hosts}-{region}"


def generate_experiment(
    workload: str,
    num_hosts: int,
    region: str,
    export_interval: str = "1 h",
    files_to_export: tuple[str, ...] = ("host", "powerSource", "service"),
) -> Path:
    """Write the topology and experiment files, and return the experiment path."""
    topology = generate_topology(workload, num_hosts, region)
    path = experiment_path(workload, num_hosts, region)
    path.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "name": generate_name(workload, num_hosts, region),
        # Absolute, because opendc reads a top-level importFrom against the working directory.
        "topologies": [{"importFrom": str(topology)}],
        "workloads": [
            {
                "type": "trace",
                "source": {"type": "named", "name": str(workload_trace_path(workload))},
                "submissionTime": SUBMISSION_TIME,
            }
        ],
        "allocationPolicies": [{"type": "prefab", "prefabName": "TaskNumMemorizing"}],
        "exportModels": [
            {
                "exportInterval": export_interval,
                "printFrequency": None, # do not print progress
                "filesToExport": list(files_to_export),
            }
        ],
    }

    with open(path, "w") as f:
        json.dump(data, f, indent=4)
    return path