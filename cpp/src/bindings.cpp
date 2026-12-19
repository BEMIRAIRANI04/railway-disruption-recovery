// Python bindings for the MAPF-LNS replanner core.
//
// This is a placeholder module that proves the build and import path work.
// The MAPF-LNS solver from third_party/ will be wrapped here.

#include <pybind11/pybind11.h>

#include <string>

namespace py = pybind11;

PYBIND11_MODULE(_lns_core, m) {
  m.doc() = "C++ core for the rail_recovery MAPF-LNS replanner (placeholder).";

  m.def(
      "version", []() { return std::string(RAIL_RECOVERY_CORE_VERSION); },
      "Return the version of the compiled core.");
}
