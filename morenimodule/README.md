# Moreni NEST extension module

This module makes the Brian2-style Poisson generator available to NEST 3.9
without modifying or rebuilding NEST itself. It is intended for the NEST
reproduction of Moreni et al. (2025), PLOS Computational Biology,
doi:10.1371/journal.pcbi.1012036.

The C++ generator files supplied with the reproduction are included unchanged.
The only new C++ code is the extension registration. The model is registered
under its existing name, `brian2_poisson_generator`.

## Compatibility

- Target: NEST 3.9.x (including the reproduction's 3.9 development build,
  provided it exposes the same extension and node-model APIs).
- Based on the official NEST extension example at commit
  [05f5814bc18d0cc8db1066fda1626fe2fa17d2f1](https://github.com/nest/nest-extension-module/tree/05f5814bc18d0cc8db1066fda1626fe2fa17d2f1)
  (2025-02-20), the latest commit preceding the NEST 3.9 release.
- The current upstream template targets NEST 3.10 and later; this generator
  uses the NEST 3.9 dictionary API and has not been ported to 3.10.
- Build against the exact NEST installation that will load the module.
  Different compiler versions, C++ ABIs, MPI settings, or NEST builds may
  require recompiling the extension.
- Runtime validation against NEST 3.9 is still required; this bundle has
  been prepared from the historical template but has not been built
  against NEST in the environment where it was prepared.

## Installation

An existing NEST 3.9 installation with development headers, libraries and
`nest-config` is required, as well as CMake (>= 3.19), a compatible C++
compiler and build tool. A prebuilt NEST package can be used if it provides
these development files. NEST itself does not need to be rebuilt.

For example, to try the conda-forge binary distribution:

```bash
conda create -n moreni -c conda-forge nest-simulator=3.9 cmake make cxx-compiler
conda activate moreni
```

Build from this directory, using the `nest-config` from that environment:

```bash
command -v nest-config
nest-config --version
python -c 'import nest; print(nest.__version__, nest.__file__)'

cmake -S . -B build -Dwith-nest="$(command -v nest-config)"
cmake --build build --parallel
cmake --install build
python test_module.py
```

The module will be installed into the NEST library directory
(typically `<nest-prefix>/lib/nest/morenimodule.so` on Linux). CMake
reads the NEST compiler, headers, and flags from `nest-config`.

If the installation is not writable, configure with a user-owned prefix,
e.g. `-DCMAKE_INSTALL_PREFIX="$HOME/.local/moreni"`, and add the resulting
module directory to the dynamic loader search path before starting Python.
For the usual `lib` layout on Linux:

```bash
export LD_LIBRARY_PATH="$HOME/.local/moreni/lib/nest${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
```

On macOS use `DYLD_LIBRARY_PATH` instead. For system or HPC installations,
activate the NEST environment or source its `nest_vars.sh` if required.

If the compiler reported by `nest-config --compiler` is unavailable (e.g.
a relocated binary package), activate the corresponding compiler toolchain
and configure a fresh build directory with
`-DCMAKE_CXX_COMPILER="$CXX"` (if `CXX` is set to the matching C++ compiler).
Do not use an unrelated compiler or library version. If headers or
libraries are missing, obtain a NEST installation with the matching
development files.

## Using the module

```python
import nest

nest.Install("morenimodule")
pg = nest.Create("brian2_poisson_generator", params={"rate": 800.0})
```

In the reproduction's `network.py`, at the end of the kernel configuration
in `Network._setup_nest()` (after `nest.ResetKernel()` and the kernel
settings, before creating any nodes), add:

```python
if self.net_dict["brian2_poisson"]:
    if "brian2_poisson_generator" not in nest.node_models:
        nest.Install("morenimodule")
```

No changes are required to `_create_poisson_bg_input()` or to the run
scripts. The membership check avoids repeated registrations if the
module persists across kernel resets; it also allows the old NEST build
with the generator already compiled in. With `brian2_poisson=False`, no
extension is required.

## Generator behaviour

For each target and each active simulation time step, the generator makes
an independent Bernoulli draw with probability

```
p = rate * dt / 1000
```

where rate is expressed in Hz and dt in milliseconds. At most one spike
is sent to a target per time step, as in the Brian2 implementation.
Strictly, the grid-based interspike intervals are geometrically
distributed, not continuous exponentially distributed. Keep
`rate * dt / 1000 <= 1` to avoid saturation. Neither the original
implementation nor the extension changes this limit or the random
number generation. The supplied test checks dynamic loading, firing
rates, the single-spike-per-step property, distinct trains for different
targets, and repeatability after kernel resets at fixed seed and
thread count.

## License and attribution

GPL-2.0-or-later, as in NEST and the official example. The original NEST
copyright and license notices in the generator files are retained.
See LICENSE. The registration and build files are adapted from the
historical NEST extension module example linked above.
