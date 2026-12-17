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


import os

import nest
import numpy as np


class Network:
    def __init__(self, sim_dict, net_dict):
        self.sim_dict = sim_dict
        self.net_dict = net_dict

        # data directory
        self.data_path = sim_dict["data_path"]
        if nest.Rank() == 0:
            # Multiple SLURM jobs may start at the same time and share this
            # output directory. exist_ok=True avoids a directory-creation race.
            os.makedirs(self.data_path, exist_ok=True)

        self.pop_names = self.net_dict["populations"]
        # derive parameters based on input dictionaries
        self._derive_parameters()

        # initialize the NEST kernel
        self._setup_nest()

    def create(self):
        """
        Creates all network nodes.
        """
        self._create_populations()
        if len(self.sim_dict["rec_dev"]) > 0:
            self._create_recording_devices()
        self._create_poisson_bg_input()

    def connect(self):
        """
        Connects the network.
        """
        self._connect_populations()

        if len(self.sim_dict["rec_dev"]) > 0:
            self._connect_recording_devices()
        self._connect_poisson_bg_input()


    def simulate(self):
        """
        Simulates the microcircuit.

        Parameters
        ----------
        t_sim
            Simulation time (in ms).

        """
        t_sim = self.sim_dict["t_sim"]
        if nest.Rank() == 0:
            print(f"Simulating {t_sim} ms.")

        nest.Simulate(t_sim)

    def _derive_parameters(self):
        """
        Derives and adjusts parameters and stores them as class attributes.
        """

        self.num_pops = len(self.net_dict["populations"])
        N_tot = self.net_dict["N_tot"]
        N_tot_orig = sum(self.net_dict["original_population_sizes"][1:])

        self.population_sizes = [
            int(np.round(s * N_tot / N_tot_orig))
            for s in self.net_dict["original_population_sizes"]
        ]

    def _create_poisson_bg_input(self):
        self.bg_poisson_generators = []
        for rate in self.net_dict["nu_ext"]:
            if self.net_dict["brian2_poisson"]:
                pg = nest.Create("brian2_poisson_generator", params={"rate": rate})
            else:
                pg = nest.Create("poisson_generator", params={"rate": rate})
            self.bg_poisson_generators.append(pg)

    def _connect_poisson_bg_input(self):
        for poisson_gen, pop in zip(self.bg_poisson_generators, self.pops):
            nest.Connect(
                poisson_gen,
                pop,
                syn_spec={"weight": self.net_dict["weight_ext"], "receptor_type": 1},
            )

    def _setup_nest(self):
        """
        Initializes the NEST kernel.

        Reset the NEST kernel and pass parameters to it.
        """
        nest.ResetKernel()

        # install brian2_poisson_generator if necessary
        if self.net_dict["brian2_poisson"]:
            if "brian2_poisson_generator" not in nest.node_models:
                nest.Install("morenimodule")

        nest.set(local_num_threads = self.sim_dict["local_num_threads"],
                 resolution = self.sim_dict["sim_resolution"],
                 rng_seed = self.sim_dict["rng_seed"],
                 overwrite_files = self.sim_dict["overwrite_files"],
                 print_time = self.sim_dict["print_time"])

        rng_seed = nest.rng_seed
        vps = nest.total_num_virtual_procs

        if nest.Rank() == 0:
            print(f"RNG seed: {nest.rng_seed}")
            print(f"Total number of virtual processes: {nest.total_num_virtual_procs}")

    def _get_neuron_parameters(self, index):
        params = {
            "E_L": self.net_dict["neuron_params"]["E_L"][index],
            "E_ex": self.net_dict["neuron_params"]["E_ex"],
            "E_in": self.net_dict["neuron_params"]["E_in"][index],
            "V_th": self.net_dict["neuron_params"]["V_th"][index],
            "V_reset": self.net_dict["neuron_params"]["V_reset"][index],
            "C_m": self.net_dict["neuron_params"]["C_m"][index],
            "g_L": self.net_dict["neuron_params"]["g_L"][index],
            "t_ref": self.net_dict["neuron_params"]["t_ref"][index],
            "tau_AMPA": self.net_dict["neuron_params"]["tau_AMPA"],
            "tau_GABA": self.net_dict["neuron_params"]["tau_GABA"],
            "tau_rise_NMDA": self.net_dict["neuron_params"]["tau_rise_NMDA"],
            "tau_decay_NMDA": self.net_dict["neuron_params"]["tau_decay_NMDA"],
            "alpha": self.net_dict["neuron_params"]["alpha"],
            "conc_Mg2": self.net_dict["neuron_params"]["conc_Mg2"],
        }
        return params

    def _create_populations(self):
        if nest.Rank() == 0:
            print("Creating neuronal populations.")

        self.pops = []
        for i in np.arange(self.num_pops):
            neuron_params = self._get_neuron_parameters(i)
            population = nest.Create(
                self.net_dict["neuron_model"],
                self.population_sizes[i],
                params=neuron_params,
            )
            population.set(V_m=neuron_params["V_reset"])

            self.pops.append(population)

        # write node ids to file
        if nest.Rank() == 0:
            fn = os.path.join(
                self.data_path,
                "population_nodeids" + self.sim_dict["label"] + ".dat",
            )
            with open(fn, "w+") as f:
                for pop in self.pops:
                    f.write(f"{pop[0].global_id} {pop[-1].global_id}\n")

    def _create_recording_devices(self):
        """
        Creates one recording device of each kind per population.

        Only devices which are given in ``sim_dict['rec_dev']`` are created.

        """
        if nest.Rank() == 0:
            print("Creating recording devices.")

        if "spike_recorder" in self.sim_dict["rec_dev"]:
            if nest.Rank() == 0:
                print("  Creating spike recorders.")
            sd_dicts = [
                {
                    "record_to": "ascii",
                    "label": os.path.join(self.data_path, "spike_recorder" + self.sim_dict["label"] + "_" + pop),
                    "time_in_steps": True,
                }
                for pop in self.pop_names
            ]
            self.spike_recorders = nest.Create(
                "spike_recorder", n=self.num_pops, params=sd_dicts
            )

        if "multimeter" in self.sim_dict["rec_dev"]:
            if nest.Rank() == 0:
                print("Creating multimeters.")

            mm_dicts = [
                {
                    "interval": self.sim_dict["rec_mm_int"],
                    "record_to": "memory",
                    "record_from": self.sim_dict["rec_from_mm"],
                    "label": os.path.join(self.data_path, "multimeter" + self.sim_dict["label"] + "_" + pop)
                }
                for pop in self.pop_names
            ]
            self.multimeters = nest.Create(
                "multimeter", n=self.num_pops, params=mm_dicts
            )

    def _get_conn_spec_syn_spec(self, source_index, target_index):
        """
        Creates dictionaries for synapse parameters and connection parameters
        for a given connection between a source population and target population.
        Returns list of parameter dictionaries.
        """
        p = self.net_dict["conn_probs"][source_index][target_index]
        if p == 0:
            return None
        if source_index in self.net_dict["inhibitory_indices"]:
            conn_specs = [{"rule": "pairwise_bernoulli", "p": p}]

            w = (
                self.net_dict["weights"][source_index][target_index]
                * self.net_dict["weight_scale"]
            ) / (self.population_sizes[source_index] * p)

            syn_specs = [
                {"delay": self.net_dict["delay"], "weight": w, "receptor_type": 2}
            ]

        else:
            conn_specs = [
                {
                    "rule": "pairwise_bernoulli",  # AMPA
                    "p": self.net_dict["fraction_AMPA"] * p,
                },
                {
                    "rule": "pairwise_bernoulli",  # NMDA
                    "p": self.net_dict["fraction_NMDA"] * p,
                },
            ]

            w_AMPA = (
                self.net_dict["weights"][source_index][target_index]
                * self.net_dict["weight_scale"]
            ) / (
                self.population_sizes[source_index] * p * self.net_dict["fraction_AMPA"]
            )

            w_NMDA = (
                self.net_dict["weights"][source_index][target_index]
                * self.net_dict["weight_scale"]
            ) / (
                self.population_sizes[source_index] * p * self.net_dict["fraction_NMDA"]
            )

            syn_specs = [
                {"delay": self.net_dict["delay"], "weight": w_AMPA, "receptor_type": 1},
                {"delay": self.net_dict["delay"], "weight": w_NMDA, "receptor_type": 3},
            ]

        return conn_specs, syn_specs

    def _connect_populations(self):
        if nest.Rank() == 0:
            print("Connecting neuronal populations recurrently.")

        for target_index, target_pop in enumerate(self.pops):
            for source_index, source_pop in enumerate(self.pops):
                params = self._get_conn_spec_syn_spec(source_index, target_index)
                if params is None:
                    continue
                conn_specs = params[0]
                syn_specs = params[1]

                # Inhibitory neurons produce only GABA synapses. Excitatory neurons
                # produce both AMPA and NMDA synapses, with different probabilities.
                # Both conn_specs and syn_specs are lists, with length 1 in case of
                # inhibitory pre-synaptic neurons, length 2 with excitatory pre-synaptic
                # neurons
                for conn_spec, syn_spec in zip(conn_specs, syn_specs):
                    nest.Connect(
                        source_pop, target_pop, conn_spec=conn_spec, syn_spec=syn_spec
                    )

    def _connect_recording_devices(self):
        """Connects the recording devices to the microcircuit."""

        if nest.Rank() == 0:
            print("Connecting recording devices.")

        for i, target_pop in enumerate(self.pops):
            if "spike_recorder" in self.sim_dict["rec_dev"]:
                nest.Connect(target_pop, self.spike_recorders[i])
            if "multimeter" in self.sim_dict["rec_dev"]:
                nest.Connect(
                    self.multimeters[i], target_pop[: min(80, len(target_pop))]
                )


    def add_external_current(self, pop, fraction, amp, start=0., stop=1e10):
        current_gen = nest.Create("dc_generator", {"amplitude": amp,
                                                   "start": start,
                                                   "stop": stop})

        if isinstance(pop, int):
            pop_name = self.pop_names[pop]
            pop_index = pop
            pop = self.pops[pop]
        elif isinstance(pop, str):
            pop_name = pop
            pop_index = self.pop_names.index(pop)
            pop = self.pops[self.pop_names.index(pop)]
        else:
            raise ValueError("pop must be either a string or an integer.")

        if nest.Rank() == 0:
            print(f"Adding {amp} pA current to fraction {fraction} of pop {pop_name} from time {start} to time {stop}.")

        if fraction == 1.:
            conn_spec = "all_to_all"
        elif 0. <= fraction < 1.:
            conn_spec = {"rule": "fixed_outdegree",
                         "outdegree": int(fraction * self.population_sizes[pop_index]),
                         "allow_multapses": False}
        else:
            raise ValueError("fraction must be in interval [0, 1]")

        nest.Connect(current_gen, pop, conn_spec=conn_spec)

    def add_external_current_to_indices(self, pop, indices, amp, start=0., stop=1e10):
        """Add a DC current to an explicitly specified subset of a population.

        This leaves ``add_external_current`` unchanged.  It is intended for
        cases where the exact random target subset must be controlled outside
        NEST (e.g. when reproducing the Moreni feedback indexing error without
        changing unrelated NEST RNG draws).

        Parameters
        ----------
        pop : str or int
            Population name or population index.
        indices : array-like of int
            Zero-based indices within the selected population.
        amp : float
            DC current amplitude in pA.
        start, stop : float
            Start and stop times in ms.
        """
        if isinstance(pop, int):
            pop_name = self.pop_names[pop]
            population = self.pops[pop]
        elif isinstance(pop, str):
            pop_name = pop
            population = self.pops[self.pop_names.index(pop)]
        else:
            raise ValueError("pop must be either a string or an integer.")

        indices = np.asarray(indices, dtype=int)

        if indices.ndim != 1:
            raise ValueError("indices must be one-dimensional.")
        if len(indices) == 0:
            return
        if np.any(indices < 0) or np.any(indices >= len(population)):
            raise ValueError(f"indices out of range for population {pop_name}.")
        if len(np.unique(indices)) != len(indices):
            raise ValueError("indices must be unique.")

        # NEST NodeCollection array indexing requires indices to be strictly
        # ascending and unique. Sorting changes only their order, not the set.
        indices = np.sort(indices)
        targets = population[indices.tolist()]

        if nest.Rank() == 0:
            print(
                f"Adding {amp} pA current to {len(indices)} explicitly selected "
                f"neurons in pop {pop_name} from time {start} to time {stop}."
            )

        current_gen = nest.Create(
            "dc_generator",
            {"amplitude": amp, "start": start, "stop": stop},
        )
        nest.Connect(current_gen, targets, conn_spec="all_to_all")

