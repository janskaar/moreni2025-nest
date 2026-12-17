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

# multiple processes are spawned and simulations will be divided between them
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

# L1VIP remains part of the network, but Moreni's perturbation matrix contains
# only the 16 populations in L2/3-L6.
pops = net_dict["populations"][1:]
conditions = ["baseline"] + pops

# Simulation parameters (times in ms).
sim_dict = {
    "t_presim": 0.0,
    "t_sim": 3000.0,
    "sim_resolution": 0.1,
    "rec_dev": ["spike_recorder"],
    "rec_from_mm": [],
    "data_path": Path.cwd() / "feedforward_128",
    "label": "",
    "rng_seed": 55,
    "local_num_threads": n_threads,
    "rec_mm_int": 1.0,
    "overwrite_files": False,
    "print_time": True,
}

# Each simulation is defined by the condition:
# baseline, or the population to be perturbed.
#
# All conditions with the same sim_index use the same seed, so they form
# a paired set of simulations with the same stochastic realization.
sims = conditions * num_simulations

# Give each simulation a realization index.
sim_indices = list(
    itertools.chain(
        *[[i] * len(conditions) for i in range(num_simulations)]
    )
)

# Divide simulations among runners.
sims_per_runner = len(sims) // num_runners
remainder = len(sims) % num_runners

local_indices = [
    sims_per_runner * runner_id + i
    for i in range(sims_per_runner)
]

if runner_id < remainder:
    local_indices.append(
        sims_per_runner * num_runners + runner_id
    )

local_sims = [sims[i] for i in local_indices]
local_sim_indices = [sim_indices[i] for i in local_indices]

# The seed depends only on sim_index, not on runner_id or condition.
# Hence baseline and all perturbation simulations for a given sim_index
# use the same stochastic realization.
base_seed = sim_dict["rng_seed"]

for sim, sim_index in zip(local_sims, local_sim_indices):
    print(
        f"Processing sim {sim} with index {sim_index}",
        flush=True,
    )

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

    # Create nodes first, then construct the complete recurrent network.
    # Doing this before adding any state-specific current makes the recurrent
    # connectivity depend only on sim_index/seed, not on FF/FB target selection.
    net.create()
    net.connect()

    # Feedforward state.
    # fixed_outdegree randomly selects the stimulated subset. Because baseline
    # and perturbation simulations with the same sim_index reach these calls
    # with the same RNG state, the selected L4E/L4PV neurons are paired too.
    net.add_external_current("L4E", 0.25, 150.)
    net.add_external_current("L4PV", 0.05, 150.)

    # Perturb one full L2/3-L6 population with 30 pA.
    # fraction=1 uses all_to_all and therefore introduces no random subset.
    if sim != "baseline":
        net.add_external_current(sim, 1., 30.)

    net.simulate()
