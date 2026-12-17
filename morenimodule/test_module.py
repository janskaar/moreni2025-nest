# SPDX-License-Identifier: GPL-2.0-or-later

"""Smoke test for the separately compiled NEST 3.9 extension."""

import argparse

import nest
import numpy as np


MODEL = "brian2_poisson_generator"
MODULE = "morenimodule"
DT = 0.1  # ms
RATE = 1000.0  # Hz
T_SIM = 5000.0  # ms
N_TARGETS = 8
SEED = 12345


def run(threads):
    nest.ResetKernel()
    nest.local_num_threads = threads
    nest.resolution = DT
    nest.rng_seed = SEED

    # Same initialization logic as in network.py.
    if MODEL not in nest.node_models:
        nest.Install(MODULE)

    assert MODEL in nest.node_models
    generator = nest.Create(MODEL, params={"rate": RATE})
    targets = nest.Create("parrot_neuron", N_TARGETS)
    recorder = nest.Create("spike_recorder")

    nest.Connect(generator, targets, syn_spec={"delay": DT})
    nest.Connect(targets, recorder, syn_spec={"delay": DT})
    nest.Simulate(T_SIM)

    events = recorder.events
    senders = np.asarray(events["senders"])
    times = np.asarray(events["times"])
    rates = []
    spike_steps = []

    for gid in targets.tolist():
        steps = np.sort(np.rint(times[senders == gid] / DT).astype(np.int64))

        # A Bernoulli generator must emit no more than one spike per step
        # for any given target; parrot neurons relay those spikes unchanged.
        assert np.all(np.diff(steps) > 0), f"Duplicate spike step for target {gid}"
        spike_steps.append(steps)
        rates.append(len(steps) * 1000.0 / T_SIM)

    rates = np.asarray(rates)
    print(f"{threads} thread(s): rates [Hz] = {rates}")
    assert np.all(np.abs(rates - RATE) < 0.1 * RATE), "Unexpected firing rates"

    # A coarse check that different targets do not share the same spikes.
    # Expected overlap is about p = 0.1 for this test.
    for i in range(N_TARGETS):
        for j in range(i + 1, N_TARGETS):
            overlap = np.intersect1d(spike_steps[i], spike_steps[j]).size
            assert overlap < 0.3 * min(len(spike_steps[i]), len(spike_steps[j])), (
                "Excessive overlap between target spike trains"
            )

    return spike_steps


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--allow-built-in",
        action="store_true",
        help="Also allow testing the older NEST build with the generator built in.",
    )
    args = parser.parse_args()

    nest.ResetKernel()
    if MODEL in nest.node_models and not args.allow_built_in:
        raise RuntimeError(
            "The generator is already registered before loading the extension. "
            "Use an unmodified NEST installation to test dynamic loading."
        )

    print(f"NEST version: {nest.__version__}")
    run(1)
    first = run(2)
    second = run(2)

    # Check that repeated kernel resets and seeding work, as needed in
    # the perturbation experiments.
    assert all(np.array_equal(a, b) for a, b in zip(first, second)), (
        "Spike trains differ after resetting with the same RNG seed and threads"
    )
    print("Module smoke test passed.")


if __name__ == "__main__":
    main()
