## Requirements

The simulations require:

- NEST Simulator, including the `iaf_bw_2001` neuron model and
  the `brian2_poisson_generator` device.
- Python 3
- NumPy
- Matplotlib (for analysis and visualization)

The simulation scripts are designed to run on an HPC cluster
using SLURM, but can also be executed locally.

## Example installation using Conda

Create a Conda environment with NEST 3.9 and the dependencies required
to compile the custom Brian2-style Poisson generator:

```bash
conda create -n moreni -c conda-forge \
    "nest-simulator=3.9" cmake make cxx-compiler libboost-devel \
    numpy scipy matplotlib

conda activate moreni
```

From the root of this repository, compile and install the extension module:

```bash
cmake -S morenimodule -B morenimodule/build \
    -Dwith-nest="$CONDA_PREFIX/bin/nest-config"

cmake --build morenimodule/build --parallel
cmake --install morenimodule/build
```

Verify the installation by running:

```bash
python morenimodule/test_module.py
```

The simulation scripts automatically load the extension module when
`brian2_poisson` is enabled. No modification or recompilation of NEST
itself is required.

Note that the extension module is currently designed for NEST 3.9
and is not compatible with NEST 3.10.

## Network implementation

The network implementation consists of two main files:

- `network.py`: Network construction, connectivity, external
  stimulation, recording and simulation.
- `network_params.py`: Population sizes, neuron parameters,
  connectivity, synaptic parameters and background input.

The connection probabilities and synaptic weights are loaded from
`parameter_files/connectivity.csv` and
`parameter_files/synaptic_weights.csv`, respectively.

Simulation-specific parameters are defined in the individual
simulation scripts.

## Running the simulations

The main simulation scripts are:

| Script | Network state |
|---|---|
| `run_spontaneous.py` | Spontaneous |
| `run_feedforward.py` | Feedforward input to L4 |
| `run_feedback.py` | Feedback input to L5 |
| `run_feedforward_feedback.py` | Feedforward and feedback input |

Each script runs 128 network realizations. For each realization,
one baseline simulation and 16 perturbation simulations are
performed, using the same random seed for all 17 conditions.

The simulation duration is 3000 ms, with a temporal resolution
of 0.1 ms.

### Parallel execution

The simulations are distributed among independent runner
processes. Each script takes two positional arguments:

```bash
python run_spontaneous.py <runner_id> <num_runners>
```

- `runner_id`: Zero-based index of the runner process.
- `num_runners`: Total number of runner processes.

The number of NEST threads per process is determined by the
environment variable `SLURM_CPUS_PER_TASK`.

For example, when using 128 runner processes, the first process
is invoked as:

```bash
python run_spontaneous.py 0 128
```

All runner indices from 0 to 127 must be executed to generate
the complete dataset.

When using a SLURM job array, the corresponding command is:

```bash
python run_spontaneous.py "$SLURM_ARRAY_TASK_ID" "$SLURM_ARRAY_TASK_COUNT"
```

with the SLURM array range set to `0-127`.

### Local execution

To execute the complete spontaneous-state experiment in a single
process using four NEST threads:

```bash
export SLURM_CPUS_PER_TASK=4
python run_spontaneous.py 0 1
```

Note that this executes all 2176 simulations sequentially.

## Feedback variations

The four feedback regimes investigated in Figure 5 of
Moreni et al. (2025) are implemented in separate simulation
scripts.

For each regime, two implementations are provided:

- `corrected`: Uses the intended fractions of excitatory and PV
  neurons receiving feedback input.
- `connection_error`: Reproduces the population-indexing error in
  the original Brian2 implementation.

| Feedback target | Corrected script | Original connection error |
|---|---|---|
| L2/3 | `run_feedback_l23_corrected.py` | `run_feedback_l23_connection_error.py` |
| L2/3 and L5 | `run_feedback_l23_l5_corrected.py` | `run_feedback_l23_l5_connection_error.py` |
| L6 | `run_feedback_l6_corrected.py` | `run_feedback_l6_connection_error.py` |
| L2/3, L5 and L6 | `run_feedback_l23_l5_l6_corrected.py` | `run_feedback_l23_l5_l6_connection_error.py` |

These scripts use the same command-line arguments and execution
procedure as the main simulation scripts.

## Additional simulations

Two additional scripts are provided for investigating the
background Poisson input and simulation performance.

- `run_spontaneous_nest_poisson.py`: Simulates spontaneous
  activity using the standard NEST Poisson generator instead
  of the Brian2-style Poisson generator.
- `run_spontaneous_baseline_benchmark.py`: Measures the wall-clock
  time required for network creation, connection and simulation.

Unlike the main simulation scripts, these scripts execute only
one baseline simulation per runner and accept a single
command-line argument:

```bash
python run_spontaneous_nest_poisson.py <runner_id>
python run_spontaneous_baseline_benchmark.py <runner_id>
```

Execute each script with runner indices from 0 to 127 to obtain
128 independent simulations.

Benchmark timings are stored in individual CSV files.

## Simulation output

Each simulation script writes its results to a separate
directory, for example:

```text
spontaneous_128/
feedforward_128/
feedback_128/
feedforward_feedback_128/
feedback_l23_corrected_128/
feedback_l23_connection_error_128/
```

Spike data are stored in ASCII files, with filenames identifying
the simulation condition, realization index, neuronal population
and recording device.

Baseline and perturbation simulations are distinguished by the
`baseline` and `perturb` labels in the filenames.

Spike times are recorded in simulation time steps and converted
to milliseconds during analysis.

## Reproducing the figures

The perturbation matrices and corresponding distributions of
relative firing-rate changes are generated using the following
scripts:

```bash
python spontaneous_expectation_plot.py
python feedforward_expectation_plot.py
python feedback_expectation_plot.py
python feedforward_feedback_expectation_plot.py
python feedback_variations_expectation_plot.py
```

The last script generates results for all four feedback
variations, including both the corrected implementation and the
implementation reproducing the original connection error.

The plotting scripts require the corresponding simulation output
directories and the reference perturbation matrices from
Moreni et al. (2025), stored as `MATRIX_*.txt` files.

The comparison of standardized relative firing-rate changes
across all experimental conditions is generated using:

```bash
python all_experiments_zscore_histogram.py
```

The distributions of population firing rates and interspike
interval coefficients of variation in the spontaneous state
are generated using:

```bash
python plot_spontaneous_rates_cvs.py
```

This script requires the spontaneous-state simulation results
from both NEST configurations, as well as the corresponding
Brian2 simulation results in the `brian_data` directory.

Intermediate firing-rate and CV arrays are cached to avoid
reprocessing the spike data when regenerating figures.

## Acknowledgements

Parts of the NEST implementation were adapted from the PyNEST
implementation of the Potjans and Diesmann (2014) cortical
microcircuit model:

https://github.com/INM-6/microcircuit-PD14-model

The original implementation is licensed under GPL-2.0-or-later.

The cortical column model reproduced in this repository was
originally developed by Moreni et al. (2025). Their original
Brian2 implementation is available at:

https://github.com/GiuliaMoreni95/Cortical_column_model_perturbations

The original Brian2 simulation scripts and their modified versions
are not distributed with this repository.

## License

The source code in this repository is licensed under the GNU
General Public License, version 2 or any later version
(GPL-2.0-or-later), unless otherwise indicated.

See [LICENSE](LICENSE) for the full license text.
