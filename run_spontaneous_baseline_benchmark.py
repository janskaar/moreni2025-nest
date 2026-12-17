# Copyright (C) <year(s)> <copyright holder(s)>
#
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Contains code adapted from the PyNEST implementation of the
# Potjans and Diesmann (2014) cortical microcircuit model:
# https://github.com/INM-6/microcircuit-PD14-model
#
# Modified by Jan-Eirik Welle Skaar, 2026-2027,
# for the reproduction of Moreni et al. (2025).
#
# See LICENSE for licensing terms.


import argparse
from pathlib import Path

from network_params import net_dict
from network import Network

import csv
import os
import time


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("runner_id", type=int, help="Zero-based runner index")
args = parser.parse_args()

runner_id = args.runner_id

if runner_id < 0:
    parser.error("runner_id must be non-negative.")

n_threads = int(os.environ["SLURM_CPUS_PER_TASK"])

# Simulation parameters (times in ms).
sim_dict = {
    "t_presim": 0.0,
    "t_sim": 3000.0,
    "sim_resolution": 0.1,
    "rec_dev": ["spike_recorder"],
    "rec_from_mm": [],
    "data_path": Path.cwd() / "spontaneous_baseline_benchmark_128",
    "label": f"_baseline_{runner_id}",
    "rng_seed": 55 + runner_id,
    "local_num_threads": n_threads,
    "rec_mm_int": 1.0,
    "overwrite_files": False,
    "print_time": True,
}

# Each runner writes its own timing file, avoiding concurrent CSV writes.
sim_dict["data_path"].mkdir(parents=True, exist_ok=True)
timing_path = sim_dict["data_path"] / f"timings_runner_{runner_id}.csv"

with timing_path.open("x", newline="") as timing_file:
    writer = csv.writer(timing_file)
    writer.writerow([
        "sim_index", "condition", "rng_seed", "num_threads",
        "creation_s", "connection_s", "simulation_s",
    ])
    timing_file.flush()

    print(
        f"Processing {sim_dict['label']} with seed {sim_dict['rng_seed']}",
        flush=True,
    )

    net = Network(sim_dict, net_dict)
    start = time.time()
    net.create()
    creation_s = time.time() - start

    start = time.time()
    net.connect()
    connection_s = time.time() - start

    start = time.time()
    net.simulate()
    simulation_s = time.time() - start

    writer.writerow([
        runner_id, "baseline", sim_dict["rng_seed"], n_threads,
        creation_s, connection_s, simulation_s,
    ])
    timing_file.flush()

