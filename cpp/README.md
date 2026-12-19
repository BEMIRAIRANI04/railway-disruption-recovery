# C++ core

C++ code and pybind11 bindings that expose the MAPF-LNS replanner to Python. The solver runs in C++ for speed, and the `rail_recovery.solver` package calls it.

## Current state

`src/bindings.cpp` is a placeholder module called `_lns_core` with a single `version()` function. It proves the build and import path work. Wrapping the MAPF-LNS solver from `third_party/` is planned.

## Build

Requirements: CMake 3.20 or newer, a C++17 compiler and Python 3.10 or 3.11.

```bash
pip install --no-deps -r requirements.txt   # includes pybind11, CMake and Ninja
cmake -S cpp -B build -Dpybind11_DIR="$(python -m pybind11 --cmakedir)"
cmake --build build --config Release
```

Check the result (on Linux and macOS; on Windows the module is in `build/Release`):

```bash
PYTHONPATH=build python -c "import _lns_core; print(_lns_core.version())"
```
