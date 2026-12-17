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

import os


parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("runner_id", type=int, help="Zero-based runner index")
args = parser.parse_args()

runner_id = args.runner_id

if runner_id < 0:
    parser.error("runner_id must be non-negative.")

n_threads = int(os.environ["SLURM_CPUS_PER_TASK"])

# Use NEST's standard Poisson generator rather than the Brian2 approximation.
net_dict["brian2_poisson"] = False

# Simulation parameters (times in ms).
sim_dict = {
    "t_presim": 0.0,
    "t_sim": 3000.0,
    "sim_resolution": 0.1,
    "rec_dev": ["spike_recorder"],
    "rec_from_mm": [],
    "data_path": Path.cwd() / "spontaneous_nest_poisson_128",
    "label": f"_baseline_{runner_id}",
    "rng_seed": 55 + runner_id,
    "local_num_threads": n_threads,
    "rec_mm_int": 1.0,
    "overwrite_files": False,
    "print_time": True,
}

net = Network(sim_dict, net_dict)
net.create()
net.connect()
net.simulate()

