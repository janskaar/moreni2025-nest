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
import copy
import os
import itertools

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("runner_id", type=int, help="Zero-based runner index")
parser.add_argument("num_runners", type=int, help="Total number of runners")
args = parser.parse_args()

runner_id = args.runner_id
num_runners = args.num_runners

if num_runners < 1 or not 0 <= runner_id < num_runners:
    parser.error("Expected 0 <= runner_id < num_runners, with num_runners >= 1.")

n_threads = int(os.environ["SLURM_CPUS_PER_TASK"])
num_simulations = 128

# L1VIP remains in the network but is not a perturbation target.
pops = net_dict["populations"][1:]
conditions = ["baseline"] + pops

# Simulation parameters (times in ms).
sim_dict = {
    "t_presim": 0.0,
    "t_sim": 3000.0,
    "sim_resolution": 0.1,
    "rec_dev": ["spike_recorder"],
    "rec_from_mm": [],
    "data_path": Path.cwd() / "feedback_l23_l5_l6_corrected_128",
    "label": "",
    "rng_seed": 55,
    "local_num_threads": n_threads,
    "rec_mm_int": 1.0,
    "overwrite_files": False,
    "print_time": True,
}

# Each sim_index identifies one paired stochastic realization.
sims = conditions * num_simulations
sim_indices = list(
    itertools.chain(*[[i] * len(conditions) for i in range(num_simulations)])
)

# Divide simulations among runners.
sims_per_runner = len(sims) // num_runners
remainder = len(sims) % num_runners
local_indices = [
    sims_per_runner * runner_id + i
    for i in range(sims_per_runner)
]
if runner_id < remainder:
    local_indices.append(sims_per_runner * num_runners + runner_id)

local_sims = [sims[i] for i in local_indices]
local_sim_indices = [sim_indices[i] for i in local_indices]

# The NEST seed depends only on sim_index.  Baseline and every perturbation
# condition within one matrix therefore share recurrent connectivity and the
# stochastic realization, provided the same thread configuration is used.
base_seed = sim_dict["rng_seed"]

for sim, sim_index in zip(local_sims, local_sim_indices):
    print(f"Processing sim {sim} with index {sim_index}", flush=True)

    sim_dict_ = copy.deepcopy(sim_dict)
    sim_dict_["rng_seed"] = base_seed + sim_index

    if sim == "baseline":
        sim_dict_["label"] = "_baseline_" + str(sim_index)
    else:
        sim_dict_["label"] = "_perturb_" + sim + "_" + str(sim_index)

    print(
        f"Label: {sim_dict_['label']}, seed: {sim_dict_['rng_seed']}",
        flush=True,
    )

    net = Network(sim_dict_, net_dict)
    net.create()

    # Build all recurrent and background-input connectivity before adding
    # state-specific feedback currents.
    net.connect()

    # Correct feedback state: 150 pA to 25% E and 5% PV.
    net.add_external_current("L23E", 0.25, 150.)
    net.add_external_current("L23PV", 0.05, 150.)
    net.add_external_current("L5E", 0.25, 150.)
    net.add_external_current("L5PV", 0.05, 150.)
    net.add_external_current("L6E", 0.25, 150.)
    net.add_external_current("L6PV", 0.05, 150.)


    # Full-population perturbation.  The feedback current and perturbation
    # current sum naturally in neurons that receive both.
    if sim != "baseline":
        net.add_external_current(sim, 1., 30.)

    net.simulate()
