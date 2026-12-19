# C++ core

The anytime MAPF-LNS replanner and its pybind11 bindings. The solver runs in C++ for speed; the `rail_recovery.solver` package calls it. It is an independent implementation of published methods (see the main README) and uses no code from `third_party/`.

| File | Contents |
|---|---|
| `include/rail_recovery/rail_graph.hpp` | Directed rail network of (cell, heading) states, and distances to a target |
| `include/rail_recovery/reservation_table.hpp` | Space-time occupancy of planned trains; vertex and swap conflicts |
| `include/rail_recovery/space_time_astar.hpp` | Earliest-arrival search for one train against the others |
| `include/rail_recovery/delay_propagation.hpp` | Feasible repair that keeps routes and the order of trains through each cell |
| `include/rail_recovery/repair_solver.hpp` | Initial solution plus large neighbourhood search, with the anytime curve |
| `include/rail_recovery/random.hpp` | Random numbers that give the same results on every platform |
| `include/rail_recovery/types.hpp` | Paths, train descriptions, settings and results |
| `src/bindings.cpp` | The `_lns_core` Python module |

## Build

`pip install --no-deps -r requirements.txt` (or `pip install -e .`) builds the module with scikit-build-core and installs it as `rail_recovery._lns_core`. Rebuild after changing C++ code by running `pip install --no-deps -e .` again.

To build it standalone with CMake (CMake 3.20 or newer, a C++17 compiler, Python 3.10 or 3.11):

```bash
pip install "pybind11>=3.0" "cmake>=3.20" ninja
cmake -S cpp -B build -Dpybind11_DIR="$(python -m pybind11 --cmakedir)"
cmake --build build --config Release
```

Check the result (on Windows the module is in `build/Release` unless you use Ninja):

```bash
PYTHONPATH=build python -c "import _lns_core; print(_lns_core.version())"
```
