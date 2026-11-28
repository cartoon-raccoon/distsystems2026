"""
Shared paths and defaults for generating and running the OpenDC experiments.

The workload and carbon traces are read directly from the OpenDC-STEAM artifact,
so they are not copied into this repository. Set the STEAM_ARTIFACT environment
variable if the artifact is not next to this repository.
"""

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent

# note: reconfigure as needed to point to the STEAM artifact
STEAM_ARTIFACT = Path(
    os.environ.get("STEAM_ARTIFACT", PROJECT_ROOT.parent / "STEAM-Artifact")
).resolve()
WORKLOAD_TRACES = STEAM_ARTIFACT / "workload_traces"
CARBON_TRACES = STEAM_ARTIFACT / "carbon_traces"

# Generated files. Both directories are git-ignored and created on demand.
INPUT_DIR = PROJECT_ROOT / "input"
TOPOLOGY_DIR = INPUT_DIR / "topologies"
EXPERIMENT_DIR = INPUT_DIR / "experiments"
OUTPUT_DIR = PROJECT_ROOT / "output"

WORKLOADS = ("surf", "marconi", "borg")

# Default datacenter per workload (STEAM paper, Table II), and the carbon region
# that the STEAM artifact uses for the single-region experiments.
DEFAULTS = {
    "surf": {"hosts": 277, "region": "NL"},
    "marconi": {"hosts": 972, "region": "IT"},
    "borg": {"hosts": 1534, "region": "US-NY-NYIS"},
}

# STEAM aligns the first task of every workload to this time, so all workloads
# use the same period of the 2021-2024 carbon traces.
SUBMISSION_TIME = "2024-03-01T00:00:00"


# Constant weather used by the water model until weather traces are supported:
# a warm, moderately humid summer day.
DEFAULT_TEMP_C = 25.0
DEFAULT_RH = 0.6


def carbon_trace_path(region: str) -> Path:
    return CARBON_TRACES / f"{region}_2021-2024.parquet"


def workload_trace_path(workload: str) -> Path:
    return WORKLOAD_TRACES / workload
