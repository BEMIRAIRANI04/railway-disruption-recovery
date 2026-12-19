// Python bindings for the rail_recovery C++ core.

#include <pybind11/numpy.h>
#include <pybind11/pybind11.h>
#include <pybind11/stl.h>

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

#include "rail_recovery/rail_graph.hpp"
#include "rail_recovery/repair_solver.hpp"
#include "rail_recovery/types.hpp"

namespace py = pybind11;
using namespace rail_recovery;

namespace {

std::shared_ptr<RailGraph> make_graph(int height, int width,
                                      const py::array_t<std::uint8_t, py::array::c_style |
                                                                          py::array::forcecast>&
                                          transitions) {
  const auto* data = transitions.data();
  std::vector<std::uint8_t> masks(data, data + transitions.size());
  return std::make_shared<RailGraph>(height, width, std::move(masks));
}

}  // namespace

PYBIND11_MODULE(_lns_core, m) {
  m.doc() = "C++ core of rail_recovery: anytime MAPF-LNS replanning for Flatland disruptions.";

  m.def(
      "version", []() { return std::string(RAIL_RECOVERY_CORE_VERSION); },
      "Return the version of the compiled core.");

  py::enum_<AgentStatus>(m, "AgentStatus")
      .value("OFF_MAP", AgentStatus::kOffMap)
      .value("ON_MAP", AgentStatus::kOnMap)
      .value("DONE", AgentStatus::kDone);

  py::enum_<InitialSolution>(m, "InitialSolution")
      .value("PRIORITIZED_PLANNING", InitialSolution::kPrioritizedPlanning)
      .value("DELAY_PROPAGATION", InitialSolution::kDelayPropagation);

  py::enum_<NeighbourhoodStrategy>(m, "NeighbourhoodStrategy")
      .value("RANDOM", NeighbourhoodStrategy::kRandom)
      .value("DELAY_BASED", NeighbourhoodStrategy::kDelayBased);

  py::enum_<ReplanOrder>(m, "ReplanOrder")
      .value("RANDOM", ReplanOrder::kRandom)
      .value("MOST_DELAYED_FIRST", ReplanOrder::kMostDelayedFirst)
      .value("SHORTEST_ROUTE_FIRST", ReplanOrder::kShortestRouteFirst)
      .value("AGENT_ID", ReplanOrder::kAgentId);

  py::class_<RailGraph, std::shared_ptr<RailGraph>>(m, "RailGraph")
      .def(py::init(&make_graph), py::arg("height"), py::arg("width"), py::arg("transitions"),
           "Build the graph from height * width * 4 transition bitmasks.")
      .def_property_readonly("height", &RailGraph::height)
      .def_property_readonly("width", &RailGraph::width)
      .def_property_readonly("num_states", &RailGraph::num_states)
      .def("successors", &RailGraph::successors, py::arg("state"))
      .def("distances_to", &RailGraph::distances_to, py::arg("target_cell"));

  py::class_<Path>(m, "Path")
      .def(py::init<>())
      .def(py::init([](int start_time, std::vector<int> states) {
             Path path;
             path.start_time = start_time;
             path.states = std::move(states);
             return path;
           }),
           py::arg("start_time"), py::arg("states"))
      .def_readwrite("start_time", &Path::start_time)
      .def_readwrite("states", &Path::states)
      .def_property_readonly("arrival_time", &Path::arrival_time)
      .def("state_at", &Path::state_at, py::arg("time"))
      .def("__len__", [](const Path& path) { return path.states.size(); });

  py::class_<AgentSpec>(m, "AgentSpec")
      .def(py::init<>())
      .def_readwrite("id", &AgentSpec::id)
      .def_readwrite("status", &AgentSpec::status)
      .def_readwrite("current_state", &AgentSpec::current_state)
      .def_readwrite("entry_state", &AgentSpec::entry_state)
      .def_readwrite("target_cell", &AgentSpec::target_cell)
      .def_readwrite("earliest_move_time", &AgentSpec::earliest_move_time)
      .def_readwrite("reference_path", &AgentSpec::reference_path)
      .def_readwrite("reference_time", &AgentSpec::reference_time);

  py::class_<LnsSettings>(m, "LnsSettings")
      .def(py::init<>())
      .def_readwrite("time_budget_seconds", &LnsSettings::time_budget_seconds)
      .def_readwrite("max_iterations", &LnsSettings::max_iterations)
      .def_readwrite("group_size", &LnsSettings::group_size)
      .def_readwrite("neighbourhood", &LnsSettings::neighbourhood)
      .def_readwrite("replan_order", &LnsSettings::replan_order)
      .def_readwrite("seed", &LnsSettings::seed)
      .def_readwrite("stop_at_zero_delay", &LnsSettings::stop_at_zero_delay)
      .def_readwrite("max_expansions_per_search", &LnsSettings::max_expansions_per_search);

  py::class_<AnytimePoint>(m, "AnytimePoint")
      .def_readonly("elapsed_seconds", &AnytimePoint::elapsed_seconds)
      .def_readonly("iteration", &AnytimePoint::iteration)
      .def_readonly("total_delay", &AnytimePoint::total_delay)
      .def_readonly("sum_of_costs", &AnytimePoint::sum_of_costs);

  py::class_<SolveResult>(m, "SolveResult")
      .def_readonly("success", &SolveResult::success)
      .def_readonly("message", &SolveResult::message)
      .def_readonly("curve", &SolveResult::curve)
      .def_readonly("iterations", &SolveResult::iterations)
      .def_readonly("accepted_iterations", &SolveResult::accepted_iterations)
      .def_readonly("failed_iterations", &SolveResult::failed_iterations)
      .def_readonly("runtime_seconds", &SolveResult::runtime_seconds)
      .def_readonly("initial_solution_seconds", &SolveResult::initial_solution_seconds)
      .def_readonly("initial_delay", &SolveResult::initial_delay)
      .def_readonly("final_delay", &SolveResult::final_delay)
      .def_readonly("sum_of_costs", &SolveResult::sum_of_costs)
      .def_readonly("paths", &SolveResult::paths)
      .def_readonly("free_flow_arrivals", &SolveResult::free_flow_arrivals);

  py::class_<RepairSolver>(m, "RepairSolver")
      .def(py::init<std::shared_ptr<const RailGraph>, std::vector<AgentSpec>, int, int>(),
           py::arg("graph"), py::arg("agents"), py::arg("current_time"), py::arg("horizon"))
      .def("solve", &RepairSolver::solve, py::arg("initial"), py::arg("settings"),
           py::call_guard<py::gil_scoped_release>(),
           "Build an initial plan and improve it with LNS until a limit is reached.")
      .def_property_readonly("current_time", &RepairSolver::current_time)
      .def_property_readonly("horizon", &RepairSolver::horizon);
}
