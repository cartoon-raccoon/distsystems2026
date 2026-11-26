"""
Topology generation, adapted from the OpenDC-STEAM artifact
(topologies/generate_topology.py) to the current OpenDC topology format.

Changes from STEAM:
- Units are explicit strings ("2100 MHz", "100000 MiB", "180 W").
- Power models use "type" instead of "modelType".
- The GPU ("accel" in STEAM) is a "gpu" object.
- The power source sits on the datacenter, not on the cluster.
- Batteries are left out: they change the power drawn from the grid,
  but not the IT energy that the water model needs.
"""

import json
from pathlib import Path

from config import TOPOLOGY_DIR, carbon_trace_path


def generate_hosts(workload: str, num_hosts: int) -> list[dict]:
    """Return the host list for a workload. Values match the STEAM artifact."""
    if workload == "surf":
        return [
            {
                "name": "H01",
                "count": num_hosts,
                "cpu": {"coreCount": 16, "coreSpeed": "2100 MHz"},
                "memory": {"size": "100000 MiB"},
                "cpuPowerModel": {"type": "sqrt", "idlePower": "32 W", "maxPower": "180 W"},
            }
        ]
    if workload == "marconi":
        return [
            {
                "name": "H01",
                "count": num_hosts,
                "cpu": {"coreCount": 48, "coreSpeed": "2100 MHz"},
                # STEAM models the 4x V100 of a node as one accelerator of 23040 cores at 1 MHz.
                "gpu": {"coreCount": 23040, "coreSpeed": "1 MHz"},
                "memory": {"size": "100000 MiB"},
                "cpuPowerModel": {"type": "sqrt", "idlePower": "150 W", "maxPower": "350 W"},
                "gpuPowerModel": {"type": "linear", "idlePower": "200 W", "maxPower": "1000 W"},
            }
        ]
    if workload == "borg":
        return [
            {
                "name": "H01",
                "count": num_hosts,
                "cpu": {"coreCount": 48, "coreSpeed": "2100 MHz"},
                "memory": {"size": "100000 MiB"},
                "cpuPowerModel": {"type": "sqrt", "idlePower": "200 W", "maxPower": "530 W"},
            }
        ]
    raise ValueError(f"unknown workload: {workload}")


def topology_path(workload: str, num_hosts: int, region: str) -> Path:
    return TOPOLOGY_DIR / workload / str(num_hosts) / f"{region}.json"


def generate_topology(workload: str, num_hosts: int, region: str) -> Path:
    """Write the topology file and return its path."""
    data = {
        "datacenters": [
            {
                "name": "DC01",
                "clusters": [
                    {"name": "C01", "hosts": generate_hosts(workload, num_hosts)}
                ],
                "powerSource": {
                    "name": "grid",
                    "carbon": {
                        "type": "trace",
                        "source": {"type": "named", "name": str(carbon_trace_path(region))},
                    },
                },
            }
        ]
    }

    path = topology_path(workload, num_hosts, region)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=4)
    return path
